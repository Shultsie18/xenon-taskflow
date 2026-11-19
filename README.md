# Codex Workflow Optimized

GPT-6.2 Astra leads the work and chooses the route automatically. A small fix
stays in one session. A decision-changing unknown goes to a scout. Independent
work can run in parallel. A consequential release gets an independent Astra
review.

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

Open a Codex chat in the project where you want the workflow and paste this prompt.

```text
Install Codex Workflow Optimized v1.2.1 in this workspace. Save this
workspace's absolute path before cloning. Clone the v1.2.1 tag from
https://github.com/Shultsie18/codex-workflow-optimized.git into a temporary
directory and verify HEAD is 4d92a2a76fb784f18a439a5f51dbe803520bbf6f.
From that clone, run python3 install.py install --scope workspace --workspace
with the original workspace's absolute path. Verify using python3 install.py
status with the same scope and path. If the installer reports a conflict or
access is blocked, tell me what happened. After success, tell me to start a
new Codex chat in the trusted workspace.
```

For every workspace, change the prompt to request `--scope global` for install
and status and omit `--workspace`. While the repo is private, Codex needs Git
access through an account that can read it.

### Install from a terminal

```sh
git clone --branch v1.2.1 https://github.com/Shultsie18/codex-workflow-optimized.git
cd codex-workflow-optimized
```

Choose one installation scope.

```sh
python3 install.py install --scope global
```

```sh
python3 install.py install --scope workspace --workspace /path/to/project
```

Start a new Codex chat. Trust the target project in Codex for workspace model
settings to apply. The installer defaults to GPT-6.2 Astra at low effort. Add
`--keep-model` to keep your existing model settings.

## 2. Workflow usage

Give Codex the task and the acceptance criteria. It chooses the route and owns
integration and verification.

| Situation | Automatic choice | Example prompt |
| --- | --- | --- |
| Small fix with a clear check | Astra, direct | “Fix how tags are trimmed and run the formatter tests.” |
| One unknown could change the plan | Luna scout | “Before planning this rollout, get a separate read-only check of which channel enables the fixture.” |
| Independent implementation packages | Luna builders with separate ownership | “Add CSV and JSON output. Each format has its own module and tests.” |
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
