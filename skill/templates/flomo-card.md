🌙 {{YYYY_MM_DD}} 日签

{{DAILY_SUMMARY}}

📖 名人名言
"{{QUOTE_CONTENT}}"
—— {{QUOTE_AUTHOR}}{{QUOTE_SOURCE_OPT}}

🎵 今日单曲
《{{SONG_TITLE}}》— {{SONG_ARTIST}}
{{SONG_REASON}}{{SONG_URL_OPT}}

#音乐日记本/{{YYYYMMDD}}/日签

---
模板渲染规则：
- {{QUOTE_SOURCE_OPT}} = source 非空时填 "《{source}》"，否则空
- {{SONG_URL_OPT}} = song_url 存在时换行加 "👉 {song_url}"，缺失时填 "（链接缺失）"
- 标签 #音乐日记本/{{YYYYMMDD}}/日签 必须严格保持，automation 用它去重
