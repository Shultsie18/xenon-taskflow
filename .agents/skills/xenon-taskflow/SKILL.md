---
name: xenon-taskflow
description: Apply the installed Xenon Taskflow plan to choose direct work, bounded discovery or a swarm, with evidence-based independent review.
---

# Xenon Taskflow

Use the plan in the effective AGENTS instructions. Without an installed plan, work directly and run targeted checks.

Keep linked decisions and shared-state edits with one owner. Use parallel workers for ready packages with stable boundaries and independently checkable results. Give each worker only the contract and evidence it needs. The lead session verifies incoming results before handing them to dependent work. Pause affected dependents when a package fails or changes a shared interface. Preserve verified work and retry only after addressing the failure or confirming it was transient.

Verify the integrated revision or artifact. For required review, use a matching independent reviewer and recheck affected criteria after material changes. Report missing evidence or sign-off as pending.

For required release sign-off on a committed Git change, run this skill's `scripts/review.py` in a clean target checkout. Run `prepare --base <revision> --check "<acceptance criterion>"` (repeat `--check` as needed). Keep the scope and receipt outside the checkout. Reuse a receipt if it covers this scope and its evidence still applies. Otherwise give the scope's exact base, head and required checks to the independent reviewer. Have them return schema 1 JSON with the same base and head and a `checks` object keyed by criterion. Each result contains `status` (`pass`, `fail` or `unverified`) and concrete `evidence`. Run `verify <scope.json> <receipt.json>` before claiming sign-off. Judge the evidence and reviewer eligibility separately.
