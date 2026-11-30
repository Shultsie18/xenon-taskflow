# App policy comparison for 2.0.0

We ran the same two ordinary requests with the released v1.4.0 installation and the pre-Nexus v2.0.0 Pro prototype. Both versions passed the independent acceptance checks on both tasks. Across these two pairs the prototype used **13.7% fewer total tokens**. Estimated standard-rate credits **increased 31.5%** because less input was served from cache. The evidence supports removing the routing command from the app experience. It does not establish a general credit saving.

| Ordinary request | Version | Graded result | Model tool calls | Input / cached input / output | Seconds | Estimated credits |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Summarize returns by region from a CSV for an operations lead | 1.4.0 | Pass | 3 | 66,301 / 56,320 / 216 | 14.8 | 2.7754 |
| Same request and fixture | 2.0.0 prototype | Pass | 2 | 50,288 / 40,192 / 279 | 13.6 | 2.7001 |
| Diagnose a reported cache bug from the incident note and source | 1.4.0 | Pass | 2 | 50,316 / 47,360 / 294 | 14.6 | 1.3588 |
| Same request and fixture | 2.0.0 prototype | Pass | 2 | 50,162 / 40,064 / 317 | 14.2 | 2.7372 |

Each task had one pair, with opposite version order across tasks. Every run used a newly installed isolated Codex home, the same input files, read-only access, Astra Low and desktop-bundled runtime 0.171.0-alpha.13. We launched that runtime noninteractively. It loaded the app instructions; these are **desktop-runtime measurements**, not measurements of the Work interface, different subscription plans, or Codex Cloud. No run spawned a worker or required repair. Neither baseline run recorded a selector call. The difference in tool calls cannot be attributed to removing one.

The returns grader checks every regional total, overall total, leading region and a summary identifying its quantity. The debugging grader checks the file, faulty expression, corrective condition and explanation of a falsey cache hit. These cover the specified deliverables; style preferences and general debugging ability were outside the grading contract. Root usage and the observed session tree reconciled for all four attempts. The estimate prices uncached, cached and output tokens separately, and is independent of a user's subscription allowance. [Trial records and answers](app-native-trials.json) · [Fixtures and external graders](../bench/app_native.py) · [Standard credit rates](https://learn.chatgpt.com/docs/pricing#token-rates)

## Live ChatGPT Work check

A signed-in personal Plus account saved the Plus preset in a fresh private project, with an extra test-only instruction to end the returns fixture with a unique marker. We opened a new chat in the project, selected **Work** in the composer and supplied ordinary returns figures. The prompt omitted the marker. Work identified North with 5 returns, calculated 9 total, and included the requested marker. This checks both project-instruction carryover and arithmetic. The extra marker is absent from the distributed preset. The visible Work chat supplied no reconciled per-task cost, worker or token telemetry. We did not test a Free or Pro login, managed-workspace upload, or Codex Cloud.

## Changing recommendations

New evidence belongs in a versioned pull request. Keep each surface, model, effort, client, plan entitlement and task class identifiable. Fix the prompt, inputs and grader before testing. Retain failed attempts, refunds or unknown charges, independent review, retries, human repairs and missing telemetry. Require repeatable accepted results on matched calibration tasks and a distinct holdout, full comparable costs and a meaningful consistent saving before changing a cheaper-route recommendation. When the app hides usage, report only the observed quality, time and tool behavior. Keep the prior verified policy until a reviewer checks the affected data and changes the corresponding preset. There is no background collection or automatic policy rewrite.

Replay these fixtures without consuming model quota with `python3 -m unittest discover -s bench -p test_app_native.py`. The separate [historical study](../docs/RELEASE-1.4.0.md) covers 41 attempts including one-worker, overlapping-worker and independent-QA routes.
