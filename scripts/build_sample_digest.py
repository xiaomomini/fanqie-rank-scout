#!/usr/bin/env python3
"""每日刷新 docs/sample-digest.html（subscription 样张，用当天数据）。"""
import importlib.util, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("dd", os.path.join(ROOT, "scripts", "daily-digest.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
d = m.build(["悬疑", "灵异"], 5)
html = m.render(d)
out = os.path.join(ROOT, "docs", "sample-digest.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print(f"sample-digest: {d['today']} · pick={len(d['pick'])} · {len(html)}B")
