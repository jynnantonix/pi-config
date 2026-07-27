#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["PyYAML"]
# ///
"""Issue management for the predator repo.

Mechanics only. Judgement lives in ../SKILL.md.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

FILENAME_RE = re.compile(r"^(\d{4})-[a-z0-9][a-z0-9-]*\.md$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STATUSES = ("open", "in-progress", "blocked", "closed")
PRIORITIES = ("P1", "P2", "P3")
PRIORITY_ORDER = {p: i for i, p in enumerate(PRIORITIES)}
MAX_ALLOC_ATTEMPTS = 10

# .claude/skills/tracking-issues/scripts/issues.py -> repo root is 4 levels up.
# Only trust the derived root if it really is this repo: a copy of the skill
# tree elsewhere (e.g. ~/.claude/skills/) must not silently create ~/issues.
# The len() guard matters too: a copy fewer than 4 directories deep must fall
# through to the None default below, not raise IndexError at import time.
_parents = Path(__file__).resolve().parents
_ROOT = _parents[4] if len(_parents) > 4 else None
DEFAULT_ISSUES_DIR = (
    _ROOT / "issues" if _ROOT is not None and (_ROOT / "justfile").exists() else None
)


@dataclass(frozen=True)
class Issue:
    number: int
    path: Path
    title: str
    status: str
    priority: str
    created: str
    closed: str
    tags: tuple[str, ...]
    spec: str
    alias: str


def split_frontmatter(text: str) -> tuple[str, str]:
    """Return (frontmatter, body).

    Frontmatter is delimited by a first line of `---` and the NEXT line that is
    `---`. Splitting on every `---` would break on markdown horizontal rules in
    the body.
    """
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing opening --- delimiter")
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return "\n".join(lines[1:i]), "\n".join(lines[i + 1 :])
    raise ValueError("missing closing --- delimiter")


def parse_issue(path: Path) -> Issue:
    m = FILENAME_RE.match(path.name)
    if m is None:
        raise ValueError(f"{path.name}: filename must match NNNN-slug.md")
    front, _ = split_frontmatter(path.read_text(encoding="utf-8"))
    data = yaml.safe_load(front) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: frontmatter must be a mapping")

    def field(key: str) -> str:
        value = data.get(key)
        return "" if value is None else str(value)

    raw_tags = data.get("tags") or []
    if not isinstance(raw_tags, list):
        raise ValueError(f"{path.name}: tags must be a list")

    # str() coercion: YAML 1.1 parses bare on/off/yes/no as booleans.
    return Issue(
        number=int(m.group(1)),
        path=path,
        title=field("title"),
        status=field("status"),
        priority=field("priority"),
        created=field("created"),
        closed=field("closed"),
        tags=tuple(str(t) for t in raw_tags),
        spec=field("spec"),
        alias=field("alias"),
    )


def load_all(issues_dir: Path) -> list[Issue]:
    """Parse every well-named issue, warning about — not dying on — bad ones."""
    found = []
    for path in sorted(issues_dir.glob("*.md")):
        if not FILENAME_RE.match(path.name):
            continue
        try:
            found.append(parse_issue(path))
        except (ValueError, yaml.YAMLError, OSError) as exc:
            print(f"warning: skipping {path.name}: {exc}", file=sys.stderr)
    return found


def select(
    issues_dir: Path,
    status: str = "open",
    priority: str | None = None,
    tag: str | None = None,
) -> list[Issue]:
    found = load_all(issues_dir)
    if status != "all":
        found = [i for i in found if i.status == status]
    if priority:
        found = [i for i in found if i.priority == priority]
    if tag:
        found = [i for i in found if tag in i.tags]
    found.sort(key=lambda i: (PRIORITY_ORDER.get(i.priority, len(PRIORITIES)), i.number))
    return found


def _log_entries(body: str) -> list[str]:
    tail = body.split("## Log", 1)[-1]
    return [ln for ln in tail.splitlines() if ln.strip().startswith("- ")]


def lint(issues_dir: Path) -> list[str]:
    """Return one message per invariant violation. Empty means clean."""
    problems: list[str] = []
    numbers: dict[int, list[str]] = {}
    for path in sorted(issues_dir.glob("*.md")):
        name = path.name
        if not FILENAME_RE.match(name):
            problems.append(f"{name}: filename must match NNNN-slug.md")
            continue
        try:
            issue = parse_issue(path)
            _, body = split_frontmatter(path.read_text(encoding="utf-8"))
        except (ValueError, yaml.YAMLError, OSError) as exc:
            problems.append(f"{name}: {exc}")
            continue
        numbers.setdefault(issue.number, []).append(name)
        if not issue.title:
            problems.append(f"{name}: title is empty")
        if issue.status not in STATUSES:
            problems.append(f"{name}: status {issue.status!r} not one of {STATUSES}")
        if issue.priority not in PRIORITIES:
            problems.append(f"{name}: priority {issue.priority!r} not one of {PRIORITIES}")
        if not DATE_RE.match(issue.created):
            problems.append(f"{name}: created {issue.created!r} is not YYYY-MM-DD")
        if issue.status == "closed" and not DATE_RE.match(issue.closed):
            problems.append(f"{name}: status is closed but closed date is missing")
        if issue.status != "closed" and issue.closed:
            problems.append(f"{name}: closed date set but status is {issue.status!r}")
        if "## Log" not in body:
            problems.append(f"{name}: missing a ## Log section")
        elif issue.status == "blocked" and not _log_entries(body):
            problems.append(f"{name}: blocked issues need a Log entry naming the blocker")
    for number, names in sorted(numbers.items()):
        if len(names) > 1:
            problems.append(f"duplicate issue number {number:04d}: {', '.join(sorted(names))}")
    return problems


def slugify(title: str, max_words: int = 6) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if not slug:
        raise ValueError(f"title produces an empty slug: {title!r}")
    return "-".join(slug.split("-")[:max_words])


def next_number(issues_dir: Path) -> int:
    highest = 0
    for path in issues_dir.glob("*.md"):
        m = FILENAME_RE.match(path.name)
        if m:
            highest = max(highest, int(m.group(1)))
    return highest + 1


def _scalar(v: str) -> str:
    """YAML-safe single-line scalar. Empty renders bare.

    yaml.safe_load raises (rather than mismatching) for some plain-scalar-
    breaking input — e.g. a mid-string ": " reads as a nested mapping and is a
    ScannerError, not just a value that fails to round-trip. Either outcome
    means the bare form is unsafe, so both take the quoted branch.
    """
    if not v:
        return ""
    try:
        round_trips = yaml.safe_load(f"x: {v}").get("x") == v
    except yaml.YAMLError:
        round_trips = False
    if round_trips:
        return f" {v}"
    return " '" + v.replace("'", "''") + "'"


def _flow_item(v: str) -> str:
    """YAML-safe scalar for one item of a `tags: [...]` flow sequence.

    Same round-trip hazard _scalar guards against — YAML 1.1 resolves a bare
    `on`/`off`/`yes`/`no`/`true`/`false`/`null` to a boolean or null rather
    than the literal string — but checked in flow-sequence context (`[v]`)
    rather than `key: value` context, and without _scalar's leading space.
    """
    try:
        round_trips = yaml.safe_load(f"[{v}]") == [v]
    except yaml.YAMLError:
        round_trips = False
    if round_trips:
        return v
    return "'" + v.replace("'", "''") + "'"


def render(
    title: str,
    created: str,
    status: str,
    priority: str,
    tags: tuple[str, ...],
    spec: str,
    closed: str,
    body: str,
) -> str:
    """Build a complete issue file. Empty fields render bare, like `closed:`."""
    opened = "Opened." if status != "closed" else "Closed — migrated from the archive."
    # One blank line after the frontmatter, then the context paragraph if there
    # is one, then the Log. Never two blank lines in a row.
    context = f"\n{body.strip()}\n\n" if body.strip() else "\n"
    return (
        "---\n"
        f"title:{_scalar(title)}\n"
        f"status: {status}\n"
        f"priority: {priority}\n"
        f"created: {created}\n"
        f"closed:{f' {closed}' if closed else ''}\n"
        f"tags: [{', '.join(_flow_item(t) for t in tags)}]\n"
        f"spec:{_scalar(spec)}\n"
        "alias:\n"
        "---\n"
        f"{context}"
        "## Log\n\n"
        f"- {created} — {opened}\n"
    )


def create_issue(
    issues_dir: Path,
    title: str,
    created: str,
    priority: str = "P2",
    tags: tuple[str, ...] = (),
    spec: str = "",
    body: str = "",
    status: str = "open",
    closed: str = "",
) -> Path:
    if not DATE_RE.match(created):
        raise ValueError(f"created must be YYYY-MM-DD, got {created!r}")
    issues_dir.mkdir(parents=True, exist_ok=True)
    slug = slugify(title)
    content = render(title, created, status, priority, tags, spec, closed, body)
    for _ in range(MAX_ALLOC_ATTEMPTS):
        path = issues_dir / f"{next_number(issues_dir):04d}-{slug}.md"
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
        except FileExistsError:
            continue  # lost the race; re-scan and take the next number
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
        return path
    raise RuntimeError(f"could not allocate an issue number after {MAX_ALLOC_ATTEMPTS} attempts")


def cmd_list(args: argparse.Namespace) -> int:
    for issue in select(args.issues_dir, args.status, args.priority, args.tag):
        print(
            f"#{issue.number:04d}  {issue.priority or '--':<3}  {issue.status:<11}  {issue.title}"
        )
    return 0


def _today_utc() -> str:
    """UTC calendar date, as an ISO string.

    Factored out of cmd_new so a test can monkeypatch this one function to
    pin the clock, rather than asserting against dt.datetime.now(dt.UTC) at
    call time — which only proves UTC (vs. local) is used on a host whose TZ
    happens to differ from UTC, and is a no-op everywhere else.
    """
    return dt.datetime.now(dt.UTC).date().isoformat()


def cmd_new(args: argparse.Namespace) -> int:
    tags = tuple(t.strip() for t in args.tags.split(",") if t.strip()) if args.tags else ()
    path = create_issue(
        args.issues_dir,
        args.title,
        created=args.created or _today_utc(),
        priority=args.priority,
        tags=tags,
        spec=args.spec,
        body=args.body,
        status=args.status,
        closed=args.closed,
    )
    print(path)
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    for issue in load_all(args.issues_dir):
        if issue.number == args.number:
            print(issue.path.read_text(encoding="utf-8"), end="")
            return 0
    print(f"no issue #{args.number:04d}", file=sys.stderr)
    return 1


def cmd_check(args: argparse.Namespace) -> int:
    if not args.issues_dir.exists():
        print(f"{args.issues_dir}: no such directory", file=sys.stderr)
        return 1
    # A present-but-empty directory is NOT an error, deliberately: the
    # scenario workflow in the skill's own SDD plan deletes and recreates
    # issues/ between runs, and empty is a legitimate transient state there.
    # A MISSING directory is different — that means the check ran without
    # looking at anything, which is the anti-pattern this function used to be.
    problems = lint(args.issues_dir)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--issues-dir",
        type=Path,
        default=DEFAULT_ISSUES_DIR,
        required=DEFAULT_ISSUES_DIR is None,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="list issues (frontmatter only)")
    p_list.add_argument("--status", default="open", choices=[*STATUSES, "all"])
    p_list.add_argument("--priority", choices=PRIORITIES)
    p_list.add_argument("--tag")
    p_list.set_defaults(func=cmd_list)

    p_new = sub.add_parser("new", help="create an issue with the next unused number")
    p_new.add_argument("title")
    p_new.add_argument("--priority", default="P2", choices=PRIORITIES)
    p_new.add_argument("--status", default="open", choices=STATUSES)
    p_new.add_argument("--closed", default="", help="YYYY-MM-DD; use with closed status")
    p_new.add_argument("--tags", default="")
    p_new.add_argument("--spec", default="")
    p_new.add_argument("--body", default="")
    p_new.add_argument("--created", default=None, help="YYYY-MM-DD; defaults to today (UTC)")
    p_new.set_defaults(func=cmd_new)

    p_show = sub.add_parser("show", help="print one issue in full")
    p_show.add_argument("number", type=int)
    p_show.set_defaults(func=cmd_show)

    p_check = sub.add_parser("check", help="validate every issue; exit 1 on problems")
    p_check.set_defaults(func=cmd_check)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
