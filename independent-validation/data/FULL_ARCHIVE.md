**Full archive notes.** Event files and day manifests described here are distributed separately. This repository uses the reduced masks. See the project README.

# Public message timing input

`days.csv` lists 21 daily pages from the [Ubuntu IRC archive](https://irclogs.ubuntu.com/2024/). These are public group-channel logs. The retrieval attempted the dates January 1 through April 30, 2024. Complete rendered text available to the extraction procedure covered 12 January dates, five February dates and four April dates. Availability and selection can change over time. Missing dates are outside the sample and must never be interpreted as days of zero traffic.

`addresses.csv` contains 1,301 directed address events from 5,938 parsed timestamped posts. The columns are date in archive order, minute of day, an integer identifier for an unordered pair of lowercased names, and a side flag. The first observed sender of the pair has side 0. The first sender on each included day defines that day's forward direction. The mapping to usernames, raw conversation text and nicknames is excluded. These are pseudonymous records. Dates and times can still be linked to public posts. Avoid reidentification, contact or profiling. Evaluate applicable archive terms, research ethics and institutional review requirements before redistributing derived data.

## Rebuild or inspect the extraction

The archive contains the entire input needed for the replay. To reconstruct events independently, use the URLs in `days.csv` and save one UTF-8 text file named YYYY-MM-DD.txt per listed day. Supply rendered records on individual lines in `nickname | message | HH:MM` form or IRC text records in `[HH:MM] <nickname> message` form. Use original record order. No network downloader runs automatically. From the project root run

```sh
python3 source/extract_metadata.py /path/to/daily/text > reconstructed.csv
```

The script prints warnings if per-date event counts change. Archive edits, differences between text and rendered logs, nickname characters and line wrapping can affect reconstruction. The included reference table was produced from rendered log pages. The extractor lowercases sender and target, limits them to a simple ASCII nickname class, requires the recipient to post on the same day and discards self-addresses and a small explicit list of bot names. It retains only a leading address followed by a colon or comma and space or end of line. This is a conservative proxy for directional opportunities. It omits unaddressed and implicit replies. The same-day recipient rule is retrospective and may favor active participants.

The principal split uses 32 bins of two minutes after the trigger minute, one trigger per pair and date. Midnight censoring leaves 423 complete windows. The first 250 come from January. Three later windows overlap pairs seen in January and are excluded. The remaining 170 windows cover 167 pairs and nine dates. The one- and five-minute variants reapply the same censoring procedure. The controller observes only the current carrier. Delivery, regime switches and losses are simulated. No private chat content, measured packet losses, real end-to-end refreshes or simultaneous channel-quality measurements are available here.
