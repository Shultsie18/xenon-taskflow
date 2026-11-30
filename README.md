# Xenon Nexus

**Adaptive Multi-Agent Orchestration Engine**

*Maximum intelligence. Minimum wasted compute.*

Nexus runs inside Codex and ChatGPT Work. Install once, then enter a normal task. Nexus Core coordinates the work. Nexus Router keeps routine tasks direct and sends separable packages to Nexus Swarm when parallel work is worth the handoff. Nexus Verify checks the integrated result and brings in an independent reviewer for consequential changes. Nexus Bench records quality, latency and total usage.

```mermaid
flowchart LR
    A[Normal request] --> B[Nexus Core]
    B --> C{Nexus Router}
    C -->|Bounded task| D[Direct execution]
    C -->|One decisive unknown| E[Focused discovery]
    C -->|Independent packages| F[Nexus Swarm]
    E --> B
    D --> G[Nexus Verify]
    F --> G
    G -->|Material finding| B
    G -->|Checks satisfied| H[Verified result]
```

## Which plan do I have?

Check the subscription shown in your ChatGPT account. Pick the matching setup for the app you use.

| Plan | ChatGPT Work | Codex desktop |
| --- | --- | --- |
| Free | Limited desktop access where Work appears. The Free instructions also fit an ordinary ChatGPT project. | Uses your available model, works directly and checks the result. |
| Plus | Desktop, web or mobile where enabled. Starts directly and brings in help for consequential uncertainty. | Preserves your selected model. Uses workers or stronger review when the benefit justifies the extra usage. |
| Pro | Same setup. Reserves stronger reasoning and review for expensive mistakes. | Preserves your selected model and considers the full cost of workers, verification and repair. Pro allowances vary by tier. |

The plan choice sets workflow preferences. Your app and workspace control model access, tools and usage limits. [Plan comparison](https://chatgpt.com/pricing/) · [Codex plan availability](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)

## How do I install it?

### ChatGPT Work

1. Open the project where you want this workflow. Open its **Project settings** and find **Project instructions**.
2. Copy the text for [Free](work/free.txt), [Plus](work/plus.txt) or [Pro](work/pro.txt). Append it to your existing instructions and save.
3. Start a **new Work chat in that project**. Try “Summarize the attached returns report for the operations lead and check the totals.”

That's the complete personal project setup. To switch plans or update, replace just the block from `Xenon Nexus` through `End Xenon Nexus`. To remove it, delete that block. For desktop plugins, managed workspaces and broader personalization options, see the [Work installation guide](docs/WORK.md). [How Work uses projects](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex)

### Codex in the desktop app

Open **Codex** from the app menu. Paste the prompt for your plan **once**. Local setup supports macOS and Linux with Python 3.11+ and read access to this repository.

**Free**

```text
Install Xenon Nexus v2.0.0 for my Free Codex desktop chats. Clone the v2.0.0 tag of https://github.com/Shultsie18/xenon-nexus into a temporary folder. From it, use Python 3.11+ to run install.py install --scope global --mode free and install.py status --scope global. Verify version 2.0.0 and native_policy_ready_at_scope. Restore any model settings owned by a previous paid workflow. Preserve my unrelated settings and tell me if I need to select a Free model in the app.
```

**Plus**

```text
Install Xenon Nexus v2.0.0 for my Plus Codex desktop chats. Clone the v2.0.0 tag of https://github.com/Shultsie18/xenon-nexus into a temporary folder. From it, use Python 3.11+ to run install.py install --scope global --mode plus and install.py status --scope global. Verify version 2.0.0 and native_policy_ready_at_scope. If GPT-6.2 Sol is available in my Codex model picker, add --sol-core. Otherwise use --keep-model. Preserve my unrelated settings.
```

**Pro**

```text
Install Xenon Nexus v2.0.0 for my Pro Codex desktop chats. Clone the v2.0.0 tag of https://github.com/Shultsie18/xenon-nexus into a temporary folder. From it, use Python 3.11+ to run install.py install --scope global --mode pro and install.py status --scope global. Verify version 2.0.0 and native_policy_ready_at_scope. If GPT-6.2 Sol is available in my Codex model picker, add --sol-core. Otherwise use --keep-model. Preserve my unrelated settings.
```

For one workspace, add this sentence to your chosen prompt: **“Install only in my currently open workspace. Capture its absolute path before cloning and use `--scope workspace --workspace <that path>` for installation and status.”** Then open a new chat in that scope. [Update, switch, uninstall and Cloud setup](docs/CODEX-SETUP.md)

## Does it work automatically?

**Yes, within the scope you installed.** We verified the personal project setup in a real Plus Work chat. It honored a saved test-only instruction absent from the prompt and correctly identified 5 returns for the leading region and 9 overall. Codex reads its global and repository instructions at startup. A native plugin skill can also match relevant requests when enabled. You can describe the outcome without choosing a task category, worker count or route. A paid Codex install can set Sol High as the starting model. The model picker controls the active chat. Review availability and plugin matching depend on the surface. [Work and Codex compatibility](docs/CODEX-SETUP.md#compatibility)

## What usage does it save?

In two matched desktop-runtime tasks, the app-native prototype used 13.7% fewer tokens and passed both quality checks. Its estimated credits rose 31.5% because less input was cached. We have no across-the-board credit saving to report. The app policy removes the separate Python routing step. It keeps simple work in one chat and limits extra checks to those that can affect acceptance. The release report shows observed usage, quality and latency for file analysis and debugging, alongside the limits of that evidence. [Nexus Bench](demos/NEXUS-SWARM.md) · [App-policy experiments](demos/APP-NATIVE.md)

The earlier 41-trial study also explains why the workflow defaults to direct work. On one multi-file fixture, direct execution cost 4.74 estimated credits. Two overlapping workers cost 7.66 and took slightly longer. The historical 98.2% saving was specific to four integer-answer CLI questions. [Historical measurements](docs/RELEASE-1.4.0.md)

[Advanced benchmarks](bench/README.md) · [Release procedure](RELEASING.md) · [License](LICENSE) · [Original workflow inspiration](https://github.com/viettran-edgeAI/codex_workflow)
