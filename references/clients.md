# Client Facts

Dated evidence, not protocol guarantees. Each entry states when and how it was established. An old entry means "check again", not "unsupported". "Not mentioned in the docs" is not "unsupported" either. Update the date when you recheck.

**Safe default across clients:** tools, `isError` and tool descriptions. Treat instructions, resources, prompts, elicitation, Tasks and notifications as improvements with a fallback. Send state through tool results.

## Claude Code

Basis: [documentation](https://code.claude.com/docs/en/mcp), read 2026-12-30. Not probed.

- **Protocol:** 2026-07-28 since v2.1.323, for servers that support it; older handshake otherwise.
- **Tool loading:** with tool search only names and instructions load at start. `_meta["anthropic/alwaysLoad"]` on a tool opts out.
- **Truncation:** instructions and descriptions loaded upfront at 4,096 characters; descriptions found through search at 16,384.
- **Results:** text over 50,000 characters goes to a file. A tool raises this with `_meta["anthropic/maxResultSizeChars"]`, up to 500,000. The user controls `MAX_MCP_OUTPUT_TOKENS`.
- **Timeouts belong to the client.** Per call about 28 h by default (`MCP_TOOL_TIMEOUT` or per-server `timeout`). Idle without progress: 30 min on stdio, 5 min on HTTP. Calls over 2 min move to the background in the main conversation.
- **Tasks:** v2.1.304 or later on 2026-07-28; depends on session type, so follow the declaration in each request.
- **Notifications:** reopens the listening stream. Interactive sessions refresh tools, prompts and resources; `-p` and the Agent SDK refresh only tools.
- **Resources** by `@server:uri` mention or a resource-reading tool. **Prompts** as slash commands. **Elicitation** in interactive sessions; form and URL modes are declared.
- **`title`:** not shown in tool calls as of v2.1.148 (2026-05-22).
- **Events:** experimental, not for claude.ai connectors.

## Claude Desktop

Basis: raw protocol log and probes with mcp-server-ozon, 2026-04-28, before MCP 2026-07-28. Overdue for a recheck.

- Shows a tool's `title` in its "Claude is using…" line.
- Tools, resources and prompts worked; `tools/list` was requested on every connection.
- `elicitation`, `sampling`, `roots`, `completions` were not declared.
- Log notifications never reached the model. No `progressToken` was sent, so progress had no recipient.
- One slow call lost its socket after about 26 s while the server kept working. A single observation, and the reason for the 20 s threshold. After a reconnect a "busy, retry in N s" error was visible and useful.
- Rejected `anyOf: [T, null]` inputs and intercepted `get_me`.

## Other clients

No recorded facts. Read the client's MCP documentation, then probe.

## Probe

Ask a neutral question in a new conversation, without naming the feature. Compare the answer with the server log. A model's own account of its capabilities is not evidence.
