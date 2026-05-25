#!/usr/bin/env python3
"""
QQ 音乐歌曲搜索 + 链接生成（v2，使用 musicu.fcg 桌面版接口）

历史背景：
- v1 用 c.y.qq.com/soso/fcgi-bin/client_search_cp，2026-05 实测开始返回 HTTP 500，
  腾讯已放弃这个老 endpoint。
- v2 改用 u.y.qq.com/cgi-bin/musicu.fcg（QQ 音乐桌面/网页版的真实搜索接口），
  无需登录态、Referer: https://y.qq.com/ 即可。

Usage:
    python qq_music_search.py "夜空中最亮的星" "逃跑计划"
Output (stdout JSON):
    {"exists": true, "song_url": "...", "song_mid": "...", "songname": "...", "singer": "...", "duration": 252}
    or
    {"exists": false}
"""
import json
import sys
import time
import urllib.parse
import urllib.request


SEARCH_URL = "https://u.y.qq.com/cgi-bin/musicu.fcg"
HEADERS = {
    "Referer": "https://y.qq.com/",
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
}


def search(keyword: str, n: int = 5):
    payload = {
        "req_1": {
            "method": "DoSearchForQQMusicDesktop",
            "module": "music.search.SearchCgiService",
            "param": {
                "query": keyword,
                "num_per_page": n,
                "page_num": 1,
                "search_type": 0,
            },
        }
    }
    qs = urllib.parse.urlencode({"data": json.dumps(payload, ensure_ascii=False)})
    url = f"{SEARCH_URL}?{qs}"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fuzzy_match(a: str, b: str) -> bool:
    a, b = a.strip().lower(), b.strip().lower()
    return a in b or b in a


def find_match(items, expected_title: str, expected_artist: str):
    for it in items:
        songname = it.get("name", "") or it.get("title", "")
        singers = ", ".join(s.get("name", "") for s in it.get("singer", []))
        if fuzzy_match(expected_title, songname) and (
            not expected_artist or fuzzy_match(expected_artist, singers)
        ):
            return {
                "exists": True,
                "song_mid": it.get("mid", ""),
                "songname": songname,
                "singer": singers,
                "duration": it.get("interval", 0),
                "song_url": f"https://y.qq.com/n/ryqq/songDetail/{it.get('mid', '')}",
            }
    return None


def extract_songs(data):
    if data.get("code") != 0:
        return []
    inner = data.get("req_1", {})
    if inner.get("code") != 0:
        return []
    return inner.get("data", {}).get("body", {}).get("song", {}).get("list", []) or []


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"exists": False, "error": "missing args"}))
        sys.exit(1)

    title = sys.argv[1]
    artist = sys.argv[2] if len(sys.argv) >= 3 else ""

    keyword = f"{title} {artist}".strip()

    last_error = None
    for attempt in range(3):
        try:
            data = search(keyword)
            items = extract_songs(data)
            result = find_match(items, title, artist)
            if result:
                print(json.dumps(result, ensure_ascii=False))
                return

            # 兜底：仅用歌名再搜一次
            time.sleep(0.3)
            data = search(title)
            items = extract_songs(data)
            result = find_match(items, title, artist)
            if not result and items:
                # 没有精确匹配，但有结果，取第一条返回（让上层决定是否接受）
                first = items[0]
                singers = ", ".join(s.get("name", "") for s in first.get("singer", []))
                result = {
                    "exists": True,
                    "song_mid": first.get("mid", ""),
                    "songname": first.get("name", ""),
                    "singer": singers,
                    "duration": first.get("interval", 0),
                    "song_url": f"https://y.qq.com/n/ryqq/songDetail/{first.get('mid', '')}",
                    "fuzzy": True,
                }
            if result:
                print(json.dumps(result, ensure_ascii=False))
                return

            print(json.dumps({"exists": False}, ensure_ascii=False))
            return
        except Exception as e:
            last_error = str(e)
            time.sleep(1.0 * (attempt + 1))

    print(json.dumps({"exists": False, "error": last_error}, ensure_ascii=False))


if __name__ == "__main__":
    main()
