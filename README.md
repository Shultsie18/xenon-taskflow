# Codex Ultra-Optimized Workflow

An Astra-led Codex workflow that keeps routine work direct, brings in agents only when parallel work or independent verification can pay for their cost, and measures quality alongside total usage.

## Install

The installer requires macOS or Linux, Python 3.11 or later, and a working Codex CLI. Clone with Git or the GitHub CLI. The GitHub repository is private, so the account cloning it must have repository access. Clone the repository, then run one of these from its root:

```sh
gh repo clone Shultsie18/codex-workflow-optimized
cd codex-workflow-optimized
git switch --detach v1.1.0

# Install defaults for all Codex work on this machine
python3 install.py install --scope global

# Install defaults for one trusted workspace
python3 install.py install --scope workspace --workspace /path/to/project
```

The installer sets Astra with low reasoning effort by default to limit routine token use, with higher effort available for tasks that need it. Use `--keep-model` to install the route while retaining the existing model and effort settings. A workspace install requires Codex to trust that workspace before its `.codex/config.toml` settings take effect.

Check model availability in the Codex client you will use with `codex debug models`. The route defines Luna scout/builder roles, Sol solver/routine-review roles, and a GPT-6.2 Astra high-effort QA role for release-critical, consequential, or disputed changes. Older clients may not expose those exact model IDs or efforts. Install a current Codex client or choose the direct route when a configured role is unavailable. Explicit global or workspace `[agents]` concurrency settings may continue to limit actual agent sessions.

The global route applies to new sessions across workspaces. The workspace route stays in that workspace and can be versioned with the project. Existing sessions keep their current instructions, so start a new Codex session after installing or changing the route. Explicit model and reasoning overrides still take precedence. When `AGENTS.override.md` exists at the installation scope, the installer puts the route there because Codex gives it precedence.

The workflow changes no concurrency settings and defines no agent-count ceiling. To clear a personal limit, remove `max_concurrent_threads_per_session` or legacy `max_threads` under `[agents]` in the active user or workspace config. This restores Codex's default, which may be lower, and the client or service can still impose a hard cap. `[agents].enabled = false` disables spawned agents. See the official [Codex multi-agent guide](https://learn.chatgpt.com/docs/agent-configuration/subagents.md) before changing concurrency.

## Check and remove

```sh
python3 install.py status --scope global
python3 install.py status --scope workspace --workspace /path/to/project
python3 install.py uninstall --scope global
python3 install.py uninstall --scope workspace --workspace /path/to/project
```

Uninstall removes only unchanged files and settings managed by this installer. If a managed file has since been edited, inspect the reported conflict and restore the intended content before retrying.

To upgrade, switch to a newer published tag and rerun `install` with the same scope and target. Installation state and its lock file are kept in the selected Codex home or workspace `.codex/` folder. Keep them so a later upgrade or uninstall can identify and restore the original content. This repository's `.gitignore` excludes both. Before installing into another workspace, ensure its `.gitignore` also excludes `.ultra-optimized-install.json` and `.ultra-optimized-install.json.lock` so local state does not enter project history.

If an upgrade stops because Codex or a user changed the managed model settings, rerun with `install --reset-model` and the same scope to restore the Astra/low defaults. This records the edited settings so uninstall can restore them. The normal upgrade continues to refuse drift.

## Measure before changing the route

The opt-in benchmark compares policies on a fixed task with the same model, effort, and acceptance checks. The compact candidate stays in the benchmark suite until it demonstrates consistent savings through acceptance. See [benchmark guidance](bench/README.md) and [measured results](bench/RESULTS.md).

## How routing works

The route handles bounded work directly. It uses one targeted scout when a specific unknown could change the plan, splits work only across independently owned packages, and adds one independent review when risk or breadth makes that review worthwhile. Routine review uses Sol at medium effort. Release-critical, consequential, or disputed changes can use an independent Astra reviewer at high effort. The root session retains decisions, integration, and acceptance. Use only roles and models that the current Codex host exposes.

Run the benchmark before drawing conclusions about model choice or agent savings. See [benchmark guidance](bench/README.md) for what it measures and its limits.

Codex account credit charges are not inferred from API token prices. If the benchmark reports tokens, OpenAI's [API pricing page](https://developers.openai.com/api/docs/pricing#text-tokens) can provide a consistent standard-rate comparison; actual credits, plan entitlements, speed tier, and client behavior may differ.

## Repository map

- `install.py` installs or removes the global and workspace route.
- `.agents/skills/ultra-optimized/` contains focused reusable routing guidance.
- `.codex/agents/` defines the workflow's optional bounded worker roles.
- `bench/` contains the repeatable benchmark and measurement notes.
- `agent_docs/` records architecture and current project state.

See [project overview](agent_docs/project_overview.md) and [core technology](agent_docs/project_core_tech.md) for maintained design notes.
