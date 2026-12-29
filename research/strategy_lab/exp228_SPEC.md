# Exp 228 SPEC (written 6:10 AM PT Dec 9 2026, before any run): IDEA-300 band-matched control, V-300a, IDEA-301, V-297b, Scout #240 shadow, IDEA-302 (spec only)
Paper only. Script exp228_band_control.py (retro | freeze --date D | score). Hash-locked in exp228_SHA256.txt before retro/score. Imports exp225_drift_dose.py and exp227_idea296_297.py unchanged (drift = late mid (<=3h) minus earliest mid (>=8h out); both books <=6c at both times; unique legs).
Fee-adjusted e = y - a - 0.07*a*(1-a) at the late ask a. Game-clustered bootstrap 2000 draws, seed 20261209. Every result prints date_min/date_max/n_days/n; n_days<14 = TOO SHORT. m before this exp: 3,693.

## 1. IDEA-300 (primary, in-sample Dec 3-8)
Population: settled unique legs with late ask in [0.74, 0.82] (inclusive). Arms by drift d (cents): FADED d<=-4; FLAT -2<d<2 (same as |d|<2 except d=-2 exactly, which Exp 225 puts in the -4<d<=-2 bin); STEAMED d>=+4. MID legs (2<=|d|<4) excluded.
One leg per game = Exp 227 V-295c rule: after the band filter, FADED keeps the most negative drift, STEAMED the most positive, FLAT the largest |d| (ties by ticker, side). Per arm: n legs, n games, hit, mean late ask, mean e after fees with game CI. Diffs: FADED-FLAT, STEAMED-FLAT (V-300a), game-clustered CI. Also all-legs (not one per game) versions.
Verdict rule (fixed now): "PRICE BAND, NOT THE FADE" if FLAT e>0 with CI lower>0, OR FADED-FLAT CI includes 0 (opg is the verdict version; all-legs reported with the same rule). Otherwise "FADE SURVIVES", still TOO SHORT. V-300a: "STEAMED differs from FLAT" iff the STEAMED-FLAT CI excludes 0.
Extras (all counted in m): flat picked by smallest |d| (V-295c's largest-|d| pick may bias FLAT toward the 2c boundary); a NON-FADED control (all flat+mid+steamed in band, one per game by ticker order) vs FADED; the same block at band .75-.80. Code-path reproduction of Exp 227 V-295c (n 88 / 37 games e +11.17c; opg n 37 e +13.18c) is run first and not counted.
Forward: the same table on legdate>=2026-12-09 from exp228_forward/frozen.jsonl. One-shot look when >=80 FADED in-band games AND >=80 FLAT in-band games AND >=14 dates; a second look is refused (LOOK_300.json).

## 2. IDEA-301 (forward freeze only)
X = early ask - late mid (cents) on legs with early spread >=3c and late spread <=2c (cents rounded). Retro: descriptives only (n, games, dates, X quantiles); NO outcomes touched in-sample. Forward test (pre-registered): OLS slope of e (cents) on X (X clipped to +-10c), legs with late ask in [0.70, 0.99), game-clustered CI. One look at >=300 legs, >=120 games, >=14 dates (LOOK_301.json). Supported iff slope CI lower bound >0. Ledger records X for every eligible leg (any late ask).

## 3. V-297b (retro)
NEWS3 tag (NBA only; NHL has no official PDF): any player status change in the NBA official injury report (exp227 cached PDFs, no refetch) between the report state at tip-3h and the state at the late quote time (primary), either team (teams present in both states), statuses normalised (Available = clear). NO3 = covered, no change. UNC = no team in both states. Sensitivity: window tip-3h to tip (look-ahead vs the quote, flagged). Population: NBA legs, late ask [0.70, 0.99), faded vs flat. Report faded NEWS3 vs NO3 and the difference. Rule: INCONCLUSIVE if either faded cell has <10 games.

## 4. Scout #240 shadow (forward freeze only)
Source: forward tracker log, last row per (ticker, side) with 0<lead<=3h (same as scout240_mid70s_near_tip.py), ask>bid>0. market p = mid if spread<=2c else bid + 0.85*spread. Floor-check p = min(cal_p, market p). Flag model_promoted = cal_p>=0.80 AND market p<0.80. Stored in exp228_forward/f240_frozen.jsonl for legs with cal_p>=0.80 or market p>=0.65. Kill rule (pre-registered): at >=400 settled model-promoted legs with legdate>=2026-12-09, if their hit >= their mean mid (hit-mid >=0, game-clustered CI reported), the min(cal_p, market p) veto is killed. One look (LOOK_240.json). Descriptive numbers before the trigger are labelled NO LOOK.

## 5. Forward ledger
freeze --date D (idempotent, append-only revisions when a new late quote appears before tip) writes exp228_forward/frozen.jsonl (per leg: early/late quote, drift, arm, in_band_74_82, in_band_75_80, X301 and eligibility, NEWS3, cal_p of the late row) and f240_frozen.jsonl. score grades settled rows (tracker results first, then public GET).

## 6. IDEA-302 (spec only, not run)
Paper 10-50x tickets built from FADED legs (1 per game, late quote <=3h before tip, drift<=-4, late ask in [0.74,0.82]) vs band-matched FLAT legs (same band, |d|<2, 1 per game), same leg counts per ticket (n legs with product of late asks implying 10-50x), scored per $1 staked: hit rate of tickets, mean return per $1 after fees, bootstrap CI over tickets with games not repeated within a ticket. Needs tracker data for Dec 9+ (the in-sample window is too small to form tickets without heavy leg reuse); build from exp228_forward/frozen.jsonl after the Exp 228 IDEA-300 forward look has enough legs. Not scheduled; no code until the IDEA-300 forward look.

## m accounting
Retro cells counted by the script registry (Z.REG) + 4 pre-registered forward tests (IDEA-300 forward FADED-FLAT, V-300a forward STEAMED-FLAT, IDEA-301 slope, #240 kill rule). IDEA-302 adds 0 until run.
## Gates
Exploratory; no construction change, so eval_set/grade.py does not apply. Anything promoted to leg selection later must pass it.
