#!/usr/bin/env bash
# 刷新公开数据页：重建 docs/ 并推送（GitHub Pages 自动发布）。
# 用法：bash scripts/publish_site.sh
# 备注：GitHub Actions 版本见 scripts/github-actions-daily-rank.yml.disabled，
#       因为 gh OAuth token 缺 workflow scope 推不上去；补上 scope 后可直接启用。
set -euo pipefail
cd "$(dirname "$0")/.."

# 精确字段快照不由 build_site.py 抓，过期就在这里补拉（>20h）。失败不阻塞页面重建：
# build_site.py 对 >26h 的旧快照会自动跳过精确数据段，不会把昨天的整数顶着今天的日期发出去。
if python3 scripts/needs_api_refresh.py; then
  bash scripts/refresh_api_snapshot.sh || echo "warn: 快照刷新失败，沿用现有快照"
fi

python3 scripts/build_site.py
git add docs
if git diff --cached --quiet; then
  echo "no change"
  exit 0
fi
git -c user.name=xiaomomini -c user.email=xiaomomini@users.noreply.github.com \
    commit -q -m "rank: $(date -u +%Y-%m-%d) snapshot"
git push -q origin HEAD
echo "published $(date -u +%Y-%m-%dT%H:%M:%SZ)"
