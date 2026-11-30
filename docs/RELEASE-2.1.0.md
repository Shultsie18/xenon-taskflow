# Xenon Nexus 2.1.0

Nexus uses public research to refine when one owner should keep a task, when parallel work is worth coordinating, and when a package is ready for downstream use. It pauses dependents after failures, preserves verified work, and rechecks affected criteria after repairs. [Evidence and design decisions](ARCHITECTURE-EVIDENCE.md)

The installer moves the active skill and five agent profiles to Nexus names. Upgrading replaces installer-owned legacy files and preserves user settings. Sol High and the Astra High QA role remain available for supported paid Codex sessions. The Work package uses the same dependency and recovery rules. [Setup and rollback](CODEX-SETUP.md) · [Work setup](WORK.md)

Verification covers installer migration, rollback, native startup rendering, package integrity and replay of earlier benchmark data. The new policy has no live-model quality or cost measurement. [Existing benchmark data](../demos/SWARM-BENCHMARK.md)

The release candidate is prepared in the private repository. Review the visibility and forking tradeoff before any public source release. [Publication checklist](../RELEASING.md)
