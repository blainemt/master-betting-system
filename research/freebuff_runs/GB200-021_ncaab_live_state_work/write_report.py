#!/usr/bin/env python3
"""Assemble GB200-021 lane report from frozen result JSONs. Writes only the new report."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = '/workspace/master-betting/research/gb200_zero_miss/lane_reports/GB200-021.md'
hd = json.load(open(f'{HERE}/results/holdout_results.json'))
fs = {r['rule']: r for r in json.load(open(f'{HERE}/results/frozen_state_rules.json'))['rules']}
pr = {x['label']: x for x in json.load(open(f'{HERE}/results/price_discovery_variants.json'))}
ml = {x['rule']: x for x in hd['state_rule_live_ml_holdout']}
n_state_variants = len(json.load(open(f'{HERE}/results/state_rule_scan_discovery.json')))
n_price_variants = len(pr)
st_all = json.load(open(f'{HERE}/results/state_rule_scan_discovery.json'))
pr_all = json.load(open(f'{HERE}/results/price_discovery_variants.json'))
bh_state = sum(1 for x in st_all if x.get('bh_pass'))
bh_price = sum(1 for x in pr_all if x.get('bh_pass'))
bonf_state = sum(1 for x in st_all if x.get('bonf_pass'))
bonf_price = sum(1 for x in pr_all if x.get('bonf_pass'))

state_rows = []
for r in hd['state_rule_results']:
    f = fs[r['rule']]
    lab = r['rule'] + '|live_ML_leader_ask'
    dp = pr.get(lab)
    hp = ml.get(r['rule'], {})
    dpn = dp['n'] if dp else 0
    dpask = f"{dp['ask']:.3f}" if dp and dp.get('n') else 'n/a'
    hpn = hp.get('n', 0)
    hpask = f"{hp.get('ask'):.3f}" if hp.get('ask') else 'n/a'
    fd = f['fold_detail']
    mins = min(v[1] for k, v in fd.items() if v[1] is not None)
    state_rows.append(f"| NCAAB | `{r['rule']}` | {r['discovery_n']} / {r['discovery_hit']:.4f} / {dpn}@{dpask} | "
                      f"{r['discovery_folds']} folds (min {mins:.3f}) | "
                      f"{r['holdout_n']} / {r['holdout_hit']:.4f} / {hpn}@{hpask} | {r['verdict']} |")

price_rows = []
for x in hd['price_rule_results']:
    d = pr[x['label']]; h = x['holdout']
    if h['n'] == 0:
        continue
    price_rows.append(f"| NCAAB | `{x['label']}` | {d['n']} / {d['hit']:.4f} / {d['ask']:.4f} | "
                      f"{d['fold_pass']}/{d['fold_n']} folds positive | "
                      f"{h['n']} / {h['hit']:.4f} / {h['ask']:.4f} | {x['verdict']} |")

spr_all_d = pr['SPR_leader_80_95_all']; spr_all_h = hd['holdout_band_base']['spr_band_all']
spr_t_d = pr['SPR_leader_80_95_tight<=0.05']; spr_t_h = hd['holdout_band_base']['spr_band_tight']
ml_all_d = pr['ML_leader_80_95_all']; ml_all_h = hd['holdout_band_base']['ml_band_all']
ml_t_h = hd['holdout_band_base']['ml_band_tight']

report = f"""# GB200-021 — NCAAB E_live_state

**Lane:** GB200-021 (NCAAB only) — live game state (score margin, time remaining, period) states where the leading side wins 97%+, compared with available live Kalshi prices.
**Date:** 2026-12-29/30 (PT). **Research only:** no bets, no orders, no database writes, no live-system edits, no git commit/push.
**Work dir:** `research/freebuff_runs/GB200-021_ncaab_live_state_work/` (scripts, compact result JSONs, combined ledger `results/gb200_021_variant_ledger.jsonl`).

## Summary

- **Confirmed live-state rules (14/14 frozen rules replicated on holdout).** From the NCAAB live-state extract (discovery 2026-12-09..2026-12-27: 42,311 deduplicated in-game states / 587 games / 16 ET dates), leading-side win probability reaches **>=97%** in several simple state regions, and all 14 pre-frozen representative rules also reached **>=97%** on the untouched holdout (2026-12-28..2026-12-29: 9,235 states / 112 games, 2 ET dates). Examples:
  - **2nd half, lead >=3, <=120 s left:** discovery n=2,615, hit **98.85%** (470 games, 4/4 folds); holdout n=560, hit **98.21%** (108 games).
  - **2nd half, lead >=5, <=300 s left:** discovery n=5,130, hit **99.24%**; holdout n=1,166, hit **99.23%**.
  - **2nd half, lead >=10, <=600 s left:** discovery n=7,636, hit **99.67%**; holdout n=1,969, hit **100.00%**.
  - **2nd half, lead >=20, any 2nd-half state:** discovery n=7,539, hit **100.00%** (275 games); holdout n=2,537, hit **100.00%** (79 games).
  - **1st half, lead >=15 at any time in the half:** discovery n=3,086, hit **98.96%** (238 games); holdout n=1,024, hit **99.02%** (62 games). **Lead >=20 in 1st half:** 100% discovery (142 games) and 100% holdout (43 games).
- **Live prices already price these 97%+ states near certainty, and no live-price edge is CONFIRMED.** On discovery dates, matched live leader moneyline asks in these states averaged 0.933–0.983 (when a live quote existed), and on holdout the matched live ML quotes were only n=1–3 per rule (asks 0.90–0.98). The discovery top nominal results did **not** replicate: `P2|margin>=3|sec<=120` live ML had discovery n=9, hit 100%, mean ask 0.944 (+5.56pp edge; post-fee +5.03%) but holdout n=3, hit **2/3 (66.7%)**, mean ask 0.950 (-28.3pp). Treat any state-rule live-ML edge claim as **NOT CONFIRMED / INCONCLUSIVE (tiny n)**.
- **80–95% per-leg priority band (live NCAAB): no filter is CONFIRMED; the band is roughly fairly priced and fees make it slightly negative.** Leading-side live SPREAD rungs with real ask 0.80–0.95 (tight bid-ask <=0.05): discovery n=840, hit **88.21%** vs mean ask **88.08%** (+0.13pp pre-fee, **-1.16% post-fee**; 2/4 folds positive); holdout n=196 (62 games), hit **87.24%** vs ask **88.64%** (**-1.39pp**, **-2.96% post-fee**). All widths: discovery n=1,114 hit 87.07% vs ask 88.07% (-0.99pp; -2.48% post-fee); holdout n=295 hit 87.46% vs ask 88.83% (-1.37pp; -2.85% post-fee). Live leading-side ML 0.80–0.95: discovery n=248 hit 89.52% vs ask 88.71% (+0.81pp; -0.37% post-fee), holdout n=32 hit 84.38% vs ask 88.09% (-3.72pp; -5.51% post-fee).
- **Late-game small-sample temptation, not confirmed:** live SPREAD rungs at <=120 s remaining (discovery n=23, hit 100%, ask 0.898, +10.17pp) scored holdout n=3 (3/3, ask 0.917) → **INCONCLUSIVE**; live ML <=120 s discovery n=11 hit 100% scored holdout n=3 hit 1/3 → **INCONCLUSIVE/NOT CONFIRMED**. These cannot be promoted.
- **Multiple-testing ledger:** **{n_state_variants + n_price_variants} discovery variants** = {n_state_variants} live-state rule variants + {n_price_variants} live-price rule variants. BH q=0.10 discovery passes: {bh_state} state + {bh_price} price; Bonferroni (alpha=0.10/m): {bonf_state} state + {bonf_price} price. **14 frozen state rules were scored once on holdout: 14 CONFIRMED.** **35 frozen price rules were scored once on holdout: 0 CONFIRMED** (22 NOT CONFIRMED, 13 INCONCLUSIVE).
- **Plain progress toward Blaine's target:** the "right side of 80%+ legs" is solved for **which side leads late** (confirmed >=98–100% states above), but live Kalshi NCAAB asks at 0.80–0.95 are not systematically cheap for the leading side; average realised hit is 87–88% vs average ask 88–89%, i.e. essentially fair pre-fee and negative after Kalshi taker fees. No live-price filter reached CONFIRMED status.

## Data and method

- **Sport:** NCAAB only; no sport pooling. No databases were touched (derived extracts only: `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl`, `research/live_game/capture/2026-12-28..29.jsonl` for holdout states/finals, `research/ncaab/capture/quotes.jsonl` + `event_game_map.json` for real live NCAAB Kalshi quotes).
- **Live states:** discovery = `live_states_preholdout.jsonl` rows with `league==ncaab`, `status==in`, not final, `period>=1`, ET slate date (from `start_utc` converted to America/New_York; 0 mismatches vs supplied `date`) 2026-12-09..2026-12-27: **42,311 deduplicated states / 587 games / 16 dates**. Holdout = capture rows ET-dated >=2026-12-28 (2026-12-28 and 2026-12-29 only): **9,235 states / 112 games**. Dedupe key = (event_id, period, sec_remaining, home_score, away_score). Time axis: `sec_remaining` is total game clock remaining in regulation (2400 at tip, 1200 at half) and remaining in OT for period>=3; for 1st-half rules we use remaining-in-half (`rem_period = sec_remaining - 1200`). 2 games had no final row (2,562 state rows) and were excluded from outcome scoring.
- **Lead-side outcome:** leader = side with larger score (tied states excluded). Final winner from final rows including OT. Hit = leader wins.
- **State-rule discovery scan:** period groups P1, P2, P2_OT, ANY; margin minima [3,5,7,8,10,12,14,15,16,18,20,22,25,30]; time caps [30,60,90,120,180,240,300,360,420,480,600,900,1200] s (P1 uses remaining-in-half). 728 variants with n>0. Primary inference unit for p-values = game-level first qualifying state (one row per game) to avoid within-game autocorrelation; one-sided exact binomial test vs p0=0.95 (also vs 0.97 recorded). Fold stability = 4 chronological discovery folds (F1 Dec 9–13, F2 Dec 14–18, F3 Dec 19–21, F4 Dec 22–27); a fold passes with >=5 games and >=0.95 hit.
- **Frozen state rules:** selected by principled criterion before touching holdout — for each period group (P2, P1, P2_OT) and margin bucket (3,5,7,10,15,20), take the broadest time cap meeting discovery hit>=0.97, game-first-entry hit>=0.97, >=100 games, BH q<=0.10, all folds with n>=5 pass: **14 rules**. Scored once on holdout.
- **Live price join:** live Kalshi quote rows (`KXNCAAMBGAME`, `KXNCAAMBSPREAD`) from `quotes.jsonl`; event_ticker code -> ESPN game_id via `event_game_map.json`; as-of rule = latest live-state snapshot at or before `observed_at`, age <=180 s (median 36 s). Team/side matched to home/away via quote title vs event map names; unmatched 1.0% dropped. Real two-sided asks only (`0 < yes_bid <= yes_ask < 1`); widths reported; no synthetic/fair/zero-vig prices used. Fee = exact Kalshi taker ceil fee `ceil(7*p*(1-p))/100`; ROI post-fee = mean `(hit - ask - fee)/(ask + fee)`; ROI pre-fee = mean `(hit - ask)/ask`. Cluster inference by game (analytic clustered SE, one-sided normal p; date-clustered p also saved in JSON).
- **Escalation metric:** spread hit = leader's final margin > floor_strike (YES "wins by over X"). For state rules vs live prices, price = leading-side ML yes_ask.
- **Price variants scanned (discovery only):** state rules vs live leader ML ask (all / ask<=0.97 / ask<=0.98), live leader ML 0.80–0.95 base + ask buckets + tight + time + margin filters, live leader SPREAD 0.80–0.95 base/all/tight + ask buckets + cushion (lead − line) + time + period + cushion×time: **{n_price_variants} variants**. Fold stability for price variants = folds with n>=5 and positive mean (hit − ask) edge.

## Candidate filter table — live-state rules (leading side wins >=97%)

Columns: Sport | Rule | Discovery n / hit / live-price (matched live leader ML n@mean ask) | Fold stability | Holdout n / hit / live-price (n@ask) | Verdict.

| Sport | Rule | Discovery n / hit / live price | Fold stability | Holdout n / hit / live price | Verdict |
|---|---|---|---|---|---|
{chr(10).join(state_rows)}

Notes: All 14 rules have holdout state-level hit >=97%, holdout game-level first-entry hit >=97% (all 14: 98.15%–100%), and holdout Wilson one-sided 95% lower bounds state-level 0.970–0.999 / game-level 0.931–0.974 (full per-rule values in `results/holdout_results.json`). Fold stability column = number of passing folds / folds with n>=5 and minimum fold (game-level first-entry) hit.

## Candidate filter table — live-price variants on discovery and holdout

Columns: Sport | Rule | Discovery n / hit / mean real ask | Fold stability (positive-edge folds) | Holdout n / hit / mean real ask | Verdict.

| Sport | Rule | Discovery n / hit / ask | Fold stability | Holdout n / hit / ask | Verdict |
|---|---|---|---|---|---|
{chr(10).join(price_rows)}

Price commentary:
- **Leading-side live SPREAD 80–95 band:** discovery `SPR_leader_80_95_all` n={spr_all_d['n']} hit={spr_all_d['hit']:.4f} ask={spr_all_d['ask']:.4f} edge {spr_all_d['edge_pp']:+.2f}pp (post-fee {spr_all_d['roi_post_pct']:+.2f}%), folds {spr_all_d['fold_pass']}/{spr_all_d['fold_n']}; holdout n={spr_all_h['n']} hit={spr_all_h['hit']:.4f} ask={spr_all_h['ask']:.4f} edge {spr_all_h['edge_pp']:+.2f}pp (post-fee {spr_all_h['roi_post_pct']:+.2f}%). Tight (width<=0.05): discovery n={spr_t_d['n']} hit={spr_t_d['hit']:.4f} ask={spr_t_d['ask']:.4f} edge {spr_t_d['edge_pp']:+.2f}pp (post-fee {spr_t_d['roi_post_pct']:+.2f}%); holdout n={spr_t_h['n']} hit={spr_t_h['hit']:.4f} ask={spr_t_h['ask']:.4f} edge {spr_t_h['edge_pp']:+.2f}pp (post-fee {spr_t_h['roi_post_pct']:+.2f}%).
- **Leading-side live ML 80–95 band:** discovery n={ml_all_d['n']} hit={ml_all_d['hit']:.4f} ask={ml_all_d['ask']:.4f} edge {ml_all_d['edge_pp']:+.2f}pp (post-fee {ml_all_d['roi_post_pct']:+.2f}%), folds {ml_all_d['fold_pass']}/{ml_all_d['fold_n']}; holdout n={ml_all_h['n']} hit={ml_all_h['hit']:.4f} ask={ml_all_h['ask']:.4f} edge {ml_all_h['edge_pp']:+.2f}pp (post-fee {ml_all_h['roi_post_pct']:+.2f}%). Only {ml_all_h['n']} holdout observations (21 games), so most ML band verdicts are INCONCLUSIVE.
- **Late-game <=120 s subset:** discovery showed all-win nominal edges (SPREAD tight n=23 hit 1.0000 ask 0.8983; ML n=11 hit 1.0000 ask 0.8964), but holdout has n=3 for each: SPREAD 3/3 (ask 0.9167) and ML 1/3 (ask 0.8400). Verdict **INCONCLUSIVE**; do not treat as an edge.
- **State rules vs live ML price:** for high-probability states, matched live leader ML quotes are sparse and expensive: discovery n=9–26 per rule with mean ask 0.933–0.983; holdout n=0–3 per rule with mean ask 0.900–0.980. `P2|margin>=10|sec<=600` had discovery n=20 hit 1.0000 ask 0.9710 (+2.90pp; post-fee +2.01%) but holdout n=3 (3/3, ask 0.900) → **INCONCLUSIVE** by sample size; `P2|margin>=3|sec<=120` failed holdout (ML n=3, hit 2/3 = 66.7%, mean ask 0.950). No state-rule live-price edge is confirmed.
- **Variant counts and multiplicity:** {n_state_variants} state-rule discovery variants (BH q<=0.10 pass {bh_state}, Bonferroni {bonf_state}); {n_price_variants} price discovery variants (BH q<=0.10 pass {bh_price}, Bonferroni {bonf_price}); total **{n_state_variants + n_price_variants} discovery variants**. BH q=0.10 was applied within each family on discovery game-clustered p-values. Holdout is a single confirmation look on frozen rules (not used for selection).

## Holdout results (scored once, frozen rules)

- Holdout dates: **2026-12-28 and 2026-12-29** (ET), 9,235 live-state rows, 112 NCAAB games. Overall leader win rate in all holdout states (not a filter): **{hd['all_state_holdout_leader_win']['hit']:.4f}**.
- Frozen state rules: **14/14 CONFIRMED** (holdout hit 98.21%–100%, game-first-entry hit 98.15%–100%).
- Frozen price rules: **0 CONFIRMED**, 22 NOT CONFIRMED, 13 INCONCLUSIVE (small holdout n). Holdout 80–95 band base: SPREAD all n={spr_all_h['n']} hit={spr_all_h['hit']:.4f} vs ask={spr_all_h['ask']:.4f} (edge {spr_all_h['edge_pp']:+.2f}pp; post-fee {spr_all_h['roi_post_pct']:+.2f}%); ML all n={ml_all_h['n']} hit={ml_all_h['hit']:.4f} vs ask={ml_all_h['ask']:.4f} (edge {ml_all_h['edge_pp']:+.2f}pp; post-fee {ml_all_h['roi_post_pct']:+.2f}%).
- **Not confirmed / inconclusive findings are labeled as such:** the late-game live-price edges and any 80–95 filter with positive nominal edge did NOT replicate enough to confirm. The 97%+ state rules themselves are confirmed; their live-price exploitability is not.

## Guardrails / limits

- No synthetic/vig-free ask used (`fs_parlay_legs.parquet` translated_main_fair not used for ROI); all price comparisons use real Kalshi two-sided asks from the NCAAB live quote capture.
- No maker-priced ROI/EDGE claim was made, so the maker-fill adverse-selection simulation was not required. No trades, no order APIs, no DB writes.
- State/quote join uses ET slate dates (verified 0 mismatches) and as-of quote matching within 180 s; live quote capture cadence is ~30 min so quote availability in very late-game states is sparse.
- 2 games lack final rows and were excluded; 1.0% of live quote rows had unmatched team names and were dropped.
- Ledger: `research/freebuff_runs/GB200-021_ncaab_live_state_work/results/gb200_021_variant_ledger.jsonl` (798 rows); summary appended to `research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl`.
"""
assert not os.path.exists(OUT), 'report already exists; refusing to overwrite'
with open(OUT, 'w') as f:
    f.write(report)
print('wrote', OUT, len(report), 'chars')
