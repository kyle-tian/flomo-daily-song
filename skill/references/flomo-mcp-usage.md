# flomo 官方 MCP 使用要点（实测确认）

## 接入信息
- 服务端：`https://flomoapp.com/mcp`
- 协议：Streamable HTTP（MCP 2025-06-18）
- 鉴权：OAuth 2.1（PKCE + Dynamic Client Registration），scope=`mcp`
- WorkBuddy 配置位置：`~/.workbuddy/mcp.json` 中 `flomo` 条目

## 实测可用工具清单

### `mcp__flomo__memo_search` — 按时间范围/关键词/标签搜笔记
参数：
- `start_date`：YYYY-MM-DD（含当日 00:00 起）
- `end_date`：YYYY-MM-DD（含当日 23:59 止，左右闭区间）
- `keywords`（可选）：关键词
- `tag`（可选）：标签名（不带 # 前缀）
- `from`（可选）：来源类型（如 `api`、`web` 等）
- `has_tag`（可选）：true=只要有标签的；false=只要无标签的
- `limit`（可选，默认 20，最大 100）

**重要：本 skill 仅传 `start_date` + `end_date` + `limit`**，让它返回当日全部 memo。

返回：`{memos: [{id, content, created_at, updated_at, tags, from, word_count, ...}]}`

### `mcp__flomo__memo_create` — 创建笔记
参数：
- `content`（必填）：Markdown 正文，标签直接写在正文中（如 `#日签/20260525`）
- `created_at`（可选）：手动指定时间，支持 ISO 8601 / `YYYY-MM-DD HH:mm:ss`，未带时区按 +08:00
- `format`（可选）

flomo 仅支持加粗、高亮、有序/无序列表，**不支持标题/引用/代码块**。

### `mcp__flomo__memo_batch_get` — 批量取笔记全文
参数：`ids` 数组，单次最多 50 条。

### `mcp__flomo__tag_tree` / `tag_search` / `tag_rename`
管理标签的工具，本 skill 暂不需要。

### `mcp__flomo__get_format_guide` / `get_tag_guide`
写入前可调用确认规范。

## 资源（Resources）
- `flomo://memo/{id}` — 单条笔记详情
- `flomo://tag/{tag}/memos` — 指定标签下所有笔记（嵌套用斜杠）

## 实测发现的坑

### 标签解析的中文标点边界
flomo 把 `#xxx` 解析成标签时，**会一直吃字符到空白或中文标点（，。」』）]）才停**。

实证：写入 `...每天按「#音乐日记本/YYYYMMDD/日签」格式每天 00:30...` 后，flomo 实际记录的标签是：
```
音乐日记本/YYYYMMDD/日签」格式每天
```
"日签」格式每天" 被错误合并进了标签。

**本 skill 写入策略**：每条卡片只允许出现 1 个标签，且必须独占末行，末行后无任何字符。

### `created_at` 的时区
- 不传 → 按当前时间（北京）
- 传 ISO 字符串带 `+08:00` → 精确生效
- 传 `YYYY-MM-DD HH:mm:ss` → 按 +08:00 处理

### 写入限频
flomo Webhook 是每分钟 30 条。MCP 创建 memo 是否同样限频未明确，**单次写 1 条是安全的**。

## 调用顺序约定（本 skill 用）

```
1. memo_search(start_date, end_date)        # 拉昨日全部
2. 本地过滤 + 去重
3. LLM 生成 JSON
4. qq_music_search.py 校验
5. memo_create(content, created_at)         # 写回日签
```

写入失败降级到 webhook：`~/.workbuddy/secrets/flomo_webhook.txt`
