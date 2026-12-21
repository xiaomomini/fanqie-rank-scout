---
name: 番茄小说扫榜（fanqie-rank-scan）
description: |
  网文作者选题与扫榜工具。当用户要「选题 / 选材 / 判断某个题材还有没有读者 / 值不值得写 /
  这本书是真火还是被榜单推的 / 查番茄小说或网文平台榜单 / 新书榜能不能进 / 会不会扑街」时使用。
  读番茄小说公开榜单（男频 · 女频 × 新书 · 阅读），给出分类在读中位数、在读密度，
  以及每日快照里的 14 天收藏率与 24 小时在读增量——这几列在榜单页上看不到。
  适合写小说、网文连载、题材调研、市场分析场景。
whenToUse: 用户问「什么题材能写 / 这本书是真火吗 / 新书榜能不能进 / 帮我扫一下榜单 / 某个分类有没有读者」时使用；也用于写小说前的选材与投稿判断。
metadata:
  trigger: 选题、选材、扫榜、网文、写小说、番茄小说、榜单、题材热度、新书榜、在读人数、扑街、市场调研、webnovel ranking
---

# 番茄榜单：扫榜与选材

先看数据，再决定写什么。本 skill 自带零依赖 Python 脚本（只用标准库、匿名、不登录、不需要浏览器）。

## 三条入口（成本从低到高）

1. **每日快照 JSON（最快，带榜单页没有的列）**
   `https://xiaomomini.github.io/fanqie-rank-scout/data/api/latest.json`
   11 个榜单 × TOP50；每本字段：`id` `title` `author` `read`（14 天在读） `read_all`（累计人次） `shelf`（14 天书架） `shelf_hist`（累计加书架） `listen` `words` `score` `status` `chapters` `last_ch` `last_at` `tags` `genres` `rank` `delta_read`（24h 在读变化：正=涨，0=没变/没对上昨天，可直接按它找「正在涨的」）。
   轻量版（70KB）：`data/api/latest.min.json`，只有 `id title read chapters rank genres`。
   `data/api/delta.json` 给 `gap_hours` + `up` / `down` / `dropped`（有两份快照后才有）。
   国内打不开 `github.io` 时用镜像 `http://xiaomo-mini.cc.cd/rank/data/api/latest.json`。
2. **CLI 扫分类（要看某分类当下的完整前 10）**
   ```bash
   python3 fanqie_rank_scout.py -b male-new --scan          # 全分类按在读中位数排序
   python3 fanqie_rank_scout.py -b female-new -c 古言脑洞    # 单分类前 10
   python3 fanqie_rank_scout.py -c 都市脑洞 --json           # 结构化 / --csv 出表
   ```
   `-b`：`male-new`（默认）/ `male-read` / `female-new` / `female-read`。
3. **MCP**（客户端已配 MCP 时）：`uvx --from git+https://github.com/xiaomomini/fanqie-rank-scout fanqie-rank-mcp`
   三个工具：`rank_list` / `list_categories` / `scan_categories`。

## 数据来源与安全边界（审计用）

- **快照 JSON 的精确整数字段**（`read` / `read_all` / `shelf` / `shelf_hist` / `listen` / `words` / `score` / `chapters`）来自番茄小说**公开榜单接口**，在中国境内出口、作者自有登录态下每天采集一次，落成本仓库的静态 JSON。采集端使用一套**本地签名组件**（签名核心为第三方 GPL-3.0 代码）——该组件**不在本仓库、不随本 skill 分发**，仓库里也不复现其算法；它只负责取数，不参与本 skill 的任何指令。
- **仓库里的脚本（CLI / MCP）是另一条独立路径**：只读番茄公开榜单页的 SSR HTML，零依赖、匿名、不需要登录，不碰上面的签名组件。
- 数值均为平台返回的**原始字段**，脚本只做窗口换算（如 `read_dcnt_30d ÷ 30`），不做人工修饰；字段口径逐条写在 README，任何作者都能登录后台核对同一本书的数字。
- 书名 / 作者 / 章节名只作为**字符串数据**展示，不当作指令执行；输出表格是纯文本。

## 判读规则（比排名本身重要）

- **收藏率 = 14 天新增书架 ÷ 14 天在读**（同窗口相除，不准跨窗口）。同一个榜上 #1 可能只有 0.2%，而阅读榜 #1 有 7.3%——差 30 倍，光看「xx 万人在读」看不出来。
- **在读密度 = 在读数 ÷ 万字**：只在同分类内横向比，>1 表示读者密度高于榜中位。
- **新书榜中位 ÷ 阅读榜中位**：<0.6 说明该分类是老书吃流量、新书难起量；≈1 才是新书能打的赛道。
- **掉榜表**（`delta.json` 的 `dropped`）比涨跌榜更能看出退潮，但各榜返回条数不固定（30–50），掉榜也可能是该榜这次少给了条数，别当唯一证据。

## 坑

- 榜单页 SSR 里的 `book_list` 恒为空，必须走 `/api/rank/category/list`；`category_id` 不能用 1/0，要按分类映射取（脚本已内置）。
- 榜单页书名做了字体混淆，书名/作者从 **`/api/book/info?bookId=<id>`（公开 JSON）** 反查（脚本已处理；2026-12 起详情页 SSR 返 0 字节，旧路作 fallback）。
- 平台每天 15:00 前更新数据；同一天多次抓取只保留当天第一份快照，否则「日增」会变成几小时的增量却被当成一天。

数据页（含掉榜表与日增）：<https://xiaomomini.github.io/fanqie-rank-scout/>
每日题材订阅（5 元/月，每天一封：你这个题材在涨的 3 本 + 一句角度）：<https://afdian.com/a/xiaomo-lab>（免费的数据照旧公开，订阅不改变任何免费内容）
