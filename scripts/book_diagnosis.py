#!/usr/bin/env python3
"""给一本书出一段「数据诊断」—— 从 checkup.json 直接算。

用法: python3 scripts/book_diagnosis.py "书名" | python3 scripts/book_diagnosis.py --json "书名"
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "docs/data/checkup.json")


def find(books, q):
    q = q.strip()
    for b in books:
        if b["title"] == q:
            return b
    for b in books:
        if q and q in b["title"]:
            return b
    return None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print("用法: book_diagnosis.py 书名", file=sys.stderr); sys.exit(2)
    d = json.load(open(DATA, encoding="utf-8"))
    b = find(d["books"], args[0])
    if not b:
        print(f"没找到「{args[0]}」—— 不在 {d['day']} 的 {len(d['books'])} 本里")
        sys.exit(1)
    gs = b.get("genres") or []
    g = next((x for x in d["genres"] if x["name"] in gs), None)
    if not g:
        print("这本书没有题材聚合"); sys.exit(1)

    ratio = (b["read"] / g["median_read"]) if g["median_read"] else 0
    days = d.get("delta_days") or "?"
    dd = b.get("delta")
    lines = [
        f"# {b['title']}",
        f"- 题材 {g['name']} · 在榜 {g['n']} 本 · 中位在读 {g['median_read']:,}",
        f"- 在读 {b['read']:,}（{b.get('board') or '榜单'} 第 {b['rank']} 名）· 相对中位 {ratio:.1f}x · 同题材在榜 {g['n']} 本",
        f"- 近 {days} 天 {dd:+,}" if dd is not None else "- delta 未知",
        f"- 章节 {b['chapters']} · 每章 {b['read']/max(b['chapters'],1):,.0f} 在读",
        f"- 题材 {days} 天趋势 {g.get('trend7_pct')}%（{g['n']} 本同批）",
    ]
    print("\n".join(lines))


if __name__ == "__main__":
    main()
