//====================================================================
// analyzeSentiment.q
//
// Loads fedSpeechesScored.csv (pull_fed_speeches.py + score_sentiment.py's
// output) into kdb+ and runs the analysis Python's per-row scoring never
// gives you for free: trend over time, per-speaker bias, a
// confidence-weighted read (not every row's direction score is equally
// trustworthy - a conf=0.05 row is mostly noise), and the real extremes.
//
// Usage (from this file's own directory):
//   q analyzeSentiment.q [-csv path/to/fedSpeechesScored.csv]
//====================================================================

args:.Q.opt .z.x;
csvPath:$[`csv in key args; first args`csv; "../data/fedSpeechesScored.csv"];

-1 "loading ",csvPath," ...";
raw:("SSSSIFFII"; enlist ",") 0: `$csvPath;
raw:`pubDate`speaker`title`url`wordCount`direction`confidence`hawkCount`dovishCount xcol raw;

// pubDate comes in as ISO-8601 text, "2026-10-08T08:30:00" - kdb+'s own "P"$
// parser wants its own dialect (dots in the date part, "2026.10.08T...")
// not hyphens, so swap them before casting, or "P"$ throws a flat 'type
// with no hint that it's a format mismatch rather than bad data.
speeches:update pubDate:"P"$ssr[;"-";"."] each string pubDate from raw;
speeches:`pubDate xasc speeches;

-1 "  ",(string count speeches)," speech(es) loaded, ",(string min speeches`pubDate)," -> ",string max speeches`pubDate;

//--------------------------------------------------------------------
// Overall: plain average vs confidence-weighted average - these can
// (and here, do) disagree, because several low-confidence rows are near
// -1/+1 purely off 1-2 word hits in an otherwise off-topic speech.
//--------------------------------------------------------------------
plainAvg:avg speeches`direction;
weightedAvg:(sum speeches[`direction]*speeches`confidence)%sum speeches`confidence;

-1 "";
-1 "=== Overall sentiment ===";
-1 "  plain average direction:      ",string plainAvg;
-1 "  confidence-weighted average:  ",string weightedAvg;

//--------------------------------------------------------------------
// By speaker
//--------------------------------------------------------------------
bySpeaker:0!select
  n:count i,
  avgDirection:avg direction,
  weightedDirection:(sum direction*confidence)%sum confidence,
  avgConfidence:avg confidence,
  totalHawk:sum hawkCount,
  totalDove:sum dovishCount
  by speaker from speeches;
bySpeaker:`weightedDirection xdesc bySpeaker;

-1 "";
-1 "=== By speaker (most hawkish -> most dovish, confidence-weighted) ===";
show bySpeaker;

//--------------------------------------------------------------------
// Trend over time: a simple 3-speech trailing moving average of the
// confidence-weighted direction, in publish order (not calendar-spaced -
// speeches don't arrive on a fixed clock).
//--------------------------------------------------------------------
trend:select pubDate,speaker,direction,confidence,
  weighted:direction*confidence
  from speeches;
trend:update trailingAvgWeighted:3 mavg weighted from trend;

-1 "";
-1 "=== Trend (publish order, 3-speech trailing weighted average) ===";
show select pubDate,speaker,direction,confidence,trailingAvgWeighted from trend;

//--------------------------------------------------------------------
// Extremes - restricted to confidence>=0.5 so a 1-word-hit speech can't
// win "most hawkish" just by chance.
//--------------------------------------------------------------------
confident:select from speeches where confidence>=0.5;
-1 "";
-1 "=== Most hawkish speech (confidence>=0.5) ===";
show select pubDate,speaker,title,direction,confidence from confident where direction=max direction;
-1 "";
-1 "=== Most dovish speech (confidence>=0.5) ===";
show select pubDate,speaker,title,direction,confidence from confident where direction=min direction;

-1 "";
-1 "  (",(string count speeches) ," total, ",(string count confident)," at confidence>=0.5)";

exit 0
