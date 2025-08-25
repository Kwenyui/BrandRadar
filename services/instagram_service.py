# services/instagram_service.py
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
    r = SESSION.get(proxied, timeout=TIMEOUT)
    r.raise_for_status()
    return r.text

def _parse_relative(text: str):
    # e.g., "3h", "1 day", "2 d", "45m"
    now = datetime.now(timezone.utc)
    m = re.search(r'(\d+)\s*(m|min|minute|minutes|h|hour|hours|d|day|days|w|week|weeks)\b', text, re.I)
    if not m:
        return None
    n = int(m.group(1))
    unit = m.group(2).lower()[0]
    if unit == 'm':
        dt = now - timedelta(minutes=n)
    elif unit == 'h':
        dt = now - timedelta(hours=n)
    elif unit == 'd':
        dt = now - timedelta(days=n)
    elif unit == 'w':
        dt = now - timedelta(weeks=n)
    else:
        return None
    return dt

def fetch_instagram_posts_public(username: str, max_count: int = 5, within_hours: int = 48):
    """
    Pulls public posts by username via text proxy of profile page.
    Example: https://www.instagram.com/nike/
    """
    uname = username.strip().lstrip("@")
    url = f"https://www.instagram.com/{uname}/"
    txt = _fetch_text_page(url)
    chunks = re.split(r'\n\n+', txt)

    posts = []
    cutoff = datetime.now(timezone.utc) - timedelta(hours=within_hours)

    for c in chunks:
        when = _parse_relative(c)
        if not when or when < cutoff:
            continue

        # crude caption extraction: search for lines near 'likes'/'views' markers
        # fallback to the chunk itself
        content = " ".join(c.strip().split())
        if not content:
            continue

        posts.append({
            "id": hash(content) & 0xffffffff,
            "content": content[:1000],
            "timestamp": when.isoformat(),
            "url": url,
            "author": uname,
            "platform": "Instagram",
        })
        if len(posts) >= max_count:
            break

    return posts
