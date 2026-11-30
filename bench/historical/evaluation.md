# Workflow and model evaluation

Use this reference only when the user asks to design, compare, or test a workflow or model.

## Controlled comparison

1. Choose a small set of representative tasks with clear acceptance criteria and fixed starting state. Include routine, multi-file, and reasoning-heavy work where relevant.
2. Record the exact client, model ID, reasoning effort, route, tools, prompt, and input snapshot for each run. Verify the model in the current host before treating a run as evidence.
3. Compare a direct baseline with only the delegation variants that address a real bottleneck. Keep task input and acceptance checks the same. Avoid changing model, effort, agents, and prompt all at once.
4. Score completion, correctness, regression checks, human repair, latency, and total usage across root and workers. For material-risk tasks, hold `ultra-qa` criteria and effort constant across variants and include its usage. Treat incomplete or failed runs as failures, not cheap successes.
5. Repeat only enough to distinguish a meaningful difference from task variance. If measurement itself costs more than the expected improvement, report the uncertainty instead of expanding the benchmark.

## Decision rule

Prefer the route with the lowest total usage that consistently clears acceptance and quality criteria. A more capable model is justified when it reduces costly retries, missed defects, or human repair enough to lower total cost per accepted result. Report sample size, model availability limits, failures, and the observed tradeoff. Do not generalize beyond the tested tasks and host.
