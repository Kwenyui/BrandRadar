# services/youtube_service.py
import os
import re
import requests
from datetime import datetime, timezone
from urllib.parse import urlparse, parse_qs

YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "BrandRadar/1.0 (+https://example.com)"})
TIMEOUT = 12

def _extract_channel_id_from_input(handle_or_url_or_id: str) -> str:
    """
    Accepts:
      - Channel ID (UCxxxx)
      - @handle
      - Channel URL (any of: /channel/UC..., /c/Name, /@handle, /user/Name)
    Returns a channelId via API search when needed.
    """
    s = handle_or_url_or_id.strip()
    if s.startswith("UC") and len(s) >= 20:
        return s

    # @handle → search channels
    if s.startswith("@"):
        return _search_channel_id(s)

    # URL forms
    if s.startswith("http"):
        p = urlparse(s)
        parts = [p for p in p.path.split("/") if p]
        if len(parts) >= 2 and parts[0].lower() == "channel" and parts[1].startswith("UC"):
            return parts[1]
        # for /c/Name, /user/Name, /@handle → search
        if parts:
            candidate = parts[-1]
            if candidate.startswith("@"):
                return _search_channel_id(candidate)
            return _search_channel_id(candidate)

    # plain name → search
    return _search_channel_id(s)

def _search_channel_id(query: str) -> str:
    url = "https://www.googleapis.com/youtube/v3/search"
    params = {
        "part": "snippet",
        "type": "channel",
        "q": query.lstrip("@"),
        "maxResults": 1,
        "key": YOUTUBE_API_KEY,
    }
    r = SESSION.get(url, params=params, timeout=TIMEOUT)
    r.raise_for_status()
    items = r.json().get("items", [])
    if not items:
        raise ValueError(f"No channel found for '{query}'.")
    return items[0]["snippet"]["channelId"]

def fetch_youtube_posts(handle_or_url_or_id: str, max_results: int = 5):
    if not YOUTUBE_API_KEY:
        raise RuntimeError("Missing YOUTUBE_API_KEY in environment.")

    channel_id = _extract_channel_id_from_input(handle_or_url_or_id)

    # recent videos
    url = "https://www.googleapis.com/youtube/v3/search"
    params = {
        "part": "snippet",
        "channelId": channel_id,
        "order": "date",
        "maxResults": max_results,
        "type": "video",
        "key": YOUTUBE_API_KEY,
    }
    r = SESSION.get(url, params=params, timeout=TIMEOUT)
    r.raise_for_status()
    items = r.json().get("items", [])

    posts = []
    for it in items:
        sn = it["snippet"]
        published = sn["publishedAt"]
        posts.append({
            "id": it["id"]["videoId"],
            "content": f"{sn.get('title','')}\n\n{sn.get('description','')}",
            "timestamp": published,
            "url": f"https://www.youtube.com/watch?v={it['id']['videoId']}",
            "author": sn.get("channelTitle", ""),
            "platform": "YouTube",
        })
    return posts
