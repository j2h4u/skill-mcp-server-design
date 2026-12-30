# Tool Design

## Surface

- * **Outcome, not endpoint.** Each tool completes a user goal. Orchestration, filtering and normalization live inside it. `track_latest_order(email)` replaces `get_user` → `list_orders` → `get_status`. A 1:1 endpoint map is the main smell.
- **One server, one job**, stated in one sentence.
- `[ours]` **Expose the 20%** of the API that serves most real requests.
- * `[ours]` **More than 10 primary tools is a signal, not a cap.** Justify the 11th in one sentence; if two justifications collapse into one, merge. Reasonable exceptions: prefixed domains within one server with at most 10 each (not servers merged by a gateway), sets limited by authorization, or measured selection accuracy. Basis: GitHub Copilot went from 40 to 13 tools with +2–5 pp success ([Nov 2025](https://github.blog/ai-and-ml/github-copilot/how-were-making-github-copilot-smarter-with-fewer-tools/)).
- **Deferred loading changes the cost, not the confusion.** Clients with tool search load definitions on demand, so findability matters more than count: a distinct name, the user's own words at the start of the description, no near-duplicates. Anthropic suggests it from 10 tools or 10K tokens of definitions; MCP guidance, from 1–5% of the context window ([Anthropic](https://www.anthropic.com/engineering/advanced-tool-use), [MCP](https://modelcontextprotocol.io/docs/2026-07-28/develop/clients/client-best-practices), read 2026-12-30). Relax the 10-tool signal only if every target client [defers loading](clients.md).
- **Secondary tools** (diagnostics, a polling tool, `submit_feedback`) do not count toward the 10, but still appear in `tools/list` and cost context.
- **Split** when modes differ in trigger, in read vs write, or in result shape. **Merge** when a parameter only filters the same operation.
- **Primitive.** Acts, computes, or needs arguments → tool. Read-only state with a stable address → [resource](#resources-and-prompts). A workflow the user starts by name → prompt.

## Names and descriptions

- `[ours]` `verb_noun` in `snake_case`, `^[a-z0-9_]{1,64}$`. The spec allows more, so a wider name is a convention finding, not a violation.
- Domain nouns, never `get_data` or `run_query`. Prefix the service when several servers meet: `asana_search`.
- `[client]` Avoid client meta-operations: Claude Desktop intercepted `get_me`; `get_my_account` worked.
- `[ours]` Top-level `title` on every tool: 1–3 words of product language in sentence case, not a reformatted name. Skip when no target client shows it.
- * **Description is a prompt.** When to call, including proactive triggers; what it does; when not to use it; which tool must run first. State parameter meaning, result fields, units, truncation and the default side effect.
- **What moves selection:** assertive triggers ("use proactively whenever…"), a service prefix, descriptions distant from each other. Labels like `[primary]` do not. Basis: Faghih et al. 2025, [arXiv:2505.18135](https://arxiv.org/abs/2505.18135).
- `[ours]` Aim for 80–200 tokens. Overflow means two jobs in one tool, unclear parameters, or reference material (catalogs, query syntax, limits) that belongs in a resource or a separate tool, whichever every target client can read.

## Annotations

Set `readOnlyHint`, `destructiveHint`, `idempotentHint` and `openWorldHint` explicitly and truthfully. Never understate a write to skip a client's confirmation.

- Defaults are worst-case. An additive write without `destructiveHint: false` is announced as destructive.
- `openWorldHint` is about what the call reaches, not where the data came from: `false` when it touches only the server's own storage, even a mirror of external data.
- `idempotentHint` means a repeated call has no *additional effect*, not that it returns the same result. It and `destructiveHint` apply only to tools that write.
- * Hints are not access control. Enforce on the server.

## Inputs

- * No untyped `dict` or `object` without `properties`: the model invents keys.
- * **Reject unknown arguments with an error.** Otherwise a misnamed `from` is ignored and the agent trusts data for the wrong dates. Official Python `mcp` 2.4.1 drops them silently and publishes no `additionalProperties: false` (run 2026-12-30).
- `[ours]` At most one level of typed nesting. For three fields or fewer prefer flat names: `filter_from`, `filter_status`.
- Closed sets are enums. Optional means useful behavior when omitted, not a nullable required field.
- IDs, dates, limits and ambiguous strings carry a description, pattern or example.
- Optional input that needs clarifying: elicit it when the client declares elicitation, instead of listing every condition in the description. The tool must also work without it.
- Trim strings and reject blank ones; `min_length=1` accepts `"   "`.
- **Inspect the emitted schema, not the source.** SDKs rewrite schemas. FastMCP dropped `additionalProperties: false` from input and output schemas until v2.14.6. `[client]` Claude Desktop rejected inputs shaped `anyOf: [T, null]`: emit plain `T` without `default: null`. FastMCP does this for inputs since v2.13.0; the TypeScript SDK (noted 2026-05-24) and official Python `mcp` 2.4.1 (run 2026-12-30) do not. A finding only when Claude Desktop is a target. Nullable *output* fields caused no known rejection, but were barely tested.

## Results

- Declare `outputSchema` for data an agent will extract from. Clients that call tools from code turn it into return types; without it the script guesses. Such scripts loop and run calls in parallel, so reads must stand up to that, with the same shape on every call. Plain text suits narratives and confirmations.
- * `[spec]` With `outputSchema`, every successful call returns conforming `structuredContent`. Any JSON value is allowed, not only an object. The draft exempts `isError` results explicitly (read 2026-12-30).
- `[ours]` **`structuredContent` without a text copy of it.** `content` stays empty unless it carries images or `resource_link`. Agents work better with structure, and a text copy is paid for twice. This deviates from a `[spec]` SHOULD (repeat the JSON in a text block), so record it. First confirm that every target client shows `structuredContent` to the model, from [client facts](clients.md) or a [probe](clients.md#probe); add text only for one that does not. `isError` results still explain themselves in text. Never put a fact only in the text beside it: [some clients](clients.md) drop that text.
- **Measure the actual response.** Compact JSON; for long uniform series, column names once and then rows. Keep units, values and missing-data reasons, and confirm agents still extract the facts.
- * **Bound every list.** Hard cap, "N more" and an opaque cursor. Cap the product of inputs, such as points × days, not each alone; the error says how to split the call. A cursor from another query is an explicit error, never silently wrong data.
- **Files and images.** Judging the picture itself → image content, downscaled. Needing its facts → extracted text or fields. Large or addressable → `resource_link`. Client cannot follow links → short-lived signed URL, which is a secret while it lives. State type and size before the agent commits to a download, and cap both.
- * **Say what the data is worth.** None, unknown, not loaded, stale and failed are different results. Give the age and source of cached data. A partial answer names what is missing where the agent will read it, never only in a log. It is not `isError` while the rest is usable.

## Errors

- * `[spec]` Validation, API and business failures return `isError: true` so the model can correct itself. JSON-RPC errors are for malformed requests and unknown tools.
- * **Actionable:** what failed, safe field-level detail or correlation ID, then `Action:` with the next step. "Entity 12345 not found. Action: call `list_dialogs` for valid IDs."
- Never pass through a bare "Bad Request". Say when the backend is down and how to restore it. Redact secrets and tenant data.

## Writes

- * Anything that spends, publishes, deletes, changes permissions or reaches outside defaults to draft, paused or dry-run. Activation is explicit: a parameter, a separate tool or a token from the preview. These stop mistakes, not injection: the model controls all three. If untrusted content can reach the agent, a person confirms outside the model, through the client's approval prompt or elicitation.
- Small batches by default; never "all tenants".
- The implementation enforces safety. The description only announces it.
- A lost response leads to a repeated call: make writes idempotent or detect duplicates.

## Resources and prompts

- **A resource beats a tool** when the content has a stable URI, is read whole, and benefits from caching, change notifications or being attached by the user: account state, a guide, a catalog. Some models read resources unaided once instructions name the URI, so "the model decides" is not by itself a reason for a tool.
- * `[client]` **Never the only path.** If any target client hides resources from the model, a tool returns the same data. The same goes for prompts: keep the workflow doable from descriptions and instructions.
- Name important URIs in instructions. `[client]` Do not count on the model seeing resource templates.
- * `[spec]` Validate every URI; block traversal in file-backed ones. Check access on read, not only in the list.
- * `[spec]` Missing resource → error `-32602`, never empty `contents`.
- * `[spec]` `cacheScope: "public"` lets a client reuse the result under another token. Anything that depends on the caller is `private`, on every page of the list.
- `ttlMs` states how long stale data is acceptable; `0` when unsure.
- Completions leak: suggest only values this caller may see. At most 100 per response.

## Long operations

Choose by p95 duration, not the best case. `[ours]` The 20 s limit is about people and agents waiting, not a client cutoff: known defaults are [240 s or more](clients.md).

| p95 | Pattern |
|---|---|
| < 2 s | Synchronous |
| 2–20 s | Synchronous; check target client timeouts and say it is slow |
| > 20 s | Return a handle |

- **Tasks extension.** Offer it per request. Only when the request declares `io.modelcontextprotocol/tasks` may the server answer `resultType: "task"`; the client then uses `tasks/get`, `tasks/update` and `tasks/cancel`. `[spec]` Never send a task to a client that did not declare it, and persist the task before returning its ID.
- **Fallback for everyone else.** The submit tool only enqueues and returns `{id, status: "working"}`; a second tool returns state until terminal. The agent must be told to poll.

## Changing the tool list

- Return tools in a stable order: clients cache prompts by it.
- Declare `listChanged` only if the server will really send it. Send it on listening streams that asked for it.
- Never depend on delivery. A tool a workflow needs is registered from the start.
- * Diff the [surface snapshot](verification.md#surface-snapshot) before every release and dependency update.
- * For published servers, any change to name, title, schema, annotation or description is a surface change: at least a minor version, never a patch, and a major one for renames and removals; put it in the changelog; never make it silent. A tool that changes after the user approved it looks like an attack (rug pull).
