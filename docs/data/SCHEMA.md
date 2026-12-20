# 数据接口 schema

## checkup.json — 题材体检聚合（按题材 + 一本本书）

```
{
  "generated_at": "2026-12-19T19:41:43Z",   // UTC ISO
  "day": "2026-12-19",                      // 数据日
  "delta_days": 7,                          // delta 是「与该日前一份快照」隔了几天
  "trend_days": 7,                          // trend7_pct 是「与该日之前 trend_days 天」比
  "total_books": 372,
  "genres": [
    {
      "name": "悬疑脑洞",
      "n": 14,                    // 在榜本数
      "median_read": 699521,      // 该题材在榜书在读中位
      "median_delta_pct": -5.4,   // 中位在读的百分比变化（与命中上一份快照）
      "trend7_pct": 14.0,         // 同批书在 trend_days 天的中位变化 %
      "new_share": 0.0,           // 新书占比（<=100章）%
      "top": [                    // 该题材前 5
        {"title": "...", "read": 3666949, "delta": -440712, "chapters": 403, "board": "阅读榜"}
      ]
    }
  ],
  "books": [
    {"id": "...", "title": "...", "genres": ["悬疑脑洞","灵异"],
     "read": 3666949, "chapters": 403, "rank": 1, "board": "阅读榜",
     "delta": -440712}          // delta = read - 上一份快照的 read（隔 delta_days 天）
  ]
}
```

## 其他接口

- `data/latest.json` — 分类热度（74 分类）
- `data/api/latest.json` — 11 榜 × TOP50 精确字段，**每行带 `delta_read`**（24h 在读变化，正=涨；0=没变或没对上昨天）· 顶层带 `delta_url` / `checkup_url` / `mini_url` / `schema_url` 指路（相对路径）
- `data/api/latest.min.json` — 70KB 轻量版（id/title/read/chapters/rank/genres）
- `data/api/delta.json` — 24h 涨跌与掉榜（隔多久看 `gap_hours`）
- `data/checkup.json` — 题材体检聚合（52 题材 / 357 本）
- `data/api/history/YYYY-MM-DD.json` — 每日快照

## 数据来源

番茄小说公开榜单页（`fanqienovel.com/rank/*`），每天自动抓取一次；不含正文与账号数据。
