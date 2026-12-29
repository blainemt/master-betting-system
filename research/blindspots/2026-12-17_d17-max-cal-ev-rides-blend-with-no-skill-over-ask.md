# D17_MAX tickets logged cal_ev 1.11-1.51 from an ask-anchored blend that showed no skill over the ask; at the ask their EV is 0.44-0.72 (Pass 173, 2026-12-17 ~3:30 PM PT)

## Claim
The six `D17_MAX_*` tickets (jsonl lines 1399-1404, 2:52-3:25 PM PT, Blaine requests pt2524u/pt2528u, `/workspace/dec17_max_kalshi/place_max_hit.py`, `place_high_fast.py`, `place_final2.py`, `place_1000_close.py`) log `cal_ev` of 1.24, 1.29, 1.51, 1.20, 1.11 and 0.95. The gate text says "calibrated NBA/NHL legs only" and "cal_ev >= 1.00". The logged `p_cal` is `engine.alt_ladder.cal_prob`, the ask-anchored blend `w*model + (1-w)*ask`, with w = 0.35 for NHL props and 0.13 for NBA props. I checked this leg by leg: (p_cal - ask)/(raw - ask) = 0.35 or 0.13 on every prop leg. Game-line legs have raw None and p_cal = ask.

The Nov 28 replication behind that blend says it "add[s] no detectable skill over the ask" (`research/calib_replication_2026-11-28/REPORT.md`: NBA blend Brier -0.00005 [-0.00027,+0.00022] vs ask; NHL -0.00013 [-0.00073,+0.00045]). `alt_ladder_v1.json` has `"promoted": []`. So a product of blended leg probabilities above 1 is not evidence of positive EV. The builder also keeps only legs with `cal_edge > 0.005`, which means raw model > ask. That selects the legs where the model disagrees most with the market.

## Evidence (re-derived from `data/real_kalshi_combos.jsonl`)
| Ticket | Legs | NHL pts NO legs | All-in | Filled mult | % of posted = ask-EV | Logged cal_ev |
|---|---|---|---|---|---|---|
| D17_MAX_25 | 12 | 9 | $0.9996 | 25.3x | 0.682 | 1.237 |
| D17_MAX_50 | 15 | 12 | $0.9985 | 46.8x | 0.653 | 1.289 |
| D17_MAX_100 | 16 | 13 | $0.9922 | 103.9x | 0.716 | 1.515 |
| D17_MAX_250 | 17 | 13 | $0.9831 | 274.9x | 0.511 | 1.198 |
| D17_MAX_500 | 17 | 11 | $0.9629 | 519.3x | 0.511 | 1.108 |
| D17_MAX_1000 | 19 | 11 (+2 NHL game) | $0.9630 | 1038.4x | 0.443 | 0.948 |
| **Total** | | | **$5.8993** | | **sum ask-EV $3.47** | **sum cal_ev $7.19** |

Ask-EV equals pct_of_posted because posted = 1 / product of asks. At the executable ask, the six tickets return about $3.47 per $5.90, an expected loss of about $2.43 if the ask is fair.

Forward check on graded real-ticket legs (`leg_grades` rows, unique market+side, game-clustered bootstrap B=4000):
- NHL player-points NO, ask 0.55-0.87: 421 legs / 79 games, hit 0.819 vs ask 0.808, hit/ask ratio 1.015 [0.958, 1.070].
- Same, restricted to model > ask + 5 pp: 136 legs / 54 games, ratio 1.048 [0.944, 1.146].
- NBA props NO (PTS/REB/AST/3PT), ask 0.55-0.87: 366 legs / 83 games, ratio 0.978 [0.921, 1.035]. Restricted to model > ask + 5 pp: 51 legs, 1.076 [0.886, 1.203].
- Applying the all-band ratios per leg gives ticket EV 0.49-0.81, summing to $3.82. Applying the model-selected ratios gives a sum of $7.47, close to the logged $7.19, but the per-ticket CIs are very wide (for example MAX_25 [0.36, 2.25]). The data neither confirms nor refutes a per-leg lift. It does not support logging cal_ev > 1 as if it were established.
- Same-game pairs: each MAX ticket has 3-7 games with 2 legs. Historical NHL points-NO same-game pairs hit jointly at 1.049 [0.964, 1.134] times the ask product (1.072 [0.927, 1.214] in the band). That is no evidence of harm from independence, and it does not rescue the EV either.

## Standing-rule conflicts
- NHL points NO is capped at 1 leg per ticket "until a calibrator is promoted" (slate planner Dec 3 and Dec 17: "the Nov 28 cap of 1 leg per ticket still stands"). The MAX tickets carry 9-13 NHL points-NO legs each.
- Leg reuse: Trevon Brazile reb 8+ NO, Hedman pts 1+ NO and Hutson pts 2+ NO are each on all 6 MAX tickets ($5.90). Keller, Crosby and Aho are each on 5. One miss on any of those three legs kills all six tickets.
- Provenance `kalshi_w2` (3:09 PM PT) marks several placed NHL legs UNMODELED (for example Aho 2+ NO, Hughes 2+ NO, Rantanen 2+ NO, Sillinger 1+ NO). That looks like a provenance column-mapping gap: `cell_pools.csv` column 8 holds 0.7987 for Aho, but provenance read model_p as null. The placer did have raw_model_p 0.8098 for Aho. Low priority, routed to Bugs as FYI.

## Reproduction
```
cd /workspace/master-betting
python3 - <<'PY'
import json, math
L=open('data/real_kalshi_combos.jsonl').read().splitlines()
for l in L:
    r=json.loads(l)
    if r.get('tag','').startswith('D17_MAX'):
        legs=r['legs']; mult=r['contracts']/r['allin']
        print(r['tag'], len(legs), round(math.prod(x['p_cal'] for x in legs)*mult,3), r['cal_ev'], round(math.prod(x['side_ask'] for x in legs)*mult,3),
              sum(1 for x in legs if x['series']=='KXNHLPTS' and x['side']=='no'))
        for x in legs[:4]:
            if x.get('raw_model_p'): print('   w=', round((x['p_cal']-x['side_ask'])/(x['raw_model_p']-x['side_ask']),3))
PY
sed -n 20,24p research/calib_replication_2026-11-28/REPORT.md
```
The forward-ratio and bootstrap scripts were scratch files and were deleted. Rebuild them from `leg_grades` rows in the jsonl: unique (market_ticker, side), outcome hit/miss, side_ask, model_p, grouped by game id = ticker.split('-')[1].

## Money at stake
$5.90 on six tickets. At the ask, the expected return is $3.47, about -$2.43. The logged cal_ev implies $7.19. The gap between the two is about $3.72 of claimed edge that rests on a blend with no demonstrated skill over the ask.

## Confidence
High on the arithmetic and on where p_cal comes from. Moderate that the logged cal_ev overstates true EV, because the forward selected-leg ratios are positive in point estimate but their CIs span 1.

## Concrete test
After tonight's settlement, grade the MAX legs by family. Compare hit vs ask vs p_cal vs raw for NHL points NO and NBA props NO, and compare ticket outcomes with both ask-EV and cal_ev. Going forward, log ask-EV (pct_of_posted) next to cal_ev, and do not let a cal_ev >= 1 gate pass on a blend whose replication CI vs ask includes 0. Also enforce the NHL points-NO 1-leg cap, or record Blaine's explicit override.

## Responsible
Bet Placer (gate and logging on request tickets). Model Researcher (whether the alt_ladder blend may be used as p_cal for EV). Strategy Lab (selection on model > ask). Bugs (provenance UNMODELED mapping on cell_pools legs). Risk & Bankroll (leg reuse across the six tickets).
