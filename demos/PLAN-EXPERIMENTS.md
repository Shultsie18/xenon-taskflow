# Free, Plus/Pro, and parallel worker experiments

Codex CLI `0.169.0-alpha.11.1` ran the same two-file active-unit aggregation
with the same exact-answer check on November 19, 2026. Direct variants turned
worker tools off so the model and effort comparison stayed single-session.
The swarm variant asked for one independent worker per file and a shared
acceptance pass. The Free preset was tested on the available signed-in
client. Access on a separate Free account still depends on plan and client.

| Configuration | Correct answer and routing | CLI seconds | Root input / output | Logged worker input / output |
| --- | --- | ---: | ---: | ---: |
| Free preset, Luna High, direct | Pass | 13.693 | 47,728 / 400 | — |
| Luna Low candidate, direct | Failed exact answer | 3.496 | 11,707 / 27 | — |
| Plus/Pro, Sol Low, direct | Pass | 11.218 | 58,551 / 183 | — |
| Plus/Pro, Astra Low, direct | Pass | 11.948 | 43,701 / 144 | — |
| Astra Low + two Luna scouts | Pass | 36.629 | 84,225 / 207 | 161,268 / 853 |
| Astra Low + two Luna scouts, repeat | Pass, two workers overlapped | 30.545 | 84,245 / 210 | 145,874 / 857 |

The first batch had concurrent CLI runs and different cache states. Timing is
descriptive. The CLI did not supply a complete cross-check of descendant
counters for the swarm. Worker values are the sum of observed child rollouts.
The repeat confirmed overlap from Codex's recorded worker start and finish
timestamps. A separate Free routine test passed with zero workers while worker
tools were available. The corrected disabled-worker fallback also passed and
held release acceptance pending.

## How the presets use the results

- **Free** starts with Luna High and a direct route. Luna Low's failed
  answer makes it an unsuitable wholesale replacement on this evidence.
- **Plus/Pro** retains Astra Low for compatibility with the established
  Astra-led setup. Sol Low is available with `--root-model gpt-6.2-sol`.
  On the matched direct task, the standard credit-rate estimate was 0.92
  for Sol versus 3.41 for Astra after weighting cached input separately.
  Subscription allowances and actual charges can differ.
- **Parallel work** is reserved for independent work worth the coordination.
  Both swarm runs passed. The repeat was slower than direct Astra and
  used nearly twice its root tokens before counting the two scouts.
  Wide batches remain useful candidates for larger, disjoint work.
- **Release QA** keeps the stronger Astra High profile. The exact-answer
  fixture supplies no quality comparison for release work.

The standard-rate estimates multiply uncached input, cached input, and output
by their respective published rates, then divide by one million. One run per
direct variant supports a bounded comparison on this task. Broader workload
savings remain unknown. [Rate card](https://learn.chatgpt.com/docs/pricing#token-rates)

## Replay without model usage

```sh
python3 bench/routing.py --replay demos/plan-results.json --format markdown
```

The JSON contains model, effort, route checks, cache counts, latency, and
worker observations. [Sanitized report](plan-results.json)
