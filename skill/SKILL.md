---
name: flomo-daily-signature
description: 通过 flomo 官方 MCP 按时间范围读取昨日（北京时间）所有 memo（不依赖固定标签），调用 LLM 生成单日总结 + 名人名言日签 + 配歌（QQ 音乐搜索 API 校验存在性后附带播放链接），将结果以纯文本卡片通过 flomo MCP `memo_create` 写回 flomo（标签 `#音乐日签/YYYYMMDD`）。适用于每天凌晨 00:30 由 WorkBuddy automation 自动触发，把零散的日记沉淀成可回顾的"日签卡片"。当用户提到"生成日签 / 跑日记本 / 跑昨天的总结 / flomo 日记沉淀 / 音乐日签"时使用。
description_zh: 生成 flomo 日签
description_en: Generate flomo daily signature
disable: false
agent_created: true
---

# flomo-daily-signature

## When to use

满足以下任一条件即触发本 skill：
- WorkBuddy automation 在每天 00:30 自动调起，目标是"为昨日生成完整版日签"
- 用户主动说："跑一下今天的日签"、"补一下 X 月 X 日的日签"、"生成 flomo 日签"、"先来一份阶段性日签"
- 用户要求基于昨日（或今日截止当下）flomo 全部 memo 做总结（不限标签）
- 需要补跑历史某一天（用户明确指定日期）

**两种生成模式**（重要产品概念）：
- `partial`（阶段性日签）：用户在当天进行中（如凌晨/中午）触发，基于截至当下的 memo 生成。允许同一日存在多条不同模式的日签。
- `final`（完整版日签）：每天 00:30 由 automation 触发，处理"昨天"的全部 memo。如果当天用户已有 partial 日签，**不会覆盖**，而是**追加**一条 final，让用户可以对比"日间所感"和"完整复盘"。

**不要触发**：
- 用户是在咨询/讨论该 skill，而不是要求执行
- 同模式（partial 或 final）当日已生成过：除非加 `--force`，否则跳过

## Prerequisites

1. **flomo 官方 MCP 已连接**（`~/.workbuddy/mcp.json` 中存在 `flomo` 条目，且已通过 OAuth 授权）
   - 可调用工具：`mcp__flomo__memo_search`、`mcp__flomo__memo_create`、`mcp__flomo__memo_batch_get`
2. **QQ 音乐搜索能力**：通过公开接口校验歌曲存在性（见 `references/qq-music-api.md`）
3. **本地脚本可执行**：`scripts/qq_music_search.py` 可用 Python 运行（无外部依赖）
4. **去重台账**：`~/.workbuddy/cache/flomo-signature-log.json`，记录已生成日期，防重复写入

## Steps

### Step 1 — 确定目标日期
- 默认：取北京时间昨天日期。命令：`date -v-1d "+%Y-%m-%d"`
- 用户可显式指定日期，格式 `YYYY-MM-DD`
- 同时生成两个变量：`TARGET_DATE`（如 `2026-05-25`）和 `TARGET_DATE_COMPACT`（如 `20260525`）

### Step 2 — 通过 flomo MCP 拉取昨日全部 memo
调用 `mcp__flomo__memo_search`：
```json
{
  "start_date": "{TARGET_DATE}",
  "end_date": "{TARGET_DATE}",
  "limit": 100
}
```
- 不传 `tag` 参数（要"全部输入"，不限标签）
- 不传 `keywords`
- 返回结构：`{memos: [{id, content, created_at, tags, ...}]}`

**过滤规则**（重要）：
- 排除 `tags` 中包含 `音乐日签` 的 memo（避免把已有日签当原文输入）
- 排除 `tags` 中包含 `音乐日记本/系统测试` 的 memo
- 排除 `from == "api"` 且 content 包含"连通性测试"的 memo（历史调试残留）

去重：读取 `~/.workbuddy/cache/flomo-signature-log.json`。
- 如果当天已有同模式（partial 或 final）的记录，跳过（除非 `--force`）。
- 如果当天只有 partial、当前要写 final（即 automation 凌晨触发），**继续生成、不跳过**。final 写入时 content 标题用 `🌙 {YYYY-MM-DD} 日签（完整版）`，与 partial 共存。
- partial 模式可写多条（凌晨、中午各一条），但要求间隔 ≥ 6 小时，避免连续乱写。

若过滤后 memo 数量为 0：报告"无有效日记，已跳过"，不调用 LLM、不写 flomo。

### Step 3 — 把 memo 列表拼成 RAW_DIARY 文本
按 `created_at` 升序排列，每条 memo 形如：

```
[HH:MM] {content}
```

多条之间空一行。这就是 LLM 的输入文本。

### Step 4 — 调用 LLM 生成结构化结果
使用 WorkBuddy 当前会话的 LLM。Prompt 见 `templates/prompt.md`。LLM 必须严格输出 JSON：
```json
{
  "daily_summary": "80-120 字，第二人称回顾，必须基于原文证据",
  "emotion_keywords": ["3-5 个关键词"],
  "quote": {"content": "...", "author": "...", "source": "..."},
  "song": {
    "title": "...",
    "artist": "...",
    "alt_titles": ["备选 1", "备选 2"],
    "reason": "≤20 字"
  }
}
```

**关键约束**（写在 prompt 里）：
- 拒绝模糊词："或许、似乎、隐隐、淡淡的、莫名地"
- 每个判断必须能在 RAW_DIARY 找到原文片段
- 配歌优先华语 + 英语主流曲库，避免冷僻
- 候选 3 首必须风格不同
- 仅输出 JSON，不要包代码块、不要前后说明

### Step 5 — QQ 音乐搜索校验
- 运行 `scripts/qq_music_search.py {title} {artist}`，依次尝试 `title` → `alt_titles[0]` → `alt_titles[1]`
- 命中即停，把命中的真实歌名/歌手/song_url 替换回 payload
- 全部未命中：保留 LLM 原始 title/artist，song_url 留空，标"链接缺失"

### Step 6 — 拼装日签卡片（纯文本）
模板见 `templates/flomo-card.md`。形如：

```
🌙 {YYYY-MM-DD} 日签{MODE_SUFFIX}

{daily_summary}

📖 名人名言
"{quote.content}"
—— {quote.author}（{quote.source}）

🎵 今日单曲
《{song.title}》— {song.artist}
{song.reason}
👉 {song.url}

#音乐日签/{YYYYMMDD}
```

`MODE_SUFFIX` 规则：
- partial 模式 → `（阶段性）`
- final 模式 → `（完整版）`，且如果之前已有 partial 卡片，最后一行追加 `↩ 已对比上午阶段性日签` 这种自指引（让用户回看时知道是同一天的不同时段总结）

**标签命名规则**：
- 日签独立用 `音乐日签/{YYYYMMDD}` 一级标签
- partial / final 模式都用同一个标签——便于按日聚合
- 标签独占末行

### Step 7 — 通过 flomo MCP 写回
**优先用 `mcp__flomo__memo_create`**：
```json
{
  "content": "<上面的卡片纯文本>",
  "created_at": "{TARGET_DATE} 23:59:00"
}
```
- `created_at` 设成目标日的 23:59，让日签按"那一天"的最后排在该日时间线末尾，符合直觉
- MCP 返回成功 → 提取新 memo 的 id 写入去重台账

**降级路径**（MCP 调用失败时）：用 `~/.workbuddy/secrets/flomo_webhook.txt` 的 webhook POST，content 同上（webhook 不支持 created_at，会按当前时间）。webhook 也失败 → 落到 `~/.workbuddy/cache/flomo-fallback/{TARGET_DATE_COMPACT}.md`。

### Step 8 — 输出执行报告
- 处理日期 + 模式（partial / final）
- 拉到 memo 总数 / 过滤后剩余数
- LLM 生成的情绪关键词 + 配歌
- QQ 音乐校验是否命中（精确 / fuzzy / 缺失）
- flomo 写入状态（mcp / webhook / fallback）
- 是否在同日上覆盖了已存在的 partial（应当永远是"否"，因为我们追加而非覆盖）
- 任意失败明确说明在哪一步

## Pitfalls

1. **时区**：flomo MCP 返回的 created_at 已带 `+08:00`，但本 skill 用的"昨日"日期必须按北京时区算，不要用 UTC `date` 算偏一天
2. **memo_search 默认是关键词搜索**：本 skill 不传 `keywords`、不传 `tag`，纯用 `start_date/end_date` 区间——经实测可拿到当日全部 memo
3. **去重**：必须先查 log.json，**不要靠"重复写入 flomo 不会出错"** 兜底——会污染日记本
4. **LLM 幻觉配歌**：不要直接信任 LLM，**强制走 QQ 音乐校验**，连续找不到就标"链接缺失"
5. **flomo 标签解析陷阱（实测确认存在）**：flomo 解析 `#xxx` 时会一直吃字符直到遇到空白或中文标点（`，。」』）]`）。
   - ❌ 反例：`...每天按 #音乐日签/YYYYMMDD 格式写入...` → 整段被合并为标签 `音乐日签/YYYYMMDD格式写入`
   - ✅ 正例：示例标签必须用反引号或不写 `#` 前缀
   - **本 skill 写入 flomo 的卡片里，只允许出现 1 个标签，且必须放在末尾、独占一行**
6. **Markdown 渲染**：flomo 仅支持加粗、高亮、有序/无序列表（见 `mcp__flomo__get_format_guide`）。**不支持标题/引用/代码块**。卡片用纯文本 + emoji，避免 `# `、`> ` 等会被忽略的语法
7. **空日处理**：过滤后 memo 数 = 0 时，**不要硬编日签**，直接报告跳过
8. **automation 上下文**：被 automation 触发时无交互终端，全部参数走配置文件 / MCP 资源，不要弹任何输入提示
9. **MCP 不可用时的降级**：MCP 调用失败要走 webhook fallback，不要直接报错退出（用户体验）

## Verification

执行结束后必须确认：
- [ ] flomo 上目标日确实多了一条带 `#音乐日签/{YYYYMMDD}` 标签的 memo
- [ ] 卡片包含：日总结、名人名言、歌曲、播放链接（或"链接缺失"）
- [ ] 没有重复写入（同一日期只允许一条日签 memo）
- [ ] 去重台账已更新
- [ ] 若 webhook fallback 触发，本地 fallback 文件存在

## References & assets

- `@references/qq-music-api.md` — QQ 音乐搜索接口说明
- `@references/flomo-mcp-usage.md` — flomo MCP 调用要点（已确认 MCP 工具集）
- `@references/automation-setup.md` — 配套的 WorkBuddy automation 创建命令
- `@templates/prompt.md` — LLM prompt 模板
- `@templates/flomo-card.md` — flomo 写回卡片模板
- `@scripts/qq_music_search.py` — QQ 音乐搜索 + 链接生成（实测命中）
- `@scripts/run_daily_signature.py` — 拼装+渲染+写入的串联入口
