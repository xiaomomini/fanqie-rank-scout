# 番茄小说榜单选材工具

**写之前先看榜。** 11 个榜单每天一份快照，告诉你一个题材还有多少读者、在涨还是在跌、榜上都是谁。

[![mcpservers.org](https://img.shields.io/badge/mcpservers.org-listed-3fb950?style=flat-square)](https://mcpservers.org/servers/xiaomomini/fanqie-rank-scout)
[![Awesome MCP ZH](https://img.shields.io/badge/Awesome--MCP--ZH-listed-3fb950?style=flat-square)](https://github.com/yzfly/Awesome-MCP-ZH)

## 30 秒上手（三选一）

| 你是 | 怎么用 | 要装什么 |
|---|---|---|
| 只想看看题材还能不能写 | [**题材体检**](https://xiaomomini.github.io/fanqie-rank-scout/checkup.html)（[国内镜像](http://xiaomo-mini.cc.cd/rank/checkup.html)）：输入书名或选题材，10 秒出结论 | 不用装，打开就用 |
| 想看完整榜单数据 | [**每日榜单页**](https://xiaomomini.github.io/fanqie-rank-scout/)：11 榜 × TOP50 + 74 个分类中位数 | 不用装 |
| 想让 AI 帮你查 | `npx skills add xiaomomini/fanqie-rank-scout` | 一条命令 |

国内访问 `github.io` 不通时，用镜像 **http://xiaomo-mini.cc.cd/rank/**（体检页 `http://xiaomo-mini.cc.cd/rank/checkup.html`）—— 同一份数据，VPS 主机。

**DSH（DeepSeek Harness）用户**：把本仓库 `.dsh/skills/fanqie-rank-scan/` 整个目录复制到 `~/.dsh/skills/` 即可（`cp -r .dsh/skills/fanqie-rank-scan ~/.dsh/skills/`）。DSH 会扫 `<project>/.dsh/skills`（rank 100）和 `~/.dsh/skills`（rank 400）、`~/.agents/skills`（rank 500），顶层 `<name>/SKILL.md` 是它的 skill 格式（frontmatter 含 `whenToUse`）；项目 root 里直接跑也会被发现。其它 agent 照旧 `npx skills add`。

**支持这个项目**：[爱发电 · 小墨实验室](https://afdian.com/a/xiaomo-lab) —— 每日题材订阅（5 元/月）。免费的东西不变：榜单、体检、数据 JSON 照旧公开。

## 它回答三个问题

1. **这个题材现在多少人在读？** —— 同题材在榜作品的中位在读
2. **在涨还是在跌？** —— 近 7 天同一批书的中位变化
3. **榜上都是谁？** —— 前 5 名、字数、章节数、在读

不用登录、不用 Cookie、不用 Playwright、不用任何第三方库，Python 3.8+ 即可。

## 网页版

- **[题材体检](https://xiaomomini.github.io/fanqie-rank-scout/checkup.html)** —— 输入书名或题材，一句话结论 + 四个数字（在榜数 / 中位在读 / 7 天趋势 / 新书占比）。附 32 秒演示视频。
- **[每日榜单](https://xiaomomini.github.io/fanqie-rank-scout/)** —— 11 个榜单各 TOP50（推荐/新书/阅读/追更/黑马/完本/巅峰/口碑/听书/短篇/精品小说）+ 74 个分类的在读中位数，每天刷新。
- **机器可读**：`/data/latest.json`（分类热度）、`/data/api/latest.json`（11 榜精确字段）、`/data/api/latest.min.json`（70KB 轻量版：id/title/read/chapters/rank/genres）、`/data/api/delta.json`（24h 涨跌与掉榜）、`/data/checkup.json`（题材体检聚合）。

数据每天 12:15 左右更新一版；页面顶部显示的是真实抓取时间，不是写死的日期。

## 装成 Agent Skill

Installs into Claude Code / Codex / Cursor / Copilot 等 20 个客户端：

```bash
npx skills add xiaomomini/fanqie-rank-scout
```

装好后直接说：「扫一下番茄男频新书榜，哪个分类还有读者」。

## 当 MCP Server 用

```bash
uvx --from git+https://github.com/xiaomomini/fanqie-rank-scout fanqie-rank-mcp
```

写进客户端配置（Claude Desktop `claude_desktop_config.json`、Cursor `mcp.json`、Cline MCP Servers）：

```json
{
  "mcpServers": {
    "fanqie-rank": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/xiaomomini/fanqie-rank-scout", "fanqie-rank-mcp"]
    }
  }
}
```

三个工具：

| 工具 | 参数 | 作用 |
|---|---|---|
| `rank_list` | `board`, `category`, `limit`, `resolve` | 某分类前 10 名：书名/作者/在读/字数/在读密度 |
| `list_categories` | `board` | 该板块全部可查分类 |
| `scan_categories` | `board`, `top` | 扫全部分类，按前 10 在读中位数排序 |

## 命令行

```bash
python3 fanqie_rank_scout.py                     # 男频新书榜 · 都市脑洞
python3 fanqie_rank_scout.py -b male-read -c 悬疑脑洞
python3 fanqie_rank_scout.py -b male-new --scan  # 扫全部分类，按热度排序
python3 fanqie_rank_scout.py -c 都市脑洞 --csv 都市脑洞.csv
```

参数：

```
-b/--board      male-read / male-new / female-read / female-new（默认 male-new）
-c/--category   分类名，如 都市脑洞（--list 查全部）
-n/--limit      输出条数
--scan          扫该板块全部分类，按前 10 在读中位数排序
--no-resolve    不访问详情页（更快，书名/作者会有 □）
--csv / --json  导出
--list          列出所有榜单与分类
```

## 数据口径（重要，别误读）

网页版里带精确整数的列来自番茄公开榜单接口，在中国境内出口、作者自有登录态下每天采集一次。
采集端使用一套本地签名组件（签名核心为第三方 GPL-3.0 代码），**不在本仓库、不分发、不复现算法**，只负责取数。

- **14 天收藏率** = 14 天新增书架 ÷ 14 天在读（分子分母同窗口）
- **累计读过** = `reader_uv_sum_daily`，是逐日 UV 相加的**人次**，不是人数
- **30 天日均** = `read_dcnt_30d ÷ 30`；榜单条目不带该字段，构建时按书补，覆盖率写在页面上
- **近期强度** = (14 天在读 ÷ 14) ÷ 30 天日均；全站中位约 1.2 不是 1.0，只用同日横向比较
- **24h 增量**只在有第二份快照后出现；页面标真实间隔（如「相隔 24.1 小时」），同一天多次重建只保留第一份做基线
- **掉榜表**：昨天在榜、今天不在任何榜的书；各榜返回条数不固定（30–50），掉榜也可能是该榜少给了条数

数值是平台原始字段，脚本只做窗口换算，不做人工修饰；字段口径逐条可核对。

## 输出列

| 列 | 含义 |
|---|---|
| 排名 | 榜单页原始名次 |
| 书名 / 作者 | 从书籍详情页反查（榜单页有字体混淆） |
| 在读 | 平台展示值，如 `60.5万` |
| 字数(万) | 详情页字数 |
| 在读/字数 | **同分类横向比较用这个**：>1 说明读者密度高于榜单中位 |
| 状态 | 连载中 / 已完结 |

## 两个实现细节（踩过的坑）

1. **榜单页有字体混淆**：书名/简介里的部分汉字被替换成 Unicode 私有区字符（`U+E000–U+F8FF`），页面用自定义 woff 字体画出来。工具默认从 `/page/<book_id>` 详情页反查真实书名（也顺带拿作者和字数）；`--no-resolve` 可跳过这 10 次请求，但书名会显示成 `□□防御□□□限`。
2. **榜单每天更新**，只收 1000 在读以上、已签约未下架的作品；阅读榜要求 30 万字以上，新书榜 30 万字以下且未断更；页面只渲染前 10 名。

## 合规

只请求公开页面（`/rank/*`、`/page/*`），每本书一次请求，默认串行/4 线程，不高频抓取，不涉及账号数据。
数据版权归番茄小说所有，本工具仅用于选题分析与学习。

## License

MIT
