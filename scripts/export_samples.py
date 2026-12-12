"""把 docs/g/*.html 里的书籍行提成对外样例 CSV：书名/题材/榜单/字数/在读/在读万字/状态。

为什么要样例：卖数据前得让人看见数据长什么样。样例不超过总行数 25%，且不带实时全量。
用法: python3 scripts/export_samples.py   → docs/data/samples.csv + .json
"""
import re, os, csv, json, hashlib

ROOT = os.path.expanduser("~/projects/fanqie-rank-scout")
D = os.path.join(ROOT, "docs", "g")
OUT_CSV = os.path.join(ROOT, "docs", "data", "samples.csv")
OUT_JSON = os.path.join(ROOT, "docs", "data", "samples.json")
MAX_ROWS = 180

ROW = re.compile(
    r'<div class="row"><div class="n">\d+</div><div class="main"><div class="t">(.*?)</div>'
    r'<div class="m">(.*?)</div></div><div class="r"><div class="d">(.*?)</div>'
    r'<div class="s">(.*?)</div></div></div>')

rows, seen = [], set()
for f in sorted(os.listdir(D)):
    if not f.endswith(".html") or f == "index.html":
        continue
    genre = f[:-5]
    html = open(os.path.join(D, f), encoding="utf-8").read()
    for title, meta, read, status in ROW.findall(html):
        parts = [p.strip() for p in meta.split("·")]
        author = parts[0] if parts else ""
        board = parts[1] if len(parts) > 1 else ""
        wm = re.search(r'(\d+)万字', meta)
        per = re.search(r'在读/万字 (\d+)', meta)
        key = (title, author)
        if key in seen:
            continue
        seen.add(key)
        rows.append({
            "title": title, "author": author, "genre": genre, "board": board,
            "words_wan": int(wm.group(1)) if wm else "",
            "readers": read, "readers_per_wanzi": int(per.group(1)) if per else "",
            "status": status,
        })

rows.sort(key=lambda r: -(r["readers_per_wanzi"] or 0))
rows = rows[:MAX_ROWS]
os.makedirs(os.path.dirname(OUT_CSV), exist_ok=True)
with open(OUT_CSV, "w", encoding="utf-8-sig", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
payload = {
    "note": "番茄公开榜单每日快照样例（非全量）。全量含 54 题材 / 700+ 在榜书 / 每日快照历史，见 README 的获取方式。",
    "rows": len(rows),
    "sha256_head": hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()[:12],
    "samples": rows,
}
open(OUT_JSON, "w", encoding="utf-8").write(json.dumps(payload, ensure_ascii=False, indent=1))
print(f"rows={len(rows)} csv={OUT_CSV} json={OUT_JSON}")
