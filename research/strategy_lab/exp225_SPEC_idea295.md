# Exp 225 SPEC (IDEA-295): dose-response check on Scout #236 (price drift vs outcome). Written 4:06 AM PT Dec 9 2026, before any exp225 code ran. PAPER ONLY, read-only, exploratory.

## Question
Scout #236 says Kalshi legs whose mid fell >= 4c from early (>= 8h before tip) to late (<= 3h) hit 8.6pp above the late mid (n=105, 43 games), and +12.0pp with late ask >= 0.70 (n=77); steamed legs (>= +4c) -5.3pp. Is that a dose-response (monotone in drift, 2-4c fades in between) or one cutoff someone chose? IDEA-214/Exp 156 earlier found 2c fallers no better than flat legs (-0.85c [-2.47, +0.74]).

## Strongest counterargument first
1. Binned, n is thin (about 77 faded legs from about 33 games). 2. #236 measures hit rate against the late mid, not return at the ask after the fee. 3. Fades may be injury or lineup news (true information, not overreaction). 4. #236's se is a per-leg binomial se; legs from one game are correlated, so it is too small (the #233 snapshot-row flaw is a related but different error; this spec checks both and reports). 5. Six days, six dates: TOO SHORT by definition. 6. The 4c cutoff and the 0.70 floor were picked after #236 saw outcomes. 7. Conditioning on late ask >= 0.70 selects legs by a price that is itself the end of the drift path.
Ideas prior about 20%.

## Data (read-only)
research/forward_tracker/log.jsonl, results.jsonl, and public unauthenticated GET /markets/{ticker} (cache pools/results_public_cache.jsonl) for outcomes not in results.jsonl. Nothing else is written except exp225_* files and that cache.

## Definitions (frozen; reuse of #236 leg and quote rules)
- Leg = unique (ticker, side). One row per leg, never per snapshot. Early quote = the earliest tracker row with lead >= 8h (lead = tip - logged_at, hours, must be > 0). Late quote = the row with the smallest positive lead, kept only if lead <= 3h. Both quotes need bid > 0 and ask - bid <= 0.06 (+1e-9). Legs missing either quote are dropped. These are #236's rules exactly.
- Window: leg date (from the ticker, game date) 2026-12-03 .. 2026-12-08 (inclusive; the tracker starts Dec 2, so the barred Nov 28-29 window holds no data and is not shown). Settled only (results.jsonl finalized/settled, else public GET).
- Late ask a = late-quote ask; filter 0.70 <= a < 0.99 (primary). Late mid m = (ask+bid)/2; early mid likewise. Drift d (cents) = 100 * (late mid - early mid), rounded to 6 decimals before binning.
- Bins (boundary handling fixed, drift in cents):
  B1: d <= -6;  B2: -6 < d <= -4;  B3: -4 < d <= -2;  B4 (flat): -2 < d < +2;  B5: +2 <= d < +4;  B6: +4 <= d < +6;  B7: d >= +6.
  Pooled "fade 4c+" = B1+B2; "steam 4c+" = B6+B7; "fade 2-4c" = B3. (These match #236: faded = d <= -4, steamed = d >= +4.)
- y = 1 if the market resolved to the leg side. Fee-adjusted return e = y - a - 0.07 a (1 - a) (a = late ask; this is the scorer convention; #236 used the logged fee field, which is nearly the same). e vs mid = y - m (no fee).
- Game = ticker segment 1 (e.g. 26DEC09RMUDUQ). 95% CIs are percentile bootstraps resampling games (B=2000, seed 20261209), mean of the cell over resampled games' legs.
- Per bin report: n, n_games, hit rate, mean late mid, mean late ask, e at late ask after fees, e vs late mid (pp), with game-clustered 95% CI for both; also date_min, date_max, n_days and the TOO SHORT flag (n_days < 14).

## Preregistered slope test (fixed method)
Primary: all legs in the window with late ask in [0.70, 0.99), leg-level OLS of e (cents) on drift d (cents, clipped to [-10, +10]); slope = cents of e per cent of drift. 95% CI = game-clustered bootstrap (resample games, B=2000, same seed), refit each time. Secondary (reported, not decisive): same regression with e vs mid as the response; the bin-level Spearman correlation of bin mean e with bin order (B1..B7, bins with n >= 5); the Exp 156 comparison (2c fallers, B3 plus the (-2,-1] part is NOT used; only B3 vs B4 is compared and shown next to the old -0.85c [-2.47, +0.74]).
Dose-response ordering check: e(B4 flat) < e(B3) < e(pooled fade 4c+) on point estimates (strict).

## Verdict rule
- PASS (retro, exploratory; cannot promote on its own): slope < 0 with the 95% game CI entirely < 0 AND the ordering check holds. Even then n_days = 6, so the label is "PASS but TOO SHORT"; ticket use needs the forward arm and, in every case, the pooled fade-4c+ bin must have e > 0 at the ask (point estimate and game CI lower bound > 0 forward).
- NOT SUPPORTED: slope point estimate >= 0, or the ordering fails (e(B3) <= e(B4) or e(B3) >= e(fade 4c+)).
- INCONCLUSIVE: slope < 0, ordering holds, CI includes 0.
Forward trigger for one look (taken once, refused twice): >= 300 settled pooled-fade legs, >= 120 games, >= 14 dates (Scout #236 kill rule: faded hit-mid <= +2pp, or steamed >= -1pp at that size, or the effect sits entirely in legs with an injury tag).

## Checks reported
- Whether #236 counted snapshot rows: recompute #236's legs from the log (unique legs vs the log rows that feed them), the clustering design effect (game-clustered se / iid se of hit - mid for the faded bin), legs with both sides of one ticker, and legs per game.
- Injury tag (player-prop legs only): the tracker log carries an injury field on player rows (values null, "Not listed", "Day-To-Day", "Questionable"). A leg is injury-tagged if the injury status in the late row differs from the early row, or the late status is not null/"Not listed". Team-level legs (NCAAB totals, spreads, moneylines) have no injury field and no per-team injury mapping is built here: reported as "no injury data" for those. Faded legs are split into tagged / untagged / no-data, with e at the ask. research/availability/*.md is free-text player lists and is not joined.
- Also reported: the early-lead hours of the legs, the sport/market mix per bin, and the same table at late ask >= 0.00 as context.

## Variants
- V-295a (veto only): steamed legs d >= +4c with late ask >= 0.80 (< 0.99). Scored as the mean e of the removed legs with a game CI; compared with the mean e of the kept late-ask >= 0.80 legs (all other drifts). Supported if removed-leg e < 0 with CI upper < 0 and below kept e. Otherwise not.
- V-295b: the same 7 bins and slope test on NHL player points only (sport nhl, market player_points), late ask >= 0.70.

## Forward arm
freeze --date D writes (idempotent, append-only, revision entries for a late quote that appears or updates before tip) one entry per leg dated D whose tip is ahead: early quote, late quote (if any yet), drift, bin, injury tag, flags for the 0.70 and 0.80 filters and sport/market. score grades settled frozen rows (tracker results first, then public GET), writes the per-bin table, the slope, V-295a and V-295b, TOO SHORT flags and the one-look trigger. Forward legs are legdate >= 2026-12-09 only (the retro window is Dec 3-8).

## Gates
Exploratory; no change to construction, so the eval_set/grade.py gate does not apply here. Anything that later changes leg selection must pass it first.
