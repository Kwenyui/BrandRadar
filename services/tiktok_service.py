# services/tiktok_service.py
import re
import requests
from datetime import datetime, timedelta, timezone

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 BrandRadar",
    "Accept": "text/plain",
})
TIMEOUT = 12

def _fetch_text_page(url: str) -> str:
    proxied = f"https://r.jina.ai/http://{url.replace('https://','').replace('http://','')}"
    r = SESSION.get(proxied, timeout=12)
    r.raise_for_status()
    return r.text

def _parse_relative(text: str):
    now = datetime.now(timezone.utc)
    m = re.search(r'(\d+)\s*(m|min|minute|minutes|h|hour|hours|d|day|days|w|week|weeks)\b', text, re.I)
    if not m:
        return None
    n = int(m.group(1))
    unit = m.group(2).lower()[0]
    if unit == 'm':
        return now - timedelta(minutes=n)
    if unit == 'h':
        return now - timedelta(hours=n)
    if unit == 'd':
        return now - timedelta(days=n)
    if unit == 'w':
        return now - timedelta(weeks=n)
    return None

def fetch_tiktok_posts_public(username: str, max_count: int = 5, within_hours: int = 48):
    """
    Scrapes public recent posts from a TikTok profile.
    Example: https://www.tiktok.com/@nba
    """
    uname = username.strip().lstrip("@")
    url = f"https://www.tiktok.com/@{uname}"
    txt = _fetch_text_page(url)

    # Split by lines; look for "ago" phrases like "3h ago" or "1d ago"
    lines = [l.strip() for l in txt.splitlines() if l.strip()]
    posts = []
    cutoff = datetime.now(timezone.utc) - timedelta(hours=within_hours)

    buf = []
    for line in lines:
        buf.append(line)
        if "ago" in line.lower() or re.search(r'\b\d+\s*(m|min|h|d|w)\b', line.lower()):
            when = _parse_relative(line)
            if when and when >= cutoff:
                content = " ".join(buf[-10:])  # last 10 lines around the time marker
                posts.append({
                    "id": hash(content) & 0xffffffff,
                    "content": content[:1000],
                    "timestamp": when.isoformat(),
                    "url": url,
                    "author": uname,
                    "platform": "TikTok",
                })
                if len(posts) >= max_count:
                    break
    return posts
