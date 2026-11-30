# Set up ChatGPT Work

For a personal account, **save your plan preset once in a ChatGPT project**. Open a new Work chat in that project and ask for your deliverable in ordinary language. If you want a reusable skill in the desktop Plugins directory, use the local plugin option below instead.

## Choose a plan

| Plan | Work availability | Preset |
| --- | --- | --- |
| Free | Limited desktop Work access. If Work is missing, the same instructions work in a regular ChatGPT project. | [Copy the Free text](../work/free.txt) |
| Plus | Desktop, web and mobile. Direct work for ordinary tasks, selective parallel work or review. | [Copy the Plus text](../work/plus.txt) |
| Pro | Desktop, web and mobile. Stronger independent review for work where an error would be costly. Allowance depends on tier. | [Copy the Pro text](../work/pro.txt) |

Checked November 20, 2026. Use the model and controls available in your picker. Work and Codex share an allowance. A preset cannot change your plan, read your balance, switch the active model or create a reviewer your session does not offer. [Plan comparison](https://chatgpt.com/pricing/) · [Work models and usage](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex)

## Save the instructions

1. Open the text for your plan above. Use GitHub's **Copy raw file** button, or select the text from “Xenon Taskflow” through “End Xenon Taskflow.”
2. Open your ChatGPT project, select **••• → Project settings**, and append the block to your project instructions. Save your previous text first if it includes a workflow you want to replace.
3. Choose **Work** and open a new chat inside the project. Your project instructions apply to its chats automatically. A change to a shared project's instructions also affects other members. [Projects in ChatGPT](https://help.openai.com/en/articles/10169521-projects-in-chatgpt) · [Work inside a project](https://learn.chatgpt.com/docs/projects)

**For chats outside projects**, put the same block in **ChatGPT → Settings → Personalization → Custom Instructions**, with customization enabled. Free allows 1,500 characters and Plus/Pro allow 5,000. Each supplied block fits in an empty Free field. Use the project option when the account field is full. Projects use their own instructions and can override your personal defaults. [Custom instructions](https://help.openai.com/en/articles/8096356-chatgpt-custom-instructions) · [Project instruction scope](https://help.openai.com/en/articles/10169521-projects-in-chatgpt)

**Update or remove:** Replace just the marked block with the new version or plan. To uninstall, remove that block and save. To roll back, restore the earlier block from your saved copy. When upgrading, replace the previous workflow block instead of keeping both copies.

## Install the desktop plugin

Use the plugin for Work or the native installer for local Codex. If you installed the earlier Work plugin, uninstall that entry before adding the Taskflow plugin.

This option exposes the **Xenon Taskflow** skill to the local desktop app. Its description helps the host choose it for research, writing, file analysis, debugging, implementation and release checks. A simple question normally skips it. Implicit selection is conditional. [Skill invocation](https://learn.chatgpt.com/docs/build-skills) · [Plugin installation](https://learn.chatgpt.com/docs/plugins)

1. Download and extract the **Source code (zip)** from the [release](https://github.com/Shultsie18/xenon-taskflow/releases/tag/v2.2.0). Keep the extracted folder. The smaller plugin-only ZIP below serves workspace upload.
2. Open the extracted repository folder as a local project in the ChatGPT desktop app. Restart the app and reopen the project. In **Plugins**, choose the **Xenon Taskflow** marketplace and install **Xenon Taskflow**.
3. Start a fresh local Work chat. The plugin defaults to direct execution when your plan is unknown. To declare a plan for this skill, you can save the single sentence “Use the Plus plan for Xenon Taskflow” in your instructions, substituting Free or Pro as appropriate. If a full plan preset already applies, it takes precedence and the workflow runs once. [Local marketplace setup](https://developers.openai.com/plugins/build/plugins)

If the marketplace is missing, confirm the opened folder contains `.agents/plugins/marketplace.json` and `work/plugin/`. If your app only offers a managed directory, use the project instructions or the administrator option. A local installation stays on that device. It does not establish access in a cloud Work chat or in Codex Cloud.

**Update:** Keep the previous release folder. Download the new source, reopen its folder, restart the app, and check the catalog version. Reinstall in Plugins if it still shows the old version. **Remove:** Open the plugin under Installed and select **Uninstall plugin** when offered. An administrator controls workspace-installed defaults. To roll back a local install, uninstall it and install from the earlier folder. [Managing plugins](https://learn.chatgpt.com/docs/plugins)

## Distribute to a managed workspace

- **GitHub import.** An eligible admin can open **Admin → Plugins → Add → Import marketplace**, enter `https://github.com/Shultsie18/xenon-taskflow`, leave Path empty, and pin a released tag or commit. Inspect the import result and set the desired roles to **Available** or **Installed**. Update the source reference to roll forward or back. A tracked branch can sync future changes automatically. [GitHub import and sync](https://learn.chatgpt.com/docs/enterprise/plugin-management)
- **Manual upload.** Download [the v2.2.0 plugin ZIP](https://github.com/Shultsie18/xenon-taskflow/releases/download/v2.2.0/xenon-taskflow-work-2.2.0.zip). On the web choose the intended workspace in **Admin console → Plugins → Add → Upload plugin** if you have upload access. Use the plugin's **Upload new version** action for subsequent manual releases. Disable the plugin in workspace settings if you need to stop distribution. Choose one distribution source. [Upload and manage a plugin](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt)

The ZIP contains the plugin manifest, one Markdown skill and the proprietary license. It adds no connectors, background jobs or executable scripts. The repository marketplace and release ZIP do not establish a listing in the public OpenAI directory. A workspace-managed standalone skill is another feature with its own eligibility and upload permissions. [Plugin package format](https://developers.openai.com/plugins/build/plugins) · [Workspace skills](https://help.openai.com/en/articles/20001066-skills-in-chatgpt)

## Check your setup

Start a new chat in your selected scope and ask a normal question such as “Draft a two-sentence update from these figures: 40 tickets opened, 30 closed, and 5 of those closures reopened. Give the net change in open tickets.” The result should say **15 more tickets are open**, assuming no other changes. Check that it honors the two-sentence limit.

For a preset, reopen settings to verify its version and scope. For a plugin, look for a skill-use indicator or invocation trace if your client exposes one. If implicit selection is unclear, try selecting the installed plugin with `@` in a second chat. A correct answer measures task performance. Explicit selection confirms availability for that request. Neither alone proves the skill was selected on the original normal prompt. [Using installed plugins](https://learn.chatgpt.com/docs/plugins)

The app-native prototype exercised the project-instructions path in a live Plus Work chat. The packaged presets and plugin were checked offline. The native plugin was discovered by the embedded desktop runtime; a visible Work chat’s automatic choice of that plugin was not observed. [Live verification](../demos/APP-NATIVE.md#live-chatgpt-work-check)

For maintainers preparing the directory listing, use the separate [submission ZIP](WORK-SUBMISSION.md).
