# Observability

The log answers three questions: which tools are dead, which are hot, which confuse agents.

## Record

- * `[ours]` Per call: `ts`, `tool_name`, `status` (`ok` or `error`, mirrors `isError`), `duration_ms`. Before real traffic, a missing log is LOW.
- Useful additions: `caller_id` (principal), `error_class`, `args_shape` (names of supplied arguments), `result_size`.
- * Never raw arguments, response bodies or error text that echoes them. Check the SDK's own logger too: official Python `mcp` 2.4.1 logs a failed call with its error text at INFO (source, 2026-12-30). To correlate, use a salted hash.
- Instrument once at dispatch, in `finally`. A failed log write never fails the call.
- Trace context arrives in `_meta` as `traceparent`, not only in HTTP headers. Pass it upstream so one agent action is one trace.
- **Storage:** JSONL when there is no database; a separate table when there is one; existing OpenTelemetry or Loki only if already operated. Bound retention, but keep at least the 30 days the dead-tool review needs.
- * On stdio, `stdout` carries JSON-RPC only. Diagnostics go to `stderr`, call events to a file the server owns. The daemon pattern [reverses the `stderr` rule](deployment.md#daemon-and-on-demand-server).

## Health

- A plain HTTP `/health` inside the server process, checked with `curl` or `wget`. Do not start an interpreter or an MCP client for every check.
- * **Listening is not healthy.** Report whether the server can do its job. One of ours stayed "healthy" after it had stopped serving.
- Distinguish broken process, unavailable upstream, and stale or refreshing data. Restart only for the first. Planned work such as a daily sync is not a failure.
- Cache checks that reach upstream (ours: 240 s).
- Behind an edge the health path is not public.

## Review

`[ours]` Make these reports runnable, and act on them.

| Signal | Action |
|---|---|
| Zero calls, or under 1% of the median tool, over 30 days and at least hundreds of calls in total; compare with the declared tool list | Rewrite the description, remeasure, then delete. Rare critical tools such as rollback are exempt. |
| Top three tools carry most calls | Improve their descriptions, defaults and errors first |
| Errors above 10% for 30 minutes with more than 20 errors; under 20 calls in that window, judge by the count alone | Read the dominant `error_class`; fix the schema or the `Action:` hint. This is usually an agent UX bug. |
| High p95 | Return a handle or paginate. Agents abandon slow tools, which then look dead. |
| Similar tools, same callers | Merge |
| Feedback and errors name the same tool | Fix first |
