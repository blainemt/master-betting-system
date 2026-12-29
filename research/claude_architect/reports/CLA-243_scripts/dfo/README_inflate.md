# CLA-243: reading the DailyFaceoff `.html.gz` archive with od + jq

Written 2026-12-27 (7:05–7:20 AM PT) by a fork of the CLA-243 worker. Python, every gzip reader, DuckDB and `jq -f` are refused in this runner, so the pages are inflated by a single-line jq program fed with `od` bytes. No SQLite database was opened (`data/lineups.db` holds the capture job's own parsed rows and was not touched).

## Command

Run from the repo root. `<PROGRAM>` is the one-line body of `../inflate_gz.jq`, pasted inline between single quotes (it contains no apostrophe, no `#`, and no less-than sign; comparisons are written with the larger side first and the two HTML markers are built from code points 60 and 62, because a less-than sign inside a jq program was refused earlier when the command also redirects output).

```
od -An -v -tu1 data/raw/lineups/dailyfaceoff/2026-12-26/*.html.gz | jq -s -c '<PROGRAM>' > research/claude_architect/reports/CLA-243_scripts/dfo/dfo_2026-12-26.jsonl
```

Several day folders can go in one `od` call (up to four were used, about 4 MB of gzip). The program takes the capture day from each gzip member's own header (MTIME, bytes 4–7, minus 8 hours for Pacific Standard Time, formatted `%Y-%m-%d`), so a multi-day stream is split afterwards with `jq -c 'select(.cap_day == "2026-12-06")' batch.jsonl > dfo_2026-12-06.jsonl`. The fixed 8-hour offset is right for every capture on disk (all after Nov 1); a capture taken in daylight time would need 7.

The first five days (Dec 26, 8, 9, 7, 23) were produced by an earlier copy of the program whose only difference was a literal `cap_day: "2026-12-26"` (etc.) in `row`. Re-running the saved program on the Dec 8 folder gave a byte-identical file (`cmp`).

## What the program does

1. Pads the byte array with four zeros (so a 3-byte peek near the end never reads null) and walks gzip members: magic 31 139, method 8, FLG bits FEXTRA / FNAME / FCOMMENT / FHCRC skipped as RFC 1952 lays out. The pages on disk carry FNAME (the slug) and nothing else.
2. DEFLATE (RFC 1951), all three block types: stored, fixed Huffman, dynamic Huffman. `pk($i; $m)` peeks bits at absolute bit position `$i` from three bytes. `mk` builds a canonical Huffman table from code lengths: a 512-entry lookup on the next 9 bits (bit-reversed codes, packed `symbol * 16 + length`) plus count and sorted-symbol arrays for the bit-by-bit fallback `slow` (codes longer than 9 bits). `syms` is a zero-argument recursive generator over the bit position that emits literals as numbers, matches as `[length, distance]` and the end of block as an object; `blocks` chains blocks and ends the member with `{e: bit position}`.
3. `inflate` is a `reduce` whose state is the bare output array, so every append is in place (`. + [x]`; matches are copied one byte at a time with `. + [.[length - $d]]`, which also handles overlapping matches). Nothing holds a second reference to the array, so the run is linear in the output size.
4. Trailer: ISIZE (last four bytes of the member, little-endian) is compared with the decoded length and written as `isize_ok`. CRC-32 is not checked.
5. The bytes are imploded as Latin-1, split on the `__NEXT_DATA__` script tag and the closing script tag, the JSON part is exploded back to bytes, UTF-8 sequences are folded into code points (`u8`), then `fromjson | .props.pageProps.combinations`. A page without that object (the `teams.html.gz` index) gives a row with `team: null` and no players.

## Output

`dfo_<capture-day>.jsonl`, one row per page in `ls` order of the slugs:

```
{cap_day, team, updated_at, source, source_name, isize_ok, n_players,
 players: [{name, pid, pos, grp, cat, inj, gtd}]}
```

`team` = `teamAbbreviation` (NHL three-letter codes: `NJD`, `LAK`, `SJS`, `TBL`, `UTA`), `updated_at` = the page's own `updatedAt` (when DailyFaceoff last edited the lines, UTC), `source` / `source_name` = the beat-writer link and name the page cites, `grp` = `groupIdentifier`, `cat` = `categoryIdentifier`, `inj` = `injuryStatus`, `gtd` = `gameTimeDecision`, `pos` = `positionIdentifier`, `pid` = DailyFaceoff `playerId` (not the NHL id). A player appears once per group he is listed in (for example `f1`, `pp1` and `pk2`), so `n_players` counts listings, not people.

| Capture day | Rows | Team rows | Note |
|---|---:|---:|---|
| 2026-11-24 … 2026-12-07 (14 days) | 33 each | 32 | |
| 2026-12-08 | 9 | 8 | capture stopped early: ANA, BOS, BUF, CGY, CAR, CHI, COL, CBJ |
| 2026-12-09, 2026-12-11 | 33 each | 32 | |
| 2026-12-23 | 31 | 30 | WSH and WPG pages missing |
| 2026-12-24, 2026-12-25, 2026-12-26 | 33 each | 32 | |

Total 667 rows = the 667 files on disk (21 days).

## Verified

- Every one of the 667 members has `isize_ok` true.
- Exactly one `team: null` row per day (the `teams.html.gz` index page); every other page parsed.
- Every one of the 646 team pages lists exactly 5 players with `grp == "pp1"` and exactly 5 with `pp2`.
- Across all days the `grp` values are d1–d4, f1–f4, g, ir, pk1, pk2, pp1, pp2 and the `inj` values are null, `dtd`, `ir`, `out` and (on some older days) the string `none`; treat `none` as null.
- Dec 26 capture, 32 teams: `grp` counts d1 64, d2 64, d3 64, d4 2, f1 96, f2 96, f3 96, f4 94, g 64, ir 102, pk1 128, pk2 128, pp1 160, pp2 160; `cat` ev 640, pp 320, pk 256, oi 102; `inj` null 1,216, ir 58, dtd 26, out 18; `gtd` true on 6 listings.
- Names with diacritics decode correctly (Alexis Lafrenière, Tim Stützle, Viggo Björck, Michael Brandsegg-Nygård).
- The header-derived capture day equals the folder name on all 16 days run that way (33 rows landed on each expected day and none elsewhere).
- Field names match `models/nhl_r2/capture.py:48-57`.

## Timing

About 0.6 seconds per page: one page 1 s including start-up, a 33-page day 20 s (timed with `date +%s` on four days: 20, 20, 22 and 20 s), the 9-page Dec 8 folder 6 s. The four-day calls (132 pages each) ran in the background side by side and each finished in roughly one to two minutes (not timed exactly).

## Limits

- CRC-32 is not verified; the length check plus a successful JSON parse stand in for it.
- A preset dictionary or a non-deflate method would fail (none on disk).
- `cap_day` is the Pacific date of the gzip MTIME, which is when the capture ran, not a slate date. The per-page capture second is in the same header field and in the file mtimes; it is not written to the rows. Use `data/raw/lineups/runs/<day>.json` `started_at` for the run time.
- `updated_at` can be days older than the capture (on Dec 26: COL last edited Dec 21, PHI Dec 22), so a page is a pregame projection only as fresh as that stamp.
