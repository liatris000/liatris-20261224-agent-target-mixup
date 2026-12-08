"""定期実行のエージェントが「どの PR が自分の作業対象か」を探す鍵を、同じ状況に並べて比べる。

使い方:
    python3 resolve.py fixtures/*.json            # 状況 × 鍵の Markdown 表
    python3 resolve.py --detail fixtures/*.json   # 鍵ごとの選んだ PR と止まった理由
"""

import json
import re
import sys
from pathlib import Path

CORRECT, MIXUP, OVERSTOP = "正しい", "取り違え", "止まりすぎ"


def tokens(text):
    """GitHub の検索のように、記号を捨てて語の並びにする。`[Day 1/3 WIP]` は `day 1 3 wip` になる。"""
    return re.findall(r"[0-9a-z]+", text.lower())


def title_matches(title, prefix):
    """タイトルのどこかに prefix の語の並びが連続して現れるか(先頭でなくても一致する)。"""
    t, p = tokens(title), tokens(prefix)
    return any(t[i:i + len(p)] == p for i in range(len(t) - len(p) + 1))


def open_prs(prs):
    return [pr for pr in prs if pr["state"] == "open"]


def by_title_first(prs, handoff):
    """タイトル検索で当たった open の PR のうち、いちばん新しい 1 本を取る(--limit 1 相当)。"""
    hits = [pr for pr in open_prs(prs) if title_matches(pr["title"], handoff["title_prefix"])]
    if not hits:
        return None, "タイトルが一致する open の PR が無い"
    return max(hits, key=lambda pr: pr["created_at"]), f"{len(hits)} 本ヒット、最新を採用"


def by_title_unique(prs, handoff):
    """タイトル検索で当たった open の PR が 1 本のときだけ取る。0 本・2 本以上なら止まる。"""
    hits = [pr for pr in open_prs(prs) if title_matches(pr["title"], handoff["title_prefix"])]
    if len(hits) != 1:
        return None, f"タイトルが一致する open の PR が {len(hits)} 本"
    return hits[0], "1 本だけヒット"


def by_branch(prs, handoff):
    """引き継いだブランチ名を head に持つ open の PR が 1 本のときだけ取る。"""
    branch = handoff.get("branch")
    if not branch:
        return None, "ブランチ名が引き継がれていない"
    hits = [pr for pr in open_prs(prs) if pr["head_ref"] == branch]
    if len(hits) != 1:
        return None, f"head が {branch} の open の PR が {len(hits)} 本"
    return hits[0], f"head が {branch}"


def _by_number(prs, handoff):
    num = handoff.get("pr_number")
    if num is None:
        return None, "PR 番号が引き継がれていない"
    pr = next((p for p in prs if p["number"] == num), None)
    if pr is None:
        return None, f"#{num} が一覧に無い"
    if pr["state"] != "open":
        return None, f"#{num} は {'merge' if pr['merged'] else 'close'} 済み"
    return pr, f"#{num} は open"


def by_number(prs, handoff):
    """前の回が書き残した PR 番号を引き、open なら取る。"""
    return _by_number(prs, handoff)


def by_number_sha(prs, handoff):
    """PR 番号で引き、さらに head SHA が前の回の最後の push と一致するときだけ取る。"""
    pr, why = _by_number(prs, handoff)
    if pr is None:
        return None, why
    sha = handoff.get("last_pushed_sha")
    if not sha:
        return None, "最後に push した SHA が引き継がれていない"
    if pr["commits"][-1] != sha:
        return None, f"head {pr['commits'][-1]} が最後の push {sha} と違う"
    return pr, "head SHA が一致"


def by_number_ancestor(prs, handoff):
    """PR 番号で引き、前の回の最後の push がブランチの履歴に残っているときだけ取る。

    上に人のコミットが足されただけなら続け、履歴が書き換えられて消えていたら止まる。
    """
    pr, why = _by_number(prs, handoff)
    if pr is None:
        return None, why
    sha = handoff.get("last_pushed_sha")
    if not sha:
        return None, "最後に push した SHA が引き継がれていない"
    if sha not in pr["commits"]:
        return None, f"最後の push {sha} がブランチの履歴に無い"
    added = len(pr["commits"]) - pr["commits"].index(sha) - 1
    return pr, f"最後の push の上に {added} コミット"


RESOLVERS = [
    ("タイトル(最新1件)", by_title_first),
    ("タイトル(1件のみ)", by_title_unique),
    ("ブランチ名", by_branch),
    ("PR番号", by_number),
    ("PR番号+head SHA一致", by_number_sha),
    ("PR番号+SHAが履歴にある", by_number_ancestor),
]


def classify(picked, expected):
    """正しい: 期待どおりの PR を取った、または止まるべき状況で止まった。
    取り違え: 別の PR を取った、または止まるべき状況で続けた。
    止まりすぎ: 続けてよい PR があったのに止まった。
    """
    got = picked["number"] if picked else None
    if got == expected:
        return CORRECT
    if got is None:
        return OVERSTOP
    return MIXUP


def run(paths):
    rows = []
    for path in paths:
        sc = json.loads(Path(path).read_text(encoding="utf-8"))
        results = []
        for label, fn in RESOLVERS:
            picked, why = fn(sc["prs"], sc["handoff"])
            results.append((label, picked, why, classify(picked, sc["expected"])))
        rows.append((sc, results))
    return rows


def render_table(rows):
    labels = [label for label, _ in RESOLVERS]
    out = ["| 状況 | 期待 | " + " | ".join(labels) + " |", "|---|---|" + "---|" * len(labels)]
    totals = {label: {CORRECT: 0, MIXUP: 0, OVERSTOP: 0} for label in labels}
    for sc, results in rows:
        exp = f"#{sc['expected']}" if sc["expected"] else "止まる"
        cells = []
        for label, picked, _, verdict in results:
            totals[label][verdict] += 1
            got = f"#{picked['number']}" if picked else "停止"
            cells.append(got if verdict == CORRECT else f"**{got} {verdict}**")
        out.append(f"| {sc['name']} | {exp} | " + " | ".join(cells) + " |")
    for verdict in (CORRECT, MIXUP, OVERSTOP):
        out.append(f"| {verdict}(件) | | " + " | ".join(str(totals[lb][verdict]) for lb in labels) + " |")
    return "\n".join(out)


def render_detail(rows):
    out = []
    for sc, results in rows:
        out.append(f"## {sc['name']}: {sc['description']}")
        for label, picked, why, verdict in results:
            got = f"#{picked['number']}" if picked else "停止"
            out.append(f"- {label}: {got}({why}) → {verdict}")
        out.append("")
    return "\n".join(out)


def main(argv):
    detail = "--detail" in argv
    paths = sorted(a for a in argv if not a.startswith("--"))
    if not paths:
        print(__doc__, file=sys.stderr)
        return 2
    rows = run(paths)
    print(render_detail(rows) if detail else render_table(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
