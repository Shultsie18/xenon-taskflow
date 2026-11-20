# Routing architecture

The workflow uses the smallest route likely to produce an accepted result. The root session owns task intent, scope, integration, and final acceptance. Optional roles are conditional on the active Codex host exposing their configured models and capabilities.

```mermaid
flowchart TD
    A[Task arrives] --> B[Root defines scope and acceptance]
    B --> C{Can root handle bounded work directly?}
    C -->|Yes| D[Root implements]
    C -->|Unknown could change plan| E[One targeted scout]
    E --> B
    C -->|Independent packages justify parallelism| F[Builders own separate packages]
    F --> G[Root integrates]
    D --> H{Risk or breadth warrants independent review?}
    G --> H
    H -->|No| K[Root performs ordinary self-check and repair]
    H -->|Yes| I{Review consequence and scope}
    I -->|Routine focused review| J[Sol reviewer at medium effort]
    I -->|Release-critical, consequential, or disputed| L[Astra QA reviewer at high effort]
    J --> M[Root resolves findings and rechecks]
    L --> M
    M --> K
    K --> N[Report changes, evidence, and remaining risks]
```

## Route boundaries

- **Direct work:** use for bounded edits and questions with clear acceptance.
- **Scout:** ask one read-only question about a specific unknown that could change the implementation.
- **Parallel build:** split only packages with explicit, non-overlapping ownership and useful concurrency.
- **Independent review:** use when the expected reduction in risk or rework justifies the additional work. Reviewers report evidence; the root owns repairs and acceptance.
- **Self-check:** the package owner runs the relevant ordinary checks and repairs concrete failures.

No route changes Codex concurrency settings or guarantees that a configured model is available. Host and account capabilities remain authoritative. Consult the [Codex multi-agent guide](https://learn.chatgpt.com/docs/agent-configuration/subagents.md) for current host behavior.

## Inspiration and originality

The routing approach is conceptually inspired by [viettran-edgeAI/codex_workflow](https://github.com/viettran-edgeAI/codex_workflow). This diagram and the implementation in this repository are original; upstream code, wording, and diagrams are not copied.

## Selecting a fresh CLI route

The Plus/Pro skill ships a Python selector with the observed trials and the model-specific credit rates. A fresh launcher reads these files locally, checks the CLI version, then invokes Codex with the selected model and reasoning effort. In an open chat, the current root owns the task and can follow the worker and review instructions available there. A required independent review stays pending until a reviewer returns evidence. [Selector commands and promotion rules](ADAPTIVE-OPTIMIZATION.md)

The release was tested with the desktop-bundled Codex CLI. Use the executable for the client you actually intend to run. The CLI model picker and model catalog expose supported effort levels, and unset concurrency settings defer to the host. [Official model selection](https://learn.chatgpt.com/docs/models) · [Official agent settings](https://learn.chatgpt.com/docs/config-file/config-reference)

Custom reviewer instructions request read-only work. Codex workers inherit the parent session’s permissions. For an enforced read-only audit, start the reviewing session with a read-only sandbox. [Official subagent permissions](https://learn.chatgpt.com/docs/agent-configuration/subagents)
