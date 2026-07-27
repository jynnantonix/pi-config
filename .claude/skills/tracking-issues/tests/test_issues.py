import importlib.util
import pathlib
import sys

import pytest

_SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "issues.py"
_spec = importlib.util.spec_from_file_location("issues", _SCRIPT)
assert _spec is not None and _spec.loader is not None
issues = importlib.util.module_from_spec(_spec)
# Register before exec. @dataclass's KW_ONLY check calls _is_type, which does an
# unguarded sys.modules.get(cls.__module__).__dict__ (unguarded in 3.12-3.14) — for
# an unregistered module that is None, and construction dies with AttributeError.
sys.modules["issues"] = issues
_spec.loader.exec_module(issues)


def _write(d: pathlib.Path, name: str, frontmatter: str, body: str = "") -> pathlib.Path:
    p = d / name
    p.write_text(f"---\n{frontmatter}\n---\n\n{body}", encoding="utf-8")
    return p


def test_number_comes_from_filename_not_frontmatter(tmp_path):
    # PyYAML resolves `id: 0004` to int 4 but `id: 0008` to str '0008'.
    # The parser must ignore any id field entirely.
    a = _write(tmp_path, "0004-alpha.md", "title: Alpha\nstatus: open\nid: 0099")
    b = _write(tmp_path, "0008-beta.md", "title: Beta\nstatus: open\nid: 0099")
    assert issues.parse_issue(a).number == 4
    assert issues.parse_issue(b).number == 8


def test_allocation_crosses_the_octal_boundary(tmp_path):
    for i in range(1, 8):
        _write(tmp_path, f"{i:04d}-x{i}.md", "title: X\nstatus: open")
    p8 = issues.create_issue(tmp_path, "Eighth thing", created="2026-07-26")
    assert p8.name == "0008-eighth-thing.md"
    p9 = issues.create_issue(tmp_path, "Ninth thing", created="2026-07-26")
    assert p9.name == "0009-ninth-thing.md"
    assert issues.parse_issue(p9).number == 9


def test_horizontal_rule_in_body_does_not_break_the_split(tmp_path):
    p = _write(
        tmp_path,
        "0001-hr.md",
        "title: Rule\nstatus: open",
        "Context.\n\n---\n\n## Log\n\n- 2026-07-26 — Opened.\n",
    )
    front, body = issues.split_frontmatter(p.read_text(encoding="utf-8"))
    assert "title: Rule" in front
    assert "## Log" in body
    assert issues.parse_issue(p).title == "Rule"


def test_bare_no_tag_is_coerced_to_str(tmp_path):
    # YAML 1.1 parses a bare `no` in a flow sequence as boolean False.
    p = _write(tmp_path, "0001-tags.md", "title: T\nstatus: open\ntags: [no, data]")
    assert all(isinstance(t, str) for t in issues.parse_issue(p).tags)


def test_new_quotes_a_yaml_1_1_bool_tag_so_it_round_trips(tmp_path):
    # M5: the reader coerces tags to str (see the test above), but render()
    # used to interpolate tags unquoted — `new ... --tags on,data` wrote
    # `tags: [on, data]`, which YAML 1.1 parses as `[True, 'data']`, so
    # `list --tag on` found nothing while `list --tag True` did.
    issues.create_issue(tmp_path, "Bool tag", created="2026-07-26", tags=("on", "data"))
    assert [i.title for i in issues.select(tmp_path, tag="on")] == ["Bool tag"]
    assert issues.select(tmp_path, tag="True") == []
    assert issues.lint(tmp_path) == []


def test_list_defaults_to_open_and_sorts_by_priority_then_number(tmp_path):
    _write(tmp_path, "0001-c.md", "title: C\nstatus: open\npriority: P3")
    _write(tmp_path, "0002-a.md", "title: A\nstatus: open\npriority: P1")
    _write(tmp_path, "0003-d.md", "title: D\nstatus: closed\npriority: P1")
    _write(tmp_path, "0004-b.md", "title: B\nstatus: open\npriority: P1")
    assert [i.number for i in issues.select(tmp_path, status="open")] == [2, 4, 1]
    assert [i.number for i in issues.select(tmp_path, status="all")] == [2, 3, 4, 1]


def test_select_filters_by_priority_and_by_tag(tmp_path):
    _write(tmp_path, "0001-a.md", "title: A\nstatus: open\npriority: P1\ntags: [x, y]")
    _write(tmp_path, "0002-b.md", "title: B\nstatus: open\npriority: P2\ntags: [y]")
    assert [i.number for i in issues.select(tmp_path, priority="P1")] == [1]
    assert [i.number for i in issues.select(tmp_path, priority="P2")] == [2]
    assert [i.number for i in issues.select(tmp_path, tag="x")] == [1]
    assert [i.number for i in issues.select(tmp_path, tag="y")] == [1, 2]


def test_rejects_a_badly_named_file(tmp_path):
    p = _write(tmp_path, "12-short.md", "title: Bad\nstatus: open")
    with pytest.raises(ValueError):
        issues.parse_issue(p)


def test_one_malformed_file_does_not_kill_the_listing(tmp_path):
    _write(tmp_path, "0001-good.md", "title: Good\nstatus: open\npriority: P1")
    (tmp_path / "0002-broken.md").write_text("no frontmatter here\n", encoding="utf-8")
    assert [i.number for i in issues.select(tmp_path, status="open")] == [1]


def test_created_is_validated(tmp_path):
    with pytest.raises(ValueError):
        issues.create_issue(tmp_path, "Bad date", created="banana")


def test_new_issue_round_trips_and_renders_bare_empty_fields(tmp_path):
    p = issues.create_issue(tmp_path, "Round trip", created="2026-07-26", tags=("a",))
    text = p.read_text(encoding="utf-8")
    assert "closed:\n" in text and "spec:\n" in text and "alias:\n" in text
    assert "\n\n\n" not in text
    assert issues.lint(tmp_path) == []


def test_lint_catches_bad_status_priority_and_closed_pairing(tmp_path):
    _write(
        tmp_path,
        "0001-bad.md",
        "title: B\nstatus: Open\npriority: p1\ncreated: 26-07-26\nclosed: 2026-07-26",
        "## Log\n\n- 2026-07-26 — Opened.\n",
    )
    # Per-message, not joined-and-substring: the closed-pairing message also
    # contains the word "status", so a joined `"status" in ...` check stays
    # green even if the `status not in STATUSES` check is deleted outright.
    problems = issues.lint(tmp_path)
    assert any("status 'Open' not one of" in p for p in problems)
    assert any("priority 'p1' not one of" in p for p in problems)
    assert any("created '26-07-26' is not YYYY-MM-DD" in p for p in problems)
    assert any("closed date set but status is 'Open'" in p for p in problems)


def test_lint_requires_a_log_entry_on_blocked_issues(tmp_path):
    _write(
        tmp_path,
        "0001-blocked.md",
        "title: B\nstatus: blocked\npriority: P2\ncreated: 2026-07-26",
        "## Log\n",
    )
    assert any("blocker" in p for p in issues.lint(tmp_path))


def test_closed_issues_can_be_created_for_the_pass_2_migration(tmp_path):
    p = issues.create_issue(
        tmp_path,
        "Engine core",
        created="2026-07-12",
        status="closed",
        closed="2026-07-12",
        priority="P2",
    )
    issue = issues.parse_issue(p)
    assert issue.status == "closed" and issue.closed == "2026-07-12"
    assert "migrated from the archive" in p.read_text(encoding="utf-8")
    assert issues.lint(tmp_path) == []


@pytest.mark.parametrize(
    "title",
    [
        "Engine #8 host validation",  # bare `#` starts a YAML comment
        "Fix: something",  # bare `: ` reads as a nested mapping
        "It's a trap",  # apostrophe must survive '' escaping if quoted
    ],
)
def test_title_with_yaml_special_characters_round_trips(tmp_path, title):
    # C1: render() used to interpolate title raw. "Engine #8 ..." silently
    # truncated at the `#`; "Fix: something" produced an unparseable file.
    p = issues.create_issue(tmp_path, title, created="2026-07-26")
    assert issues.parse_issue(p).title == title
    assert issues.lint(tmp_path) == []


def test_render_trailing_newline_body_and_populated_spec_round_trip(tmp_path):
    # I3: a body ending in a newline used to render a double blank line.
    # Also covers a populated `spec` field, which no prior test exercised.
    p = issues.create_issue(
        tmp_path,
        "Body and spec",
        created="2026-07-26",
        spec="docs/design/foo.md",
        body="Some context.\n",
    )
    text = p.read_text(encoding="utf-8")
    assert "\n\n\n" not in text
    issue = issues.parse_issue(p)
    assert issue.spec == "docs/design/foo.md"
    assert issues.lint(tmp_path) == []


def test_lint_catches_duplicate_issue_numbers(tmp_path):
    # I2: O_EXCL only protects the slug, not the number — two sessions can
    # both compute the same next_number() and both succeed.
    _write(
        tmp_path, "0002-alpha.md", "title: Alpha\nstatus: open\npriority: P1\ncreated: 2026-07-26"
    )
    _write(tmp_path, "0002-beta.md", "title: Beta\nstatus: open\npriority: P1\ncreated: 2026-07-26")
    assert any("duplicate issue number 0002" in p for p in issues.lint(tmp_path))


def test_one_unreadable_file_does_not_kill_the_listing(tmp_path):
    # M9: load_all/lint only caught ValueError/YAMLError, so an unreadable
    # file (e.g. a dangling symlink) raised OSError straight through.
    _write(tmp_path, "0001-good.md", "title: Good\nstatus: open\npriority: P1\ncreated: 2026-07-26")
    (tmp_path / "0002-broken.md").symlink_to(tmp_path / "does-not-exist.md")
    assert [i.number for i in issues.select(tmp_path, status="open")] == [1]


def test_new_defaults_created_to_utc_today_not_local(tmp_path, capsys, monkeypatch):
    # cmd_new used to stamp `created` from dt.date.today() (local time). A
    # sandbox running ahead of UTC after midnight UTC then dates a freshly
    # created issue a day ahead of the commit that introduces it.
    #
    # Asserting against dt.datetime.now(dt.UTC) at call time is a no-op on a
    # UTC host — local date == UTC date there, so the regression this guards
    # is invisible. Pin the clock instead by monkeypatching _today_utc, which
    # proves cmd_new goes through the UTC-only path regardless of host TZ.
    monkeypatch.setattr(issues, "_today_utc", lambda: "2099-01-02")
    exit_code = issues.main(["--issues-dir", str(tmp_path), "new", "Utc default"])
    assert exit_code == 0
    path = pathlib.Path(capsys.readouterr().out.strip())
    assert issues.parse_issue(path).created == "2099-01-02"


def test_cmd_show_prints_the_file_or_fails_with_exit_1(tmp_path, capsys):
    p = issues.create_issue(tmp_path, "Findable", created="2026-07-26")

    assert issues.main(["--issues-dir", str(tmp_path), "show", "1"]) == 0
    assert capsys.readouterr().out == p.read_text(encoding="utf-8")

    assert issues.main(["--issues-dir", str(tmp_path), "show", "9"]) == 1
    assert "no issue #0009" in capsys.readouterr().err


def test_cmd_list_defaults_to_open_status_only(tmp_path, capsys):
    _write(tmp_path, "0001-open.md", "title: Open one\nstatus: open\npriority: P1")
    _write(
        tmp_path,
        "0002-closed.md",
        "title: Closed one\nstatus: closed\npriority: P1\ncreated: 2026-07-26\nclosed: 2026-07-26",
    )
    assert issues.main(["--issues-dir", str(tmp_path), "list"]) == 0
    out = capsys.readouterr().out
    assert "#0001" in out and "Open one" in out
    assert "#0002" not in out and "Closed one" not in out
