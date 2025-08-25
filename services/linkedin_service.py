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
    """
    Use a public text proxy to read pages without login.
    (Acts like a read-only preview; avoids cookie walls.)
    """
    proxied = f"https://r.jina.ai/http://{url.replace('https://', '').replace('http://','')}"
    r = SESSION.get(proxied, timeout=TIMEOUT)
    r.raise_for_status()
    return r.text

def _parse_relative_age_to_datetime(text: str):
    """
    Converts LinkedIn-like relative times (e.g., '5h', '1 d', '2 days', '• 3h •')
    into a UTC datetime. Returns None if can't parse.
    """
    now = datetime.now(timezone.utc)
    m = re.search(r'(\d+)\s*(h|hour|hours|m|minute|minutes|d|day|days|w|week|weeks)\b', text, re.I)
    if not m:
        return None
    n = int(m.group(1))
    unit = m.group(2).lower()[0]
    delta = None
    if unit == 'm':
        delta = timedelta(minutes=n)
    elif unit == 'h':
        delta = timedelta(hours=n)
    elif unit == 'd':
        delta = timedelta(days=n)
    elif unit == 'w':
        delta = timedelta(weeks=n)
    else:
        return None
    return now - delta

def fetch_linkedin_posts_public(company_handle_or_name: str, max_count: int = 5, within_hours: int = 48):
    """
    Scrapes recent public posts from a LinkedIn company page by handle or name.
    Example handle: 'microsoft' -> https://www.linkedin.com/company/microsoft/posts/
    """
    handle = company_handle_or_name.strip().lower().replace(" ", "-")
    url = f"https://www.linkedin.com/company/{handle}/posts/"
    txt = _fetch_text_page(url)

    # Split into chunks by 'Reactions' or 'Comments' markers commonly found in text view
    raw_posts = re.split(r'\n\n+', txt)
    posts = []
    cutoff = datetime.now(timezone.utc) - timedelta(hours=within_hours)

    for block in raw_posts:
        # Heuristics: find a relative time and extract surrounding text as 'content'
        when = _parse_relative_age_to_datetime(block)
        if not when or when < cutoff:
            continue

        # First 400 chars around the time indicator
        content = " ".join(block.strip().split())
        if not content:
            continue

        posts.append({
            "id": hash(content) & 0xffffffff,
            "content": content[:1000],
            "timestamp": when.isoformat(),
            "url": url,
            "author": handle,
            "platform": "LinkedIn",
        })
        if len(posts) >= max_count:
            break

    return posts
