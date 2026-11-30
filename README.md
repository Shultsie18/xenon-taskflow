# Xenon Taskflow

**Task routing and review for Codex and ChatGPT Work.**

A one-time install gives your assistant rules for when to work directly, split independent work, or bring in a reviewer. You describe the task as usual. Taskflow starts with the smallest setup that fits and checks the result before calling the work done.

For example, if you ask Codex to fix two unrelated bugs, Taskflow can assign the fixes to separate workers, then run the shared regression checks after integrating both changes. A one-line fix stays with the current session. On a release that requires independent sign-off, an unverified rollback leaves the release pending.

## Install

### Codex desktop

Open a Codex chat and paste this. Change `--mode plus` to `--mode free` or `--mode pro` to match your plan.

```text
Install Xenon Taskflow v2.2.0 from https://github.com/Shultsie18/xenon-taskflow. Clone the v2.2.0 tag to a temporary directory and run its installer with Python 3.11 or newer. Run install.py install --scope global --mode plus --keep-model, then install.py status --scope global. Preserve unrelated settings and confirm version 2.2.0. Tell me when to start a new chat.
```

Global setup applies to new local Codex chats. For a single repository, ask Codex to install in the current workspace. Free uses your available model and defaults to direct work. Plus and Pro can use supported subagents and review profiles. [Install, upgrade and uninstall](docs/CODEX-SETUP.md)

### ChatGPT Work

Copy one preset for [Free](work/free.txt), [Plus](work/plus.txt) or [Pro](work/pro.txt). Add it to **Project settings → Project instructions** and start a new Work chat in that project. Work availability depends on your plan and device. The optional desktop plugin and managed-workspace ZIP have separate install instructions. [Work setup](docs/WORK.md)

## Update an existing install

Paste this into Codex. It also works for the previous version of this project.

```text
Update my existing workflow to Xenon Taskflow v2.2.0 from https://github.com/Shultsie18/xenon-taskflow. Download the v2.2.0 tag to a temporary directory. Check installation status for global and for my currently open workspace. Upgrade only scopes already installed, using --keep-model. Preserve my plan and existing settings. Check status afterward and report which scopes upgraded and whether any old managed files remain active.
```

For Work, replace the old project-instructions block with the new preset. For terminal installation, plan switching, and removal, see the [advanced setup guide](docs/CODEX-SETUP.md).

## What to expect

- **Direct work** for routine requests and changes that depend on one shared state.
- **Parallel work** when assignments have clear boundaries and independent checks. The lead session verifies each result before passing it downstream.
- **Independent review** for consequential changes when the host supports it. The reviewer checks the integrated result, and changes after review trigger a focused recheck.

Taskflow uses the active model and tool permissions. It installs instructions, skills and optional Codex review profiles. A paid Codex install can optionally set a starting model for new chats. [Routing and review](docs/ROUTING.md)

## Evidence

In one matched coding test, direct execution and two parallel workers both passed. The two workers overlapped, but the swarm took about 72 seconds and 3.70 estimated credits. Direct execution took about 37 seconds and 1.16 credits. That result is why the setup keeps bounded work direct. [Benchmark data](demos/SWARM-BENCHMARK.md) · [Public research behind the policy](docs/ARCHITECTURE-EVIDENCE.md)

[Releases](https://github.com/Shultsie18/xenon-taskflow/releases) · [License](LICENSE) · [Original workflow inspiration](https://github.com/viettran-edgeAI/codex_workflow)

Independent project. Codex and ChatGPT Work are OpenAI products.
