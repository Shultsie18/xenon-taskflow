# Codex setup and compatibility

Start with the [one-time desktop prompts](../README.md#codex-in-the-desktop-app). The global option applies to new local Codex chats for the current Codex home. A workspace install applies in the target repository. Trust the project in the desktop app for project configuration and roles. Deeper project guidance and workspace policies can change effective behavior.

### Update an existing installation

```text
Upgrade my existing Xenon Nexus installation to v2.1.0. Capture the open workspace path, then clone the v2.1.0 tag from https://github.com/Shultsie18/xenon-nexus to a temporary directory. Use Python 3.11+ to run install.py status for global and for the original workspace. Run install with --keep-model in each already-installed scope only. Preserve my model, existing instructions and local agent settings. Check the new version, active policy and managed-file drift for each installed scope. Tell me which plan is active. The migration replaces the legacy Ultra-Optimized skill and roles that the installer owns.
```

For a paid plan switch, add **“Use `--mode plus`”** or **“Use `--mode pro`”**. For a downgrade, use **`--mode free` without `--keep-model`** to release the previous workflow's paid-model pin. Choose a model available to your plan in the app if you had set your own paid model. To remove the installation, ask Codex to run the tagged installer's `uninstall` command for the named scope, then `status`. Keep the scope's hidden installation state until removal is complete. It records the originals and allows the installer to detect edits. If a managed file has drifted, inspect it and preserve the user's changes before retrying.

### Sol-led Nexus Core

Paid Codex users with GPT-6.2 Sol in the model picker can add `--sol-core` during setup. It sets Sol High for new sessions at that scope and tracks both settings for rollback. The app can override the default in a chat. `--reset-model` returns workflow-owned settings to their previous values, preserving later user edits. The Free preset uses the model supplied by the client.

### Optional terminal commands

Run these from the tagged clone. Substitute your actual project path and plan. Ordinary tasks need no terminal commands.

```sh
python3 install.py install --scope global --mode plus --sol-core
python3 install.py status --scope global
python3 install.py install --scope workspace --workspace /path/to/project --mode pro
python3 install.py status --scope workspace --workspace /path/to/project
python3 install.py uninstall --scope workspace --workspace /path/to/project
```

For compatible paid installs, `--use-host-agent-limit` reversibly clears supported explicit local concurrency overrides. Only enable it if you want host defaults. Account limits, administrator policy and available slots still apply.

## Compatibility

| Surface | What loads | What was checked |
| --- | --- | --- |
| ChatGPT Work in a project | The project's saved instructions. Work can use project context on supported surfaces. | Verified in a fresh personal Plus Work project chat with a hidden marker and independently checked arithmetic. [Evidence](../demos/APP-NATIVE.md#live-chatgpt-work-check) |
| Work desktop plugin | Installed skill may be selected when relevant. A local marketplace is a desktop distribution path. | See the [Work guide](WORK.md) for the supported install methods and their scope. |
| Codex desktop | Managed instructions in Codex home or workspace, plus supported named roles. A new local chat reads the effective instructions. | Isolated installs, rollback, and native desktop-runtime checks. |
| Codex Cloud | Commit the appropriate general and plan instructions to the target repository's effective `AGENTS.md`, preserving its other guidance. Start a task against that commit. | Cloud runs in its own managed environment. Local global files stay on your computer. Hosted activation was not exercised here. |
| Codex CLI | The same local instruction scopes. Historical offline evaluators and the optional fresh-task launcher remain in the repository. | Bundled desktop runtime used for matched experiments. The CLI launcher has separate model-selection behavior. |

Free has limited local Codex access. OpenAI lists limited GPT-5.6 Terra for Free desktop Codex and identifies GPT-6 Luna where available. An installation cannot infer a guaranteed model from your subscription name, so the app preset keeps the model your client already supplies. Codex Cloud is available on eligible Plus and Pro accounts. [Official model access](https://help.openai.com/en/articles/20001354-gpt-6-and-other-models-in-chatgpt) · [Codex models](https://learn.chatgpt.com/docs/models) · [Cloud eligibility](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)

For the repository-only Cloud setup, append [common instructions](../payload/AGENTS.md) and one plan section ([Free](../payload/AGENTS.free.md), [Plus](../payload/AGENTS.plus.md), [Pro](../payload/AGENTS.pro.md)). Named helper roles require separate host support. If required independent review is unavailable, the release stays pending. [Instruction precedence](https://learn.chatgpt.com/docs/agent-configuration/agents-md) · [Cloud environments](https://learn.chatgpt.com/docs/environments/cloud-environments)
