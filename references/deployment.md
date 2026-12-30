# Transport and Deployment

## Transport

Who starts the server?

| Shape | Transport | Authorization |
|---|---|---|
| The client launches a subprocess | stdio | Process boundary |
| Private network, one user | Streamable HTTP | A token, even on a private network |
| Several servers behind a shared edge | Streamable HTTP on a private network | OAuth at the edge, plus a token from the edge to each backend |
| Remote or external users | Streamable HTTP over TLS | OAuth 2.1 per principal, narrow scopes, audience-bound tokens (RFC 8707) |

- * `[spec]` stdio: `stdout` is JSON-RPC only. Probe: `srv </dev/null >out 2>/dev/null & p=$!; sleep 1; kill $p; wc -c <out` prints 0.
- * `[ours]` **No token → loopback or Unix socket only.** On any other address a server without a token refuses to start and says how to fix it. No opt-out: a Docker network and a position behind the edge do not count as authorization.
- * TLS wherever traffic leaves the host.
- * `[spec]` Reject an invalid `Origin` with 403. `[ours]` Validate `Host` too: it is the main DNS rebinding defense, and the transport spec does not mention it.
  - **SDK trap** (observed by 2026-05): FastMCP protected only a loopback bind; `0.0.0.0` disabled the check, and changing `host` after construction left the old allow-list ([graphiti#1205](https://github.com/getzep/graphiti/issues/1205)). Check your SDK version.
  - Probe the deployed address with a foreign `Origin`, then a foreign `Host`. Both must return 403.

## Shared edge and gateway

Edge: TLS, OAuth, protected-resource metadata. Backend: domain tools, domain credentials, input validation. Outer OAuth does not make arguments trustworthy.

- * Ingress points only at the edge. Verify that an unauthenticated request gets 401, an authorized one reaches the backend, and no backend, catalog or health port is public.
- * The edge allow-lists accounts. A successful login at the identity provider is not permission.
- The edge's configured external URL equals the URL clients use, or OAuth discovery breaks.
- Backends share a private network and publish no host ports. A backend bound to loopback inside its container is unreachable from the edge.
- The proxy must not buffer responses on the MCP path. Traefik buffering held back subscription acknowledgements and pings, and the client dropped the stream after 25–30 s (2026-11-09).
- Edge, tunnel and client timeouts all exceed the slowest synchronous tool.

An aggregating gateway merges servers behind one endpoint. It does not reduce the tool surface:

- It must preserve `title`, annotations, `outputSchema` and `structuredContent`; compare `tools/list` before and after it. Expect it to drop `server.instructions`.
- Curate by audience or workflow. The tool-count signal applies to the merged list, and prefixes do not excuse it: split endpoints first. Generic names such as `search` collide.
- * Access to the Docker socket makes the gateway root on the host. Avoid it, and never give it to backends.
- Expose servers separately when their OAuth flow, user groups, latency or tool count differ.

## Daemon and on-demand server

Only for a resource too expensive to recreate per request: a persistent connection, a loaded model. The daemon owns the resource and a Unix socket; the client starts a disposable stdio adapter.

- Remove a stale socket before `bind()`.
- The adapter reads stdin until the client closes it.
- Adapter crash leaves the daemon alive. Daemon failure gives one actionable error per call, never a raw socket exception.
- **`stderr` is silent too:** it goes to the client, where the operator never looks. The adapter sends its logs to the daemon over the socket.
