# CLA-408 README addendum (main thread, written after the packaging fork)

## Correction to README defect D1

README D1 says the graded 570-leg panel has no team-code collision. **It does.** `jq -r '.tm' rec_legs_feat2.jsonl | sort | uniq -c` shows `GBC` (2), `NOC` (3) and `TBC` (1). These are Christian Watson, Chris Olave and Chris Godwin, whose first initial follows a two-letter team code. All 6 legs are unjoined (`f == null`): 5 NO, of which 3 hit, and 1 unpriced YES win. The report's YES contrasts, price cells and veto counts move by at most one leg. Fix: accept a 3-letter prefix only if it equals one of the two team codes in the game string (see `s1_prebet_lint_fixed.jq`), then re-run P-join onward.

## Extra passes run by the main thread after the fork started

### PX1. Placement timing (needs the CLA-407 extract)
```
jq -s -c '<timing cells program>' research/claude_architect/reports/CLA-407_scripts/dec_nfl_legs_v2.jsonl > timing_cells_cla407.json
```
This program selects receiving ticket-legs (`.t` matches `^KXNFLREC`, `.o` hit or miss), groups them by `[.s, .timing]`, and reports ticket-legs, unique tickers, misses, hit rate, mean ask and median `lead_h`. It also gives unique YES legs by timing, and *PROT YES with ask 0.90+ by timing. The output is saved in `timing_cells_cla407.json`.

### PX2. Placement timing contrast, game-clustered
The program is the one-line jq shown in the session. It takes unique priced YES receiving legs, PRE or LIVE, sets e = y − ask, and computes LIVE minus PRE with the cluster key `(.d|tostring)+.g`. The output is saved in `timing_contrast.json`: LIVE 23 legs over 5 games, hit 0.609, gap −0.236; PRE 60 legs, hit 0.733, gap −0.108; difference −0.128, SE 0.161, t −0.8.

### PX3. Dec 27 receipt price lint
`grep '"event": *"combo_fill"' data/real_kalshi_combos.jsonl | jq -c 'select(.event == "combo_fill" and slate_date == 2026-12-27) | {tag, stake, n_legs, l: legs[] {tk, side, ask}}' | jq -s` gives prices only, with no outcome fields. Results: 28 tickets, $80.88; 20 with receiving legs; 92 ticket-legs on 26 unique legs; 9 unique (31 ticket-legs) under 0.90, on tickets carrying $22.06. This pass used the defective team split; see README D1 for the corrected per-ticket team-game distribution.
