---
description: Execute an approved implementation plan via subagent-driven-development, layering on predator's model tiers and task grouping, then a whole-branch /code-review and finalize.
argument-hint: "[<plan-path>]"
---

Execute the **approved** plan (it should have passed `/review-plan`) with the
**superpowers:subagent-driven-development** skill. `$ARGUMENTS` optionally names the plan
file; otherwise use the plan approved in this session.

The skill drives the mechanics, and this repo's `CLAUDE.md` §Subagent-driven-development
section governs the predator specifics (the `just check-*` per-task gate, controller-owned
issue Logs, jj, per-task reviewers fed `jj diff`). Layer on:

- **Model selection** (replaces the skill's generic tiers): implementers by complexity —
  **sonnet** default, **opus** for groups needing careful reasoning (intricate logic,
  subtle cross-cutting changes, numerics, debugging-prone work), **haiku** only for purely
  mechanical transcription. Per-task reviewers one tier above their implementer:
  haiku → sonnet, sonnet → opus, **opus → fable**.
- **Group related or small tasks** into a single dispatch rather than strictly
  one-per-task, to avoid per-subagent overhead.

For the **final whole-branch review** (replacing the skill's default final reviewer and
`finishing-a-development-branch` step): once every task is complete, run the
**`/code-review` skill at high effort** over the whole change (`jj diff --from
<branch-base> --to @`). Fix findings that don't need discussion; escalate any that need a
design decision or my input and walk those with me one at a time. Verify the fixes with a
re-review **subagent** (hand it the findings list and the fix `jj diff`) rather than
re-invoking `/code-review`, looping fix ↔ that same subagent until it confirms every
finding is resolved. Both the `/code-review` pass and the re-review subagent use the
session model (the dispatch default — don't pin a model here, unlike the per-task roles
above). Then finalize per this repo's conventions (update the relevant issues + touched
docs; deferred findings go to the `accepted-review-minors` issue).
