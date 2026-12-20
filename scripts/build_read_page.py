#!/usr/bin/env python3
"""生成读者版「今天读什么」页面：跨题材、按涨幅、每本一句钩子。

用法: python build_read_page.py
输出: docs/read.html
"""
import json, os, collections
from datetime import datetime

ROOT = "/home/chengxu/projects/fanqie-rank-scout"
API = f"{ROOT}/docs/data/api/latest.json"
HIST = f"{ROOT}/docs/data/api/history"
OUT = f"{ROOT}/docs/read.html"


def load():
    api = json.load(open(API))
    prev = {}
    files = sorted(f for f in os.listdir(HIST) if f.endswith(".json"))
    if len(files) >= 2:
        d = json.load(open(os.path.join(HIST, files[-2])))
        books = d.get("books")
        if isinstance(books, dict):
            for bid, v in books.items():
                if isinstance(v, list) and v:
                    prev[bid] = v[0]
    seen, rows = set(), []
    for b in api["boards"]:
        for r in b["rows"]:
            if r.get("id") and r["id"] not in seen:
                seen.add(r["id"])
                rows.append(r)
    return api, rows, prev


def fmt(n):
    if n is None: return "-"
    return f"{n/10000:.1f}万" if abs(n) >= 10000 else f"{n:,}"


def hook(g, rate, rank=99):
    if rank == 1: return "今天全站涨得最快的一本"
    if rank <= 3: return "今天涨幅前五，先看这本"

    g = g or ""
    if "悬疑" in g or "灵异" in g: return "适合熬夜，越看越精神"
    if "都市" in g: return "通勤路上能追，不用动脑"
    if "玄幻" in g or "仙侠" in g: return "老书虫的口味，爽点密"
    if "历史" in g: return "男频硬通货，节奏稳"
    if "言情" in g or "豪门" in g: return "情绪价值拉满"
    if rate and rate >= 0.08: return "读完还愿意收藏的那类"
    return "最近在涨，可以试试"


def pick(rows, prev, n=10, per_genre=2):
    cand = []
    for r in rows:
        d = (r["read"] - prev[r["id"]]) if r.get("id") in prev and r.get("read") and prev[r["id"]] else None
        rate = (r["shelf"] / r["read"]) if r.get("shelf") and r.get("read") else None
        cand.append({**r, "_d": d, "_r": rate})
    cand = [c for c in cand if c.get("_d") and c["_d"] > 0]
    cand.sort(key=lambda x: -x["_d"])
    out, cnt = [], collections.Counter()
    for c in cand:
        g = (c.get("genres") or ["未分类"])[0]
        if cnt[g] >= per_genre:
            continue
        out.append(c); cnt[g] += 1
        if len(out) >= n: break
    return out


def build():
    api, rows, prev = load()
    books = pick(rows, prev)
    today = api["generated_at"][:10]
    items = []
    for i, b in enumerate(books, 1):
        g = (b.get("genres") or ["未分类"])[0]
        items.append(f"""
        <a class="row" href="https://fanqienovel.com/page/{b['id']}" target="_blank" rel="noopener">
          <div class="n">{i:02d}</div>
          <div class="main">
            <div class="t">{b['title']}</div>
            <div class="m">{b.get('author','')} · {g} · {b.get('chapters','-')} 章</div>
            <div class="h">{hook(g, b.get('_r'), i)}</div>
          </div>
          <div class="r">
            <div class="d">+{fmt(b['_d'])}</div>
            <div class="go">去读 →</div>
            <div class="s">24h 增量</div>
          </div>
        </a>""")
    html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>今天读什么 · 番茄跨题材书单</title>
<style>
:root{{--bg:#08090a;--panel:rgba(255,255,255,.02);--line:rgba(255,255,255,.08);
--line2:rgba(255,255,255,.05);--fg:#f7f8f8;--body:#d0d6e0;--dim:#8a8f98;--dim2:#62666d;
--acc:#5e6ad2;--acc2:#7170ff;--up:#3fb950;--r:12px}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--body);font:15px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Noto Sans CJK SC",sans-serif;-webkit-font-smoothing:antialiased}}
a{{color:inherit;text-decoration:none}}
.top{{position:sticky;top:0;z-index:10;background:rgba(8,9,10,.85);backdrop-filter:blur(14px);border-bottom:1px solid var(--line2)}}
.top .in{{max-width:820px;margin:0 auto;padding:14px 20px;display:flex;align-items:center;gap:10px}}
.brand{{font-size:14px;font-weight:590;color:var(--fg)}}
.dot{{width:6px;height:6px;border-radius:50%;background:var(--up)}}
.meta{{margin-left:auto;font-size:12.5px;color:var(--dim2);display:flex;gap:16px}}
.meta a{{color:var(--dim)}}
.wrap{{max-width:820px;margin:0 auto;padding:0 20px 80px}}
.hero{{padding:56px 0 8px}}
.k{{color:var(--dim);font-size:11px;letter-spacing:.14em;font-weight:590;text-transform:uppercase}}
h1{{font-size:38px;line-height:1.15;margin:14px 0 10px;letter-spacing:-1.1px;font-weight:590;color:var(--fg)}}
.lede{{color:var(--dim);font-size:15px;max-width:54ch;margin:0}}
.list{{margin:28px 0 0;border:1px solid var(--line);border-radius:var(--r);overflow:hidden;background:var(--panel)}}
.row{{display:flex;gap:16px;align-items:center;padding:16px 18px;border-bottom:1px solid var(--line2)}}
.row:last-child{{border-bottom:0}}
.row:hover{{background:rgba(255,255,255,.02)}}
.n{{color:var(--dim2);font-size:13px;font-variant-numeric:tabular-nums;width:24px}}
.main{{flex:1;min-width:0}}
.t{{color:var(--fg);font-weight:590;font-size:15.5px;letter-spacing:-.1px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.m{{color:var(--dim2);font-size:12px;margin-top:3px}}
.h{{color:var(--dim);font-size:12.5px;margin-top:5px}}
.r{{text-align:right;flex:0 0 auto}}
.d{{color:var(--up);font-size:14px;font-weight:590;font-variant-numeric:tabular-nums}}
.s{{color:var(--dim2);font-size:10.5px;letter-spacing:.06em;margin-top:2px}}
.go{{color:var(--acc2);font-size:11.5px;margin-top:6px}}
.foot{{margin-top:40px;color:var(--dim2);font-size:12.5px;border-top:1px solid var(--line2);padding-top:16px;line-height:1.9}}
@media(max-width:760px){{h1{{font-size:28px}}.wrap{{padding:0 14px 60px}}.hero{{padding:34px 0 4px}}}}
</style></head><body>
<div class="top"><div class="in"><span class="dot"></span><span class="brand">小墨实验室</span>
<div class="meta"><span>{today}</span><a href="./index.html">榜单</a><a href="./checkup.html">题材体检</a></div></div></div>
<div class="wrap">
  <div class="hero">
    <div class="k">番茄 · 跨题材书单</div>
    <h1>今天读什么</h1>
    <p class="lede">平台按你的口味推，越推越窄。这里按 24 小时真实在读涨幅挑 10 本，覆盖不同题材——不看你的历史。</p>
  </div>
  <div class="list">{''.join(items)}</div>
  <div class="foot">按 24 小时在读增量排序，同一题材最多 2 本，保证跨圈层。数据每天更新。<br>
  <a href="./index.html" style="color:var(--acc2)">← 看完整榜单</a></div>
</div></body></html>"""
    open(OUT, "w", encoding="utf-8").write(html)
    print(f"  已生成 {OUT} · {len(books)} 本")
    for b in books:
        print(f"   · {b['title'][:22]:<22} +{fmt(b['_d'])}  {(b.get('genres') or ['?'])[0]}")


if __name__ == "__main__":
    build()
