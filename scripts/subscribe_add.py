#!/usr/bin/env python3
"""把一个付费订阅者加入 fanqie-subscribers.json（daily-digest 会按它发每日邮件）。

用法:
  python3 scripts/subscribe_add.py --email a@b.com --genres 悬疑,灵异 --name 昵称
  python3 scripts/subscribe_add.py --list        # 看现有订阅者
  python3 scripts/subscribe_add.py --email a@b.com --remove

字段与 daily-digest.py 一致: email / name / genres / per_week / exclude
"""
import json, os, sys, argparse

PATH = os.path.expanduser("~/.hermes/state/fanqie-subscribers.json")

def load():
    if not os.path.exists(PATH):
        return []
    try:
        return json.load(open(PATH, encoding="utf-8")) or []
    except Exception:
        return []

def save(rows):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    tmp = PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    os.replace(tmp, PATH)

ap = argparse.ArgumentParser()
ap.add_argument("--email")
ap.add_argument("--genres", help="逗号分隔，如 悬疑,灵异")
ap.add_argument("--name", default="")
ap.add_argument("--per-week", type=int, default=3)
ap.add_argument("--remove", action="store_true")
ap.add_argument("--list", action="store_true")
a = ap.parse_args()

rows = load()
if a.list:
    for r in rows:
        print(f"{r.get('email',''):32s} {r.get('name',''):10s} {','.join(r.get('genres') or [])}")
    print(f"共 {len(rows)} 个订阅者")
    sys.exit(0)

if not a.email:
    print("需要 --email"); sys.exit(2)

if a.remove:
    n = len(rows)
    rows = [r for r in rows if (r.get("email") or "").lower() != a.email.lower()]
    save(rows)
    print(f"删除 {n-len(rows)} 条，剩 {len(rows)}")
    sys.exit(0)

genres = [g.strip() for g in (a.genres or "").split(",") if g.strip()]
if not genres:
    print("需要 --genres"); sys.exit(2)

hit = next((r for r in rows if (r.get("email") or "").lower() == a.email.lower()), None)
if hit:
    hit["genres"] = genres; hit["name"] = a.name or hit.get("name", ""); hit["per_week"] = a.per_week
    print("已更新:", hit["email"], genres)
else:
    rows.append({"email": a.email, "name": a.name, "genres": genres,
                 "per_week": a.per_week, "exclude": []})
    print("已新增:", a.email, genres)
save(rows)
print("共", len(rows), "个订阅者 →", PATH)
