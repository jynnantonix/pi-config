---
description: Fresh read-only review of a design spec + implementation plan before execution — dispatches the plan-reviewer agent, then triages findings and loops fixes → re-review until it passes.
argument-hint: "[<spec-path> <plan-path>] [+extra sources…]"
---

Run a fresh, read-only **pre-execution review** of the design spec + implementation plan
using the `plan-reviewer` subagent, then triage the findings and loop
fixes → re-review until it passes.

`$ARGUMENTS` (optional): explicit `<spec> <plan>` paths override the target; `+source`
tokens or free text (e.g. `+binance`, `+the incident report`) add review sources beyond
the defaults. With no arguments, use the spec + plan under discussion in this session.

## Steps

1. **Build the brief.** Read the spec, the plan, docs/ARCHITECTURE.md, and `docs/learnings/`,
   anchored on the spec's stated **goal and success criteria**. Grep the plan for the
   files, structs, and line anchors it touches, then write a tight **risk spotlight** —
   the areas of THIS plan most likely to bite (does it actually achieve the goal;
   determinism/serde; borrow-checker; pinned-API facts; journal/fixture shapes;
   context-free-subagent instruction gaps) — plus the external docs its claims depend on.
   Priorities for the reviewer, not a ceiling.

2. **Dispatch `plan-reviewer`** (Agent tool, `subagent_type: plan-reviewer`, fable) with
   the spec path, plan path, milestone, touched files/anchors, risk spotlight, and
   sources. Keep the returned handle — re-review reuses the SAME agent.

3. **Triage.** Present the findings grouped Critical / Important / Minor with a short
   summary (what's load-bearing, what's cheap), and note the VERDICT.

4. **Resolve → re-review.** Apply fixes directly when they're straightforward or align
   with principles already discussed this session; reserve one-at-a-time discussion for
   findings that need a design decision or other input from me. Then re-dispatch the same
   reviewer via **SendMessage** (not a fresh agent) with the changes, and repeat until
   `VERDICT: PASS`.

The `plan-reviewer` is strictly read-only: every edit happens here in the main session,
never inside the subagent.
