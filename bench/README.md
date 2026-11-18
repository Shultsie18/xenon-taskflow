# Codex route benchmark

This opt-in smoke benchmark compares the same tiny coding task under direct
GPT-6.2 Astra, the installed Ultra route on GPT-6.2 Astra, and direct GPT-6.2
Sol. It grades behavior with independent expected vectors and runs the fixture's
unit tests. Each trial gets a fresh temporary directory and a workspace-write
sandbox. The independent grader runs generated Python inside a deny-by-default
OS sandbox and fails closed when no supported sandbox is available. Live
grading currently requires macOS `sandbox-exec`. The fixture and results contain
no project source code.

See [RESULTS.md](RESULTS.md) for a bounded three-trial run and its verification
limits.

Check the plan and offline checks first:

```sh
python3 bench/run.py --dry-run
python3 -m unittest discover -s bench -v
```

Run the capped live comparison with the Codex CLI that exposes the requested
models:

```sh
python3 bench/run.py --live --codex /path/to/codex --report bench/result.json
```

The run makes at most three Codex CLI trials in this order: Astra direct, Astra
Ultra, then Sol direct. A CLI trial can contain multiple model inference and
tool turns. It stops after the first failed or timed-out trial and does not
retry. Use `--limit 1` to probe only Astra direct. Each trial uses a temporary
`CODEX_HOME` with a protected reference to the existing login file. It ignores
user config and exec-policy rules, then removes the temporary home. The Ultra run reads
`payload/AGENTS.md` by default, or accepts a different instruction file with
`--policy PATH`. `--effort low` is the default for all three calls. Per-trial
timeout defaults to 90 seconds and is capped at 300 seconds.

The JSON report includes CLI elapsed time, independent quality and unit-test
results, JSONL usage fields when the CLI emits them, and observed top-level
tool item counts. It does not include model output, prompts, source diffs, or
raw logs. Token fields are reported as emitted by the CLI and are not a billing
estimate. Descendant usage is not aggregated because root events cannot prove a
complete child-agent total. Missing telemetry remains missing. A model missing from
`codex debug models` is recorded before execution, but is not silently replaced.

To inspect a failed temporary workspace for debugging, add `--keep-artifacts`.
That can leave generated source and model response files on disk. The temporary
Codex home and login reference are always removed. Do not run this benchmark
with user project files in its temporary fixture.
