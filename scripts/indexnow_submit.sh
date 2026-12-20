#!/usr/bin/env bash
# 提交关键页到 IndexNow（Bing/Yandex 等）—— 数据更新后调一次
# key 文件 docs/<KEY>.txt 已随 mirror 上线
set -uo pipefail
cd "$(dirname "$0")/.."
KEY="$(ls docs/*.txt 2>/dev/null | grep -E 'docs/[0-9a-f]{32}\.txt$' | head -1 | sed 's|docs/||; s|\.txt$||')"
[ -z "$KEY" ] && { echo "no IndexNow key"; exit 1; }
BASE="http://47.254.78.206/rank"
URLS="\"$BASE/\",\"$BASE/checkup.html\",\"$BASE/read.html\",\"$BASE/check.html\""
code=$(curl -s -o /dev/null -w '%{http_code}' -m 15 -X POST "https://api.indexnow.org/indexnow" \
  -H "Content-Type: application/json; charset=utf-8" \
  -d "{\"host\":\"47.254.78.206\",\"key\":\"$KEY\",\"keyLocation\":\"$BASE/$KEY.txt\",\"urlList\":[$URLS]}")
echo "indexnow submit -> $code"
[ "$code" = "200" ] || [ "$code" = "202" ]

# 也给 github.io 提交（host 不同，需各自 keyLocation）
GKEY=$(basename "$(ls docs/*.txt 2>/dev/null | grep -E 'docs/[0-9a-f]{32}\.txt$' | head -1)" .txt)
GBASE="https://xiaomomini.github.io/fanqie-rank-scout"
GURLS="\"$GBASE/\",\"$GBASE/checkup.html\",\"$GBASE/read.html\""
gcode=$(curl -s -o /dev/null -w '%{http_code}' -m 15 -X POST "https://api.indexnow.org/indexnow" \
  -H "Content-Type: application/json; charset=utf-8" \
  -d "{\"host\":\"xiaomomini.github.io\",\"key\":\"$GKEY\",\"keyLocation\":\"$GBASE/$GKEY.txt\",\"urlList\":[$GURLS]}")
echo "indexnow submit github.io -> $gcode"
