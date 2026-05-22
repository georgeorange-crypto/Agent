# Context Engineering

Long-running agents can produce large message histories, especially when tools
return files, logs, or traces. `ContextManager` keeps the model input compact by:

- estimating serialized message size;
- truncating large tool results before they enter the message list;
- preserving the full tool result in trace logs;
- keeping the system prompt, current task, and recent messages;
- inserting a deterministic state summary when the history exceeds the budget.

The state summary records objective, completed actions, important facts, changed
files, open questions, and the next step. It deliberately uses a simple
non-model summarizer so the educational baseline stays dependency-free and
deterministic.
