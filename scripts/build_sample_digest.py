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
# 样张专用 CTA：邮件本身不能带「来订阅」；样张页是给还没订的人看的
cta = ('<div style="max-width:560px;margin:14px auto 0;text-align:center;'
       'font-family:-apple-system,\'PingFang SC\',sans-serif;font-size:14px">'
       '<a href="https://afdian.com/a/xiaomo-lab" target="_blank" rel="noopener" '
       'style="display:inline-block;background:#5e6ad2;color:#fff;padding:10px 18px;'
       'border-radius:10px;text-decoration:none">我也要订阅 · 5 元/月 →</a>'
       '<div style="color:#62666d;font-size:12px;margin-top:8px">'
       '订阅时在爱发电的「留言」里写 2–3 个题材 + 你的邮箱</div></div>')
if "</body>" in html:
    html = html.replace("</body>", cta + "</body>", 1)
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print(f"sample-digest: {d['today']} · pick={len(d['pick'])} · {len(html)}B")
