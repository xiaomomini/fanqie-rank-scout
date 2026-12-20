#!/usr/bin/env bash
# 站内链接 + 关键入口自检（每轮改完页面跑一次）
set -uo pipefail
cd "$(dirname "$0")/.."
python3 - <<'PY'
import re, urllib.request, urllib.error
BASE = "http://47.254.78.206/rank/"
bad = 0; tot = 0
pages = ["index.html", "checkup.html", "read.html", "check.html"]
for f in pages:
    try:
        h = open("docs/" + f, encoding="utf-8").read()
    except FileNotFoundError:
        print("SKIP missing", f); continue
    hrefs = {m for m in re.findall(r'href="([^"]+)"', h) if not m.startswith(("http", "#", "mailto"))}
    for x in hrefs:
        tot += 1
        u = BASE + x.lstrip("/")
        try:
            if urllib.request.urlopen(u, timeout=8).status != 200:
                bad += 1; print("BAD", x)
        except Exception as e:
            bad += 1; print("ERR", x, str(e)[:50])
print(f"linkcheck: {tot} links, {bad} bad")
raise SystemExit(1 if bad else 0)
PY
