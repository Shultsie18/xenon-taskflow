# Submit Xenon Taskflow to the Plugin Directory

Build the directory ZIP from the repository root.

```sh
python3 work/package.py --directory
unzip -t dist/xenon-taskflow-directory-2.2.1.zip
```

The upload package contains one skill, the listing, the icon and the license.
Its prompts cover research and writing, checking figures, and reviewing a
release checklist. The desktop and managed-workspace ZIP still builds with
`python3 work/package.py`.

In [OpenAI's Plugins dashboard](https://platform.openai.com/plugins), select the
organization and verified publisher for Taskflow. Upload the directory ZIP and
check the saved listing and scan results. Confirm availability and the policy
attestations in the dashboard before submission. The skill uses the host's
existing capabilities and adds no MCP connection, reviewer login, or recorded
demo requirement. [Submission guide](https://developers.openai.com/plugins/deploy/submission)
