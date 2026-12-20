#!/usr/bin/env python3
"""生成静态数据站：四大榜单 TOP10 + 分类热度表 -> docs/index.html + docs/data/*.json

数据源与 CLI 同一个（番茄公开榜单，无需登录）。由 GitHub Actions 每天跑一次，
结果提交回仓库，GitHub Pages 直接托管 —— 不依赖任何一台自己的服务器。
"""
import json
import os
import statistics
import sys
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import fanqie_rank_scout as frs  # noqa: E402

OUT = os.path.join(ROOT, "docs")
DATA = os.path.join(OUT, "data")
BOARD_ORDER = ["male-read", "male-new", "female-read", "female-new"]


def fetch_board_top(menu, key, limit=10):
    name = frs.BOARDS[key]
    cats = menu.get(name, {})
    cat = "都市脑洞" if "都市脑洞" in cats else next(iter(cats), None)
    if not cat:
        return None
    path = cats[cat]
    rows = frs.parse_rank(frs.http_get("%s/rank/%s" % (frs.BASE, path)))[:limit]
    for r in rows:
        try:
            info = frs.resolve_book(r["book_id"])
            r["title"] = info.get("title") or r["title"]
            r["author"] = info.get("author") or r["author"]
            r["word_count_wan"] = info.get("word_count_wan")
        except Exception:
            pass
        r["read_num"] = frs.parse_read_count(r["read_text"])
        wc = r.get("word_count_wan")
        r["ratio"] = round(r["read_num"] / 10000.0 / wc, 2) if (r["read_num"] and wc) else None
        if frs.PUA_RE.search(r["title"] or ""):
            r["title"] = frs.PUA_RE.sub("?", r["title"])
        r.pop("url", None)
        r.pop("book_id", None)
    return {"board": name, "category": cat, "rows": rows}


def scan(menu, key):
    name = frs.BOARDS[key]
    cats = menu.get(name, {})
    out = []
    for cat, path in cats.items():
        try:
            items = frs.parse_rank(frs.http_get("%s/rank/%s" % (frs.BASE, path)))
        except Exception as exc:
            sys.stderr.write("skip %s: %s\n" % (cat, exc))
            continue
        if not items:
            continue
        reads = [r for r in (frs.parse_read_count(i["read_text"]) for i in items) if r]
        if not reads:
            continue
        out.append({
            "category": cat,
            "median_read": int(statistics.median(reads)),
            "sum_read": sum(reads),
            "top_read": reads[0],
        })
        time.sleep(0.2)
    out.sort(key=lambda r: r["median_read"], reverse=True)
    return {"board": name, "rows": out}


def load_prev():
    """读上一份快照（除今天外最新的 history 文件），用于算日变化。"""
    hist_dir = os.path.join(DATA, "history")
    if not os.path.isdir(hist_dir):
        return None, {}
    files = sorted(f for f in os.listdir(hist_dir) if f.endswith(".json"))
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d") + ".json"
    prev = [f for f in files if f != today]
    if not prev:
        return None, {}
    path = os.path.join(hist_dir, prev[-1])
    try:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
    except Exception:
        return None, {}
    idx = {}
    for s in d.get("scans", []):
        for r in s.get("rows", []):
            idx[(s["board"], r["category"])] = r.get("median_read")
    return d.get("generated_at", "")[:10], idx


API_LATEST = os.path.join(DATA, "api", "latest.json")
API_HIST = os.path.join(DATA, "api", "history")


def load_api():
    """读本地接口快照（11 榜 × TOP50 精确字段）；没有就跳过整段。"""
    if not os.path.isfile(API_LATEST):
        return None
    try:
        with open(API_LATEST, encoding="utf-8") as fh:
            d = json.load(fh)
    except Exception as exc:
        sys.stderr.write("api latest 读取失败: %s\n" % exc)
        return None
    if not d.get("boards"):
        return None
    # 快照过期就别发：宁可少一段，也不能把昨天的精确数字顶着今天的日期发出去
    ts = d.get("generated_at", "")
    try:
        age_h = (datetime.now(timezone.utc)
                 - datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)).total_seconds() / 3600.0
    except Exception:
        age_h = None
    if age_h is not None and age_h > 26:
        sys.stderr.write("api 快照过期 %.1fh（%s），跳过精确数据段\n" % (age_h, ts))
        return None
    return d


def load_api_prev(current_at=None):
    """上一份接口快照 → (日期, {book_id: (read, shelf, title)}, generated_at)。

    按**当前快照所在日期**排除自身，不能按「今天」：快照跨 UTC 日重建时
    （如 12-01 的快照在 12-02 手动重建），按今天排除会把自身当上一份 →
    gap=0 被丢弃 → 页面「在读增量」整段消失。
    """
    if not os.path.isdir(API_HIST):
        return None, {}, None
    cur = current_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    self_file = cur[:10] + ".json"
    files = sorted(f for f in os.listdir(API_HIST) if f.endswith(".json") and f != self_file)
    if not files:
        return None, {}, None
    try:
        with open(os.path.join(API_HIST, files[-1]), encoding="utf-8") as fh:
            d = json.load(fh)
    except Exception:
        return None, {}, None
    idx = {}
    books = d.get("books")
    if isinstance(books, dict):          # 紧凑格式 {id: [read, shelf, title]}
        for bid, v in books.items():
            if isinstance(v, list) and v:
                idx[bid] = (v[0], v[1] if len(v) > 1 else None,
                            v[2] if len(v) > 2 else None,
                            v[3] if len(v) > 3 else None,
                            v[4] if len(v) > 4 else None)
        return d.get("generated_at", "")[:10], idx, d.get("generated_at", "")
    for b in d.get("boards", []):        # 旧格式（整份 rows）
        for r in b.get("rows", []):
            if r.get("id"):
                idx[r["id"]] = (r.get("read"), r.get("shelf"), r.get("title"),
                                b.get("algo"), r.get("rank"))
    return d.get("generated_at", "")[:10], idx, d.get("generated_at", "")


def _gap_hours(cur_at, prev_at):
    try:
        a = datetime.strptime(cur_at, "%Y-%m-%dT%H:%M:%SZ")
        b = datetime.strptime(prev_at, "%Y-%m-%dT%H:%M:%SZ")
        return (a - b).total_seconds() / 3600.0
    except Exception:
        return None


def delta_payload(api, prev_idx, dropped_floor=10000, dropped_rank=25):
    """同一本书 read_count 的差值 + 掉榜名单（昨日在榜、今日不在任何一个榜）。

    掉榜只认「上次名次 <= dropped_rank」的书：平台各榜返回条数会变（完本 46→40、听书 38→30），
    名次本来就贴着榜尾的书消失多半是榜单变短，不是真掉榜。
    """
    board_name = {b.get("algo"): b.get("name") for b in api.get("boards", [])}
    up, down, cur = [], [], {}
    compared, pcts = 0, []
    for b in api.get("boards", []):
        for r in b.get("rows", []):
            bid = r.get("id")
            if not bid or bid in cur:
                continue
            cur[bid] = r
            old = prev_idx.get(bid)
            if not old or old[0] is None or r.get("read") is None:
                continue
            compared += 1
            d = r["read"] - old[0]
            if d == 0:
                continue
            if old[0]:
                pcts.append(100.0 * d / old[0])
            item = {"id": bid, "title": r.get("title"), "board": b.get("name"),
                    "read": r["read"], "shelf": r.get("shelf"), "delta": d}
            (up if d > 0 else down).append(item)
    up.sort(key=lambda x: -x["delta"])
    down.sort(key=lambda x: x["delta"])
    dropped = []
    for bid, v in prev_idx.items():
        if bid in cur or (v[0] or 0) < dropped_floor:
            continue
        rank = v[4] if len(v) > 4 else None
        if rank is not None and rank > dropped_rank:
            continue          # 榜尾消失，先当成榜单变短，不报掉榜
        algo = v[3] if len(v) > 3 else None
        dropped.append({"id": bid, "title": (v[2] if len(v) > 2 else None) or bid,
                        "read": v[0], "shelf": v[1] if len(v) > 1 else None,
                        "board": board_name.get(algo) or (("榜%s" % algo) if algo else None),
                        "last_rank": rank})
    dropped.sort(key=lambda x: -(x["read"] or 0))
    pcts.sort()
    stats = {"compared": compared, "n_up": len(up), "n_down": len(down),
             "n_total": compared}
    if pcts:
        stats["median_pct"] = round(pcts[len(pcts) // 2], 2)
        stats["p90_pct"] = round(pcts[min(len(pcts) - 1, int(len(pcts) * 0.9))], 2)
        stats["n_pct_ge_10"] = sum(1 for x in pcts if x >= 10.0)
    return {"up": up, "down": down, "dropped": dropped[:20], "stats": stats}


def render_api(api, prev_day, prev_idx, prev_at=None):
    """精确字段区：11 个榜 × TOP50，含 14 天在读 / 累计阅读人次 / 加书架 / 收藏率，以及日增量榜。

    口径（2026-11-28 用 12 本书对 detail 接口逐项核对过）：
      read=read_count=reader_uv_14day（14 天在读 UV，不是瞬时在读数）
      read_all=read_count_all=reader_uv_sum_daily（日 UV 累加的人次，不是人数）
      shelf=all_bookshelf_count，实测逐本等于 add_shelf_count_14d（14 天新增书架；平台没给「当前书架总数」）
      shelf_hist=shelf_cnt_history（历史累计加书架人次，删书架不减）
    所以收藏率只能同窗口算：shelf ÷ read（14 天/14 天）。
    旧版拿 shelf ÷ read_all 把它压低了两个量级——分子 14 天、分母历史人次，是错的。
    """
    boards = api.get("boards", [])
    # 「近期强度」底色按当日全站中位分档：两窗口边界不同会带来系统性偏移，
    # 拿 1.0 当绝对线会把整页染成一样，只能和同一天的其他书比。
    trends = []
    for _b in boards:
        for _r in _b.get("rows", []):
            if _r.get("read30") and _r.get("read"):
                trends.append((_r["read"] / 14.0) / (_r["read30"] / 30.0))
    trends.sort()
    trend_base = trends[len(trends) // 2] if trends else None
    nav = "".join('<a href="#b-%d">%s</a>' % (b["algo"], esc(b["name"])) for b in boards)
    sections = []
    for b in boards:
        trs = []
        for r in b.get("rows", []):
            if not (r.get("title") or "").strip():   # 平台偶发空行（短篇榜见过一条 rank=2 无书名无在读）
                continue
            words = r.get("words") or 0
            wc = words / 10000.0 if words else 0
            ratio = (r["read"] / (words / 10000.0)) if (r.get("read") and words) else None
            # 14 天收藏率：分子分母同为 14 天窗口
            shelf_rate = (r["shelf"] * 100.0 / r["read"]) if (r.get("shelf") and r.get("read")) else None
            # 30 天窗口：read30=read_dcnt_30d（逐日 UV 相加，multi-detail 补的）；日均与近期强度同单位相除
            read30 = r.get("read30")
            read30_day = (read30 / 30.0) if read30 else None
            trend = ((r["read"] / 14.0) / read30_day) if (r.get("read") and read30_day) else None
            d = None
            if prev_idx and r.get("id") in prev_idx:
                old = prev_idx[r["id"]][0]
                if old is not None and r.get("read") is not None:
                    d = r["read"] - old
            dcell = "<td class='r flat'>—</td>" if d is None else (
                "<td class='r flat'>0</td>" if d == 0 else
                "<td class='r %s'>%s%s</td>" % ("up" if d > 0 else "down",
                                                "+" if d > 0 else "−", "{:,}".format(abs(d))))
            trs.append(
                "<tr><td class=n>%d</td><td class=t>%s</td><td class=a>%s</td>"
                "<td class=r>%s</td><td class=r>%s</td><td class='r %s'>%s</td>"
                "<td class=r>%s</td><td class=r>%s</td><td class=r>%s</td><td class=r>%s</td>"
                "<td class=r>%s</td><td class=r>%s</td><td class=r>%s</td>"
                "<td class=s>%s</td>%s</tr>" % (
                    r.get("rank", 0), book_link(r), esc(r.get("author")),
                    "{:,}".format(r["read"]) if r.get("read") else "-",
                    wan(read30_day),
                    ("up" if (trend_base and trend >= trend_base * 1.1) else
                     ("down" if (trend_base and trend <= trend_base * 0.9) else "flat")),
                    ("%.2f" % trend) if trend is not None else "-",
                    wan(r.get("read_all")), wan(r.get("shelf")), wan(r.get("shelf_hist")),
                    ("%.1f%%" % shelf_rate) if shelf_rate is not None else "-",
                    ("%.1f" % wc) if wc else "-",
                    ("{:,.0f}".format(ratio)) if ratio else "-",
                    ((" %.1f" % r["score"]) if r.get("score") else "-"),
                    esc(r.get("status") or "-"),
                    dcell))
        sections.append(
            '<section id="b-%d"><h2>%s <small>· TOP%d · 接口精确字段</small></h2><div class=\'tablewrap\'><table class=wide><thead><tr>'
            "<th>#</th><th>书名</th><th>作者</th><th>14天在读</th><th>30天日均</th><th>近期强度</th>"
            "<th>累计人次</th><th>14天书架</th>"
            "<th>累计加书架</th><th>14天收藏率</th><th>万字</th><th>在读/万字</th><th>评分</th><th>状态</th><th>日增</th>"
            "</tr></thead><tbody>%s</tbody></table></div><p class=note>近期强度：绿=高于当日中位 10%%以上，红=低于 10%%以上，灰=持平。</p></section>" % (
                b["algo"], esc(b["name"]), len(trs), "".join(trs)))

    movers = ""
    if prev_idx:
        pay = delta_payload(api, prev_idx)
        gap = _gap_hours(api.get("generated_at", ""), prev_at or "")
        win = ("相隔 %.1f 小时" % gap) if gap else ("与 %s 快照" % esc(prev_day))
        def mrows(items, sign):
            out = []
            for it in items:
                rate = ("%.1f%%" % (it["shelf"] * 100.0 / it["read"])) if (it.get("shelf") and it.get("read")) else "-"
                if sign:
                    d = it["delta"]
                    tail = "<td class='r %s'>%s%s</td>" % (
                        "up" if d > 0 else "down", "+" if d > 0 else "−", wan(abs(d)))
                    where = esc(it.get("board"))
                else:
                    tail = "<td class=r>#%s</td>" % it.get("last_rank", "-")
                    where = esc(it.get("board"))
                out.append("<tr><td class='t'>%s</td><td class=a>%s</td><td class=r>%s</td>"
                           "<td class=r>%s</td>%s</tr>" % (
                               esc(it.get("title")), where,
                               "{:,}".format(it["read"]), rate, tail))
            return "".join(out)
        cards = ""
        if pay["up"]:
            cards += ('<div class=card><h3>涨得最多</h3><table class=mv><thead><tr><th>书名</th><th>榜</th>'
                      "<th>在读</th><th>收藏率</th><th>增量</th></tr></thead><tbody>%s</tbody></table></div>"
                      % mrows(pay["up"][:20], True))
        if pay["down"]:
            cards += ('<div class=card><h3>跌得最多</h3><table class=mv><thead><tr><th>书名</th><th>榜</th>'
                      "<th>在读</th><th>收藏率</th><th>增量</th></tr></thead><tbody>%s</tbody></table></div>"
                      % mrows(pay["down"][:10], True))
        if pay["dropped"]:
            cards += ('<div class=card><h3>掉出榜单（上次前 25）</h3><table><thead><tr><th>书名</th>'
                      "<th>上次榜</th><th>上次在读</th><th>收藏率</th><th>名次</th></tr></thead>"
                      "<tbody>%s</tbody></table></div>" % mrows(pay["dropped"][:12], False))
        if cards:
            movers = (
                "<h2>在读增量 <small>· %s（同一本书 read_count 差值，11 榜去重后 %d 本）</small></h2>"
                "<div class=grid>%s</div>"
                '<p class=note>「掉出榜单」= 上一份快照名次在前 25、本次不在任何一个榜（榜尾消失的多半是'
                "榜单变短，已排除）。仍可能受平台返回条数波动影响，别当唯一证据。</p>" % (
                    win, len({x["id"] for x in pay["up"]} | {x["id"] for x in pay["down"]}), cards))

    note = ("接口原值 · 同源口径"
            if not prev_day else "接口原始整数 · 日增对比 %s 快照" % esc(prev_day))
    _all_ids = {r.get("id") for b in boards for r in b.get("rows", []) if r.get("id")}
    _with30 = {r.get("id") for b in boards for r in b.get("rows", []) if r.get("id") and r.get("read30")}
    trend_note = (""
                  if not trend_base else
                  "<p class=note>30 天日均已按书补齐 %d/%d 本；近期强度 = 日均在读 ÷ 30 天日均，当日中位 <b>%.2f</b>，"
                  "±10%% 分档。两个统计窗口边界不同，这个数只在同一天里横向比较。</p>"
                  % (len(_with30), len(_all_ids), trend_base))
    stats = ("<div class=stats>"
             "<div class=stat><div class=k>收录书目</div><div class=v>%d</div></div>"
             "<div class=stat><div class=k>榜单</div><div class=v>%d</div></div>"
             "<div class=stat><div class=k>近期强度中位</div><div class=v>%.2f</div></div>"
             "</div>") % (len(_all_ids), len(boards), trend_base or 0)
    return ("<h2 id=exact>榜单精确数据 <small>%s</small></h2>%s"
            "<div class=\"boardbar\"><div class=\"nav\">%s</div></div>%s%s%s" % (
                note, stats, nav, trend_note, "".join(sections), movers))


def wan(v):
    if not v:
        return "-"
    return ("%.1f万" % (v / 10000.0)) if v >= 10000 else "{:,.0f}".format(v)


def esc(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def book_link(r):
    """书名链接到番茄书页；没有 id 就返回纯文本。"""
    title = esc(r.get("title"))
    bid = str(r.get("id") or "")
    if not bid:
        return title
    return ('<a href="https://fanqienovel.com/page/%s" target=_blank rel=noopener>%s</a>'
            % (esc(bid), title))


def render(data, api_html=""):
    day = data["generated_at"][:10]
    parts = []
    for b in data["boards"]:
        rows = b["rows"]
        trs = []
        for r in rows:
            trs.append(
                "<tr><td class=n>%d</td><td class=t>%s</td><td class=a>%s</td>"
                "<td class=r>%s</td><td class=r>%s</td><td class=r>%s</td></tr>" % (
                    r["rank"], book_link(r), esc(r["author"]),
                    esc(r.get("read_text") or "-"),
                    ("%.1f" % r["word_count_wan"]) if r.get("word_count_wan") else "-",
                    ("%.2f" % r["ratio"]) if r.get("ratio") else "-"))
        parts.append(
            '<section><h2>%s <small>· %s · 公开页口径 TOP10（CLI 自取，可复现）</small></h2><div class=\'tablewrap\'><table><thead><tr>'
            "<th>#</th><th>书名</th><th>作者</th><th>在读</th><th>万字</th><th>在读/万字</th>"
            "</tr></thead><tbody>%s</tbody></table></div><p class=note>近期强度：绿=高于当日中位 10%%以上，红=低于 10%%以上，灰=持平。</p></section>" % (
                esc(b["board"]), esc(b["category"]), "".join(trs)))

    heat = []
    for s in data["scans"]:
        trs = []
        for r in s["rows"][:12]:
            d = r.get("delta")
            if d is None:
                dcell = "<td class=r>—</td>"
            elif d == 0:
                dcell = "<td class='r flat'>0</td>"
            else:
                cls = "up" if d > 0 else "down"
                sign = "+" if d > 0 else "−"
                dcell = "<td class='r %s'>%s%s</td>" % (cls, sign, wan(abs(d)))
            trs.append("<tr><td class=t>%s</td><td class=r>%s</td>%s<td class=r>%s</td></tr>" % (
                esc(r["category"]), wan(r["median_read"]), dcell, wan(r["top_read"])))
        heat.append('<div class=card><h3>%s</h3><table><thead><tr><th>分类</th>'
                    "<th>在读中位</th><th>日变化</th><th>榜首在读</th></tr></thead><tbody>%s</tbody></table></div>"
                    % (esc(s["board"]), "".join(trs)))

    afdian_url = ""
    afdian_file = os.path.join(os.path.dirname(OUT), "afdian.txt")
    if os.path.exists(afdian_file):
        afdian_url = open(afdian_file, encoding="utf-8").read().strip()
    pay_path = os.path.join(OUT, "assets", "pay.png")
    if afdian_url:
        pay_html = (
            '<div class="pay">'
            '<div class="pay-l">'
            '<div class="pay-k">订阅 · 每日定制选题</div>'
            '<div class="pay-t">5 元 / 月</div>'
            '<div class="pay-d">每天一封：<b>你这个题材</b>里正在涨、加架率高、你还没推过的 3 本书，各带一句口播角度。退订回邮件即可。</div>'
            '<div class="pay-s"><a href="%s" target="_blank" rel="noopener">在爱发电订阅 →</a>'
            ' · 订阅时在爱发电的「留言」里写 2–3 个题材 + 你的邮箱（发到哪）'
            ' · <a href="sample-digest.html" target="_blank" rel="noopener">先看今天这一封长什么样 →</a></div>'
            '</div>'
            '</div>'
        ) % esc(afdian_url)
    elif os.path.exists(pay_path):
        pay_html = (
            '<div class="pay">'
            '<div class="pay-l">'
            '<div class="pay-k">订阅 · 每日定制选题</div>'
            '<div class="pay-t">5 元 / 月</div>'
            '<div class="pay-d">每天一封：<b>你这个题材</b>里正在涨、加架率高、你还没推过的 3 本书，各带一句口播角度。退订回邮件即可。</div>'
            '<div class="pay-s">扫码付款，备注写「题材 + 邮箱」，24 小时内开通。</div>'
            '</div>'
            '<div class="pay-r"><img src="assets/pay.png" alt="收款码" width="168" height="168"></div>'
            '</div>'
        )
    else:
        pay_html = (
            '<div class="pay pay-soon">'
            '<div class="pay-l">'
            '<div class="pay-k">订阅 · 每日定制选题</div>'
            '<div class="pay-t">内测免费 <span style="font-size:13px;color:var(--dim2);font-weight:400">正式版 5 元/月</span></div>'
            '<div class="pay-d">每天一封邮件：<b>你选的题材</b>里正在涨、14 天加架率高、你还没推过的 3 本书，各带一句口播角度。</div>'
            '<div class="pay-s">想先试用：<a href="mailto:xiaomo_mini@foxmail.com?subject=申请内测">发邮件申请内测</a>，写清题材 + 每周更几条。退订同样回邮件即可。</div>'
            '</div>'
            '</div>'
        )

    prev_day = data.get("prev_day")
    prev_note = ("与 %s 对比" % esc(prev_day)) if prev_day else "首份快照，明日起显示日变化"

    html = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>番茄榜单 · %(day)s · 每日快照</title>
<meta name="description" content="番茄小说 11 个榜单各 TOP50、74 个分类在读热度，每天自动更新。每本书给 14 天在读、14 天加架率、24 小时增量。">
<meta property="og:title" content="番茄榜单 · 每日快照">
<meta property="og:description" content="11 榜 × TOP50 精确数据 + 74 个分类在读中位数与日变化。">
<meta property="og:type" content="website">
<meta property="og:image" content="preview.png">
<meta name="twitter:card" content="summary_large_image">
<style>
:root{
  --bg:#08090a;--panel:rgba(255,255,255,.02);--panel2:rgba(255,255,255,.04);
  --line:rgba(255,255,255,.08);--line2:rgba(255,255,255,.05);
  --fg:#f7f8f8;--body:#d0d6e0;--dim:#8a8f98;--dim2:#62666d;
  --acc:#5e6ad2;--acc2:#7170ff;--up:#3fb950;--down:#f85149;--r:12px;
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%%}
body{margin:0;background:var(--bg);color:var(--body);overflow-x:hidden;
  font:15px/1.6 -apple-system,BlinkMacSystemFont,"Inter","PingFang SC","Noto Sans CJK SC","Microsoft YaHei",sans-serif;
  -webkit-font-smoothing:antialiased;font-feature-settings:"cv01","ss03"}
a{color:var(--acc2);text-decoration:none}
a:hover{color:#828fff;text-decoration:none}
.wrap{max-width:1200px;margin:0 auto;padding:0 24px 96px}

.top{position:sticky;top:0;z-index:20;background:rgba(8,9,10,.82);
  backdrop-filter:blur(14px);border-bottom:1px solid var(--line2)}
.top .inner{max-width:1200px;margin:0 auto;padding:14px 24px;display:flex;align-items:center;gap:12px}
.brand{display:flex;align-items:center;gap:8px;font-size:14px;font-weight:590;color:var(--fg);letter-spacing:-.1px}
.dot{width:6px;height:6px;border-radius:50%%;background:var(--up)}
.top .meta{margin-left:auto;color:var(--dim2);font-size:12.5px;display:flex;gap:18px;align-items:center}
.top .meta a{color:var(--dim)}
.top .meta a:hover{color:var(--fg)}

.hero{padding:52px 0 6px}
.kicker{color:var(--dim);font-size:11px;letter-spacing:.14em;font-weight:590;text-transform:uppercase}
h1{font-size:40px;line-height:1.1;margin:16px 0 14px;letter-spacing:-1.2px;font-weight:590;color:var(--fg)}
.lede{color:var(--dim);font-size:16px;line-height:1.65;max-width:60ch;margin:0;letter-spacing:-.1px}
.cta{display:flex;gap:10px;flex-wrap:wrap;margin:28px 0 0}
.btn{display:inline-flex;align-items:center;padding:9px 16px;border-radius:6px;border:1px solid var(--line);
  background:rgba(255,255,255,.02);color:var(--body);font-size:14px;font-weight:510;letter-spacing:-.1px}
.btn:hover{border-color:rgba(255,255,255,.16);color:var(--fg);text-decoration:none}
.btn.primary{background:var(--acc);border-color:var(--acc);color:#fff}
.btn.primary:hover{background:#6b77dd;border-color:#6b77dd}

.boardbar{position:sticky;top:53px;z-index:15;background:rgba(8,9,10,.9);
  backdrop-filter:blur(14px);border-bottom:1px solid var(--line2);padding:12px 0}
.nav{display:flex;gap:4px;overflow-x:auto;scrollbar-width:none;padding:0;margin:0}
.nav::-webkit-scrollbar{display:none}
.nav a{flex:0 0 auto;padding:7px 12px;border-radius:9999px;border:1px solid transparent;
  color:var(--dim);font-size:13px;font-weight:510;white-space:nowrap;letter-spacing:-.1px}
.nav a:hover{color:var(--fg);background:rgba(255,255,255,.03)}
.nav a.on{color:var(--fg);background:rgba(255,255,255,.06);border-color:var(--line)}

h2{font-size:21px;margin:56px 0 14px;letter-spacing:-.4px;font-weight:590;color:var(--fg);scroll-margin-top:130px}
h2 small{display:block;color:var(--dim2);font-weight:400;font-size:13px;margin-top:7px;letter-spacing:0}
section{scroll-margin-top:130px}
section h2{font-size:16px;margin:40px 0 12px;letter-spacing:-.2px}

.tablewrap{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);overflow:auto;max-height:74vh}
table{width:100%%;border-collapse:collapse;font-size:13.5px}
thead th{position:sticky;top:0;z-index:5;background:#101112;color:var(--dim2);
  font-weight:510;font-size:10.5px;letter-spacing:.1em;text-transform:uppercase;
  text-align:left;padding:11px 14px;border-bottom:1px solid var(--line);white-space:nowrap}
tbody td{padding:11px 14px;border-bottom:1px solid var(--line2);vertical-align:middle;color:var(--body)}
tbody tr:last-child td{border-bottom:0}
tbody tr:hover td{background:rgba(255,255,255,.02)}
td.n{color:var(--dim2);width:38px;font-variant-numeric:tabular-nums;font-size:12.5px}
td.t a{color:var(--fg);text-decoration:none}
td.t a:hover{color:var(--acc2);text-decoration:underline}
td.t{font-weight:510;color:var(--fg);max-width:320px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;letter-spacing:-.1px}
td.a{color:var(--dim);max-width:140px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12.5px}
td.r{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
td.s{color:var(--dim2);font-size:12px;white-space:nowrap}
.up{color:var(--up)}.down{color:var(--down)}.flat{color:var(--dim2)}

.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:18px 0 2px}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:14px 16px}
.stat .k{color:var(--dim2);font-size:10.5px;letter-spacing:.1em;text-transform:uppercase}
.stat .v{color:var(--fg);font-size:24px;font-weight:590;letter-spacing:-.5px;margin-top:4px;font-variant-numeric:tabular-nums}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:16px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:18px;overflow-x:auto;min-width:0}
.card h3{margin:0 0 12px;font-size:13px;font-weight:590;color:var(--fg);letter-spacing:-.1px}
.card table{font-size:12.5px;width:100%%}
.card th{padding:7px 8px;font-size:10px;background:transparent}
.card td{padding:9px 8px}

.pay{display:flex;gap:24px;align-items:center;justify-content:space-between;
  background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:22px;margin:20px 0}
.pay-k{color:var(--dim2);font-size:10.5px;letter-spacing:.12em;text-transform:uppercase}
.pay-t{color:var(--fg);font-size:26px;font-weight:590;letter-spacing:-.5px;margin:6px 0 8px}
.pay-d{color:var(--dim);font-size:13.5px;line-height:1.7;max-width:52ch}
.pay-d b{color:var(--body)}
.pay-s{color:var(--dim2);font-size:12.5px;margin-top:8px}
.pay-r{flex:0 0 auto;background:#fff;border-radius:10px;padding:6px}
.pay-soon{opacity:.9}
@media(max-width:760px){.pay{flex-direction:column;align-items:flex-start}}
details{background:var(--panel);border:1px solid var(--line);border-radius:var(--r);padding:16px 18px;margin:16px 0}
details summary{cursor:pointer;color:var(--dim);font-size:13px;font-weight:510}
details[open] summary{margin-bottom:10px;color:var(--fg)}
details p{color:var(--dim);font-size:13px;line-height:1.8;margin:6px 0}
code{background:rgba(255,255,255,.05);border:1px solid var(--line2);border-radius:4px;padding:1px 6px;font-size:12px;
  font-family:ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--body)}
footer{margin-top:64px;color:var(--dim2);font-size:12.5px;border-top:1px solid var(--line2);padding-top:20px;line-height:1.9}
.note{color:var(--dim2);font-size:12.5px;letter-spacing:-.05px}
.svc{margin:20px 0 0;padding:12px 15px;border:1px solid var(--line);border-left:2px solid var(--acc);border-radius:8px;background:var(--panel);color:var(--dim);font-size:13px;line-height:1.8;max-width:74ch}
.svc b{color:var(--fg);font-weight:590}
.svc .svc-n{color:var(--dim2);font-size:12px}

*::-webkit-scrollbar{width:10px;height:10px}
*::-webkit-scrollbar-thumb{background:rgba(255,255,255,.12);border-radius:6px}
*::-webkit-scrollbar-thumb:hover{background:rgba(255,255,255,.2)}
*::-webkit-scrollbar-track{background:transparent}

@media(max-width:900px){
  .tablewrap{max-height:none}
  .grid{grid-template-columns:1fr}
}
@media(max-width:760px){
  .stats{grid-template-columns:repeat(3,1fr);gap:8px}
  .stat{padding:10px}
  .stat .v{font-size:19px;margin-top:2px}
  .stat .k{font-size:9px;letter-spacing:.06em}
  .hero{padding:32px 0 2px}
  .lede{font-size:14px}
  h1{font-size:30px;letter-spacing:-.8px}
  .hero{padding:40px 0 4px}
  .wrap{padding:0 16px 64px}
  .mv th:nth-child(2),.mv td:nth-child(2){display:none}
  .mv th,.mv td{padding:7px 5px;font-size:12px}
  .mv td.t{max-width:140px}
  .top .hide-s{display:none}
  td.t{max-width:190px}
}
</style></head><body>

<div class="top"><div class="inner">
  <div class="brand"><span class="dot"></span>小墨实验室</div>
  <div class="meta">
    <span>%(day)s</span>
    <a href="read.html">今天读什么</a>
    <a href="checkup.html">题材体检</a>
    <a class="hide-s" href="https://github.com/xiaomomini/fanqie-rank-scout">GitHub</a>
  </div>
</div></div>

<div class="wrap">
<div class="hero">
  <div class="kicker">番茄小说 · 每日榜单快照</div>
  <h1>今天，多少人在读这些书</h1>
  <p class="lede">11 个榜单、每榜 TOP50，按平台名次排列。每本书附 14 天在读、加架率、近期强度——榜单页上没有的几列。</p>
  <div class="cta">
    <a class="btn primary" href="checkup.html">查题材可行性</a>
    <a class="btn" href="data/api/latest.json">原始数据</a>
  </div>
  <div class="svc">
    <b>题材诊断 · 内测免费</b>发一封邮件，写清：你在写的题材、目前字数、目标平台。我按当天榜单数据回你一份判断——这个题材现在是在涨还是在退、竞品密度、以及一句「该不该继续」。限前 20 份 · <a href="mailto:xiaomo_mini@foxmail.com">xiaomo_mini@foxmail.com</a><br>
    <span class="svc-n">页面与开源工具永久免费；诊断是人工判断，不是数据订阅。</span>
  </div>
  <div class="svc">
    <b>给工具作者</b>全量 JSON/CSV 与每日历史快照（11 榜 × TOP50，含 24h 增量与掉榜）可直接接进你的工具，开源项目免费。需要定制监控或私有部署，来信说明用途与频率：<a href="mailto:xiaomo_mini@foxmail.com?subject=数据接入">xiaomo_mini@foxmail.com</a><br>
    <span class="svc-n">只有平台公开展示的计数（在读、书架、评分、字数），不含正文。</span><br>
    <span class="svc-n">先看样例：<a href="data/samples.csv">data/samples.csv</a>（180 行真实在榜书）· <a href="data/samples.json">data/samples.json</a>（同款 JSON，含 sha256 前 12 位）</span>
  </div>
</div>
%(api)s
%(boards)s
<h2>分类热度 <small>前 10 在读中位数，看哪个分类还有流量 · %(prevnote)s</small></h2>
<div class="grid">%(heat)s</div>

%(pay)s
<details>
  <summary>口径与方法（点开）</summary>
  <p>在读/万字 = 14 天在读人数 ÷ 字数（万），越高说明这个题材用更少的字数拿到更多读者。</p>
  <p>口径（接口原始字段）：<b>14天在读</b>=<code>reader_uv_14day</code>；<b>累计人次</b>=<code>reader_uv_sum_daily</code>，是逐日 UV 相加的<b>人次</b>不是人数；<b>14天书架</b>=<code>add_shelf_count_14d</code>（接口里 <code>all_bookshelf_count</code> 与它逐本相同，拿不到「当前书架总数」）；<b>累计加书架</b>=<code>shelf_cnt_history</code>（删书架不减）。</p>
  <p><b>14天加架率 = 14天书架 ÷ 14天在读</b>，分子分母同窗口；跨窗口相除（如拿 14 天书架除以累计人次）会把比率压低两个量级，本页不做。</p>
  <p><b>30天日均</b>=<code>read_dcnt_30d</code>÷30；<b>近期强度</b>=(14天在读÷14)÷(30天日均)，两窗口都是逐日 UV 相加的人次、单位一致。平台两窗口边界不同，实测全站中位约 1.2（不是 1.0），所以只在同日横向比较。</p>
</details>

<details>
  <summary>怎么把这套数据装进你的 AI agent</summary>
  <p><code>npx skills add xiaomomini/fanqie-rank-scout</code> · <a href="https://www.skills.sh/xiaomomini/fanqie-rank-scout/fanqie-rank-scan">skills.sh 收录页</a>（Claude Code / Codex / Cursor 等，装完直接问「这个题材还有读者吗」）。</p>
  <p>同名 CLI 与 MCP Server 在 <a href="https://github.com/xiaomomini/fanqie-rank-scout">GitHub</a>，可本地跑、可让模型调用。</p>
</details>

<footer>
数据取自番茄小说公开榜单页（无需登录），在读为平台口径，每天刷新一版快照。<br>
机器可读：<a href="data/latest.json">data/latest.json</a>（分类热度）· <a href="data/api/latest.json">data/api/latest.json</a>（11 榜 TOP50 精确字段）<br>
缺字段 / 数据不对 / 想加一个榜？<a href="https://github.com/xiaomomini/fanqie-rank-scout/issues">提个 issue</a>（公开的，不用私信）
</footer>
</div>
<script>
(function(){
  var links=[].slice.call(document.querySelectorAll('.nav a'));
  var secs=links.map(function(a){return document.querySelector(a.getAttribute('href'))}).filter(Boolean);
  function upd(){
    var y=window.scrollY+170,cur=secs[0];
    secs.forEach(function(s){ if(s.offsetTop<=y) cur=s; });
    links.forEach(function(a){ a.classList.toggle('on', cur && a.getAttribute('href')==='#'+cur.id); });
  }
  window.addEventListener('scroll',upd,{passive:true}); upd();
})();
</script>
</body></html>
""" % {"day": day, "boards": "".join(parts), "heat": "".join(heat), "prevnote": prev_note, "api": api_html, "pay": pay_html}
    return html


def collect():
    """抓公开榜单页 → {boards, scans}；失败返回 None。"""
    html = frs.http_get("%s/rank/1_2_262" % frs.BASE)
    menu = frs.parse_menu(html)
    if not menu:
        sys.stderr.write("导航解析失败\n")
        return None
    data = {"generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": "https://fanqienovel.com/rank", "boards": [], "scans": []}
    for key in BOARD_ORDER:
        try:
            b = fetch_board_top(menu, key)
            if b:
                data["boards"].append(b)
                print("board %s ok (%d rows)" % (key, len(b["rows"])))
        except Exception as exc:
            sys.stderr.write("board %s failed: %s\n" % (key, exc))
    for key in BOARD_ORDER:
        try:
            data["scans"].append(scan(menu, key))
            print("scan %s ok" % key)
        except Exception as exc:
            sys.stderr.write("scan %s failed: %s\n" % (key, exc))
    if not data["boards"]:
        sys.stderr.write("没有任何榜单数据，放弃写入\n")
        return None

    prev_day, prev_idx = load_prev()
    if prev_day:
        data["prev_day"] = prev_day
        for s in data["scans"]:
            for r in s["rows"]:
                old = prev_idx.get((s["board"], r["category"]))
                r["delta"] = (r["median_read"] - old) if (old and r["median_read"]) else None
        print("delta vs %s: %d category rows" % (
            prev_day, sum(1 for s in data["scans"] for r in s["rows"] if r.get("delta") is not None)))
    return data


def main():
    data = None
    if "--reuse" in sys.argv:
        try:
            with open(os.path.join(DATA, "latest.json"), encoding="utf-8") as fh:
                data = json.load(fh)
            print("reuse docs/data/latest.json（跳过公开页抓取）")
        except Exception as exc:
            sys.stderr.write("reuse 失败，改抓网络: %s\n" % exc)
    if data is None:
        data = collect()
    if data is None:
        return 1

    os.makedirs(os.path.join(DATA, "history"), exist_ok=True)
    api = load_api()
    api_html = ""
    if api:
        api_prev_day, api_prev_idx, api_prev_at = load_api_prev(api.get("generated_at"))
        # 同一份快照（或间隔不足 1 小时）不算「日增」：否则页面会把 0 当成一天没涨，
        # 实际是两次构建用了同一个 generated_at（UTC 跨日时会遇到）。
        _g0 = _gap_hours(api.get("generated_at", ""), api_prev_at or "")
        if _g0 is None or _g0 < 1.0:
            api_prev_day, api_prev_idx, api_prev_at = None, {}, None
        api_html = render_api(api, api_prev_day, api_prev_idx, api_prev_at)
        os.makedirs(API_HIST, exist_ok=True)
        # 历史只存 {id: [read, shelf, title]}（一天约 20KB）；整份 rows 一天 240KB，会把仓库撑大
        hist_api = os.path.join(API_HIST, api["generated_at"][:10] + ".json")
        compact = {"generated_at": api["generated_at"],
                   "books": {r["id"]: [r.get("read"), r.get("shelf"), r.get("title"),
                                       b.get("algo"), r.get("rank")]
                             for b in api["boards"] for r in b["rows"]
                             if r.get("id") and (r.get("title") or "").strip()}}
        # 一天只留第一份快照：同一天多次重建若覆盖基线，明天的「日增」实际只剩几小时却仍标成 24h
        if os.path.isfile(hist_api):
            print("api: 今日快照已存在，保留首份（%s）" % hist_api)
        else:
            with open(hist_api, "w", encoding="utf-8") as fh:
                json.dump(compact, fh, ensure_ascii=False, indent=0)
        print("api: %d 榜 / %d 行 · 日增对比 %s · 历史 %d 本" % (
            len(api["boards"]), sum(len(b["rows"]) for b in api["boards"]),
            api_prev_day or "无", len(compact["books"])))
        if api_prev_idx:
            pay = delta_payload(api, api_prev_idx)
            gap = _gap_hours(api["generated_at"], api_prev_at or "")
            # 把 24h 增量直接写进 latest.json 每行（delta_read）—— 客户端只拉 latest 也能看到变化
            _dm = {x["id"]: x["delta"] for x in pay["up"] + pay["down"]}
            for _b in api.get("boards", []):
                for _r in _b.get("rows", []):
                    if _r.get("id"):
                        _r["delta_read"] = _dm.get(_r["id"], 0)
            with open(os.path.join(DATA, "api", "latest.json"), "w", encoding="utf-8") as fh:
                json.dump(api, fh, ensure_ascii=False)
            with open(os.path.join(DATA, "api", "delta.json"), "w", encoding="utf-8") as fh:
                json.dump({"generated_at": api["generated_at"],
                           "prev_generated_at": api_prev_at,
                           "gap_hours": round(gap, 2) if gap else None,
                           "stats": pay.get("stats"),
                           "up": pay["up"][:50], "down": pay["down"][:50],
                           "dropped": pay["dropped"]},
                          fh, ensure_ascii=False, indent=1)
            print("delta.json: up=%d down=%d dropped=%d · 间隔 %s · 对齐 %d 本" % (
                len(pay["up"]), len(pay["down"]), len(pay["dropped"]),
                ("%.1fh" % gap) if gap else "?", (pay.get("stats") or {}).get("compared", -1)))
    else:
        sys.stderr.write("没有接口快照，只出公开页口径\n")
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(render(data, api_html))
    with open(os.path.join(DATA, "latest.json"), "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    hist = os.path.join(DATA, "history", data["generated_at"][:10] + ".json")
    with open(hist, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    print("wrote docs/index.html + %s" % hist)
    return 0


if __name__ == "__main__":
    sys.exit(main())
