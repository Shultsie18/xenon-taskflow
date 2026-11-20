---
name: ultra-optimized
description: Optimize Codex task routing, agent count, model effort, and verification for cost per accepted result. Use for workflow design, delegation decisions, or model evaluations.
---

# Ultra-Optimized Codex

Use the smallest workflow that can reliably meet the requested outcome. For ordinary bounded work, solve directly. For larger work, read [evaluation.md](references/evaluation.md) only when designing or comparing a workflow or models.

Route by uncertainty and risk. Delegate one bounded read-only question when its answer can change the plan. Split implementation only across independent surfaces with clear ownership. Use `ultra-reviewer` at medium effort for a routine focused review. Use `ultra-qa` at high effort for release-critical, broad, consequential, or disputed changes. Give either reviewer acceptance criteria and current evidence. Reviewers stay read-only and report prioritized findings with exact evidence. The root decides whether to repair and rechecks material findings.

Use the lowest-cost model and reasoning effort exposed by this host that meets the task's acceptance bar. Do not assume model names or capabilities from another Codex client. If a configured choice fails, use a tested available fallback and report the change.

Measure total usage per accepted result. Count the root, every worker, retries, review, and repair. Compare quality and required human correction alongside tokens or credits. Do not add standing agent counts, repeated context collection, broad validation, or documentation stages without a demonstrated payoff.


## Measured optimization
For model or delegation experiments, use `bench/optimize.py` and `docs/ADAPTIVE-OPTIMIZATION.md` from this repository to evaluate paired independently graded trials. Never treat root-only usage as full cost when descendants ran. A route is not promoted on unknown cost, missing independent acceptance, or fewer than three matched complete trials. The report does not change the configured root model; default automatic task routing continues through the installed AGENTS instructions.
