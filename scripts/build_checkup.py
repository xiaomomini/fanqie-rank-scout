#!/usr/bin/env python3
"""生成题材体检数据：docs/data/checkup.json

输入：latest.json + history/*.json
输出：按题材聚合的中位数、24h 变化、7 天趋势、新书占比、Top5
"""
import json
import os
import statistics
from collections import defaultdict
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = os.path.join(ROOT, "docs/data/api")
OUT = os.path.join(ROOT, "docs/data/checkup.json")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    latest = load(os.path.join(API, "latest.json"))
    day = latest["generated_at"][:10]

    hist_files = sorted(
        f for f in os.listdir(os.path.join(API, "history")) if f.endswith(".json")
    )
    prev = {}
    delta_days = 0
    if len(hist_files) >= 2:
        h = load(os.path.join(API, "history", hist_files[-2]))
        if isinstance(h.get("books"), dict):
            prev = {k: v[0] for k, v in h["books"].items() if isinstance(v, list) and v}
        try:
            from datetime import date as _date
            d_prev = _date.fromisoformat(hist_files[-2][:10])
            d_cur = _date.fromisoformat(day[:10])
            delta_days = (d_cur - d_prev).days
        except Exception:
            delta_days = 0

    books = {}
    for b in latest["boards"]:
        for r in b["rows"]:
            if not r.get("id") or r["id"] in books:
                continue
            books[r["id"]] = {
                "id": r["id"],
                "title": r.get("title") or "",
                "genres": r.get("genres") or [],
                "read": r.get("read") or 0,
                "chapters": r.get("chapters") or 0,
                "rank": r.get("rank") or 0,
                "board": b.get("name") or "",
                "delta": (r.get("read") or 0) - prev.get(r["id"], r.get("read") or 0),
            }

    # 7 天前的中位数（用于趋势）—— 按日期找「7 天前」，找不到就找最接近的那份
    old_by_genre = {}
    trend_days = None
    _hist = [f for f in hist_files if f[:-5] <= day]
    _picked = None
    try:
        from datetime import date as _d2
        _today = _d2.fromisoformat(day)
        for f in _hist:
            try:
                dd = _d2.fromisoformat(f[:10])
            except Exception:
                continue
            if ( _today - dd ).days >= 7:
                _picked = f  # 取最晚的 7 天之前那份
                trend_days = (_today - dd).days
    except Exception:
        pass
    if _picked is None and len(_hist) >= 7:
        _picked = _hist[-7]
    if _picked:
        old = load(os.path.join(API, "history", _picked))
        tmp_old, tmp_new = defaultdict(list), defaultdict(list)
        old_books = old.get("books", {})
        if isinstance(old_books, dict):
            # 只比较「两天都在榜」的同一批书，避免集合不同造成假趋势
            for bid, v in old_books.items():
                if not isinstance(v, list) or not v or bid not in books:
                    continue
                for g in books[bid]["genres"]:
                    tmp_old[g].append(v[0])
                    tmp_new[g].append(books[bid]["read"])
        old_by_genre = {
            g: statistics.median(tmp_old[g])
            for g in tmp_old
            if len(tmp_old[g]) >= 3 and tmp_new.get(g)
        }
        same_new = {g: statistics.median(tmp_new[g]) for g in tmp_old if len(tmp_old[g]) >= 3}

    by_genre = defaultdict(list)
    for b in books.values():
        for g in b["genres"]:
            by_genre[g].append(b)

    genres = []
    for g, items in by_genre.items():
        if len(items) < 5:
            continue
        reads = [x["read"] for x in items]
        deltas = [x["delta"] / x["read"] * 100 for x in items if x["read"] > 0]
        new_share = sum(1 for x in items if 0 < x["chapters"] <= 100) / len(items)
        med = statistics.median(reads)
        trend = None
        if old_by_genre.get(g) and same_new.get(g):
            trend = (same_new[g] - old_by_genre[g]) / old_by_genre[g] * 100
        top = sorted(items, key=lambda x: x["read"], reverse=True)[:5]
        genres.append({
            "name": g,
            "n": len(items),
            "median_read": int(med),
            "median_delta_pct": round(statistics.median(deltas), 1) if deltas else 0,
            "trend7_pct": None if trend is None else round(trend, 1),
            "new_share": round(new_share * 100, 1),
            "top": [
                {"title": x["title"], "read": x["read"], "delta": x["delta"],
                 "chapters": x["chapters"], "board": x["board"]}
                for x in top
            ],
        })
    genres.sort(key=lambda x: x["median_read"], reverse=True)

    payload = {
        "generated_at": latest["generated_at"],
        "day": day,
        "delta_days": delta_days,
        "trend_days": trend_days,
        "_schema": "https://github.com/xiaomomini/fanqie-rank-scout/blob/main/docs/data/SCHEMA.md",
        "total_books": len(books),
        "genres": genres,
        "books": sorted(books.values(), key=lambda x: x["read"], reverse=True),
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"  checkup.json: {len(genres)} 个题材 / {len(books)} 本书 / {os.path.getsize(OUT)/1024:.0f}KB")


if __name__ == "__main__":
    main()
