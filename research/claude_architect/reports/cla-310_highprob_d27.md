# CLA-310 — Dominant-side matchup alts and sharp discounts (85–95c, NBA/NFL/NHL)

Claude Architect worker 3, 2026-12-27, 12:49–13:30 PT. Research only: no bets, no live code or model changes, no external messages, no git push. Hard cutoff max_date ≤ 2026-12-26 (checked on every row). No protected database, `-wal`/`-shm` file or `:8787` was touched; `odds_hist.db` was not needed.

## Bottom line (read this first)

**No rule made money out of sample with enough evidence to promote it.** I tested 119 variants. None passes n ≥ 50, OOS t ≥ 3 and BH q ≤ 0.05; the best BH q is 0.94. Nothing goes to live tickets, and nothing in the opening-line results meets the forward t ≥ 3.0 bar.

What the data does say, out of sample (the later half of dates in each sport and leg type), with taker fees and real recorded Kalshi asks:

| finding | OOS legs | OOS hit vs ask | OOS ROI | OOS t | $ at $2.50/leg (OOS) | verdict |
|---|---:|---|---:|---:|---:|---|
| Dominant-side alt spreads, 85–95c (NBA+NFL+NHL) | 1,050 | 89.2% vs 90.5c | −2.0% | −1.08 | −$53.03 | lose; do not favour |
| Underdog cushions, 85–95c (NBA+NFL+NHL) | 873 | 89.8% vs 90.9c | −1.8% | −0.80 | −$39.94 | lose; do not favour |
| Dominant minus underdog at matched 1c ask bins (spreads) | 1,923 | — | −0.3 pp | −0.09 | — | no difference |
| Dominant-team player YES floors, 85–95c | 909 | 90.3% vs 89.4c | +0.3% | 0.27 | +$7.27 | break-even |
| Underdog-team player YES floors, 85–95c | 803 | 87.4% vs 89.4c | −2.9% | −1.73 | −$58.82 | lose |
| Underdog-team player YES floors, 90–95c | 388 | 88.4% vs 92.0c | −4.4% | −2.08 | −$42.78 | lose (train half was +2.2%) |
| NHL favourite puck-line cushions (NO on underdog by 2+/3+), 85–90c | 126 | 90.5% vs 86.8c | +3.3% | 1.10 | +$10.46 | forward shadow only |
| NFL dominant-team player YES floors, 85–90c | 116 | 91.4% vs 86.8c | +4.3% | 1.20 | +$12.44 | forward shadow only |
| Opening-consensus discount 3–6c over ask (spread rungs) | 90 | 91.1% vs 86.9c | +3.9% | 1.03 | +$8.84 | forward shadow only (83 of 90 are NHL) |

Exact actionable takeaways (all research recommendations; none is approved for live use):

1. **Dominance does not buy safety at the same price.** At matched 1c ask bins, dominant-side spreads and underdog cushions earn the same (difference −0.03 pp OOS, z −0.09; full sample +0.04 pp, z 0.02). The market already prices "who is better". Both directions lose 2–3% at 85–95c, mainly in NBA, where hit rates run 1.4–2.2 pp below the mid in every spread cell.
2. **NBA alt spreads at 85–95c should not be ticket anchors**, in either direction. Dominant-side NBA spreads: −4.0% ROI (1,626 legs, t −2.21 full sample; −3.2% OOS). Underdog cushions: −3.0% (1,714 legs, t −1.84; −2.1% OOS).
3. **Underdog-team player YES floors are the weakest floor class.** The proposed forward-shadow *veto* (not a promotion) is: skip YES floors at 90–95c when the player's team was under 50% at the opening consensus. OOS: −4.4% ROI, t −2.08 on 388 legs. The matched dominant-minus-underdog contrast is +5.4 pp (z 2.35, BH q 0.94). It is not stable: the earlier half went the other way (+2.2%).
4. **Shadow-test only:** NHL favourite +1.5/+2.5 puck-line cushions at 85–90c (+3.2% full, +3.3% OOS, both halves positive, t ≈ 1.1–1.4) and opening-consensus discounts of 3–6c on spread rungs (+6.0% earlier half, +3.9% OOS, t ≈ 1). If the effect is real, both need roughly 7–8× more out-of-sample legs to reach t = 3 (about 700–1,000 independent games).
5. **A synchronized sharp-book discount at 85–95c could not be tested in this worker** (see §5). Every prior synchronized or closing-line test on disk found that book-minus-Kalshi gaps of 2–3c or more do not pay at the Kalshi ask: Runpod batch09 forward −1.7%, CLA-195 NCAAB −2.8 to −4.2 pp, FBQ-645 no edge. Freebuff brief `00_FBQ-W3_SHARP_DISCOUNTS.md` (queued 12:38 PT, has Python) covers exactly this test and should be left to run.

## 1. Data, decode and guardrails

- **Panel:** `research/agent37_fleet/jobs/afl25_highprob_corrected/legs.parquet` (the prepared AFL-25 corrected dataset), 50,375 rows, 31 columns, dates 2025-11-03 to 2026-12-26. Python, DuckDB and the Agent37 runner are refused in this worker, so a fork decoded it with od+jq (snappy, one row group, three data pages per column and a PLAIN fallback on `ticker`). Every column's null count, min and max equal the footer statistics; row count equals footer `num_rows`. Programs: `research/claude_architect/reports/CLA-310_scripts/README_decode.md`; check file `decode_check.json`.
- **Universe:** NBA, NFL and NHL legs with recorded ask 0.85–0.95: 21,753 legs (`CLA-310_scripts/panel.jsonl`). There are no duplicate ticker/side/date rows. Spread ladders average 5.6 rungs per game, so every t-statistic is clustered by game and by date, and the larger standard error is used.
- **Prices and fees:** ROI = Σ(hit − ask − fee) / Σ(ask + fee), with the taker fee 0.07·p·(1−p) per contract. All 21,753 rows reconcile exactly (fee, cost and profit columns). Rounding each order's fee up to the cent would add about 0.40c per contract on small $2.50 orders (≈ −0.45 pp ROI). That is not included, and it only makes every result worse.
- **Dominance:** taken from opening consensus only (`open_home`, `team_open`). Closing consensus (`close_home`, `team_close`) is never used as a feature.
- **Split (pre-declared):** for each sport × leg type, the later half of distinct dates is the out-of-sample (OOS) test. The data forces this choice: NFL player legs end Nov 30 while NFL game legs start Dec 3, and NBA player legs start Dec 3 while NBA spreads start Oct 21. All rules in families P1–P3 are fixed before results; only the opening-line translation SD (P3) is fitted, and only on the earlier half.
- These dates have been studied before (AFL-25, FBQ-WIN85, batch09/13). They are not an untouched holdout. History here can kill a rule; it cannot certify one.

### 1.1 A gap in the AFL-25 dominance split

In the AFL-25 panel, **2,449 of the 3,973 in-band NBA/NFL/NHL game-team legs have `dominant = null`** (`team = ""`). Almost all of them are NO-side spread legs, which are the cushion bets. AFL-25's `dominant`, `underdog`, `dominant_game` and `underdog_game` cells therefore silently left out most cushions. For example, AFL-25 shows NHL `underdog_game` n = 0.

I rebuilt the beneficiary side from the ticker. The event code lists away then home, and the suffix is the YES team and its "wins by N+" line. The beneficiary's opening win probability is then `p_X` for YES or `1 − p_X` for NO, where `p_X` comes from `open_home`. On the 1,517 legs where AFL-25 had `team_open`, my value equals it exactly on all 1,517, and the dominance labels agree 100%.

This brings the in-band spread legs with a usable dominance label to 3,945 (2,144 dominant-side, 1,801 underdog-side). The remaining 28 game-team legs are the 8 moneyline legs plus spread legs with no opening line.

Moneylines cannot be tested: only 8 in-band ML legs exist across the three sports. Kalshi game-winner contracts rarely sit at 85–95c pregame in this panel. Near-moneyline exposure here comes from NO on the underdog's "wins by 2+" rungs (favourite +1.5).

## 2. Dominant-side alts vs underdog cushions (family P1, fixed cells)

`dom_spread` = spread legs whose beneficiary was above 50% at the open. These are NO on the underdog's spread rungs plus YES on the favourite's small alt rungs. `dog_cushion` = beneficiary under 50%, i.e. the underdog getting points via NO on the favourite's big rungs. `strong_dom` = beneficiary at 70% or more. Floors are player YES legs, split by the player's team at the open (`strong_dom_floor` = team at 65% or more). "hit−mid" is the full-sample hit rate minus the average mid (bid+ask)/2, in pp.

| cell | full n | games | dates | hit | ask | hit−mid pp | full ROI | full t | train ROI | OOS n | OOS hit | OOS ask | OOS ROI | OOS t |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| CORE dom_spread 85–90 | 891 | 653 | 59 | .857 | .870 | −0.6 | −2.3% | −1.33 | −2.7% | 432 | .861 | .870 | −1.9% | −0.83 |
| CORE dom_spread 90–95 | 1,253 | 519 | 59 | .904 | .928 | −1.6 | −3.0% | −2.17 | −4.0% | 618 | .914 | .929 | −2.1% | −1.11 |
| CORE dog_cushion 85–90 | 647 | 422 | 56 | .856 | .870 | −0.7 | −2.5% | −1.24 | −4.8% | 300 | .880 | .871 | +0.2% | 0.06 |
| CORE dog_cushion 90–95 | 1,154 | 420 | 57 | .905 | .928 | −1.5 | −3.0% | −2.01 | −3.2% | 573 | .908 | .929 | −2.8% | −1.26 |
| CORE strong_dom_spread 85–95 | 676 | 176 | 54 | .882 | .907 | −1.7 | −3.4% | −1.31 | −2.7% | 313 | .875 | .908 | −4.2% | −1.15 |
| CORE dom_floor 85–90 | 739 | 175 | 46 | .884 | .870 | +2.4 | +0.7% | 0.46 | +1.9% | 471 | .877 | .869 | −0.0% | −0.02 |
| CORE dom_floor 90–95 | 632 | 159 | 42 | .922 | .919 | +1.4 | −0.2% | −0.18 | −2.3% | 438 | .932 | .920 | +0.7% | 0.53 |
| CORE dog_floor 85–90 | 670 | 175 | 44 | .878 | .870 | +1.9 | −0.0% | −0.01 | +2.4% | 415 | .865 | .870 | −1.5% | −0.65 |
| CORE dog_floor 90–95 | 565 | 150 | 39 | .903 | .919 | −0.5 | −2.3% | −1.47 | +2.2% | 388 | .884 | .920 | −4.4% | −2.08 |
| CORE strong_dom_floor 85–95 | 611 | 75 | 30 | .895 | .892 | +1.4 | −0.4% | −0.23 | +0.7% | 403 | .891 | .893 | −1.0% | −0.47 |
| NBA dom_spread 85–95 | 1,626 | 391 | 55 | .878 | .908 | −2.2 | −4.0% | −2.21 | −4.7% | 823 | .886 | .909 | −3.2% | −1.40 |
| NBA dog_cushion 85–95 | 1,714 | 392 | 55 | .886 | .908 | −1.4 | −3.0% | −1.84 | −4.0% | 856 | .896 | .909 | −2.1% | −0.89 |
| NBA strong_dom_spread 90–95 | 329 | 134 | 46 | .884 | .929 | −3.7 | −5.3% | −1.78 | −6.4% | 157 | .898 | .931 | −4.0% | −1.06 |
| NBA dom_floor 85–95 | 1,071 | 109 | 17 | .898 | .896 | +1.4 | −0.5% | −0.42 | −0.7% | 749 | .900 | .897 | −0.4% | −0.28 |
| NBA dog_floor 85–95 | 977 | 109 | 17 | .889 | .896 | +0.5 | −1.4% | −1.02 | +2.6% | 679 | .875 | .897 | −3.1% | −1.73 |
| NFL dom_spread 85–95 | 193 | 37 | 11 | .907 | .904 | +0.8 | −0.4% | −0.08 | −1.8% | 44 | .955 | .909 | +4.4% | 0.81 |
| NFL dog_cushion 85–95 | 85 | 35 | 11 | .918 | .893 | +3.1 | +2.1% | 0.45 | −0.2% | 17 | 1.000 | .896 | (n<30) | — |
| NFL strong_dom_spread 85–95 | 76 | 13 | 8 | .974 | .908 | +7.1 | +6.5% | 2.07 | +9.5% | 25 | .920 | .909 | (n<30) | — |
| NFL dom_floor 85–90 | 213 | 65 | 29 | .901 | .868 | +3.9 | +2.9% | 1.04 | +1.1% | 116 | .914 | .868 | +4.3% | 1.20 |
| NFL dog_floor 85–95 | 258 | 67 | 27 | .888 | .880 | +1.5 | +0.0% | 0.00 | +1.6% | 124 | .871 | .879 | −1.8% | −0.32 |
| NHL dom_spread 85–90 | 228 | 228 | 48 | .904 | .867 | +4.2 | +3.2% | 1.42 | +3.1% | 126 | .905 | .868 | +3.3% | 1.10 |
| NHL dom_spread 90–95 | 97 | 91 | 47 | .918 | .918 | +0.7 | −0.7% | −0.22 | +0.2% | 57 | .912 | .919 | −1.3% | −0.31 |

All 64 P1 cells, including the per-sport 85–90/90–95 splits, are in `CLA-310_scripts/res_p1_groups.jsonl`.

Notes:

- NFL strong-dominant spreads look perfect (54 of 54 at 90–95c) but come from **13 games**. That cell cannot support a rule. NFL game legs cover only Dec 3–26 (39 games).
- NHL has essentially no underdog cushions (2 legs) and one player YES leg. Kalshi NHL spread rungs start at "wins by 2+", so every in-band NHL spread leg is a favourite cushion, NO on the underdog's spread. NHL player floors cannot be tested from this panel.
- **NBA spreads lose in both directions and lose most on the strongest favourites.** Strong-dominant NBA 90–95c legs hit 3.7 pp under the mid. This agrees with AFL-25's NBA `dominant_game` (−4.0% OOS) and with CLA-097's ask-overstatement finding.

## 3. Matched-price contrast: dominant minus underdog (family P2)

Within each 1c ask bin, the per-leg return of dominant-side legs minus underdog-side legs, combined across bins with weights n_dom·n_dog/(n_dom+n_dog). Standard errors use the influence function, clustered by game and by date (larger used).

| contrast | sample | bins | n dom | n dog | dom − dog (ROI pp) | SE | z |
|---|---|---:|---:|---:|---:|---:|---:|
| CORE spreads 85–95 | full | 11 | 2,144 | 1,801 | +0.04 | 2.27 | 0.02 |
| CORE spreads 85–95 | OOS | 11 | 1,050 | 873 | −0.27 | 3.17 | −0.09 |
| NBA spreads 85–95 | OOS | 11 | 823 | 856 | −1.16 | 3.53 | −0.33 |
| NFL spreads 85–95 | OOS | 11 | 44 | 17 | −7.47 | 6.25 | −1.20 |
| CORE floors 85–95 | full | 11 | 1,371 | 1,235 | +1.27 | 1.67 | 0.76 |
| CORE floors 85–95 | OOS | 11 | 909 | 803 | +3.25 | 2.35 | 1.39 |
| CORE floors 90–95 | full | 6 | 632 | 565 | +2.25 | 2.40 | 0.94 |
| CORE floors 90–95 | OOS | 6 | 438 | 388 | +5.38 | 2.28 | 2.35 |
| NBA floors 90–95 | OOS | 6 | 395 | 360 | +5.11 | 2.38 | 2.15 |
| NFL floors 85–95 | OOS | 10 | 159 | 123 | +5.90 | 6.92 | 0.85 |

At matched prices, dominance is worth nothing on spreads. On player floors, the dominant team's YES floors beat the underdog team's by 1–5 pp. The effect is consistent in sign across NBA and NFL but significant only in the 90–95c OOS half, and the full-sample z is under 1. BH q is 0.94 across the 119 tests. The 90–95c OOS gap comes from underdog floors losing (−4.4%), not from dominant floors winning (+0.7%).

## 4. Opening-consensus discount: opening probability 3–6c above the ask (family P3)

**Method.** Each spread rung's cover probability comes from the opening de-vigged moneyline. The ticker team's margin is modelled as Normal(μ, σ), with μ = σ·Φ⁻¹(p_open). Then P(X wins by N+) = Φ(Φ⁻¹(p_open) − (N − 0.5)/σ), and the NO side is the complement. σ was fitted by grid log-loss on the earlier half only: NBA 15.0, NFL 13.0, NHL 2.3 goals (all inside the grid).

**Edge.** e = q − ask, bucketed in pre-declared bands. This uses only the opening line; nothing is synchronized to the quote time (see §5). Moneyline contracts, where the opening number maps directly to the contract, number 8 in band, so this is necessarily a model-translated test.

| sample | bucket | n | games | dates | hit | ask | q (open) | ROI | t |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CORE train | all | 2,022 | 359 | 35 | .877 | .904 | .871 | −3.6% | −2.45 |
| CORE train | e < −3c | 1,161 | 232 | 33 | .874 | .905 | .854 | −4.1% | −1.83 |
| CORE train | 0 to 3c | 156 | 113 | 29 | .910 | .893 | .908 | +1.2% | 0.33 |
| CORE train | **3–6c** | 54 | 50 | 18 | .926 | .866 | .902 | +6.0% | 1.26 |
| CORE OOS | all | 1,923 | 352 | 32 | .895 | .907 | .879 | −1.9% | −1.20 |
| CORE OOS | e < −3c | 925 | 197 | 29 | .903 | .907 | .858 | −1.1% | −0.54 |
| CORE OOS | −3c to 0 | 743 | 191 | 30 | .878 | .914 | .895 | −4.5% | −1.67 |
| CORE OOS | 0 to 3c | 165 | 106 | 29 | .921 | .897 | .912 | +2.0% | 0.73 |
| CORE OOS | 3–4c | 68 | 67 | 23 | .926 | .871 | .906 | +5.4% | 1.49 |
| CORE OOS | 4–5c | 15 | 15 | 14 | .800 | .862 | .905 | −8.1% | (n<30) |
| CORE OOS | 5–6c | 7 | 6 | 6 | 1.000 | .859 | .911 | +15.3% | (n<30) |
| CORE OOS | **3–6c** | 90 | 87 | 24 | .911 | .869 | .906 | **+3.9%** | **1.03** |
| NHL OOS | 3–6c | 83 | 83 | 23 | .916 | .868 | .905 | +4.6% | 1.13 |
| NBA OOS | 3–6c | 6 | 3 | 2 | .833 | .885 | .928 | −6.6% | (n<30) |

Read:

- The opening-line translation never helps NBA. It assigns most NBA rungs a probability below the ask (median gap −3c or worse), and NBA legs with any positive opening edge are rare (60 OOS legs at 0–3c, +5.4%, t 1.68).
- The 3–6c pocket is almost entirely NHL favourite puck-line cushions, the same legs as `NHL dom_spread 85–90`.
- Monotonicity is weak: the 4–5c OOS bucket lost.
- Verdict: forward shadow at most. At the observed effect size (+4 pp ROI, per-leg SD ≈ 0.33), t = 3 needs about 700 or more independent NHL games.

### 4.1 Post-hoc NHL puck-line detail (family P4, exploratory)

| cell (found by inspection) | full n | full ROI | train ROI | OOS n | OOS hit | OOS ask | OOS ROI | OOS t |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NO on underdog "wins by 2+" (favourite +1.5), 85–90c | 37 | +8.4% | +14.2% (13/13 hit) | 24 | .917 | .863 | +5.2% | 0.76 |
| NO on underdog "wins by 3+" (favourite +2.5), 85–90c | 191 | +2.2% | +1.4% | 102 | .902 | .869 | +2.9% | 0.85 |

These cells were picked after looking at the data. They are logged in the ledger but are not candidates.

## 5. Synchronized sharp-book discount (3–6c above the executable ask)

**Not testable in this worker; here is the precise reason.** A synchronized test needs book quotes time-stamped before each Kalshi quote, joined to the Kalshi ask at that time. The files that hold this are:

- `research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet`: 15.7 MB, 5.44M rows, Sep 2024–Dec 26 2026, alternate spreads/totals and props.
- `kalshi_pregame_snapshots.parquet`: 7.2 MB, 3.03M rows, Dec 3–26, about 30-minute snapshots of NBA/NHL/NFL team markets.

Both are far too large for an od+jq decode under the 512 MB local cap. Python, DuckDB and the Agent37 runner (a Python CLI) are refused in this worker, so the job could not be offloaded either. A fork tried the smaller `book_game_snapshots_dec.parquet` (3.2 MB, Dec h2h/spread snapshots); its outcome is recorded in §5.1.

A data caveat for whoever runs the full test: the book extract **has no Pinnacle**. The books are FanDuel, DraftKings, BetRivers, William Hill, Bovada, Fanatics, BetMGM, BetOnline, MyBookie, Circa (3,928 rows) and LowVig (92 rows), per Runpod batch09. So "sharp" can only mean BetOnline/Circa/LowVig where quoted, otherwise a retail consensus.

Prior synchronized and closing-line evidence on disk, all negative or null at the ask:

| study | book reference | timing | result |
|---|---|---|---|
| Runpod batch09 (`batch09_sharp_vs_kalshi_report.md`) | BetOnline/Circa/LowVig, else consensus; alt-ladder devig | ~5 min pre-start close | sharp > ask by 2c+: 63 legs, +4.1% overall but **−1.7% forward** (33 legs, t −0.28); sharp > ask by 0+: 184 legs, −1.9% forward; matched sharp probability averages 5.7c *below* the ask (0.815 vs 0.871) |
| Runpod batch13 (`batch13_game_markets_report.md`) | book open, preceding the Kalshi decision snapshot | synchronized (book before decision) | book-open edge ≥ 3c: 714 legs, −0.03c/contract, WF t −5.65; ≥ 5c: 293 legs, +4.2c/contract, WF t −6.32, forward t 1.24; mean price 0.28–0.31, **not** the 85–95c band |
| CLA-195 | DraftKings close (NCAAB) | close | book − ask ≥ 3 pp: hit 2.8 pp (spreads) and 4.2 pp (totals) under the ask |
| FBQ-645 | basis decomposition, all sports | T−60 panel | NO EDGE; Kalshi mid beats the book fair on NCAAB |

The pattern is consistent: where a book prices a high-probability leg above the Kalshi ask, the Kalshi price is usually the better forecast. CLA-097 and CLA-103 found the mid calibrated and the ask about 1 pp high.

### 5.1 Synchronized retail-consensus attempt (book_game_snapshots_dec)

_Pending the decode fork; this section is updated below if it finishes._

## 6. Multiple-testing ledger

`research/claude_architect/reports/CLA-310_scripts/multiple_testing_ledger.jsonl` has 119 tested variants, one row each:

- P1 fixed cells: 64 (sport × class × band, OOS stats, full and train ROI alongside)
- P2 matched contrasts: 24 (OOS)
- P3 opening-discount buckets: 29 (OOS)
- P4 post-hoc NHL cells: 2

Fields: `p` is one-sided from the clustered t, set to 1 when there are fewer than 30 OOS legs. `bh_q` is Benjamini–Hochberg over all 119 tests. `status` is `paper_candidate` only if ROI > 0, n ≥ 50, t ≥ 3 and q ≤ 0.05. **Paper candidates: 0. Minimum q: 0.94.**

The ledger is local to this study. The Freebuff `experiment_log.jsonl` is appended only through `frozen_evaluator.append_log` (Python), which this worker cannot run; a later Python-capable session should copy these 119 rows there.

The 7 AFL-25 per-sport batches (1,033 variants in the NBA, NFL, NHL and CORE batches alone; 0 paper candidates) and AFL-24's invalid run (fee 100× too large; `outputs/afl24_highprob/INVALID.md`) belong to the same research question and should be counted in the family-wise total.

## 7. Cross-checks against AFL-25 and FBQ-WIN85

- AFL-25 CORE out-of-sample (its own 40% date cut): `dominant` 85–95 −2.0% (5,357 legs, t −2.71), `underdog` −1.3% (4,872, t −1.96), `dominant_game` −2.8% (876), `underdog_game` −3.3% (639), `dominant_player_floor` −0.03% (1,161). These have the same signs and similar sizes as here, although AFL-25 dropped most cushions (§1.1).
- AFL-25's walk-forward selector chose `family_Spread` in NHL in all four folds (train ROI +2–5%). It returned −0.4%, +1.1%, −0.7% and −3.6% on the following folds, consistent with the weak NHL puck-line result above.
- FBQ-WIN85 reported no real-Kalshi 85–96c quotes for NBA/NHL game spreads. This panel has 3,346 NBA and 327 NHL in-band spread legs, apparently from the batch19 pregame snapshots, so that gap is closed for spreads but not for moneylines (8 legs).

## 8. What would change the verdict (forward paper tests only)

If Blaine wants shadows, these three pre-registered single-contract paper tests on Dec 27+ games (not opened here) are the only ones worth running:

1. **NHL favourite puck-line cushion:** NO on "underdog wins by 2+" or "by 3+", ask 85–90c, pregame, one leg per game. Pass: forward t ≥ 3 at ROI > 0. The panel averaged 4.75 such legs per NHL date (228 over 48 dates), so reaching about 700–1,000 legs takes roughly five months of slates. That is a slow test.
2. **Underdog-floor veto:** do not take player YES floors at 90–95c when the player's team opened under 50%. Measure the vetoed legs' ROI forward; the veto survives only if those legs keep losing with t ≤ −3.
3. **Opening discount ≥ 3c on spread rungs** (σ fixed at NBA 15.0, NFL 13.0, NHL 2.3), scored against the mid as well as the ask.

None of these is a live rule. CBB/NCAAB stays excluded from live tickets as standing orders require.

## 9. Files

All under `research/claude_architect/reports/CLA-310_scripts/`:

- `legs.jsonl` — full decode of the AFL-25 panel; `decode_check.json`, `footer.jsonl`, `pq_pages.jsonl`, `README_decode.md` (programs).
- `panel.jsonl` — 21,753 in-band NBA/NFL/NHL legs with beneficiary opening probability `bp`, rung `ln`, ask, bid, fee, cost, profit.
- `res_p1_groups.jsonl`, `res_p2_matched.jsonl`, `res_p3_discount.jsonl`, `p3_open_q.jsonl` (per-leg opening-translated probability and edge), `posthoc_rows.jsonl`.
- `multiple_testing_ledger.jsonl` — 119 variants.

Programs are the one-line jq calls in this session. P1, P2 and P3 can each be rerun from `panel.jsonl` in under a minute.
