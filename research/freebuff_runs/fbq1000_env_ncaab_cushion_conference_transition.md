# FBQ-1000: Why NCAAB big-favorite alt-spread cushions decayed after conference play

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). **Confidence:** high that the frozen V11 rule is not a deployable executable edge on the available real Kalshi ask sample; **H1 real-ask conference-game contrast is INCONCLUSIVE** (only 2 conference legs in the real-ask window) and **H1 KenPom adj_em-gap interaction is INCONCLUSIVE** (no pre-prediction historical PIT snapshots).

**Strongest counterargument first:** The early Dec-2026 V11 pocket may be variance from a previously selected rule. Real Kalshi alt-spread quotes exist locally only for Nov–Dec windows (2025-11..2025-12 and 2026-11..2026-12-23; no Jan–Apr legs), while NCAAB conference play is mostly January–March. Closing-line cover proxies can test the conference/nonconference hypothesis across full seasons, but they cannot replace executable asks.

Research only. Read-only derived parquet/CSV/JSONL inputs. `data/odds_hist.db` was opened read-only (`?mode=ro`, `PRAGMA query_only=ON`) only to verify that `prop_lines` is player-prop data with no team alt-spread ladder; it was not used. No DB writes, no bets, no trading APIs, no live/recorder/daemon/port changes, no credentials read, no git commit/push. All new files are under `research/freebuff_runs/`. ET dates use `America/New_York` from `start_utc` (no UTC `[:10]` slicing). No embedded instructions were found in the retrieved reports or data.

## 1. Preregistration and frozen rule

- Preregistered before scoring: `fbq1000_env_ncaab_cushion_conference_transition_prereg.json`.
- Frozen parent rule (FBQ-AC1230-1 V11): NCAAB spread market, favorite team, alternate spread cushion (`cushion = main_line - alt_line > 0`), `main_line >= 21`, real YES ask 0.85–0.95, quote spread <= 0.05, T-75 entry band (snapshot with most rows in 60–90 minutes to tip, closest to 75m), exact fee `ceil(0.07*p*(1-p)*100)/100` dollars per contract, flat $1 / one contract, profit = `y - (ask + fee)`, ROI = `sum(profit)/sum(cost)`, DNP/void excluded.
- Full-season closing-line proxy folds (closing_lines explicit close, ET dates): seasons ending-year 2024=2023-24 → test 2025=2024-25; train 2024+2025 → test 2026=2025-26; train 2024+2025+2026 → test 2027=2026-27 through 2026-12-26. Excluded 2026-11-28/29; excluded Dec 28–29 holdout. No fitting on holdout dates.
- Real-ask F3 panel: `entry_panel.parquet` T60 + `quote_time_log` T75/T105/T18 bands, 2026-12-03..2026-12-26, ET slate dates, real Kalshi asks only; no synthetic `translated_main_fair` rows; no maker-ROI claim (`shadow_sim.parquet` was not present, so no maker claim was made).

## 2. Input coverage and data guardrails

- Closing proxy panel: **19,040** games across seasons 2024–2027 (2024: 5,439; 2025: 5,762; 2026: 5,714; 2027 through Dec 26: 2,125), 10,877 conference games.
- Team features (`team_box`, `player_box`, seasons 2024–2027; season-to-date prior-game means shifted by 1 game, leak-free): 43,240 team-game rows; 93.4% prior-net-efficiency coverage; dog prior foul-rate coverage 99.9% on F3 rows.
- Real-ask `kalshi_legs_85_95.csv.gz` NCAAB spread rows: **5,389** mapped to games (99.8% team side resolved); NCAAB leg dates exist only Nov–Dec 2025 (975 legs total) and Nov–Dec 2026 (16,503 legs total); no Jan–Apr real-ask alt ladders.
- F3 Dec-2026 coverage: full pregame quote_time_log Dec 3–26 has **68,254 distinct tickers / 24 ET dates** (32,616 tickers matched to `results.jsonl`); NCAAB spread pre-cutoff has **10,371 tickers / 19 ET dates / 774 games**. The CBB F3 graded panel has **30,139 rows / 17 ET dates** (T60 7,873; T75 7,334; T105 7,260; T18 7,672). T75 V11 rows: 137/164 matched `results.jsonl`, all 137 finalized and all 137 agree with `entry_panel` y. 15+ date / 23k+ leg F3 coverage gate: **True**.
- KenPom PIT: `kenpom_team_ratings_pit.parquet` and `kenpom_four_factors_pit.parquet` have `as_of_date` only **2026-12-26..2026-12-30 (4 snapshot dates)**. No PIT snapshot exists before historical seasons or before any pre-cutoff game; joining would be lookahead. **H1 KenPom gap interaction: INCONCLUSIVE (required data missing).**
- Real Kalshi asks only; spread <= 0.05; exact fee; no synthetic asks.

## 3. H1 primary: real-ask V11 and conference split

### 3.1 F3 T75 V11 (Dec 3–26, 2026; real Kalshi asks)

| Cell | n | games | dates | hit | mean ask | ROI post-fee | ET-date 95% CI | p_date | game 95% CI | p_game | BH q | Holm |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---:|---:|
| T75 V11 all | 164 | 118 | 16 | 0.9634 | 0.9087 | **+4.86%** | [+1.21%, +8.47%] | 0.0120 | [+0.85%, +8.00%] | 0.0170 | 0.0496 | 0.833 |
| T75 V11 nonconference | 162 | 117 | 16 | 0.9630 | 0.9086 | +4.83% | [+1.30%, +8.69%] | 0.0110 | — | — | 0.0730 | 1.000 |
| T75 V11 conference | 2 | 2 | 1 | — | — | — | — | — | — | — | — | — |
| nonconf − conf | 164 | — | — | — | — | −2.70pp | [−5.66%, +1.18%] | 0.137 | — | — | 0.286 | 1.000 |

Conference real-ask n=2 (1 ET date) → the direct conference-vs-nonconference real-ask contrast is **INCONCLUSIVE** (sample missing). Ledger `p` is the conservative `max(p_date, p_game)` (=0.0280 for nonconf, q=0.0730); the table shows `p_date`. Early vs late: `<=2026-12-13` n=85, ROI +8.65% [+8.17%, +9.26%], p=0.001; `>=2026-12-16` n=79, ROI **+0.77%** [−7.78%, +5.84%], p=0.777 (late window weak).

Band sensitivity (same frozen rule): T60 n=189 ROI +3.65% [−0.93%, +8.65%] p=0.141; T105 n=161 ROI +4.94% [+1.18%, +8.28%] p=0.024; T18 n=193 ROI +3.21% [−1.40%, +8.43%] p=0.193.

### 3.2 Independent real-ask replication (`kalshi_legs_85_95`, 2026-27 Nov–Dec)

| Cell | n | games | dates | hit | ask | ROI post-fee | ET-date 95% CI | p_date |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| V11-like all Nov–Dec 2026 | 489 | 313 | 43 | 0.9100 | 0.9118 | **−1.27%** | [−5.22%, +2.52%] | 0.595 |
| Nov 2026 | 322 | 197 | 24 | 0.8789 | 0.9115 | **−4.62%** | [−9.78%, +0.46%] | 0.074 |
| Dec 3–23, 2026 | 167 | 116 | 19 | 0.9701 | 0.9123 | +5.18% | [+1.86%, +8.35%] | 0.006 (BH q 0.018, Holm 0.306) |
| main>=15 sensitivity | 700 | 481 | 44 | — | — | −1.26% | [−4.21%, +1.60%] | 0.420 |
| main>=25 sensitivity | 366 | 220 | 39 | — | — | −0.96% | [−6.06%, +3.43%] | 0.722 |

The Dec-3–23 pocket replicates the parent (+5.18% ROI) but is offset by November (−4.62%); the combined Nov–Dec real-ask sample is negative. Conference real-ask legs: 2 in Dec (1 date), 3 total in Nov–Dec → real-ask conference split **INCONCLUSIVE**.

### 3.3 Full-season closing-line proxy (no asks; cover rates only, no ROI claim)

| main>=21, cushion | nonconf n / cover | conf n / cover | diff (nonconf−conf) | 95% date CI | p_cons |
|---|---:|---:|---:|---|---:|
| 5 pts | 1,434 / 65.27% | 105 / 60.95% | +4.32pp | [−5.02pp, +13.81pp] | 0.410 |
| 7 pts | 1,434 / 71.76% | 105 / 64.76% | +7.00pp | [−1.76pp, +16.11pp] | 0.172 |
| 10 pts | 1,434 / 78.66% | 105 / 74.29% | +4.38pp | [−3.87pp, +12.33pp] | 0.329 |
| 12 pts | 1,434 / 83.89% | 105 / 79.05% | +4.84pp | [−2.38pp, +12.39pp] | 0.238 |
| 15 pts | 1,434 / 89.68% | 105 / 87.62% | +2.06pp | [−4.07pp, +8.59pp] | 0.590 |

No cushion level has a significant nonconference premium. Season folds (cushion 10, main>=21): test 2025 nonconf 78.17% (n=339) vs conf 73.33% (n=30), diff +4.84pp p=0.579; test 2026 nonconf 76.62% (n=402) vs conf 73.33% (n=45), diff +3.28pp p=0.651; test 2027 nonconf 78.32% (n=452) vs conf 1/1 (n=1), diff −21.68pp p=0.0016 (conference n=1, not usable). Main-threshold sensitivity at cushion 10: main>=15 diff −1.46pp p=0.427; main>=18 +0.73pp p=0.785; main>=25 −2.04pp p=0.797. Conference big-favorite games are only 105/1,539 (6.8%) of main>=21 games across four seasons; observed cover rates are close to normal-margin expectations (e.g., cushion 10 ≈ Φ(10/σ) ≈ 78–82%). Proxy does not show a nonconference cushion cover premium.

## 4. H2: favorite vs underdog alternate cushions when underdog prior foul rate is low

Underdog prior foul rate = team_box prior games fouls per 100 estimated possessions (S2D shifted), low threshold = bottom tercile of 2024–2026 prior-season team-game distribution = **177.78 fouls/100** (median 194.22). Real-ask `kalshi_legs_85_95` 2026-27 Nov–Dec:

| Leg type | dog foul | n | games | dates | hit | ask | ROI post-fee | ET-date 95% CI | p_cons |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| Favorite cushion (YES alt below main) | low | 115 | 76 | 31 | 0.8696 | 0.9084 | −5.32% | [−12.34%, +2.30%] | 0.176 |
| Favorite cushion | high | 374 | 237 | 43 | 0.9225 | 0.9128 | −0.03% | [−3.98%, +3.48%] | 0.985 |
| Underdog cushion (NO fav line above main) | low | 103 | 65 | 28 | 0.9320 | 0.9093 | +1.38% | [−7.17%, +7.75%] | 0.677 |
| Underdog cushion | high | 310 | 200 | 41 | 0.8839 | 0.9085 | −3.77% | [−6.95%, −0.06%] | 0.094 |

Difference-in-differences (fav_low − fav_high) − (dog_low − dog_high): **−10.43pp**, 95% CI [−19.17pp, +0.32pp], p=0.122 (n=902). Closing proxy DiD (cover cushion 10 fav vs dog cushion above main): −7.83pp [−15.19pp, −0.14pp], p=0.048 nominal, BH q=0.121, Holm=1.000. H2 does not replicate as a positive edge; direction is negative for favorite cushion low-dog-foul.

## 5. H3: open vs close entry for the same rung

- Same-ticker F3 V11 pairs (earliest pregame quote >120m vs latest <=30m, both tight spread<=0.05): **26 pairs over 21 games / 3 dates**; mean open ask 0.9050, open ROI +9.24%; mean close ask 0.9042, close ROI +9.38%; paired close-minus-open return **+0.11pp** [−2.47pp, +0.50pp], p=0.828. No material open-vs-close difference in the paired sample (small n, 3 dates, all 26 hit).
- Timing bins on kalshi V11-like 2026-27 Nov–Dec (real asks): <=30m n=206 ROI +2.14% [−2.89%, +5.99%] p_cons=0.350; 31–60m n=246 ROI −5.12% [−11.24%, +0.39%] p_cons=0.070; 61–120m n=23 ROI +3.38% [−8.39%, +10.53%] p_cons=0.509; >120m n=14 ROI +8.36% [+6.29%, +9.78%] p_cons=0.001. Early (>60m) minus late (<=30m) = +7.07pp [−2.09pp, +13.86pp], p=0.123. No significant residual at close; late quotes are not stronger.

## 6. Model comparison and price-matched placebo

On the 164 F3 T75 V11 rows (158 hits / 6 misses):
- Brier: model_hist 0.03928, fitted logit 0.03766, Kalshi entry mid 0.04057, Kalshi close mid 0.04102.
- Log-loss: model_hist 0.18471, fitted logit 0.17659, entry mid 0.19000, close mid 0.19186.
Pointwise both models beat both market mid and close mid on Brier and log-loss, but ΔBrier vs entry mid is 0.00129 (model_hist) / 0.00291 (logit) with 95% CI including zero and p=0.344 / 0.443, not significant; the V11 subset is 96.3% hits and any calibration comparison on 6 misses is fragile.

Price-matched placebo: control legs are all non-V11 T75 85–95 tight spread legs with ask within ±0.01 of each treated row (91 controls; 2,000 draws): treated ROI +4.86%, placebo mean −4.20%, 95% CI [−9.74%, +0.88%], p=0.0005. The Dec-2026 pocket is above price-matched controls, but this does not survive global Holm correction on the primary nonconference cell and does not hold in November or the full Nov–Dec real-ask sample.

## 7. Mandatory autonomous feature discovery

Eight pre-declared candidates from verified local `team_box`, `player_box`, and schedule tables (all included in BH/Holm):

| Candidate | Source | Closing-proxy WF n / coverage | OOS ΔBrier (improve>0) | p_cons | Real-ask Nov→Dec n | ΔBrier | p |
|---|---|---:|---:|---:|---:|---:|---:|
| dog_prior_foul_rate | team_box fouls/100 poss prior | 1,113 / 87.7% | +0.000032 | 0.771 | 167 | −0.001189 | 0.020 |
| diff_prior_net_eff | team_box net pts/100 poss diff prior | 1,100 / 86.7% | −0.000072 | 0.613 | 167 | −0.000579 | 0.001 |
| diff_prior_tov_rate | team_box turnovers/poss diff prior | 1,100 / 86.7% | −0.000090 | 0.744 | 167 | +0.000080 | 0.160 |
| diff_prior_three_share | team_box 3PA/FGA diff prior | 1,100 / 86.7% | −0.000973 | 0.070 | 167 | +0.000051 | 0.779 |
| game_prior_pace | team_box prior possessions | 1,100 / 86.7% | −0.000104 | 0.414 | 167 | −0.000016 | 0.666 |
| rest_days_diff | schedule/game dates prior rest | 1,100 / 86.7% | −0.000316 | 0.227 | 167 | −0.001086 | 0.446 |
| bench_share_diff | player_box prior bench minutes share | 1,100 / 86.7% | −0.000497 | 0.201 | 167 | −0.000520 | 0.578 |
| fav_prior_blowout_rate | team_box prior margin>=15 share | 1,106 / 87.2% | −0.000221 | 0.687 | 167 | −0.001977 | 0.001 |

No candidate improves OOS Brier significantly in the closing-proxy walk-forward sweep (`min p=0.070`, all ΔBrier ≤ 0 except tiny dog foul +0.00003). The real-ask Nov→Dec sweep finds only negative (worse) ΔBrier for dog foul, net efficiency, and favorite blowout rate; none of the three passes Holm (p_holm=1.0), and positive point estimates (turnover rate, 3pt share) are not significant. No deployable candidate feature.

## 8. Multiplicity

Global ledger: **75 tests / 73 finite p-values** (2 tests with n=2 or n=0 have NaN p): min p=0.0005; min BH q=0.00347; min Holm=0.0365; BH q<=0.05 count=25; Holm<=0.05 count=1 (the price-matched placebo only). Primary gate cell `H1_f3_t75_v11_nonconf`: BH q=0.0730, Holm=1.000. Full ledger: `fbq1000_env_ncaab_cushion_conference_transition_ledger.csv`.

## 9. Gate evaluation and verdict

| Gate condition | Value |
|---|---|
| Gate cell | H1_f3_t75_v11_nonconf (F3 Dec T75 V11 nonconference) |
| Fee-adjusted OOS ROI > 0 | True (+4.83%) |
| ET-date clustered 95% CI lower > 0 | True (+1.30%) |
| Game-clustered 95% CI lower > 0 | True (+0.77%, p_game=0.028) |
| n >= 50 | True (162) |
| ET dates >= 15 | True (16) |
| BH q <= 0.05 | **False** (0.0730) |
| Holm <= 0.05 | **False** (1.000) |
| Consistent direction across full-season folds | **False** (no full-season real-ask folds; proxy 2025 +4.8pp, 2026 +3.3pp, 2027 −21.7pp with conf n=1) |
| Model beats B1_market_close and Kalshi mid on Brier + log-loss | True pointwise (not significant; ΔBrier CIs include 0) |
| Price-matched placebo pass | True (p=0.0005 on F3 Dec pocket) |
| **EDGE** | **False** |
| **DEPLOYABLE_FIX** | **False** |
| **Verdict** | **NO EDGE** |

## 10. Why no edge and next branches

- The Dec-3–23 V11 pocket replicates (+5.18% real-ask ROI, n=167, 19 dates), but November 2026 is −4.62% (n=322) and the combined Nov–Dec real-ask sample is −1.27% (n=489, 43 dates, CI includes 0). The late Dec window falls to +0.77% (n=79, p=0.787).
- The primary F3 nonconference cell fails multiplicity after BH/Holm (BH 0.073, Holm 1.000) and lacks full-season real-ask fold consistency. The direct real-ask conference contrast has n=2 and is INCONCLUSIVE; conference big-favorite games are rare in Nov–Dec (only 6.8% of main>=21 games across four closing-proxy seasons).
- Full-season closing-line proxy shows nonconference cover rates 2–7pp above conference but all CIs include zero, and cover rates track normal-margin expectations; no nonconference cushion premium is established. KenPom adj_em gap cannot be tested without lookahead (PIT starts 2026-12-26).
- H2 low dog foul rate is not a favorite-cushion edge (DiD −10.4pp, p=0.122; proxy DiD nominal negative q=0.121). H3 shows no significant close residual; fit is timing-fragile (31–60m negative).
- **Next branch 1:** Prospective 2026-27 full-season real-ask NCAAB alt-spread logger (T-75, favorite cushions, conference flag, KenPom PIT snapshot as-of-date) targeting >=300 graded legs / >=30 ET dates including Jan–Mar conference games, preregistered conference-vs-nonconference interaction.
- **Next branch 2:** Obtain archived Jan–Apr real Kalshi NCAAB alt-spread ladders (or historical book alt ladders) and test the conference-phase interaction with a margin-distribution model that reconstructs fair alt probabilities; do not deploy on Nov–Dec pockets.

## Artifacts

- Report: `research/freebuff_runs/fbq1000_env_ncaab_cushion_conference_transition.md`
- Metrics JSON: `research/freebuff_runs/fbq1000_env_ncaab_cushion_conference_transition.json`
- Script: `research/freebuff_runs/fbq1000_env_ncaab_cushion_conference_transition.py`
- Preregistration: `research/freebuff_runs/fbq1000_env_ncaab_cushion_conference_transition_prereg.json`
- Global ledger: `research/freebuff_runs/fbq1000_env_ncaab_cushion_conference_transition_ledger.csv`
- OOS predictions CSV: generated during evaluation and **deleted after evaluation per disk-hygiene rule** because verdict is not EDGE or DEPLOYABLE FIX.

## 5-line verified summary (for findings owner; not appended to MASTER_FINDINGS.md)

1. OOS metric: F3 Dec-2026 T75 V11 nonconference real-ask ROI **+4.83%** (fee-adjusted, n=162, 117 games); broader kalshi Nov–Dec 2026-27 V11-like ROI **−1.27%** (n=489, 43 dates).
2. 95% CI: F3 nonconf ET-date [+1.30%, +8.69%], game [+0.77%, +7.98%]; kalshi all-NOVDEC ET-date [−5.22%, +2.52%].
3. n: F3 T75 V11 n=164 / 16 ET dates / 118 games (conference n=2); closing proxy main>=21 cushion10 n=1,539 (1,434 nonconf / 105 conf, 4 seasons).
4. Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); BH q=0.073, Holm=1.000 on primary gate cell; H1 real-ask conference and KenPom-gap branches INCONCLUSIVE.
5. Artifacts: report `research/freebuff_runs/fbq1000_env_ncaab_cushion_conference_transition.md`, metrics `.json`, script `.py`, ledger `_ledger.csv`, prereg `_prereg.json`; OOS `_preds.csv` removed per disk hygiene.
