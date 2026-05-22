# Agent 方向核心概念

这份文档把常见 Agent 概念放进同一个框架里。你可以把它当成学习索引，也可以把它当成 `agent_harness` 代码的设计说明。

## 1. Agent Harness

**Harness 是模型外面的工程运行时。**

一个只会调用大模型 API 的程序不是完整 Agent。真正的 Agent 需要：

- 工具注册与调用：Tool Registry
- 状态管理：State
- 短期与长期记忆：Memory
- 权限控制：Permission Gate
- 沙箱：Sandbox / Workspace
- 日志与可观测性：Trace
- 失败恢复：Recovery
- 评测：Eval
- 上下文组织：Context Engineering

本项目的核心公式：

```text
Agent = Model + Tools + Skills + Memory + Permissions + Trace + Loop
```

## 2. Tool

**Tool 是最小可执行动作。**

例子：

- `read_text(path)`
- `write_text(path, content)`
- `calculate(expression)`
- `run_shell(command)`

在代码中，`Tool` 位于：

```text
agent_harness/tool.py
agent_harness/builtin_tools.py
```

每个 Tool 都有：

- 名称
- 描述
- JSON Schema 参数定义
- Python 函数
- 是否危险 dangerous

## 3. Skill

**Skill 是可复用的任务方法，不是工具。**

Tool 是动作，Skill 是套路。例如：

- 论文阅读 Skill
- 代码修复 Skill
- 实验室日报 Skill

Skill 通常包含：

- 任务说明
- SOP
- 输出模板
- 注意事项
- 可选脚本和资源

在代码中，Skill 位于：

```text
agent_harness/skills.py
agent_harness/default_skills.py
```

## 4. MCP

**MCP 是 Agent 连接外部工具和资源的标准协议。**

本项目没有直接实现 MCP Server，但结构上已经预留了 Tool Registry：未来可以把 MCP Server 暴露出来的工具转成 `Tool`，注册进 Harness。

概念关系：

```text
MCP Server -> 外部资源/工具
MCP Client -> Agent 应用里的连接器
Tool Registry -> Harness 内部工具列表
```

## 5. A2A / ACP

**A2A / ACP 关注 Agent-to-Agent 通信。**

本项目目前是单 Agent Harness。你可以后续扩展：

```text
Manager Agent
  -> Research Agent
  -> Coding Agent
  -> Report Agent
```

每个 Agent 都可以是一个独立 Harness。A2A/ACP 解决它们之间如何发现、委托任务、返回状态和产物。

## 6. Context Engineering

上下文工程不是简单写 prompt，而是决定模型在当前步骤应该看到什么：

- 当前任务
- 系统规则
- 已加载 Skill
- 工具定义
- 检索结果
- 短期记忆
- 长期记忆
- 历史步骤压缩
- 错误与工具返回

本项目在 `Agent._build_system_prompt()` 中演示了最小上下文组织方式。

## 7. Permission Gate

Agent 不应自由执行所有模型提出的动作。尤其是：

- 运行命令
- 删除文件
- 发邮件
- 访问网络
- 修改仓库
- 调用付费 API

本项目通过 `PermissionPolicy` 区分安全工具和危险工具。`run_shell` 默认是 dangerous。

## 8. Trace / Eval

Trace 记录过程，Eval 评估效果。

Trace 回答：

- 模型做了什么决定？
- 调用了什么工具？
- 参数是什么？
- 工具是否成功？
- 哪一步失败？

Eval 回答：

- 这个 Agent 在固定任务集上成功率多少？
- 失败类型是什么？
- 成本和步骤数如何？

本项目有：

```text
agent_harness/trace.py
agent_harness/trace_analyzer.py
agent_harness/eval_runner.py
evals/sample_tasks.jsonl
```

新版评测支持隔离 workspace、期望文件、禁止文本、期望工具调用和每任务最大步数。
