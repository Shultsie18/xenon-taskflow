# Smoke benchmark results

Run on 2026-11-18 with Codex CLI `0.169.0-alpha.11.1`, all at low reasoning
effort. The fixture was a small tag formatter change. Three Codex CLI trials
were used, with one invocation each for Astra direct, Astra Ultra, and Sol
direct. Token counts below are the root CLI JSON usage record. They are usage
telemetry, not a billing estimate. Child-agent token totals were unavailable.

| Profile | Result | Hidden checks | Unit tests | CLI seconds | Input tokens | Cached input | Output tokens | Command items | File changes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Astra direct | Unscored. The CLI exited successfully, but the initial grader sandbox blocked Python before verification. | — | — | 30.763 | 102,936 | 98,560 | 399 | 4 | 1 |
| Astra Ultra | Passed | 4/4 | 4 passed | 34.662 | 89,256 | 79,872 | 366 | 3 | 1 |
| Sol direct | Passed | 4/4 | 5 passed | 29.397 | 103,801 | 94,464 | 585 | 5 | 1 |

The grader issue was repaired and verified independently before the latter two
trials. It now passes all four expected behavior vectors and denies writes
outside the fixture. The Ultra instructions used in its trial had SHA-256
`90da4319ac7291554a0b63bd40bc8d6aa09c7278fdf9f65f9689d6f08f1b06f2`.

Both scored trials passed this one synthetic task. The direct Astra result
cannot establish a quality comparison with Astra Ultra. This small run does
not predict performance on larger or different work. No billed-cost estimate
was calculated.
