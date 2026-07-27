---
name: tracking-issues
description: Use when the user mentions a bug, feature request, task, or
  follow-up worth remembering; asks what is outstanding, in progress, or
  blocked; says a piece of work is finished; or when a review defers a finding.
---

# Tracking issues

Work items live in `issues/`, one file each. Numbering, listing, filtering,
and validation belong to the script; this file covers judgement:

```
.claude/skills/tracking-issues/scripts/issues.py --help
```

## Capturing is not investigating

A capture request produces **one issue per item, and nothing else**:

1. `issues.py list --status all` once, to catch duplicates
2. `issues.py new "<title>" --priority <P> [--tags a,b] [--spec <path>]` per item.
3. Body: two or three sentences — what the work is, why it isn't done now.
4. Stop.

**Reading source files to write an issue body means you've left capture and
started the work.**

## What is an issue

Something someone could pick up and work.

- Durable, non-obvious knowledge → `docs/learnings/`. Not an issue.
- A campaign's results → its dated spec's §12/§13 stays canonical; the Log
  just points at it.
- A deferred review minor → **one row** in `accepted-review-minors`: an
  anchor (spec path + addendum §, or source path for code review), then one
  line. Detail stays at the anchor — **a row needing a paragraph is a real
  issue, not a minor.** Delete a row once its cluster is fixed, superseded,
  or its anchoring code no longer exists — the archive holds the history.

## Log

`- YYYY-MM-DD — <what happened and why>`, oldest to newest.

The session owner writes it — **never delegate to a subagent**, it sees only
its own task and overclaims.

Update at the end of a session where progress is made on the issue.

**A `blocked` issue's newest entry must name the blocker.** `issues.py check`
enforces that an entry exists; naming the blocker is yours.

Every state change is a hand edit. Run `just check-skills` afterward — it
runs `issues.py check` plus the rest of the gate.

## References

`#NNNN`, always four digits — `#0004` — in jj descriptions and prose. A bare
`#N` is an **engine milestone** (`#0`–`#8`), a separate namespace: never write
`#4` meaning an issue.
