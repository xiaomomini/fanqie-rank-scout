#!/usr/bin/env python3
"""从 docs/data/api/latest.json 生成轻量快照 latest.min.json（给轮询方用，约 1/4 大小）。"""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = os.path.join(ROOT, "docs/data/api/latest.json")
d = json.load(open(src, encoding="utf-8"))
boards = []
for b in d.get("boards", []):
    rows = []
    for r in b.get("rows", []):
        rows.append({k: r.get(k) for k in ("id", "title", "read", "chapters", "rank", "genres") if k in r})
    boards.append({"algo": b.get("algo"), "name": b.get("name"), "rows": rows})
out = {"generated_at": d.get("generated_at"), "source": d.get("source"),
       "homepage": d.get("homepage"), "repo": d.get("repo"), "boards": boards,
       "_note": "轻量版：只有 id/title/read/chapters/rank/genres；全字段看 latest.json"}
p = os.path.join(ROOT, "docs/data/api/latest.min.json")
json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("mini:", os.path.getsize(p)//1024, "KB vs", os.path.getsize(src)//1024, "KB")
