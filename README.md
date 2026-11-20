# Codex Workflow Optimized

Free keeps ordinary work in a single Luna session. Plus/Pro uses an Astra-led
route, with Sol as a lower-usage root option. In Plus/Pro, a decision-changing
unknown can go to a scout, independent work can run in parallel, and a
consequential release requires independent Astra QA. The Plus/Pro launcher can
select a lower-cost root for a new CLI task using the bundled trial evidence.

[Quick install](#1-quick-install) · [Workflow usage](#2-workflow-usage) · [Live demo results](#3-recorded-demos) · [Benchmarks](#4-benchmarks) · [Commands](#5-lifecycle-commands)

```mermaid
flowchart LR
    A[Task] --> B{Astra defines scope and checks}
    B -->|Clear and bounded| C[Work directly]
    B -->|Decision-changing unknown| D[Luna scout]
    B -->|Separate work packages| E[Luna builders]
    D --> C
    C --> F[Integrate and test]
    E --> F
    F --> G{Independent review needed?}
    G -->|Focused| H[Sol reviewer]
    G -->|Release-critical| I[Astra QA]
    G -->|No| J[Report verified result]
    H --> J
    I --> J
```

The bounded handoffs and session usage reporting take inspiration from
VietTran EdgeAI's workflow. [Upstream project](https://github.com/viettran-edgeAI/codex_workflow)

## 1. Quick install

Requires macOS or Linux, Python 3.11+, and a Codex client that exposes the configured models.

### Install from a Codex chat

These prompts clone the trusted `v1.4.0` tag to a temporary directory outside the
target, run the native installer, then check status and version. While the repo
is private, Codex needs Git access through an account that can read it.

#### Free, global install

```text
Install Codex Workflow Optimized v1.4.0 globally in Free mode. Clone the trusted
v1.4.0 tag from https://github.com/Shultsie18/codex-workflow-optimized.git
into a temporary directory outside my projects. From that clone run
python3 install.py install --scope global --mode free. If the active Codex
client does not offer GPT-6 Luna, add --keep-model and report that choice. Then run
python3 install.py status --scope global and verify it reports installed=true,
version=1.4.0, mode=free, scope=global, policy_active_at_scope=true. Report the result and any installer
error. After success, tell me to start a new Codex chat for the global scope.
```

#### Plus/Pro, global install

```text
Install Codex Workflow Optimized v1.4.0 globally in Plus/Pro mode. Clone the
trusted v1.4.0 tag from
https://github.com/Shultsie18/codex-workflow-optimized.git into a temporary
directory outside my projects. From that clone run
python3 install.py install --scope global --mode plus-pro --use-host-agent-limit.
If the active Codex client does not offer GPT-6.2 Astra, add --keep-model and
report that choice.
This option clears only local [agents] max_threads and
max_concurrent_threads_per_session overrides so Codex host defaults apply. It
is reversible and still honors host concurrency, admin entitlements, and a
disabled multi-agent setting; an explicit global limit can still apply to
workspace installs. Do not change billing or loosen permissions. Then run
python3 install.py status --scope global and verify it reports installed=true,
version=1.4.0, mode=plus-pro, scope=global, policy_active_at_scope=true. Report the result and any installer
error. After success, tell me to start a new Codex chat for the global scope.
```

For a workspace install, run the prompt from the target Codex workspace, save
its absolute path before cloning, and use `--scope workspace --workspace
WORKSPACE_PATH` in both install and status commands, replacing `WORKSPACE_PATH`
with that path. Ask for a new Codex
chat in that workspace after success. A workspace install is an alternative
scope; installing globally and in one or more workspaces is also supported.

#### Update existing scope(s), preserving mode and scope

```text
Update my existing Codex Workflow Optimized installation(s) to v1.4.0.
Clone the trusted v1.4.0 tag from
https://github.com/Shultsie18/codex-workflow-optimized.git into a temporary
directory outside the target. From that clone, run status for global scope and
for this workspace's scope (use this workspace's absolute path). For each scope
that is installed, rerun the native install command for that same scope. Do not
pass --mode, --use-host-agent-limit, or
--no-use-host-agent-limit: this preserves the installed mode and concurrency
choice; upgrading a v1.2.x install without --mode preserves Plus/Pro. For each
scope, run status afterward and verify installed=true, version=1.4.0, and the
same scope and mode as before, with policy_active_at_scope=true. Report each result and any installer error.
After success, tell me to start new chats in the updated scope(s).
```

#### Switch an installed scope to Free

```text
Switch my existing Codex Workflow Optimized installation to Free mode. Clone
the trusted v1.4.0 tag from
https://github.com/Shultsie18/codex-workflow-optimized.git into a temporary
directory outside the target. From that clone, check global status and this
workspace's status using its absolute path. For each installed scope run
python3 install.py install --scope global --mode free, or for a workspace run
python3 install.py install --scope workspace --workspace WORKSPACE_PATH --mode free,
replacing WORKSPACE_PATH with this workspace's absolute path. Then check status
and verify installed=true, version=1.4.0,
mode=free, the same scope, and policy_active_at_scope=true. Do not change billing or loosen permissions.
Report errors and tell me to start new chats in the updated scope(s).
```

#### Switch an installed scope to Plus/Pro

```text
Switch my existing Codex Workflow Optimized installation to Plus/Pro mode.
Clone the trusted v1.4.0 tag from
https://github.com/Shultsie18/codex-workflow-optimized.git into a temporary
directory outside the target. From that clone, check global status and this
workspace's status using its absolute path. For each installed scope run
python3 install.py install --scope global --mode plus-pro --use-host-agent-limit,
or for a workspace run python3 install.py install --scope workspace --workspace
WORKSPACE_PATH --mode plus-pro --use-host-agent-limit, replacing WORKSPACE_PATH
with this workspace's absolute path. Then check status and verify
installed=true, version=1.4.0, mode=plus-pro, the same scope, and policy_active_at_scope=true. The
host-limit option clears only local [agents] max_threads and
max_concurrent_threads_per_session overrides; it is reversible and honors
host concurrency, admin entitlements, and a disabled multi-agent setting. An
explicit global limit can still apply to workspace installs. Do not change
billing or loosen permissions. Report errors and tell me to start new chats in
the updated scope(s).
```

Free mode selects GPT-6 Luna at high effort where available, routes directly
by default, and does not use paid worker roles. Plus/Pro mode keeps GPT-6.2
Astra at low effort by default; you can choose GPT-6.2 Sol at low effort for
routine root work, while Astra at high effort is the QA role. Configured models
must be available to the account and client; model availability by plan is
described in the [official model documentation](https://learn.chatgpt.com/docs/models).
Codex configuration and agent behavior are described in the [official agent
configuration guide](https://learn.chatgpt.com/docs/agent-configuration/subagents.md).
Managed policy can override local settings. These prompts apply to the named
global or workspace scope only; they do not guarantee changes to existing
chats or other Codex surfaces.

### Install from a terminal

```sh
git clone --branch v1.4.0 https://github.com/Shultsie18/codex-workflow-optimized.git
cd codex-workflow-optimized
```

Choose a mode and one or more installation scopes. The native installer accepts
these options:

```text
python3 install.py install --scope {global,workspace} [--workspace PATH] --mode {free,plus-pro} [--use-host-agent-limit|--no-use-host-agent-limit] [--keep-model|--reset-model|--root-model gpt-6.2-sol]
```

The workspace scope defaults to the current directory; pass `--workspace` to
select another target. For paid mode, add `--use-host-agent-limit` only when you
want to clear the two local agent-cap overrides described above. It does not
change host or admin limits. The option is reversible by reinstalling with
`--no-use-host-agent-limit`.

```sh
python3 install.py install --scope global --mode free
```

```sh
python3 install.py install --scope workspace --workspace /path/to/project --mode plus-pro --use-host-agent-limit
```

Start a new Codex chat for the changed scope. Trust the target project in Codex
for workspace model settings to apply. Managed policy can override settings;
existing chats and other Codex surfaces are not guaranteed to change. Add
`--keep-model` to retain existing model settings, `--reset-model` to restore
the selected mode's defaults, or `--root-model gpt-6.2-sol` for a Plus/Pro
root-model override. Updating an existing v1.2.x installation without
`--mode` preserves its Plus/Pro mode and does not change concurrency.

## 2. Workflow usage

Give Codex the task and the acceptance criteria. In an existing chat, the root
classifies the work and retains its active model. The installed instructions
identify the local selector for substantive tasks. The root owns integration
and verification.

To let the router choose the **root model** before starting a fresh task, use
the selector path printed by installer status. From a trusted Git workspace:

```sh
python3 /path/to/selector.py launch --codex /path/to/codex \
  --task-class routine-question --closed-answer \
  --prompt "What integer does len(range(2, 8, 2)) return in Python?"
```

The measured closed-answer route applies to simple integer-answer programming
questions on the tested CLI version. Ordinary chat questions incur no extra
selector call. [How evidence changes route selection](docs/ADAPTIVE-OPTIMIZATION.md)

| Situation | Automatic choice | Example prompt |
| --- | --- | --- |
| Small fix with a clear check | Current root, direct | “Fix how tags are trimmed and run the formatter tests.” |
| One unknown could change the plan | Luna scout | “Before planning this rollout, get a separate read-only check of which channel enables the fixture.” |
| Independent implementation packages | Root assesses the cost of independent Luna packages | “Add CSV and JSON output. Each format has its own module and tests.” |
| Focused independent review | GPT-6.2 Sol, medium | “Independently check whether this change preserves the existing CLI contract.” |
| Release-critical or consequential review | GPT-6.2 Astra, high | “Decide whether this release is ready. It requires independent sign-off and a rollback archive.” |

Workers get a narrow objective, ownership boundaries, and acceptance checks.
The root collects evidence, resolves findings, and reruns affected checks.
When independent evidence is unavailable, the sign-off stays pending. Host
model availability and concurrency limits still apply. [Routing breakdown](docs/ROUTING.md)

## 3. Recorded demos

Replay the recorded Codex runs locally without using model quota.

```sh
python3 bench/routing.py --replay demos/results.json --format markdown
```

| Demo | Recorded decision | Result |
| --- | --- | --- |
| Routine question | Zero workers | Pass |
| Narrow discovery | One `ultra-scout` | Pass |
| Release QA | One `ultra-qa` and a HOLD verdict | Pass |
| Worker-disabled fallback | The client still launched a reviewer | Live failure. The revised setting passed offline checks. |

The demo runner contains the synthetic prompts, and the report records worker
evidence and separate root and worker token counts where available. [Demo guide and results](demos/README.md)

## 4. Benchmarks

The release benchmark includes fixed programming questions, coding and debugging fixtures,
reasoning, and independent review. Reproduce the results locally with
`python3 bench/report.py`. [Measurements and route decisions](docs/RELEASE-1.4.0.md)

In the earlier two-file experiment, Luna High passed and Luna Low missed the answer.
Paid Sol and Astra both passed directly. Two overlapping workers also passed,
with higher observed usage and latency on this small task.
[Plan and swarm experiments](demos/PLAN-EXPERIMENTS.md)

The matched Astra test compares policy versions using the same synthetic
multi-file task, effort, and checks. The installed policy passed in 45 seconds.
The shorter candidate passed on retry in 44 seconds after one timeout. Total
time to acceptance was 119 seconds and the timed-out run had no usage data.
The installed policy remains the default. [Benchmark results](bench/RESULTS.md)

## 5. Lifecycle commands

| Action | Command |
| --- | --- |
| Check global installation | `python3 install.py status --scope global` |
| Check workspace installation | `python3 install.py status --scope workspace --workspace /path/to/project` |
| Upgrade | Check out the new tag and rerun the original install command |
| Restore Astra/low after model settings drift | Rerun the install command with `--reset-model` |
| Remove global installation | `python3 install.py uninstall --scope global` |
| Remove workspace installation | `python3 install.py uninstall --scope workspace --workspace /path/to/project` |

The installer tracks its own files and refuses to overwrite unexpected
changes. See the [release procedure](RELEASING.md) for source archives and
checksums. The proposed license is [MIT](LICENSE).
