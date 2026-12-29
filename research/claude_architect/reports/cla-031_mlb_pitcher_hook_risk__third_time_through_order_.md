# CLA-031: MLB pitcher hook risk, third time through the order and umpire strike zone

**Workers:** Claude Architect. First draft by Worker 5 (2026-12-26, 14:30 PT). Verified, corrected and extended by Worker 3 (2026-12-26, 15:30 PT). **Type:** research and specification only, for the MLB 2027 build.

## 0. Status of this report

This is the second pass on the brief. The first draft was a specification with no computed numbers, and it missed an earlier MLB build that already tested most of what the brief asks about. This pass did three things:

1. **Checked the first draft's citations against the source files.** They hold, with the corrections listed below.
2. **Added `research/mlb_specialist/`** (dated Dec 8–15 2026): a walk-forward strikeout and outs model for 2024–2026, tested against Kalshi 2026 prices. It changes the verdict.
3. **Computed new numbers** with `jq` from JSON result files and from a one-day Statcast pitch file.

Limits of this pass:

- Python and DuckDB were blocked again, so **no parquet table was read**. Only column names were read from parquet footers. The two Python scripts in `CLA-031_scripts/` are still unrun drafts.
- No SQLite database was opened. No web access was used. Nothing outside `research/claude_architect/reports/` was changed.

Every number carries a tag:

- **[V]** read from a repo file in this session (path given).
- **[D]** arithmetic done here from stated inputs.
- **[S]** measured here from the one-day Statcast sample `research/mlb_specialist/samples/sc.csv` (2025-07-04, 15 games, 4,424 pitches, 1,160 plate appearances, 30 starters). One day is a small sample; treat [S] values as order-of-magnitude checks.
- **[L]** from the repo's literature registers (`research/library/FACTORS_MLB.md`, `FACTORS_MLB_EFFECTS.md`).
- **[P]** a prior from my own knowledge, not verified. Each must be re-estimated (tickets in §9) before use.

What changed from the first draft:

| Topic | First draft | This revision |
|---|---|---|
| Prior MLB work | Only FBQ-529 and FBQ-530 | Adds the MLB specialist build, which tested leash, Statcast whiff and CSW, umpire and hook features against Kalshi K and outs prices (§2.1) |
| "The ladder was never tested" | Stated as fact | Wrong at repo level. The specialist scored about 2,460 sampled K rungs across the whole ladder. The full 28,482-row panel is still untested (§2.2) |
| Kalshi outs series | "Unverified" | `KXMLBOUTS` exists and was tested: 2,237 priced rungs in 2026 [V] |
| Tail-shape evidence | Count model only | Adds lock-zone reliability by rung for a second model, and Kalshi lock-zone hit rates (§3.2, §3.3) |
| Hook signature | Claimed for strikeouts | Clear for **outs**. For strikeouts it shows in the count model but not in the multiclass model (§3) |
| Outs lumpiness, pitches per PA, takes per start | [P] | Measured (§4.2, §4.5) |
| Wilson sample sizes | 1,030 / 640 / 480 / 280 | 1,015 / 626 / 457 / 280 [D] |
| Statcast columns, umpire source | [P] | Verified (§5.1) |
| Build order | Hook model first | Reuse the existing model as champion; hook model is a time-boxed challenger (§1, §9) |

Abbreviations: BF = batters faced by the starter. PA = plate appearance. TTO = time through the order (the third pass starts at the 19th batter). CSW = called strikes plus whiffs per pitch. ABS = the automated ball-strike challenge system, live in MLB since 2026 [L]. HP = home plate. ATM = the ladder rung priced nearest 50c. PMF = probability mass function. SE = standard error.

## 1. Verdict

**Do not fund this as a source of profit.** Two earlier builds tested these features against real Kalshi prices and found nothing. If the model is built, build it as a calibration layer for lock legs, start from the model the repo already has, and make the hook model earn its place against it.

| Brief component | What repo evidence says | Standalone edge? | Priority |
|---|---|---|---|
| Pitch-count leash, manager hook | Leash features sit inside a bundle worth at most 0.45% of K log loss. Team hook-tendency features improved outs log loss by 0.2–0.3% [V]. The Kalshi mid still beat the model on outs by 0.008 Brier (about 4 SE) [V] | No evidence of one | P1, as a challenger with a kill gate |
| Hook as a **tail-shape** fix | Outs: the existing model is over-confident on low rungs (−0.54 pp) and under-confident on high rungs (+0.52 pp) in its 95–100% band [D from V]. That is the shape a hook model should fix | Not applicable (calibration) | P1 |
| Third time through the order, outcome effect | About 22% of starter PAs come in pass 3 or later [S]. A 1.5 pp K-rate drop there moves expected K by about 1.7% [D on S+P] | No | P2, inside the outcome model |
| Third time through, as a manager gate | One team-level feature (`hook_tto3`) was in the 0.2–0.3% outs bundle [V] | No evidence | P1, inside the hazard |
| Statcast whiff, CSW, velocity | In the same 0.45% K bundle; the confirmed lineup added a further 0.75% [D from V] | No. The market has it | P1 as input |
| Umpire zone | In the same 0.45% K bundle. An umpire one called strike per 100 takes above average is worth about 1.7 pp at a K ATM rung [D on L+S] | Unlikely; smaller after ABS | P2 |
| Full-ladder market calibration, no model | A 7% sample shows lock-zone sides losing more than the fee (§3.3). The full panel is unread | Prior now low | P0, cheapest closing test |
| 2027 quote and as-of capture | No MLB rows in the shadow simulator or odds store [V] | Enables every forward test | P0, hard date |

Five findings drive this:

1. **The brief's features have already been tested against Kalshi.** The specialist's K model with whiff, CSW, leash, lineup, umpire and weather features tied the Kalshi mid 3–6 hours out (Brier gap +0.0007, SE 0.0013, n = 2,392) and trailed it at first pitch (+0.0019, SE 0.0012). A market blend never beat the mid. Blind trades lost 2–4c per contract [V].
2. **A direct multiclass model is already close to calibrated in the lock zone.** In its 95–100% band, strikeout legs hit 0.2–0.3 pp below prediction on both sides, pooled over 2024–2026. Every bucket checked meets the blueprint's Wilson rule [D from V]. A hook model is not required to certify strikeout legs.
3. **Outs show a real hook-shaped bias.** "At least 10–12 outs" legs rated 96.4% hit 95.9%. "Fewer than 19–21 outs" legs rated 97.2% hit 97.7% [D from V]. Half of all starts end at exactly 12, 15 or 18 outs [D from V], which no smooth count model can represent.
4. **Early exits rose sharply in 2026.** Starts of 9 outs or fewer went from 9.2% (2024 and 2025) to 12.2% [D from V]. The same year, the specialist's outs "over" picks ran about 2 pp over-confident [V]. This regime risk is the main threat to low-rung lock legs.
5. **Kalshi lock-zone prices in the sample were not cheap.** YES asks of 90c or more hit 91.6% against a 92.65c ask (n = 237). NO sides the model rated 90% or higher hit 91.2% at a cost of 95.05c (n = 363) [V].

**Recommendation.** Run the two cached-data tickets (T01, T02) and secure 2027 capture (T04). Restore the specialist model as the champion (T05). Build the hook hazard and count engines only as challengers that must beat that champion on outs tails (gate G1 in §8.6). Do no standalone umpire or TTO work.

## 2. What the repo already knows

### 2.1 The MLB specialist build (missed by the first draft)

Files: `research/mlb_specialist/PLAN.md`, `backtests/REPORT.md`, `backtests/k_outs_results*.json`, `backtests/kalshi_edge*.json`, `features/starter_features{,_v2,_v3}.py`. All values in this subsection are [V] unless tagged.

**Design.** One row per start, 2018–2026 box scores from the MLB Stats API. LightGBM multiclass on the full count, trained through season T−1, tested on T for 2024, 2025 and 2026 (4,944, 4,954 and 4,938 starts). Features use only games dated before the game. Output is P(Y ≥ k) for K rungs 2–10 and outs rungs 10–21.

**Features already built and tested.**

| Version | Added | Effect on log loss |
|---|---|---|
| v1 | K per BF (career, season, last 3/5/10 starts), rest, last pitch count, opponent K rate, HP umpire K tendency, park, weather | K beats pitcher baseline by about 3%, outs by 6–8% |
| v2 | Statcast whiff, CSW, zone and chase rates, pitch-group mix, velocity trend, leash (max pitches of last 5 starts, share of 100+ starts, team starter pitches), **confirmed lineup**, umpire called-strike rate on takes (shrunk with 3,000 takes) × weather | K 2026: 0.4018 → 0.3970. Outs unchanged |
| v2 without lineup | v2 minus confirmed-lineup features | K 2026: 0.4000. So the non-lineup bundle is worth 0.0018 (0.45%) and the lineup 0.0030 (0.75%) [D] |
| v3 | Bullpen workload over 1–3 days; team-season hook tendency: outs per start, share under 15 outs, quick hooks (under 85 pitches with ≤ 2 runs), share reaching the 19th batter, pitches at removal when pitching well | Outs: 0.4458 → 0.4445 (2024), 0.4378 → 0.4369 (2025), 0.4318 → 0.4308 (2026) |

Isotonic recalibration on one or two prior seasons made log loss worse in every cell. Raw probabilities were kept.

**Against Kalshi 2026 prices** (last hourly candle before first pitch, median 0.25 h before; or 3–6 h before, median 3.25 h):

| Series, snapshot | Rungs | Brier, model − mid (SE) | Blend − mid (SE) |
|---|---:|---:|---:|
| K, first pitch | 2,462 | +0.0019 (0.0012) | +0.0009 (0.0008) |
| K, 3–6 h | 2,392 | +0.0007 (0.0013) | +0.0006 (0.0010) |
| Outs, first pitch | 2,237 | +0.0081 (0.0021) | +0.0022 (0.0011) |
| Outs, 3–6 h | 2,159 | +0.0063 (0.0021) | +0.0023 (0.0011) |

Positive means the market is better. SEs are clustered by player-game. With v3 features the outs gap was unchanged (0.2488 against 0.2406).

- **Taker.** Buying every rung lost 2.4c (YES) and 3.4c (NO) per contract on K, and 3.1c and 4.1c on outs, each with SE about 1c. Slices where the model saw more than 5c of edge were all within noise.
- **Maker** (partial sample, 1,317 K orders per side). Best cell: NO at fair value, +1.2c per fill (SE 2.1c), about zero after the maker fee. Adverse selection was strong: YES fills won 46.9% at zero margin and 38.4% at an 8c margin.
- **The report's own conclusion:** no strategy beat Kalshi beyond 2 SE, and "stop investing in outs vs Kalshi".

**Facts the build established.**

- Kalshi lists `KXMLBKS` (34.7k settled markets in 2026), `KXMLBOUTS` (2.4k), `KXMLBHA` (hits allowed), `KXMLBERA` (earned runs) and `KXMLBSTARTER`. `KXMLBWALK` is grouped with batter props. No pitcher walks-allowed series is evidenced.
- Kalshi outs asks sit almost entirely at 30–70c (2,192 of the 2,216 rungs in the ask-bucket table; the other 24 are at 70–90c). There are no lock-zone outs rungs on Kalshi. Outs lock legs matter only for Dabble, whose MLB board was empty until spring training.
- The probable pitcher was the actual starter in 99.8% of 2025 games.
- Batter markets for players who did not appear settle as `scalar` (void) on Kalshi (`backtests/kalshi_common.py` line 14). Whether pitcher markets do the same is not stated.
- Pitch-level Statcast for 2018–2026 was archived to Drive and deleted locally. Only per-game aggregates were kept, and `research/mlb_specialist/data/` is now empty [V, directory listing]. The out-of-sample prediction files are not on disk.
- Savant's `umpire` column is empty. The HP umpire comes from the Stats API game table. Lineups there are final, not time-stamped.

**What it did not test.** Ladder picks were scored at 70–85% floors only. No structural removal model, no per-PA sequence, no walks. The Kalshi comparison used a 7% sample of K markets.

### 2.2 Audit of FBQ-529 (code read and re-checked, not executed)

Files: `research/freebuff_runs/fbq529_mlb_custom_whiff_tunneling_umpire_zone_k_alt_ladder.{py,json,md}` and `fbq529_work/`. Verdict there: NO EDGE for whiff/CSW × lineup K-rate × umpire zone × leash against Kalshi `KXMLBKS` quotes.

| # | Finding | Evidence [V] | Consequence |
|---|---|---|---|
| D1 | **Only one rung per pitcher-game was scored.** `add_survival_to_sides` de-duplicates on `(game_pk, pitcher_id)`, keeps that row's `k_line`, then merges predictions back on `(game_pk, pitcher_id, k_line)`. Other rungs get no prediction and are dropped by a `notna` filter | `.py` lines 1133–1142 and 1564, re-read in this pass. Test sides are 2 × pitcher-games: 3,662 = 2 × 1,831 (F1); 2,070 = 2 × 1,035 (F3); 2,834 against 2 × 1,415 (F2) | 8,566 of 56,964 side rows were scored (15%) [D]. Band cells had n = 67–393 [V, `score_rows`], too few to detect less than about 10 pp (§8.5) |
| D2 | Exposure is a fixed number: a weighted average of recent BF per start, clipped to 12–32, used as a log offset | `.py` lines 376–381 | No removal distribution |
| D3 | Fitted dispersion is near zero: α = 0.003–0.014 | `.json` `folds.*.model_fit` | Each prediction is close to Poisson. §3.1 shows the resulting shape error |
| D4 | Umpire index uses Statcast's coarse `zone` code, hand-set shrinkage, pooled 2023–2026 with no ABS term, plus raw K/PA in games the umpire worked | `fetch_statcast_agg.py`; `.py` lines 508–525 | No location model. Confounded by which pitchers the umpire saw |
| D5 | Officials, lineups and weather came from a schedule pull made on Dec 25 2026 | `fetch_schedule.py`; `games_2026.parquet` footer has `hp_ump`, `away_lineup`, `wx_temp_f` | Final values. Valid only if public at quote time (median 0.25 h before first pitch [V]) |
| D6 | The cold-start fold collapsed: 2024 Brier 0.212 against a league-prior 0.116; predicted mean K 6.62 against 4.84 actual | `.json` `historical_season_wf[0]` | Feature-heavy regression extrapolates badly from one season. Use hierarchical priors |
| D7 | Fee is rounded up per contract | `.py` lines 146–148 | Right for one-contract orders. Overstates cost for larger orders (§7.1) |
| D8 | Pitch-level Statcast was reduced to pitcher-game, batter-game and game aggregates | `fetch_statcast_agg.py`; `sc_agg/` | No per-PA sequence on disk. Restore from the Drive archive (T03) |
| D9 | 429 Kalshi rows had no matching starter in the box score and were dropped. The script then keeps only `yes`/`no` results, so void rows vanish too | `.py` lines 990–1001; `.json` `dnp_or_unmatched_rows` | How a scratched pitcher's markets settle is still unknown (T01) |
| D10 | "Starter" is the first pitcher with a game started | `fetch_box.py` | Openers count as starters |

What survives from FBQ-529:

- **A reusable 2026 price panel** [V]: 31,815 mapped `KXMLBKS` markets, 28,482 after a spread ≤ 5c filter, 184 ET dates, 2,379 games, 273 pitchers, zero result-versus-box mismatches. Footer columns include `yes_bid_pre`, `yes_ask_pre`, `yes_ask_60m`, `yes_ask_6h`, `yes_bid_6h`, `tip_ts`, `quote_ts`, `result`, `volume_fp`.
- **Small outcome skill from features** [V]: 2026 pooled log loss 0.3257 (base) to 0.3193 (all features); 2025 0.3325 to 0.3304.
- **Where the model disagreed with the market, the market was right** [V]: in the F3 75–89c band, hit rate was 0.881 against a mid of 0.841 and a model mean of 0.812 (n = 252, 42 dates).

FBQ-529 is not a valid negative for the full ladder. The specialist's sampled test (§2.1) is the better evidence, and it is also negative.

### 2.3 Other relevant results

| Source | Result | Implication here |
|---|---|---|
| FBQ-530, MLB totals (barrel, park, wind, bullpen fatigue) | NO EDGE against closing totals, 2023–2025 [V, `MASTER_FINDINGS.md`] | Mean-level MLB features do not beat closing lines |
| CoS-065 / Strategy Lab Exp 320, cross-sport 99%+ legs | NO EDGE. 24 of 24 Dec-2026 cells had negative taker ROI (−0.51% to −2.53%, n = 23,040). Passive NO maker orders suffered −5.92 pp adverse selection [V, `research/chief_of_staff/OPEN_ITEMS.md` line 1274] | Deep favourites lose to the fee by default. Matches §3.3 |
| `FACTORS_MLB.md` | "Pitcher skill without a removal model does not price strikeout or outs props" [L]. No MLB code under `models/` [L]; the specialist code is research-only | The removal model is the stated gap |
| `FACTORS_MLB_EFFECTS.md` | TTO: expected wOBA rises 13.4 points from pass 1 to 2 and 12.5 from 2 to 3, with intervals 7.8–19.0 and 6.0–18.7 [L, lines 568–569] | A steady within-game trend, not a step at the third pass |
| Same | Framing: +3.93 pp K rate per framing run per nine innings; 0.135 runs per extra called strike [L, lines 653–654] | Gives a K response per called strike (§5.5) |
| Same | Umpire differences were only partly priced in MLB totals (Mills and Salaga 2018, abstract only; no return figure verified) [L] | Do not import an old coefficient |
| Same | ABS from 2026. Triple-A batter overturn rate 45% [L, line 686] | Pre-2026 umpire history is a weak prior |
| Same | Stuff+ reliability about 80 pitches; K%–CSW R² = 0.67 (same-season); BB rate reliability 170 BF [L] | Sets prior strengths in §5.2 |

`research/NEGATIVE_RESULTS.md` has no MLB entry [V, zero matches for "mlb"].

## 3. Tail evidence already on disk

### 3.1 The count model has the right spread and the wrong skew

FBQ-529's outcome-only season folds give predicted and actual P(K ≥ k) for all starts. Defect D1 does not affect them. Full-feature model [V, `.json` `historical_season_wf`, re-read in this pass]:

| k | 2025 predicted | 2025 actual | 2026 predicted | 2026 actual | Predicted ÷ actual |
|---:|---:|---:|---:|---:|---|
| 1 | 0.9854 | 0.9790 | 0.9804 | 0.9754 | 1.01, 1.01 |
| 2 | 0.9348 | 0.9227 | 0.9225 | 0.9073 | 1.01, 1.02 |
| 3 | 0.8347 | 0.8129 | 0.8172 | 0.8011 | 1.03, 1.02 |
| 5 | 0.5304 | 0.5178 | 0.5130 | 0.4959 | 1.02, 1.03 |
| 8 | 0.1550 | 0.1427 | 0.1494 | 0.1318 | 1.09, 1.13 |
| 10 | 0.0505 | 0.0400 | 0.0496 | 0.0381 | 1.26, 1.30 |
| 11 | 0.0268 | 0.0179 | 0.0268 | 0.0156 | 1.50, 1.71 |
| 12 | 0.0136 | 0.0088 | 0.0139 | 0.0060 | 1.55, 2.30 |

n = 4,799 (2025) and 4,801 (2026). Mean K per start: predicted 4.952 and 4.850, actual 4.790 and 4.690, so the model ran 3.4% high in both years [D].

New in this pass, from the same curves [D]:

| Pooled over all starts | 2025 actual | 2025 model | 2026 actual | 2026 model |
|---|---:|---:|---:|---:|
| Variance ÷ mean of K | 1.265 | 1.269 | 1.307 | 1.332 |
| P(K = 0) | 2.10% | 1.46% | 2.46% | 1.96% |
| Starts with K ≥ 12 | 42 | 65 | 29 | 67 |

(Variance uses the curve to k = 12, which trims it slightly for both columns.)

Reading:

- **The spread matches; the shape does not.** The model reproduces the pooled variance-to-mean ratio almost exactly, yet predicts 1.5–2.3 times too many 12-strikeout starts and 20–30% too few zero-strikeout starts.
- **That is a skew error.** Real strikeout counts are less right-skewed than a Poisson-type count, with extra mass at the bottom. A capped number of batters (ceiling on the top) plus early exits (mass at the bottom) produces exactly this.
- **Not all of it is shape.** The 3.4% mean bias inflates the upper tail too. Separating the two needs per-start predictions (T09).

### 3.2 The multiclass model: lock-zone reliability by rung

The specialist's result files hold reliability buckets per rung. Pooled over 2024–2026 test seasons, `raw_v2` predictions [D from V, `k_outs_results_raw_v2.json` `per_threshold[].model_cal_buckets`]:

| Family | Lock side | Rungs pooled | Band | n | Predicted | Actual | Gap | Naive SE |
|---|---|---|---|---:|---:|---:|---:|---:|
| K | YES (over) | K ≥ 2, 3 | 95–100 | 7,913 | 97.04% | 96.71% | −0.33 pp | 0.20 |
| K | NO (under) | K ≥ 8, 9, 10 | 95–100 | 23,264 | 97.87% | 97.64% | −0.23 pp | 0.10 |
| Outs | YES (over) | outs ≥ 10, 11, 12 | 95–100 | 12,412 | 96.39% | 95.85% | −0.54 pp | 0.18 |
| Outs | NO (under) | outs ≥ 19, 20, 21 | 95–100 | 6,935 | 97.20% | 97.72% | +0.52 pp | 0.18 |
| Outs | NO (under) | outs ≥ 19, 20, 21 | 90–95 | 9,687 | 92.48% | 93.23% | +0.75 pp | 0.26 |

Within one rung each row is a different start. Across rungs the same start repeats, so the pooled SEs are too small. The largest single-rung gap is "outs ≥ 10" at 95–100%: predicted 96.51%, actual 95.75% (n = 6,029 starts, SE 0.26 pp).

By season, the whole 95–100% band [V]:

| Family | 2024 | 2025 | 2026 |
|---|---|---|---|
| K (n ≈ 11,000 rungs) | 97.65 → 97.45 | 97.60 → 97.37 | 97.61 → 97.56 |
| Outs (n ≈ 7,000 rungs) | 96.72 → 96.57 | 96.66 → 96.79 | 96.87 → 97.08 |

Reading:

- **Strikeouts: slightly over-confident on both lock sides, with no hook-shaped asymmetry.** A model that learns the whole count distribution from data has already absorbed most of the early-exit mass.
- **Outs: the asymmetry is there.** Low-rung overs miss more than predicted and high-rung unders hit more than predicted. The first is early exits. The second is the pitch cap.
- **Every bucket here meets the blueprint rule** (Wilson lower bound at least claim minus 2 pp). For "K ≥ 2" at 95–100% the lower bound is 96.37% against a 95.17% requirement; for "outs ≥ 10" it is 95.21% against 94.51% [D].
- **Small gaps still matter over many legs.** A 0.33 pp shortfall costs 10% of a 30-leg ticket's hit rate, and 0.54 pp costs 15% [D: (0.9671/0.9704)^30 = 0.90; (0.9585/0.9639)^30 = 0.84].
- **Picks degrade more than bands.** At 70–85% floors the 2026 outs "over" picks ran 1.7–2.2 pp below prediction (for example 83.7% → 81.5%), against gaps between −0.6 and +1.4 pp in 2024 and 2025 [V, `k_outs_ladder_pick_calibration.json`]. §4.2 gives the likely cause.

### 3.3 Kalshi lock-zone prices in the specialist's sample

From the first edge test (v1 model, 2,458 K rungs, pre-game ask) [V, `kalshi_edge_results_raw_full.json`; SE and gaps [D]]:

| YES ask bucket | n | Mean ask | Hit rate | Hit − ask | SE |
|---|---:|---:|---:|---:|---:|
| 0–10c | 332 | 0.068 | 0.078 | +1.0 pp | 1.5 |
| 10–30c | 652 | 0.180 | 0.161 | −1.9 pp | 1.4 |
| 30–50c | 385 | 0.394 | 0.416 | +2.2 pp | 2.5 |
| 50–70c | 380 | 0.598 | 0.576 | −2.2 pp | 2.5 |
| 70–90c | 472 | 0.805 | 0.786 | −1.9 pp | 1.9 |
| 90c+ | 237 | 0.927 | 0.916 | −1.1 pp | 1.8 |

Lock-zone slices by the model's own rating:

| Slice | n | Model p | Hit | Cost incl. fee | P/L per contract (SE) |
|---|---:|---:|---:|---:|---:|
| YES, model 90–100% | 139 | 0.927 | 0.914 | 0.934 | −2.1c (2.4c) |
| NO, model 90–100% | 363 | 0.937 | 0.912 | 0.951 | −3.9c (1.5c) |

Reading:

- No bucket shows YES sides hitting above the ask by more than 1 SE. The 90c+ bucket is 1.1 pp below the ask before the 0.5c fee [D].
- The NO lock slice lost 3.9c, about 2.6 naive SE, one cell among roughly twenty. High-rung strikeout longshots came in a little more often than priced. Treat it as a caution against "NO on a high K rung" legs, not as a finding.
- This is consistent with Exp 320 (§2.3): legs priced above 90c lose at least the fee.

## 4. Why exposure drives pitcher-prop tails

### 4.1 Structure

A starter faces batters j = 1, 2, … until removed after N of them. With outcome O_j at each PA:

- K = Σ_{j ≤ N} 1[O_j = strikeout]
- BB = Σ_{j ≤ N} 1[O_j = walk]
- Outs = Σ_{j ≤ N} (outs recorded during PA j, including double plays and outs on the bases)

N is a stopping time. The manager decides on pitch count, runs, runners and the inning, all of which depend on the outcomes so far. Three couplings follow:

1. **Pitch cost.** Strikeouts and walks use more pitches than other outcomes: 4.77, 5.66 and 3.34 pitches per PA [S; SE 0.08, 0.14, 0.07]. A high-strikeout pitcher reaches the same pitch cap in fewer batters.
2. **Walks feed the hook.** A walk costs pitches and adds a runner. Walk-heavy outings end sooner, which thins the upper tail of BB.
3. **Outs are lumpy.** Managers change pitchers between innings. §4.2 measures it.

### 4.2 The outs distribution, measured

Actual share of starts by outs recorded, from the specialist's per-rung base rates [D from V, `k_outs_results_raw_v2.json` `outs.*.per_threshold[].base_rate`; n = 4,944, 4,954, 4,938]:

| Outs | 2024 | 2025 | 2026 |
|---|---:|---:|---:|
| 9 or fewer | 9.2% | 9.2% | **12.2%** |
| 10 | 1.6% | 1.7% | 1.6% |
| 11 | 2.4% | 2.0% | 2.4% |
| **12** | 7.0% | 7.4% | 7.6% |
| 13 | 4.2% | 4.1% | 4.2% |
| 14 | 4.9% | 5.2% | 4.7% |
| **15** | 19.0% | 20.1% | 18.9% |
| 16 | 5.3% | 6.0% | 6.2% |
| 17 | 6.2% | 6.2% | 6.2% |
| **18** | 22.0% | 22.1% | 20.6% |
| 19 | 2.9% | 2.4% | 2.5% |
| 20 | 2.5% | 2.4% | 2.3% |
| 21 or more | 12.8% | 11.4% | 10.6% |

- **Inning ends dominate.** Exactly 12, 15 or 18 outs accounts for 48.0%, 49.6% and 47.2% of all starts. Fifteen outs is 3.5–3.7 times as common as the average of 14 and 16. Eighteen is 4.8–5.1 times its neighbours.
- **Lines are not equally spaced in probability.** Moving an outs line from 14.5 to 15.5 changes the over probability by 19–20 pp. Moving it from 15.5 to 16.5 changes it by 5–6 pp.
- **Early exits jumped in 2026.** Starts of 9 outs or fewer rose by 3.0 pp (SE about 0.6 pp for the difference [D]). The survival curve dropped by about 3 pp at every rung from 10 to 15 (for example P(outs ≥ 12): 0.869, 0.872, 0.839). That is new mass below 10 outs, not a general shortening.
- **Strikeouts moved the same way.** P(K ≤ 1) was 8.4%, 7.9% and 9.4% [D from V]. FBQ-529's independent pipeline shows P(K = 0) rising from 2.10% to 2.46% and mean K falling from 4.79 to 4.69 [V].
- **Cause unknown.** Openers and bulk pitchers, injuries, and rule effects are all possible. Both pipelines count openers as starters. T02 splits it.

### 4.3 Exposure sensitivity

For a Poisson count with mean λ, ∂P(K ≥ k)/∂ln λ = λ·P(K = k − 1). The elasticity is the same whether λ moves through K rate or through expected BF [D, recomputed in this pass]:

| λ (expected K) | k = 3 | k = 5 | k = 7 | k = 9 |
|---:|---:|---:|---:|---:|
| 4.0 | 0.586 | 0.781 | 0.417 | 0.119 |
| 5.0 | 0.421 | 0.877 | 0.731 | 0.326 |
| 6.5 | 0.206 | 0.727 | 1.024 | 0.772 |
| 8.0 | 0.086 | 0.458 | 0.977 | 1.117 |

Multiply by the proportional error. A 5% error in expected BF (about one batter) moves an ATM rung by 4–5 pp and a low lock rung by 0.4–3 pp. A pitch cap that cuts exposure by 20% moves an ATM rung by 15–20 pp (exact check: λ from 5 to 4 takes P(K ≥ 5) from 0.560 to 0.371).

### 4.4 The early-exit floor

Conditioning on N, P(K < k) = Σ_n π_n · B(k − 1; n, p), where π_n = P(N = n) and B is the binomial CDF.

Illustration for an elite starter with K rate p = 0.30. The shares are **assumed** [P]; in-bucket values are exact binomials at the bucket's middle [D]:

| BF bucket | Assumed share | P(K ≤ 2) inside bucket | Contribution |
|---|---:|---:|---:|
| ≤ 10 (n = 8) | 3% | 0.552 | 0.0166 |
| 11–14 (n = 12, 13) | 4% | 0.228 | 0.0091 |
| 15–18 (n = 16, 17) | 10% | 0.088 | 0.0088 |
| 19–22 (n = 20, 21) | 25% | 0.031 | 0.0078 |
| 23–26 (n = 24, 25) | 40% | 0.0104 | 0.0042 |
| 27+ (n = 28) | 18% | 0.0038 | 0.0007 |
| **Total** | | | **0.047** |

Three ways to price the same "K ≥ 3" leg [D]:

| Method | P(K ≥ 3) | 30 such legs all hit |
|---|---:|---:|
| Fixed BF = 22, binomial | 97.9% | 52.9% |
| Poisson with the same mean (6.72) | 96.3% | 32.3% |
| BF mixture above | 95.3% | 23.6% |

More than half of the miss probability comes from the 7% of starts that end within 14 batters. Two measured anchors put this in context:

- League-wide, 9–12% of starts end with 9 outs or fewer (§4.2). The assumed 7% under 15 batters is the right order of magnitude for a good starter, not an extreme case.
- A **parametric** count model with fixed exposure makes this error (§3.1). A model that learns the full distribution from data mostly does not (§3.2): its "K ≥ 2" legs at 97.2% hit 96.8%. The remaining risk is a regime shift like 2026's.

### 4.5 Pitch-level facts from the one-day sample

All [S]: 15 games on 2025-07-04, extract saved as `CLA-031_scripts/sc_sample_slim.jsonl`.

| Quantity | Value |
|---|---|
| Pitches per PA: strikeout / walk / other | 4.77 (n = 254) / 5.66 (n = 85) / 3.34 (n = 798) |
| Taken pitches (ball, blocked ball, called strike) | 2,267 of 4,424 pitches (51.2%) |
| Called strikes among takes | 723 of 2,267 (31.9%) |
| Starters: BF, pitches, K, BB per start | 23.2, 87.7, 4.70, 1.40 (30 starters) |
| Starters: pitches and takes per BF | 3.78 and 1.90, so about 44 takes per start |
| Starters reaching the 19th batter | 26 of 30. Range 15–30 BF; none under 15 that day |
| Starter PAs by pass through the order | 38.8% / 38.5% / 21.6% / 1.1% (270, 268, 150, 8 of 696) |
| Starter K rate by pass | 20.4% / 19.8% / 20.7%; SE 3.3 pp on the third pass, so no conclusion on decay |

The file's columns include `n_thruorder_pitcher` and `pitcher_days_since_prev_game` [V, header], which the first draft could only assume.

### 4.6 Size ranking

| Driver | Typical size | Tag |
|---|---|---|
| Leash regime (pitch cap, return from injury, opener) | −15% to −40% exposure | [P] |
| Early-exit regime shift, season to season | 3 pp on every outs rung from 10 to 15 | [D from V], 2025 → 2026 |
| Confirmed lineup | 0.75% of K log loss | [D from V] |
| Whiff, CSW, velocity, leash, umpire, weather together | 0.45% of K log loss | [D from V] |
| Team hook tendency and bullpen workload | 0.2–0.3% of outs log loss | [V] |
| Umpire one called strike per 100 takes above average | about +1.9% K, −5% BB | [D on L+S+P], §5.5 |
| TTO decay in K rate | about 1.7% of expected K | [D on S+P]: 22.7% of PAs × 1.5 pp [P] × 23.2 BF = 0.08 K |

## 5. Model specification

The specification below is the challenger. The champion it must beat is the specialist's raw LightGBM multiclass model (baseline B4 in §8.3).

### 5.1 Data and schemas

All tables are parquet under a new research directory (suggested `research/mlb_pitcher/data/`). Every row carries `season` and `game_date_et`. ET slate dates follow the repo's CoS-064 rule.

**`mlb_pa.parquet`**, one row per plate appearance, 2021–2026.

| Column | Type | Note |
|---|---|---|
| `game_pk`, `at_bat_number` | int | key |
| `pitcher_id`, `batter_id`, `catcher_id`, `hp_ump_id` | int | catcher is Statcast `fielder_2`; umpire from the Stats API game table |
| `p_throws`, `stand` | str | batter side actually used |
| `is_starter`, `bf_index`, `tto` | bool, int, int | `tto = 1 + (bf_index − 1) // 9`; cross-check against `n_thruorder_pitcher` |
| `lineup_slot` | int | 1–9 |
| `inning`, `top_bot`, `outs_before`, `bases_before` | int, str, int, int | bases as a 3-bit mask |
| `score_diff_before` | int | fielding team minus batting team |
| `pc_before`, `pitches_in_pa` | int | starter's pitch count before the PA |
| `event` | str | K, BB, IBB, HBP, 1B, 2B, 3B, HR, OUT, DP, SF, SH, ROE, FC, OTHER |
| `outs_in_pa`, `runs_in_pa`, `runs_allowed_cum` | int | includes outs made on the bases during the PA |
| `exit_after` | bool | pitcher does not face the next batter |
| `exit_at_inning_end` | bool | exit coincides with the third out |
| `exit_note` | str | injury, ejection, weather or blank, parsed from the feed's substitution text |
| `next_batter_id`, `next_batter_stand` | int, str | for the platoon term in the hazard |
| `abs_challenged`, `abs_overturned` | bool | 2026 onward |

**`mlb_takes.parquet`**, one row per taken pitch (`description` in ball, blocked_ball, called_strike).

| Column | Note |
|---|---|
| `game_pk`, `at_bat_number`, `pitch_number` | key |
| `plate_x`, `plate_z`, `sz_top`, `sz_bot` | location and batter zone edges |
| `balls`, `strikes`, `pitch_type`, `stand`, `p_throws` | context |
| `called_strike_final` | the call that stood |
| `called_strike_original`, `challenged`, `overturned` | 2026 onward; null before |
| `hp_ump_id`, `catcher_id`, `pitcher_id`, `batter_id` | identities |

Automatic balls and strikes (pitch-clock violations; 23 of 4,424 pitches [S]) are excluded from takes.

**`mlb_starter_game.parquet`**, one row per starter-game: `y_k`, `y_bb` (official, including intentional), `y_ibb`, `y_outs`, `y_bf`, `y_pitches`, `y_h`, `y_er`, `listed_probable_id`, `was_scratched`, `is_opener_flag`. The cached `box_starters_{2023..2026}.parquet` files already hold `outs`, `battersFaced`, `numberOfPitches`, `strikeOuts`, `baseOnBalls`, `intentionalWalks`, `hits`, `runs`, `earnedRuns`, `gamesStarted` [V, footer].

**`mlb_asof_features.parquet`**, keyed by `(game_pk, pitcher_id, asof_tag)` with `asof_tag` ∈ {T-6h, T-60m, T-15m}. It stores `asof_ts_utc` and, for each feature block, `max_source_ts_utc`. A row is invalid if any `max_source_ts_utc` exceeds `asof_ts_utc`.

**`mlb_quotes.parquet`**: `venue`, `family` (K, BB, OUTS, HA, ER), `game_pk`, `pitcher_id`, `line`, `side`, `bid`, `ask`, `mid`, `quote_ts_utc`, `sched_start_utc`, `first_pitch_utc`, `volume`, `open_interest`.

**`mlb_pred.parquet`**: `game_pk`, `pitcher_id`, `asof_tag`, `model_version`, `code_sha`, `pmf_k[0..20]`, `pmf_bb[0..10]`, `pmf_outs[0..27]`, `pmf_bf[0..40]`, `n_param_draws`, `n_sims`.

Source notes:

- Statcast pitch rows give everything in `mlb_pa` and `mlb_takes` except umpire identity. Savant's `umpire` column is empty; `hp_ump_id` in the Stats API game table is filled for every game [V, `PLAN.md` line 128].
- Pitch-level 2018–2026 is in the Drive archive, about 1.15 GB [V, `PLAN.md`]. Restore it; do not re-download.
- Rule regimes: universal DH from 2022, pitch clock and shift limits from 2023 [P], ABS from 2026 [L].

### 5.2 Plate-appearance outcome model

For pitcher i, batter b, batter index j, pitch count c, umpire u, catcher q, in game g:

```
logit P(K)  = logit(K_lg) + θK_i + φK_{b,hand(i)} + γK·platoon + ψK(j, c)
              + ωK·w_reg·ΔCS_{i,u} + κK·w_reg·F_q + ρK_park + τK·(temp − 70)/10 + ε_g
logit P(BB) = same form with BB parameters and −ε_g·λ_BB
```

- **θ_i** is the pitcher's log-odds deviation from league. Season prior: θ_i ~ N(m_i, s²) with m_i = a0 + a1·θ_{i, prev} + a2·xK_i + a3·Δvelo_i + a4·stuff_i. xK is an expected K rate regressed on whiff and called-strike rates from prior seasons only. In-season update: beta-binomial with prior strength n0_K ≈ 70 BF [P] and n0_BB ≈ 170 BF [L]. Both are re-estimated by maximum likelihood on the training seasons.
- **φ_{b,hand}** is the batter's deviation against that pitcher hand, shrunk toward his overall rate and then toward league. Additive logits give the odds-ratio (log5) combination.
- **ψ(j, c)** is a smooth monotone function of batter index and pitch count. This is the TTO term. Following [L] it is continuous. A step at j = 19 is a challenger, not the default.
- **ε_g** is a day-level "stuff" effect, ε_g ~ N(0, σ²_day), shared with opposite sign by walks. σ_day is estimated from extra-binomial variance of K given BF (script q02, item 4).
- **ΔCS_{i,u}, F_q, w_reg**: umpire and catcher terms from §5.5.
- The remaining probability (HBP, HR, hit, out in play, double play) comes from a league-conditional multinomial scaled by pitcher and batter contact quality. It exists to move runners and runs, which drive the hook. It does not need to be sharp.

Stuff inputs. FanGraphs Stuff+ values are refit over time, so historical values are not point-in-time [P]. Use them only from dated snapshots. The specialist's as-of whiff, CSW and velocity features are the safe starting set.

### 5.3 Pitches per plate appearance

Pitches in a PA are drawn from the empirical PMF for the outcome class (K has minimum 3, BB minimum 4), tilted by pitcher and batter factors:

```
E[pitches | outcome o, i, b] = base_o × exp(η_i + ζ_b)
```

Starting values for base_o: 4.77 (K), 5.66 (BB), 3.34 (other) [S]; re-estimate on full seasons. η_i and ζ_b are shrunk log-ratios of each player's pitches per PA to league within outcome class. This preserves coupling 1 in §4.1. A pitch-level count-state chain is the P3 upgrade.

### 5.4 Hook hazard

Decision points d are the ends of each PA while the starter is in the game. The event is "does not face the next batter". Complete games are censored. Discrete-time hazard:

```
h_d = σ( α0 + α_team,season + α_mgr + α_i
       + s1(pc_d)                                  # monotone increasing spline
       + β1·(pc_d − L_i)+  + β2·(pc_d − L_i)−      # distance to this pitcher's leash
       + β3·IB_d                                    # decision falls at an inning boundary
       + β4·G19_d + β5·G19_d·IB_d                   # next batter starts the third pass
       + s2(runs allowed) + β6·runs_this_inning
       + β7·runners_on + β8·reached_of_last_3
       + s3(lead, inning)
       + β9·WIN_GATE_d                              # leading, fewer than 15 outs
       + β10·next_batter_platoon_adv + β11·next3_quality
       + β12·bullpen_rest + β13·offday_next + β14·doubleheader
       + β15·regime_flags )
```

- **Inning boundary.** β3 must be large: §4.2 shows a removal is 3.5–5 times more likely at the end of the fifth or sixth inning than one out either side. Validate the fitted model by reproducing the §4.2 table.
- **Leash L_i.** L̂_{i,g} is the weighted 80th percentile of the pitcher's last five pitch counts (weights 0.35, 0.25, 0.20, 0.12, 0.08), clipped to [45, 115]. A high percentile is used because performance exits censor pitch counts from below. In a build-up regime, L̂ = min(L̂, previous pitch count + 15) [P]. A publicly stated pitch cap overrides both. Uncertainty: σ_L = 7 pitches normally and 12 in a regime [P], re-estimated from residuals and sampled in simulation.
- **Opener and bulk regime.** A separate planned-short-start probability from role history (share of the pitcher's last 10 appearances in relief, team opener rate season to date). This addresses the mass below 10 outs directly and must be refit each season (§4.2).
- **Other regime flags** (all from information before the game): first two starts of the season, first three starts after 12 or more days off, previous pitch count ≤ 70, rookie or stated innings cap, September roster period, team clinched.
- **Manager and club.** α_mgr ~ N(0, σ²_m) nested in a team-season effect that follows an AR(1) across seasons. A new manager inherits the club mean. G19 gets a random slope by team-season. The specialist's team-level `hook_*` features are the non-structural version of this and set the bar (0.2–0.3% of outs log loss).
- **Exogenous exits.** Injury, ejection and weather exits are a separate small hazard: a constant per PA plus a rain term from the pre-game hourly forecast. Fit from `exit_note`.
- **Model class.** Champion: penalised logistic GAM with the monotone constraints above. Challenger: gradient-boosted trees with a monotone constraint on pitch count. Parameter uncertainty is carried by 20 bootstrap refits resampled by game.
- **Scale.** About 4,900 starter-games a season and 23 decision points each [S] gives roughly 113,000 rows a season [D]. Train on 2022 onward.

### 5.5 Umpire zone, catcher and the ABS regime

1. **League take model.** P̂(called strike | plate_x signed by batter side, normalised height (plate_z − sz_bot)/(sz_top − sz_bot), count, pitch group, pitcher hand). Fit on prior seasons only.
2. **Residual.** r = called_strike_final − P̂.
3. **Umpire index.** Z_u = 100 × mean(r) over the umpire's takes: extra called strikes per 100 taken pitches. Empirical-Bayes shrinkage Ẑ_u = Z_u · n_u / (n_u + k_Z), with k_Z = σ²_r / τ²_Z and both variances estimated from data. (The specialist used a fixed 3,000 takes [V].) Keep four regional sub-indices: top, bottom, and inside and outside by batter side.
4. **Pitcher-specific exposure.** ΔCS_{i,u} = mean over pitcher i's own historical take locations of [P̂_u − P̂], where P̂_u adds the umpire's regional indices.
5. **Catcher.** F_q is the same residual averaged by catcher, with umpire and pitcher effects fitted jointly.
6. **Response.** From the framing regressions [L], with 38 BF per nine innings [P] and 1 / 0.135 = 7.41 called strikes per run: ΔK ≈ 0.03932 × 38 / 7.41 = **+0.20 K per extra called strike** and ΔBB ≈ **−0.20 BB** [D]. A starter sees about 44 takes [S], so an umpire at Z = +1 adds 0.44 called strikes: +0.09 K (+1.9% of 4.7) and −0.09 BB (−5% of 1.8 [P]) [D]. Via §4.3 that is about 1.7 pp at a K ATM rung and 2.7 pp at P(BB ≥ 2). These are human-zone-era responses.
7. **Regime weight.** w_reg = 1 before 2026. From 2026, challenges remove the worst misses [L]. Estimate ρ_K and ρ_BB by regressing 2026 umpire K and BB residuals on pre-2026 Ẑ_u, and set w_reg = ρ. Until estimated, the pre-registered prior is 0.5. From mid-2026 use within-regime Ẑ_u on final calls.
8. **Second-order path.** A bigger zone shortens counts, saves pitches and prevents runners, which lengthens the outing. Include the umpire term in pitches per PA with a coefficient estimated in T11.

**Availability.** The specialist's plan says the HP umpire is known the morning of the game [V, `PLAN.md` line 112; its source is not given]. Within a series the crew rotates, so the next game's HP umpire is usually the previous game's first-base umpire [P]. T11 measures both. Features at T-6h may use only what was captured by then.

**Expectation.** The specialist's umpire features were part of a bundle worth 0.45% of K log loss. Treat the full umpire model as a small calibration term.

### 5.6 Engines

**Engine A, exact and fast.** Assume outcomes and removal are independent given covariates.

```
P(K ≥ k) = Σ_n π_n(x) · [1 − F_PB(k − 1; p_1 … p_n)]
```

π_n comes from running the hazard forward over an expected game path. F_PB is the Poisson-binomial CDF by dynamic programming. There is no Monte Carlo error.

**Engine B, joint simulation.** State: inning, outs, bases, score, pitch count, batter index, runs allowed.

```
for each parameter draw (θ, φ, L, hazard refit, Ẑ_u, ε_g):
    for each simulated game:
        while starter is in:
            draw outcome from §5.2; draw pitches from §5.3
            advance runners, outs, score; add pitches
            draw removal from §5.4; draw exogenous exit
        record K, BB, outs, BF, hits, earned runs
```

Use 200 parameter draws × 500 games = 100,000 simulations per starter for any leg rated 97% or higher, as the blueprint requires. Sampling error at p = 0.99 is √(0.99 × 0.01 / 100,000) = 0.03 pp [D]. Screening can use 10,000. All pitcher props and their correlations are read from the same simulations.

### 5.7 Markets and settlement

| Family | Venue evidence | Output | Settlement points to verify |
|---|---|---|---|
| Strikeouts | `KXMLBKS`, full ladder, 34.7k markets in 2026 [V] | P(K ≥ k), all rungs | Scratched or relief-used listed pitcher (D9). Suspended games |
| Outs recorded | `KXMLBOUTS`, 2.4k markets, asks 30–70c only [V]. Dabble expected [V, plan] | Full PMF on 0–27, never a smooth fit | Suspended games; Dabble void rules |
| Hits allowed, earned runs | `KXMLBHA`, `KXMLBERA` [V]; untested | From Engine B | Official scoring changes after the game |
| Walks allowed | No Kalshi series evidenced. Not in the Odds API harvester list [V, `harvest_historical_odds.py` lines 65–66] | P(BB ≥ k) | Whether intentional walks count |

### 5.8 Calibration and certification

Follow `MODEL_BLUEPRINT.md` Layer 3, with one change supported by evidence: the specialist found isotonic recalibration on one or two seasons made every cell worse [V]. Default to raw probabilities and apply a calibrator only if it beats raw out of sample on pooled seasons. A bucket is certified only when its out-of-sample Wilson lower bound is at least the claimed probability minus 2 pp, checked **per rung and side**, not on the pooled band (§3.2 shows pooled bands hide opposite-signed rung errors). Certified buckets go in a machine-readable file that mirrors `research/gamelines_certified_buckets.json` (suggested `research/mlb_pitcher_certified_buckets.json`). Market prices stay separate from the pure model probability.

## 6. Where an edge could exist, and where it will not

| Candidate | Evidence so far | Test | Prior |
|---|---|---|---|
| Lock-zone K rungs (YES low, NO high) | Sample: YES 90c+ hit 1.1 pp under the ask; NO lock slice lost 3.9c (§3.3) | T01 on the full panel | Low |
| Thin rungs that fail the pre-game quote filters | 2,904 of 31,386 valid rows failed the spread and ask filters [D from V]. Untested. Maker fills there face adverse selection (§2.1) | T01 by spread bucket; shadow quotes in 2027 | Low to unknown |
| K at 3–6 h before first pitch | Model tied with the mid; EV > 5c slices +4c at 1.3–1.6 SE, chosen among many [V] | Forward test only | Low |
| Short-leash and opener regimes | Exposure shifts of 15–40% [P]; early-exit share moved 3 pp in a year | T02, then market calibration inside regime flags | Low to moderate; the one untested idea with a mechanism |
| Outs on Kalshi | Market clearly better; hook features did not close the gap | None | Very low. Stop |
| Umpire on walks | No walks market found | T12 | Not testable yet |
| Main-line K at first pitch | Two negative tests | Do not retest | Very low |

## 7. Cost and break-even arithmetic

### 7.1 Kalshi fees

Taker fee per order = ceil(0.07 × C × a × (1 − a) × 100) / 100 dollars for C contracts at price a [V for the per-contract form, FBQ-529 `.py` lines 146–148; order-level rounding is [P], verify in T01]. The specialist used a maker fee of 0.0175 × a × (1 − a), described as Kalshi's published formula [V, `REPORT.md`; not independently checked].

| Ask a | Taker fee per contract, large order | Taker fee, one contract | Break-even p, large order |
|---:|---:|---:|---:|
| 0.50 | 1.75c | 2c | 0.5175 |
| 0.85 | 0.89c | 1c | 0.8589 |
| 0.90 | 0.63c | 1c | 0.9063 |
| 0.93 | 0.46c | 1c | 0.9346 |
| 0.95 | 0.33c | 1c | 0.9533 |
| 0.97 | 0.20c | 1c | 0.9720 |
| 0.99 | 0.07c | 1c | 0.9907 |

[D]. One-contract orders at 0.97 or above need p above 0.98 to break even. Report every ROI under both conventions.

### 7.2 Sample needed to certify a bucket

Smallest n at which the Wilson 95% lower bound reaches claim − 2 pp when the observed hit rate equals the claim, for independent legs [D, recomputed by direct search]:

| Claimed p | Required lower bound | n |
|---:|---:|---:|
| 0.90 | 0.88 | 1,015 |
| 0.95 | 0.93 | 626 |
| 0.97 | 0.95 | 457 |
| 0.99 | 0.97 | 280 |

Rungs on one ladder are nested, so count at most one leg per pitcher-game per bucket. Three test seasons give about 14,800 starts, which is ample: the single-rung buckets in §3.2 have 1,400–11,800 starts each.

## 8. Leak-free walk-forward design

### 8.1 As-of rules

| Input | Earliest honest timestamp | Backtest rule |
|---|---|---|
| Probable starter | Days ahead; can change | Use the probable listed at `asof_ts`. Score scratches by the venue's settlement rule, not by dropping them |
| Player skill states | End of previous slate date | Update by slate date. Doubleheader games never feed each other |
| Lineups, catcher | When posted, usually 2–4 h before first pitch [V, plan; unsourced] | Stats API lineups are final values. T-6h uses a projected lineup (the specialist's `proj_lineup.py` approach). The confirmed lineup is worth 0.75% of K log loss, so mislabelling it is the largest available leak |
| HP umpire | Rotation prediction earlier; confirmation later | §5.5 availability rule |
| Weather, roof | Forecast issued before `asof_ts` | Never the game-time observation in the schedule feed (D5) |
| Park factors | Prior seasons only | Recompute walk-forward. Published multi-year windows include future seasons [L] |
| Stuff grades, expected stats | Snapshot date | No retroactively refit values |
| Leash and regime flags | Prior starts and dated news | A stated pitch cap needs a publication timestamp |
| Quotes | `quote_ts` < actual first pitch | Hourly candles are coarse. Scheduled and actual start differ on delay days: use `first_pitch_utc` |
| Hazard and outcome coefficients | Fit on games before the fold | Frozen within a fold except pre-registered monthly refits |

Every feature block stores its `max_source_ts_utc`. The evaluation harness rejects any row that violates the as-of rule and reports the count.

### 8.2 Folds

**Outcome folds (no prices).**

| Fold | Train | Test | Purpose |
|---|---|---|---|
| O1 | ≤ 2023 | 2024 | All hyperparameter tuning happens here |
| O2 | ≤ 2024 | 2025 | Confirmation |
| O3 | ≤ 2025 | 2026 | Confirmation in the ABS and high-early-exit regime |

Within a test season, player states update daily. Coefficients are frozen at season start, with an optional refit on the first of each month using data through the previous day. Aggregate 2024–2026 results for the champion are already known (§3.2), so these folds are not blind for the research programme. Only 2027 is.

**Priced folds (2026 Kalshi panel).** P1 Apr 1–Jun 15, P2 Jun 16–Aug 15, P3 Aug 16–Sep 27, matching FBQ-529's windows [V]. The model is the O3 model. No 2026 price enters model fitting. The only price-fitted quantity is the blend slope in §8.4, fit on earlier priced folds only.

**Sealed forward fold.** The 2027 season. Freeze code and hypotheses before Opening Day, record the code hash, and log every forecast at T-6h, T-60m and T-15m with real quotes.

### 8.3 Baselines

| ID | Baseline |
|---|---|
| B0 | League survival curve from the training seasons |
| B1 | FBQ-529's base count model re-implemented, scored on all rungs |
| B2 | Fixed-BF Poisson-binomial with the §5.2 rates |
| B3 | Engine A with an empirical BF PMF by leash tercile (no hazard model) |
| **B4** | **Specialist raw LightGBM multiclass (v2 for K, v3 for outs). The champion** |
| M1 | Kalshi pre-game mid; M2 the executable ask plus fee |

### 8.4 Metrics and tests

- **Counts:** ranked probability score per starter-game for K, BB and outs; log score of the exact count.
- **Tails:** log loss on rungs where the model puts a side at 0.90–0.98, split by side; reliability per rung and side for 0.90–0.95 and 0.95–1 (the §3.2 table, reproduced for each model).
- **Exposure:** log score of BF; Brier for P(outs ≥ 15), P(outs ≥ 18), P(outs ≤ 9); reproduction of the §4.2 outs table by season.
- **Against the market:** paired Brier and log-loss differences against M1. Encompassing fit logit(y) = logit(p_mkt) + β·[logit(p_model) − logit(p_mkt)]: β > 0 with an interval excluding zero means the model adds information.
- **Returns:** ROI at ask net of the exact fee for one pre-registered rule (model probability minus cost above 2c), under both fee conventions.
- **Leg selection for priced tests**, fixed in advance, one per pitcher-game per family: (a) the rung with mid nearest 0.50; (b) the highest k whose YES ask is in [0.88, 0.97]; (c) the lowest k whose NO ask is in [0.88, 0.97].
- **Uncertainty:** bootstrap by ET date (primary) and by game (secondary), B = 2,000. Benjamini–Hochberg and Holm across the primary family.
- **Harness:** run `frozen_evaluator.py` and `blind_recompute.py` on the P3 predictions, and apply the three CoS-064 guardrails (no synthetic prices, ET slate joins, maker claims only with shadow-quote fills).

### 8.5 Power

For a hit-rate gap δ over cost, one-sided 5% test, 80% power, n = 6.18 × p(1 − p) / δ² independent legs [D]:

| Leg type | p | δ | n |
|---|---:|---:|---:|
| ATM | 0.50 | 2 pp | about 3,860 |
| ATM | 0.50 | 5 pp | about 620 |
| Lock | 0.93 | 1.5 pp | about 1,790 |

FBQ-529's cells of 67–393 sides could only have detected gaps near 10 pp. The specialist's 2,460 rungs can rule out about 5c, as its report says. One season of all pitcher-games supports a 2 pp test on an always-bet rule.

### 8.6 Pre-registered hypotheses and gates

| ID | Hypothesis | Primary? | Prior after this review |
|---|---|---|---|
| H1 | Kalshi K-ladder sides priced ≥ 0.90 hit above ask plus fee (T01, no model) | Yes | Low: the sample says no |
| H2 | The structural engine beats B4 on outs: lower log loss, and both lock-side gaps in the 95–100% band inside ±0.25 pp, in O2 and O3 | Yes | Moderate |
| H3 | The hazard model beats B3 on BF log score and reproduces the §4.2 outs table within 1 pp per cell | Yes | Moderate |
| H4 | Encompassing β > 0 for at least one K leg family in P2 and P3 | Yes | Low |
| H5 | Umpire terms improve K and BB log loss, before and within the ABS regime | No | Low |
| H6 | Market sides are miscalibrated inside short-leash and opener regime flags | Yes | Low to moderate |
| H7 | Pre-game rain risk predicts early exit beyond the market | No | Unknown |
| H8 | The 2026 rise in starts of 9 outs or fewer is mostly planned short starts, predictable from role history | No | Unknown |

Gates:

- **G1, shape.** H2 holds with date-cluster intervals excluding zero in both O2 and O3. Passing G1 qualifies the structural engine to replace B4 for **certification use only**. If it fails, keep B4 and shelve the hazard build.
- **G2, market.** H4 holds in P2 and P3, and P3 net-fee ROI is positive with both cluster intervals above zero and BH q ≤ 0.05.
- **G3, forward.** At least 40 ET dates and 400 legs per family in 2027 with H4 and positive closing-line value before any stake.
- **Kill.** If H1 and H4 both fail, stop price work on pitcher props for 2027. The certification track (G1) continues only if Dabble lists pitcher legs that the ticket builders want.

## 9. Implementation tickets

Owner key: FB = Freebuff (harvests, backtests, sweeps). OC = OpenCode (implementation). All tickets: research only, no live wiring, no SQLite opens, no secrets, no git push.

| ID | Pri | Owner | Task | Inputs | Acceptance |
|---|---|---|---|---|---|
| T01 | P0 | FB | Run and verify `CLA-031_scripts/q01_kalshi_k_ladder_calibration.py`: calibration of every rung by side, price bucket and spread bucket; both fee conventions; one-leg-per-pitcher-game lock tables; month stability; `result` value counts before filtering (void rows); how the 429 unmatched rows resolved. Read the `KXMLBKS` rules for scratched pitchers and order-level fee rounding | `fbq529_work/kalshi_k_quotes.parquet`, `box_starters_2026.parquet` | H1 answered with date-cluster intervals; D9 answered with a rule citation; note appended to FBQ-529 that its fold results covered one rung per pitcher-game |
| T02 | P0 | FB | Run and verify `q02_starter_exit_pmf.py`: BF, outs and pitch PMFs by season, early-exit rates, K-given-BF dispersion, leash-regime shifts. Add a split of starts with ≤ 9 outs into planned short starts (pitcher mostly a reliever in his last 10 appearances) and true early exits, by season, month and team | `box_starters_{2023..2026}.parquet`, `games_*.parquet` | Reproduces the §4.2 table within 0.5 pp; answers H8; replaces the [P] shares in §4.4 |
| T03 | P0 | FB + ops | Restore pitch-level Statcast 2018–2026 from the Drive archive (do not re-download). Build `mlb_pa`, `mlb_takes`, `mlb_starter_game`. Pull all four umpires per game and ABS challenge events from the Stats API feed | Drive archive logged by the specialist; Stats API | K, BB, outs, BF and pitches reconcile to box scores in ≥ 99.5% of starter-games; schema as §5.1; on the 2025-07-04 slice, reproduces §4.5 exactly |
| T04 | P0 | OC + ops | 2027 capture readiness before Opening Day. Record order books for `KXMLBKS`, `KXMLBOUTS`, `KXMLBHA`, `KXMLBERA`, `KXMLBSTARTER`; inventory any pitcher-walks series; capture the Dabble MLB board from spring training; snapshot probables, lineups, officials and forecasts at T-6h, T-60m, T-15m with capture timestamps | Recorder config (a request to the owner; this ticket edits no live code) | Dry run on spring games yields `mlb_quotes` and `mlb_asof_features` rows that pass the as-of check; first-seen timestamps for lineups and HP umpire logged |
| T05 | P0 | OC | Restore the champion. Rebuild the specialist feature store and rerun `k_outs_walkforward.py` (`raw_v2`, `raw_v3`) with full-PMF output: K 0–15, outs 0–27. Persist out-of-sample predictions | `research/mlb_specialist/` code; restored box and aggregate tables | Log loss matches `REPORT.md` to 4 decimals; per-rung reliability matches §3.2; predictions written to `mlb_pred` as model `B4` |
| T06 | P1 | OC | Hook hazard (§5.4): GAM champion, boosted challenger, leash estimator, opener regime, manager and club effects, exogenous-exit hazard, 20 bootstrap refits | T03 | H3 on O1 for tuning; reproduces the §4.2 inning-end ratios; test for a hazard jump at batter 19 at fixed pitch count, by team-season |
| T07 | P1 | OC | PA outcome model and priors (§5.2), pitches per PA (§5.3); estimate n0_K, n0_BB, σ_day | T03 | Walk-forward K% and BB% log loss beats a season-to-date rate on O1 |
| T08 | P1 | OC | Engine A and Engine B writing `mlb_pred` | T06, T07 | Engine B with hazard and outcomes made independent reproduces Engine A within 0.1 pp; 100k-simulation runtime reported |
| T09 | P1 | FB | Outcome folds O1–O3 against B0–B4: H2, H3, and the mean-versus-shape split of the §3.1 tail errors | T05, T08 | Gate G1 decision stated with date-cluster intervals |
| T10 | P1 | FB | Priced folds P1–P3 on the full 2026 ladder for B4 and, if G1 passed, the structural engine: H4, H6, ROI under both fee conventions, frozen evaluator and blind recompute | T01 panel, T05 | Gate G2 decision stated; no price used in fitting |
| T11 | P2 | OC + FB | Umpire and catcher model (§5.5): take model, indices with estimated shrinkage, pitcher-specific ΔCS, regime weights ρ_K and ρ_BB from 2026, rotation-rule accuracy, first-known timestamps | T03, T04 | H5 on O2 (human zone) and O3 (ABS); τ_Z, k_Z, ρ reported with intervals; gain over the specialist's `ump_called_rel` feature reported |
| T12 | P2 | FB + OC | Walks, hits allowed and earned runs: settlement audit per venue, historical lines where harvested, calibration tables | T04, T08 | Calibration tables for P(BB ≥ k); venue list for each family |
| T13 | P2 | OC | Calibration layer and `mlb_pitcher_certified_buckets.json` (§5.8), per rung and side | T09 | Buckets certified only where the Wilson rule holds out of sample in both O2 and O3 |
| T14 | P3 | OC | Pitch-level count-state chain; self-built pitch-quality model trained walk-forward; rain-delay exit term (H7) | T03 | Each beats its simpler counterpart on O1 before touching O2 or O3 |
| T15 | P3 | FB | Verify every remaining [P]: K-rate stabilisation, K rate by pass on full seasons, build-up increments, crew rotation, lineup and umpire posting times, BB per start | Web; T03 tables | Register entries added to `research/library/` |

Order: T01, T02 and T05 first (cached data and existing code). T03 and T04 in parallel. Then T06–T08, T09, T10. T04 has a hard date: without 2027 capture there is no forward test.

## 10. Open items and risks

- **Still unrun.** `q01` and `q02` have never been executed. Their column names were checked against the parquet footers in this pass and match, with one unknown: `q01` assumes `tip_ts` is in epoch seconds. `q01` now also prints `result` value counts before filtering.
- **Still unverified.** Everything tagged [P]. The scratch-settlement rule for pitcher markets (D9). Order-level fee rounding. The maker fee formula. Posting times for lineups and the HP umpire.
- **One-day sample.** All [S] values come from 15 games. They agree with the first draft's priors for pitches per PA, but K rate by pass and BB per start need full seasons (T03, T15).
- **Correlated rows.** The pooled SEs in §3.2 and §3.3 treat rungs as independent. Rungs of one start are nested, so true SEs are larger. Single-rung rows are safe.
- **The 2026 early-exit shift.** Measured in one pipeline and matched in direction by a second. Its cause is unknown. If it is opener usage, it is forecastable and the regime term in §5.4 handles it. If it is injuries or a rule effect, low-rung lock legs carry a risk the training data understates.
- **Regime risk.** 2026 was the first ABS season, so within-regime umpire data is one season deep. Mean K per start fell 2.1% from 2025 to 2026 [D from V]. League baselines must be re-estimated walk-forward.
- **Selection in the price panels.** FBQ-529's panel required volume ≥ 100 and spread ≤ 5c [V]. The specialist's was a random 7% sample of settled markets. Neither covers thin rungs, and the shadow simulator has zero MLB rows [V].
- **What would change the verdict.** T01 showing lock-bucket hit rates above cost with date-cluster intervals excluding zero would reopen the price track. T09 failing H2 would mean the existing multiclass model is already the right tool and the hazard build should stop.

## Appendix: how the new numbers were produced

All with single `jq` programs; no intermediate state other than the saved sample extract.

| Result | Input | Method |
|---|---|---|
| §3.1 spread table | `fbq529_….json` `historical_season_wf[1,2].NB2_CREATIVE.hit_by_k` | mean = Σ P(K ≥ k); second moment = Σ (2k − 1)·P(K ≥ k); k = 1…12 |
| §3.2 rung table | `k_outs_results_raw_v2.json` `per_threshold[].model_cal_buckets` | n-weighted mean of `pred` and `hit` across 2024–2026 for bands 90–95 and 95–100 |
| §3.3 | `kalshi_edge_results_raw_full.json` `k.market_calibration_yes`, `k.{yes,no}.by_model_p_band` | read directly; SE = √(h(1 − h)/n) |
| §4.2 | `k_outs_results_raw_v2.json` `outs.*.per_threshold[].base_rate` | differences of adjacent survival rates |
| §4.5 | `mlb_specialist/samples/sc.csv` → `CLA-031_scripts/sc_sample_slim.jsonl` | group pitches by `(game_pk, at_bat_number)`; starter = pitcher of each half's first PA |
| §4.3, §4.4, §7.2 | none | Poisson, binomial and Wilson formulas evaluated directly |
