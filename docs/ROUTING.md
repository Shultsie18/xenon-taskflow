# Nexus routing and completion

| Nexus Router choice | Trigger | Nexus Core responsibility |
| --- | --- | --- |
| Direct | A single owner can complete and verify the task | Trace the relevant path, make the change or deliverable, and run the targeted checks. |
| Discovery | One unanswered question could change scope, architecture or ownership | Give a scout that question and its exact source. Decide whether the answer changes the route. |
| Swarm | Independent packages can proceed with distinct ownership and checks | Assign packages across available slots. Integrate each wave before releasing dependent work. |
| Independent verification | The outcome warrants fresh evidence, or a review is required | Give Nexus Verify acceptance criteria and the integrated result. Resolve findings and test affected behavior again. |

## Handoffs and integration

Send the outcome, inputs, write or read ownership, constraints and acceptance evidence. Include relevant prior findings. Start ready packages together, wait for their results, resolve conflicts and run an integrated check. Ask for one useful result per worker. If the host has fewer slots than ready packages, queue the rest or take a package directly. Dedicated agent profiles name their preferred models and reasoning settings. Use an equivalent only when it satisfies the review requirement.

## Review

A paid Codex setup can use Sol High for Nexus Core, Luna High for bounded work, Sol Medium for focused independent review, and Astra High for consequential QA. In an existing chat the current model leads. ChatGPT Work uses its own available capabilities. Honor host permissions, caps and the user’s verification requirements. A required review stays pending until independent evidence arrives. [Codex subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents)

Nexus Bench keeps measured recommendations tied to the host and task. The launch-time selector remains available for reproducing the historical CLI experiments. [Benchmark methods](../bench/README.md) · [Historical selector](ADAPTIVE-OPTIMIZATION.md)

## Research and recovery

Keep sequential or shared-state work with one owner. Hand off independent packages only when their interfaces are stable and each has an observable check. Core verifies a package before passing its output downstream. Pause affected packages on failure, preserve verified work and retry after fixing the cause or confirming a transient fault. Bind review to the integrated revision and rerun affected checks after changes. [Public evidence and design decisions](ARCHITECTURE-EVIDENCE.md)
