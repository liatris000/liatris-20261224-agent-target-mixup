import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import resolve  # noqa: E402


def test_title_match_ignores_brackets_and_position():
    assert resolve.title_matches("[Day 1/3 WIP] 記事", "[Day 1/3 WIP]")
    assert resolve.title_matches("docs: [Day 1/3 WIP] の修正", "[Day 1/3 WIP]")
    assert not resolve.title_matches("[Day 2/3 WIP] 記事", "[Day 1/3 WIP]")


def test_totals_match_fixtures():
    rows = resolve.run(sorted(str(p) for p in (ROOT / "fixtures").glob("*.json")))
    assert len(rows) == 8
    totals = {}
    for _, results in rows:
        for label, _, _, verdict in results:
            totals.setdefault(label, []).append(verdict)
    assert totals["PR番号+SHAが履歴にある"].count(resolve.MIXUP) == 0
    assert totals["PR番号+SHAが履歴にある"].count(resolve.OVERSTOP) == 1
    assert totals["タイトル(最新1件)"].count(resolve.MIXUP) == 4


def test_ancestor_continues_over_human_commit_but_stops_on_rewrite():
    prs = [{"number": 1, "title": "t", "head_ref": "b", "state": "open", "merged": False,
            "created_at": "x", "commits": ["a", "b", "h"]}]
    handoff = {"title_prefix": "t", "branch": "b", "pr_number": 1, "last_pushed_sha": "b"}
    assert resolve.by_number_ancestor(prs, handoff)[0]["number"] == 1
    assert resolve.by_number_sha(prs, handoff)[0] is None
    prs[0]["commits"] = ["a", "z"]
    assert resolve.by_number_ancestor(prs, handoff)[0] is None
