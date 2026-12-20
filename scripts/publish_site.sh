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
python3 scripts/build_genre_pages.py --quiet
python3 scripts/export_samples.py --quiet
python3 scripts/build_checkup.py
# DSH 发现路径的 SKILL.md 副本：始终与根 SKILL.md 同步（否则会两份不一致）
mkdir -p .dsh/skills/fanqie-rank-scan
cp SKILL.md .dsh/skills/fanqie-rank-scan/SKILL.md
git add docs .dsh
if git diff --cached --quiet; then
  echo "no change"
  exit 0
fi
git -c user.name=xiaomomini -c user.email=xiaomomini@users.noreply.github.com \
    commit -q -m "rank: $(date -u +%Y-%m-%d) snapshot"
git push -q origin HEAD
echo "published $(date -u +%Y-%m-%dT%H:%M:%SZ)"

# 国内镜像：github.io 在国内不可达，同步一份到 http://byaway.cc.cd/rank/
# 失败只告警，不影响 GitHub 发布（镜像不是唯一入口）。
if [ -x scripts/mirror_to_vps.sh ]; then
  bash scripts/mirror_to_vps.sh > /tmp/rank-mirror.log 2>&1 \
    && echo "mirrored $(date -u +%Y-%m-%dT%H:%M:%SZ)" \
    || echo "warn: 镜像同步失败，见 /tmp/rank-mirror.log"
fi
