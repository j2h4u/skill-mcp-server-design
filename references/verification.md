# Verification

Unit tests of handlers miss what the SDK and transport do to the result. Test what a client receives.

## Contract tests

- * Call every tool that has `outputSchema` through a real MCP client over the real transport. Validate `structuredContent` against the schema and check `content` separately: serializer hooks can change one and not the other.
- Cover an error, an empty result, a truncated list and a client without optional capabilities.
- **Smoke-test the built image** with a real MCP client: list tools, make one safe call. `curl` proves only that a port answers.
- A CI smoke test does not wait for a health check that needs an external API.
- Size timeouts for a loaded host, not an idle test machine.

## Surface snapshot

* Capture the running server's full `tools/list` and `server.instructions`: names, titles, descriptions, both schemas, annotations. Commit it. A diff blocks a release or a dependency update until someone accepts it.

An `mcp` SDK update once silently removed `title`. A fingerprint of names and input schemas alone would have missed it. SDK validation error texts are not in the snapshot; test the ones agents rely on.

## Agent evaluation

Anchor: [Writing tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents). Use it for a surface that will change often; for one release, [agent trials](agent-ux.md#agent-trials) are enough.

- Realistic multi-step tasks with a verifiable outcome. Record the expected tools, but accept other valid routes.
- Measure task success, wrong tool choices, redundant calls, errors and tokens. Compare versions on the same tasks, several runs each.
- Read transcripts, not only answers or the agent's own explanation. The server's call log is enough evidence; `submit_feedback` is not required.
- Hold some tasks out while tuning descriptions, or you fit the wording to the test.
