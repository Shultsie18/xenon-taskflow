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
Install Xenon Nexus v2.1.0 for my Free Codex desktop chats. Clone the v2.1.0 tag of https://github.com/Shultsie18/xenon-nexus into a temporary folder. From it, use Python 3.11+ to run install.py install --scope global --mode free and install.py status --scope global. Verify version 2.1.0 and native_policy_ready_at_scope. Restore any model settings owned by a previous paid workflow. Preserve my unrelated settings and tell me if I need to select a Free model in the app.
```

**Plus**

```text
Install Xenon Nexus v2.1.0 for my Plus Codex desktop chats. Clone the v2.1.0 tag of https://github.com/Shultsie18/xenon-nexus into a temporary folder. From it, use Python 3.11+ to run install.py install --scope global --mode plus and install.py status --scope global. Verify version 2.1.0 and native_policy_ready_at_scope. If GPT-6.2 Sol is available in my Codex model picker, add --sol-core. Otherwise use --keep-model. Preserve my unrelated settings.
```

**Pro**

```text
Install Xenon Nexus v2.1.0 for my Pro Codex desktop chats. Clone the v2.1.0 tag of https://github.com/Shultsie18/xenon-nexus into a temporary folder. From it, use Python 3.11+ to run install.py install --scope global --mode pro and install.py status --scope global. Verify version 2.1.0 and native_policy_ready_at_scope. If GPT-6.2 Sol is available in my Codex model picker, add --sol-core. Otherwise use --keep-model. Preserve my unrelated settings.
```

For one workspace, add this sentence to your chosen prompt: **“Install only in my currently open workspace. Capture its absolute path before cloning and use `--scope workspace --workspace <that path>` for installation and status.”** Then open a new chat in that scope. [Update, switch, uninstall and Cloud setup](docs/CODEX-SETUP.md)

## Does it work automatically?

**Yes, within the scope you installed.** We verified the personal project setup in a real Plus Work chat. It honored a saved test-only instruction absent from the prompt and correctly identified 5 returns for the leading region and 9 overall. Codex reads its global and repository instructions at startup. A native plugin skill can also match relevant requests when enabled. You can describe the outcome without choosing a task category, worker count or route. A paid Codex install can set Sol High as the starting model. The model picker controls the active chat. Review availability and plugin matching depend on the surface. [Work and Codex compatibility](docs/CODEX-SETUP.md#compatibility)

## What usage does it save?

In a matched Codex desktop-runtime test, direct Sol Low and a Sol Low swarm both passed. The two Luna agents overlapped by 32.6 seconds. The swarm took 71.5 seconds and 3.70 estimated credits, while direct execution took 37.5 seconds and 1.16 credits. Nexus uses this evidence to keep routine work direct. Sol High is the requested Core preset and was checked for startup and rollback. [Nexus Bench](demos/NEXUS-SWARM.md)

The app-native prototype passed the file-analysis and debugging checks with fewer tokens. Its estimated credits increased because it received fewer cache hits. The earlier 98.2% estimate applied to four integer-answer CLI questions. [App-policy experiments](demos/APP-NATIVE.md) · [Historical measurements](docs/RELEASE-1.4.0.md)

[Architecture evidence](docs/ARCHITECTURE-EVIDENCE.md) · [Advanced benchmarks](bench/README.md) · [Release procedure](RELEASING.md) · [License](LICENSE) · [Original workflow inspiration](https://github.com/viettran-edgeAI/codex_workflow)
