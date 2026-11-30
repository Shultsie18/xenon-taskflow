# Nexus Swarm desktop-runtime comparison

Both runs fixed the same two independent Python utilities and passed external acceptance. The installed Pro policy launched two named builders from the ordinary task prompt. The workers overlapped for **32.634 seconds**. On this small fixture the direct run finished sooner and used fewer estimated Standard credits.

| Route | External acceptance | End-to-end seconds | Peak workers | Input / cached input / output tokens | Estimated Standard credits |
| --- | --- | ---: | ---: | ---: | ---: |
| Direct Sol Low | Pass | 37.479 | 0 | 116,992 / 105,088 / 1,204 | 1.158920 |
| Nexus Pro, Sol Low with two Luna High builders | Pass | 71.514 | 2 | 561,600 / 470,272 / 4,363 | 3.699994 |

The Swarm took 1.91 times as long and used 3.19 times the estimated credits. Most of the estimated Swarm cost came from the Sol root. Cache use differed between the attempts. Rates apply to Standard credit billing and these estimates do not measure a subscription allowance. [Direct trial](NEXUS-direct.json) · [Swarm trial](NEXUS-swarm.json) · [OpenAI Standard credit rates](https://learn.chatgpt.com/docs/pricing#token-rates)

The trials used fresh Git fixtures and isolated Codex homes with the same prompt, input files and Sol Low setting. The direct control had a small direct-work instruction. The Swarm arm loaded the installed Nexus Pro policy and custom profiles. The prompt named the two independent packages and asked for fixes, regression tests and verification. Nexus started `/root/team_totals` at 15.547 seconds and `/root/item_windows` at 19.719 seconds after its root turn began. The builders completed at 61.039 and 52.353 seconds, respectively. Both child sessions reconciled against root spawn receipts and each session's cumulative token usage. The historical records preserve named task intervals and both Luna usage records. The live collection did not prove which usage record belongs to each builder name.

The harness ran the original suites against the submitted implementations and independently tested Unicode team-key normalization, invalid rows and count types, one-pass input and preservation of input dictionaries. It also tested partial windows, empty input, single-pass iteration and invalid sizes before consumption. Both attempts added regression tests and passed their submitted suites.

This is one matched pair on the **CLI bundled with the desktop app**, version 0.171.0-alpha.13.2. It provides evidence of native parallel execution in that runtime. Desktop UI activation, Sol High, independent agent review, ChatGPT Work and Codex Cloud were outside this measurement. A repeat or a third route was skipped to preserve usage. There is no basis to generalize the credit or time comparison to larger jobs.

`python3 bench/nexus_swarm.py --route direct --out /tmp/nexus-direct.json` and `python3 bench/nexus_swarm.py --route nexus --out /tmp/nexus-swarm.json` replay the fixture with a signed-in bundled client, fresh output files and macOS sandbox support. Replays consume model usage. The harness pins Low for comparison with the historical run even when the installed Sol Core default is High. [Harness](../bench/nexus_swarm.py)
