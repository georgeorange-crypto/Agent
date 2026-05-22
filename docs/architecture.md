# Architecture

```mermaid
flowchart TD
    U["User Task"] --> A["Agent Loop"]
    A --> S["Skill Registry"]
    A --> C["Context Manager"]
    A --> M["Model Client"]
    M --> TC["Tool Calls"]
    TC --> P["Permission Policy"]
    P --> R["Tool Registry"]
    R --> T["Built-in Tools / MCP Tools"]
    T --> TR["Trace Logger"]
    TR --> A
    A --> E["Final Answer"]
    ER["Eval Runner"] --> A
    TA["Trace Analyzer"] --> TR
```

The harness keeps policy, tools, memory, context, and trace outside the model so
each part can be inspected and tested independently.
