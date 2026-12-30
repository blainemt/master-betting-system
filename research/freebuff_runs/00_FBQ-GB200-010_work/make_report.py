#!/usr/bin/env python3
"""Generate GB200-010 NHL near-locks report from compact JSON outputs."""
import json
import subprocess
from pathlib import Path

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/00_FBQ-GB200-010_work'
REPORT = ROOT / 'research/gb200_zero_miss/lane_reports/GB200-010.md'

ev = json.load(open(OUT / 'eval_frozen_holdout.json'))
dis = json.load(open(OUT / 'discovery_summary.json'))
sup = json.load(open(OUT / 'supporting_summary.json'))
led_lines = [json.loads(l) for l in open(OUT / 'discovery_variants_ledger.jsonl')]
sup_lines = [json.loads(l) for l in open(OUT / 'supporting_ledger.jsonl')]

# no-overwrite guard
if REPORT.exists():
    tracked = subprocess.run(
        ['git', 'ls-files', '--error-unmatch', str(REPORT.relative_to(ROOT))],
        cwd=ROOT, capture_output=True, text=True)
    raise SystemExit(f'Refusing to overwrite existing report {REPORT} (tracked rc={tracked.returncode})')

k = sup['kalshi_85_95_nhl']
fs = sup['fs_historical_nhl']
lv = sup['live_states_nhl']

by_rule = {r['rule']: r for r in ev['results']}
led_by_rule = {r['rule']: r for r in led_lines}


def canon(rule):
    return ' & '.join(sorted(p.strip() for p in rule.split(' & ')))


led_by_canon = {canon(r['rule']): r for r in led_lines}


def pct(x, d=3):
    return '—' if x is None else f'{x:.{d}f}'


def fmt_rule(r):
    return '`' + r.replace(' & ', ' & ') + '`'


def edge_s(x):
    return '—' if x is None else f'{x:+.4f}'


lines = []
A = lines.append

A('# GB200-010 — NHL near-locks (97–99%+): market and situation')
A('')
A('**Lane:** B_nearlocks (NHL only) · **Date:** 2026-12-29/30 · **Research only — no bets, no orders, no live changes.**')
A('')
A('## Summary')
A('')
A('- **Discovery universe:** 1,383 distinct real NHL Kalshi legs, 190 games, 161 tickets, **28 slates** (2026-10-28..2026-12-27). Overall hit 84.96% vs mean price 84.44%. **Holdout:** 62 legs, 17 games, 18 tickets, **2 slates** (2026-12-28: 39 legs; 2026-12-29: 23 legs), not used for selection, scored once on frozen rules. Holdout contains **zero prop or moneyline legs** (spread 22, team_total 28, total 12); discovery is 1,138 prop legs + 245 game-line legs, so any prop-based rule has zero holdout coverage.')
A('- **Variant count:** **855 logged discovery/supporting variants = 697 real-leg discovery grid variants + 158 supporting variants** (128 Kalshi 85–95c NHL, 13 historical `fs_parlay_legs` NHL, 17 live-state NHL rules). The 697 real-leg grid is 48 atomic conditions + all unique pairs; 511 have n>=20; 316 have 3 folds. **36 frozen rules** (4 discovery candidates + 32 reference rules) were written to `frozen_manifest.json` before holdout scoring.')
A('- **No candidate filter is CONFIRMED on holdout.** All **4** discovery candidates are **INCONCLUSIVE** (holdout n=1–5, all 100% hit). **0 CONFIRMED.** Under the strict NBA-lane threshold (Wilson lower bound >=0.93) there were **0 candidates**; the 4 candidates use the pre-set NHL relaxation (Wilson lower >=0.85) because the NHL discovery sample is ~4x smaller.')
A('- **No variant survives multiple testing:** **0 of 697** real-leg variants pass BH q=0.10 for hit > price; **0** pass Bonferroni (alpha = 0.10/697 = 1.43e-4); **0** pass BH q=0.10 for hit > 97%. Minimum q for edge is **0.751** (`home_away=away & model_p>=0.90`, p=0.0033 uncorrected). No edge claim is certified.')
A('- **Market price alone is not a near-lock:** `price>=0.97` discovery n=10, hit **90.0%**, mean price 97.0c, edge **-7.0c**; `price>=0.95` n=70, hit **94.3%**, price 95.6c (-1.3c); `price_band[0.95,0.97)` n=60, hit 95.0%, price 95.4c (-0.4c); `price_band[0.97,0.98)` n=10, hit 90.0%, price 97.0c. There are **0 discovery rows >=0.98** and only 2 holdout rows both at 99c (2/2 hit). In discovery, price at 97c+ **overstates** hit rate; it never reaches 97–99%.')
A('- **Holdout price bands are tiny but higher:** `price>=0.95` n=12 hit 100% price 96.4c (+3.6c); `price>=0.97` n=3 hit 100% price 98.3c; `price>=0.98` n=2 hit 100% price 99.0c; `[0.90,0.95)` n=29 hit 89.7% price 91.7c (-2.0c); `[0.85,0.90)` n=12 hit 100% price 87.5c. These are single/2-date holdout slates and cannot confirm anything.')
A('- **Near-lock counts per slate are very small:** discovery has only **10 legs >=0.97 across 3 of 28 slates** (mean 0.36/slate, median 0, max 5 on 2026-12-08; 25 slates have none) and **70 legs >=0.95 across 9 of 28 slates** (mean 2.50, max 19 on 2026-12-08). `price>=0.98`: 0 discovery. `cal_p>=0.97`: 0 discovery. `model_p>=0.98`: 3 legs on 2 slates. Holdout: 3 legs >=0.97 on 1 of 2 slates (all 2026-12-28); 12 legs >=0.95 on both slates (8 on Dec 28, 4 on Dec 29). Full per-slate table below.')
A('- **Discovery candidates (all INCONCLUSIVE):** `price>=0.95 & home_away=away` D n=29 hit 100% price 95.7c (3/3 folds, min fold hit 1.000) / H n=4 hit 100% price 95.8c; `price_band[0.95,0.97) & home_away=away` D n=24 hit 100% price 95.4c (3/3) / H n=3 hit 100%; `price>=0.95 & live=True` D n=23 hit 100% price 95.5c (2/2 folds, F2 8/8, F3 14/14) / H n=5 hit 100% price 97.2c; `price>=0.93 & opp_b2b=True` D n=44 hit 97.7% price 94.0c (2/2 folds) / H n=1 hit 100%.')
A('- **Live legs are the cleanest situation signal but still unconfirmed:** `live=True & price>=0.95` is 23/23 in discovery (+4.5c) and 5/5 on holdout (+2.8c) → **INCONCLUSIVE** (holdout n=5). The broader `live=True & price>=0.90` was 45/46 (97.8%, +4.0c) discovery but fell to 8/9 (88.9%, -5.9c) on holdout → **NOT CONFIRMED**. `live=True & cal_p>=0.90` (24/24) and `mtype=prop_goal & opp_b2b=True` (32/32) are discovery-only F3 artifacts (no fold stability, no holdout props).')
A(f"- **Live game states (supporting; no leg-price join):** matched {lv['discovery_matched_snapshots']:,} non-final NHL snapshots / {lv['discovery_matched_events']} events / {len(lv['discovery_dates'])} ET dates in discovery (`live_states_preholdout.jsonl`, Dec 9–27) and {lv['holdout_matched_snapshots']:,} snapshots / {lv['holdout_matched_events']} events / {len(lv['holdout_dates'])} ET dates in holdout (capture Dec 28–29). State `period>=3 & sec<=120 & abs_margin>=2`: discovery 52/52 events 100%, holdout 13/13 events 100%. State `period>=3 & sec<=300 & abs_margin>=2`: discovery 54/54 events 100%, holdout **14/15 events 93.3%** (one 2-goal third-period lead lost). `abs_margin>=3` was 100% in both (9 holdout events). Even a late 2-goal NHL lead is not guaranteed 97%+.")
A('- **Price already reflects the 80–95% band (supporting Kalshi 85–95c NHL universe, 2,203 legs, 51 slates, 2026-10-21..2026-12-26, no holdout):** overall hit 89.24% vs ask 89.62%, edge **-0.38c** (p=0.73); **0 of 128** tested variants pass BH q=0.10 or Bonferroni. Best nominal edge is `leg_type=game_team` (spread) +2.36c (n=320, p=0.108). `ask_band[0.92,0.94) & game_team` is 35/35 (100%) but 1 fold and no holdout → unconfirmed.')
A('- **Historical `fs_parlay_legs` NHL (book_contract prices, real-vig, NO side; no 2026-12-28+ holdout):** `ask>=0.95` n=109 hit 93.6% vs ask 96.6c (edge -3.0c); `ask>=0.97` n=47 hit 91.5% vs 97.7c (-6.2c); `ask>=0.98` n=23 hit 91.3% vs 98.3c (-7.0c); all in season 2023-24 only. High book asks overstate hit; this is not Kalshi ask data and makes no ROI/EDGE claim.')
A('- **80–95% priority focus (discovery real legs, hit vs price):** `[0.80,0.85)` n=233 hit 82.4% price 82.1c (+0.3c); `[0.85,0.90)` n=417 hit 88.7% price 87.2c (+1.6c); `[0.90,0.95)` n=363 hit 93.4% price 91.9c (+1.5c). Holdout `[0.90,0.95)` n=29 hit 89.7% price 91.7c (-2.0c). No 80–95 band rule passes multiplicity. The strongest uncorrected discovery signal is `home_away=away & model_p>=0.90`: n=127, hit 96.85%, price 90.0c, edge **+6.85c**, folds 3/3 edge+, min fold hit 94.9%, p=0.0033 uncorrected, q=0.751; holdout n=1 (100%) → **INCONCLUSIVE** (and 96.9% is below 97%, so not a near-lock).')
A('')
A('## Data and method')
A('')
A('- **Sport:** `sport == "nhl"` only; no sport pooling.')
A('- **Discovery/holdout:** discovery = `is_holdout == 0` (placed before 2026-12-28); holdout = `is_holdout == 1` (placed on/after 2026-12-28: 2026-12-28, 2026-12-29). Dates are the extract `placed_date`; no raw UTC timestamp slicing. Holdout outcomes were never used for selection or tuning. `frozen_manifest.json` was written before the single holdout scoring pass.')
A('- **Discovery folds (chronological, balanced by leg count):** F1 = 14 slates / 380 legs (2026-10-28..2026-11-27); F2 = 6 slates / 518 legs (2026-11-28..2026-12-08); F3 = 8 slates / 485 legs (2026-12-11..2026-12-27).')
A('- **Variant grid:** 54 atomic conditions attempted; 48 kept (constant-on-NHL atoms dropped: `price>=0.98`, `price>=0.99`, `price_band[0.98,0.99)`, `price_band[0.99,1.0]`, `cal_p>=0.97`, `cal_p>=0.98`). `base_l5_min`, `base_start_rate_l10`, `base_dnp_l5` are 100% missing for NHL (0/1,445) and `prot` is always False, so they were not used; `abs_spread` is only 0 or 1.5 (used `abs_spread>=1.5`). Atoms cover price levels/bands, market type, side, live, rest/b2b/venue, lead time, model_p/cal_p levels and edge, and ticket multiplicity. Every unique atom and pair mask was logged (697 unique).')
A('- **Statistics:** mean `(hit - price)` with game-cluster (`game_key`) and date-cluster (`placed_date`) one-sided t tests; conservative p = max(game-cluster, date-cluster, exact-binomial vs mean price). Wilson 95% lower bounds reported. Fold stability = folds with n>=5; candidate requires >=2 folds tested, min fold hit >=0.93, >=2 folds with positive edge.')
A('- **Multiplicity:** Benjamini–Hochberg q=0.10 and Bonferroni (alpha = 0.10/m) on conservative edge p across all 697 variants; BH q=0.10 also on the one-sided binomial test of hit > 0.97. Holdout BH q=0.10 across the 36 frozen rules.')
A('- **Pre-holdout candidate selection (fixed before holdout):** discovery n>=20, discovery hit>=0.97, Wilson 95% lower bound>=0.85, >=2 folds tested (n>=5), min fold hit>=0.93, >=2 folds positive edge. (Strict NBA-lane Wilson>=0.93 gave 0 candidates.)')
A('- **Holdout verdict rule (fixed before holdout):** CONFIRMED requires holdout n>=10, holdout hit>=0.97 and holdout edge>=-0.01; NOT CONFIRMED if holdout n>=10 with hit<0.97, or n=5–9 with hit<0.90 / edge<-0.02; otherwise INCONCLUSIVE.')
A('- **Supporting universes:** `kalshi_legs_85_95.csv.gz` NHL (2,203 rows; 51 dates; ask 0.85–0.95 only; max date 2026-12-26, no holdout; 128 variants with n>=20 and >=5 games; cluster by game and date; BH q=0.10). `fs_parlay_legs.parquet` NHL (20,302 rows YES+NO, all `price_source=book_contract`, `fair != ask` 100%; NO-side high-price rows used descriptively; 13 variants; no 2026-12-28+ holdout). `live_states_preholdout.jsonl` NHL plus `research/live_game/capture/2026-12-28.jsonl` and `2026-12-29.jsonl` (start_utc converted to America/New_York ET slate dates; 17 state rules; event- and snapshot-level).')
A('- **Guardrails:** No synthetic-ask ROI claims: all real-leg prices are real Kalshi asks, `fs_parlay_legs` rows used are real-vig `book_contract` (not `translated_main_fair` zero-vig rows) and are descriptive only. No maker-priced ROI/EDGE claim, so no maker-fill adverse-selection simulation was needed. No DB writes, no live model/process changes.')
A('')
A('## Price-band baseline (reference, not selected candidates)')
A('')
A('| Sport | Rule | Discovery n | Discovery hit | Discovery price | Discovery edge | Holdout n | Holdout hit | Holdout price | Holdout edge |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|')
for rule in ['price>=0.95', 'price>=0.96', 'price>=0.97', 'price>=0.98', 'price>=0.99',
             'price_band[0.80,0.85)', 'price_band[0.85,0.90)', 'price_band[0.90,0.95)',
             'price_band[0.95,0.97)', 'price_band[0.97,0.98)', 'price_band[0.98,0.99)',
             'price_band[0.99,1.0]']:
    x = by_rule.get(rule)
    if not x:
        continue
    d, h = x['disc'], x['hold']
    A(f"| NHL | {fmt_rule(rule)} | {d['n']} | {pct(d['hit'])} | {pct(d['price'])} | {edge_s(d['edge'])} | {h['n']} | {pct(h['hit'])} | {pct(h['price'])} | {edge_s(h['edge'])} |")
A('')
A('`price>=0.98` and `price>=0.99` have 0 discovery rows; their holdout rows are 2 legs at 99c (2/2 hit).')
A('')
A('## Candidate filters (frozen pre-holdout; scored once on holdout)')
A('')
A('| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |')
A('|---|---|---:|---:|---:|---|---:|---:|---:|---|')
for x in ev['results']:
    if not x['is_candidate']:
        continue
    d, h = x['disc'], x['hold']
    fold = f"{d.get('folds_same_sign', '—')}/{d.get('folds_tested', '—')} folds edge+, min fold hit {d.get('min_fold_hit', float('nan'))}"
    A(f"| NHL | {fmt_rule(x['rule'])} | {d['n']} | {pct(d['hit'])} | {pct(d['price'])} | {fold} | {h['n']} | {pct(h['hit'])} | {pct(h['price'])} | **{x['verdict']}** |")
A('')
A('Holdout n is 1–5 for every candidate, so none can be CONFIRMED. Holdout edges are +2.8c to +4.7c, in the same direction as discovery, but the sample cannot separate a real 97%+ rate from noise.')
A('')
A('## Reference rules (not candidates; informational)')
A('')
A('| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n | Holdout hit | Holdout price | Holdout edge | Label |')
A('|---|---|---:|---:|---:|---|---:|---:|---:|---:|---|')
for x in ev['results']:
    if x['is_candidate']:
        continue
    d, h = x['disc'], x['hold']
    lr = led_by_rule.get(x['rule']) or led_by_canon.get(canon(x['rule']))
    if lr is not None:
        mfh = lr.get('min_fold_hit')
        mfh_s = '—' if mfh is None or mfh != mfh else f"{float(mfh):.4f}"
        fold = f"{int(lr['folds_same_sign'])}/{int(lr['folds_tested'])} folds edge+, min fold hit {mfh_s}"
    else:
        fold = '—'
    A(f"| NHL | {fmt_rule(x['rule'])} | {d['n']} | {pct(d['hit'])} | {pct(d['price'])} | {fold} | {h['n']} | {pct(h['hit'])} | {pct(h['price'])} | {edge_s(h['edge'])} | {x['verdict']} |")
A('')
A('Key failed/holdout references: `live=True & price>=0.90` discovery 45/46 (97.8%) but holdout 8/9 (88.9%, -5.9c); `live=True & price>=0.93` discovery 33/34 (97.1%) but holdout 6/7 (85.7%, -10.3c); `mtype=game_lines & price>=0.95` discovery 13/13 and holdout 12/12 (100%, +3.6c) but discovery n=13 is below the n>=20 candidate floor and prop coverage is absent on holdout; `home_away=away & model_p>=0.90` discovery 123/127 (96.85%, +6.85c, p=0.0033) but holdout n=1.')
A('')
A('## Per-slate near-lock counts (real NHL Kalshi legs)')
A('')
A('| Slate date | Split | Legs | Games | >=0.95 | >=0.97 | >=0.98 | [0.98,0.99) | >=0.99 | cal_p>=0.97 | model_p>=0.98 | live&>=0.90 | live&>=0.95 |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
for r in ev['per_slate_counts']:
    A(f"| {r['slate_date']} | {r['split']} | {r['n_legs']} | {r['n_games']} | {r['price>=0.95']} | {r['price>=0.97']} | {r['price>=0.98']} | {r['price_band[0.98,0.99)']} | {r['price_band[0.99,1.0]']} | {r['cal_p>=0.97']} | {r['model_p>=0.98']} | {r['live&price>=0.90']} | {r['live&price>=0.95']} |")
A('')
ds = ev['per_slate_summary']['discovery']
hs = ev['per_slate_summary']['holdout']
A(f"Discovery (28 slates): mean legs/slate {ds['mean_legs_per_slate']}, mean games/slate {ds['mean_games_per_slate']}; `price>=0.95` mean {ds['mean_price>=0.95_per_slate']}/slate (median {ds['median_price>=0.95_per_slate']}, max {ds['max_price>=0.95_per_slate']}, slates with any {ds['slates_with_any_price>=0.95']}/28, total {ds['total_price>=0.95']}); `price>=0.97` mean {ds['mean_price>=0.97_per_slate']}/slate (median {ds['median_price>=0.97_per_slate']}, max {ds['max_price>=0.97_per_slate']}, slates with any {ds['slates_with_any_price>=0.97']}/28, total {ds['total_price>=0.97']}); `price>=0.98` total {ds['total_price>=0.98']}; `model_p>=0.98` total {ds['total_model_p>=0.98']} on {ds['slates_with_any_model_p>=0.98']} slate(s); `cal_p>=0.97` total {ds['total_cal_p>=0.97']}; `live&>=0.90` total {ds['total_live&price>=0.90']} on {ds['slates_with_any_live&price>=0.90']} slates; `live&>=0.95` total {ds['total_live&price>=0.95']} on {ds['slates_with_any_live&price>=0.95']} slates.")
A('')
A(f"Holdout (2 slates, 2026-12-28 and 2026-12-29): 62 legs, 17 games; `price>=0.95` total {hs['total_price>=0.95']} (mean {hs['mean_price>=0.95_per_slate']}/slate, both slates have >=1), `price>=0.97` total {hs['total_price>=0.97']} on {hs['slates_with_any_price>=0.97']} slate (Dec 28 only), `price>=0.98` total {hs['total_price>=0.98']} (Dec 28 only; both at 0.99), `cal_p>=0.97` total {hs['total_cal_p>=0.97']}, `model_p>=0.98` total {hs['total_model_p>=0.98']}, `live&>=0.90` total {hs['total_live&price>=0.90']} (Dec 28 only), `live&>=0.95` total {hs['total_live&price>=0.95']} (Dec 28 only).")
A('')
A('## Supporting checks')
A('')
A('### Kalshi 85–95c NHL universe (`kalshi_legs_85_95.csv.gz`, 2,203 rows, 51 dates, no holdout)')
A('')
A(f"- Coverage: {k['coverage']['n_rows']} rows, dates {k['coverage']['date_min']}..{k['coverage']['date_max']}, ask {k['coverage']['ask_min']:.2f}–{k['coverage']['ask_max']:.2f}; **0 rows with ask>=0.97** (universe is 85–95c only), so it cannot test 97–99% near-locks.")
over = k['overall']
A(f"- Overall: n={over['n']}, hit {over['hit']:.4f} vs ask {over['price']:.4f}, edge {over['edge']:+.4f} (conservative p={over['p_edge_cons']:.3f}, 373 games, 51 dates).")
A(f"- By leg type: " + '; '.join(f"{lt} n={v['n']} hit {v['hit']:.3f} ask {v['price']:.3f} edge {v['edge']:+.4f} (p={v['p_edge_cons']:.3f})" for lt, v in k['by_leg_type'].items() if v['n'] >= 20) + '.')
A(f"- Multiple testing: **{k['variant_count_tested']} tested variants** (n>=20, >=5 games); **{k['bh_sig_edge_q10_count']}** pass BH q=0.10; **{k['bonf_sig_edge_count']}** pass Bonferroni. Best nominal edges: `leg_type=game_team` +2.36c (n=320, p=0.108, 3 folds, 2 positive); `ask_band[0.92,0.94) & leg_type=game_team` +7.54c (35/35, p=0.064, 1 fold); `ask_band[0.85,0.88) & leg_type=game_team` +4.19c (n=152, p=0.081, 3 folds, 2 positive). None is confirmed.")
A(f"- Per-slate near-95 counts: mean {k['per_slate_summary']['mean_legs_per_slate']} legs/slate; mean `ask>=0.90` {k['per_slate_summary']['mean_ask>=0.90_per_slate']}/slate (total {k['per_slate_summary']['total_ask>=0.90']}); mean `ask>=0.94` {k['per_slate_summary']['mean_ask>=0.94_per_slate']}/slate (total {k['per_slate_summary']['total_ask>=0.94']}).")
A('')
A('### Historical `fs_parlay_legs` NHL (book_contract prices; real-vig; no holdout)')
A('')
A(f"- Rows: {fs['n_rows_all_nhl']} NHL rows (YES 10,151 + NO 10,151), price_source={fs['price_sources']}, `fair != ask` share = {1 - fs['fair_equals_ask_share']:.3f} (real-vig). Seasons {fs['seasons']}; markets {fs['markets']}. No rows dated on/after 2026-12-28 → no holdout columns.")
A('- High-price rows are all NO side (under). Descriptive calibration:')
A('')
A('| Rule (side NO) | n | hit | mean ask | edge | seasons |')
A('|---|---:|---:|---:|---:|---|')
for r in sup_lines:
    if r.get('family') == 'fs_historical_nhl_no_side' and r['n'] > 0 and r['rule'] in (
            'ask_band[0.80,0.85)', 'ask_band[0.85,0.90)', 'ask_band[0.90,0.95)',
            'ask_band[0.95,0.97)', 'ask_band[0.97,0.98)', 'ask_band[0.98,0.99)',
            'ask_band[0.99,1.0]', 'ask>=0.95', 'ask>=0.97'):
        seasons = ', '.join(f"{s}: n={v['n']} hit={v['hit']:.3f}" for s, v in r['season_stats'].items() if v['n'] > 0)
        A(f"| `{r['rule']}` | {r['n']} | {r['hit']:.3f} | {r['price']:.3f} | {r['edge']:+.4f} | {seasons} |")
A('')
A('These are historical sportsbook contract prices, not Kalshi asks; no ROI/EDGE claim is made. High asks overstate hit rate and almost all high-price rows are from 2023-24.')
A('')
A('### Live game-state NHL near-locks (`live_states_preholdout.jsonl` + Dec 28–29 capture)')
A('')
A(f"- Discovery: {lv['discovery_nonfinal_snapshots']} non-final snapshots; {lv['discovery_matched_snapshots']} matched to a final result across {lv['discovery_matched_events']} events and {len(lv['discovery_dates'])} ET dates ({lv['discovery_dates'][0]}..{lv['discovery_dates'][-1]}). Holdout: {lv['holdout_matched_snapshots']} snapshots, {lv['holdout_matched_events']} events, {len(lv['holdout_dates'])} ET dates ({', '.join(lv['holdout_dates'])}).")
A('- Representative states (event-level winner = leader at first qualifying snapshot):')
A('')
A('| State rule | Disc snapshots | Disc events | Disc snapshot win | Disc event win | Hold snapshots | Hold events | Hold snapshot win | Hold event win |')
A('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
for r in sup_lines:
    if r.get('family') == 'live_state_nhl' and r['rule'] in (
            'period>=3 & sec<=60 & abs_margin>=2',
            'period>=3 & sec<=120 & abs_margin>=2',
            'period>=3 & sec<=180 & abs_margin>=2',
            'period>=3 & sec<=300 & abs_margin>=2',
            'period>=3 & sec<=300 & abs_margin>=3',
            'period>=3 & sec<=600 & abs_margin>=2',
            'period>=3 & sec<=600 & abs_margin>=3',
            'period>=2 & sec<=120 & abs_margin>=3'):
        d, h = r['disc'], r['hold']
        A(f"| `{r['rule']}` | {d['n_snapshots']} | {d['n_events']} | {d['snapshot_hit']:.4f} | {d['event_hit']:.4f} | {h['n_snapshots']} | {h['n_events']} | {h['snapshot_hit']:.4f} | {h['event_hit']:.4f} |")
A('')
A(f"- Representative state `period>=3 & sec<=300 & abs_margin>=2` events by ET slate: discovery {lv['ref_state_discovery_events_by_slate']}; holdout {lv['ref_state_holdout_events_by_slate']}.")
A('- These are game-state win rates only; there is no leg-level live score/price join in the extract. One late 2-goal lead was lost on holdout (event/snapshot 93.3%/96.0% at <=300s), so even late 2-goal states are not guaranteed 97%+. `abs_margin>=3` was 16/16 discovery and 4/4 holdout events at <=300s (tiny holdout).')
A('')
A('## Multiple-testing ledger and variant count')
A('')
A('- **Real-leg discovery grid:** 697 unique variants on real NHL Kalshi legs; BH q=0.10 edge>0 passes: **0**; Bonferroni passes: **0**; BH q=0.10 hit>97% passes: **0**. Minimum q edge = 0.751; minimum conservative p = 0.0033 (`home_away=away & model_p>=0.90`). 511 variants have n>=20; 316 have 3 folds.')
A(f"- **Supporting variants:** {sup['supporting_variant_count']} total = {sup['kalshi_variant_count']} Kalshi 85–95c + {sup['fs_variant_count']} historical fs + {sup['live_state_variant_count']} live-state rules. Kalshi BH q=0.10 passes: {k['bh_sig_edge_q10_count']}; Bonferroni passes: {k['bonf_sig_edge_count']}.")
A(f"- **Total logged variants:** **855** (697 + 158). **Frozen rules scored once on holdout:** {ev['frozen_rule_count']} (4 candidates + 32 reference); holdout BH q=0.10 edge>0 passes: 0 of {ev['frozen_rule_count']}. **FINAL VARIANT COUNT: 855** (plus 36 frozen-rule holdout evaluations).")
A('- **Files:** `research/freebuff_runs/00_FBQ-GB200-010_work/discovery_variants_ledger.jsonl`, `discovery_summary.json`, `frozen_manifest.json`, `eval_frozen_holdout.json`, `supporting_ledger.jsonl`, `supporting_summary.json`, scripts `rules_nhl.py`, `discovery_scan.py`, `holdout_eval.py`, `supporting_checks.py`, `make_report.py`. Intermediate candidate CSV was removed after its rows were embedded in the JSON summaries.')
A('')
A('## Verdict and practical takeaway')
A('')
A('- **Confirmed near-lock filter: none.** No discovery candidate reaches the holdout sample needed to confirm (all 4 INCONCLUSIVE); no variant survives BH/Bonferroni. Any finding that does not replicate across time folds or holdout is not confirmed — the 32/32 `prop_goal & opp_b2b` and 24/24 `live & cal_p>=0.90` rules are F3-only artifacts, and the 97.8% `live & price>=0.90` discovery rule fell to 88.9% on holdout (NOT CONFIRMED).')
A('- **Does price already reflect 97–99%+ near-locks?** In this data, yes or it overstates: discovery `price>=0.97` hit 90.0% at 97.0c (-7.0c); `price>=0.98` has zero discovery rows; the historical high-ask book rows hit 91–94% at 96–98c; the Kalshi 85–95c universe is -0.38c. The 4 candidate pockets at 95c+ (away legs, live 95c+ legs, opp_b2b 93c+) are directionally positive on both splits (+2.8c to +4.7c) but holdout n=1–5, so they are **INCONCLUSIVE**, not locks.')
A('- **How many near-lock legs per slate?** In the real NHL ticket extract: discovery averages **0.36 legs/slate at price>=0.97** (25 of 28 slates have zero; max 5) and **2.50 legs/slate at price>=0.95** (19 of 28 slates have zero; max 19). At `price>=0.98` there are **0** discovery legs and 2 holdout legs (both 2026-12-28, both hit). Support Kalshi 85–95c universe has 5.25 legs/slate at ask>=0.94 on average. True 97–99%+ legs are rare and mostly absent from many slates.')
A('- **For the 4:30 AM ladder 80–95% band:** no new confirmed near-lock filter; the band is roughly fairly priced on discovery (+0.3c to +1.6c) and slightly negative on holdout 90–95% (-2.0c). Do not treat any 80–95c NHL leg as a bulletproof lock from this lane. The only uncorrected discovery signal worth tracking is `home_away=away & model_p>=0.90` (96.85% hit at 90c, n=127, 3/3 folds, p=0.0033, q=0.751; holdout n=1), which is unconfirmed and below 97%.')
A('')

REPORT.write_text('\n'.join(lines))
print('wrote', REPORT, 'lines', len(lines))
