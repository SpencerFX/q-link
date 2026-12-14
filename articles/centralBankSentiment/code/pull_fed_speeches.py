"""
pull_fed_speeches.py

Pulls the Federal Reserve's own public speeches RSS feed, fetches the full
text of each speech, and writes one row per speech to fedSpeeches.csv.

Source: https://www.federalreserve.gov/feeds/speeches.xml
No API key, no auth - this is the Fed's own public RSS feed, same one
newsreaders use. Each <item> already carries a real pubDate (date AND
time-of-day, e.g. "Thu, 15 Oct 2026 02:55:00 GMT"), not just a date - that's
the detail that matters for lining sentiment up against an intraday price
reaction later; most research sites that just list speeches by date don't
give you that.
"""

import csv
import html as htmllib
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests

FEED_URL = "https://www.federalreserve.gov/feeds/speeches.xml"
HEADERS = {"User-Agent": "Mozilla/5.0 (research script; contact: n/a)"}


def fetch(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=15)
    r.raise_for_status()
    # the Fed's feed is served with a leading UTF-8 BOM, which trips up
    # ElementTree's XML parser if left in
    return r.content.decode("utf-8-sig")


def parse_feed(xml_text: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    items = []
    for item in root.findall("./channel/item"):
        items.append({
            "title": (item.findtext("title") or "").strip(),
            "link": (item.findtext("link") or "").strip(),
            "pubDate": (item.findtext("pubDate") or "").strip(),
        })
    return items


def parse_pubdate(pubdate: str) -> str:
    # RFC-2822, e.g. "Thu, 15 Oct 2026 02:55:00 GMT" -> ISO 8601 UTC
    dt = datetime.strptime(pubdate, "%a, %d %b %Y %H:%M:%S %Z").replace(tzinfo=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def speaker_from_title(title: str) -> str:
    # Fed speech titles are consistently "Surname, Topic..."
    return title.split(",", 1)[0].strip()


BODY_START_MARKER = '<div class="col-xs-12 col-sm-4 col-md-4 hidden-sm"></div>'
PARA_RE = re.compile(r"<p[^>]*>(.*?)</p>", re.S)
TAG_RE = re.compile(r"<[^>]+>")


def extract_body(html: str) -> str:
    # Every Fed speech page nav/header/share-menu boilerplate comes BEFORE
    # this empty spacer div, which sits right before the real speech-text
    # column - cut everything before it or every <p> on the whole page (nav
    # links, cookie-banner text, etc.) gets scored as if it were the speech.
    start = html.find(BODY_START_MARKER)
    if start > 0:
        html = html[start + len(BODY_START_MARKER):]
    # footnote definitions start at the first "Return to text" marker, so
    # anything from there on is footnote text, not speech text - cut it.
    cut = html.find("Return to text")
    if cut > 0:
        html = html[:cut]
    paras = PARA_RE.findall(html)
    # drop markup noise (footnote <a> links, bold tags, etc.), keep plain text
    text_paras = []
    for p in paras:
        # footnote markers (<sup>1</sup> etc.) collapse to a bare digit once
        # tags are stripped - drop a digit sitting alone between spaces
        # before it gets scored as if it were speech content
        plain = re.sub(r"<sup>\d+</sup>", " ", p)
        plain = TAG_RE.sub(" ", plain)
        plain = htmllib.unescape(plain)
        plain = re.sub(r"\s+", " ", plain).strip()
        if len(plain.split()) >= 5:  # skip stray short fragments (captions, etc.)
            text_paras.append(plain)
    return " ".join(text_paras)


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 25
    print(f"fetching {FEED_URL} ...")
    items = parse_feed(fetch(FEED_URL))[:limit]
    print(f"  {len(items)} speech(es) in feed (after limit={limit})")

    rows = []
    for i, it in enumerate(items, 1):
        print(f"  [{i}/{len(items)}] {it['title'][:70]}")
        try:
            html = fetch(it["link"])
        except requests.RequestException as e:
            print(f"      skip (fetch failed: {e})")
            continue
        body = extract_body(html)
        if len(body.split()) < 50:
            print(f"      skip (body too short: {len(body.split())} words - page layout mismatch)")
            continue
        rows.append({
            "pubDate": parse_pubdate(it["pubDate"]),
            "speaker": speaker_from_title(it["title"]),
            "title": it["title"],
            "url": it["link"],
            "wordCount": len(body.split()),
            "body": body,
        })
        time.sleep(0.5)  # be polite to a public, unauthenticated .gov endpoint

    out_path = "fedSpeeches.csv"
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["pubDate", "speaker", "title", "url", "wordCount", "body"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} row(s) -> {out_path}")


if __name__ == "__main__":
    main()
