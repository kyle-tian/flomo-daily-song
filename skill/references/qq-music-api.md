# QQ 音乐搜索 API 使用说明

## 公开搜索接口

QQ 音乐有一个官方网页端搜索接口，可在不申请 key 的前提下做"歌曲存在性校验 + 取播放页 URL"：

```
GET https://c.y.qq.com/soso/fcgi-bin/client_search_cp
   ?w={关键词}            # 必填，搜索词，建议拼成 "歌名 歌手"
   &n=5                  # 返回条数
   &p=1                  # 页码
   &format=json
   &cr=1
   &g_tk=5381
   &loginUin=0
   &hostUin=0
   &inCharset=utf-8
   &outCharset=utf-8
   &platform=yqq.json
```

**Header 必须**：
```
Referer: https://y.qq.com/
User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X) ...
```
缺少 Referer 会被 403。

## 响应字段（节选）

```json
{
  "code": 0,
  "data": {
    "song": {
      "list": [
        {
          "songmid": "002VgQpz2y9hY8",
          "songname": "夜空中最亮的星",
          "albumname": "世界",
          "interval": 252,
          "singer": [{"name": "逃跑计划"}]
        }
      ]
    }
  }
}
```

## 播放页 URL 拼接

```
https://y.qq.com/n/ryqq/songDetail/{songmid}
```

例：`https://y.qq.com/n/ryqq/songDetail/002VgQpz2y9hY8`

## 注意事项

1. **匹配策略**：不要要求歌名 100% 字符相等。建议：
   - LLM 给的 title 在返回结果的某条 `songname` 里出现 → 命中
   - 同时校验 `singer[0].name` 包含/被包含 LLM 给的 artist
2. **没有结果**：`data.song.list = []`，按 alt_titles 重试
3. **频控**：腾讯对该接口频控较松，但仍建议串行 + 0.3s 间隔
4. **不要存 cookie**：每次请求独立，不需要登录态
5. **合规说明**：本接口为官网公开数据，仅做"校验存在性 + 取详情页链接"用，不做下载/转码
