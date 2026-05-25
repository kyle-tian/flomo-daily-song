# 配套 WorkBuddy automation 创建说明

本 skill 设计为由 WorkBuddy automation 每天 00:30 自动调起。

## 前置准备（一次性）

### 1. 准备 flomo Webhook
- 登录 flomo Pro → 设置 → API → 复制 webhook URL
- 写入：`~/.workbuddy/secrets/flomo_webhook.txt`
  ```bash
  mkdir -p ~/.workbuddy/secrets
  echo "https://flomoapp.com/iwh/XXXXX/YYYYY/" > ~/.workbuddy/secrets/flomo_webhook.txt
  chmod 600 ~/.workbuddy/secrets/flomo_webhook.txt
  ```

### 2. 安装 flomo MCP（可选，本 skill 在脚本里走 webhook 写入；读取依赖 MCP 或公开导出，二选一即可）

### 3. 创建 automation
通过 WorkBuddy 的 automation_update 工具创建：

```
mode: create
name: flomo 音乐日记本日签
scheduleType: recurring
rrule: FREQ=DAILY;BYHOUR=0;BYMINUTE=30;BYSECOND=0
prompt: |
  请运行 flomo-daily-signature skill，为昨天生成日签。
  - 目标日期：自动取昨日（北京时间）
  - 标签：#音乐日记本/{昨日YYYYMMDD}
  - 流程：读取昨日 memo → 生成总结+名言+配歌 JSON → QQ音乐校验 → 写回 flomo
  - 如果昨日没有 memo，直接跳过并报告
  - 完成后简要报告处理结果（读到几条、配的什么歌、写入是否成功）
status: ACTIVE
```

## 触发后 agent 该做什么

1. 加载 `flomo-daily-signature` skill
2. 按 SKILL.md 的 Steps 顺序执行
3. 输出执行报告（automation 会把它存进 run 历史）

## 检查 automation 是否健康

```bash
# 查看历次执行记录
sqlite3 ~/.workbuddy/workbuddy.db "SELECT * FROM automation_runs WHERE automation_id LIKE '%flomo%' ORDER BY started_at DESC LIMIT 7;"
```

最近 7 天应该每天有一条 success 记录。
