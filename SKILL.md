---
name: fanqie-rank-scan
description: |
  当用户要「扫榜 / 选材 / 查番茄小说榜单 / 判断某个题材还有没有读者 / 新书榜值不值得写 / 这本书是真火还是被推的」时使用。
  读番茄小说公开榜单（男频 · 女频 × 新书 · 阅读），给出分类在读中位数、在读密度，
  以及每日快照里的 14 天收藏率与 24 小时在读增量——这几列在榜单页上看不到。
metadata:
  trigger: 番茄小说扫榜、选材、榜单、题材热度、新书榜、在读人数
---

# 番茄榜单：扫榜与选材

先看数据，再决定写什么。本 skill 自带零依赖 Python 脚本（只用标准库、匿名、不登录、不需要浏览器）。

## 三条入口（成本从低到高）

1. **每日快照 JSON（最快，带榜单页没有的列）**
   `https://xiaomomini.github.io/fanqie-rank-scout/data/api/latest.json`
   10 个榜单 × TOP50；每本有 `read_count_14d` / `reader_uv_sum_daily` / `add_shelf_count_14d` / `shelf_cnt` / `score` / `serial_status`，以及 74 个分类的在读中位数。
   `data/api/delta.json` 给 `gap_hours` + `up` / `down` / `dropped`（有两份快照后才有）。
   国内打不开 `github.io` 时用镜像 `http://byaway.cc.cd/rank/data/api/latest.json`。
2. **CLI 扫分类（要看某分类当下的完整前 10）**
   ```bash
   python3 fanqie_rank_scout.py -b male-new --scan          # 全分类按在读中位数排序
   python3 fanqie_rank_scout.py -b female-new -c 古言脑洞    # 单分类前 10
   python3 fanqie_rank_scout.py -c 都市脑洞 --json           # 结构化 / --csv 出表
   ```
   `-b`：`male-new`（默认）/ `male-read` / `female-new` / `female-read`。
3. **MCP**（客户端已配 MCP 时）：`uvx --from git+https://github.com/xiaomomini/fanqie-rank-scout fanqie-rank-mcp`
   三个工具：`rank_list` / `list_categories` / `scan_categories`。

## 判读规则（比排名本身重要）

- **收藏率 = 14 天新增书架 ÷ 14 天在读**（同窗口相除，不准跨窗口）。同一个榜上 #1 可能只有 0.2%，而阅读榜 #1 有 7.3%——差 30 倍，光看「xx 万人在读」看不出来。
- **在读密度 = 在读数 ÷ 万字**：只在同分类内横向比，>1 表示读者密度高于榜中位。
- **新书榜中位 ÷ 阅读榜中位**：<0.6 说明该分类是老书吃流量、新书难起量；≈1 才是新书能打的赛道。
- **掉榜表**（`delta.json` 的 `dropped`）比涨跌榜更能看出退潮，但各榜返回条数不固定（30–50），掉榜也可能是该榜这次少给了条数，别当唯一证据。

## 坑

- 榜单页 SSR 里的 `book_list` 恒为空，必须走 `/api/rank/category/list`；`category_id` 不能用 1/0，要按分类映射取（脚本已内置）。
- 榜单页书名做了字体混淆，书名/作者从详情页反查（脚本已处理）。
- 平台每天 15:00 前更新数据；同一天多次抓取只保留当天第一份快照，否则「日增」会变成几小时的增量却被当成一天。

数据页（含掉榜表与日增）：<https://xiaomomini.github.io/fanqie-rank-scout/>
