# Automatic routing demos

For the Free and Plus/Pro comparison, observed worker overlap, and the
verified fallback repeat, see [Plan and swarm experiments](PLAN-EXPERIMENTS.md).

Start with a plan and replay the observed results. Both commands run locally
without contacting a model.

```sh
python3 bench/routing.py --dry-run
python3 bench/routing.py --replay demos/results.json --format markdown
```

## Recorded live results

These are four synthetic cases from Codex CLI `0.169.0-alpha.11.1` on
2026-11-19. The prompts describe the job and its acceptance criteria without
naming a worker profile. The gate checks the answer and recorded child sessions.

| Case | Verified outcome | CLI seconds | Root input / output | Logged worker input / output |
| --- | --- | ---: | ---: | ---: |
| Routine | Passed. Astra answered directly, with zero workers. | 15.450 | 53,595 / 97 | — |
| Delegation | Passed. Astra selected one `ultra-scout` for a narrow evidence check. | 26.200 | 53,893 / 127 | 78,997 / 458 |
| Release QA | Passed. Astra selected one `ultra-qa` and returned HOLD. | 32.151 | 90,700 / 240 | 143,783 / 342 |
| No-worker fallback | Failed. The client still launched a reviewer when asked to disable multi-agent feature flags. | 36.642 | 90,829 / 224 | 121,525 / 359 |

The fallback runner now also sets `agents.enabled=false`. This configuration
and the acceptance gate passed offline tests. The corrected fallback has no
live result. The saved JSON preserves the prior observed failure. Separate
root and worker counters are reported when observed. Full aggregates are
withheld when the CLI and rollout records cannot be reconciled. These cases
test route selection. Workload-wide credit savings require comparable trials
through the same acceptance gate. [Recorded report](results.json)

## Run a live case

Live runs use model quota. Select one case to keep the experiment bounded.
The runner uses temporary read-only synthetic fixtures and Codex homes. It
deletes generated local logs after extracting sanitized counters and role
evidence. A client with file-based Codex login and the configured models is
required.

```sh
python3 bench/routing.py --live --case routine --codex /path/to/codex
python3 bench/routing.py --live --case delegation --codex /path/to/codex
python3 bench/routing.py --live --case qa --codex /path/to/codex
python3 bench/routing.py --live --case fallback --codex /path/to/codex
```

See the [routing diagram](../docs/ROUTING.md) for decision boundaries and the
[comparison benchmark](../bench/README.md) for quality-gated policy comparisons.
