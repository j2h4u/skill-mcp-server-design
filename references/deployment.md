# Transport and Deployment

## Transport

Who starts the server?

| Shape | Transport | Authorization |
|---|---|---|
| The client launches a subprocess | stdio | Process boundary |
| Private network, one user | Streamable HTTP | A token, even on a private network |
| Several servers, remote clients | Streamable HTTP on a private network, one public path per server behind a [shared edge](#shared-edge) | OAuth at the edge, each token bound to one server's resource, plus a token from the edge to each backend |
| Remote or external users | Streamable HTTP over TLS | OAuth 2.1 per principal, narrow scopes, audience-bound tokens (RFC 8707) |

- * `[spec]` stdio: `stdout` is JSON-RPC only. Probe: `srv </dev/null >out 2>/dev/null & p=$!; sleep 1; kill $p; wc -c <out` prints 0.
- * `[ours]` **No token → loopback or Unix socket only.** On any other address a server without a token refuses to start and says how to fix it. No opt-out: a Docker network and a position behind the edge do not count as authorization. The disposable [client probe](clients.md#probe) follows its own steps because it holds no data and performs no actions.
  - Compare tokens in constant time; answer 401 without a valid one.
  - Socket mode `0600` in a `0700` directory.
- * TLS wherever traffic leaves the host.
- * `[spec]` Reject an invalid `Origin` with 403, token or not. `[ours]` Validate `Host` too, above all on loopback without a token: it is the main DNS rebinding defense, and the transport spec does not mention it.
  - **SDK trap** (observed by 2026-05): FastMCP protected only a loopback bind; `0.0.0.0` disabled the check, and changing `host` after construction left the old allow-list ([graphiti#1205](https://github.com/getzep/graphiti/issues/1205)). Check your SDK version.
  - Probe the deployed address with a foreign `Origin`, then a foreign `Host`. The first must return 403; the second must be refused with any 4xx.

## Shared edge

`[ours]` Default for several servers: one login and one TLS entry, but **a separate path and MCP endpoint per server**. We moved to an aggregating gateway for the single login, then back: it dropped `server.instructions`, and the edge gives the same login without merging anything.

Edge: TLS, OAuth, protected-resource metadata per path. Backend: domain tools, domain credentials, input validation. Outer OAuth does not make arguments trustworthy.

- * A token issued for one server's resource opens only that server.
- * The edge-to-backend token names the edge, not the user. A backend with per-user data also needs the user's identity from the edge in a form it can verify; the edge drops identity headers sent by the client.

- * Ingress points only at the edge. Verify that an unauthenticated request gets 401, an authorized one reaches the backend, and no backend, catalog or health port is public.
- * The edge allow-lists accounts. A successful login at the identity provider is not permission.
- The edge's configured external URL equals the URL clients use, or OAuth discovery breaks.
- Backends share a private network and publish no host ports. A backend bound to loopback inside its container is unreachable from the edge.
- The proxy must not buffer responses on the MCP path. Traefik buffering held back subscription acknowledgements and pings; `claude-code/2.1.317` dropped the stream after 25–30 s, presumably for that reason (2026-11-09).
- Edge, tunnel and client timeouts all exceed the slowest synchronous tool.
- Hold requests while a backend restarts (ours: up to 45 s). [Some clients](clients.md#claude-connector-claudeai) give up on a 502 within seconds.

## Aggregating gateway

Merges servers behind one endpoint. Choose it only when a client can hold a single connection. It does not reduce the tool surface:

- It must preserve `title`, annotations, `outputSchema` and `structuredContent`; compare `tools/list` before and after it. Expect it to drop `server.instructions`.
- Curate by audience or workflow. The tool-count signal applies to the merged list, and prefixes do not excuse it: split endpoints first. Generic names such as `search` collide.
- * Access to the Docker socket makes the gateway root on the host. Avoid it, and never give it to backends.

## Daemon and on-demand server

Only for a resource too expensive to recreate per request: a persistent connection, a loaded model. The daemon owns the resource and a Unix socket; the client starts a disposable stdio adapter.

- Ship the daemon and adapter together. The daemon rejects unknown request fields instead of ignoring them.
- Remove a stale socket before `bind()`.
- The adapter reads stdin until the client closes it.
- Adapter crash leaves the daemon alive. Daemon failure gives one actionable error per call, never a raw socket exception.
- **`stderr` is silent too:** it goes to the client, where the operator never looks. The adapter sends its logs to the daemon over the socket.
