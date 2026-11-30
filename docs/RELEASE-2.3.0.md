# Xenon Taskflow 2.3.0

Taskflow now checks whether independent release evidence covers the exact
committed Git change and every required acceptance criterion. The check
returns a failure for stale commits, dirty checkouts and incomplete
evidence. It runs locally without model calls. See the
[review walkthrough](ROUTING.md#check-release-sign-off-against-git).

The Codex installer manages the new script alongside the existing skill.
Upgrade with the same installer command. The Work skill and presets retain
their existing behavior.
