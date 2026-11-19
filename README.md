# Codex Workflow Optimized

An Astra-led Codex workflow for choosing direct execution, targeted discovery, parallel work, or independent review in proportion to the task. The goal is useful accepted work with less avoidable usage and rework.

The bounded worker handoffs and usage reporting take inspiration from VietTran EdgeAI's Codex workflow. This repository contains an original implementation and diagrams. [Upstream project](https://github.com/viettran-edgeAI/codex_workflow)

## Install

Requirements: macOS or Linux, Python 3.11+, and a working Codex CLI. Clone the repository using an account with access (the repository is expected to remain private until its owner publishes it), then install one scope:

```sh
gh repo clone Shultsie18/codex-workflow-optimized
cd codex-workflow-optimized
git switch --detach v1.2.0

# Defaults for new Codex sessions across this machine
python3 install.py install --scope global

# Or defaults for one trusted workspace
python3 install.py install --scope workspace --workspace /path/to/project
```

The installer defaults to GPT-6.2 Astra with low reasoning effort. Use `--keep-model` to retain existing model and effort settings. Workspace `.codex` settings take effect only when Codex trusts that workspace; start a new session after installation. Configured worker roles depend on the models exposed by the active Codex client. Check availability there before relying on a role.

Check or remove an installation with `python3 install.py status --scope global` or `python3 install.py uninstall --scope global`; replace `global` with `workspace --workspace /path/to/project` for workspace scope. Uninstall removes only unchanged installer-managed content.

## Demos and checks

- [Runnable demos and routing examples](demos/README.md)
- [Routing model and architecture](docs/ROUTING.md)
- [Release and package checks](RELEASING.md)
- [Benchmark method](bench/README.md) and [recorded results](bench/RESULTS.md)

Try `python3 bench/routing.py --replay demos/results.json` for a quota-free view of the recorded direct, scout, QA, and fallback cases. A live run is opt-in and uses model quota.

## Workflow and repository map

Bounded changes normally stay in the root session. A focused scout can resolve a consequential unknown; parallel work is reserved for independently owned packages; an independent review is added when risk or breadth justifies it. The root retains integration and acceptance decisions. See the original Mermaid diagram in [docs/ROUTING.md](docs/ROUTING.md).

- `install.py` — global and workspace installation, status, and removal.
- `.agents/skills/ultra-optimized/` — reusable routing guidance.
- `.codex/agents/` — optional worker role definitions.
- `bench/` — benchmark runner, methodology, and evidence.
- `demos/` — dry-run, live, and replay examples.
- `docs/` — routing architecture.
- `agent_docs/` — maintained project design and state notes.
- `VERSION` — package version.

## License

The proposed license is [MIT](LICENSE), for owner approval at public publication. See the file for its terms.
