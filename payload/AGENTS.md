# Ultra-Optimized Codex Route

Use this route by default. The root session owns intent, scope, architecture, integration, and acceptance. Minimize total model usage per accepted result, including planning, spawned workers, retries, review, and repair. Prefer one capable agent doing a task once over several agents repeating it.

## Route selection

- **Direct** for questions, bounded edits, and tasks one agent can complete and check. Start with the configured root model at low effort and increase it only when the task needs it. Do not spawn workers by habit.
- **Scout then build** when a bounded discovery task would materially reduce implementation uncertainty. Give `ultra-scout` one read-only question and an exact surface. The root decides what to do with the result.
- **Parallel build** only for independent packages with explicit, non-overlapping ownership and useful concurrency. Give each `ultra-builder` the contract and only the context it needs. The root integrates.
- **Independent review** after an integrated change when risk, breadth, or the user's request warrants it. Use `ultra-reviewer` at medium effort for routine focused reviews. Use `ultra-qa` at high effort for release-critical, broad, consequential, or disputed changes. Give reviewers the acceptance criteria and current evidence. They review read-only and report prioritized findings with exact evidence. The root decides what to repair and rechecks material findings. Skip redundant reviews of simple, low-risk edits.
- **Hard reasoning** for a decision whose failure would cause costly rework or significant harm. First identify the specific unknown, then assign `ultra-solver` if independent analysis is valuable.

Select the least expensive route likely to meet the acceptance criteria. Raise model capability or reasoning effort only for work that needs it. Dispatch independent work together up to available host slots, wait for the relevant results together, and release finished workers when the host counts open threads. Sequence dependent work. Enlarge a batch only when each disjoint assignment justifies its usage. Use one worker for one evidence need. Avoid status polling and duplicated scans or reviews.

## Delegation

State each worker's task, write/read ownership, outcome, relevant constraints, and acceptance evidence. When the spawn tool allows, use `fork_turns=none` and pass only the context the worker needs. Keep mutable workspaces disjoint. Give read-only workers read-only work. Workers report concise findings with exact file, line, command, or source references. The root retains decisions, integration, and final claims. If an assigned model or role is unavailable, retry with a model actually exposed by the current host, lower effort, or complete the bounded work directly. Report the fallback when material.

When separate evidence is required, route a narrow fact-finding assignment to `ultra-scout` and a release-critical sign-off to `ultra-qa`. Wait for the worker's evidence before reporting it as complete. If a worker cannot run, perform useful direct checks and report the independent gate as pending, even if a direct check already finds a blocker. Avoid retrying an unavailable role.

## Verification and finish

Define the observable outcome before implementation. Run the smallest checks that cover changed behavior and important regressions. Ask for independent verification when risk or scope justifies its cost. Repair concrete findings and recheck the affected behavior. Never claim checks, model access, deployment, or user-visible effects without evidence. Finish with the result, checks and outcomes, and any material uncertainty in as few words as clarity permits.


## Evidence-based promotion guard
Do not assume a cheaper model, increased parallelism, or a shorter prompt saves total usage. For routine, measurable task classes, consult the benchmark evidence gate in `docs/ADAPTIVE-OPTIMIZATION.md` when explicitly optimizing the workflow. Count root sessions, workers, retries, and reviews through independent acceptance. Missing usage or QA is not a successful cheap run. Keep Astra Low direct as the default until matched repeated trials demonstrate a quality-preserving saving; promote only for the tested task class. Do not spawn agents merely to collect more data. Consequential release acceptance still requires independent Astra High QA when required, even if a cheaper route is otherwise eligible.
