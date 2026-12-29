# Exp 244 SPEC (claimed 11:01 AM PT Dec 9 2026 via claim_exp.py; hash-locked in exp244_SHA256.txt BEFORE the first freeze): IDEA-313 NBA ARM-Y (YES lowest in-band rung) vs ARM-REST, forward from Dec 10
Paper only, read-only (tracker log, snapshots.db mode=ro). Script exp244_nba_armY.py (`freeze --date D`, `score`). Ledger exp244_forward/.
## Picks (the legs our builder considered, model_p and ask logged)
research/forward_tracker/log.jsonl, sport nba, player props (points/rebounds/assists/threes), floor == '80' (passes the builder's 80 floor), tip PT date = D >= 2026-12-10. Per (ticker, side) the latest row with 0 < lead <= 6h while tip is still in the future; revision rows on later rows (exp238 pattern); 0 < bid < ask < 1.
## Arms
Rung position from snapshots.db at freeze time: for the player-stat ladder (same series, event, player code) take the latest quote per ticker fetched in the last 3h; in-band rungs = YES mid in [.80,.99); ARM-Y = YES legs whose rung equals the LOWEST in-band rung (this is "lowest in-band", which differs from Exp 240/241's "lowest listed rung" only when the lowest listed rung is above .99 or below .80). ARM-REST = every other pick (all NO legs, YES on higher rungs, YES with no in-band ladder). Rows lacking a ladder are ARM-REST with flag no_ladder.
## Score
Settled legs (public GET, no cap; scalar dropped, counted). One leg per player-game per arm (smallest sha1(ticker|side)). e at ask after fees per arm, game- and date-clustered CIs (2000, seed 20261209); contrast ARM-Y minus ARM-REST (joint game bootstrap, also date). Paper ticket per night: ARM-Y legs in sha1 order, one per player, add until product of asks <= 0.10 (10x), valid if >= 0.02 (50x); ARM-REST ticket built the same way but stopping at the first product <= the ARM-Y ticket's product (same multiple). Ticket cost = product + 0.07c(1-c) per $1 payout; win iff all legs hit; descriptive (wins, expected wins from mids, paper cost and payout).
ONE-SHOT look when ARM-Y (one-per-player-game, settled) has >= 300 legs, >= 40 games and >= 10 dates. PASS iff contrast > 0 with game CI lower > 0 AND ARM-Y e >= 0 (the IDEA's success metric). KILL iff contrast <= 0. Else INCONCLUSIVE. Before the trigger, counts only. Second look refused.
## Counterpoint (stated up front)
Exp 241's selection result is retro (Oct 21-Nov 28 placed legs) and a cut chosen after seeing it; on Nov 30-Dec 8 the NBA placed legs were +0.35c [-3.01,+3.72] (517 legs, 25 games, 5 days, TOO SHORT) with no ladder match to test selection; and Exp 240 shows the market-wide YES lean is about -0.5c at the ask. A YES-only pool is smaller, so 10-50x tickets need more games each.
## Dec 9
No nba_2026-12-09 predictions file (predict_daily found no regular-season games; NBA Cup games tonight have no model), so the tracker has no NBA model rows for Dec 9; the ledger starts Dec 10 by design (freeze refuses D < 2026-12-10).
## Spec-only variants (not run)
V-313a: split ARM-Y by proj_min >= 34 vs < 34 once minutes join (proj_min is stored on every frozen row from the tracker). Note Exp 246 found no proj_min >= 34 effect on Oct 28-Dec 1 (+0.01pp vs rest).
V-313b: veto arm = all NBA picks minus only the NO legs on higher rungs (rung above the lowest in-band rung); compare with all picks; same look trigger on the vetoed set (>= 100 vetoed legs).
## m: 0 now; 3 cells at the look (ARM-Y e, ARM-REST e, contrast).
