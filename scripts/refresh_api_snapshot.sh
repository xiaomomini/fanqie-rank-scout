#!/usr/bin/env bash
# 刷新 docs/data/api/latest.json（10 榜 × TOP50 精确字段）。
#
# 依赖本机的 GPL 签名后端（不进仓库）：默认 $HOME/projects/inkflow/vendor/fanqie-hongguo-api-kit
# 覆盖：KIT_DIR=/path bash scripts/refresh_api_snapshot.sh [榜列表]
# 失败不删旧快照：宁可页面显示昨天的整数（build_site.py 有 >26h 过期保护），也不要写半份数据。
set -euo pipefail
cd "$(dirname "$0")/.."

KIT_DIR="${KIT_DIR:-$HOME/projects/inkflow/vendor/fanqie-hongguo-api-kit}"
BOARDS="${1:-101,108,111,109,102,100,200,104,201,601,113}"
OUT="docs/data/api/latest.json"
TMP="$(mktemp -t rank-api.XXXXXX.json)"
BUN="$HOME/.bun/bin/bun"
[ -x "$BUN" ] || BUN="$(command -v bun || true)"

if [ ! -f "$KIT_DIR/dump_rank.ts" ]; then
  echo "skip: 没有本地签名后端（$KIT_DIR），保留现有快照"
  rm -f "$TMP"
  exit 0
fi
if [ -z "${BUN:-}" ]; then
  echo "skip: 找不到 bun"
  rm -f "$TMP"
  exit 0
fi

echo "dump: $BOARDS -> $TMP"
( cd "$KIT_DIR" && "$BUN" run dump_rank.ts "$TMP" "$BOARDS" )

# 榜单条目不带 read_dcnt_30d（30 天窗口），由 multi-detail 按书补齐；失败不阻塞（页面按缺失渲染 -）。
if [ -f "$KIT_DIR/enrich_read30d.ts" ]; then
  ( cd "$KIT_DIR" && "$BUN" run enrich_read30d.ts "$TMP" 20 ) || echo "warn: 30 天字段补齐失败，本次快照无 30天日均"
fi

python3 - "$TMP" "$OUT" <<'PY'
import json, os, sys
src, dst = sys.argv[1], sys.argv[2]
d = json.load(open(src, encoding="utf-8"))
# 署名：这份数据是谁给的（给拿到 json 的程序用户一个找回来的路）
d["homepage"] = "http://47.254.78.206/rank/"
d["repo"] = "https://github.com/xiaomomini/fanqie-rank-scout"
# 指路：还有 24h 涨跌文件与体检聚合（拿 latest 的人不知道它们存在）
d["delta_url"] = "http://47.254.78.206/rank/data/api/delta.json"
d["checkup_url"] = "http://47.254.78.206/rank/data/checkup.json"
d["mini_url"] = "http://47.254.78.206/rank/data/api/latest.min.json"
d["schema_url"] = "https://github.com/xiaomomini/fanqie-rank-scout/blob/main/docs/data/SCHEMA.md"
boards = d.get("boards") or []
rows = sum(len(b.get("rows") or []) for b in boards)
if len(boards) < 8 or rows < 200:
    sys.exit("拒绝写入：只有 %d 榜 / %d 行（要求 >=8 榜、>=200 行）" % (len(boards), rows))
os.makedirs(os.path.dirname(dst), exist_ok=True)
with open(dst, "w", encoding="utf-8") as fh:
    json.dump(d, fh, ensure_ascii=False)
print("ok: %s · %d 榜 / %d 行 / %d 本 · %s" % (
    dst, len(boards), rows, len({r.get("id") for b in boards for r in b["rows"] if r.get("id")}),
    d.get("generated_at")))
PY
rm -f "$TMP"
