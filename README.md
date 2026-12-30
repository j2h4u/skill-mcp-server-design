# MCP Server Design

Guidance for designing and auditing MCP servers that work well when driven by
agents. It focuses on the agent-facing surface: tools around user intent,
transport and authentication boundaries, client behavior, feedback, and audits.

## What it does

[SKILL.md](SKILL.md) holds the design and audit steps and the protocol changes
that models often remember wrongly. The references cover
[tool design](references/tool-design.md), [agent UX](references/agent-ux.md),
[transport and deployment](references/deployment.md),
[security](references/security-threats.md),
[observability](references/observability.md),
[verification](references/verification.md) and dated
[client facts](references/clients.md).

The text uses semantic anchors: short names for ideas a capable model already
knows. It spells out only decisions, required results, recent protocol changes
and findings from real servers. An audit walks every rule in the references, so
there is no separate checklist.

[client_probe.py](scripts/client_probe.py) is a small test server that shows what an
MCP client really does and what reaches its model.

This is design guidance, not an SDK guide. Rules marked `[ours]` are opinions;
weigh them against your server.

## Install

Clone the full repository into the agent skills directory:

```sh
mkdir -p ~/.agents/skills
git clone https://github.com/j2h4u/skill-mcp-server-design.git ~/.agents/skills/mcp-server-design
```

If the destination already exists, inspect it first; do not overwrite it. Reload
the skill according to your agent host's instructions.

## Update

```sh
git -C ~/.agents/skills/mcp-server-design pull --ff-only
```

## Use

Ask an agent to design or audit an MCP server, or invoke the skill explicitly:

```text
$mcp-server-design Review this server's tools for agent usability and safety.
```

The skill was originally developed inside
[oh-my-claude-plugins](https://github.com/j2h4u/oh-my-claude-plugins) and is
now maintained separately.

## License

[PolyForm Noncommercial 1.0.0](LICENSE.md) permits use under its stated terms.
For commercial use, request written permission from the copyright holder.
