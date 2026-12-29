# Exp 247 SPEC (claimed 11:01 AM PT Dec 9 2026 via claim_exp.py; hash-locked in exp247_SHA256.txt BEFORE the first freeze): Scout #250 forward shadow, CBB dog-side cushion p = Normal - 1.5pp in |S| >= 15 games (alongside Exp 242)
Paper only, read-only. Forward-only: no back-test claim (the scout's history is book closes, not Kalshi; Kalshi CBB spread quotes exist only from Dec 1 (recorder) / Dec 3 (tracker), so no Kalshi back-test is claimed).
Script exp247_cbb_dog_shadow.py (`freeze --date D`, `score`); ledger exp247_forward/.
## Legs
research/forward_tracker/log.jsonl, sport ncaab, market spread, latest row per (ticker, side) with 0 < lead <= 6h and tip in the future, tip PT date = D >= 2026-12-10 (holdout, same as Exp 242). Market spread S: from the same event's latest tracker rows, per team code (ticker suffix letters) the points (threshold X, P(team wins by > X)) = YES mid, or 1 - NO mid; S = the favorite team's interpolated X where P crosses 0.5 (monotone-smoothed, as Exp 243's median_from_ladder); if no straddle, fall back to data/cbb/closing_lines.parquet median home_spread over rows fetched before the freeze time (flag S_source); else skip (counted).
Dog-side cushion leg = NO on the favorite's ticker "fav wins by > X" with c = X - S in [14, 22] and S >= 15; 0 < bid < ask < 1; mid = (bid+ask)/2. p_N = Phi(c / 11.2); shadow p = p_N - 0.015.
## Score
Settled legs (public GET, no cap; scalar dropped, counted). Per leg: hit - shadow p, hit - mid, hit - p_N; paired log-loss difference d = LL(mid) - LL(shadow) (positive = shadow better), clipped .005/.995; game- and date-clustered CIs (2000, seed 20261209). Also e at ask (descriptive).
ONE-SHOT look at >= 150 settled legs, >= 60 games and >= 10 dates. SHADOW-BETTER iff mean d > 0 with game CI lower > 0; KILL iff mean d <= 0; else INCONCLUSIVE. Before the trigger, counts only. Second look refused.
## Caveats (stated): the scout's "2026+ holdout" is mostly the 2025-26 season; favorite legs there also ran under Normal with sd about 12.2, so the dog-side gap may be a sd mis-spec rather than a dog effect.
## m: 0 now; 1 cell at the look (+1 descriptive e not counted).
