# Benchmark results

## Compact route comparison

On 2026-11-18, Codex CLI `0.169.0-alpha.11.1` ran the two-module rollup fixture
with GPT-6.2 Astra at low effort and delegation disabled. Both successful
trials passed all six independent vectors and six unit tests. The compact
always-loaded policy is 1,605 UTF-8 bytes, down 55% from 3,576.

| Policy | Outcome | CLI seconds | Input tokens | Cached input | Output tokens |
| --- | --- | ---: | ---: | ---: | ---: |
| v1.0.0 | Pass | 45.012 | 110,111 | 98,688 | 1,153 |
| Compact | Timeout | 75.018 | — | — | — |
| Compact retry | Pass | 44.132 | 107,132 | 101,888 | 721 |

The successful compact run used 37% fewer output tokens and 2.7% fewer total
input tokens. The retry had a 120-second limit, ran later against a different
cache state, and still finished within the original limit. Including the
timeout, the compact route took 119 seconds to clear acceptance in this
sample. Timeout usage was unavailable, so aggregate token savings remain
unknown. This comparison measures root execution on one task. It supplies no
comparative delegation or QA cost evidence.

The incumbent policy remains the installation default. The tested compact
policy is available at [compact-policy.md](compact-policy.md) for further comparisons.

An independent Astra/high QA review caught that skipped public tests could
satisfy the original runner. The two scored runs had six passing tests each.
The runner now rejects skipped tests and requires an added rollup regression
test. Tests cover both changes.

## v1.0.0 smoke benchmark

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
