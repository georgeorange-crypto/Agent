# MCP Adapter

`agent_harness.mcp_adapter` is a boundary, not a full MCP implementation.

Mapping:

- MCP tool schema -> `Tool.parameters_schema`
- MCP tool description -> `Tool.description`
- MCP call -> `Tool.function`
- MCP result or exception -> `ToolResult`

The adapter expects a client object with:

```python
client.list_tools()
client.call_tool(name, arguments)
```

This keeps real external MCP server integration optional while showing exactly
where MCP tools enter the internal `ToolRegistry`.

MCP is agent-to-tool/resource. A2A and ACP are agent-to-agent concerns; see
`docs/multi_agent.md`.
