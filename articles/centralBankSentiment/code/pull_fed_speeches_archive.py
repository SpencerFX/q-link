"""
pull_fed_speeches_archive.py

Backfills the full Fed speeches archive (federalreserve.gov/newsevents/speech/
<year>-speeches.htm, confirmed present for 2011-2026), not just the live RSS
feed's ~15 most-recent items. Cross-references against the live RSS feed so
rows that happen to still be in it keep a real pubDate (date+time); every
other row gets date-only (midnight) with timePrecision="dateOnly" rather than
silently passing a fabricated time off as real - same honesty convention
openQ's centralBankEventStudy.q already uses for its matched/midnight split.

Usage:
  python pull_fed_speeches_archive.py [startYear] [endYear]
  (default 2011 2026)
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
ARCHIVE_URL = "https://www.federalreserve.gov/newsevents/speech/{year}-speeches.htm"
HEADERS = {"User-Agent": "Mozilla/5.0 (research script; contact: n/a)"}

LINK_RE = re.compile(r'<a href="(/newsevents/speech/[a-z]+\d{8}[a-z]\.htm)"><em>(.*?)</em>', re.S)
TIME_RE = re.compile(r"<time>(\d{1,2}/\d{1,2}/\d{4})</time>")

BODY_START_MARKER = '<div class="col-xs-12 col-sm-4 col-md-4 hidden-sm"></div>'
PARA_RE = re.compile(r"<p[^>]*>(.*?)</p>", re.S)
TAG_RE = re.compile(r"<[^>]+>")


def fetch(url: str) -> str:
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    return r.content.decode("utf-8-sig", errors="replace")


def rss_precise_times() -> dict:
    """link -> ISO pubDate for whatever's currently in the live RSS feed."""
    root = ET.fromstring(fetch(FEED_URL))
    out = {}
    for item in root.findall("./channel/item"):
        link = (item.findtext("link") or "").strip()
        pub = (item.findtext("pubDate") or "").strip()
        if link and pub:
            dt = datetime.strptime(pub, "%a, %d %b %Y %H:%M:%S %Z").replace(tzinfo=timezone.utc)
            out[link] = dt.strftime("%Y-%m-%dT%H:%M:%S")
    return out


def archive_rows(year: int) -> list[dict]:
    html = fetch(ARCHIVE_URL.format(year=year))
    chunks = html.split("eventlist__time")[1:]
    rows = []
    for c in chunks:
        tm = TIME_RE.search(c)
        lk = LINK_RE.search(c)
        if not (tm and lk):
            continue
        m, d, y = tm.group(1).split("/")
        date_iso = f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
        rows.append({
            "link": "https://www.federalreserve.gov" + lk.group(1),
            "title": htmllib.unescape(TAG_RE.sub("", lk.group(2))).strip(),
            "dateOnly": date_iso,
        })
    return rows


def speaker_from_link(link: str) -> str:
    # e.g. .../speech/bowman20261014a.htm -> Bowman
    base = link.rsplit("/", 1)[-1]
    m = re.match(r"([a-z]+)\d{8}[a-z]\.htm", base)
    return m.group(1).capitalize() if m else "Unknown"


def extract_body(html: str) -> str:
    start = html.find(BODY_START_MARKER)
    if start > 0:
        html = html[start + len(BODY_START_MARKER):]
    cut = html.find("Return to text")
    if cut > 0:
        html = html[:cut]
    paras = PARA_RE.findall(html)
    out = []
    for p in paras:
        plain = re.sub(r"<sup>\d+</sup>", " ", p)
        plain = TAG_RE.sub(" ", plain)
        plain = htmllib.unescape(plain)
        plain = re.sub(r"\s+", " ", plain).strip()
        if len(plain.split()) >= 5:
            out.append(plain)
    return " ".join(out)


def main():
    start_year = int(sys.argv[1]) if len(sys.argv) > 1 else 2011
    end_year = int(sys.argv[2]) if len(sys.argv) > 2 else 2026

    print("fetching live RSS feed for precise timestamps where available ...")
    precise = rss_precise_times()
    print(f"  {len(precise)} link(s) with a real pubDate in the current feed")

    all_rows = {}
    for year in range(start_year, end_year + 1):
        print(f"fetching {year} archive index ...")
        try:
            rows = archive_rows(year)
        except requests.RequestException as e:
            print(f"  skip {year}: {e}")
            continue
        print(f"  {len(rows)} speech(es) listed for {year}")
        for r in rows:
            all_rows[r["link"]] = r  # dedupe by link across years just in case
        time.sleep(0.4)

    links = sorted(all_rows.keys())
    print(f"\n{len(links)} unique speech(es) total across {start_year}-{end_year}")
    print("fetching each speech page for real body text (this is the slow part) ...")

    out_rows = []
    skipped = 0
    for i, link in enumerate(links, 1):
        meta = all_rows[link]
        if i % 25 == 0 or i == len(links):
            print(f"  [{i}/{len(links)}] ...")
        try:
            page = fetch(link)
        except requests.RequestException as e:
            print(f"    skip ({link}): {e}")
            skipped += 1
            continue
        body = extract_body(page)
        if len(body.split()) < 50:
            skipped += 1
            continue
        if link in precise:
            pub_date, time_precision = precise[link], "precise"
        else:
            pub_date, time_precision = meta["dateOnly"] + "T00:00:00", "dateOnly"
        out_rows.append({
            "pubDate": pub_date,
            "timePrecision": time_precision,
            "speaker": speaker_from_link(link),
            "title": meta["title"],
            "url": link,
            "wordCount": len(body.split()),
            "body": body,
        })
        time.sleep(0.3)

    out_path = "fedSpeechesArchive.csv"
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["pubDate", "timePrecision", "speaker", "title",
                                           "url", "wordCount", "body"])
        w.writeheader()
        w.writerows(out_rows)
    print(f"\nwrote {len(out_rows)} row(s) ({skipped} skipped) -> {out_path}")
    precise_n = sum(1 for r in out_rows if r["timePrecision"] == "precise")
    print(f"  {precise_n} with a real pubDate time, {len(out_rows) - precise_n} date-only")


if __name__ == "__main__":
    main()
