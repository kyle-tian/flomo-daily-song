# flomo-daily-signature

> 把每一天的 flomo 碎片，沉淀成一张可回顾的「日签卡片」——LLM 写一段总结、配一句名人名言、推一首 QQ 音乐能播放的歌。

这是一个 **WorkBuddy / Claude Code Skill**，每天凌晨自动读取你昨日 flomo 中的所有 memo（不依赖固定标签），调用 LLM 生成结构化的日签 JSON（总结 + 情绪关键词 + 名言 + 配歌），用 QQ 音乐桌面端搜索 API 校验歌曲存在性后，把卡片写回 flomo。

```
┌──────────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│ flomo 昨日   │───▶│  LLM 提炼    │───▶│ QQ 音乐校验  │───▶│ 写回 flomo   │
│  全部 memo   │    │  + 配歌      │    │  + 链接生成  │    │  日签卡片    │
└──────────────┘    └──────────────┘    └──────────────┘    └──────────────┘
        ▲                                                          │
        └──────────────────  WorkBuddy automation 每天 00:30 ──────┘
```

## 它解决什么问题

很多人把 flomo 当作「想到就记一句」的草稿池，但记完很少回看。本 skill 提供一个**轻量的、真实有反馈感的回顾机制**：

- 不依赖你给 memo 打任何固定标签——按时间区间拉昨日**全部** memo
- 不靠 LLM 凭空煽情——总结必须基于原文证据，禁用「或许、似乎、隐隐」这类模糊词
- 不靠 LLM 编造歌曲——所有推荐曲目过 QQ 音乐 API 校验，找不到就标「链接缺失」而不是硬塞
- 同一天支持「阶段性日签」+「完整版日签」双模式，凌晨/深夜可以分别生成

## 你需要什么

| 项 | 要求 |
|---|---|
| **flomo 账号** | 必须能用 [flomo 官方 MCP](https://help.flomoapp.com/advance/mcp)（flomo Max 会员） |
| **flomo Webhook** | 可选，作为 MCP 写入失败时的降级通道（见 [flomo API 文档](https://help.flomoapp.com/advance/api.html)） |
| **运行时** | macOS / Linux + Python 3.9+（脚本仅依赖 stdlib，无第三方包） |
| **执行容器** | 任意支持 OAuth MCP + 自定义 skill 的 AI 工具，本仓库已经验证过的：[WorkBuddy](https://workbuddy.codebuddy.cn) / Claude Code |

> **如果你没有 Max 会员**，flomo 不开放读 memo 的能力，本 skill 跑不起来。本仓库的 `docs/why-max-only.md` 解释了为什么。

## 快速安装

### 1. clone 并把 skill 复制到 WorkBuddy 用户目录

```bash
git clone https://github.com/kyle-tian/flomo-daily-song.git
cd flomo-daily-song

# 安装到 WorkBuddy 个人 skills 目录
cp -r skill ~/.workbuddy/skills/flomo-daily-song
```

如果你用 Claude Code，对应路径是 `~/.claude/skills/flomo-daily-song`。

### 2. 把 skill 注册到 agent-created-skills.json

```bash
# 如果 agent-created-skills.json 不存在
cat > ~/.workbuddy/skills/agent-created-skills.json <<'EOF'
{
  "skills": [
    {
      "name": "flomo-daily-song",
      "createdAt": "2026-05-26T00:00:00Z",
      "skillDir": "flomo-daily-song"
    }
  ]
}
EOF
```

### 3. 配置 flomo MCP

在 `~/.workbuddy/mcp.json` 添加：

```json
{
  "mcpServers": {
    "flomo": {
      "type": "streamableHttp",
      "url": "https://flomoapp.com/mcp",
      "timeout": 60000
    }
  }
}
```

打开 WorkBuddy 客户端 → 自定义 MCP → 信任 `flomo` → 浏览器弹出 OAuth → 用 flomo Max 账号登录 → 完成。

### 4.（可选）配置 webhook 兜底

```bash
mkdir -p ~/.workbuddy/secrets
echo "https://flomoapp.com/iwh/XXXXX/YYYYY/" > ~/.workbuddy/secrets/flomo_webhook.txt
chmod 600 ~/.workbuddy/secrets/flomo_webhook.txt
```

webhook URL 在 flomo 设置 → API 里复制。

### 5. 创建定时任务

在 WorkBuddy 里新建 automation：

| 字段 | 值 |
|---|---|
| 名称 | flomo 日签 |
| 类型 | 周期 (recurring) |
| RRULE | `FREQ=DAILY;BYHOUR=0;BYMINUTE=30;BYSECOND=0` |
| Prompt | 见 `skill/references/automation-setup.md` |
| cwds | 你的 WorkBuddy 工作区路径 |

## 用法

### 自动执行（最常见）

每晚 0:30，automation 触发 → skill 自动跑 → 第二天早上你打开 flomo，看到一条 `#音乐日签/YYYYMMDD` 标签的卡片，长这样：

```
🌙 2026-05-26 日签（完整版）

你写下两件事：要"认真学习AI知识"，以及"工作好忙，每天加班到很晚"。
这不是抱怨，是把"继续耗在这里的窗口正在关闭"这个判断说出口了。
两条之间是因果——厌工是触发，对外看是回应。

📖 名人名言
"你的时间有限，不要为别人而活。"
—— Steve Jobs（斯坦福 2005 毕业演讲）

🎵 今日单曲
《Should I Stay Or Should I Go》— The Clash
紧扣你今夜"走还是留"的内心问句
👉 https://y.qq.com/n/ryqq/songDetail/002y3Gko1jvMRb

#音乐日签/20260526
```

### 手动触发

任何时候在 WorkBuddy 里跟 AI 说：

> 跑一下今天的日签

或者补跑历史：

> 帮我补一下 5 月 24 日的日签

### 阶段性 vs 完整版

| 模式 | 触发方式 | 标题后缀 | 何时用 |
|---|---|---|---|
| `partial`（阶段性） | 你白天/凌晨主动说"先来一份阶段性日签" | （阶段性） | 当天进行中，想要一个早期感受 |
| `final`（完整版） | automation 每晚 0:30 自动触发 | （完整版） | 全天结束后回看 |

两种模式可以共存——同一天会有两条独立日签 memo。完整版会在末尾追加 `↩ 已对比当日阶段性日签`，方便对照。

## 项目结构

```
flomo-daily-signature/
├── README.md                       ← 你正在看
├── LICENSE                         ← MIT
├── .gitignore
├── docs/
│   ├── architecture.md             ← 整体架构图与设计决策
│   ├── why-max-only.md             ← 为什么必须 Max 会员
│   └── prompt-engineering.md       ← LLM prompt 的硬约束设计思路
├── examples/
│   └── sample-output.md            ← 真实生成的日签样例
└── skill/
    ├── SKILL.md                    ← skill 定义（核心）
    ├── references/
    │   ├── flomo-mcp-usage.md      ← flomo MCP 工具清单（实测确认）
    │   ├── qq-music-api.md         ← QQ 音乐 API 接口说明
    │   └── automation-setup.md     ← automation 配置示例
    ├── templates/
    │   ├── prompt.md               ← LLM 生成 JSON 的 prompt 模板
    │   └── flomo-card.md           ← 写回 flomo 的卡片模板
    └── scripts/
        ├── qq_music_search.py      ← QQ 音乐搜索脚本（无第三方依赖）
        └── run_daily_signature.py  ← 渲染 + 写入入口
```

## 设计哲学

这个项目试图回答一个产品问题：

> **AI 怎样从用户笔记里提炼出有反馈感的内容，而不滑向「正确但廉价」的鸡汤？**

我们的回答是三条硬约束：

1. **有据**：LLM 总结里每个判断必须能在原文找到证据片段。禁用「或许 / 似乎 / 隐隐」这类模糊词。
2. **可验证**：配歌不能 LLM 说有就有，必须真实可在 QQ 音乐播放。找不到就坦白「链接缺失」。
3. **不抢戏**：日签卡片是回顾，不是创作。它的价值在于"映照原文"，不在于"写得漂亮"。

详见 `docs/prompt-engineering.md`。

## 路线图

- [ ] 配歌支持 Spotify / Apple Music 国际曲库
- [ ] 支持「周签 / 月签」聚合视图
- [ ] 把生成结果同步到 Apple Notes / Obsidian
- [ ] 多语言 prompt（英文 / 日文）
- [ ] 配歌按用户播放历史做个性化

欢迎 PR。

## 致谢

- [flomo](https://flomoapp.com) 的 MCP 设计是国内笔记产品里最优雅的——OAuth 2.1 + Streamable HTTP，标准而克制。
- [WorkBuddy](https://workbuddy.codebuddy.cn) / Claude Code 提供了 skill 这个抽象，让本项目可以以 200 行代码 + 几份 markdown 落地。
- prompt 中"潜意识观察者"这个角色定位灵感来自 flomo 自身的产品哲学："Memo more, Note less"。

## License

[MIT](./LICENSE)

---

**注**：本项目仅供个人使用。flomo MCP 的访问遵循 flomo 服务条款；QQ 音乐 API 仅用于歌曲存在性校验和取播放页 URL，不做下载/转码。
