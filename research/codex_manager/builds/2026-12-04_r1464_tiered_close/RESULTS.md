# R1464 2026-27 close-benchmark audit

Paper only. This is a **benchmark audit**, not a new look. The family `nba|game_winner|elo_form_rest_travel_oppadj` remains **EXHAUSTED / CLOSED**. Frozen candidate predictions from `research/codex_manager/builds/2026-12-04_r1464_202627/predictions.csv` were not changed or refit.

Asked by Blindspots pass 76 (`research/blindspots/2026-12-04_espn-posttip-close-is-real-close.md`, commit `9cb63b413`). Official tiered closes come from Data Guardian's published three-tier file (`research/data_guardian/close_three_tier_nba_2026-27.csv`, commit `d0b6ad36a`; `close_select` is commit `651d97174`). Databases were opened read-only (`sqlite` URI `mode=ro&immutable=1`).

## Rule

Pass bar: candidate minus benchmark log loss < 0 with a paired-game 95% percentile CI excluding 0 (B=2000, seed=202627). No Holm adjustment. The original look used B=10,000 and Bonferroni simultaneous limits after Holm over two tests; its published CI is therefore slightly wider.

**If the candidate beats close_select but not (a) or (b), that is not an edge.**

Official three-tier close, per game (Data Guardian `close_three_tier.py`):

- **(a)** recorder Pinnacle, else FanDuel: the latest moneyline row at or before tip **and within 30 minutes**
- **(b)** otherwise the ESPN post-tip `espn_field==close` moneyline, de-vigged
- **(c)** otherwise `close_select` (last close-tagged fetch at or before tip), flagged stale

## Tier counts (of 310 frozen games)

| tier | n | share |
|---|---:|---:|
| (a) recorder within 30 min of tip (Pinnacle then FanDuel) | 165 | 53.2% |
| &nbsp;&nbsp;of which Pinnacle | 165 | |
| &nbsp;&nbsp;of which FanDuel fallback | 0 | |
| (b) ESPN post-tip close | 145 | 46.8% |
| (c) close_select stale fallback | 0 | 0.0% |
| none | 0 | 0.0% |
| **used in tiered benchmark** | **310** | |

On Data Guardian's full 324-game universe the counts are 177 (a) / 145 (b) / 2 (c). The 2 tier-(c) games are tonight's not-yet-tipped Dec 4 games. Of the 14 games not in this frozen 310, 12 are already played (9 on Nov 6 and 3 on Dec 3, all tier (a)) and 2 are those tonight games. The frozen 310 therefore has 165 (a) and 145 (b), and (c) is unused. All 165 official (a) rows are Pinnacle; 136 have lead ≤ 15 minutes.

Minutes before tip on the official close (`lead_min`; negative = after tip):

- official (a): n=165 min=0.02 p25=1.55 median=5.28 p75=13.19 p90=23.18 max=27.25
- official (b): n=145 min=-11168.5 p25=-4088.5 median=-2841.2 p75=-2808.8 p90=-2701.8 max=-2631.2
- close_select alone: n=215 min=5.1 p25=43.8 median=72.1 p75=178.1 p90=312.0 max=610.8

The close_select subset drops **95 of 310** games (215 remain). Its median lead is 72.1 minutes before tip, the same median Data Guardian reported on the full pregame set.

## Comparison with a first-pass tiering (no 30-min cut)

A first pass used the last pregame Pinnacle/FanDuel row with no 30-minute requirement (244 (a) / 66 (b) / 0 (c) on the frozen 310). Against the official CSV:

- **79** games differ in tier label, and **all 79** are first-pass recorder rows with lead > 30 minutes that the official rule correctly places in (b).
- **0** unexpected mismatches (no official (a) was missed; no first-pass within-30 (a) was rejected).
- On the 165 games both call (a), de-vigged home p and American prices agree to machine precision, and `fetched_at` agrees to the second.
- On the 66 games both call (b), p agrees to machine precision.
- On the 79 rule-difference games, the official (b) price matches this audit's own ESPN post-tip close to machine precision.

The scores below use the official CSV, not the first-pass labels.

## Scores

ΔLL is candidate log loss minus benchmark log loss. Positive means the candidate is worse than the close. Candidate log loss is recomputed on the same games as that benchmark.

| benchmark | n | candidate LL | benchmark LL | ΔLL | 95% CI | verdict | flipped from original FAIL? |
|---|---:|---:|---:|---:|---|---|---|
| 1. Original de-vigged DK close | 310 | 0.62336 | 0.59929 | +0.02407 | [-0.0007, +0.0493] | **FAIL** | no |
| 2. Official tiered close (a then b then c) | 310 | 0.62336 | 0.59804 | +0.02532 | [-0.0002, +0.0526] | **FAIL** | no |
| 3. close_select alone | 215 | 0.64726 | 0.61248 | +0.03478 | [+0.0062, +0.0641] | **FAIL** | no |
| 4. Official tier (a) only (within 30 min) | 165 | 0.62355 | 0.58499 | +0.03856 | [+0.0017, +0.0763] | **FAIL** | no |

Sanity: the frozen sample recomputes to candidate LL 0.62336 and DK LL 0.59929, matching the published 0.62336 / 0.59929 exactly.

The original published CI was [-0.0049, +0.0544] (B=10,000, Bonferroni/Holm). The audit's unadjusted 95% CI on the same DK comparison is tighter, [-0.0007, +0.0493], and still includes 0.

## Verdict

**No verdict flips.** All four comparisons are FAIL, same as the original DK look. The candidate does not beat close_select, the official tiered close, or the official recorder-only (within 30 min) close. The false-edge pattern (beats close_select but not (a) or (b)) did not occur.

Edge-rule check: beats close_select alone? False; beats official tiered close? False; beats official (a) only? False. **No promotion.** This audit does not reopen the NBA game-winner family and does not change the original look's fail.

Files: `results.json`, `games.csv`, `score_tiered.py`. Ledger: `research/codex_manager/look_ledger/NBA_R1464_202627_TIERED_CLOSE_AUDIT.jsonl`.
