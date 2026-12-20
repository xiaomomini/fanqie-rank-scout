#!/usr/bin/env python3
"""番茄榜单 · 每日推送。把当天数据整理成「可直接口播」的素材。

用法:
  python daily-digest.py                # 只生成 HTML 到 /tmp/digest.html
  python daily-digest.py --send 邮箱    # 生成并发送
"""
import json, os, sys, smtplib, ssl
from datetime import datetime
from email.mime.text import MIMEText
from email.header import Header
from email.utils import formataddr

ROOT = "/home/chengxu/projects/fanqie-rank-scout"

def load_env():
    p = "/home/chengxu/.hermes/.env"
    if not os.path.exists(p): return
    for line in open(p, encoding="utf-8", errors="ignore"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line: continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

load_env()
API = f"{ROOT}/docs/data/api/latest.json"
HIST = f"{ROOT}/docs/data/api/history"


def load():
    api = json.load(open(API))
    prev = {}
    files = sorted(f for f in os.listdir(HIST) if f.endswith(".json"))
    if len(files) >= 2:
        f = files[-2]
        d = json.load(open(os.path.join(HIST, f)))
        books = d.get("books")
        if isinstance(books, dict):
            for bid, v in books.items():
                if isinstance(v, list) and v:
                    prev[bid] = {"read": v[0], "shelf": v[1] if len(v) > 1 else None,
                                 "title": v[2] if len(v) > 2 else "", "rank": v[4] if len(v) > 4 else None}
        else:
            for b in d.get("boards", []):
                for r in b.get("rows", []):
                    if r.get("id"):
                        prev[r["id"]] = {"read": r.get("read"), "shelf": r.get("shelf"),
                                         "title": r.get("title"), "rank": r.get("rank")}
        prev_day = d.get("generated_at", "")[:10]
    else:
        prev_day = ""
    seen, books = set(), []
    for b in api["boards"]:
        for r in b["rows"]:
            if r.get("id") and r["id"] not in seen:
                seen.add(r["id"])
                r["_board"] = b.get("name")
                books.append(r)
    return api, books, prev, prev_day


def fmt(n):
    if n is None: return "-"
    return f"{n/10000:.1f}万" if abs(n) >= 10000 else f"{n:,}"


def pct(x):
    return f"{x*100:.1f}%" if x is not None else "-"


def angle(g, delta, rate):
    """一句口播角度 —— 优先用这本书自己的数字，不用模板句（避免 5 本都一样）。"""
    parts = []
    if rate is not None and rate >= 0.12:
        parts.append("加架率 %.0f%%（高于常见水位）" % (rate * 100))
    elif rate is not None and rate >= 0.05:
        parts.append("加架率 %.0f%%（在正常水位）" % (rate * 100))
    if delta is not None and delta > 0:
        if delta >= 30000:
            parts.append("24h +%s 万" % round(delta / 10000, 1))
        elif delta >= 1000:
            parts.append("24h +%s" % f"{delta:,}")
    g = (g or "").strip()
    if parts:
        base = "·".join(parts)
        if g:
            return f"{base}｜这个题材有人看（{g}）"
        return base
    # 兜底：没有数字信号就说一句题材话
    if "悬疑" in g or "灵异" in g: return "熬夜党吃这一口"
    if "都市" in g: return "通勤路上能追"
    if "玄幻" in g or "仙侠" in g: return "老书虫的口味"
    if "历史" in g: return "男频硬通货"
    if "豪门" in g or "言情" in g: return "女频情绪价值"
    return "在读在涨，值得一试"


def build(genres=None, top=3):
    api, books, prev, prev_day = load()
    if genres:
        def hit(b):
            g = " ".join((b.get("genres") or []) + [b.get("_board") or ""])
            return any(x and x in g for x in genres)
        books = [b for b in books if hit(b)]
    today = api["generated_at"][:10]
    for b in books:
        p = prev.get(b["id"])
        b["_delta"] = (b["read"] - p["read"]) if p and p.get("read") and b.get("read") else None
        b["_rate"] = (b["shelf"] / b["read"]) if b.get("shelf") and b.get("read") else None
        b["_prev_rank"] = p.get("rank") if p else None

    gain = sorted([b for b in books if b["_delta"] and b["_delta"] > 0],
                  key=lambda x: -x["_delta"])
    pick = [b for b in gain if (b["_rate"] or 0) >= 0.05][:top] or gain[:top]
    fresh = [b for b in books if b["id"] not in prev and b.get("read")]
    fresh = sorted(fresh, key=lambda x: -(x.get("read") or 0))[:5]
    today_ids = {b["id"] for b in books}
    dropped = []
    for bid, p in prev.items():
        if p.get("rank") and p["rank"] <= 25 and bid not in today_ids:
            dropped.append({"title": p.get("title") or "", "rank": p["rank"], "read": p.get("read")})
    dropped = sorted(dropped, key=lambda x: x["rank"])[:3]

    return {"today": today, "prev_day": prev_day, "pick": pick, "fresh": fresh,
            "dropped": dropped, "total": len(books)}


def render(d):
    pick_n = len(d["pick"])
    pick_head = f"今天可以推这 {pick_n} 本" if pick_n else "今天这个题材没有可推的书（数据见下方新上榜/掉榜）"
    rows = []
    for i, b in enumerate(d["pick"], 1):
        g = (b.get("genres") or ["未分类"])[0]
        rows.append(f"""
        <tr><td style="padding:14px 0;border-bottom:1px solid #222938">
          <div style="font-size:16px;font-weight:600;color:#f7f8f8">{i}. 《{b['title']}》</div>
          <div style="color:#8a8f98;font-size:13px;margin-top:4px">{b.get('author','')} · {g} · {b.get('chapters','-')} 章</div>
          <div style="color:#d0d6e0;font-size:13px;margin-top:6px">
            24h 在读 <b style="color:#3fb950">+{fmt(b['_delta'])}</b> · 14 天在读 {fmt(b.get('read'))} · 加架率 {pct(b['_rate'])}
          </div>
          <div style="color:#8a8f98;font-size:13px;margin-top:4px">口播角度：{angle(g, b['_delta'], b['_rate'])}</div>
        </td></tr>""")
    fresh = "".join(f"<li style='margin:4px 0'>{b['title']}（{fmt(b.get('read'))}）</li>" for b in d["fresh"]) or "<li>今天没有新上榜</li>"
    dropped = "".join(f"<li style='margin:4px 0'>{b['title']}（昨天第 {b['rank']} 名）</li>" for b in d["dropped"]) or "<li>没有掉榜</li>"

    html = f"""<!doctype html><html><body style="margin:0;background:#08090a;padding:24px">
<div style="max-width:560px;margin:0 auto;background:#0d1017;border:1px solid #222938;border-radius:14px;padding:26px;
 font-family:-apple-system,'PingFang SC','Noto Sans CJK SC',sans-serif;color:#d0d6e0">
  <div style="color:#7170ff;font-size:11px;letter-spacing:.14em;font-weight:600">番茄榜单 · 每日选题</div>
  <div style="color:#f7f8f8;font-size:22px;font-weight:600;margin:8px 0 4px">{d['today']}</div>
  <div style="color:#8a8f98;font-size:13px">收录 {d['total']} 本 · 对比 {d['prev_day'] or '无'} 快照</div>

  <div style="color:#f7f8f8;font-size:15px;font-weight:600;margin:22px 0 6px">{pick_head}</div>
  {('<table style="width:100%;border-collapse:collapse">' + ''.join(rows) + '</table>') if rows else ''}

  <div style="color:#f7f8f8;font-size:15px;font-weight:600;margin:22px 0 6px">新上榜</div>
  <ul style="margin:0;padding-left:18px;font-size:13px;color:#d0d6e0">{fresh}</ul>

  <div style="color:#f7f8f8;font-size:15px;font-weight:600;margin:22px 0 6px">掉榜预警</div>
  <ul style="margin:0;padding-left:18px;font-size:13px;color:#d0d6e0">{dropped}</ul>

  <div style="margin-top:24px;padding-top:14px;border-top:1px solid #222938;color:#62666d;font-size:12px">
    数据来自番茄公开榜单，每天更新。完整数据：<a href="https://xiaomomini.github.io/fanqie-rank-scout/" style="color:#7170ff">xiaomomini.github.io/fanqie-rank-scout</a><br>
    回复「退订」可随时取消。
  </div>
</div></body></html>"""
    return html


def send(html, to, subject="番茄榜单 · 今日可推 3 本"):
    host = os.environ.get("EMAIL_SMTP_HOST", "smtp.qq.com")
    port = int(os.environ.get("EMAIL_SMTP_PORT", "465"))
    user = os.environ.get("EMAIL_ADDRESS", "")
    pw = os.environ.get("EMAIL_PASSWORD", "")
    if not (user and pw):
        print("缺少 EMAIL_ADDRESS / EMAIL_PASSWORD"); return False
    msg = MIMEText(html, "html", "utf-8")
    msg["Subject"] = Header(subject, "utf-8")
    msg["From"] = formataddr(("小墨实验室", user))
    msg["To"] = to
    ctx = ssl.create_default_context()
    with smtplib.SMTP_SSL(host, port, context=ctx, timeout=25) as s:
        s.login(user, pw)
        s.sendmail(user, [to], msg.as_string())
    return True


def send_all():
    """按订阅画像逐个生成并发送。画像文件: ~/.hermes/state/fanqie-subscribers.json"""
    path = os.path.expanduser("~/.hermes/state/fanqie-subscribers.json")
    if not os.path.exists(path):
        print("  没有订阅画像，跳过"); return 0
    subs = json.load(open(path, encoding="utf-8"))
    ok = 0
    for sb in subs:
        email = (sb.get("email") or "").strip()
        if not email: continue
        d = build(sb.get("genres"), int(sb.get("per_week", 3)) + 2)
        if sb.get("exclude"):
            ex = set(sb["exclude"])
            d["pick"] = [b for b in d["pick"] if b["title"] not in ex][:int(sb.get("per_week", 3))]
        html = render(d)
        subj = "番茄榜单 · %s｜给你挑了 %d 本" % (d["today"][5:], len(d["pick"]))
        try:
            send(html, email, subj)
            ok += 1
            print(f"   → {email}  {len(d['pick'])} 本  ✓")
        except Exception as e:
            print(f"   → {email}  失败: {str(e)[:60]}")
    print(f"  共发送 {ok}/{len(subs)}")
    return ok


if __name__ == "__main__":
    genres = None
    if "--genres" in sys.argv:
        genres = [g.strip() for g in sys.argv[sys.argv.index("--genres") + 1].split(",") if g.strip()]
    top = 3
    if "--top" in sys.argv:
        top = int(sys.argv[sys.argv.index("--top") + 1])
    d = build(genres, top)
    html = render(d)
    name = "/tmp/digest-%s.html" % ("-".join(genres) if genres else "all")
    open(name, "w", encoding="utf-8").write(html)
    print(f"  已生成 {name} · 可推 {len(d['pick'])} 本 · 新上榜 {len(d['fresh'])} · 掉榜 {len(d['dropped'])}")
    for b in d["pick"]:
        print(f"   · 《{b['title'][:24]}》 +{fmt(b['_delta'])} 加架率 {pct(b['_rate'])} {angle((b.get('genres') or [''])[0], b['_delta'], b['_rate'])}")
    if "--send-all" in sys.argv:
        send_all(); sys.exit(0)
    if "--send" in sys.argv:
        to = sys.argv[sys.argv.index("--send") + 1]
        print("  发送:", "成功" if send(html, to) else "失败")
