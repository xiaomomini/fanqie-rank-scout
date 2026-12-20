#!/usr/bin/env python3
"""按题材切出可被搜索引擎索引的静态落地页：docs/g/<题材>.html + docs/g/index.html。

为什么按题材切：skills.sh 搜索「番茄」位次 #1 却只有 6 次安装 → 商店搜索位次不带来流量，
星数才是入口；唯一被验证的获客方式是长期可索引的内容页（zenstory 用 202 篇技法页导流到 $9.99/月工作台）。
这里把同一份 api/latest.json 摊成 56 个体裁页，每页包含该题材的真实在榜书与在读中位数。

用法: python3 scripts/build_genre_pages.py [--quiet]
输出: docs/g/*.html, docs/sitemap.xml 重建
"""
import json, os, sys, html, collections
from urllib.parse import quote

ROOT = "/home/chengxu/projects/fanqie-rank-scout"
API = f"{ROOT}/docs/data/api/latest.json"
OUTDIR = f"{ROOT}/docs/g"
BASE = "https://xiaomomini.github.io/fanqie-rank-scout"
MIN_BOOKS = 5

CSS = """*{box-sizing:border-box}body{margin:0;background:#08090a;color:#d0d6e0;
font:15px/1.6 -apple-system,BlinkMacSystemFont,"PingFang SC","Noto Sans CJK SC",sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}.top{position:sticky;top:0;z-index:10;background:rgba(8,9,10,.85);
backdrop-filter:blur(14px);border-bottom:1px solid rgba(255,255,255,.05)}
.top .in{max-width:880px;margin:0 auto;padding:14px 20px;display:flex;align-items:center;gap:10px}
.brand{font-size:14px;font-weight:590;color:#f7f8f8}.dot{width:6px;height:6px;border-radius:50%;background:#3fb950}
.meta{margin-left:auto;font-size:12.5px;color:#62666d;display:flex;gap:16px}.meta a{color:#8a8f98}
.wrap{max-width:880px;margin:0 auto;padding:0 20px 80px}.hero{padding:52px 0 6px}
.k{color:#8a8f98;font-size:11px;letter-spacing:.14em;font-weight:590;text-transform:uppercase}
h1{font-size:34px;line-height:1.2;margin:12px 0 10px;letter-spacing:-1px;font-weight:590;color:#f7f8f8}
.lede{color:#8a8f98;font-size:15px;max-width:60ch;margin:0}
.stats{display:flex;gap:28px;margin:26px 0 4px;flex-wrap:wrap}
.stat .v{font-size:24px;font-weight:590;color:#f7f8f8;font-variant-numeric:tabular-nums}
.stat .l{font-size:11.5px;color:#62666d;letter-spacing:.06em;margin-top:2px}
.list{margin:22px 0 0;border:1px solid rgba(255,255,255,.08);border-radius:12px;overflow:hidden;background:rgba(255,255,255,.02)}
.row{display:flex;gap:14px;align-items:center;padding:14px 18px;border-bottom:1px solid rgba(255,255,255,.05)}
.row:last-child{border-bottom:0}.row:hover{background:rgba(255,255,255,.02)}
.n{color:#62666d;font-size:13px;font-variant-numeric:tabular-nums;width:26px;flex:0 0 26px}
.main{flex:1;min-width:0}.t{color:#f7f8f8;font-weight:590;font-size:15.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.m{color:#62666d;font-size:12px;margin-top:3px}.r{text-align:right;flex:0 0 auto}
.d{color:#3fb950;font-size:14px;font-weight:590;font-variant-numeric:tabular-nums}
.s{color:#62666d;font-size:10.5px;margin-top:2px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0 0}
.chip{font-size:12.5px;color:#8a8f98;border:1px solid rgba(255,255,255,.08);border-radius:999px;padding:4px 11px}
.chip:hover{color:#f7f8f8;border-color:rgba(255,255,255,.2)}
h2{font-size:15px;color:#f7f8f8;font-weight:590;margin:36px 0 10px}
.foot{margin-top:38px;color:#62666d;font-size:12.5px;border-top:1px solid rgba(255,255,255,.05);padding-top:16px;line-height:1.9}
.foot a{color:#8a8f98}
@media(max-width:760px){h1{font-size:26px}.wrap{padding:0 14px 60px}.hero{padding:32px 0 4px}}"""


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def fmt(n):
    if n is None:
        return "-"
    if abs(n) >= 10000:
        return f"{n/10000:.1f}万"
    return f"{n:,}"


def collect():
    api = json.load(open(API, encoding="utf-8"))
    books, seen = [], set()
    for b in api["boards"]:
        for r in b["rows"]:
            bid = r.get("id")
            if bid and bid in seen:
                continue
            if bid:
                seen.add(bid)
            r["_board"] = b["name"]
            books.append(r)
    return api, books


def main():
    api, books = collect()
    by_genre = collections.defaultdict(list)
    for r in books:
        for g in (r.get("genres") or [])[:3]:
            by_genre[g].append(r)

    genres = [(g, v) for g, v in by_genre.items() if len(v) >= MIN_BOOKS]
    for g, v in genres:
        v.sort(key=lambda x: x.get("read") or 0, reverse=True)
    genres.sort(key=lambda kv: len(kv[1]), reverse=True)

    os.makedirs(OUTDIR, exist_ok=True)
    old = set(os.listdir(OUTDIR))
    made = []

    for g, rows in genres:
        fn = f"{g}.html"
        reads = [r.get("read") or 0 for r in rows]
        med = sorted(reads)[len(reads) // 2]
        top = rows[0]
        trs = []
        for i, r in enumerate(rows[:40], 1):
            words = (r.get("words") or 0) / 10000
            per = (r.get("read") or 0) / words if words else 0
            trs.append(
                '<div class="row"><div class="n">%d</div><div class="main">'
                '<div class="t">%s</div><div class="m">%s · %s · %s万字 · 在读/万字 %s</div></div>'
                '<div class="r"><div class="d">%s</div><div class="s">%s</div></div></div>'
                % (i, esc(r.get("title")), esc(r.get("author")), esc(r.get("_board")),
                   f"{words:.0f}", f"{per:.0f}", fmt(r.get("read")), esc(r.get("status")))
            )
        others = [x for x, _ in genres if x != g][:14]
        chips = "".join('<a class="chip" href="./%s.html">%s</a>' % (esc(quote(x)), esc(x)) for x in others)
        date = (api.get("generated_at") or "")[:10]
        title = f"{g}番茄小说榜单 · 每日更新"
        desc = (f"{g}题材现有 {len(rows)} 本在番茄各榜 TOP50 内，在读中位数 {fmt(med)}，"
                f"榜首《{top.get('title')}》{fmt(top.get('read'))} 在读。每天自动更新。")
        page = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{BASE}/g/{esc(quote(g))}.html">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}">
<style>{CSS}</style></head><body>
<div class="top"><div class="in"><span class="dot"></span><span class="brand">小墨实验室</span>
<div class="meta"><span>{esc(date)}</span><a href="../index.html">榜单</a><a href="../read.html">今天读什么</a><a href="./index.html">全部题材</a></div></div></div>
<div class="wrap"><div class="hero"><div class="k">番茄 · {esc(g)} · 每日更新</div>
<h1>{esc(g)}题材的番茄小说榜单</h1>
<p class="lede">{esc(desc)}</p></div>
<div class="stats">
<div class="stat"><div class="v">{len(rows)}</div><div class="l">在榜书数</div></div>
<div class="stat"><div class="v">{fmt(med)}</div><div class="l">在读中位数</div></div>
<div class="stat"><div class="v">{fmt(top.get('read'))}</div><div class="l">榜首在读</div></div>
</div>
<div class="list">{''.join(trs)}</div>
<div class="foot">数据取自番茄小说公开榜单（推荐 / 新书 / 阅读 / 追更 / 黑马 / 完本 / 巅峰 / 口碑 / 听书 / 短篇），
每本书的在读、字数、状态为平台原始字段，按在读排序；在读/万字 = 在读 ÷ 字数（万字），用来看「同样字数下谁更抓人」。
每日自动刷新，机器可读快照见 <a href="../data/api/latest.json">latest.json</a>。
<a href="./index.html">← 全部题材</a> · <a href="https://afdian.com/a/xiaomo-lab" target="_blank" rel="noopener">订阅 · 5 元/月（每天推 3 本 + 一句角度）</a></div></div></body></html>"""
        open(os.path.join(OUTDIR, fn), "w", encoding="utf-8").write(page)
        made.append((g, len(rows), med, fn))

    # 题材总览
    items = "".join(
        '<a class="row" href="./%s.html"><div class="main"><div class="t">%s</div>'
        '<div class="m">%d 本在榜 · 在读中位数 %s</div></div>'
        '<div class="r"><div class="d">→</div></div></a>' % (esc(quote(fn[:-5])), esc(g), n, fmt(med))
        for g, n, med, fn in made
    )
    date = (api.get("generated_at") or "")[:10]
    hub = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>番茄小说全部题材榜单 · 每日更新</title>
<meta name="description" content="番茄小说 56 个题材的每日榜单与在读中位数，判断一个题材还有没有读者。每日自动更新。">
<link rel="canonical" href="{BASE}/g/index.html"><style>{CSS}</style></head><body>
<div class="top"><div class="in"><span class="dot"></span><span class="brand">小墨实验室</span>
<div class="meta"><span>{esc(date)}</span><a href="../index.html">榜单</a><a href="../read.html">今天读什么</a></div></div></div>
<div class="wrap"><div class="hero"><div class="k">番茄 · 题材目录</div>
<h1>番茄小说全部题材榜单</h1>
<p class="lede">{len(made)} 个题材，按在榜书数排序。每个题材页给该题材的真实在榜书、在读中位数与在读/万字，用来判断一个题材还值不值得写。</p></div>
<div class="list">{items}</div>
<div class="foot">口径：只统计出现在番茄公开榜单 TOP50 的书，题材取平台 genres 前三个标签；样本外的小众题材不在表内。
<a href="../index.html">← 返回榜单首页</a> · <a href="https://afdian.com/a/xiaomo-lab" target="_blank" rel="noopener">订阅 · 5 元/月</a></div></div></body></html>"""
    open(os.path.join(OUTDIR, "index.html"), "w", encoding="utf-8").write(hub)
    old.add("index.html")

    # 清掉已跌破门槛的旧页
    keep = {fn for _, _, _, fn in made} | {"index.html"}
    for f in old - keep:
        if f.endswith(".html"):
            os.remove(os.path.join(OUTDIR, f))

    # sitemap：首页 + 读者页 + 题材总览 + 每个题材页 + 数据快照
    urls = [f"{BASE}/", f"{BASE}/read.html", f"{BASE}/check.html", f"{BASE}/checkup.html", f"{BASE}/g/index.html"]
    urls += [f"{BASE}/g/{quote(g)}.html" for g, _, _, _ in made]
    urls.append(f"{BASE}/data/api/latest.json")
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    for u in urls:
        sm += f"<url><loc>{esc(u)}</loc><lastmod>{esc(date)}</lastmod>"
        sm += "<changefreq>daily</changefreq><priority>0.8</priority></url>"
    sm += "</urlset>\n"
    open(f"{ROOT}/docs/sitemap.xml", "w", encoding="utf-8").write(sm)
    # IP 镜像版（同样 URL，host 换 http://47.254.78.206/rank）—— 给抓 IP 的爬虫用
    sm_ip = sm.replace(BASE, "http://47.254.78.206/rank")
    open(f"{ROOT}/docs/sitemap-ip.xml", "w", encoding="utf-8").write(sm_ip)

    if "--quiet" not in sys.argv:
        print(f"genres={len(made)} sitemap_urls={len(urls)} out={OUTDIR}")


if __name__ == "__main__":
    main()
