#!/usr/bin/env python3
"""接口快照是否需要刷新：过期（>20h）、缺失或读不动 → exit 0；新鲜 → exit 1。

给 publish_site.sh 用：页面每天重建，但精确字段快照要靠本地签名后端单独拉。
"""
import json, os, sys
from datetime import datetime, timezone

MAX_H = float(os.environ.get("API_SNAPSHOT_MAX_H", "20"))
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "data", "api", "latest.json")
try:
    d = json.load(open(path, encoding="utf-8"))
    ts = d.get("generated_at", "")
    age = (datetime.now(timezone.utc)
           - datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)).total_seconds() / 3600.0
except Exception as exc:
    print("api snapshot 不可用（%s），需要刷新" % exc)
    sys.exit(0)
print("api snapshot 年龄 %.1fh（阈值 %.0fh）" % (age, MAX_H))
sys.exit(0 if age > MAX_H else 1)
