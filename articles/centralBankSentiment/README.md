## About "Reading the Fed: Pulling and Scoring Central Bank Speeches with Python and kdb+"

Unlike this repo's other articles, this one isn't documenting a module of
[openQ](https://github.com/SpencerFX/openQ) — it's a small, self-contained
three-stage pipeline built from scratch for the piece itself, runnable end
to end with nothing but the code here: pull the Federal Reserve's own
public speeches RSS feed in Python (`code/pull_fed_speeches.py`), score
each speech for hawkish/dovish language with a transparent word-list
scorer, no trained model (`code/score_sentiment.py`), then load the scored
CSV into kdb+ for the trend/by-speaker/moving-average analysis
(`code/analyzeSentiment.q`).

Every number in the piece came from one real, live run against the Fed's
actual feed on 2026-10-21 — 15 speeches, September 18 through October 15,
2026, five speakers (Bowman, Barr, Jefferson, Waller, Cook). The raw and
scored output from that run is saved under `data/` so the analysis can be
re-run without re-hitting the feed. Nothing in the results is smoothed or
cherry-picked: the piece reports plainly that in this particular
four-week window there's no confidently-dovish Fed speech at all, and is
explicit about what the pipeline doesn't do — no negation handling in the
lexicon, no price-reaction validation, a single bank over a small sample.

A fuller version of this same idea — seven central banks, matched against
real econCal release timestamps, validated against actual realized FX
returns — already exists as a module in openQ
(`modules/analytics/fxResearch/`), for anyone who wants to see where this
pattern goes once price data and more sources get layered on top. This
piece deliberately stays smaller than that: a complete, readable slice of
the same idea, not a shrunk-down copy of the production version.

Read the article: [`centralBankSentiment.md`](centralBankSentiment.md).

### Extension: the full archive (not reflected in the article above)

The live RSS feed the article uses is a "what's new" feed capped at the
~15 most-recent speeches — it isn't an archive. `code/pull_fed_speeches_archive.py`
backfills the Fed's own yearly archive pages
(`federalreserve.gov/newsevents/speech/<year>-speeches.htm`, confirmed
present back to 2011) instead, trading the RSS feed's precise release
*time* for real historical volume: the archive index only gives a date,
not a time-of-day, so every row is tagged `timePrecision` = `precise`
(real pubDate, only for links still in the live feed) or `dateOnly`
(midnight fallback) — the same honest-about-what-you-actually-know
convention openQ's `centralBankEventStudy.q` uses for its own
matched/midnight split, not a silently fabricated time.

A real run on 2026-10-22 pulled **1,008 speeches, 2011–2026, 19 Fed
speakers** (`data/fedSpeechesArchive.csv` / `fedSpeechesArchiveScored.csv`),
analyzed in `code/analyzeSentimentArchive.q`. This is intentionally kept
separate from the article's own 15-speech numbers and claims above, which
are left as originally published — this is a larger follow-on dataset and
analysis, not a revision of the piece.
