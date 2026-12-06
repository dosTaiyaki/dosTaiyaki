#!/usr/bin/env python3
"""Regenerate the recent-Misskey-notes section of this profile README.

NOTE: the Misskey section was removed from the README on 2026-12-06.
While the MISSKEY markers are absent this script is a no-op that
exits 0 before touching the feed, so the nightly workflow stays
green; it revives automatically if the markers are ever restored.

Source of truth: the RSS feed of Taiyakidos' Misskey.io account
(https://misskey.io/@Taiyakidos.rss). Misskey RSS items carry a fixed
title, so each line uses an excerpt of the note body as the link text.
The generated block replaces everything between the MISSKEY:START and
MISSKEY:END markers in README.md.

Usage:
    python3 scripts/update_misskey.py [--readme PATH] [--feed PATH]

Without --feed, the RSS feed is downloaded from misskey.io.
"""

import argparse
import email.utils
import html
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

FEED_URL = "https://misskey.io/@Taiyakidos.rss"

# misskey.io rejects the default Python-urllib user agent with HTTP 403,
# so every feed request sends a regular browser user agent instead.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

START = "<!-- MISSKEY:START -->"
END = "<!-- MISSKEY:END -->"
MAX_POSTS = 1
EXCERPT_LIMIT = 60
JST = timezone(timedelta(hours=9))
CONTENT = {"c": "http://purl.org/rss/1.0/modules/content/"}
ALLOWED_HOSTS = {"misskey.io"}


def valid_url(url):
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.hostname in ALLOWED_HOSTS


def excerpt(raw_html, limit=EXCERPT_LIMIT):
    """Plain-text excerpt of a note body, truncated to `limit` chars."""
    text = re.sub(r"<[^>]+>", " ", raw_html or "")
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        text = text[:limit] + "…"
    return text


def fetch_notes(feed_xml):
    """Return up to MAX_POSTS (excerpt, url, date) tuples from RSS XML."""
    root = ET.fromstring(feed_xml)
    notes = []
    for item in root.iter("item"):
        url = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        body = item.findtext("c:encoded", "", CONTENT) or \
            (item.findtext("description") or "")
        text = excerpt(body)
        if not url or not pub or not text or not valid_url(url):
            continue
        date = email.utils.parsedate_to_datetime(pub)
        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)
        date = date.astimezone(JST)
        notes.append((text, url, date))
        if len(notes) >= MAX_POSTS:
            break
    if not notes:
        raise ValueError("No notes found in Misskey RSS feed")
    return notes


def build_block(notes):
    lines = []
    for text, url, date in notes:
        safe_text = text.replace("[", "［").replace("]", "］")
        lines.append(
            f"- [{safe_text}]({url})"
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

    text = readme_path.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(START) + r"\n(.*?)\n" + re.escape(END), re.DOTALL
    )
    m = pattern.search(text)
    if not m:
        # The Misskey section was removed from the README on purpose
        # (2026-12-06); skip quietly so the nightly workflow stays green.
        print("MISSKEY markers not found in README; skipping")
        return 0

    if args.feed:
        feed_xml = Path(args.feed).read_bytes()
    else:
        request = urllib.request.Request(
            FEED_URL, headers={"User-Agent": USER_AGENT}
        )
        with urllib.request.urlopen(request, timeout=30) as r:
            feed_xml = r.read()

    notes = fetch_notes(feed_xml)
    block = build_block(notes)

    if m.group(1) == block:
        print(f"README already up to date ({len(notes)} Misskey notes)")
        return 0
    text = pattern.sub(lambda _m: f"{START}\n{block}\n{END}", text, count=1)
    readme_path.write_text(text, encoding="utf-8")
    print(f"README updated with {len(notes)} Misskey notes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
