# 定期実行のAIに、触るPRをどの鍵で探させるか

定期実行のエージェントが「前の回の続き」を触るときに、作業対象の PR を何の鍵で探すか(タイトル検索・ブランチ名・PR 番号・head SHA)を、取り違えが起きやすい 8 つの状況に並べて比べる CLI とフィクスチャ。

PR 一覧は架空のもので、GitHub の API は呼ばない。

## 前提

- Python 3.11 以上(3.13.18 で確かめた)。本体は標準ライブラリだけで動く
- テストを流すときだけ pytest(9.1.1 で確かめた)。`pip install -r requirements.txt`

## 動かし方

```bash
git clone https://github.com/liatris000/liatris-20261224-agent-target-mixup.git
cd liatris-20261224-agent-target-mixup
python3 resolve.py fixtures/*.json            # 状況 × 鍵の表
python3 resolve.py --detail fixtures/*.json   # 鍵ごとに選んだ PR と止まった理由
pip install -r requirements.txt && python3 -m pytest -q
```

フィクスチャは `fixtures/*.json` に 1 状況 1 ファイルで置いてある。`handoff` が前の回から引き継いだ情報、`prs` が PR 一覧、`expected` が正しい対象(止まるべき状況では `null`)。状況を足すときは同じ形のファイルを置けばよい。

## 期待される出力

`python3 resolve.py fixtures/*.json`:

| 状況 | 期待 | タイトル(最新1件) | タイトル(1件のみ) | ブランチ名 | PR番号 | PR番号+head SHA一致 | PR番号+SHAが履歴にある |
|---|---|---|---|---|---|---|---|
| 01_baseline | #12 | #12 | #12 | #12 | #12 | #12 | #12 |
| 02_two_open | #87 | **#88 取り違え** | **停止 止まりすぎ** | #87 | #87 | #87 | #87 |
| 03_branch_reused | 止まる | **#52 取り違え** | **#52 取り違え** | **#52 取り違え** | 停止 | 停止 | 停止 |
| 04_human_commit | #80 | #80 | #80 | #80 | #80 | **停止 止まりすぎ** | #80 |
| 05_rewritten | 止まる | **#81 取り違え** | **#81 取り違え** | **#81 取り違え** | **#81 取り違え** | 停止 | 停止 |
| 06_closed_and_lookalike | 止まる | **#91 取り違え** | **#91 取り違え** | 停止 | 停止 | 停止 | 停止 |
| 07_title_not_renamed | #100 | **停止 止まりすぎ** | **停止 止まりすぎ** | #100 | #100 | #100 | #100 |
| 08_handoff_partial | #110 | #110 | #110 | #110 | **停止 止まりすぎ** | **停止 止まりすぎ** | **停止 止まりすぎ** |
| 正しい(件) | | 3 | 3 | 6 | 6 | 6 | 7 |
| 取り違え(件) | | 4 | 3 | 2 | 1 | 0 | 0 |
| 止まりすぎ(件) | | 1 | 2 | 0 | 1 | 2 | 1 |

判定の意味:

- 正しい: 期待どおりの PR を取った、または止まるべき状況で止まった
- 取り違え: 別の PR を取った、または止まるべき状況で続けた
- 止まりすぎ: 続けてよい PR があったのに止まった

`python3 resolve.py --detail fixtures/*.json` の抜粋:

```text
## 04_human_commit: 前の回の push の上に、人が修正コミットを 1 つ足した
- PR番号+head SHA一致: 停止(head h1 が最後の push e1 と違う) → 止まりすぎ
- PR番号+SHAが履歴にある: #80(最後の push の上に 1 コミット) → 正しい
```

## 確かめていない範囲

- 件数は、この 8 状況を自分で選んで作ったときの数で、実際の運用で各状況が起きる頻度ではない。状況を足せば表は変わる
- GitHub の API・検索は呼んでいない。タイトル検索は「記号を捨てた語の並びがタイトルのどこかに現れれば一致」として模している。GitHub の `in:title` 検索で `"[Day 1/3 WIP]"` と `"Day 1 3 WIP"` が同じ件数を返すことは 1 つの repo で確かめたが、検索の一致規則を全部再現してはいない
- 「SHA が履歴にある」は PR の commits の一覧に含まれるかで見ている。実際の repo では `git merge-base --is-ancestor <SHA> <head>` で確かめる想定で、そのコマンドを組み込んだ版は動かしていない

## 記事

https://zenn.dev/liatris/articles/20261224-agent-target-mixup

## License

MIT
