**Full archive notes.** Event files and day manifests described here are distributed separately. This repository uses the reduced masks. See the project README.

# Independent input metadata

The full set of inputs for offline reproduction is in this directory. The URLs and status of every attempted day are in `days.csv`. A missing or incomplete page is missing data. The 102 retained rendered pages are a convenience sample of 236 channel-days in January and February 2025. Archive completeness, cross-day identity and independence of people are unknown. Only the archive, dates and model fitting process are separated from the earlier Ubuntu data.

## From archive pages to opportunities

We retrieved public daily log pages using a web text renderer. The archived parser in `validation/parse.mjs` received the source label, date and numbered rendering. The daily record formats are ISO time followed by a nickname in angle brackets and a message for Core, `sender | message | HH:MM` for both OpenDev channels and `HH:MM | <sender> | message` for WHATWG. Service accounts are filtered by the explicit names in the script. We count a leading addressee followed by a colon or comma and a space or end of line, requiring the addressee to appear as a sender on the same date. This is a proxy for an opportunity in that direction. It can miss implicit replies and can include non-conversational posts. Multiline quotes and unmatched senders are omitted.

The rendering supplied a line count of the form `Total lines: N` followed by one line per numbered record from `L0: ...` to `L(N-1): ...` including non-message lines. The parser rejects incomplete sequences. A complete rendering does not prove the underlying log has no gaps. For an optional reconstruction with Node.js 18 or later, place the numbered renderings for all complete entries in a separate folder named by source and date, for example `Core-2025-01-01.txt`. From the project root run

```sh
node validation/check_parser.mjs
node validation/rebuild.mjs /path/to/renderings > rebuilt.csv
```

This checks all counts and the event table. Page updates, archive access, whitespace and renderer differences can change the result. The original posts and full renderings are excluded. The extraction can be checked on artificial examples without the pages. Every experiment runs directly from the released metadata.

`events.csv` stores minute of day in archive time, an unordered pair number reset each source-day, sender side (zero for the first observed direction), and whether the target had already posted. Dates and minutes could still be linked to public logs. Treat the records as pseudonymous. Do not try to identify participants. Check institutional and source requirements before redistributing. The main replay uses the first eligible event per source, date and pair, discards its entire minute and censors windows ending after midnight. The additional prior-post filter is applied before selecting the first event. Source-specific directions are real address timings. Link outcomes are simulated.

## Separate wireless loss series

`roaming.csv` records the per-interval aggregate UDP lost and total counts from the iPerf output in [Galperin's Wi-Fi roaming report](https://habr.com/en/articles/315788/). Read the interval bounds and lost/total fields from the three-stream SUM rows in order. Exclude the whole-run summary and individual streams. There are 101 one-second intervals and one final partial interval, totalling 1,494 losses among 63,964 datagrams. The function `measured_blocks` checks these totals and uses the first three full 32-interval blocks. Each block is crossed with all external two-minute windows by slot index. The two clocks do not coincide. Independent data and ACK losses are modeled at the same measured rate. This is a sensitivity analysis of separately measured loss, with no joint message and packet capture.

For an optional check from the rendered report with one SUM record per line, run these commands from the project root.

```sh
python3 validation/roaming.py /path/to/rendered-report.txt > rebuilt_loss.csv
diff --strip-trailing-cr data/external/roaming.csv rebuilt_loss.csv
```
