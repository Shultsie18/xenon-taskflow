# Task routing and completion

| Route | Trigger | Lead session |
| --- | --- | --- |
| Direct | A single owner can complete and verify the task | Trace the relevant path, make the change or deliverable, and run the targeted checks. |
| Discovery | One unanswered question could change scope, architecture or ownership | Give a scout that question and its exact source. Decide whether the answer changes the route. |
| Swarm | Independent packages can proceed with distinct ownership and checks | Assign packages across available slots. Integrate each wave before releasing dependent work. |
| Independent verification | The outcome warrants fresh evidence, or a review is required | Give the reviewer acceptance criteria and the integrated result. Resolve findings and test affected behavior again. |

## Handoffs and integration

Send the outcome, inputs, write or read ownership, constraints and acceptance evidence. Include relevant prior findings. Start ready packages together, wait for their results, resolve conflicts and run an integrated check. Ask for one useful result per worker. If the host has fewer slots than ready packages, queue the rest or take a package directly. Dedicated agent profiles name their preferred models and reasoning settings. Use an equivalent only when it satisfies the review requirement.

## Review

A paid Codex setup can use Sol High for the lead session, Luna High for bounded work, Sol Medium for focused independent review, and Astra High for consequential QA. In an existing chat the current model leads. ChatGPT Work uses its own available capabilities. Honor host permissions, caps and the user’s verification requirements. A required review stays pending until independent evidence arrives. [Codex subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents)

### Check release sign-off against Git

For a release that requires independent sign-off, run this from a clean
checkout of the candidate. Set `review` to the bundled script. In a global
Codex install, the default path is shown below. A workspace install puts it
under `.agents/skills/xenon-taskflow/scripts/review.py`.

```sh
review="${CODEX_HOME:-$HOME/.codex}/skills/xenon-taskflow/scripts/review.py"
evidence_dir=$(mktemp -d)
python3 "$review" prepare --base origin/main \
  --check "Regression suite passed" \
  --check "Rollback restored the previous output" > "$evidence_dir/scope.json"
```

Give the reviewer the scope and ask them to inspect the exact base and head
commits and record the evidence for each check. Save their JSON as
`receipt.json` in the temporary directory.

```json
{
  "schema": 1,
  "base": "<base from scope.json>",
  "head": "<head from scope.json>",
  "checks": {
    "Regression suite passed": {"status": "pass", "evidence": "All 26 tests passed."},
    "Rollback restored the previous output": {"status": "unverified", "evidence": "No rollback run was recorded."}
  }
}
```

```sh
python3 "$review" verify "$evidence_dir/scope.json" "$evidence_dir/receipt.json"
```

Exit 0 means every requested check has recorded passing evidence for the
current commit. Exit 1 means at least one check failed or remains unverified,
as in the example. Exit 2 covers stale commits, dirty checkouts and invalid
records. The check needs tracked files visible to Git status, including in
checked-out submodules. Keep the records outside the project and use a separate
clean checkout if a workspace install adds local files.

Reuse a receipt for the same commit and criteria while its evidence still
applies. After a change, prepare a new scope and have the reviewer confirm
which evidence still applies. The release owner evaluates evidence quality
and reviewer identity. The check reads local Git and JSON and runs no models.

Benchmark reports keep measured recommendations tied to the host and task. The launch-time selector remains available for reproducing the historical CLI experiments. [Benchmark methods](../bench/README.md) · [Historical selector](ADAPTIVE-OPTIMIZATION.md)

## Research and recovery

Keep sequential or shared-state work with one owner. Hand off independent packages only when their interfaces are stable and each has an observable check. The lead session verifies a package before passing its output downstream. Pause affected packages on failure, preserve verified work and retry after fixing the cause or confirming a transient fault. Bind review to the integrated revision and rerun affected checks after changes. [Public evidence and design decisions](ARCHITECTURE-EVIDENCE.md)
