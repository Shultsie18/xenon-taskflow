# Measured adaptive route selection (experimental)

The installed Plus/Pro route automatically chooses **direct**, **scout**, **independent builders**, **Sol review**, or **Astra High QA** by task scope and risk. The root stays Astra Low unless the user explicitly changes its model. This evaluator compares candidates offline and **does not silently change global model settings**.

## Evaluate matched trials

Collect a JSON **array** of independent, graded trials. Each trial requires:
- `route`: e.g. `astra-direct`, `sol-direct`, `astra-luna`;
- `task`, `run`: a task class and repeated-run ID identical between baseline and candidate;
- `graded`, `passed`, `usage_complete`: explicit booleans;
- `sessions`: **all** root, worker, retry and reviewer sessions, each with `model` and `usage` fields `input_tokens`, `cached_input_tokens`, `output_tokens`.

Use real price or credit rates for your **specific Codex host**. Example structure for `rates.json` (all zeros are placeholders, **not real rates**):

```json
{
  "gpt-6.2-astra": {"input": 0, "cached_input": 0, "output": 0},
  "gpt-6.2-sol": {"input": 0, "cached_input": 0, "output": 0},
  "gpt-6-luna": {"input": 0, "cached_input": 0, "output": 0}
}
```

Rates must be in the same units per million tokens. Run:

```sh
python3 bench/optimize.py --trials trials.json --rates rates.json --min-pairs 3 --min-savings 0.10 --output result.json
python3 -m unittest discover -s bench -p 'test_optimize.py' -v
```

Only candidates with at least three fully recorded paired runs, all accepted outcomes, and at least 10% mean savings are **eligible**. This is a deliberately conservative minimal gate, **not statistical proof** of general optimality. Missing descendant usage, failed acceptance, unpaired data and duplicate keys block promotion. Repeated trials should use fixed task fixtures and the same independent acceptance and release QA standard. Only promote within the tested task class and after a larger holdout comparison.

The existing `demos/plan-results.json` contains only one paid direct run per model for its matched fixture, and the Astra + two-Luna trials have `usage.complete=false`. Consequently **none** of those results justify an automatic global switch.

For consequential releases, independent Astra High QA is a **mandatory hold point**, not an optional cost saving. If independent sign-off is missing, acceptance remains pending.

This tool does not run Codex, modify your installed workflow or claim real model benchmarks. It is the reproducible evidence gate used before updating routing defaults.
