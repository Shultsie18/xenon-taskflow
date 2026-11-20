# Adaptive paid routing

The paid skill ships a Python selector, a candidate manifest, sanitized trial rows, and their rate card. A fresh CLI launch evaluates these inputs for the requested task and pins the selected root model and reasoning effort. In an existing chat, the root classifies substantive work and applies the compatible execution and review instructions. The selector cannot change a running chat's model. Free installation keeps its separate Luna policy.

## Select and launch

Run these from the repository root. Installation also puts the script and its evidence together under the installed skill. The installer writes the selector's actual path into the applicable AGENTS instructions.

```sh
selector=.agents/skills/ultra-optimized/scripts/selector.py
python3 "$selector" select --task-class multi-file --independent-packages 2 \
    --surface chat --current-model gpt-6.2-astra --current-effort low
python3 "$selector" select --task-class routine-question --closed-answer \
    --surface cli --host codex-desktop-cli-0.169.1
python3 "$selector" launch --task-class routine-question --closed-answer \
    --codex /path/to/current/codex --prompt 'What integer does len(range(2, 7, 2)) return?'
```

Use `--closed-answer` only for a simple programming question with a single directly checkable integer answer, comparable to the released Python and SQL fixtures. Omit it for open-ended questions. The orchestrator or caller supplies the class and task characteristics. A new CLI launch probes the selected executable with `--version`, then passes a root model, effort, route instructions and the task to `codex exec` in the current directory. It inherits the caller's Codex environment. Its exit status is the CLI's status. The account must support the selected model and role configuration.

A chat uses the active model and effort supplied by its caller. When these are unknown or unmatched, the result carries the fallback work instructions and leaves the selected root unset. The `preferred_fresh_route` field describes the separate CLI option. Use `--require-qa` for consequential, disputed, or broad work whatever the original class. The CLI launcher should be invoked from a terminal when starting a new task.

| Task class | Examples and scope | Fallback |
| --- | --- | --- |
| routine-question | Simple technical questions. Measured promotion requires the narrower closed-answer flag. | Astra Low direct |
| small-edit | Local edit or small bug fix | Astra Low direct |
| debugging | Diagnose a reproducible failure | Astra Low direct |
| multi-file | Implementation across files with known interfaces | Astra Low direct |
| refactor | Major refactoring affecting behavior across components | Astra Low plus Astra High independent QA |
| reasoning | Complex reasoning with a verifiable answer | Astra Low direct |
| release-critical | Release decision or consequential change | Astra Low plus Astra High independent QA |
| qa | Bounded synthetic review exercises used for comparisons | Astra Low direct |

The manifest includes direct Sol Low and Luna High, Astra Medium and High escalation, one or two Luna High builders, Sol Medium review, and Astra High independent QA with Astra or Sol execution. A measured builder route also requires the caller to identify enough independent packages with distinct ownership. The two-worker configuration is one benchmark candidate. The workflow can use additional host concurrency for explicitly delegated independent work. The root keeps required independent QA pending until it receives sign-off.

## Evaluate and reproduce

```sh
python3 bench/optimize.py --host codex-desktop-cli-0.169.1 --output /tmp/routes.json
python3 bench/report.py
python3 -m unittest discover -s bench -p 'test_optimize.py' -v
```

The evaluator and the installed selector use the same implementation and manifest. Read `classes[task].comparisons` for the acceptance and savings decision and `observed_costs` for all supplied routes, including runs outside the class policy. A CLI choice considers only candidates allowed for that class and the current work. For a nonlaunch preview supply `--host ID` or `ULTRA_ROUTING_HOST` to identify the measured client. An unknown host retains the policy fallback.

Use `--trials PATH --rates PATH` to read explicit inputs, or `--evidence-dir DIR` to read `DIR/trials.json` and `DIR/rates.json`. The environment variable `ULTRA_ROUTING_EVIDENCE` also specifies the directory. Keep local evidence outside the installed skill so upgrades preserve it. Without overrides the selector reads its bundled evidence. Malformed input files produce an error.

### Trial contract

Supply a JSON array. Keep every run, including failures and timeouts. Each row identifies `task`, `route`, `host`, `fixture`, `run`, and `stage` (calibration or holdout). Supply the same independent grader identity in `acceptance` for both arms of a pair. Record the SHA-256 of the full executed prompt in `prompt_sha256` and the input snapshot in `fixture_sha256` for file-based tasks. Direct arms must have identical prompt hashes. Worker arms additionally record `task_prompt_sha256` before appending the routing instructions, so the common task can be matched across arms. Separate calibration and holdout inputs must have different digests.

Each row includes `graded`, `passed`, a numeric `rubric_score` between zero and one, and nonnegative integer `human_interventions`, `retries`, and `repairs`. Record actual model, effort, role and token counts in `sessions` for the root and every worker, reviewer, retry, and repair. For promotion, each declared retry or repair needs its own metered session record with role `retry` or `repair`. If the collector can only see cumulative usage for an in-thread retry, include its cost and hold promotion. A passed row requires a full rubric score and successful recorded checks. Reconcile the full native session tree before setting `usage_complete` to true. Confirm reviewer acceptance in `independent_qa_passed` or `independent_review_passed` when applicable. Multiple-worker trials require observed overlapping workers in `max_parallel_workers`. External data producers are responsible for the truth of their attestations.

A rate envelope supplies `host`, `source`, `unit` and `models`. Each model specifies numeric `input`, `cached_input` and `output` rates in the same units per million tokens. A bare model-to-rate map can produce diagnostic estimates. Promotion needs a rate envelope bound to the target host. Update rates when the billing basis changes. The selector does not independently audit the supplied source.

### Promotion gates

For each task, compare a candidate against its class baseline on identical fixture and run keys. Require the same fixed input and grader in each pair, complete priced usage, expected model/effort and role composition, and actual parallel overlap for a two-builder candidate. The minimum is three matched pairs including two calibration observations and at least one separate held-out input. Threshold overrides can strengthen the shipping minimums.

Both arms must pass every independent grader without human intervention. The candidate must meet or exceed the baseline's rubric score in every pair, cost less in every pair, and reduce aggregate cost per accepted task by at least 10%. The lowest-cost eligible route wins for the applicable class and characteristics. Failed attempts with complete usage count toward total spend. Incomplete accounting makes the total cost per accepted task unknown. The three priced counters are ordinary input less cached input, cached input, and output. Reasoning tokens are already included in output.

The released closed-answer measurements qualify Luna High only on this narrow task and measured CLI version. A small holdout cannot establish performance on larger problems, future hosts, different billing conditions, or live chats. Read the attached benchmark report for actual sample sizes and failed trials.
