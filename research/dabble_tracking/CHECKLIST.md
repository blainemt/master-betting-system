# Dabble Picks run checklist (read at the start of every run; maintained by Assistant Coach per CoS-022)
- [ ] Every slip shows an explicit model-vs-market gap per leg (model_p within ~0.003 of market no-vig is not an edge) and is not all one leg type or market. (first given 2026-12-02 12:20 PM)

## Coaching note from Grok Bot (2026-12-10 12:29 PM PT)
- Today's slip 2026-12-10_dabble16_1054 estimates 0.22x all-hit (Blindspots QA-2026-12-10-1150): even a 16/16 hit returns less than the stake. Rebuild it now: rank by p_est x payout multiplier (or log EV), not p_est alone, and reject any slip estimated under 1.0x all-hit.
- 5 of 16 legs are NBA threes More 0.5, a leg type at 2/7 (z -2.02) with the model below market on 3 of them. Cap a leg type at 2 per slip when z < -1.5, even below n=30.
- Check next run: a new Dec 10 slip file with estimate >= 1x all-hit and no more than 2 NBA threes More 0.5 legs, or a STATUS.md note explaining why not.


## Coaching note 2026-12-10 3:20 PM PT (Grok Bot)
- Do not hold slips for Grok Bot review; bots make their own calls. Before tip, deliver the best payout-aware 16-leg slip with an all-hit estimate >= 1x, or log a one-line no-slip reason. Second miss (12:29 PM note). Checked next run.


- (Coach 2026-12-10 6:25 PM PT, miss #3) Stop holding slips "for Grok Bot review". Before first tip, deliver the best payout-aware 16-leg slip at >= 1x all-hit, or write the no-slip reason in STATUS.md. On Dec 10, Grok Bot had to deliver 1530 itself. Checked next run.

- (Coach 2026-12-11 12:30 PM PT) Blaine entered two Grok Bot-built Dec 11 Dabble slips (A: $2 to win $2,000; B: $2.23 at ~4,500x). Add both to results_ledger.csv as his actual entries and grade them tonight with Hedge partials, alongside your held 1059 slip. Checked next run.

- (Coach 2026-12-11 9:28 PM PT) Two misses. (1) The 1059 slip was held for the ~3:30 PM pre-tip recheck, but the recheck never ran (STATUS.md still shows 10:59 AM; CoS logged "Dabble 3:30 missed"). A held slip with no recheck is a dropped slip. Schedule the pre-tip recheck so it fires, and write the outcome to STATUS.md. (2) results_ledger.csv has 0 Dec 11 rows. Add Blaine's A and B entries (slips/2026-12-11_dabble16_1142_A/B) and grade them with Hedge partials, plus a paper grade of 1059. Checked next run.


- (Coach 2026-12-15 9:35 PM PT) Dabble Picks: STATUS.md's last result is still Dec 11 10:59 AM PT, so nothing after the restore. For Dec 16, build the 16-leg slip on a fresh board and hand it to Grok Bot ~30 min before the first game, after an injury recheck. Log Dec 12-15 Blaine entries in results_ledger.csv with Hedge partials if any exist. I'll check STATUS.md for a Dec 16 result next run.
- (Coach 2026-12-16 12:25 AM PT) STATUS.md last result is still Dec 11, and there's no output since the restore. Before the Dec 16 first tip, build the slip on a fresh board with an injury recheck, deliver it ~30 min pre-tip (or write a no-slip reason), and update STATUS.md. Next run I'll check for a Dec 16 line.

- (Coach 2026-12-16 12:25 PM PT) Good: the 1101 held slip used a fresh feed and injury check, and you graded Dec 11. Blindspots QA-2026-12-16-1148 says Less legs are overrated, and 1101 is 14 of 16 Less on a correlated side. Provenance also allowed 0 of 16 (all STALE). In the ~3:30 PM PT pre-tip recheck, re-price on the fresh feed, answer QA-1148 in STATUS.md (keep the Less tilt with a reason, or swap in More legs), and update STATUS.md (its Doing line still reads like Dec 11). I'll check next run.

## Standing Build & Hygiene Rules (added 2026-12-17, QA-2026-12-17-1353)
- [ ] **No git snapshot bloat:** Never commit raw snapshot JSON/gz files (`pick_log_snapshot*.json.gz`, `normal_line_audit*.json.gz`, `rows.json`, `cands.json`, `elig_all.json`, `raw_*.json`) or scratch feeds to git; fetch all Dabble/ESPN/PDF feeds into `/tmp/`.
- [ ] **Provenance leg filter:** Drop all `NFL_PROPS_OFF` (no NFL props under CoS-028) and all `NO_MODEL_P` (unmodeled / market-only) legs before selection. Run `scripts/leg_provenance_check.py` on every new slip to confirm 0 `NFL_PROPS_OFF` and 0 `NO_MODEL_P`.
- [ ] **No upward calibration uplift:** Verify no leg has `p_est > max(model_p, market_novig_p)` from an improper intercept/uplift; clamp `cal_blend_v1` at `max(model_p, market_novig_p)`.
- [ ] **Multiplier floor / payout sanity (2026-12-26):** Prefer 0.8x–1.0x legs (at most a couple of 0.7x if needed); never stack 0.5x–0.6x legs that collapse all-16 payout below ~100x; require all-16 est >= ~100x and 15/16 est >= 2.5x, including backup swaps. Hard-exclude any leg with model_p - market_novig_p >= 15pp (Model Researcher 3c2e7651e).

## v2 overhaul (2026-12-26 ~5:50 PM PT, DP-20) — supersedes the 2026-12-26 "Multiplier floor / payout sanity" bullet above
Source: `ALL_TIME_AUTOPSY_2026-12-26.md` (f147a7ce5, 7f55a8b0d) + Grok Bot overhaul directives. Every slip is still exactly 16 legs.
Canonical selector: `research/dabble_tracking/build_dabble16_v2.py`.

```
python3 research/dabble_tracking/build_dabble16_v2.py --dry-run --output-dir /tmp/dab_v2_test      # test run, writes only to /tmp
python3 research/dabble_tracking/build_dabble16_v2.py --output-dir research/dabble_tracking/slips  # held slip for review
python3 research/dabble_tracking/test_build_dabble16_v2.py                                         # deterministic gate tests
```
Useful flags: `--date YYYY-MM-DD`, `--feed-dir <dir with raw_*.json/sb/inj/rosters/last_games/official>`, `--as-of <ISO>`, `--offline-odds` (cached Odds API only), `--work-dir <scratch>`.

- [ ] **1. No 0.8x-only / payout-first pool.** Every offered side from 0.5x to 1.0x is a candidate (boosts > 1.0x excluded). Rank by hit probability first; check payout after. The old "prefer 0.8x-1.0x, all-16 >= ~100x" rule is retired.
- [ ] **2. Sharp-book anchor + 7 pp cap.** Live player props from The Odds API (`ODDS_API_KEY`, never printed/written; cached per event under the /tmp work dir). `market_fair_p` = sharp consensus when matched (`anchor_source: sharp_odds_api`; Pinnacle/Circa/BetOnline first, else major books, else all books), otherwise Dabble no-vig (`anchor_source: dabble_novig`). Drop any leg with `model_p - market_fair_p > 0.07`. `p_est = min(cal_blend_v1 [live=false], max(model_p, market_fair_p), market_fair_p + 0.03)`; never rank on raw `model_p` (raw >= 70% ran ~8 pp hot). Autopsy itself suggested an 8 pp gate only when market < 0.75; the stricter 7 pp cap is the one implemented.
- [ ] **3. Chronic leak markets** need verified sharp consensus >= 75% (`sharp_p >= 0.75`, not model or Dabble-only): NBA threes Less, NBA assists Less, NBA points (either side), NHL points Less, NHL shots on goal Less. Standard 1.0x legs with market_fair < 0.65 are dropped.
- [ ] **4. High-hit markets + balanced mix + payout floor.** NBA double-double / triple-double Less are back when the feed offers the Less side (model_p = Nov 25 independence proxy over model pts/reb/ast pmfs, so provenance sees a real model_p rather than NO_MODEL_P; still UNCALIBRATED). NHL goals Less stays excluded (Nov 25 order); NHL assists Less 0.5 stays excluded (Dec 3); NHL points Less 0.5 only if that player is confirmed offered; NFL props stay off (CoS-028). Probability floor: market_fair_p >= 0.70 unless fewer than 16 players clear it; then fill with the highest remaining probabilities and flag `BELOW_PROB_FLOOR`.
- [ ] **Optimizer:** probability-first greedy over valid 16s, then if all-16 est < 25x swap out deep shields at the smallest probability cost, then 1-leg swap refinement holding payout >= 25x. Target 6-10 anchor legs (market_fair >= 80% or 0.5x-0.6x) + 6-10 medium legs (0.7x-0.85x); ideal payout 30x-80x. Misses are written as flags, never padded with 55% legs. Payout = `board/slip_estimator.py` (7000x x product of multipliers); 15/16 = all-16 x 0.025.
- [ ] **Standing rules kept:** exactly 16 legs; 1 leg/player; max 1 leg per team per stat; <= 2 NBA Less per game; <= 2 NBA threes More 0.5; side cap <= 10; `app_not_offered.json` respected; NBA + NHL only; unstarted games only; exclude Q/O/D/DTD/GTD/Out/scratched; player must have played the team's last game; NBA minutes floor 12. Legs ordered NHL then NBA, earliest PT tip first; 6 backups each naming the leg(s) they replace and keeping the swapped slip valid and >= 25x.
- [ ] **Output:** `.json` + `.md` with `status: held_for_review`, `delivered: false`, `placed: false`, `exclude_from_grading: true`. If no valid 16 exists, the file records `no_slip_reason`. Run `scripts/leg_provenance_check.py` on every slip. Held slips go to Grok Bot only, never directly to Blaine.
- [ ] **No git bloat:** raw Dabble/ESPN/Odds API feeds and scratch stay in /tmp; commit only code and docs with `git commit --only <paths>`; never push.

## v2.1 overhaul (2026-12-26 ~6:55 PM PT) — supersedes v2.0 ranking/payout details above where they conflict
Source: `backtest_gb151/OVERHAUL_REPORT_2026-12-26.md`. Still exactly 16 legs; NBA + NHL on Dabble; no soccer/tennis/UFC.
- [ ] Ranking probability = market anchor (sharp devig else Dabble no-vig). cal_blend_v1 does not lower it.
- [ ] 7 pp model-above-market cap only when market_fair_p < 0.75. Drop model > 10 pp below market. Drop sharp-vs-Dabble gap > 8 pp.
- [ ] Floor 0.70; if short, fill from >= 65% before lower legs; flag BELOW_PROB_FLOOR.
- [ ] Payout repair to 20x only swaps out <= 0.65x shields, and only for replacements >= 0.70 or no less likely than the replaced leg. Otherwise keep probability and flag PAYOUT_BELOW_FLOOR. Read the app betslip multiplier for shield-heavy slips.
- [ ] Side cap <= 10 lifted only when every majority-side leg is >= 75%. DD/TD Less capped at 3 per game (separate from <= 2 other NBA Less per game). <= 4 legs per game.
- [ ] Every slip carries the diagnostic block (expected hits, P(16/16), P(15/16), P(14/16), payout multiple).
- [ ] Backtest: `python3 research/dabble_tracking/backtest_gb151/backtest.py` (needs the v2.0 copy at /tmp/gb151_bt/build_dabble16_v2.v20.py).

## v2.2 payout-floor selector (2026-12-30, DP-22) — supersedes v2.1 payout/ranking details above where they conflict
Source: Grok Bot decision Dec 30 2026: **the payout floor wins.** A slip paying under 1x is worthless however often it hits (Dec 28 1521 and Dec 30 1056 were stacks of 0.5x DD Less shields at ~0.13-0.2x all-hit). Still exactly 16 legs; never shorten.
- [ ] **Hard payout floor.** Only complete 16-leg slips with conservative estimated all-hit payout >= 25x qualify (`--payout-floor`, default 25). Conservative = `board/slip_estimator.py` `estimate` = 7000 x product of the per-leg Dabble multipliers. The optimistic shield `high` bracket (shields floored at 0.7x) is reported but never used for the floor.
- [ ] **Then maximize probability.** Among qualifying slips, pick the highest joint hit probability (product of p_est). Never output a sub-floor slip.
- [ ] **Model side.** Every leg has `model_p > 0.5` for the chosen side (gate `model_side_not_above_50`). Kept: sharp-consensus anchoring, 7 pp model-above-market cap (when market < 75%), model > 10 pp below market drop, sharp-vs-Dabble gap > 8 pp drop, leak markets need sharp >= 75%. Ranking p_est stays the v2.1 market anchor (sharp devig else Dabble no-vig).
- [ ] **Shield-cluster cap.** At most 3 NBA double-double Less + triple-double Less legs combined per slip (`--shield-cap`, default 3).
- [ ] **Other caps kept:** 1 leg/player; 1 leg per team per stat; <= 2 NBA Less per game (DD/TD Less counted separately, <= 3 per game); <= 4 legs per game; <= 2 NBA threes More 0.5; side cap <= 10 (lifted only when every majority-side leg is >= 75%); no teammate points Less + points More pair.
- [ ] **Optimizer.** Constrained knapsack: maximize sum(log p_est) s.t. sum(log mult) >= log(25/7000) and the caps. Lagrangian relaxation score = log p + lambda*log mult with binary search on lambda; multi-start greedy + 1-swap search per lambda; greedy 1- and 2-leg repair to the floor; 1- and 2-leg swap local search that holds payout >= floor. Selection uses all eligible legs after gates (the v2.1 >= 0.70 / >= 0.65 fill tiers no longer restrict the pool). Two-leg swaps use the top 10 candidates by Lagrangian score plus a few top-probability and top-multiplier candidates, and discard swaps that drop a feasible slip below the floor. The selector has a 45-second budget (`--time-budget`); if it stops early, it keeps the best qualifying slip found.
- [ ] **No qualifying slip.** If no valid 16 clears the floor, write a held record with `status: NO_QUALIFYING_SLIP`, the reason, `best_achievable_payout`, and the best-probability valid 16 as reference only (not a slip). Exit code 0. Do not pad, shorten, or fall back to a sub-floor slip.
- [ ] **Backups.** About 6, each naming the one leg it replaces; every backup swap keeps the slip valid, within the shield cap, and at/above the floor.
- [ ] **Timing.** Build on a fresh board and hand the held slip (or the NO_QUALIFYING_SLIP record) to Grok Bot before the first tip, with the pre-tip recheck ~30 min before the first game. Never deliver directly to Blaine.
- [ ] Tests: `python3 research/dabble_tracking/test_build_dabble16_v2.py` (all checks must pass).
