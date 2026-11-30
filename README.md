# Xenon Taskflow

**Task routing and review for Codex and ChatGPT Work.**

A one-time install gives Codex rules for when to work directly, split independent work, or bring in a reviewer. Describe the task as usual. Taskflow can also check whether release sign-off still applies to the commit you're about to ship.

For example, say the reviewer verified the rollback and then you changed the migration. Taskflow's local Git check rejects the old sign-off against the new commit. It also keeps a release pending if a required check, such as rollback, has no passing evidence. [Try the review check](docs/ROUTING.md#check-release-sign-off-against-git)

## Install

### Codex desktop

Open a Codex chat and paste this. Change `--mode plus` to `--mode free` or `--mode pro` to match your plan.

```text
Install Xenon Taskflow v2.3.0 from https://github.com/Shultsie18/xenon-taskflow. Clone the v2.3.0 tag to a temporary directory and run its installer with Python 3.11 or newer. Run install.py install --scope global --mode plus --keep-model, then install.py status --scope global. Preserve unrelated settings and confirm version 2.3.0. Tell me when to start a new chat.
```

Global setup applies to new local Codex chats. For a single repository, ask Codex to install in the current workspace. Free uses your available model and defaults to direct work. Plus and Pro can use supported subagents and review profiles. [Install, upgrade and uninstall](docs/CODEX-SETUP.md)

### ChatGPT Work

Copy one preset for [Free](work/free.txt), [Plus](work/plus.txt) or [Pro](work/pro.txt). Add it to **Project settings → Project instructions** and start a new Work chat in that project. Work availability depends on your plan and device. The optional desktop plugin and managed-workspace ZIP have separate install instructions. [Work setup](docs/WORK.md)

## Update an existing install

Paste this into Codex. It also works for the previous version of this project.

```text
Update my existing workflow to Xenon Taskflow v2.3.0 from https://github.com/Shultsie18/xenon-taskflow. Download the v2.3.0 tag to a temporary directory. Check installation status for global and for my currently open workspace. Upgrade only scopes already installed, using --keep-model. Preserve my plan and existing settings. Check status afterward and report which scopes upgraded and whether any old managed files remain active.
```

For Work, replace the old project-instructions block with the new preset. For terminal installation, plan switching, and removal, see the [advanced setup guide](docs/CODEX-SETUP.md).

## What to expect

- **Direct work** for routine requests and changes that depend on one shared state.
- **Parallel work** when assignments have clear boundaries and independent checks. The lead session verifies each result before passing it downstream.
- **Independent review** for consequential changes when the host supports it. The reviewer checks the integrated result, and changes after review trigger a focused recheck.

Taskflow uses the active model and tool permissions. It installs instructions, skills and optional Codex review profiles. A paid Codex install can optionally set a starting model for new chats. [Routing and review](docs/ROUTING.md)

## Evidence

In one matched coding test, both routes passed. Direct execution took about 37 seconds and 1.16 estimated credits. Two parallel workers took about 72 seconds and 3.70 credits. That small test supports keeping bounded work direct. A head-to-head comparison against the current `codex_workflow` is still open. [Benchmark data](demos/SWARM-BENCHMARK.md) · [Routing research](docs/ARCHITECTURE-EVIDENCE.md)

[Releases](https://github.com/Shultsie18/xenon-taskflow/releases) · [License](LICENSE) · [Original workflow inspiration](https://github.com/viettran-edgeAI/codex_workflow)

Independent project. Codex and ChatGPT Work are OpenAI products.
