# Codex Workflow Optimized 1.4.0

The Plus/Pro installer ships a local task router, a fresh Codex CLI launcher and the graded observations used for route selection. In a running chat the orchestrator chooses the task class and retains its active model. The launcher can set the model before a new task starts. Free mode keeps its direct Luna High policy. [Installation and chat prompts](../README.md#install-from-a-codex-chat)

## Route decisions

| Task | Fresh Plus/Pro default | Evidence and scope |
| --- | --- | --- |
| Routine programming question with one checkable integer answer | Luna High on the tested CLI when marked `--closed-answer` | Four matched questions per model, two held out. Luna passed all four. |
| Open-ended question, small edit, debugging | Astra Low, direct | Open-ended questions were outside the measured promotion. Coding pilots did not clear every paired quality and accounting gate. |
| Multi-file implementation | Astra Low, direct | On the same synthetic rollup task, the direct run passed in 53.1 s at 4.735 estimated credits. One completed Luna-builder route took 56.6 s and 6.525 credits. Two overlapping builders took 54.8 s and 7.662 credits. An earlier one-builder attempt had incomplete usage. |
| Complex reasoning | Astra Low baseline | One synthetic scheduling problem exercises escalation. Broader reasoning tasks need additional independent holdouts. |
| Major refactor or consequential release | Astra Low plus independent Astra High QA | Required sign-off stays pending when the reviewer is unavailable. The refactor pilot covers a small behavior-preserving extraction. It does not validate large migrations. |

### Closed-answer comparison

| Route | Accepted | Mean estimated credits per accepted answer | Median time |
| --- | ---: | ---: | ---: |
| Astra Low | 4/4 | 0.8402 | 4.3 s |
| Sol Low | 4/4 | 0.4497 | 3.2 s |
| Luna High | 4/4 | 0.0152 | 3.2 s |

Luna used **98.2% fewer estimated credits** than Astra across these four questions and cost less in each pair. Sol's average was lower than Astra's, but one pair cost more. One Luna answer took 21.9 s. The sample measures short answers in isolated sessions on the signed-in desktop CLI 0.169.1. Longer chats, prose answers, code changes, other clients and subscription allowances require separate evidence.

### All 41 model trials

The graders accepted 27 attempts. Thirty attempts had complete metering. The remaining eleven include interrupted or unconfirmed runs, so affected groups show a dash for total cost per accepted task. Median duration includes failures.

| Task | Route | Accepted | Metered | Median seconds | Credits per accepted task |
| --- | --- | ---: | ---: | ---: | ---: |
| bug-fix | astra-direct | 3/3 | 3/3 | 25.1 | 4.6093 |
| bug-fix | luna-direct | 0/1 | 0/1 | 36.8 | — |
| bug-fix | sol-direct | 2/3 | 3/3 | 22.7 | 2.1201 |
| debugging | astra-direct | 1/2 | 1/2 | 16.7 | — |
| debugging | sol-direct | 1/2 | 1/2 | 12.5 | — |
| multi-file | astra-direct | 1/1 | 1/1 | 53.1 | 4.7354 |
| multi-file | astra-one-worker | 1/2 | 1/2 | 29.4 | — |
| multi-file | astra-two-workers | 1/1 | 1/1 | 54.8 | 7.6615 |
| qa | astra-astra-qa | 1/2 | 1/2 | 18.7 | — |
| qa | sol-astra-qa | 1/3 | 1/3 | 20.8 | — |
| reasoning | astra-direct | 1/2 | 1/2 | 11.7 | — |
| reasoning | astra-medium | 1/2 | 1/2 | 13.9 | — |
| refactor | astra-direct | 1/2 | 1/2 | 15.6 | — |
| refactor | astra-sol-review | 0/3 | 2/3 | 61.4 | — |
| routine-question | astra-direct | 4/4 | 4/4 | 4.3 | 0.8402 |
| routine-question | luna-direct | 4/4 | 4/4 | 3.2 | 0.0152 |
| routine-question | sol-direct | 4/4 | 4/4 | 3.2 | 0.4497 |

### Measurement

Run `python3 bench/report.py` for the complete matrix. Each cost uses uncached input, cached input and output at the standard credit rate for the observed model. The per-accepted-task denominator includes only verified passes. Its numerator includes all attempts in the group. An attempt with incomplete metering makes the group cost unavailable. The signed-in client's actual invoice and a distinct Free account's entitlement were outside this experiment. [Trial-level token records](../.agents/skills/ultra-optimized/scripts/evidence/trials.json) · [Official credit rates](https://learn.chatgpt.com/docs/pricing#token-rates)

Global and workspace installation were exercised in separate trusted projects. Each new session executed its selector, ran an independent Astra High reviewer and returned HOLD on a failed rollback check. Upgrade and uninstall restored the original configuration and instruction bytes in those disposable scopes. [Activation evidence](../demos/activation-1.4.0.json)
