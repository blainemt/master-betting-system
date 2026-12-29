# CLA-504 scripts and outputs: cross-sport transfer of first-read target share

Research only. Everything here was produced with inline `jq` (Python, `--slurpfile` and `tee` were refused in this runner). No SQLite database was opened, and no results from games on or after Dec 27, 2026 were read.

| File | Rows | What it is |
|---|---|---|
| `nba_legs_rank504.jsonl` | 10,685 | Priced Kalshi NBA player legs (Dec 3–25; CLA-501 `nba_legs501.jsonl`) joined to the player's **strict as-of usage rank** on his team. 10,330 matched (96.7%); 355 are unmatched tickers with position suffixes (e.g. `DETIJOESF`). |
| `res_nba_rank_cells.jsonl` | 24 | Hit rate vs `cp` by side (yes/no) × floor (80/85/90c) × rank bucket (`r1-2`, `r3-5`, `r6+`, `na`), with game-clustered z and Brier. |
| `res_ncaaf_target_share_persistence.json` | 1 | NCAAF as-of target share (previous ≤4 team games) vs same-game share: correlation, R², rank-1 retention, P(≥3 / ≥5 targets) by as-of rank. |
| `first_read_share_xsport.py` | — | Unexecuted Python reference port of the shadow feature (report §7). Never run. |

## Definitions

- **NBA usage unit** `u = FGA + 0.44·FTA + TOV` from the ESPN box (`CLA-501_scripts/nba_box501.jsonl`, Oct 20 – Dec 25).
- **Strict as-of rank**: cutoff = `leg date + "T12:00Z"` (04:00 PT on the slate date, before any tip). Take the team's last 8 games with `ts < cutoff`; sum `u` per player over those 8 games and divide by the team total. Rank descending. A player who missed games is ranked on his total, not his per-game rate, so missing games pushes him down (same choice as CLA-318 `rk8`).
- **Name join**: box name → first initial + remaining tokens, letters only, suffixes (JR, SR, II, III, IV) dropped; matched when the ticker player token (digits stripped) ends with that key; longest key wins.
- **NHL**: `CLA-340_scripts/legs340.jsonl` (2,427 graded `KXNHLPTS` legs, Dec 3–26) with strictly prior `f.ppshare` (share of team power-play time on ice).
- **NCAAF**: `CLA-500_scripts/cfb_rg.jsonl` (receiver-game targets `t`, Oct 27 – Dec 26). As-of share = receiver targets / team targets over the team's previous ≤4 games; only team-games with ≥3 prior games and ≥15 targets.

## jq programs as run

NBA join (abbreviated header; full program in the report appendix):

```
jq -s -c 'def nk: ...; (map(select(.p))) as $box | ... ' CLA-501_scripts/nba_box501.jsonl CLA-501_scripts/nba_legs501.jsonl > CLA-504_scripts/nba_legs_rank504.jsonl
```

Game-clustered z: `sum(hit − cp) / sqrt( sum over games g of (sum_{legs in g}(hit − cp))² )`.
