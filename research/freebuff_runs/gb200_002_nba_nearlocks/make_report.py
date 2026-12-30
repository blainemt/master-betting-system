#!/usr/bin/env python3
"""Assemble GB200-002 lane report from compact eval JSONs."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks'
REPORT = ROOT / 'research/gb200_zero_miss/lane_reports/GB200-002.md'

with open(OUT / 'discovery_summary.json') as f:
    disc_sum = json.load(f)
with open(OUT / 'eval_frozen_holdout.json') as f:
    ev = json.load(f)
with open(OUT / 'supporting_summary.json') as f:
    sup = json.load(f)

slate = pd.read_csv(OUT / 'per_slate_nearlock_counts.csv')
# embed per-slate table in eval json before any cleanup
ev['per_slate_table'] = slate.to_dict('records')
with open(OUT / 'eval_frozen_holdout.json', 'w') as f:
    json.dump(ev, f, indent=1, default=str)

ledger = pd.read_json(OUT / 'discovery_variants_ledger.jsonl', lines=True)
variants_total = int(len(ledger))
supporting_count = int(sup['supporting_variant_count'])
ledger_records = [json.loads(l) for l in open(OUT / 'supporting_ledger.jsonl')]

rows = ev['results']
cands = [r for r in rows if r['is_candidate']]
refs = [r for r in rows if not r['is_candidate']]
vc = {}
for c in cands:
    vc[c['verdict']] = vc.get(c['verdict'], 0) + 1

def pct(x, d=3):
    return 'NA' if x is None else f'{x:.{d}f}'

def fold_str(d):
    if d.get('folds_tested') is None:
        return 'NA'
    mf = d.get('min_fold_hit')
    mf = 'NA' if mf is None else f'{mf:.3f}'
    return f"{d['folds_same_sign']}/{d['folds_tested']} folds edge+, min hit {mf}"

# Verify report target is not git-tracked / existing
if REPORT.exists():
    raise SystemExit(f'report already exists: {REPORT}')

lines = []
lines.append('# GB200-002 — NBA near-locks (97–99%+): market and situation')
lines.append('')
lines.append('**Lane:** B_nearlocks (NBA only) · **Date:** 2026-12-29 · **Research only — no bets, no orders.**')
lines.append('')
lines.append('## Summary')
lines.append('')
lines.append(f"- **Discovery universe:** {ev['discovery_n']:,} distinct real NBA Kalshi legs across {disc_sum['discovery_dates']} slates and {disc_sum['discovery_games']} games (placed 2026-10-21 to 2026-12-27). **Holdout:** {ev['holdout_n']} legs on 2 slates (2026-12-28, 2026-12-29), not used for selection, scored once on frozen rules.")
lines.append(f"- **Variant count:** {variants_total:,} unique NBA leg-filter variants on real Kalshi legs (atoms + all unique pairs), logged in `discovery_variants_ledger.jsonl`; BH q=0.10 and Bonferroni applied. Plus {supporting_count} supporting variants (4 synthetic-fair descriptive checks + {supporting_count - 4} live-state buckets). **Total logged variants: {variants_total + supporting_count:,}.**")
lines.append("- **No candidate filter is CONFIRMED on the holdout.** Of 20 discovery-selected candidates: "
             + ', '.join(f"{k}={v}" for k, v in sorted(vc.items())) + '.')
lines.append("- **No rule shows a multiple-testing-significant edge over price:** 0 of "
             f"{variants_total:,} variants pass BH q=0.10 for hit > price, and 0 pass Bonferroni; 0 of {variants_total:,} pass BH for hit > 97%. Price already reflects — or overstates — near-lock accuracy in this data.")
lines.append("- **Market price alone is not a near-lock:** NBA legs priced >=0.97 hit 96.5% in discovery (n=255, mean price 0.979) and 91.7% in holdout (n=24, mean price 0.979). The 0.97–0.98 band hit 93.8% discovery / 88.9% holdout; >=0.99 hit 95.7% / 83.3%. Price overstates hit in those bands.")
lines.append("- **Cleanest near-lock signal in the data:** the 0.98–0.99 price band went 89/89 (100%) in discovery (mean price 0.980) and 9/9 (100%) in holdout (mean price 0.980). It is **INCONCLUSIVE**, not CONFIRMED: holdout n=9 is below the pre-set n>=10 threshold, 47 of the 89 discovery legs come from one slate (2026-12-23), and the edge over 0.98 is not statistically significant (exact p=0.166).")
lines.append("- **Model filters are strong but untestable on holdout:** `cal_p>=0.97` was 99.1% in discovery (n=114, price 0.980) but had 0 holdout rows (cal_p is missing on all Dec 28 legs and all 92 Dec 29 cal_p rows are below 0.97). `model_p>=0.98` was 38/38 discovery and 5/5 holdout, but holdout n=5 is too small. Both are INCONCLUSIVE for replication.")
lines.append("- **95–97c situational filters failed holdout:** discovery filters that reached 97.5–97.9% (`base_l5_min>=28`, `base_start_rate_l10>=0.8`, `home_away=home`) fell to 88.5–94.7% on holdout. `prot=True` at high price looked 100% in discovery but was time-concentrated (almost all Dec 21–27) and fell to 92.0% holdout (n=25), 87.5% at price>=0.97 (n=16). **NOT CONFIRMED.**")
lines.append("- **Live high-price legs are worse, not near-locks:** `live=True & price>=0.96` was 92.6% in discovery (n=54, price 0.974); `live=True & price>=0.97` was 88.6% (n=35, price 0.981). Late big-lead game states do show ~100% leader win rates in live snapshots, but there is no leg-level live-score join to prices in this extract.")
lines.append("- **Data gaps:** `fs_parlay_legs.parquet` has 0 real-vig `consensus_main` NBA rows with fair >= 0.95 (max 0.949), so it cannot test 97–99c near-locks. `kalshi_legs_85_95.csv.gz` covers only 85–95c (NBA max ask 0.95; 0 rows >= 0.97).")
lines.append('')

lines.append('## Data and method')
lines.append('')
lines.append('- Sport filter: `sport == "nba"` only; never pooled with other sports.')
lines.append('- Discovery = `is_holdout == 0` (placed before 2026-12-28). Holdout = `is_holdout == 1` (placed on/after 2026-12-28). No holdout outcome was used to pick, tune or filter rules; the 20 discovery candidates and 16 reference rules were frozen in `frozen_manifest.json` before the single holdout scoring pass.')
lines.append('- Time folds on discovery by chronological slate, balanced by leg count: '
             f"Fold 1 = {len(disc_sum['fold_dates']['1'])} slates / {disc_sum['fold_sizes']['1']} legs (2026-10-21..2026-12-01); "
             f"Fold 2 = {len(disc_sum['fold_dates']['2'])} slates / {disc_sum['fold_sizes']['2']} legs (2026-12-02..2026-12-18); "
             f"Fold 3 = {len(disc_sum['fold_dates']['3'])} slates / {disc_sum['fold_sizes']['3']} legs (2026-12-21..2026-12-27).")
lines.append('- Variant grid: 54 atomic conditions (price levels/bands, market type, side, live, protected, rest/back-to-back, home/away, spread size, starter rate, minutes, lead time, model_p, cal_p) plus every unique pair = '
             f"{variants_total:,} unique masks. Each variant recorded with discovery n, hit, mean price, edge, Wilson CI, game-cluster and date-cluster p, exact binomial edge p, 3-fold hit/edge and sign stability.")
lines.append('- Multiplicity: Benjamini–Hochberg q=0.10 and Bonferroni (0.10/m) on the conservative edge p-value (max of game-cluster, date-cluster and exact-binomial p) across all variants; BH q=0.10 also applied to the one-sided test of hit > 0.97. Holdout BH q=0.10 computed across the 36 frozen rules.')
lines.append('- Pre-holdout candidate selection rule (fixed before holdout): discovery n>=20, discovery hit>=0.97, Wilson 95% lower bound>=0.93, at least 2 folds with n>=5, minimum fold hit>=0.93, edge positive in at least 2 folds. This selected 20 candidates.')
lines.append('- Holdout verdict rule (fixed before holdout): CONFIRMED requires holdout n>=10, holdout hit>=0.97 and holdout edge>=-0.01; NOT CONFIRMED if holdout n>=10 with hit<0.97, or n=5–9 with hit<0.90/edge<-0.02; otherwise INCONCLUSIVE.')
lines.append('')

lines.append('## Price-band baseline (reference, not selected candidates)')
lines.append('')
lines.append('| Sport | Rule | Discovery n | Discovery hit | Discovery price | Holdout n | Holdout hit | Holdout price | Holdout edge |')
lines.append('|---|---|---:|---:|---:|---:|---:|---:|---:|')
band_rules = ['price_band[0.95,0.97)', 'price_band[0.97,0.98)', 'price_band[0.98,0.99)', 'price>=0.99', 'price>=0.97', 'price>=0.98']
for r in refs:
    if r['rule'] not in band_rules:
        continue
    d, h = r['disc'], r['hold']
    he = 'NA' if h['edge'] is None else f"{h['edge']:+.3f}"
    lines.append(f"| NBA | `{r['rule']}` | {d['n']} | {pct(d['hit'])} | {pct(d['price'])} | {h['n']} | {pct(h['hit'])} | {pct(h['price'])} | {he} |")
lines.append('')

lines.append('## Candidate filters (frozen pre-holdout; scored once on holdout)')
lines.append('')
lines.append('| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |')
lines.append('|---|---|---:|---:|---:|---|---:|---:|---:|---|')
for r in cands:
    d, h = r['disc'], r['hold']
    lines.append(f"| NBA | `{r['rule']}` | {d['n']} | {pct(d['hit'])} | {pct(d['price'])} | {fold_str(d)} | {h['n']} | {pct(h['hit'])} | {pct(h['price'])} | **{r['verdict']}** |")
lines.append('')
lines.append('Verdict counts: ' + ', '.join(f"{k}={v}" for k, v in sorted(vc.items())) + '.')
lines.append('')

lines.append('## Reference price / model / situation rules (frozen; not candidates)')
lines.append('')
lines.append('| Sport | Rule | Discovery n | Discovery hit | Discovery price | Holdout n | Holdout hit | Holdout price | Note |')
lines.append('|---|---|---:|---:|---:|---:|---:|---:|---|')
for r in refs:
    if r['rule'] in band_rules:
        continue
    d, h = r['disc'], r['hold']
    note = r['verdict_reason']
    if r['rule'] in ('cal_p>=0.97', 'cal_p>=0.98'):
        note = 'no holdout rows (cal_p missing on holdout dates / below threshold)'
    lines.append(f"| NBA | `{r['rule']}` | {d['n']} | {pct(d['hit'])} | {pct(d['price'])} | {h['n']} | {pct(h['hit'])} | {pct(h['price'])} | {note} |")
lines.append('')
lines.append('Notes: `cal_p` coverage is intermittent — 2,831 of 5,475 discovery legs and 92 of 307 holdout legs (all on 2026-12-29; 0 on 2026-12-28). `model_p` coverage — 3,622 discovery, 220 holdout. Discovery `cal_p>=0.97` rows exist only in fold 3, so fold replication is not testable. `prot=True & price>=0.96` discovery n=118 was concentrated on Dec 21–27 (fold 1 n=2, fold 2 n=0), explaining its 100% discovery hit; it failed holdout.')
lines.append('')

lines.append('## Near-lock legs per slate')
lines.append('')
allsum = ev['per_slate_summary']['all']
dis_sum = ev['per_slate_summary']['discovery']
hold_sum = ev['per_slate_summary']['holdout']
lines.append(f"Across {allsum['n_slates']} NBA slates (2026-10-21..2026-12-29), there are {allsum['total_price>=0.97']} legs priced >=0.97 (mean {allsum['mean_price>=0.97_per_slate']} per slate, median {allsum['median_price>=0.97_per_slate']}, max {allsum['max_price>=0.97_per_slate']}), "
             f"{allsum['total_price_band[0.98,0.99)']} legs in the 0.98–0.99 band (mean {allsum['mean_price_band[0.98,0.99)_per_slate']} per slate), {allsum['total_cal_p>=0.97']} legs with `cal_p>=0.97` (mean {allsum['mean_cal_p>=0.97_per_slate']}; discovery mean {dis_sum['mean_cal_p>=0.97_per_slate']}), and {allsum['total_model_p>=0.98']} legs with `model_p>=0.98` (mean {allsum['mean_model_p>=0.98_per_slate']}). "
             f"Price>=0.97 legs appear on 23 of 40 slates. Holdout slates: Dec 28 has 22 legs >=0.97 (7 in 0.98–0.99, 6 >=0.99, 5 model_p>=0.98); Dec 29 has 2 legs >=0.97 (2 in 0.98–0.99, 0 >=0.99, 0 cal_p>=0.97, 0 model_p>=0.98).")
lines.append('')
lines.append('| Slate date | Split | NBA legs | >=0.97 | 0.98–0.99 | >=0.99 | cal_p>=0.97 | model_p>=0.98 |')
lines.append('|---|---|---:|---:|---:|---:|---:|---:|')
for _, s in slate.iterrows():
    lines.append(f"| {s['slate_date']} | {s['split']} | {int(s['n_legs'])} | {int(s['price>=0.97'])} | {int(s['price_band[0.98,0.99)'])} | {int(s['price>=0.99'])} | {int(s['cal_p>=0.97'])} | {int(s['model_p>=0.98'])} |")
lines.append('')
lines.append('`cal_p>=0.97 = 0` on a slate means cal_p is unavailable/blank on that slate unless `cal_p_notnull>0`; see eval JSON for `cal_p_notnull`/`model_p_notnull` coverage per slate.')
lines.append('')

lines.append('## Supporting checks')
lines.append('')
lines.append('### fs_parlay_legs (NBA, multi-season) — real-vig vs synthetic')
lines.append('')
lines.append('- Real-vig `consensus_main` NBA rows: fair >= 0.90 has n=11 (hit 1.000); fair >= 0.95 has **n=0**; fair >= 0.97 **n=0**. Max consensus fair is 0.949. No real-vig 97–99c near-lock evidence is available in this file.')
lines.append('- Synthetic `translated_main_fair` rows (fair == ask, zero-vig; **descriptive only, banned for taker/maker ROI or EDGE claims**):')
lines.append('')
lines.append('| Rule (synthetic) | NBA n | Hit | Mean fair/ask |')
lines.append('|---|---:|---:|---:|')
for k, v in sup['fs_synthetic_translated_main_fair_DESCRIPTIVE_ONLY'].items():
    lines.append(f"| `{k}` | {v['n']:,} | {pct(v['hit'])} | {pct(v['fair'])} |")
lines.append('')
lines.append('At synthetic fair >= 0.97, actual hit is 0.968 vs fair 0.985 (overstated by ~1.6pp); the same direction holds across all 3 seasons (hit 0.964 / 0.971 / 0.970 vs fair ~0.985). This is descriptive only; those rows have ask == fair by construction and cannot be used for ROI claims.')
lines.append('')
lines.append('### kalshi_legs_85_95.csv.gz (NBA)')
lines.append('')
kc = sup['kalshi_85_95_nba_coverage']
lines.append(f"- NBA rows: {kc['nba_rows']:,} across {kc['n_dates']} dates ({kc['date_min']}..{kc['date_max']}); ask range {kc['ask_min']:.2f}–{kc['ask_max']:.2f}; rows with ask>=0.97: {kc['rows_ask_ge_0.97']}; bid>=0.95: {kc['rows_bid_ge_0.95']}. This file covers 85–95c only and cannot test 97–99c near-locks.")
lines.append('')
lines.append('### live_states_preholdout.jsonl (NBA)')
lines.append('')
ls = sup['live_states_nba']
lines.append(f"- Matched {ls['matched_snapshots']:,} non-final NBA snapshots across {ls['matched_events']} events ({ls['date_min']}..{ls['date_max']}). State-level leader win rate for late big leads (period>=4, <=120s left, margin>=12) is 100% in-sample (378 snapshots, 57 events). More broadly, period>=4 & sec<=300 & margin>=8 was 990 snapshots / 79 events at 100%. These are game-state measurements only; no leg-level live score/price join exists in the extract, and the states are autocorrelated.")
lines.append(f"- Actual live-priced legs tell a different story: `live=True & price>=0.96` discovery n=54 hit 0.926 (price 0.974); `live=True & price>=0.97` discovery n=35 hit 0.886 (price 0.981). Holdout live high-price sample is n=1. Do not treat live legs priced 97c+ as near-locks.")
lines.append('')

lines.append('## Multiple-testing ledger and variant count')
lines.append('')
lines.append(f"- **Discovery leg-filter grid:** {variants_total:,} unique variants on real NBA Kalshi legs. BH q=0.10 edge>0 passes: **{int(ledger['bh_sig_edge_q10'].sum())}**; Bonferroni passes: **{int(ledger['bonf_sig_edge'].sum())}**; BH q=0.10 hit>97% passes: **{int((ledger['q_bh_hit_gt97'] <= 0.10).sum())}**.")
lines.append(f"- **Pre-holdout candidates:** 20 (selection criteria above). **Frozen rules scored once on holdout:** {ev['frozen_rule_count']} (20 candidates + 16 reference). Holdout BH q=0.10 edge>0 passes: 0 of {ev['frozen_rule_count']}.")
lines.append(f"- **Supporting variants:** {supporting_count} (4 synthetic fs threshold checks not eligible for edge claims + {supporting_count - 4} live-state buckets), in `supporting_ledger.jsonl`.")
lines.append(f"- **Total logged variants:** {variants_total + supporting_count:,} (1,090 + {supporting_count}).")
lines.append(f"- **Files:** `research/freebuff_runs/gb200_002_nba_nearlocks/discovery_variants_ledger.jsonl`, `discovery_summary.json`, `discovery_candidates.csv`, `frozen_manifest.json`, `eval_frozen_holdout.json`, `supporting_ledger.jsonl`, `supporting_summary.json`, `per_slate_nearlock_counts.csv`, scripts `discovery_scan.py`, `rules.py`, `holdout_eval.py`, `supporting_checks.py`, `make_report.py`.")
lines.append('')

lines.append('## Verdict and practical takeaway')
lines.append('')
lines.append('- **Confirmed near-lock filter: none.** Every discovery-selected candidate either failed the holdout (NOT CONFIRMED) or had too few holdout rows to confirm (INCONCLUSIVE). Under the lane rule, a finding that does not replicate across time folds or the holdout is not confirmed.')
lines.append('- **Does the price already reflect 97–99%+ near-locks?** In this data, yes or it overstates: 0 of 1,090 variants beat price after BH/Bonferroni; price>=0.97 went 96.5% discovery / 91.7% holdout; price>=0.98 went 98.1% / 93.3%; price>=0.99 went 95.7% / 83.3%.')
lines.append('- **Best observed near-lock pocket:** 0.98–0.99 priced NBA legs (89/89 discovery, 9/9 holdout, price 0.980), plus model-confirmed `cal_p>=0.97` (114 legs, 99.1% discovery, price 0.980) and `model_p>=0.98` (38/38 discovery, 5/5 holdout). None is CONFIRMED because of holdout size/coverage. For the ladder, do not call any of these a bulletproof lock yet; track the 0.98–0.99 and model-confirmed legs forward and re-check on a larger holdout.')
lines.append('- **For the 80–95% band focus:** this lane did not produce a confirmed new near-lock filter there. The 95–97c situational rules that looked good on discovery did not survive holdout; use the existing avoid-list guidance for the 80–95% band rather than new rules from this lane.')
lines.append('')

REPORT.write_text('\n'.join(lines) + '\n')
print('wrote', REPORT, 'lines', len(lines))
print('verdict counts:', vc)
