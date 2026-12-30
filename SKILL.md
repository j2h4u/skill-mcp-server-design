---
name: mcp-server-design
license: LICENSE.md
description: >-
  This skill should be used when the user asks to "design an MCP server", "audit an MCP server",
  "review MCP tools", "add MCP tool", "improve tool descriptions", "design tool surface",
  "add submit_feedback tool", "review tool schema", mentions "MCP transport", "tool annotations",
  "mcp stdio", "MCP Resources", "MCP Prompts", or is designing, reviewing, or auditing any MCP server.
  Covers design philosophy, tool naming, parameter schemas, agent UX, feedback channel,
  transport, security, and client compatibility. NOT for hands-on implementation from scratch
  (use mcp-builder for that).
---

# MCP Server Design

An MCP server is a UI for agents, a Backend for Frontend (BFF, Sam Newman) whose frontend is a model. It is not an API wrapper. User goal → tool surface → contract → proof with a real client. For SDK setup and scaffolding use [`mcp-builder`](https://github.com/anthropics/skills/tree/main/skills/mcp-builder).

## Reading the rules

- `*`: failure is HIGH when the rule applies, whatever its other tags. Lower it only with a stated reason.
- `[spec]`: MCP 2026-07-28 requirement. The specification wins over this skill.
- `[ours]`: opinion from a few production servers. A default to challenge, never a protocol requirement.
- `[client]`: dated observation. Recheck in [clients.md](references/clients.md) before relying on it.
- Untagged: ordinary engineering judgement.

## What changed under you

Your memory of MCP is probably older than [2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28/changelog). Check these against the spec before designing or reporting a violation.

| Remembered | Now |
|---|---|
| `initialize` handshake, `Mcp-Session-Id` | Removed. Every request carries version and client capabilities in `_meta`; servers MUST implement `server/discover`. Cross-call state is an explicit handle passed as a tool argument: bound to the principal, unguessable, checked on every call, with a stated lifetime. |
| Lists vary per session | `*/list` MUST NOT vary per connection. Tools MAY vary by the authorization on the request. |
| HTTP routing headers are optional | `MCP-Protocol-Version` and `Mcp-Method` on every POST, plus `Mcp-Name` for `tools/call`, `resources/read`, `prompts/get`. The server rejects headers that disagree with the body. A tool parameter marked `x-mcp-header` is also mirrored by clients into an `Mcp-Param-{Name}` header for routing, where proxies can log it: never mark a secret. |
| HTTP GET stream, `resources/subscribe`, broadcast notifications | Only what a client requested on its [`subscriptions/listen`](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/subscriptions) stream. |
| `Last-Event-ID` resumption | Removed. A broken stream loses the request; a retry is a new call and repeats side effects, so [writes must tolerate it](references/tool-design.md#writes). |
| A dropped HTTP connection is not a cancellation | It is: closing the response stream cancels the request. On stdio the client sends `notifications/cancelled`. |
| Progress whenever useful | Only when the request carried a `progressToken`, on that request's stream, with a strictly rising value. |
| Results are bare payloads | Every result has `resultType`. `server/discover`, all lists and `resources/read` also need `ttlMs` and `cacheScope`. |
| `-32002` resource not found; `-32042` URL elicitation | Not found is `-32602`. The `-32042` error is gone, URL mode itself stays. New, all with HTTP 400: `-32020` headers missing or disagree with the body, `-32021` client capability missing, `-32022` unsupported version (lists the supported ones). Unknown method other than `initialize`: HTTP 404 with `-32601`. GET or DELETE: 405. |
| Server-initiated elicitation | Multi Round-Trip Requests: return `input_required`, the client retries with answers. |
| Sampling, Roots, MCP Logging | [Deprecated entirely](https://modelcontextprotocol.io/specification/2026-07-28/deprecated), not just their old flow. Call a model API directly; take paths as parameters; log to stderr or OpenTelemetry. |
| Core Tasks (SEP-1686), `tasks/result`, `execution.taskSupport` | [Tasks extension](https://github.com/modelcontextprotocol/ext-tasks/blob/main/specification/2026-07-28/tasks.md) (SEP-2663): see [long operations](references/tool-design.md#long-operations). |
| HTTP+SSE transport | Deprecated. Use stdio or Streamable HTTP. |

[Extensions](https://modelcontextprotocol.io/extensions/overview), stages as of 2026-12-30. Stable: Apps, OAuth client credentials, enterprise-managed authorization. Beta: Tasks (heading to core), Skills, Events, Server Cards. Events report upstream changes; Tasks track work the client started. Every extension needs a fallback for clients that do not declare it.

Support older revisions only for clients you actually target. A server without them names its supported versions in the error to `initialize`: an old client can show nothing else. A client or proxy that speaks both must [detect the era](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning) by the error body, never by status code alone.

## Design

0. **Is MCP the right shape?** `[ours]` Agents on the same host often need only a CLI and a skill. MCP earns its cost with remote or closed clients, shared authorization, or a typed contract across several clients. Our host works this way: local agents use the CLI, remote clients use MCP.
1. **Goals → surface.** Take real user requests. Name the target clients. Apply [tool-design.md](references/tool-design.md).
2. **Clients → constraints.** Design for what every target client supports, from [clients.md](references/clients.md). No recent entry for a behavior you depend on → [probe the client](references/clients.md#probe). Record each fallback.
3. **Boundary → deployment.** Transport and topology from [deployment.md](references/deployment.md); threats from [security-threats.md](references/security-threats.md).
4. **Behavior → evidence.** Instructions, agent trials and feedback from [agent-ux.md](references/agent-ux.md); usage records and health from [observability.md](references/observability.md); tests and release gates from [verification.md](references/verification.md).

Deliver: tool inventory with the user goal behind each tool, schemas, error and write behavior, client matrix with fallbacks, transport and authorization choice, open questions, and rejected alternatives with reasons.

## Audit

1. **Inventory what the server emits.** Use a real client's `tools/list`, instructions and actual results; an SDK client running in the same process will do, but proves nothing about transport or proxies. Source code alone hides SDK rewriting. State what could not be run.
2. **Walk every rule** in the reference files. Mark each section pass, fail or not applicable, with the reason. Usage-data rules need at least 30 days of production calls; without them mark only those rules not applicable. A missing usage log is itself a finding: HIGH in production, LOW before real traffic. In production a log that misses some calls or keeps under 30 days is MEDIUM: the review still works, with gaps.
3. **Prove each finding.** Give file:line or captured output, a concrete failing scenario and the smallest fix. Name the basis: spec section, dated client fact or `[ours]`. An `[ours]` mismatch without `*` is a finding only when it causes harm here.
4. **Report** HIGH, MEDIUM and LOW findings, section coverage, unverified claims and what was not inspected. No findings in a section is a valid result; an unreported section is not.

An audit or design alone does not authorize changes to the server.

## Independent review

Follow the [independent workflow](references/independent-workflow.md) when deciding how tools divide responsibilities, what callers may do, or which client contracts must be preserved. Work solo on lookups and wording edits that preserve the contract.
