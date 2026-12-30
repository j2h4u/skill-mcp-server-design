# Client Facts

Dated evidence, not protocol guarantees. Each entry states when and how it was established. An old entry means "check again", not "unsupported". "Not mentioned in the docs" is not "unsupported" either. Update the date when you recheck.

**Safe default across clients:** tools, `isError` and tool descriptions. Everything else needs a fallback. Send state through tool results.

"Probe" below means a run of [client_probe.py](#probe).

| Reaches the model? | ChatGPT | Claude connector | Claude Code | Codex | Hermes |
|---|---|---|---|---|---|
| `server.instructions` | yes | yes | first 4,096 characters | yes | **no** |
| Resources | **no** | yes | yes | yes | through extra tools |
| `structuredContent` with empty `content` | documented | not checked | yes | yes | yes |
| Both, with different facts | not checked | not checked | **`structuredContent` only** | both | both |
| New tool list without user action | **no** | new chat | on notification | **not in the same session** | on notification |

## ChatGPT

Basis: Ozon MCP server log and live chats, 2026-12-29; [OpenAI docs](https://developers.openai.com/api/docs/guides/developer-mode), read 2026-12-30.

- **Protocol:** 2026-07-28 through `server/discover`; falls back to `initialize`.
- **Resources:** the client requests `resources/list` (log, 2026-08-05), but the model said it has no way to read a URI. A list request does not prove model access. Give every resource a tool that returns the same data.
- **Tool changes:** a manual Refresh in the app settings. It did not open `subscriptions/listen` although the server declared `listChanged`.
- **Instructions:** make the first 512 characters self-contained (docs, also for Codex).
- **Events:** webhook delivery (docs).

## Claude connector (claude.ai)

Basis: Ozon MCP server log and live chats, 2026-12-29 to 2026-12-30; [Claude docs](https://claude.com/docs/connectors/building), read 2026-12-30.

- **Resources:** the model did not look for them until `server.instructions` named the URIs; then it read four directly, without `resources/list`. Resource templates were not shown to it. No resource subscriptions (docs).
- **Tool changes:** a new chat sees new descriptions, an old chat keeps the old ones. It subscribes when `listChanged` is declared and resubscribes after a break, yet re-read the list on reconnect, not on notification.
- **Tool loading:** tools may be deferred; the model then loads definitions with ToolSearch (2026-12-29).
- **Protocol:** some connections start with `initialize`, so a server that speaks only 2026-07-28 cannot answer them (docs).
- **Restart:** three attempts within 13 s, then it gave up on a 502. Have the edge hold requests during a deploy.
- **Limits** (docs, also Claude Desktop): 240 s per call, about 150,000 characters per result.

## Claude Code

Basis: probe of v2.1.358 in `-p` mode, 2026-12-30, marked (probe); otherwise [documentation](https://code.claude.com/docs/en/mcp), read the same day.

- **Protocol:** 2026-07-28 since v2.1.323; `initialize` when the server lacks `server/discover` (probe).
- **Text next to `structuredContent` never reaches the model** (probe). Put every fact in `structuredContent`.
- **Resources:** reads a URI named in instructions and follows a `resource_link` (probe). Users can also mention `@server:uri`.
- **Tool loading:** with tool search only names and instructions load at start. `_meta["anthropic/alwaysLoad"]` on a tool loads its full definition at start.
- **Truncation:** instructions (probe) and descriptions loaded upfront at 4,096 characters; descriptions found through search at 16,384.
- **Results:** text over 50,000 characters goes to a file. A tool raises this with `_meta["anthropic/maxResultSizeChars"]`, up to 500,000. The user controls `MAX_MCP_OUTPUT_TOKENS`.
- **Timeouts belong to the client.** Per call about 28 h by default (`MCP_TOOL_TIMEOUT` or per-server `timeout`). Idle without progress: 30 min on stdio, 5 min on HTTP. Calls over 2 min move to the background in the main conversation.
- **Tasks:** v2.1.304 or later on 2026-07-28. The declaration differs between requests: `-p` tool calls omitted it while other requests carried it (probe).
- **Notifications:** opens `subscriptions/listen` for `toolsListChanged`, and the model could call a tool added mid-session (probe, stdio and HTTP). Interactive sessions refresh tools, prompts and resources; `-p` and the Agent SDK refresh only tools.
- **Elicitation:** form and URL modes declared (probe); shown in interactive sessions. **Prompts** are slash commands.
- **`title`:** not shown in tool calls as of v2.1.148 (2026-05-22).
- **Events:** experimental, not for claude.ai connectors.

## Codex

Basis: probe of CLI 0.180.0 in `exec` mode, 2026-12-30, marked (probe); [documentation](https://developers.openai.com/codex/mcp), read the same day.

- **Protocol:** 2026-07-28; falls back to `initialize` with 2025-06-18 (probe).
- **Instructions:** about 6,000 characters arrived uncut (probe). The model located them in each tool's description, so long instructions may be paid for once per tool.
- **Results:** the model sees `content` and `structuredContent` (probe). A full text copy is paid for twice.
- **Resources:** `list_mcp_resources` and `read_mcp_resource` tools; follows a `resource_link` (probe).
- **Declared:** elicitation in form and URL modes. **Not declared:** Tasks. It did not open `subscriptions/listen`, and a tool added mid-session stayed unavailable (probe).
- **Timeout:** 300 s per call by default in the v0.180.0 source; a 75 s call completed (probe). The docs still say 60 s. `tool_timeout_sec` changes it.

## Hermes Agent

Basis: code of a fork, 2026-12-27; not probed.

- **Instructions are not passed to the model.** Keep everything important in tool descriptions.
- **Resources and prompts** appear as extra tools per server: `list_resources`, `read_resource`, `list_prompts`, `get_prompt`.
- **Results:** drops `structuredContent` when a text block repeats the same JSON; otherwise passes both.
- **Notifications:** refreshes on `tools/list_changed`, ignores changes to prompts and resources.
- **Input requests:** completes `input_required` round trips. **Timeout:** 300 s per call by default.
- **Events:** optional, webhook delivery, built on an early draft.

## Claude Desktop

Basis: raw protocol log and probes with mcp-server-ozon, 2026-04-28, before MCP 2026-07-28. Overdue for a recheck; current docs give the limits listed under Claude connector.

- Shows a tool's `title` in its "Claude is using…" line.
- Tools, resources and prompts worked; `tools/list` was requested on every connection.
- `elicitation`, `sampling`, `roots`, `completions` were not declared.
- Log notifications never reached the model. No `progressToken` was sent, so progress had no recipient.
- One slow call lost its socket after about 26 s while the server kept working. A single observation, now contradicted by the documented 240 s. After a reconnect a "busy, retry in N s" error was visible and useful.
- Rejected `anyOf: [T, null]` inputs and intercepted `get_me`. Claude Code 2.1.358 and Codex 0.180.0 accepted such an input (probe, 2026-12-30).

## Other clients

No recorded facts. Read the client's MCP documentation, then probe.

## Probe

Clients support current standards in fragments, and their docs lag. When a design decision depends on client behavior and this file has no recent entry, test the client instead of guessing.

[`client_probe.py`](../scripts/client_probe.py) puts a random code in every channel and logs every request. A log line proves what the client did; a code in the answer proves what the model saw. The model's own account of its capabilities proves nothing.

1. **Attach it for one run**, without editing the client's saved configuration: `claude -p --strict-mcp-config --mcp-config FILE …`, `codex exec -c 'mcp_servers={…}' …`. Use a fresh conversation and forbid local files and shell, or the agent can read the log.
2. **Ask** for every tool except `get_slow`, the note, what the report points to, then `unlock` and the tool it adds, and all marks from the guidance and descriptions. Leave out `get_answer` and `get_export` unless you test those features. Ask for exact codes and for what could not be obtained.
3. **Compare** the answer with the `CODES` line, then read the log for protocol version, declared capabilities, subscriptions and `resources/read`.
4. **Repeat what matters:** `--legacy` for the old handshake, `get_slow` for timeouts, a prompt that does not name the feature to see whether the model finds it unaided.
5. **Test newer features one at a time**, in an interactive session, since clients often switch them off elsewhere:
   - Elicitation: `get_answer` asks for a word. Try accept, decline and cancel; the result names the action.
   - Tasks: `get_export` finishes after 10 s. A refusal means the client did not declare Tasks *on that call*; look for `tasks/get` in the log.
   - Events: ask to subscribe to `probe.tick`. It sends three events by push or poll. An `events/subscribe` request in the log means the client wants a webhook, which the probe refuses.
   - Check first whether the feature needs a flag, plan or mode. Its absence without that check proves nothing.
6. **Cloud clients** need a public address: `--http PORT --public-host NAME` behind a TLS tunnel. The probe itself listens only on loopback; the tunnel publishes it with no real authorization, just a random path. Get the user's approval first, forward that port alone, and close the tunnel right after. Do not copy this setup for a server that holds anything.
7. **Record** the date, client version, run mode and basis here.

Not covered: URL-mode elicitation, input requests inside a task, webhook events, server-initiated elicitation of older revisions, OAuth.
