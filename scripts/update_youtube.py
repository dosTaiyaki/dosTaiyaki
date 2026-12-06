#!/usr/bin/env python3
"""Regenerate the latest-YouTube-videos section of this profile README.

Source of truth: the official YouTube RSS feed of Taiyakidos' channel.
The generated block replaces everything between the YOUTUBE:START and
YOUTUBE:END markers in README.md.

Usage:
    python3 scripts/update_youtube.py [--readme PATH] [--feed PATH]

Without --feed, the RSS feed is downloaded from youtube.com.
"""

import argparse
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

FEED_URL = (
    "https://www.youtube.com/feeds/videos.xml"
    "?channel_id=UCHZR2MPBNdBUooh0jpvCIdw"
)

# Some feed servers reject the default Python-urllib user agent
# with HTTP 403, so every feed request sends a regular browser
# user agent instead.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

START = "<!-- YOUTUBE:START -->"
END = "<!-- YOUTUBE:END -->"
MAX_POSTS = 1
JST = timezone(timedelta(hours=9))
ATOM = {"a": "http://www.w3.org/2005/Atom"}
ALLOWED_HOSTS = {"www.youtube.com", "youtube.com"}


def valid_url(url):
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.hostname in ALLOWED_HOSTS


def fetch_videos(feed_xml):
    """Return up to MAX_POSTS (title, url, date) tuples from Atom XML."""
    root = ET.fromstring(feed_xml)
    videos = []
    for entry in root.findall("a:entry", ATOM):
        title = re.sub(r"\s+", " ", (entry.findtext("a:title", "", ATOM) or "")).strip()
        link_el = entry.find("a:link[@rel='alternate']", ATOM)
        url = link_el.get("href") if link_el is not None else ""
        published = (entry.findtext("a:published", "", ATOM) or "").strip()
        if not title or not url or not published or not valid_url(url):
            continue
        date = datetime.fromisoformat(published.replace("Z", "+00:00"))
        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)
        date = date.astimezone(JST)
        videos.append((title, url, date))
        if len(videos) >= MAX_POSTS:
            break
    if not videos:
        raise ValueError("No videos found in YouTube RSS feed")
    return videos


def build_block(videos):
    lines = []
    for title, url, date in videos:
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
                    help="local feed file path (default: download)")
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

    videos = fetch_videos(feed_xml)
    block = build_block(videos)

    text = readme_path.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(START) + r"\n(.*?)\n" + re.escape(END), re.DOTALL
    )
    m = pattern.search(text)
    if not m:
        print("ERROR: YOUTUBE markers not found in README", file=sys.stderr)
        return 1
    if m.group(1) == block:
        print(f"README already up to date ({len(videos)} YouTube videos)")
        return 0
    text = pattern.sub(lambda _m: f"{START}\n{block}\n{END}", text, count=1)
    readme_path.write_text(text, encoding="utf-8")
    print(f"README updated with {len(videos)} YouTube videos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
