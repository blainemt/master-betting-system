#!/usr/bin/env python3
"""Build the GB200-010-R2 NHL near-locks refill pass 2 lane report."""
import json
from pathlib import Path
import pandas as pd

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/00_FBQ-GB200-010-R2_nhl_B_nearlo_work'
REPORT_DIR = ROOT / 'research/gb200_zero_miss/lane_reports'
REPORT = REPORT_DIR / '00_FBQ-GB200-010-R2_nhl_B_nearlo.md'

scan = json.load(open(WORK / 'refill2_scan_summary.json'))
ev = json.load(open(WORK / 'eval_frozen_holdout_refill2.json'))
rt = json.load(open(WORK / 'redteam_checks.json'))
man = json.load(open(WORK / 'frozen_manifest_refill2.json'))
ledger = pd.read_csv(WORK / 'refill2_variants_ledger.csv')
ps = pd.read_csv(WORK / 'per_slate_counts_refill2.csv')


def disp(r):
    for a, b in [
        ('base_price95_away', 'price>=0.95 & home_away=away'),
        ('base_price93_oppb2b', 'price>=0.93 & opp_b2b=True'),
        ('base_price95_live', 'price>=0.95 & live=True'),
        ('base_band90_95', 'price_band[0.90,0.95)'),
        ('base_band80_95', 'price_band[0.80,0.95)'),
        ('base_price95', 'price>=0.95'),
    ]:
        r = r.replace(a, b)
    return r.replace(' & ', ' & ')


def f3(x, d=3):
    if x is None:
        return '—'
    return f'{x:.{d}f}'


def pct(x, d=1):
    if x is None:
        return '—'
    return f'{100 * x:.{d}f}%'


def fold_str(d):
    ft = d.get('folds_tested') or 0
    if ft == 0:
        return '—'
    return (f"{d['folds_same_sign']}/{ft} folds edge+, min fold hit "
            f"{f3(d['min_fold_hit'], 4)}")


def hold_str(h):
    if h['n'] == 0:
        return '0 / — / —'
    return f"{h['n']} / {pct(h['hit'])} / {f3(h['price'], 4)}"


def res_by_rule():
    return {r['rule']: r for r in ev['results']}


rb = res_by_rule()
lines = []
A = lines.append

A('# 00_FBQ-GB200-010-R2 — GB-200 zero-miss refill pass 2: NHL B_nearlocks (97–99%+)')
A('')
A('**Lane:** 00_FBQ-GB200-010-R2 (GB200-010 refill pass 2, B_nearlocks, **NHL only**) · '
  '**Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**')
A('')
A('New versioned report. Existing `GB200-010.md` and all other lane reports were read only and are unchanged. '
  'No `.db` files opened; only derived extracts in `research/gb200_zero_miss/inputs/` were read.')
A('')
A('## Summary')
A('')
A(f"- **Scope and splits (NHL only, never pooled):** discovery = `is_holdout == 0`, **{ev['discovery_n']:,} legs / 28 ET slates / 190 games** "
  "(2026-10-28..2026-12-27); holdout = `is_holdout == 1`, **62 legs / 2 ET slates / 17 games** "
  "(2026-12-28: 37 legs; 2026-12-29: 25 legs), scored once on rules frozen from discovery only. "
  "All date splits and per-slate counts use **ET slate date** from UTC `start` converted to America/New_York "
  "(not placed_date or raw UTC slicing); this moves 14 rows vs the prior report's placed_date table "
  "(12 discovery: 6 Nov 3→Nov 4, 6 Dec 26→Dec 27; 2 holdout: Dec 28→Dec 29).")
A(f"- **Refill variant count:** **{scan['variant_count_total']:,} new discovery variants** "
  f"(new_2way {scan['families'].get('new_2way', 0)}, new_3way {scan['families'].get('new_3way', 0)}, "
  f"cand_ext {scan['families'].get('cand_ext', 0)}, new_1way {scan['families'].get('new_1way', 0)}). "
  f"{scan['prior_010_mask_duplicates_dropped']} generated masks identical to prior GB200-010 variants were dropped; "
  f"{scan['empty_or_full_masks_dropped']} empty/constant masks were dropped. "
  f"**No refill variant survives multiple testing:** BH q=0.10 edge>0 passes **0/{scan['variant_count_total']:,}**, "
  f"Bonferroni **0/{scan['variant_count_total']:,}**, BH q=0.10 hit>97% **0/{scan['variant_count_total']:,}**. "
  f"Minimum q for edge is **{ledger['q_bh_edge'].min():.3f}**; minimum conservative p is **{ledger['p_edge_cons'].min():.5f}**. "
  f"Cumulative GB200-010 lane variants = 855 prior + {scan['variant_count_total']:,} refill = **2,551**.")
A(f"- **No new near-lock filter is CONFIRMED on holdout.** All **{ev['frozen_rule_count']}** frozen refill rules "
  f"({ev['near_lock_candidate_count']} near-lock candidates + {ev['priority_rule_count']} priority 80–95 rules + "
  f"{ev['reference_rule_count']} new references) are **INCONCLUSIVE** on holdout. "
  f"Holdout n is 0–5 for every new rule (the 2-day holdout has **zero player props** and almost no model coverage); "
  f"holdout BH q=0.10 edge passes **0/{ev['frozen_rule_count']}**, Bonferroni **0/{ev['frozen_rule_count']}**. "
  f"**CONFIRMED = 0, NOT CONFIRMED = 0, INCONCLUSIVE = {ev['frozen_rule_count']}.**")
A('- **Red-team of the 4 prior GB200-010 candidates (discovery-only, plus independent real-ask/real-vig checks):**')
A('  - **`price>=0.95 & home_away=away`** (29/29 discovery): stable inside discovery (3/3 folds, leave-one-date/game-out 100% hit), '
  'but **fails independent Kalshi high-ask replication**: on the 2,203-leg Kalshi 85–95c real-ask universe, away legs at ask>=0.94 are '
  '80 legs, 90.0% hit vs 94.48c (**edge −4.48c**), while home is 101 legs, 92.1% vs 94.40c (−2.32c); at ask==0.95 away is 38 legs, '
  '92.1% (−2.89c) vs home 40 legs, 97.5% (+2.50c). The 29/29 away cell is also 25 pregame + 4 live legs; '
  'pregame 95+ is overall 43/47 (91.5% vs 95.70c, −4.21c). Prior holdout was n=4, 4/4. **Status: not confirmed; weakened.**')
A('  - **`price_band[0.95,0.97) & home_away=away`** (24/24): same mass and same caveats as the parent away rule; independent high-ask replication fails. Prior holdout n=3, 3/3. **Not confirmed; weakened.**')
A('  - **`price>=0.95 & live=True`** (23/23): **in-play only**, 9 games across 3 dates, 14/23 (60.9%) on 2026-12-22 in just 2 games (SJSEA, VGKANA). '
  'Dec 8 legs (8/8) have explicit in-game states (P2/P3 with 2–3 goal leads or totals near the under line); Dec 22 legs are live rows with `cal_p == price` fallback. '
  'Excluding 2026-12-22 leaves 9/9. It is a real-time in-game near-certainty signal, **not a pregame 4:30 AM near-lock**; broader live legs at lower prices miss often (Dec 16: 30/39; Dec 26: 16/20). Prior holdout n=5, 5/5. **Not confirmed as a pregame rule.**')
A('  - **`price>=0.93 & opp_b2b=True`** (44 legs, 43 hits = 97.7%): 21 legs (47.7%) are on 2026-11-28 (20/21 hits there; sole miss TORPIT prop_pts NO 0.93 home); '
  'excluding that date is 23/23 (+6.09c), but only 5 dates / 7 games remain and discovery has only F2/F3 (F1 n=0). '
  'Independent Kalshi 85–95c: ask>=0.94 opp_b2b true **19/19, +5.47c** vs false 90.1%, −4.30c (directionally supportive, n=19, 12 games/7 dates); '
  'at ask==0.95 true 10/10 +5.0c; at ask>=0.93 true 37 legs 94.6% +0.81c vs false −3.00c; overall 85–95 opp_b2b true is −0.88c (n=145). '
  'Real-vig historical `fs_parlay` high-ask **contradicts**: ask>=0.95 opp_b2b true n=8, 87.5%, −8.89c vs false n=101, 94.1%, −2.54c. '
  'Prior holdout n=1, 1/1. **Not confirmed; mixed evidence.**')
A('- **Price reflectiveness (does the price already reflect 97–99%+?):** in discovery, **pregame** `price>=0.95` is 43/47 (91.5% vs 95.70c, **−4.21c**); '
  '`price>=0.97` is 9/10 (90.0% vs 97.0c, **−7.0c**) and pregame 97+ is 7/8 (87.5% vs 97.0c, −9.5c). '
  'Only **live** 95+ is 23/23 (100% vs 95.48c, +4.52c). Independent Kalshi 85–95c real asks: ask>=0.94 is 268 legs, 91.04% vs 94.38c (**−3.34c**); '
  'ask==0.95 is 102 legs, 93.14% vs 95.0c (−1.86c); overall 85–95 is −0.38c. Historical real-vig `fs_parlay` (book_contract): '
  'ask>=0.95 is 109 legs, 93.58% vs 96.58c (**−3.01c**); ask>=0.97 is 47 legs, 91.49% vs 97.70c (−6.21c). '
  '**High price does not identify a 97–99%+ pregame lock; at 95c+ it overstates pregame hit.**')
A('- **80–95% priority focus (discovery-only new signals; holdout still too small to confirm):** '
  '`lead_h(2,4] & home_away=away` n=130, hit 92.3%, price 83.93c, **+8.38c**, 3/3 folds, p_cons=0.0038, holdout n=1 (100%); '
  '`price_band[0.80,0.95) & opp_b2b=True & has_model=True` n=201, 94.0%, 88.14c, **+5.89c**, 2/2 folds, p=0.0039, holdout n=1; '
  '`price_band[0.80,0.95) & home_away=away & model_p>=0.90` n=120, 96.7%, 89.68c, **+6.98c**, 3/3 folds, p=0.0042, holdout n=0; '
  '`l10_mean>=1.0 & side=no` n=108, 90.7%, 81.56c, **+9.19c**, 2/2 folds, p=0.0063, holdout n=0; '
  '`l10_mean>=1.0 & price_band[0.85,0.90)` n=33, **33/33**, 87.30c, **+12.70c**, 2/2 folds, p=0.0113, holdout n=0. '
  'None passes BH/Bonferroni; these are forward-test hypotheses only.')
A('- **New near-lock discovery highlights (all INCONCLUSIVE):** `rest_days==3 & price>=0.90` n=72, 97.2%, 92.40c (+4.82c), 2/2 folds, holdout n=2; '
  '`price_band[0.90,0.95) & home_away=away & model_p>=0.90` n=64, 98.4%, 91.39c (+7.05c), 3/3 folds, holdout n=0; '
  '`price>=0.95 & home_away=away & live=False` n=25, **25/25**, 95.68c (+4.32c), 3/3 folds, holdout n=4 4/4; '
  '`model_p<price & price>=0.90` n=34, 34/34, 92.47c (+7.53c), 2/2 folds, holdout n=3 3/3; '
  '`price>=0.93 & opp_b2b=True & lead_h>=1` n=35, 35/35, 93.86c (+6.14c), 2/2 folds, holdout n=0. '
  'All are small-n, below 97% or without holdout coverage; none is a confirmed lock.')
A('- **Per-slate near-lock supply (ET slate dates):** discovery mean **0.36 legs/slate at price>=0.97** (3 of 28 slates have any; max 4), '
  '**2.50/slate at price>=0.95** (9 of 28 have any; max 19), **0 at price>=0.98**, **0 at cal_p>=0.97**, 0.11/slate at model_p>=0.98; '
  'new pregame-away-95 rule averages **0.89/slate** (25 total across 7 of 28 slates; table below). '
  'Holdout (2 slates) has 6.0 legs/slate >=0.95, 1.5 >=0.97, 1.0 >=0.98 (2 legs on Dec 28 only), 2.5 live>=0.95, 2.0 pregame-away>=0.95.')
A('- **Bottom line for the 4:30 AM ladder:** no confirmed NHL near-lock or 80–95% edge from this refill. '
  'Pregame 95c+ legs are overpriced on discovery and in two independent high-ask universes; the only 100% high-price cells are tiny, '
  'concentrated, or in-play. Use the new 80–95% signals only as forward-test watch items, not as locks.')
A('')
A('## Data and method')
A('')
A('- **Sport filter:** `sport == "nhl"` only; no sport pooling. Sources: `inputs/real_distinct_legs.parquet` (1,445 NHL rows), '
  '`inputs/real_legs_preholdout.jsonl` (NHL rows joined by `ticker|side` for pregame rolling/role features), '
  '`inputs/kalshi_legs_85_95.csv.gz` (NHL 2,203 rows), `inputs/fs_parlay_legs.parquet` (NHL real-vig `book_contract` rows), '
  'and prior lane outputs/ledgers under `research/gb200_zero_miss/` and `research/freebuff_runs/` read only.')
A('- **Holdout discipline:** selection, variant grid, fold choice, candidate threshold and frozen manifest were all fixed on discovery '
  '(`is_holdout == 0`) before holdout scoring. Holdout outcomes were read once, only in `refill2_freeze_eval.py`, to score the 45 frozen rules; '
  'prior GB200-010 holdout results are reported as informational prior-pass results, not re-selected here.')
A('- **ET slate dates:** `slate_date_et` = UTC `start` converted to America/New_York then date; 12 discovery and 2 holdout rows (14 total) differ from '
  '`placed_date` (all verified against ticker date for 1,443/1,445 rows; the 2 exceptions are late Dec 28 ET games dated Dec 28 PT). '
  'Folds are chronological, balanced by leg count on ET date: F1 14 slates / 380 legs, F2 6 slates / 518 legs, F3 8 slates / 485 legs.')
A('- **Joined pregame role features (`real_legs_preholdout.jsonl`):** 825 of 1,445 distinct legs matched; 669 have non-null `l10_*` features '
  '(`l10_side_rate`, `l10_reach`, `l10_mean`, `l5_min`, `season_min`, `pos`, `stat`) covering **F2 323 / F3 346 / F1 0** and **0 holdout rows** '
  '(file ends 2026-12-27). No postgame fields (`actual`, `minutes`, `team_margin`, `game_margin_abs`, `result`) were used as filters. '
  'Any rule using these features is conditional on availability and cannot be confirmed on this 2-day holdout.')
A('- **New variant grid:** new atoms = joined l10/role/position/stat features; model presence/gap/fallback flags (`cal_p == price` fallback flagged); '
  'finer price cells (95c/96c/97c ticks, [0.95,0.96), [0.96,0.97), [0.93,0.95)); finer lead/rest bins; `n_tickets=1`; `live=False`; '
  '`player_multi_leg` (same player, >=2 distinct legs in same game; structural/context caveat). Families: new_1way (32), '
  'new_2way new×old + new×new (1,148), cand_ext prior 4 candidate bases extended by one atom (95), targeted new_3way base × two curated extras (421). '
  'Every mask was hashed; 203 masks identical to prior GB200-010 variants were dropped; 590 empty/full masks dropped. '
  'No exact prior GB200-010 rule was re-run; 009-R1 band-only grid and T1–T7 sweep cells were reviewed to avoid repeating them.')
A('- **Statistics:** mean `(hit − price)` with one-sided t tests clustered by game (`game_key`) and date (`slate_date_et`), plus exact binomial '
  'vs mean price; conservative p = max(game, date, binomial). Wilson 95% lower bounds; fold stability = folds with n>=5. '
  'BH q=0.10 and Bonferroni (alpha = 0.10/m) applied across all 1,696 new variants on edge p and on hit>97% binomial p; '
  'holdout BH q=0.10 across 45 frozen rules.')
A('- **Frozen candidates:** pre-set discovery-only relaxed selection from GB200-010 (`n>=20 & hit>=0.97 & wilson_lo>=0.85 & '
  'folds_tested>=2 & min_fold_hit>=0.93 & folds_same_sign>=2`); strict NBA-style Wilson>=0.93 gave 0. '
  'Priority 80–95 rules (top 10) were pre-set as `n>=40 & edge>0 & folds_tested>=2 & folds_same_sign==folds_tested & p_edge_cons<=0.05 & '
  'mean price in [0.80,0.95)`, excluding near-lock candidates. Near-lock verdict rule = prior GB200-010 rule; priority verdict rule = '
  'holdout n>=10 & edge>=+0.01 & hit>=price to confirm, edge<=0 with n>=10 to reject, n<10 INCONCLUSIVE. '
  'No rule reached holdout n>=10, so all 45 are INCONCLUSIVE.')
A('- **Guardrails:** all prices are real Kalshi asks (real-leg extracts), Kalshi 85–95c rows are real asks, `fs_parlay` rows are real-vig '
  '`book_contract` (`fair != ask` 100%); no synthetic-ask (`translated_main_fair` zero-vig) rows, no ROI/EDGE=True claim, no maker-priced claim '
  '(maker fill simulator not applicable). No DB opened, no live process/model/recorder touched, no bets/orders, no commits.')
A('')
A('## Red-team of prior GB200-010 candidates (discovery-only + independent checks)')
A('')
A('| Sport | Prior rule | Discovery n / hit / price | Fold + concentration | Leave-one-out | Independent check | Prior holdout (from GB200-010) | Red-team verdict |')
A('|---|---|---|---|---|---|---|---|')
for r in ['price>=0.95 & home_away=away', 'price_band[0.95,0.97) & home_away=away',
          'price>=0.95 & live=True', 'price>=0.93 & opp_b2b=True']:
    x = rt['candidate_redteam'][r]
    d = x['discovery']
    dd = x['date_breakdown']
    topd = max(dd, key=lambda z: z['n']) if dd else None
    conc = f"top date {x.get('top_date_share')} ({topd['slate_date_et']}: {topd['n']}), top game {x.get('top_game_share')}"
    ef = [fv for fv in x['folds'].values() if fv['n'] >= 5]
    fstr = ('—' if not ef else f"{sum(1 for fv in ef if (fv['edge'] or 0) > 0)}/{len(ef)} folds edge+, "
            f"min fold hit {min(fv['hit'] for fv in ef):.4f}")
    loo_d = x.get('loo_date') or {}
    loo_g = x.get('loo_game') or {}
    loo = f"date edge {loo_d.get('edge_min')}..{loo_d.get('edge_max')}, hit {loo_d.get('hit_min')}..{loo_d.get('hit_max')}; game edge {loo_g.get('edge_min')}..{loo_g.get('edge_max')}"
    prior = next((z for z in ev['prior_gb200_010_candidate_holdout'] if z['rule'] == r), None)
    prior_s = f"n={prior['holdout']['n']}, hit={pct(prior['holdout']['hit'])}, price={f3(prior['holdout']['price'], 4)}, {prior['verdict']}" if prior else '—'
    if r == 'price>=0.95 & home_away=away':
        ind = 'Kalshi ask>=0.94: away n=80 −4.48c vs home n=101 −2.32c; ask==0.95 away 38 −2.89c vs home 40 +2.50c; pregame 95+ −4.21c'
        rt_v = 'NOT CONFIRMED'
    elif r == 'price_band[0.95,0.97) & home_away=away':
        ind = 'same as parent away rule; independent high-ask replication fails'
        rt_v = 'NOT CONFIRMED'
    elif r == 'price>=0.95 & live=True':
        ind = 'in-play only; 14/23 on Dec 22 in 2 games; pregame 95+ is 91.5% vs 95.7c'
        rt_v = 'NOT CONFIRMED'
    else:
        ind = 'Kalshi ask>=0.94 opp_b2b true 19/19 +5.47c vs false −4.30c; fs ask>=0.95 true n=8 −8.89c vs false −2.54c (contradicts)'
        rt_v = 'INCONCLUSIVE'
    A(f"| NHL | `{r}` | {d['n']} / {pct(d['hit'])} / {f3(d['price'], 4)} (+{d['edge'] * 100:.2f}c) | "
      f"{fstr}; {conc} | {loo} | {ind} | {prior_s} | **{rt_v}** |")
A('')
A('Key red-team details:')
A('- **Away at high price:** discovery split at 95+ is away 29/29 (100%), home 31/35 (88.6%, −7.06c), NA 6/6; pregame only is away 25/25 vs home 18/22 (81.8%). '
  'The away cell is not supported at high ask in the independent Kalshi universe; it is a small discovery pocket (29 legs, 8 dates) that includes 4 live legs. '
  'The new pregame refinement `price>=0.95 & home_away=away & live=False` is 25/25 discovery (+4.32c, 3/3 folds) and 4/4 holdout (n=4) — still INCONCLUSIVE.')
A('- **Live 95+:** the 23 rows are: Oct 29 1 moneyline; Dec 8 8 game lines/totals with explicit in-game states (e.g., `PHI @ WPG 4-2 P3 9:44`, '
  '`ANA @ OTT 5-1 P3 12:18`, `EDM 4-MIN 1 P2 0:00 lead 3 20 min left`); Dec 22 14 in-play legs across SJSEA and VGKANA (prop_goal NO, total YES, prop_ast NO, spread NO, prop_pts YES), '
  'all with `cal_p == price` fallback. Broader live legs at lower prices miss often; this is an in-play state effect, not a pregame lock.')
A('- **opp_b2b (opponent played previous day):** discovery 44 legs / 6 dates / 17 games; 21 legs on 2026-11-28 and 12 on 2026-12-11; F1 n=0; '
  'excluding 2026-11-28 gives 23/23 (+6.09c). Independent Kalshi high-ask direction is positive (19/19 at ask>=0.94, 12 games/7 dates, p_cons=0.343) '
  'but small; historical `fs_parlay` high-ask is negative. Derived home/away and opp_b2b encodings were validated on distinct discovery rows: '
  f"home/away agreement {rt['kalshi_validation']['home_away_agreement']:.4f} on {rt['kalshi_validation']['home_away_checked']:,} rows; "
  f"opp_b2b agreement {rt['kalshi_validation']['opp_b2b_agreement']:.4f} on {rt['kalshi_validation']['opp_b2b_checked']:,} rows.")
A('')
A('### Price-reflectiveness check (discovery + independent universes)')
A('')
A('| Universe / rule | n | hit | mean price | edge (c) | games / dates |')
A('|---|---:|---:|---:|---:|---|')
for label in ['band[0.80,0.95)', 'band[0.80,0.85)', 'band[0.85,0.90)', 'band[0.90,0.95)',
              'price>=0.95 (all)', 'price>=0.95 pregame (live!=True)', 'price>=0.95 live=True',
              'price>=0.97 (all)', 'price>=0.97 pregame (live!=True)']:
    v = rt['price_reflect'][label]
    if v['n']:
        A(f"| Discovery `{label}` | {v['n']} | {pct(v['hit'])} | {f3(v['price'], 4)} | {v['edge'] * 100:+.2f} | {v['n_games']} / {v['n_dates']} |")
# Kalshi rows
for lbl in ['ask==0.95', 'ask>=0.94', 'ask>=0.93', 'all 85-95']:
    c = rt['kalshi_tests'][lbl]
    v = c['overall']
    A(f"| Kalshi 85–95c real asks `{lbl}` | {v['n']} | {pct(v['hit'])} | {f3(v['price'], 4)} | {v['edge'] * 100:+.2f} | {v['n_games']} / {v['n_dates']} |")
for lbl in ['ask>=0.97', 'ask>=0.95', 'ask>=0.93']:
    c = rt['fs_tests'][lbl]
    v = c['overall']
    A(f"| fs_parlay real-vig `{lbl}` (book_contract) | {v['n']} | {pct(v['hit'])} | {f3(v['price'], 4)} | {v['edge'] * 100:+.2f} | {v['n_games']} / {v['n_dates']} |")
A('')
A('Independent Kalshi split checks (real asks, no holdout):')
A('')
A('| Ask level | Cell | n | hit | mean ask | edge (c) | games / dates | p_cons |')
A('|---|---|---:|---:|---:|---:|---|---:|')
for lbl in ['ask==0.95', 'ask>=0.94', 'ask>=0.93', 'ask>=0.92', 'ask>=0.90', 'all 85-95']:
    c = rt['kalshi_tests'][lbl]
    for key in ['ha_away', 'ha_home', 'opp_b2b_True', 'opp_b2b_False']:
        if key in c:
            v = c[key]
            A(f"| {lbl} | {key} | {v['n']} | {pct(v['hit'])} | {f3(v['price'], 4)} | {v['edge'] * 100:+.2f} | {v['n_games']} / {v['n_dates']} | {v['p_edge_cons']:.3f} |")
A('')
A('`fs_parlay` real-vig high-ask opp_b2b check (book_contract; no holdout; descriptive only, no ROI/EDGE claim):')
A('')
A('| Rule | n | hit | mean ask | edge (c) | seasons |')
A('|---|---:|---:|---:|---:|---|')
for lbl in ['ask>=0.97', 'ask>=0.95', 'ask>=0.93']:
    c = rt['fs_tests'][lbl]
    for key, nm in [('opp_b2b_1', 'opp_b2b=1'), ('opp_b2b_0', 'opp_b2b=0')]:
        if key in c:
            v = c[key]
            A(f"| `{lbl} & {nm}` | {v['n']} | {pct(v['hit'])} | {f3(v['price'], 4)} | {v['edge'] * 100:+.2f} | — |")
A('')
A('## Frozen refill 2 candidate filters (scored once on holdout)')
A('')
A('### Near-lock candidates (25; discovery n>=20, hit>=97%, Wilson lo>=0.85, >=2 folds, min fold hit>=93%)')
A('')
A('| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |')
A('|---|---|---:|---:|---:|---|---:|---:|---:|---|')
for r in man['near_lock_candidates']:
    x = rb[r]
    A(f"| NHL | `{disp(r)}` | {x['discovery']['n']} | {pct(x['discovery']['hit'])} | {f3(x['discovery']['price'], 4)} | "
      f"{fold_str(x['discovery'])} | {x['holdout']['n']} | {pct(x['holdout']['hit']) if x['holdout']['n'] else '—'} | "
      f"{f3(x['holdout']['price'], 4) if x['holdout']['n'] else '—'} | **{x['verdict']}** |")
A('')
A('Every holdout n is 0–4 (or 5 for `live=True & abs_spread>=1.5`, 5/5). All 25 are INCONCLUSIVE; strict Wilson>=0.93 candidates = 0. '
  'None passes BH or Bonferroni in discovery.')
A('')
A('### Priority 80–95 rules (10; discovery n>=40, edge>0, all tested folds positive, p_cons<=0.05)')
A('')
A('| Sport | Rule | Discovery n | Discovery hit | Discovery price | Discovery edge (c) | Fold stability | Holdout n / hit / price | Verdict |')
A('|---|---|---:|---:|---:|---:|---|---|---|')
for r in man['priority_80_95_rules']:
    x = rb[r]
    A(f"| NHL | `{disp(r)}` | {x['discovery']['n']} | {pct(x['discovery']['hit'])} | {f3(x['discovery']['price'], 4)} | "
      f"{x['discovery']['edge'] * 100:+.2f} | {fold_str(x['discovery'])} | {hold_str(x['holdout'])} | **{x['verdict']}** |")
A('')
A('Holdout n is 0–4 for every priority rule; none can confirm or reject. Notice that these are discovery-only hypotheses with cluster p as low as 0.0038 '
  'but BH q~0.95; they are not proven edges.')
A('')
A('### New reference rules (10; top new non-candidate masks by conservative p, n>=10)')
A('')
A('| Sport | Rule | Discovery n | Discovery hit | Discovery price | Discovery edge (c) | Holdout n / hit / price | Verdict |')
A('|---|---|---:|---:|---:|---:|---|---|')
for r in man['new_reference_rules']:
    x = rb[r]
    A(f"| NHL | `{disp(r)}` | {x['discovery']['n']} | {pct(x['discovery']['hit'])} | {f3(x['discovery']['price'], 4)} | "
      f"{x['discovery']['edge'] * 100:+.2f} | {hold_str(x['holdout'])} | **{x['verdict']}** |")
A('')
A('Prior GB200-010 candidates were already scored once in that report (INCONCLUSIVE all 4); they were red-teamed above and not re-scored here.')
A('')
A('## Per-slate near-lock counts (ET slate date)')
A('')
A('| Slate date (ET) | Split | Games | Legs | >=0.95 | >=0.97 | >=0.98 | cal_p>=0.97 | model_p>=0.98 | live&>=0.95 | pregame_away&>=0.95 | >=0.93&opp_b2b | lead24_away |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
for _, row in ps.iterrows():
    A(f"| {row['slate_date_et']} | {row['split']} | {int(row['games'])} | {int(row['n_legs'])} | "
      f"{int(row['price>=0.95'])} | {int(row['price>=0.97'])} | {int(row['price>=0.98'])} | "
      f"{int(row['cal_p>=0.97'])} | {int(row['model_p>=0.98'])} | {int(row['live&price>=0.95'])} | "
      f"{int(row['pregame_away&price>=0.95'])} | {int(row['price>=0.93&opp_b2b'])} | "
      f"{int(row['lead_h(2,4] & home_away=away'])} |")
A('')
A('`pregame_away&>=0.95` = `price>=0.95 & home_away=away & live=False`; `lead24_away` = `lead_h(2,4] & home_away=away` (top 80–95 priority rule). '
  'Dates use ET slate date; prior report used placed_date, shifting 12 discovery and 2 holdout rows (14 total, noted above).')
A('')
A('Discovery (28 slates): mean legs/slate 49.39; `price>=0.95` mean 2.50 (9/28 slates any, total 70), `price>=0.97` mean 0.36 (3/28 any, total 10), '
  '`price>=0.98` total 0, `cal_p>=0.97` total 0, `model_p>=0.98` total 3 (2 slates), `live&>=0.95` total 23 (3 slates), '
  '`pregame_away&>=0.95` total 25 (7 slates; mean 0.89), `price>=0.93&opp_b2b` total 44 (6 slates, 21 on 2026-11-28). '
  'Holdout (2 slates, 62 legs): `price>=0.95` 12 (mean 6.0), `price>=0.97` 3 (Dec 28 only), `price>=0.98` 2 (Dec 28 only, 99c), '
  '`live&>=0.95` 5 (Dec 28 only), `pregame_away&>=0.95` 4 (2 per slate), `cal_p>=0.97` 0, `model_p>=0.98` 0.')
A('')
A('## Supporting checks and interpretation')
A('')
A('- **Kalshi 85–95c real-ask universe (2,203 legs, 51 dates, 2026-10-21..2026-12-26, no holdout):** overall −0.38c; '
  'ask>=0.94 −3.34c (n=268); ask==0.95 −1.86c (n=102); ask>=0.93 −2.44c (n=484); away vs home and opp_b2b splits above. '
  'No subgroup survives multiplicity in a descriptive sense; the high ask band consistently overstates hit.')
A('- **Historical `fs_parlay` real-vig (book_contract, no holdout):** ask>=0.95 −3.01c (n=109); ask>=0.97 −6.21c (n=47); '
  'ask>=0.93 −4.47c (n=189); opp_b2b=1 at high ask is worse than opp_b2b=0. Not Kalshi asks; descriptive only, no ROI/EDGE claim.')
A('- **Live-state NHL check (prior GB200-010 + 013-R1):** the prior live-state grid found late P3 2+ goal leads are not zero-miss '
  '(one 2-goal lead lost on holdout; 93.3% at <=300s); 013-R1 confirmed only narrower late/lead-state rules with small holdout game counts. '
  'Refill 2 does not re-run the live-state grid; the live 95+ leg cell is in-play and concentrated.')
A('- **No model/calibration rule passes:** fallback `cal_p == price` contamination is flagged; model rules have near-zero holdout coverage '
  '(holdout model_p/cal_p rows are few); `has_model=True` rules n=1–3 holdout, all INCONCLUSIVE.')
A('')
A('## Multiple-testing ledger and variant count')
A('')
A(f"- **Refill 2 new discovery grid:** **{scan['variant_count_total']:,} unique variants**; n>=20: {scan['variants_n_ge_20']:,}; "
  f"3 folds: {int((ledger['folds_tested'] == 3).sum())}. BH q=0.10 edge passes **0**; Bonferroni passes **0**; "
  f"BH q=0.10 hit>97% passes **0**; Bonferroni hit>97% passes **0**. Minimum q edge = {ledger['q_bh_edge'].min():.3f}; "
  f"minimum conservative p = {ledger['p_edge_cons'].min():.5f} (`n_tickets=1 & opp_b2b=True`, n=169, 91.7% vs 83.9c, +7.84c, "
  "folds 2/3: F1 11 legs 63.6% — fold-unstable; structural ticket metadata caveat).")
A(f"- **Cumulative GB200-010 lane variants:** 855 prior + {scan['variant_count_total']:,} refill = **2,551** logged variants. "
  f"**Frozen refill rules scored once on holdout:** 45 (25 near-lock + 10 priority + 10 references); holdout BH q=0.10 edge passes 0/45; "
  f"Bonferroni 0/45. Verdicts: CONFIRMED 0, NOT CONFIRMED 0, INCONCLUSIVE 45.")
A('- **Red-team checks (descriptive, not discovery selection):** 4 prior-candidate deep red-teams; 7 control comparison tables; '
  '18 price-reflect cells; 6 Kalshi ask-threshold tests (plus home/away and opp_b2b validation); 5 fs ask-threshold tests; live-state text decode. '
  'All results in `redteam_checks.json`; no BH claim attached to red-team checks.')
A('- **Files (work dir `research/freebuff_runs/00_FBQ-GB200-010-R2_nhl_B_nearlo_work/`):** '
  '`refill2_redteam.py`, `redteam_checks.json`, `redteam.out`; `refill2_scan.py`, `refill2_variants_ledger.csv`, `refill2_scan_summary.json`, `scan.out`; '
  '`refill2_freeze_eval.py`, `frozen_manifest_refill2.json`, `eval_frozen_holdout_refill2.json`, `per_slate_counts_refill2.csv`, `freeze.out`; '
  '`make_report_refill2.py`. No raw prediction dumps created (none to delete). Existing reports untouched; this is a new versioned file.')
A('')
A('## Verdict and practical takeaway')
A('')
A('- **Confirmed NHL near-lock filter: none.** No refill candidate passes BH/Bonferroni; all 45 frozen rules are INCONCLUSIVE on the '
  '2-slate holdout (n 0–5). Prior candidates remain INCONCLUSIVE/NOT CONFIRMED. The away-at-95c candidate fails independent high-ask '
  'replication; the live-at-95c candidate is in-play only and concentrated on two games; opp_b2b is date-concentrated and mixed across independent universes.')
A('- **Does price already reflect 97–99%+?** For pregame, no — it overstates: discovery pregame 95+ is 91.5% vs 95.7c (−4.2c), '
  '97+ is 87.5% vs 97c (−9.5c), Kalshi high ask is −1.9c to −3.3c, and historical real-vig high ask is −3.0c to −6.2c. '
  'Only in-play 95+ is 100% in a tiny 23-leg sample; that is a live game-state effect, not a pregame near-lock.')
A('- **How many near-lock legs exist per slate?** In the real NHL extract, discovery has mean **0.36 legs/slate at price>=0.97** '
  '(only 3 of 28 slates have any; max 4) and **2.50/slate at price>=0.95** (9 of 28 have any; max 19); 0 at >=0.98 or cal_p>=0.97. '
  'Holdout has 1.5/slate >=0.97 and 6.0/slate >=0.95, but no props. True market-implied 97–99%+ legs are rare and mostly absent on many slates.')
A('- **For the 4:30 AM ladder / 80–95% priority:** no proven edge; the new discovery signals (`lead_h(2,4] & away`, '
  '`band80_95 & opp_b2b & has_model`, `band80_95 & away & model_p>=0.90`, l10_mean rules) are the best hypothesis set to forward-test '
  '(discovery edges +4.5c to +9.2c, cluster p 0.004–0.011) but none replicates on holdout (n=0–4) and none survives multiplicity. '
  'Do not treat any 80–95c or 95c+ NHL leg as bulletproof from this lane. Measure progress: 25 new discovery candidates and 10 priority rules measured, '
  '0 confirmed; main blocker is holdout coverage (no props, almost no model rows, only 2 slates).')
A('')
REPORT_DIR.mkdir(parents=True, exist_ok=True)
REPORT.write_text('\n'.join(lines) + '\n')
print('wrote', REPORT, 'bytes', REPORT.stat().st_size)
