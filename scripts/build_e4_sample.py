#!/usr/bin/env python3
"""Build the E4 free-sample pack from the published data site.

The homepage promises "7 天免费样例" (daily JSON/CSV + history snapshots +
any-two-day delta). This script turns that promise into an artifact that can
be attached to a reply the moment someone asks for it.

Inputs (all already published):
  docs/data/api/latest.json          full snapshot: 10 boards x TOP50
  docs/data/api/history/<date>.json  compact snapshots {books: {id: [read, shelf]}}

Outputs:
  var/e4-sample/README.md
  var/e4-sample/latest.json
  var/e4-sample/csv/<board>.csv          one CSV per board (latest snapshot)
  var/e4-sample/history/<date>.json      compact snapshots (as published)
  var/e4-sample/delta_example.csv        day-over-day delta between the two
                                         most recent snapshots (id-join to titles)
  var/e4-sample.zip                      everything above

Zero tokens; pure stdlib.
"""
import csv
import glob
import json
import os
import shutil
import zipfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = os.path.join(ROOT, "docs", "data", "api")
OUT = os.path.join(ROOT, "var", "e4-sample")
ZIP = os.path.join(ROOT, "var", "e4-sample.zip")

CSV_FIELDS = [
    "rank", "title", "author", "read", "read_all", "shelf", "shelf_hist",
    "shelf_rate_14d", "words", "score", "status", "chapters",
    "read_per_10k_words", "tags", "book_id",
]


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def board_slug(name, algo):
    safe = "".join(ch if ch.isalnum() else "_" for ch in name)
    return f"{algo}_{safe}.csv"


def write_board_csv(board, path):
    rows = board.get("rows") or []
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        for r in rows:
            read = r.get("read") or 0
            words = r.get("words") or 0
            shelf = r.get("shelf") or 0
            read14 = r.get("read") or 0
            w.writerow({
                "rank": r.get("rank"),
                "title": r.get("title"),
                "author": r.get("author"),
                "read": read,
                "read_all": r.get("read_all"),
                "shelf": shelf,
                "shelf_hist": r.get("shelf_hist"),
                "shelf_rate_14d": f"{shelf / read14 * 100:.2f}%" if read14 else "",
                "words": words,
                "score": r.get("score"),
                "status": r.get("status"),
                "chapters": r.get("chapters"),
                "read_per_10k_words": f"{read / (words / 10000):.2f}" if words else "",
                "tags": "/".join(r.get("tags") or []),
                "book_id": r.get("id"),
            })
    return len(rows)


def write_delta_example(hist_files, latest):
    """Compare the two most recent compact snapshots; join titles from latest."""
    if len(hist_files) < 2:
        return None
    a_path, b_path = hist_files[-2], hist_files[-1]
    a, b = load_json(a_path), load_json(b_path)
    a_books, b_books = a.get("books") or {}, b.get("books") or {}
    title_by_id = {}
    for board in latest.get("boards") or []:
        for r in board.get("rows") or []:
            title_by_id[r["id"]] = (r.get("title"), r.get("author"), board.get("name"))

    rows = []
    for bid, vals in b_books.items():
        if bid not in a_books:
            continue
        read_b, shelf_b = vals[0], vals[1]
        title_b = vals[2] if len(vals) > 2 else ""
        algo_b = vals[3] if len(vals) > 3 else ""
        read_a, shelf_a = a_books[bid][0], a_books[bid][1]
        d_read = read_b - read_a
        pct = (d_read / read_a * 100) if read_a else 0.0
        title, author, board = title_by_id.get(bid, (title_b, "", algo_b))
        if not board:
            board = algo_b
        rows.append({
            "book_id": bid, "title": title, "author": author, "board_last_seen": board,
            "read_from": read_a, "read_to": read_b, "delta": d_read,
            "delta_pct": round(pct, 2), "shelf_delta": shelf_b - shelf_a,
        })
    rows.sort(key=lambda r: r["delta"], reverse=True)

    path = os.path.join(OUT, "delta_example.csv")
    fields = ["book_id", "title", "author", "board_last_seen", "read_from", "read_to",
              "delta", "delta_pct", "shelf_delta"]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    return {
        "from": os.path.basename(a_path), "to": os.path.basename(b_path),
        "from_generated_at": a.get("generated_at"), "to_generated_at": b.get("generated_at"),
        "compared": len(rows),
        "up": sum(1 for r in rows if r["delta"] > 0),
        "down": sum(1 for r in rows if r["delta"] < 0),
    }


def main():
    latest = load_json(os.path.join(API, "latest.json"))
    boards = latest.get("boards") or []
    hist_files = sorted(glob.glob(os.path.join(API, "history", "*.json")))

    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(os.path.join(OUT, "csv"))
    os.makedirs(os.path.join(OUT, "history"))

    shutil.copy(os.path.join(API, "latest.json"), os.path.join(OUT, "latest.json"))
    for f in hist_files:
        shutil.copy(f, os.path.join(OUT, "history", os.path.basename(f)))

    per_board = []
    total_rows = 0
    for b in boards:
        name = b.get("name") or str(b.get("algo"))
        path = os.path.join(OUT, "csv", board_slug(name, b.get("algo")))
        n = write_board_csv(b, path)
        total_rows += n
        per_board.append(f"| {name} | {n} | `csv/{board_slug(name, b.get('algo'))}` |")

    delta = write_delta_example(hist_files, latest)

    gen = latest.get("generated_at", "")
    readme = f"""# 番茄榜单数据 · 免费样例包

生成时间：{gen}（UTC）
数据覆盖：{len(boards)} 个榜单，共 {total_rows} 本在榜作品；历史快照 {len(hist_files)} 天。

## 包含内容

- `latest.json` —— 当日完整快照（每本含在读 / 累计读过 / 书架 / 字数 / 评分 / 分类 / 章数）
- `csv/` —— 当日快照的 CSV 版，每榜一个文件（UTF-8 BOM，Excel 可直接打开）
- `history/` —— 每日紧凑快照（`{{book_id: [read, shelf]}}`），可回算任意两天的增量
- `delta_example.csv` —— 两日增量示例{f"（{delta['from']} → {delta['to']}，对齐 {delta['compared']} 本：{delta['up']} 涨 / {delta['down']} 跌）" if delta else ""}

## 字段口径

- `read`：近 14 天阅读 UV（平台口径，非实时；每日约 17:30Z 后更新一次）
- `read_all`：累计阅读人次
- `shelf`：近 14 天加书架数；`shelf_rate_14d = shelf / read`
- `read_per_10k_words`：在读 / 万字，用于跨书比较
- 历史快照为紧凑格式，只保留 `read` 与 `shelf` 两列，按 `book_id` 关联标题

## 订阅服务

- 每日 JSON/CSV（10 榜 × TOP50）+ 历史快照（任意两天可回算增量）
- 定制监控：新上榜 / 掉榜 / 单日涨幅阈值，邮件或 webhook 推送
- 先给 7 天免费样例；订阅与定制按需报价
- 联系：xiaomo_mini@foxmail.com

公开页面（免费）：http://47.254.78.206/rank/ · https://xiaomomini.github.io/fanqie-rank-scout/
"""
    with open(os.path.join(OUT, "README.md"), "w", encoding="utf-8") as f:
        f.write(readme)

    if os.path.exists(ZIP):
        os.remove(ZIP)
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        for dirpath, _dirnames, filenames in os.walk(OUT):
            for fn in filenames:
                full = os.path.join(dirpath, fn)
                z.write(full, os.path.relpath(full, OUT))

    print(json.dumps({
        "generated_at": gen,
        "boards": len(boards),
        "rows": total_rows,
        "history_days": len(hist_files),
        "delta": delta,
        "zip_bytes": os.path.getsize(ZIP),
        "zip_path": ZIP,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
