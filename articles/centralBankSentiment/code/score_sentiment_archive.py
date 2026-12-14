"""
score_sentiment_archive.py

Same scorer as score_sentiment.py (imported directly, so it's the identical
lexicon/formula, not a reimplementation) applied to the full archive pull
instead of just the live RSS feed's ~15 items. Carries timePrecision through
unchanged from pull_fed_speeches_archive.py's output.
"""
import csv

from score_sentiment import score

IN_PATH = "fedSpeechesArchive.csv"
OUT_PATH = "fedSpeechesArchiveScored.csv"


def main():
    with open(IN_PATH, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    for r in rows:
        r.update(score(r["body"]))

    fieldnames = ["pubDate", "timePrecision", "speaker", "title", "url",
                  "wordCount", "direction", "confidence", "hawkCount", "dovishCount"]
    with open(OUT_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in fieldnames})
    print(f"wrote {len(rows)} scored row(s) -> {OUT_PATH}")


if __name__ == "__main__":
    main()
