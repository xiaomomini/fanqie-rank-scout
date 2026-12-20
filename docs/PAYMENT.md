# 收款开关（9.9 元/月订阅）—— 一步启用

## 现状
- 页面已写：**内测免费，正式版 9.9 元/月**（`scripts/build_site.py` 的 pay-soon 分支）
- 收款码门是现成的：`docs/assets/pay.png` **存在** → build_site 自动显示「9.9 元/月 + 扫码付款」
- 现在 pay.png **不存在** → 页面显示「内测免费」

## 启用（只有这件事要人做：把收款码图放到这份路径）
```
cp <你的收款码.png>  docs/assets/pay.png
bash scripts/publish_site.sh      # 建站
bash scripts/mirror_to_vps.sh     # 镜像到 http://47.254.78.206/rank/
```
然后页面自动变成「9.9 元 / 月 · 扫码付款，备注写题材+邮箱，24 小时内开通」。

## 价格与交付（页面已写）
- 9.9 元/月
- 每天一封邮件：你选的题材里正在涨、14天加架率高、你还没推过的 3 本书，各带一句角度
- 退订：回邮件即可

## 收款后怎么开通（人工）
1. 收到转账备注（题材+邮箱）
2. 在 `~/.hermes/state/fanqie-subscribers.json` 加一条（同现有样例格式）
3. 每日 `fanqie-digest.sh` 会按订阅跑

## 什么时候启用
tasks.md 里有前置条件：「等有人主动问价」或「3 人各写完 3 章」。
到那时放 pay.png 一步即可，不用改代码。
