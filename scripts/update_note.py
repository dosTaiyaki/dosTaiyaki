#!/usr/bin/env python3
"""Regenerate the latest-note-articles section of this profile README.

Source of truth: the RSS feed of Taiyakidos' note account
(https://note.com/taiyakidos/rss). The generated block replaces
everything between the NOTE:START and NOTE:END markers in README.md.

Usage:
    python3 scripts/update_note.py [--readme PATH] [--feed PATH]

Without --feed, the RSS feed is downloaded from note.com.
"""

import argparse
import email.utils
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

FEED_URL = "https://note.com/taiyakidos/rss"

# Some feed servers reject the default Python-urllib user agent
# with HTTP 403, so every feed request sends a regular browser
# user agent instead.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

START = "<!-- NOTE:START -->"
END = "<!-- NOTE:END -->"
MAX_POSTS = 1
JST = timezone(timedelta(hours=9))
ALLOWED_HOSTS = {"note.com"}


def valid_url(url):
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.hostname in ALLOWED_HOSTS


def fetch_articles(feed_xml):
    """Return up to MAX_POSTS (title, url, date) tuples from RSS XML."""
    root = ET.fromstring(feed_xml)
    articles = []
    for item in root.iter("item"):
        title = re.sub(r"\s+", " ", (item.findtext("title") or "")).strip()
        url = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        if not title or not url or not pub or not valid_url(url):
            continue
        date = email.utils.parsedate_to_datetime(pub)
        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)
        date = date.astimezone(JST)
        articles.append((title, url, date))
        if len(articles) >= MAX_POSTS:
            break
    if not articles:
        raise ValueError("No articles found in note RSS feed")
    return articles


def build_block(articles):
    lines = []
    for title, url, date in articles:
        safe_title = title.replace("[", "［").replace("]", "］")
        lines.append(
            f"- [{safe_title}]({url})"
            f"（{date.year}年{date.month}月{date.day}日）"
        )
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--readme", default=None,
                    help="README.md path (default: repo root README)")
    ap.add_argument("--feed", default=None,
                    help="local RSS file path (default: download)")
    args = ap.parse_args()

    if args.readme:
        readme_path = Path(args.readme)
    else:
        readme_path = Path(__file__).resolve().parent.parent / "README.md"

    if args.feed:
        feed_xml = Path(args.feed).read_bytes()
    else:
        request = urllib.request.Request(
            FEED_URL, headers={"User-Agent": USER_AGENT}
        )
        with urllib.request.urlopen(request, timeout=30) as r:
            feed_xml = r.read()

    articles = fetch_articles(feed_xml)
    block = build_block(articles)

    text = readme_path.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(START) + r"\n(.*?)\n" + re.escape(END), re.DOTALL
    )
    m = pattern.search(text)
    if not m:
        print("ERROR: NOTE markers not found in README", file=sys.stderr)
        return 1
    if m.group(1) == block:
        print(f"README already up to date ({len(articles)} note articles)")
        return 0
    text = pattern.sub(lambda _m: f"{START}\n{block}\n{END}", text, count=1)
    readme_path.write_text(text, encoding="utf-8")
    print(f"README updated with {len(articles)} note articles")
    return 0


if __name__ == "__main__":
    sys.exit(main())
