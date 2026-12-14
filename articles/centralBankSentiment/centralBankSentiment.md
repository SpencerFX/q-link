# Reading the Fed: Pulling and Scoring Central Bank Speeches with Python and kdb+

Most of the usable signal in a central bank speech is in *when* it was said, not just what was said. A hawkish line buried in a routine community-banking speech reads very differently from the same line in a policy address the morning before an FOMC decision. Getting the "when" right at the resolution of minutes, not just a calendar date, turns out to be most of the real engineering work in a pipeline like this — the sentiment scoring itself is the easy part.

This piece builds a small, complete, three-stage pipeline end to end against real data: pull the Federal Reserve's own public speeches RSS feed in Python, score each speech for hawkish/dovish language with a transparent word-list scorer (no trained model, no external API), then load the scored output into kdb+ and do the kind of time-series and group-by analysis q is actually built for. Every number below came from a live run against the Fed's real feed on 2026-10-21 — 15 speeches, September 18 through October 15, 2026 — not a canned sample.

## 1. A feed that actually gives you the time

The Fed publishes its own speeches RSS feed at federalreserve.gov/feeds/speeches.xml — no key, no auth, the same feed any newsreader would subscribe to. What makes it useful for this specifically is that each <item> carries a real pubDate down to the second:

* <title>Bowman, Supervisory Modernization After Silicon Valley Bank</title>
* <link>https://www.federalreserve.gov/newsevents/speech/bowman20261014a.htm</link>
* <pubDate>Thu, 15 Oct 2026 02:55:00 GMT</pubDate>

Most places that list central bank speeches — the banks' own listing pages included, in a lot of cases — only give you a publish date, not a time. That's fine if all you want is "what did this person say," but it falls apart the moment you want to line a score up against anything that actually has a clock on it — an intraday price move, a same-day follow-up headline, another official's response a few hours later. A date-only timestamp forces a guess at which few hours of trading the market even had to react in. The RSS feed's pubDate removes that guess.

## 2. Pulling the speeches

Parsing the feed itself is a few lines — the one real gotcha is that the Fed serves it with a leading UTF-8 byte-order mark, which silently breaks ElementTree's XML parser if it's left in:

![pull_fed_speeches.py — fetching the feed](images/code-01-pull-rss.png)

The feed itself only gives a title, a link, and a pubDate — not the speech text. Getting the real body means fetching each speech's own page and pulling the text out of its HTML, which has its own gotcha: the page's nav, header, and share-menu markup all sit before the real speech-text column, and all of it is wrapped in <p> tags too. Grabbing every <p> on the page without first finding the real boundary means scoring a .gov cookie banner and a row of social-share links as if they were the speech.

![pull_fed_speeches.py — extracting real speech text](images/code-02-extract-body.png)

## 3. Scoring sentiment with a word list, not a model

The scorer here is deliberately plain: a hand-built list of hawkish words (inflation, tighten, restrictive, elevated, hike...) and dovish words (accommodative, ease, cut, slack, downside risk...), counted against the speech text with simple word-boundary matching. No embeddings, no trained classifier, no external sentiment API.

The payoff for staying this simple is that every score is fully explainable — "why did this speech score +0.73" has a literal answer: 32 hawkish-list hits against 5 dovish-list hits. A confidence score rides alongside direction for exactly this reason: a speech that only contains one policy-leaning word at all shouldn't get to swing to a perfect +1.0 or −1.0 with the same weight as a speech that used thirty.

![score_sentiment.py — the lexicon scorer](images/code-03-score.png)

Run against all 15 real speeches currently in the feed:

![$ python score_sentiment.py](images/result-01-pull.png)

A couple of rows are worth pointing at directly. Waller's October 8 speech lands at direction=+0.730 with confidence=1.00 (32 hawkish hits, 5 dovish) — a real, well-supported read. Bowman's October 15 speech lands at direction=−1.000 with confidence=0.05 — a single dovish-list word in an otherwise unrelated bank-supervision speech. Both numbers are "correct" given the formula; only one of them should be trusted without the confidence column sitting next to it.

## 4. Into kdb+

The scored CSV loads into kdb+ with a type string and one format fix: the CSV's timestamps are plain ISO-8601 ("2026-10-08T08:30:00"), and kdb+'s own "P"$ parser wants its own dialect — dots in the date part, not hyphens. Left unconverted, "P"$ fails with a flat 'type error that gives no hint it's a format mismatch rather than bad data.

![analyzeSentiment.q — loading the CSV](images/code-04-load-kdb.png)

## 5. Trend, by-speaker, and the extremes

This is the part Python's per-row scoring doesn't give you for free. Once the scored speeches are a kdb+ table, the usual q vocabulary does the rest: a confidence-weighted average (so low-confidence noise doesn't count as much as a real, dense read), a by-speaker breakdown, and a trailing moving average over publish order — speeches don't arrive on a fixed clock, so this is a 3-speech window, not a 3-day one.

![analyzeSentiment.q — trend and by-speaker](images/code-05-analyze.png)

The real output:

![$ q analyzeSentiment.q](images/result-02-kdb.png)

## 6. What the real run actually shows

The plain average direction across all 15 speeches is +0.617; the confidence-weighted average is +0.791. The gap between those two numbers is the whole point of carrying confidence at all — several of the lowest-information rows (Bowman's −1.000 off a single word, two of Waller's speeches that mention monetary policy language not at all and score a flat 0.000) get down-weighted automatically instead of dragging the plain average around by as much as a 34-hit, high-confidence speech does.

By speaker, Bowman comes out with the highest weighted score (0.9375) but also by far the lowest average confidence (0.267) of the five — most of her six speeches in this window are routine bank-supervision remarks with little or no monetary-policy language in them at all, so that 0.9375 is really being driven by a small number of her more substantive speeches, not an even read across all six. Barr, Jefferson, Cook, and Waller all land in a tighter 0.72–0.78 weighted band, each backed by meaningfully higher average confidence (0.33–0.88).

Restricting to confidence ≥ 0.5 — speeches with enough policy-leaning word density to trust — leaves 6 of the 15. The most dovish of those six is Cook's September 28 speech at direction=+0.588. That's still net hawkish. In this particular four-week window, there is no confidently-dovish Fed speech at all; every speech with real word density leans hawkish to some degree. That's a genuine finding from the real run, not an artifact smoothed over for the piece — whether it reflects the actual current policy stance, this lexicon's own hawkish/dovish word-count balance, or just the small size of a 15-speech, single-bank, four-week sample isn't something this data alone can separate out.

![Fed speech sentiment, Sep 18 – Oct 15 2026 (marker size = confidence)](images/chart-sentiment-trend.png)

The chart makes the same point the confidence column makes in the tables, just visually: the 3-speech trailing weighted average (the line) drifts gently down from around +0.55 in late September toward roughly +0.25–+0.3 by mid-October, while the genuinely high-confidence points — Waller on October 8, Jefferson on October 1 — stay solidly positive and large. Bowman's October 15 marker sits alone at −1.0, but it's drawn as one of the smallest points on the chart — the same confidence encoding that keeps it out of the "most dovish" query above keeps it from reading as a real signal here either.

## 7. What this pipeline doesn't do (yet)

* Small sample: one bank, 15 speeches, about four weeks. Enough to demonstrate the pipeline end to end, nowhere near enough to treat any single number above as more than a snapshot.
* No negation handling: "not overheating" scores exactly as hawkish as "overheating" — the scorer counts words, it doesn't parse grammar.
* No price-reaction validation in this piece: these scores are never checked against what FX or rates markets actually did afterward, only against each other.
* Single bank, single language: the Fed only. No ECB, BOE, BOJ, or any non-English source.

A fuller version of this same idea — seven central banks instead of one, matched against real econCal release timestamps, validated against actual realized FX returns — already exists as a module in the author's kdb+ trading platform, openQ (modules/analytics/fxResearch/), for anyone curious where this pattern goes once price data gets layered on top. This piece deliberately stays smaller than that: a complete, readable slice of the same idea, not a shrunk-down copy of the production version.

## 8. Conclusion

The actual shape of this pipeline is three plain steps: a source with a timestamp worth trusting, a score transparent enough to argue with, and kdb+ for the aggregation work neither Python nor a single CSV handles comfortably once there's a trend, a group-by, and a moving average all wanted over the same table. The scorer's real value here was never sophistication — it's traceability. Every number in this piece can be walked back to the exact words in the exact speech that produced it, which is the property you actually want from a tool whose output is meant to be checked, not trusted blindly.
