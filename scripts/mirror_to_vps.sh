#!/usr/bin/env bash
# 把 docs/ 同步到 VPS 的 http://byaway.cc.cd/rank/ —— github.io 在国内不可达，这是给中文读者的镜像。
#
# 幂等：rsync 覆盖文件；nginx 片段只在缺失时插入一次；不碰已有 location。
# 用法：bash scripts/mirror_to_vps.sh [--check]
#   --check 只探测线上状态，不做任何改动
set -euo pipefail
cd "$(dirname "$0")/.."

VPS="${VPS:-root@47.254.78.206}"
KEY="${KEY:-$(ls -t "$HOME"/.ssh/vps-panel* 2>/dev/null | grep -v '\.pub$' | head -1)}"
REMOTE_DIR="${REMOTE_DIR:-/var/www/rank}"
PUBLIC_URL="${PUBLIC_URL:-http://byaway.cc.cd/rank/}"
SSH=(ssh -i "$KEY" -o ConnectTimeout=10 -o BatchMode=yes "$VPS")

if [ "${1:-}" = "--check" ]; then
  printf "mirror %s -> " "$PUBLIC_URL"
  curl -s -m 15 -o /tmp/rank-mirror.html -w "%{http_code} %{size_download}B\n" "$PUBLIC_URL"
  printf "local  index.html %s bytes\n" "$(wc -c < docs/index.html)"
  exit 0
fi

echo "1/4 rsync docs/ -> $VPS:$REMOTE_DIR"
"${SSH[@]}" "mkdir -p '$REMOTE_DIR'"
rsync -az --delete -e "ssh -i $KEY -o ConnectTimeout=10 -o BatchMode=yes" docs/ "$VPS:$REMOTE_DIR/"

echo "2/4 nginx 路由（只在缺失时插入）"
"${SSH[@]}" 'bash -s' <<'REMOTE'
set -euo pipefail
CONF=/etc/nginx/sites-enabled/sub
if grep -q 'location /rank/' "$CONF"; then
  echo "   already present"
  exit 0
fi
mkdir -p /etc/nginx/backups
cp -a "$CONF" "/etc/nginx/backups/sub.bak-rank-$(date +%Y%m%d%H%M%S)"
python3 - "$CONF" <<'PY'
import sys
p = sys.argv[1]
src = open(p, encoding='utf-8').read()
anchor = "    location = /health {"
snippet = """    location = /rank {
        return 301 /rank/;
    }

    location /rank/ {
        alias /var/www/rank/;
        index index.html;
        charset utf-8;
    }

"""
if anchor not in src:
    sys.exit("anchor not found: %s" % anchor)
src = src.replace(anchor, snippet + anchor, 1)
open(p, 'w', encoding='utf-8').write(src)
print("   inserted before", anchor.strip())
PY
nginx -t
systemctl reload nginx
REMOTE

echo "3/4 验证"
BASE="${PUBLIC_URL%/rank/}"
for p in / /health /scout /rank/ /rank/data/latest.json /rank/data/api/latest.json; do
  printf "  %-28s " "$p"
  curl -s -m 15 -o /dev/null -w "%{http_code} %{size_download}B\n" "$BASE$p"
done

echo "4/4 文件一致性（以 VPS 磁盘为准，公网入口单列）"
LOCAL_SUM=$(python3 -c "import hashlib;print(hashlib.md5(open('docs/index.html','rb').read()).hexdigest())")
REMOTE_SUM=$("${SSH[@]}" "md5sum '$REMOTE_DIR/index.html' 2>/dev/null | cut -d' ' -f1")
echo "  local $LOCAL_SUM"
echo "  vps   ${REMOTE_SUM:-missing}"
if [ "$LOCAL_SUM" != "$REMOTE_SUM" ]; then
  echo "  MISMATCH（rsync 未落地）"
  exit 1
fi
echo "  OK 文件一致"

# 公网入口单独报：CF Always Use HTTPS + 443 由 Xray fallback 接管 → 目前 301→404，
# 这是入口层问题，不影响上面的同步结论，也不该让本脚本 exit 1。
PUB_CODE=$(curl -s -m 15 -o /dev/null -w "%{http_code}" "$PUBLIC_URL" || echo "000")
echo "5/5 公网入口 $PUBLIC_URL -> $PUB_CODE（已知断点：CF 301 → https 443 Xray fallback 404）"
