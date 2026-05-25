# 架构与数据流

## 核心组件

```
┌──────────────────────────────────────────────────────────────────┐
│                  WorkBuddy / Claude Code                          │
│                                                                   │
│  ┌──────────────────┐         ┌─────────────────────────────┐    │
│  │  Automation       │ 触发    │  flomo-daily-signature      │    │
│  │  每天 0:30        │────────▶│  Skill                       │    │
│  └──────────────────┘         └─────────────┬───────────────┘    │
│                                              │                    │
│                          ┌───────────────────┼───────────────┐    │
│                          ▼                   ▼               ▼    │
│                   ┌────────────┐      ┌──────────┐    ┌──────────┐│
│                   │ flomo MCP  │      │ LLM      │    │ Local    ││
│                   │ (官方)     │      │ (会话)   │    │ Scripts  ││
│                   └─────┬──────┘      └────┬─────┘    └────┬─────┘│
│                         │                  │               │      │
└─────────────────────────┼──────────────────┼───────────────┼──────┘
                          │                  │               │
            ┌─────────────▼───┐    ┌─────────▼──────┐  ┌────▼──────┐
            │ flomoapp.com    │    │  Anthropic /   │  │ QQ Music  │
            │ /mcp (OAuth)    │    │  OpenAI /...   │  │ API       │
            └─────────────────┘    └────────────────┘  └───────────┘
```

## 一次完整执行的数据流

```
1. 计算昨日日期
   yesterday = "2026-05-25"
   yyyymmdd = "20260525"

2. 查去重台账
   ~/.workbuddy/cache/flomo-signature-log.json
   → {yyyymmdd}.{mode} 已存在 → 跳过

3. flomo MCP 拉昨日全部 memo
   memo_search(start_date=yesterday, end_date=yesterday, limit=100)
   → 返回 [{id, content, created_at, tags, ...}]

4. 本地过滤
   - 排除 tags 含 "音乐日签"（自身写入的日签）
   - 排除 tags 含 "音乐日记本/系统测试"
   - 排除 from=api 且 content 含"测试"

5. 拼接 RAW_DIARY
   按 created_at 排序
   每条形如: [HH:MM] {content}

6. LLM 生成 JSON
   prompt 见 templates/prompt.md
   → {daily_summary, emotion_keywords, quote, song}

7. QQ 音乐校验
   scripts/qq_music_search.py {song.title} {song.artist}
   → 命中: 替换为真实歌名+url
   → 失败: 走 alt_titles[0..2] 重试
   → 全失败: 标"链接缺失"

8. 渲染卡片
   templates/flomo-card.md
   → 纯文本 + emoji + 末行单标签

9. 写回 flomo
   优先 mcp__flomo__memo_create(content, created_at)
   失败降级 webhook POST
   再失败兜底本地 fallback 文件

10. 更新去重台账
    {yyyymmdd}.{mode} = {memo_id, song, song_url, ...}
```

## 关键设计决策

### 为什么按时间区间而不是固定标签？

最初版本要求用户每天写日记时打 `#音乐日记本/YYYYMMDD` 标签。这有两个问题：

1. **强制用户改习惯**：flomo 的核心价值就是"无格式记录"，强制标签违背产品哲学
2. **覆盖率不全**：用户偶尔忘打标签，那些 memo 就丢失了

切到 `memo_search(start_date, end_date)` 后：
- 用户正常写 flomo，不需要任何额外动作
- 100% 覆盖当日所有 memo
- 副作用：自身写入的日签也会被搜到 → 用本地 tags 过滤解决

### 为什么用 QQ 音乐而不是 LLM 直接给链接？

LLM 经常**编造不存在的歌**或者**给错误的播放链接**。即使是 GPT-5 这种级别的模型，给 Spotify URL 时仍然有 30%+ 错误率。

走 QQ 音乐 API 校验：
- 真实存在 → 真实播放页
- 不存在 → 显式标注「链接缺失」（不掩盖事实）
- LLM 输出 3 个候选 → 任意一个命中即可（提高鲁棒性）

### 为什么 partial / final 双模式？

凌晨自动跑的"完整版日签"基于完整的一天，质量最高，但**用户当天看不到**。如果用户白天/中午想要个回看，partial 模式可以基于"截至当下"的 memo 临时生成一份。

两种模式共存而非覆盖——同一天可能有 1 条 partial + 1 条 final，后者的标题尾部追加 `↩ 已对比当日阶段性日签` 自指引。这让用户在月度回顾时能看到"日间感受 vs 收尾总结"的对比。

### 为什么不用第三方 flomo MCP（如 chatmcp/mcp-server-flomo）？

那些第三方实现**只支持 webhook 写入，不支持读 memo**——本质上和直接调 webhook 没区别。flomo 官方 MCP（OAuth 2.1）才是唯一能"按时间读 memo"的合规通道。

## 失败模式与降级

| 失败点 | 现象 | 降级 |
|---|---|---|
| flomo MCP OAuth 过期 | 401 | 提示用户重新信任，本次跳过 |
| `memo_search` 超时 | timeout | 重试 1 次，再失败跳过 |
| LLM 输出非 JSON | json.loads 失败 | 重试 1 次，附加严格 JSON 警告 |
| QQ 音乐 API 500 | HTTP 500 | 重试 3 次，间隔 1/2/3 秒 |
| 配歌 3 个候选都没命中 | exists=false | 卡片标"链接缺失"，不阻塞 |
| `memo_create` MCP 失败 | error | 降级走 webhook |
| webhook 也失败 | error | 兜底落到 `~/.workbuddy/cache/flomo-fallback/{date}.md` |

## 安全与隐私

- **数据流**：你的 flomo memo 内容会经过 LLM 处理（短暂在云端 token 化），生成结果写回你自己的 flomo
- **OAuth token**：由 WorkBuddy / Claude Code 客户端管理，不在本仓库代码里
- **webhook URL**：存放在 `~/.workbuddy/secrets/flomo_webhook.txt`（chmod 600），不在代码里
- **本地脚本**：不发任何统计、不上报任何数据，所有网络调用仅去 flomo / LLM provider / QQ 音乐
