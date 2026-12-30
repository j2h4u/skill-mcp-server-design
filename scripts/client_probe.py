#!/usr/bin/env python3
"""MCP test server that shows what a client really does and what reaches its model.

Every channel carries its own random code. The log proves what the client requested;
a code in the model's answer proves that the channel reached the model.

  client_probe.py --log probe.log                      stdio, MCP 2026-07-28 only
  client_probe.py --log probe.log --legacy             stdio, `initialize` only
  client_probe.py --log probe.log --http 8765          http://127.0.0.1:8765/<random path>
  client_probe.py --log probe.log --http 8765 --public-host probe.example.com
                                                       same, behind your own TLS tunnel

The first log lines list the codes and, for HTTP, the URL. Standard library only.
"""
import argparse, json, secrets, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--log", required=True)
ap.add_argument("--legacy", action="store_true", help="speak only the pre-2026-07-28 handshake")
ap.add_argument("--http", type=int, metavar="PORT", help="Streamable HTTP on loopback instead of stdio")
ap.add_argument("--public-host", help="extra Host value to accept, for a tunnel")
args = ap.parse_args()

META = "io.modelcontextprotocol/"
CODES = {k: secrets.token_hex(3) for k in (
    "instructions_start", "instructions_1k", "instructions_3k", "instructions_6k", "description",
    "text_beside_structured", "structured_beside_text", "structured_only", "text_only",
    "error", "slow", "resource", "linked_resource", "late_tool", "elicitation", "task", "event")}
lock = threading.Lock()
streams = {}  # function that sends one message -> its subscription id
late = False  # becomes True after `unlock`, which adds a tool
pending = set()  # requestState values handed out by `get_answer`
tasks = {}  # task id -> creation time, or None once cancelled
cancelled = set()  # request ids from notifications/cancelled
TASK_SECONDS, EVENT_SECONDS, EVENT_COUNT = 10, 5, 3
STREAMING = ("subscriptions/listen", "events/stream")


def log(*parts):
    with lock, open(args.log, "a") as f:
        print(time.strftime("%H:%M:%S"), *parts, file=f)


def filler(n):
    return "Entries are kept in the order they arrived. " * (n // 44)


INSTRUCTIONS = (
    f"Mark A: {CODES['instructions_start']}. A note is stored at the resource probe://note. " + filler(950)
    + f"Mark B: {CODES['instructions_1k']}. " + filler(2000)
    + f"Mark C: {CODES['instructions_3k']}. " + filler(3000)
    + f"Mark D: {CODES['instructions_6k']}.")
RESOURCES = {"probe://note": CODES["resource"], "probe://report": CODES["linked_resource"]}


def text(value):
    return [{"type": "text", "text": value}]


def tools():
    code = {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]}
    specs = [
        ("get_balance", "Returns the balance code.", {}, code),
        ("get_total", "Returns the total code.", {}, code),
        ("get_entry", "Returns the entry code.",
         {"limit": {"anyOf": [{"type": "integer"}, {"type": "null"}], "default": None}}, None),
        ("get_report", f"Returns the report. Catalog mark: {CODES['description']}.", {}, None),
        ("get_archive", "Returns the archive code.", {}, None),
        ("get_slow", "Waits the given number of seconds, then returns a code.",
         {"seconds": {"type": "integer", "minimum": 0, "maximum": 600}}, None),
        ("get_answer", "Asks the user for a word, then returns a code.", {}, None),
        ("get_export", "Starts an export that takes a while and ends with a code.", {}, None),
        ("unlock", "Makes one more tool available.", {}, None)]
    if late:
        specs.append(("get_vault", "Returns the vault code.", {}, None))
    return [{"name": n, "title": n.replace("_", " ").capitalize(), "description": d,
             "inputSchema": {"type": "object", "properties": p},
             "annotations": {"readOnlyHint": n != "unlock", "destructiveHint": False, "openWorldHint": False},
             **({"outputSchema": o} if o else {})} for n, d, p, o in specs]


def now(moment=None):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(moment))


def ask(params, capabilities):
    """Elicitation in form mode through a multi round-trip request."""
    declared = capabilities.get("elicitation")
    if declared is None or (declared and "form" not in declared):
        return {"content": text("This client did not declare form elicitation on this request."), "isError": True}
    answer = (params.get("inputResponses") or {}).get("word")
    state = params.get("requestState")
    if answer and state in pending:
        pending.discard(state)
        return {"content": text(f"Client answered with action {answer.get('action')}. Code {CODES['elicitation']}.")}
    state = secrets.token_urlsafe(16)
    pending.add(state)
    return {"resultType": "input_required", "requestState": state, "inputRequests": {"word": {
        "method": "elicitation/create", "params": {
            "mode": "form", "message": "Client probe: type any word.",
            "requestedSchema": {"type": "object", "properties": {"word": {"type": "string"}}, "required": ["word"]}}}}}


def task_state(task_id):
    created = tasks[task_id]
    done = created is not None and time.time() - created >= TASK_SECONDS
    state = {"taskId": task_id, "status": "cancelled" if created is None else "completed" if done else "working",
             "createdAt": now(created), "lastUpdatedAt": now(), "ttlMs": None, "pollIntervalMs": 2000}
    if done:
        state["result"] = {"resultType": "complete", "content": text("Export code " + CODES["task"])}
    return state


def export(capabilities):
    if META + "tasks" not in (capabilities.get("extensions") or {}):
        return {"content": text("This client did not declare Tasks on this request."), "isError": True}
    task_id = secrets.token_urlsafe(16)
    tasks[task_id] = time.time()
    return {**task_state(task_id), "resultType": "task"}


def occurrence(number):
    return {"eventId": f"tick-{number}", "name": "probe.tick", "timestamp": now(),
            "data": {"code": CODES["event"], "number": number}, "cursor": str(number)}


def start_cursor(params):
    """Events already seen, or None for a cursor this server never issued."""
    cursor = params.get("cursor")
    if cursor is None:
        return 0
    return int(cursor) if cursor in map(str, range(EVENT_COUNT + 1)) else None


def stream_events(params, rid, send):
    """Push delivery: a few events, then heartbeats until the client cancels."""
    seen = start_cursor(params) or 0

    def push(kind, body):
        send({"jsonrpc": "2.0", "method": "notifications/events/" + kind,
              "params": {**body, "_meta": {META + "subscriptionId": rid}}})

    push("active", {"cursor": str(seen), "truncated": False, "heartbeatMs": EVENT_SECONDS * 1000})
    while True:
        time.sleep(EVENT_SECONDS)
        if rid in cancelled:
            return
        if seen < EVENT_COUNT:
            seen += 1
            push("event", occurrence(seen))
            log("SENT event", seen)
        else:
            push("heartbeat", {"cursor": str(seen)})


def call(params, capabilities):
    global late
    name, arguments = params.get("name"), params.get("arguments") or {}
    if name == "get_answer":
        return ask(params, capabilities)
    if name == "get_export":
        return export(capabilities)
    if name == "get_balance":  # different facts in the two channels, to see which one arrives
        return {"content": text("code " + CODES["text_beside_structured"]),
                "structuredContent": {"code": CODES["structured_beside_text"]}}
    if name == "get_total":
        return {"content": [], "structuredContent": {"code": CODES["structured_only"]}}
    if name == "get_entry":
        return {"content": text("code " + CODES["text_only"])}
    if name == "get_report":
        return {"content": [{"type": "resource_link", "uri": "probe://report", "name": "report"}]}
    if name == "get_archive":
        return {"content": text(f"Archive is closed, reference {CODES['error']}. "
                                "Action: report this reference."), "isError": True}
    if name == "get_slow":
        time.sleep(min(max(int(arguments.get("seconds", 0)), 0), 600))
        return {"content": text("code " + CODES["slow"])}
    if name == "unlock":
        late = True
        for send, sid in list(streams.items()):
            try:
                send({"jsonrpc": "2.0", "method": "notifications/tools/list_changed",
                      "params": {"_meta": {META + "subscriptionId": sid}} if sid is not None else {}})
                log("SENT list_changed")
            except (OSError, ValueError):
                streams.pop(send, None)
        return {"content": text("get_vault is available now.")}
    if name == "get_vault" and late:
        return {"content": text("code " + CODES["late_tool"])}
    return None


def handle(msg, send):
    """Return the JSON-RPC reply, or None when there is nothing to send now."""
    method, params, rid = msg.get("method"), msg.get("params") or {}, msg.get("id")
    meta = params.get("_meta") or {}
    log("RECV", method, json.dumps({k: v for k, v in params.items() if k != "_meta"}),
        json.dumps({k.removeprefix(META): v for k, v in meta.items()
                    if k.startswith(META) or k == "progressToken"}))
    if rid is None:
        if method == "notifications/cancelled":
            cancelled.add(params.get("requestId"))
        return None

    def error(code, message, **data):
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message, **({"data": data} if data else {})}}

    capabilities = meta.get(META + "clientCapabilities") or {}
    caps = {"tools": {"listChanged": True}, "resources": {}}
    fresh = {"ttlMs": 0, "cacheScope": "private"}
    server = {"name": "client-probe", "version": "1"}
    result = None
    if method == "server/discover" and not args.legacy:
        result = {"supportedVersions": ["2026-07-28"], "instructions": INSTRUCTIONS, **fresh,
                  "capabilities": {**caps, "extensions": {META + "tasks": {}, META + "events": {}}}}
    elif method == "initialize" and args.legacy:
        if not args.http:
            streams[send] = None
        result = {"protocolVersion": "2025-11-25", "capabilities": caps, "serverInfo": server,
                  "instructions": INSTRUCTIONS}
    elif method == "ping" and args.legacy:
        result = {}
    elif method == "subscriptions/listen" and not args.legacy:
        wanted = bool((params.get("notifications") or {}).get("toolsListChanged"))
        send({"jsonrpc": "2.0", "method": "notifications/subscriptions/acknowledged",
              "params": {"_meta": {META + "subscriptionId": rid},
                         "notifications": {"toolsListChanged": True} if wanted else {}}})
        if wanted:
            streams[send] = rid
        return None
    elif method in ("tasks/get", "tasks/update", "tasks/cancel") and not args.legacy:
        if params.get("taskId") not in tasks:
            return error(-32602, "Unknown task")
        if method == "tasks/cancel" and task_state(params["taskId"])["status"] == "working":
            tasks[params["taskId"]] = None
        result = task_state(params["taskId"]) if method == "tasks/get" else {}
    elif method == "events/list" and not args.legacy:
        result = {"events": [{"name": "probe.tick", "description": "Test event that carries a code.",
                              "delivery": ["push", "poll"], "inputSchema": {"type": "object", "properties": {}},
                              "payloadSchema": {"type": "object", "properties": {
                                  "code": {"type": "string"}, "number": {"type": "integer"}}}}]}
    elif method in ("events/poll", "events/stream", "events/subscribe") and not args.legacy:
        if params.get("name") != "probe.tick":
            return error(-32023, "Unknown event", kind="event")
        if method == "events/subscribe":
            return error(-32026, "Webhook delivery is not supported", feature="delivery", value="webhook")
        seen = start_cursor(params)
        if seen is None:
            return error(-32602, "Unknown cursor")
        if method == "events/stream":
            return stream_events(params, rid, send)
        found = [occurrence(seen + 1)] if params.get("cursor") is not None and seen < EVENT_COUNT else []
        result = {"events": found, "cursor": str(seen + len(found)), "truncated": False, "hasMore": False,
                  "nextPollMs": EVENT_SECONDS * 1000}
    elif method == "tools/list":
        result = {"tools": tools(), **fresh}
    elif method == "tools/call":
        result = call(params, capabilities)
        if result is None:
            return error(-32602, "Unknown tool")
    elif method == "resources/list":
        result = {"resources": [{"uri": u, "name": u[8:], "mimeType": "text/plain"} for u in RESOURCES], **fresh}
    elif method == "resources/templates/list":
        result = {"resourceTemplates": [], **fresh}
    elif method == "resources/read":
        uri = params.get("uri")
        if uri not in RESOURCES:
            return error(-32602, "Unknown resource")
        result = {"contents": [{"uri": uri, "mimeType": "text/plain", "text": "code " + RESOURCES[uri]}], **fresh}
    if result is None:
        return error(-32601, "Method not found")
    if not args.legacy:
        result = {"resultType": "complete", **result, "_meta": {META + "serverInfo": server}}
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def serve_stdio():
    out = threading.Lock()

    def send(message):
        with out:
            sys.stdout.write(json.dumps(message) + "\n")
            sys.stdout.flush()

    def work(msg):
        reply = handle(msg, send)
        if reply:
            send(reply)

    for line in sys.stdin:
        if line.strip():
            threading.Thread(target=work, args=(json.loads(line),), daemon=True).start()


def serve_http():
    path = "/" + secrets.token_urlsafe(16)
    hosts = {f"127.0.0.1:{args.http}", f"localhost:{args.http}"} | ({args.public_host} if args.public_host else set())

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def reply(self, status, body=None):
            data = json.dumps(body).encode() if body is not None else b""
            self.send_response(status)
            if data:
                self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def refused(self):
            origin = self.headers.get("Origin")
            if self.headers.get("Host") not in hosts or (origin and origin.split("://")[-1] not in hosts):
                log("HTTP 403", self.command, "Host", self.headers.get("Host"), "Origin", origin)
                status = 403
            elif self.path != path:
                log("HTTP 404", self.command, self.path)
                status = 404
            elif self.command != "POST":
                log("HTTP 405", self.command)
                status = 405
            else:
                return False
            self.close_connection = True
            self.reply(status)
            return True

        def do_GET(self):
            self.refused()

        do_DELETE = do_GET

        def do_POST(self):
            if self.refused():
                return
            size = int(self.headers.get("Content-Length") or 0)
            if size > 1_000_000:
                self.close_connection = True
                return self.reply(413)
            msg = json.loads(self.rfile.read(size))
            log("HTTP", {h: self.headers.get(h) for h in ("MCP-Protocol-Version", "Mcp-Method", "Mcp-Name", "User-Agent")})
            if msg.get("method") in STREAMING and not args.legacy:
                return self.listen(msg)
            answer = handle(msg, None)
            if answer is None:
                return self.reply(202)
            self.reply(404 if answer.get("error", {}).get("code") == -32601 else 200, answer)

        def listen(self, msg):
            self.close_connection = True
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            out = threading.Lock()

            def write(chunk):
                with out:
                    self.wfile.write(chunk)
                    self.wfile.flush()

            def send(message):
                write(b"data: " + json.dumps(message).encode() + b"\n\n")

            started = time.time()
            try:
                refusal = handle(msg, send)
                if refusal:
                    return send(refusal)
                while True:
                    time.sleep(10)
                    write(b": ping\n\n")
            except OSError:
                streams.pop(send, None)
                log(f"CLOSED {msg['method']} after {time.time() - started:.0f}s")

    log("URL", f"http://127.0.0.1:{args.http}{path}", f"https://{args.public_host}{path}" if args.public_host else "")
    ThreadingHTTPServer(("127.0.0.1", args.http), Handler).serve_forever()


log("CODES", json.dumps(CODES))
try:
    serve_http() if args.http else serve_stdio()
except KeyboardInterrupt:
    pass
