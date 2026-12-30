# Agent UX

## `server.instructions`

- **Contents:** domain and authority, named multi-step workflows, stable context hints, recovery hints. Parameter docs belong to tools; changing data belongs to results.
- `[ours]` Start minimal. Add a directive only after an observed wrong decision. Steady growth usually means a missing tool. Omit the field when there is nothing to say.
- `[ours]` One workflow per line with an ALL-CAPS label: `SEARCH THEN READ: search_messages finds hits; list_messages(anchor_message_id=…) reads context`.
- `[ours]` Build at startup: add active limits and, on a single-principal server only, the connected account. Still start when that lookup fails.
- * **Never the only copy of a critical rule.** Gateways may drop instructions and clients may cut them. Keep the rule recoverable from descriptions, schemas, errors or results.
- When the server has resources, name their URIs and the fallback tool near the start: some models read a resource only when told it exists.
- Put the most important words first, self-contained within 512 characters: clients truncate, and tool search relies on them.

## Agent trials

`[ours]` Two different checks. Run both with fresh agents. Collect reports through `submit_feedback` when it is deployed, otherwise in the agent's own reply.

- **Dark room: does it work blind?** Real user task, server connected, no briefing. The agent must not ask about the server, and reports friction as it happens plus a closing summary. Run after every significant surface change. Look for calls to tools that do not exist, misread fields, stalls after errors, several calls where one should do, and missing capabilities.
- **Agent CustDev: does the design match the agent's thinking?** No task; at least two different models review the catalogue. Is each tool's purpose and moment obvious? Which two would you confuse? Which parameters make you stop? What is missing? The same point from two models is a real issue. Run once before the surface stabilizes and after a redesign.

For repeatable measurement across versions use [agent evaluation](verification.md#agent-evaluation).

## `submit_feedback`

`[ours]` Use only when a maintainer reads the queue. Skip for short-lived or adversarial deployments: stored feedback is an injection path into later sessions.

- **Agent side:** one additive write tool. Confirmation only: no ID, no status, no read-back.
- **Description triggers:** wrong or unexpected output, unclear error, missing capability, behavior that contradicts the docs.
- **Instruction, verbatim:** "Use `submit_feedback` immediately when a tool response is wrong, surprising, or missing a useful capability — don't wait until end of session." Never mention the tool when it is not deployed.
- **Fields:** required `message`; optional `severity` (`bug`, `suggestion`, `question`), `context`, `task` (user's request, verbatim but without secrets), `missing_capability`, `confusing_tool`, `workaround_used`, `model`, `harness`. Cap every length. `missing_capability` and `workaround_used` carry the most design signal.
- **Operator side:** CLI only. `feedback list` shows open and in-progress first; `feedback status <id> <open|in_progress|done|dismissed> --reason`; `feedback delete <id>`.
- **Storage** separate from application data. With a daemon, the daemon is the only writer from the agent side.
- `openWorldHint: false` when the queue is the server's own; `true` when it posts to an external tracker.
