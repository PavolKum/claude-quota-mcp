# Can your agent finish before the reset?

A coding agent halfway through a migration needs to know when its allowance runs out. This MCP tool lets it check usage and reset times before it starts the next step.

[![When should it speak up? — Warning 70% · Reset detail 80% · Checkpoint 95%](story/cover.svg)](https://pavolkum.github.io/claude-quota-mcp/)

[**Explore the eight-card story →**](https://pavolkum.github.io/claude-quota-mcp/)

The optional Claude Code hook warns at 70% by default. At 95% of the five-hour allowance, with a usable reset time, it prompts the agent to save its place. The tool labels stale readings and estimates. The agent still has to act.

---

[**Full detail for your AI agent**](https://github.com/PavolKum/claude-quota-mcp/blob/main/README-AGENTS.md) · [Threshold tests](test_hook_bridge.py) · [Snapshot tests](test_statusline.py)
