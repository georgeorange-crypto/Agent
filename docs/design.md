# Mini Agent Harness 设计说明

## 目标

本项目不是为了替代 LangGraph、OpenAI Agents SDK、Claude Code 或 CrewAI，而是为了让学习者亲手理解 Agent 的最小可工作架构。

设计目标：

1. 少依赖，容易运行。
2. 代码清楚，注释详细。
3. 可以接任意 OpenAI-compatible 模型 API。
4. 包含真实工具调用，不只是聊天。
5. 有权限控制和 Trace。
6. 可以逐步扩展到 MCP、A2A、多 Agent、RAG、向量记忆。

## 模块结构

```text
agent_harness/
├── agent.py            # 主循环：observe-think-act-observe
├── model_client.py     # OpenAI-compatible API 客户端
├── tool.py             # Tool 抽象
├── registry.py         # Tool Registry
├── builtin_tools.py    # calculator / file / grep / shell
├── context.py          # context compression / state summary
├── skills.py           # Skill 抽象
├── default_skills.py   # 默认技能包
├── permissions.py      # 权限控制
├── memory.py           # 简单短期/长期记忆
├── trace.py            # JSONL Trace
├── trace_analyzer.py   # Trace diagnostics
├── eval_runner.py      # 简单评测
├── mcp_adapter.py      # MCP tool adapter boundary
├── multi_agent.py      # local manager/worker skeleton
└── schema.py           # 数据结构
```

## Agent Loop

```text
User Task
  ↓
Build System Prompt = base rules + selected skills + memory
  ↓
Call Model with tools schema
  ↓
Model returns either:
  - final answer
  - tool_calls
  ↓
For each tool_call:
  - parse arguments
  - check permission
  - execute tool
  - append tool result to messages
  ↓
Repeat until final answer or max_steps
```

## 为什么要有 Tool Registry？

因为模型输出的 tool call 不应该直接执行。Harness 必须先检查：

- 工具是否存在？
- 参数能否解析？
- 这个工具是否危险？
- 是否需要用户确认？
- 执行结果如何返回？

## 为什么要有 Trace？

Agent 的错误往往不是最终答案一眼能看出来的。常见失败包括：

- 没有选择工具
- 选择了错误工具
- 参数 JSON 错误
- 文件路径错误
- 权限被拒绝
- 工具执行失败
- 模型没有利用工具结果
- 达到 max_steps

Trace 是调试 Agent 的核心。

## 后续扩展路线

### 1. MCP Adapter

把 MCP Server 暴露出的工具转换成本项目的 `Tool`：

```text
MCP tool schema -> ToolSpec
MCP call -> Tool.function
```

当前版本已经包含 `agent_harness/mcp_adapter.py`，可以用 fake client 测试映射。真实外部 MCP server 连接仍然作为后续扩展。

### 2. Vector Memory / RAG

把 `JsonlLongTermMemory` 替换为：

- embedding model
- vector database
- reranker
- citation-aware answer

### 3. Multi-Agent / A2A

把多个 `Agent` 封装成服务：

- ResearchAgent
- CodingAgent
- ReportAgent
- ManagerAgent

再用 A2A 风格消息传递进行协作。

当前版本提供本地 `ManagerAgent` / `AgentWorker` 骨架，不引入网络协议或并发。

### 4. Context Compression

当 messages 过长时：

- 保留系统规则和最近步骤
- 把旧工具结果总结成 state
- 把重要事实写入 memory
- 删除低价值 token

这正好对应长上下文 Agent 的关键研究方向。
当前版本提供 `ContextManager`，先使用确定性的非模型摘要，保留完整 trace。
