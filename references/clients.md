# Client Facts

Dated evidence, not protocol guarantees. Each entry states when and how it was established. An old entry means "check again", not "unsupported". "Not mentioned in the docs" is not "unsupported" either. Update the date when you recheck.

**Safe default across clients:** tools, `isError` and tool descriptions. Everything else needs a fallback. Send state through tool results.

"Probe" below means a stdio test server with a unique code in each channel, checked against its request log.

| Reaches the model? | ChatGPT | Claude connector | Claude Code | Codex | Hermes |
|---|---|---|---|---|---|
| `server.instructions` | yes | yes | first 4,096 characters | yes | **no** |
| Resources | **no** | yes | yes | yes | through extra tools |
| `structuredContent` with empty `content` | documented | not checked | yes | yes | yes |
| Both, with different facts | not checked | not checked | **`structuredContent` only** | both | both |
| New tool list without user action | **no** | new chat | on notification | not checked | on notification |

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
- **Protocol:** some connections start with `initialize`, so a server that speaks only 2026-07-28 cannot answer them (docs).
- **Restart:** three attempts within 13 s, then it gave up on a 502. Have the edge hold requests during a deploy.
- **Limits** (docs, also Claude Desktop): 240 s per call, about 150,000 characters per result.

## Claude Code

Basis: probe of v2.1.358 in `-p` mode, 2026-12-30, marked (probe); otherwise [documentation](https://code.claude.com/docs/en/mcp), read the same day.

- **Protocol:** 2026-07-28 since v2.1.323; `initialize` when the server lacks `server/discover` (probe).
- **Text next to `structuredContent` never reaches the model** (probe). Put every fact in `structuredContent`.
- **Resources:** reads a URI named in instructions and follows a `resource_link` (probe). Users can also mention `@server:uri`.
- **Tool loading:** with tool search only names and instructions load at start. `_meta["anthropic/alwaysLoad"]` on a tool opts out.
- **Truncation:** instructions (probe) and descriptions loaded upfront at 4,096 characters; descriptions found through search at 16,384.
- **Results:** text over 50,000 characters goes to a file. A tool raises this with `_meta["anthropic/maxResultSizeChars"]`, up to 500,000. The user controls `MAX_MCP_OUTPUT_TOKENS`.
- **Timeouts belong to the client.** Per call about 28 h by default (`MCP_TOOL_TIMEOUT` or per-server `timeout`). Idle without progress: 30 min on stdio, 5 min on HTTP. Calls over 2 min move to the background in the main conversation.
- **Tasks:** v2.1.304 or later on 2026-07-28. The declaration differs between requests: `-p` tool calls omitted it while other requests carried it (probe).
- **Notifications:** opens `subscriptions/listen` for `toolsListChanged` (probe). Interactive sessions refresh tools, prompts and resources; `-p` and the Agent SDK refresh only tools.
- **Elicitation:** form and URL modes declared (probe); shown in interactive sessions. **Prompts** are slash commands.
- **`title`:** not shown in tool calls as of v2.1.148 (2026-05-22).
- **Events:** experimental, not for claude.ai connectors.

## Codex

Basis: probe of CLI 0.180.0 in `exec` mode, 2026-12-30, marked (probe); [documentation](https://developers.openai.com/codex/mcp), read the same day.

- **Protocol:** 2026-07-28; falls back to `initialize` with 2025-06-18 (probe).
- **Instructions:** about 6,000 characters arrived uncut (probe). The model located them in each tool's description, so long instructions may be paid for once per tool.
- **Results:** the model sees `content` and `structuredContent` (probe). A full text copy is paid for twice.
- **Resources:** `list_mcp_resources` and `read_mcp_resource` tools; follows a `resource_link` (probe).
- **Declared:** elicitation in form and URL modes. **Not declared:** Tasks. It did not open `subscriptions/listen` (probe).
- **Timeout:** 60 s per call by default, the shortest documented here; `tool_timeout_sec` changes it (docs).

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

Ask a neutral question in a new conversation, without naming the feature. Compare the answer with the server log. A model's own account of its capabilities is not evidence.
