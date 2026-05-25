#!/usr/bin/env python3
"""
flomo-daily-signature 入口脚本（部分能力）

本脚本封装了"非 LLM"的部分：
- 计算昨日日期
- 校验是否已写过
- 调 QQ 音乐校验
- 渲染 Markdown 卡片
- POST 到 flomo Webhook

LLM 调用部分由执行 skill 的 agent 现场完成，agent 把生成好的 JSON
通过 stdin 喂给本脚本（或用 --json 参数传文件路径）。

Usage:
    cat result.json | python run_daily_signature.py --date 20260524 [--force]
    python run_daily_signature.py --date 20260524 --json /tmp/result.json [--force]

Env / Files:
    ~/.workbuddy/secrets/flomo_webhook.txt   flomo webhook URL（必填）
    ~/.workbuddy/cache/flomo-fallback/       写入失败时的本地兜底
    ~/.workbuddy/cache/flomo-signature-log.json  已生成日期的去重台账
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone


HOME = pathlib.Path.home()
SECRETS = HOME / ".workbuddy" / "secrets" / "flomo_webhook.txt"
CACHE_DIR = HOME / ".workbuddy" / "cache"
FALLBACK_DIR = CACHE_DIR / "flomo-fallback"
LOG_FILE = CACHE_DIR / "flomo-signature-log.json"
SCRIPT_DIR = pathlib.Path(__file__).resolve().parent


def yesterday_yyyymmdd() -> str:
    tz = timezone(timedelta(hours=8))
    return (datetime.now(tz) - timedelta(days=1)).strftime("%Y%m%d")


def load_log() -> dict:
    if LOG_FILE.exists():
        return json.loads(LOG_FILE.read_text("utf-8"))
    return {}


def save_log(log: dict):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    LOG_FILE.write_text(json.dumps(log, ensure_ascii=False, indent=2), "utf-8")


def already_done(date: str) -> bool:
    return load_log().get(date, {}).get("status") == "ok"


def mark_done(date: str, info: dict):
    log = load_log()
    log[date] = {"status": "ok", **info}
    save_log(log)


def query_qq_music(title: str, artist: str) -> dict:
    try:
        out = subprocess.check_output(
            [sys.executable, str(SCRIPT_DIR / "qq_music_search.py"), title, artist],
            timeout=15,
        )
        return json.loads(out.decode("utf-8"))
    except Exception as e:
        return {"exists": False, "error": str(e)}


def render_card(date: str, payload: dict, song_url: str) -> str:
    yyyy_mm_dd = f"{date[:4]}-{date[4:6]}-{date[6:8]}"
    summary = payload["daily_summary"].strip()
    quote = payload["quote"]
    song = payload["song"]

    quote_source_part = f"《{quote['source']}》" if quote.get("source") else ""
    song_url_part = f"\n👉 {song_url}" if song_url else "\n（链接缺失）"

    return (
        f"🌙 {yyyy_mm_dd} 日签\n\n"
        f"{summary}\n\n"
        f"📖 名人名言\n"
        f"\"{quote['content']}\"\n"
        f"—— {quote['author']}{quote_source_part}\n\n"
        f"🎵 今日单曲\n"
        f"《{song['title']}》— {song['artist']}\n"
        f"{song['reason']}"
        f"{song_url_part}\n\n"
        f"#音乐日记本/{date}/日签"
    )


def post_to_flomo(content: str) -> tuple[bool, str]:
    if not SECRETS.exists():
        return False, f"webhook 配置缺失：{SECRETS}"
    url = SECRETS.read_text("utf-8").strip()
    body = json.dumps({"content": content}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("code") == 0:
                return True, "ok"
            return False, f"flomo code={data.get('code')} msg={data.get('message')}"
    except Exception as e:
        return False, str(e)


def fallback_write(date: str, content: str):
    FALLBACK_DIR.mkdir(parents=True, exist_ok=True)
    (FALLBACK_DIR / f"{date}.md").write_text(content, "utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=yesterday_yyyymmdd())
    parser.add_argument("--json", help="LLM 输出的 JSON 文件路径；不传则从 stdin 读")
    parser.add_argument("--force", action="store_true", help="忽略去重，强制写入")
    args = parser.parse_args()

    date = args.date
    if not args.force and already_done(date):
        print(json.dumps({"skipped": True, "reason": "already_done", "date": date}))
        return

    raw = (
        pathlib.Path(args.json).read_text("utf-8")
        if args.json
        else sys.stdin.read()
    )
    if not raw.strip():
        print(json.dumps({"error": "empty LLM payload"}))
        sys.exit(2)

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as e:
        print(json.dumps({"error": f"json parse failed: {e}"}))
        sys.exit(2)

    # 校验 / 找歌
    song = payload.get("song", {})
    candidates = [song.get("title", "")] + song.get("alt_titles", [])
    artist = song.get("artist", "")
    matched = None
    for cand in [c for c in candidates if c]:
        result = query_qq_music(cand, artist)
        if result.get("exists"):
            matched = result
            payload["song"]["title"] = result["songname"]
            payload["song"]["artist"] = result["singer"] or artist
            break

    song_url = matched.get("song_url", "") if matched else ""
    card = render_card(date, payload, song_url)

    ok, msg = post_to_flomo(card)
    if ok:
        mark_done(date, {"song": payload["song"]["title"], "url": song_url})
        print(
            json.dumps(
                {
                    "ok": True,
                    "date": date,
                    "song": payload["song"]["title"],
                    "song_url": song_url,
                    "card": card,
                },
                ensure_ascii=False,
            )
        )
    else:
        fallback_write(date, card)
        print(
            json.dumps(
                {
                    "ok": False,
                    "date": date,
                    "error": msg,
                    "fallback_path": str(FALLBACK_DIR / f"{date}.md"),
                },
                ensure_ascii=False,
            )
        )
        sys.exit(3)


if __name__ == "__main__":
    main()
