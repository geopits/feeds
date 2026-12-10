"""Build mysql.xml: an RSS feed of Geopits blog posts that are mainly about MySQL.

Reads https://www.geopits.com/sitemap.xml, opens any blog post it has not seen
before, decides whether the post is MySQL-focused, caches that decision in
data/posts.json, and writes mysql.xml with the newest posts.

Overrides (one slug per line, the part after /blog/):
  include.txt  - always put these posts in the feed
  exclude.txt  - never put these posts in the feed
"""

import json
import re
import sys
import time
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

import requests
from bs4 import BeautifulSoup

SITE = "https://www.geopits.com"
SITEMAP = f"{SITE}/sitemap.xml"
FEED_URL = "https://geopits.github.io/feeds/mysql.xml"
MAX_ITEMS = 50
ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "posts.json"
OUT = ROOT / "mysql.xml"

MYSQL = re.compile(r"mysql|innodb|percona|xtrabackup|mariadb", re.I)
OTHERS = re.compile(r"postgres|sql server|mssql|t-sql|mongo|oracle", re.I)
DATE = re.compile(
    r"^(January|February|March|April|May|June|July|August|September|"
    r"October|November|December) \d{1,2}, 20\d\d$"
)
HEADERS = {"User-Agent": "geopits-feeds/1.0 (+https://github.com/geopits/feeds)"}


def read_list(name):
    path = ROOT / name
    if not path.exists():
        return set()
    return {
        line.strip().strip("/").removeprefix("blog/")
        for line in path.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    }


def blog_urls():
    xml = requests.get(SITEMAP, headers=HEADERS, timeout=30).text
    urls = re.findall(r"<loc>([^<]+)</loc>", xml)
    return [u for u in urls if "/blog/" in u and u.rstrip("/").split("/blog/")[-1]]


def analyse(url):
    """Fetch one post and return its metadata and MySQL decision."""
    html = requests.get(url, headers=HEADERS, timeout=30).text
    soup = BeautifulSoup(html, "html.parser")
    slug = url.rstrip("/").split("/blog/")[-1]
    h1 = soup.find("h1")
    title = h1.get_text(" ", strip=True) if h1 else (soup.title.string or slug)
    meta = soup.find("meta", attrs={"name": "description"})
    desc = meta["content"].strip() if meta and meta.get("content") else ""

    date = None
    for text in soup.stripped_strings:
        if DATE.match(text):
            date = datetime.strptime(text, "%B %d, %Y").replace(
                hour=5, tzinfo=timezone.utc
            )
            break

    body_el = soup.select_one(".blog-rich-text") or soup.select_one(".w-richtext")
    body = body_el.get_text(" ", strip=True) if body_el else ""
    my = len(MYSQL.findall(body))
    others = len(OTHERS.findall(body))
    head = f"{slug} {title} {desc}"

    is_comparison = bool(re.search(r"(^|-)vs(-|$)", slug)) or " vs " in title.lower()
    named_mysql = bool(MYSQL.search(head))
    mysql_focused = not is_comparison and (
        (named_mysql and my >= others)
        or (my >= 10 and my >= 3 * others)
    )

    return {
        "url": url,
        "slug": slug,
        "title": title,
        "description": desc,
        "date": date.isoformat() if date else None,
        "mysql_mentions": my,
        "other_db_mentions": others,
        "comparison": is_comparison,
        "mysql": mysql_focused,
    }


def build_feed(posts):
    items = []
    for p in posts[:MAX_ITEMS]:
        pub = format_datetime(datetime.fromisoformat(p["date"]), usegmt=True)
        items.append(
            "    <item>\n"
            f"      <title>{escape(p['title'])}</title>\n"
            f"      <link>{escape(p['url'])}</link>\n"
            f"      <guid isPermaLink=\"true\">{escape(p['url'])}</guid>\n"
            f"      <pubDate>{pub}</pubDate>\n"
            "      <category>MySQL</category>\n"
            f"      <description>{escape(p['description'])}</description>\n"
            "    </item>"
        )
    newest = posts[0]["date"] if posts else datetime.now(timezone.utc).isoformat()
    built = format_datetime(datetime.fromisoformat(newest), usegmt=True)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        "    <title>Geopits MySQL Blog</title>\n"
        f"    <link>{SITE}/blog</link>\n"
        "    <description>MySQL how-tos, performance tuning and incident "
        "write-ups from the Geopits DBA team.</description>\n"
        "    <language>en</language>\n"
        f"    <lastBuildDate>{built}</lastBuildDate>\n"
        f'    <atom:link href="{FEED_URL}" rel="self" type="application/rss+xml"/>\n'
        + "\n".join(items)
        + "\n  </channel>\n</rss>\n"
    )


def main():
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    include, exclude = read_list("include.txt"), read_list("exclude.txt")
    recheck = "--recheck" in sys.argv

    urls = blog_urls()
    live = set(urls)
    for url in urls:
        if url in cache and not recheck:
            continue
        try:
            cache[url] = analyse(url)
            print(("MYSQL  " if cache[url]["mysql"] else "skip   ") + url)
        except Exception as exc:  # keep going; retry next run
            print(f"error  {url}: {exc}")
        time.sleep(0.5)

    # Forget posts that were removed from the site.
    cache = {u: p for u, p in cache.items() if u in live}
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(dict(sorted(cache.items())), indent=2) + "\n")

    chosen = [
        p for p in cache.values()
        if p.get("date")
        and p["slug"] not in exclude
        and (p["mysql"] or p["slug"] in include)
    ]
    chosen.sort(key=lambda p: p["date"], reverse=True)
    OUT.write_text(build_feed(chosen))
    print(f"\n{len(chosen)} posts in mysql.xml")


if __name__ == "__main__":
    main()
