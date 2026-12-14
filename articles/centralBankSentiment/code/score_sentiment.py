"""
score_sentiment.py

Scores each Fed speech in fedSpeeches.csv for monetary-policy sentiment,
using a plain, transparent hawkish/dovish word-list - no trained model, no
external NLP service, so the score is always traceable back to the exact
words that produced it (useful for a speech, where "why did this score
hawkish" is itself a reasonable question to be able to answer).

Convention: "hawkish" = leaning toward tighter policy / rates higher for
longer (inflation-vigilant language); "dovish" = leaning toward easier
policy / rate cuts (growth-supportive, labor-market-focused language).
Score is a ratio in [-1, +1]: +1 = every policy-leaning word found was
hawkish, -1 = every one was dovish, 0 = no hits, or an even split.

Reads fedSpeeches.csv (from pull_fed_speeches.py), writes
fedSpeechesScored.csv with direction/confidence/hawkCount/dovishCount
columns added.
"""

import csv
import re

HAWKISH_WORDS = [
    "inflation", "inflationary", "tighten", "tightening", "restrictive",
    "vigilant", "vigilance", "overheating", "price stability",
    "upside risk", "elevated", "persistently high", "persistent",
    "stubborn", "firm", "resilient", "resilience", "hike", "raise rates",
    "raising rates", "higher for longer", "above target", "above our target",
    "tight labor market", "wage pressure", "wage growth", "stickiness",
    "sticky", "robust demand", "strong demand",
]

DOVISH_WORDS = [
    "accommodative", "accommodation", "ease", "easing", "cut", "cutting",
    "lower rates", "lowering rates", "soften", "softening", "slack",
    "downside risk", "support growth", "supportive", "stimulus",
    "patient", "patience", "gradual", "gradually", "below target",
    "below our target", "weakening", "weaken", "slowing", "slowdown",
    "cooling", "cooled", "disinflation", "disinflationary", "headwinds",
    "fragile", "softening labor market", "rising unemployment",
]


def compile_patterns(words):
    # word-boundary, case-insensitive, longest phrases matched as phrases
    # (e.g. "raise rates" shouldn't double-count against a bare "raise")
    return [re.compile(r"\b" + re.escape(w) + r"\b", re.IGNORECASE) for w in words]


HAWK_PATTERNS = compile_patterns(HAWKISH_WORDS)
DOVE_PATTERNS = compile_patterns(DOVISH_WORDS)


def score(text: str) -> dict:
    hawk = sum(len(p.findall(text)) for p in HAWK_PATTERNS)
    dove = sum(len(p.findall(text)) for p in DOVE_PATTERNS)
    total = hawk + dove
    direction = 0.0 if total == 0 else (hawk - dove) / total
    # confidence: hit density saturating at 20 combined hits - a speech
    # with 1 hawkish word in 2000 words is a much noisier read than one
    # with 15 hawkish and 5 dovish words
    confidence = min(1.0, total / 20)
    return {"direction": round(direction, 4), "confidence": round(confidence, 4),
            "hawkCount": hawk, "dovishCount": dove}


def main():
    with open("fedSpeeches.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    for r in rows:
        s = score(r["body"])
        r.update(s)
        print(f"  {r['pubDate']}  {r['speaker']:<10}  direction={s['direction']:+.3f}"
              f"  conf={s['confidence']:.2f}  (hawk={s['hawkCount']}, dove={s['dovishCount']})"
              f"  {r['title'][:55]}")

    fieldnames = ["pubDate", "speaker", "title", "url", "wordCount",
                  "direction", "confidence", "hawkCount", "dovishCount"]
    with open("fedSpeechesScored.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in fieldnames})
    print(f"\nwrote {len(rows)} scored row(s) -> fedSpeechesScored.csv")


if __name__ == "__main__":
    main()
