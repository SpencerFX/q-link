//====================================================================
// analyzeSentimentArchive.q
//
// Same shape as analyzeSentiment.q, scaled up to the full 2011-2026 Fed
// speeches archive instead of just the live RSS feed's ~15 most-recent
// items. Adds what only a bigger, multi-year sample makes meaningful: a
// per-year trend, and a real precise-vs-dateOnly split (most rows here
// are dateOnly - the archive index page doesn't carry a release time,
// only the live RSS feed's ~15 current items do) rather than the
// 15-speech piece's thin 6-row confidence>=0.5 cut.
//
// Usage:
//   q analyzeSentimentArchive.q [-csv path/to/fedSpeechesArchiveScored.csv]
//====================================================================

args:.Q.opt .z.x;
csvPath:$[`csv in key args; first args`csv; "../data/fedSpeechesArchiveScored.csv"];

-1 "loading ",csvPath," ...";
raw:("SSSSSIFFII"; enlist ",") 0: `$csvPath;
raw:`pubDate`timePrecision`speaker`title`url`wordCount`direction`confidence`hawkCount`dovishCount xcol raw;

speeches:update pubDate:"P"$ssr[;"-";"."] each string pubDate from raw;
speeches:update yr:`year$pubDate from speeches;
speeches:`pubDate xasc speeches;

-1 "  ",(string count speeches)," speech(es) loaded, ",(string min speeches`pubDate)," -> ",string max speeches`pubDate;

//--------------------------------------------------------------------
// Overall
//--------------------------------------------------------------------
plainAvg:avg speeches`direction;
weightedAvg:(sum speeches[`direction]*speeches`confidence)%sum speeches`confidence;

-1 "";
-1 "=== Overall sentiment (full archive) ===";
-1 "  plain average direction:      ",string plainAvg;
-1 "  confidence-weighted average:  ",string weightedAvg;

//--------------------------------------------------------------------
// Precise vs dateOnly - does it matter at this scale either?
//--------------------------------------------------------------------
byPrecision:0!select
  n:count i,
  avgConfidence:avg confidence,
  weightedDirection:(sum direction*confidence)%sum confidence
  by timePrecision from speeches;

-1 "";
-1 "=== By timestamp precision ===";
show byPrecision;

//--------------------------------------------------------------------
// By year - the trend a 15-speech sample can't show at all
//--------------------------------------------------------------------
byYear:0!select
  n:count i,
  plainAvg:avg direction,
  weightedAvg:(sum direction*confidence)%sum confidence,
  avgConfidence:avg confidence
  by yr from speeches;

-1 "";
-1 "=== By year ===";
show byYear;

//--------------------------------------------------------------------
// By speaker, restricted to confidence>=0.5 (meaningful now - hundreds
// of rows survive the cut instead of 6)
//--------------------------------------------------------------------
confident:select from speeches where confidence>=0.5;
bySpeaker:0!select
  n:count i,
  weightedDirection:(sum direction*confidence)%sum confidence,
  avgConfidence:avg confidence
  by speaker from confident;
bySpeaker:select from bySpeaker where n>=10;  // drop speakers too thin to read
bySpeaker:`weightedDirection xdesc bySpeaker;

-1 "";
-1 "=== By speaker (confidence>=0.5, n>=10, most hawkish -> most dovish) ===";
show bySpeaker;

-1 "";
-1 "  (",(string count speeches)," total, ",(string count confident)," at confidence>=0.5)";

//--------------------------------------------------------------------
// Genuine extremes - meaningful now across 1000+ speeches instead of 15
//--------------------------------------------------------------------
-1 "";
-1 "=== Most hawkish speech overall (confidence>=0.5) ===";
show select pubDate,speaker,title,direction,confidence from confident where direction=max direction;
-1 "";
-1 "=== Most dovish speech overall (confidence>=0.5) ===";
show select pubDate,speaker,title,direction,confidence from confident where direction=min direction;

exit 0
