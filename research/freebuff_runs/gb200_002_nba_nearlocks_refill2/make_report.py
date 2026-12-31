#!/usr/bin/env python3
"""Build GB200-002 R2 lane report from compact JSON outputs."""
import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks_refill2'
REPORT = ROOT / 'research/gb200_zero_miss/lane_reports/GB200-002_refill2.md'

# no-overwrite guard: never overwrite a git-tracked report
if REPORT.exists():
    r = subprocess.run(['git', 'ls-files', '--error-unmatch', str(REPORT.relative_to(ROOT))],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode == 0:
        raise SystemExit(f'STOP: {REPORT} is git-tracked; not overwriting')
# only our own untracked R2 report may be rewritten

summary = json.load(open(OUT / 'refill2_discovery_summary.json'))
ev = json.load(open(OUT / 'refill2_eval_holdout.json'))
rt = json.load(open(OUT / 'refill2_redteam.json'))
per_slate = pd.read_csv(OUT / 'refill2_per_slate_nearlocks.csv')

# add new-rule per-slate counts (read-only input)
d = pd.read_parquet(ROOT / 'research/gb200_zero_miss/inputs/real_distinct_legs.parquet')
nba = d[d.sport == 'nba'].copy()
for c in ['price', 'model_p', 'n_tickets', 'hit', 'is_holdout']:
    nba[c] = pd.to_numeric(nba[c], errors='coerce')
nba['new_rule'] = (nba.n_tickets >= 3) & (nba.model_p >= 0.95)
nr = nba.groupby('placed_date').agg(new_rule_n=('new_rule', 'sum'),
                                    new_rule_hits=('hit', lambda x: 0)).reset_index()
nr_rows = []
for date, sub in nba.groupby('placed_date'):
    s = sub[sub.new_rule]
    nr_rows.append(dict(slate_date=date, new_rule_n=int(len(s)), new_rule_hits=int(s.hit.sum())))
nr_df = pd.DataFrame(nr_rows)
per_slate = per_slate.drop(columns=[c for c in ['new_rule_n', 'new_rule_hits'] if c in per_slate.columns])
per_slate = per_slate.merge(nr_df, on='slate_date', how='left')
per_slate.to_csv(OUT / 'refill2_per_slate_nearlocks.csv', index=False)

results = ev['results']
cands = [r for r in results if r['is_candidate']]
refs = [r for r in results if not r['is_candidate']]
from collections import Counter
cv = Counter(r['verdict'] for r in cands)
rv = Counter(r['verdict'] for r in refs)


def f3(x, nd=3):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return '—'
    return f'{x:.{nd}f}'


RT_NEW_MAP = {x['rule']: x for x in rt['new_frozen_rules']}


def folds_str(r):
    folds = RT_NEW_MAP[r['rule']]['fold_stability']['folds']
    parts = []
    for f in ('1', '2', '3'):
        v = folds[f]
        if v[0]:
            parts.append(f'F{f} {v[0]}/{f3(v[1], 2)}')
        else:
            parts.append(f'F{f} 0')
    return '; '.join(parts)


def verdict_note(r):
    rule = r['rule']
    if r['verdict'] == 'CONFIRMED':
        return 'mechanical CONFIRMED; not BH; 11 holdout legs from 3 tickets (9 from one); fold2 3/4; n_tickets provenance caveat'
    return ''


# focused values
f098 = rt['focused']['price_band[0.98,0.99)']
f97 = rt['focused']['price>=0.97']
f99 = rt['focused']['price>=0.99']
fm98 = rt['focused']['model_p>=0.98']
fcal = rt['focused']['cal_p>=0.97']
fprot = rt['focused']['prot=True & price>=0.97']
fnew = rt['focused']['new_confirmed_n_tickets3_model95']
tick = rt['tick_compare']
shift = {(x['split'], x['bucket']): x for x in rt['high_price_shift']}

L = []
A = L.append

A('# GB200-002 R2 (refill pass 2) — NBA B_nearlocks: near-locks (97–99%+)')
A('')
A('**Date:** 2026-12-30 (PT) · **Sport:** NBA only (never pooled with other sports) · **Research only — no bets, no orders, no DB writes, no git push.**')
A('')
A('## Summary')
A('')
A('- **Scope and data.** NBA distinct real Kalshi ticket legs only (`real_distinct_legs.parquet`, `sport == "nba"`): **5,475 discovery legs** (placed 2026-10-21..2026-12-27; 38 slates, %d games) and **307 untouched holdout legs** (placed 2026-12-28: 168 legs / 4 games; 2026-12-29: 139 legs / 6 games). Holdout outcomes were not used to pick, tune or filter anything; the R2 candidates and references were frozen in `refill2_frozen_manifest.json` before the single holdout scoring pass.' % summary['discovery_games'])
A('- **Goal of this pass.** Refill pass 2: do not repeat prior tests. Test NEW variants and red-team the prior GB200-002 candidates, then report near-lock supply per slate. The prior pass 0 grid was **1,090** variants; this pass adds **%s new unique NBA leg-filter variants** (masks identical to the prior 1,090 were detected by MD5 and excluded — %s duplicate masks skipped). **Cumulative lane variant grid = %s variants.**' % (f"{summary['variant_count_new']:,}", f"{summary['skipped_duplicate_of_prior']:,}", f"{summary['variant_count_new'] + 1090:,}"))
A('- **Multiplicity.** Of the %s new variants, **0 pass BH q=0.10 for edge > price**, **0 pass Bonferroni**, and **0 pass BH q=0.10 for hit > 0.97**. Combined with the prior 1,090 variants: **0 pass BH q=0.10**. No multiple-testing-certified edge over price in this pass.' % f"{summary['variant_count_new']:,}")
A('- **New frozen candidates.** **%s** new variants passed the pre-set discovery screen (all are nested 100%%/near-100%% subsets of high-price/model-confirmed legs; 40 were frozen by rank). Holdout verdicts: **CONFIRMED=%d, NOT CONFIRMED=%d, INCONCLUSIVE=%d**. The 2 CONFIRMED rows are effectively the same rule (`n_tickets>=3 & model_p>=0.95`; the second adds a redundant `price>=0.90`). It went **80/81 (98.8%%) discovery at 96.0c** and **11/11 (100%%) holdout at 96.3c**, but it is **not a certified edge**: 0 BH/Bonferroni passes (discovery p_cons=0.165, holdout p_cons=0.658, combined exact p=0.120), holdout n=11 legs came from only **3 tickets** (9 legs from one Dec 28 cross-category ticket), discovery fold 2 was **3/4 (75%%)** with n=4, and `n_tickets` is a ticket-reuse count whose availability at placement time is not established.' % (summary['candidate_pass_count'], cv.get('CONFIRMED', 0), cv.get('NOT CONFIRMED', 0), cv.get('INCONCLUSIVE', 0)))
A('- **Prior candidates red-teamed — no upgrade.** `price_band[0.98,0.99)` / exact `price==0.98` is still **89/89 discovery + 9/9 holdout = 98/98 (100%%) at 98.0c**; it survives dropping the top date (42/42) and top game (83/83), and is 17/17, 2/2, 70/70 across folds. Holdout n=9 is below the n>=10 confirmation threshold and exact binomial p vs 98c is 0.138, so the verdict stays **INCONCLUSIVE** (best observed near-lock pocket, not a certified edge). `cal_p>=0.97` is still discovery-only (2 dates, 0 holdout rows) → **INCONCLUSIVE**. `model_p>=0.98` is 38/38 discovery + 5/5 holdout (holdout: 1 date, 1 ticket; p=0.32) → **INCONCLUSIVE**. `prot=True & price>=0.97` fell to **87.5%% (n=16)** on holdout → **NOT CONFIRMED**. `price>=0.97` overall went **96.5%% discovery → 91.7%% holdout** at 97.9c; `price>=0.99` went **95.5%% → 83.3%%** at 99c — the price overstates the 97c and 99c bands, not understates them.' % ())
A('- **Price tick pattern.** Exact 0.98 and 0.99 ticks diverged: 0.98 = 98/98 (100%%), 0.99 = 69/73 (94.5%% combined). Nominal Fisher p = %.3f combined (discovery %.3f, holdout %.3f) — this is a red-team diagnostic, not a multiplicity-controlled finding (0.98 was a prior candidate; p is unadjusted).' % (tick['combined']['p_fisher'] or 1.0, tick['discovery']['p_fisher'] or 1.0, tick['holdout']['p_fisher'] or 1.0))
A('- **Does price already reflect near-locks?** Mostly yes, and for 97c/99c it overstates: 0.98 tick edge +2.0pp (p=0.138), `model_p>=0.98` edge +2.6pp (p=0.32), new rule edge +2.8pp (p=0.12). None is BH-significant. At 0.98 the market is roughly fair; at 0.97 and 0.99 the market is too high.' )
A('- **Domain shift in holdout (red flag).** All 24 holdout legs >=0.97 include **8 high-price game-line legs** (`alt_spread` 5, `team_total` 3) that are essentially absent in discovery (only 1 team_total at 0.97). Those 8 went 8/8 in holdout while holdout high-price **props went 14/16 (87.5%%)** (vs 245/254 = 96.5%% in discovery). This makes the holdout price-band result unstable and is another reason not to call near-locks confirmed.' )
A('- **Near-lock supply per slate.** Discovery averages **%.2f legs >=0.97 per slate** (255 legs / 38 slates; 21 of 38 slates have >=1), **%.2f legs at exact 0.98 per slate** (89 legs), **%.2f >=0.99 per slate** (69 legs); `cal_p>=0.97` exists on only 2 slates; `model_p>=0.98` averages 1.0/slate. Holdout slates: Dec 28 has 22 legs >=0.97 (7 at 0.98, 6 >=0.99, 5 model_p>=0.98); Dec 29 has 2 legs >=0.97 (both 0.98). Full table below.' % (per_slate[per_slate.split == 'discovery'].price_ge_97.mean(), per_slate[per_slate.split == 'discovery'].price_eq_98.mean(), per_slate[per_slate.split == 'discovery'].price_ge_99.mean()))
A('')
A('## Data and method')
A('')
A('- **Sport:** `sport == "nba"` only. No pooling with NFL/NHL/NCAAB/NCAAF.')
A('- **Holdout:** placed on/after 2026-12-28. Used once on the frozen R2 manifest (55 new rules) and for red-team diagnostics of prior frozen rules; never used to choose or tune a rule.')
A('- **Time folds:** same chronological 3-fold split as pass 0 (Fold 1 = 23 slates / 1,685 legs; Fold 2 = 9 slates / 1,639 legs; Fold 3 = 6 slates / 2,151 legs).')
A('- **New variant families (not in the prior 54-atom single/pair grid):** price-tick and fine-band atoms (`price==0.98`, `==0.99`, `>=0.975`, `>=0.985`, bands `[0.95,0.96)`, `[0.96,0.97)`, `[0.96,0.98)`, `[0.96,0.99)`, `[0.97,0.99)`, `[0.975,0.985)`, `[0.98,1.0]`); `mtype2` detail (alt_spread, moneyline, prop_pra/stl/blk/2d/reb/ast/3pt/pts, prop_other, game_lines); refined situation thresholds (base_l5_min 30/32/<=24/<=22, base_start_rate_l10 0.9/0.99/==0, base_dnp_l5==0/>=1, base_n 15/25, abs_spread 3/5/<5/<3, rest_days 3/<=1/2, n_tickets 2/3/5/==1, lead_h 2/6/<0/[0,1), period=period, model_p 0.96/0.99/notna, model−price 0.05/0.10/<0, cal_p 0.99/notna, cal−model >=0.03); new×all pairs; focused triples (`price-focus & situational & situational`). Every non-empty new mask is logged with MD5 dedup against the prior 1,090 masks.')
A('- **Statistics:** same as pass 0 — Wilson 95%% interval, cluster-robust one-sided t test on edge for game and slate date, exact binomial edge test vs mean price, conservative p = max(game-cluster, date-cluster, binomial); BH q=0.10 and Bonferroni 0.10/m; hit>0.97 binomial family with its own BH q=0.10. Red-team adds ticket-cluster diagnostics and leave-one-date/game-out checks (diagnostics only, not new filter variants).')
A('- **Pre-holdout candidate screen (fixed before scoring):** discovery n>=20, hit>=0.97, Wilson lower>=0.93, >=2 folds with n>=5, min fold hit>=0.93, edge>0 in >=2 folds. Of %s passing nested variants, top 40 frozen by min-fold-hit, then n, then hit.' % f"{summary['candidate_pass_count']:,}")
A('- **Holdout verdict rule (fixed):** CONFIRMED requires holdout n>=10, hit>=0.97 and edge>=-0.01; NOT CONFIRMED if holdout n>=10 with hit<0.97, or n=5–9 with hit<0.90/edge<-0.02; otherwise INCONCLUSIVE. Verdicts are mechanical; multiplicity and red-team caveats are reported separately.')
A('- **Rejected data:** no synthetic-ask (`translated_main_fair`) ROI/EDGE claims; `fs_parlay_legs` real-vig NBA max fair is 0.949 and `kalshi_legs_85_95` max ask is 0.95, so neither can test 97–99c near-locks. No maker/ROI claims are made in this lane.')
A('')
A('## New frozen candidate filters (NBA)')
A('')
A('Table columns: sport, rule, discovery n / hit / price, fold stability (fold n/hit), holdout n / hit / price, verdict. All 40 frozen candidates are listed; they are nested subsets, not independent findings.')
A('')
A('| Sport | Rule | Disc n | Disc hit | Disc price | Fold stability | Hold n | Hold hit | Hold price | Verdict |')
A('|---|---|---:|---:|---:|---|---:|---:|---:|---|')
for r in sorted(cands, key=lambda x: (x['verdict'] != 'CONFIRMED', -x['disc']['n'])):
    d_ = r['disc']; h_ = r['hold']
    A(f"| NBA | `{r['rule']}` | {d_['n']} | {f3(d_['hit'])} | {f3(d_['price'])} | {folds_str(r)} | {h_['n']} | {f3(h_['hit'])} | {f3(h_['price'])} | {r['verdict']} |")
A('')
A('Verdict counts: CONFIRMED=%d, NOT CONFIRMED=%d, INCONCLUSIVE=%d. The two CONFIRMED rules share the same holdout legs and differ by one discovery 0.81c leg; treat them as one finding.' % (cv.get('CONFIRMED', 0), cv.get('NOT CONFIRMED', 0), cv.get('INCONCLUSIVE', 0)))
A('')
A('### Red-team on the 2 CONFIRMED rules')
A('')
A(f"- `n_tickets>=3 & model_p>=0.95`: discovery **80/81 = 98.8%** at 96.0c (edge +2.7pp; Wilson lower 0.933; fold 1 5/5, fold 2 **3/4 = 75%**, fold 3 72/72; 40 games, 7 dates, 20 tickets; top date Dec 23 = 33%%, top game 6%%; drop-top-date 54 legs 98.1%%; drop-top-game 76 legs 98.7%%; p_edge_date=0.051, p_edge_binom=0.165, p_edge_cons=0.165). Holdout **11/11 = 100%** at 96.3c (edge +3.7pp; Wilson lower 0.741; 2 dates, 6 games, **3 tickets**; top ticket = 9/11 = 81.8%%; p_edge_date=0.024 but p_edge_binom=0.658, q_bh_holdout=1.0). Combined 91/92 = 98.9%%, price 96.1c, edge +2.84pp, exact p=0.120.")
A(f"- One discovery miss: 2026-12-12 MINPHX `KXNBAAST-26DEC12MINPHX-MINADOSUNMU13-8`, side=no, price 0.92, model_p=0.961, n_tickets=3, hit=0.")
A(f"- Holdout legs: 9 of 11 are from one Dec 28 cross-category ticket `KXMVECROSSCATEGORY-S202657N55OC5NTYGON3F-D3ZOS3ZG6` (reused protected prop rebounds/assists); the other 2 are Dec 29 single legs. Ticket-level correlation makes the effective sample much smaller than n=11.")
A(f"- **80–95c slice (Blaine priority):** 22 discovery legs below 0.95 (21/22 = 95.5%%; prices 0.81–0.94) and 4 holdout legs below 0.95 (4/4 = 100%%; 0.93–0.94). Directionally interesting for the 80–95%% band, but the same caveats apply and `n_tickets` is not a clearly deployable pregame feature.")
A('- **Provenance caveat:** `n_tickets` is the number of tickets in the source extract that contain the leg. It is not self-evidently known at placement time and may embed later tickets / same-slate ticket construction. Treat it as an exposure/reuse flag, not a certified pregame situational filter, unless computed from currently open tickets at entry.')
A('')
A('## Red-team of prior GB200-002 candidates (20 discovery-selected)')
A('')
A('| Sport | Rule | Disc n | Disc hit | Disc price | Folds (n/hit) | Top date share | Drop-top-date edge | Hold n | Hold hit | Hold price | Verdict |')
A('|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|')
_seen_prior = set()
for x in rt['prior_candidates_and_refs']:
    if not x['is_candidate']:
        continue
    if x['rule'] in _seen_prior:
        continue
    _seen_prior.add(x['rule'])
    d_ = x['disc']; h_ = x['hold']; c = x['fold_stability']
    fs = '; '.join(f"F{k} {v[0]}/{f3(v[1], 2) if v[1] is not None else '—'}" for k, v in c['folds'].items())
    A(f"| NBA | `{x['rule']}` | {d_['n']} | {f3(d_['hit'])} | {f3(d_['price'])} | {fs} | {c['top_date_share']:.0%} | {f3(c['drop_top_date_edge'])} | {h_['n']} | {f3(h_['hit'])} | {f3(h_['price'])} | {x['verdict']} |")
A('')
A('Key red-team findings on prior candidates:')
A(f"- **0.98 tick / band:** `price_band[0.98,0.99)` = 89/89 discovery (11 dates, 45 games, 24 tickets; top date Dec 23 = 53%% but drop-top-date = 42/42, drop-top-game = 83/83; folds 17/17, 2/2, 70/70), holdout 9/9 (2 dates, 6 games, 4 tickets; top ticket 6/9). Combined 98/98 at 98.0c, exact p=0.138, Wilson lower 0.963. High-price holdout 0.98 legs are 7 props + 1 alt_spread + 1 team_total. Verdict stays INCONCLUSIVE (holdout n=9 < 10; no BH significance).")
A(f"- **0.99 tick:** discovery 64/67 = 95.5%% at 99c (fold 1 6/9, fold 3 60/60); holdout 5/6 = 83.3%%; combined 69/73 = 94.5%%; misses are 3 disc prop_ast and 1 holdout prop_ast (all side=yes). Price 99c overstates; NOT CONFIRMED.")
A(f"- **`model_p>=0.98`:** 38/38 discovery at 97.3c (10 dates, 23 games, 18 tickets; Dec 23 = 63%%; folds 5/5, 1/1, 32/32), holdout 5/5 at 98.2c (1 date, 3 games, 1 ticket). p_edge_binom=0.348 disc, 0.913 hold; INCONCLUSIVE (hit 100%% but price already 97–98c, tiny/clustered holdout).")
A(f"- **`cal_p>=0.97`:** 113/114 discovery (99.1%%) at 98.0c, but **only 2 discovery dates (96.5%% on Dec 23) and 0 holdout rows** (Dec 28 cal_p missing; Dec 29 cal_p present but all <0.97). Not replicated across folds (folds 1/2 have 0 rows); INCONCLUSIVE.")
A(f"- **`prot=True & price>=0.97`:** discovery 81/81 but fold 1 n=2, fold 2 n=0, fold 3 n=79; holdout 14/16 = 87.5%%. NOT CONFIRMED (time-concentrated).")
A(f"- **`price>=0.97`:** discovery 246/255 = 96.5%% vs 97.9c; holdout 22/24 = 91.7%% vs 97.9c; NOT CONFIRMED. Dropping Dec 23 changes discovery to 130/137 = 94.9%%.")
A(f"- **`price>=0.95 & base_l5_min>=28` (prior candidate):** discovery 320/329 = 97.3%% at 96.5c; holdout 23/26 = 88.5%% at 96.7c → NOT CONFIRMED. Prior 95–97c situational candidates fell in the holdout (88–95%%).")
A('')
A('## New reference rules (frozen, not candidates)')
A('')
A('| Sport | Rule | Disc n | Disc hit | Disc price | Hold n | Hold hit | Hold price | Verdict |')
A('|---|---|---:|---:|---:|---:|---:|---:|---|')
for r in refs:
    d_ = r['disc']; h_ = r['hold']
    A(f"| NBA | `{r['rule']}` | {d_['n']} | {f3(d_['hit'])} | {f3(d_['price'])} | {h_['n']} | {f3(h_['hit'])} | {f3(h_['price'])} | {r['verdict']} |")
A('')
A('The OR-composite reference `price>=0.97 & (model_p>=0.98 | cal_p>=0.97)` is 115/116 = 99.1%% discovery at 98.2c but only 4/4 holdout (1 date, 1 ticket) → INCONCLUSIVE; the composite is dominated by `cal_p` coverage on 2 discovery dates.')
A('')
A('## Price-tick calibration (NBA, discovery vs holdout)')
A('')
A('| Split | Cell | n | Hits | Hit | Price | Edge | Wilson lower |')
A('|---|---|---:|---:|---:|---:|---:|---:|')
for x in rt['price_calibration']:
    if x['cell'].startswith('price==0.9') or x['cell'] in ('price>=0.95', 'price>=0.97', 'price>=0.98', 'price>=0.99'):
        A(f"| {x['split']} | `{x['cell']}` | {x['n']} | {x['hits']} | {f3(x['hit'])} | {f3(x['price'])} | {f3(x['edge'])} | {f3(x['wilson_lo'])} |")
A('')
A('`model_p` calibration within price>=0.90 (discovery: %d rows with model_p, %d with cal_p; holdout: %d model_p, %d cal_p) shows model_p is roughly calibrated at the top, not a hidden 99%% oracle: see `refill2_redteam.json` `model_calibration`.' % (
    sum(x['model_notna'] for x in rt['model_coverage']['discovery']),
    sum(x['cal_notna'] for x in rt['model_coverage']['discovery']),
    sum(x['model_notna'] for x in rt['model_coverage']['holdout']),
    sum(x['cal_notna'] for x in rt['model_coverage']['holdout'])))
A('')
A('## Near-lock legs per slate (NBA)')
A('')
A('Counts are distinct NBA legs in `real_distinct_legs.parquet` per ET slate date (`placed_date` as stored). `model_confirmed` = `price>=0.97 & (model_p>=0.98 | cal_p>=0.97)`. `new_rule` = `n_tickets>=3 & model_p>=0.95`.')
A('')
A('| Slate date | Split | Legs | Games | Tickets | >=0.95 | >=0.97 | =0.98 | >=0.99 | model_p>=.98 | cal_p>=.97 | model_confirmed | new_rule n/hit |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
for _, row in per_slate.iterrows():
    A(f"| {row['slate_date']} | {row['split']} | {int(row['n_legs'])} | {int(row['n_games'])} | {int(row['n_tickets'])} | {int(row['price_ge_95'])} | {int(row['price_ge_97'])} | {int(row['price_eq_98'])} | {int(row['price_ge_99'])} | {int(row['model_p_ge_98'])} | {int(row['cal_p_ge_97'])} | {int(row['model_confirmed'])} | {int(row['new_rule_n'])}/{int(row['new_rule_hits'])} |")
A('')
dps = per_slate[per_slate.split == 'discovery']
hps = per_slate[per_slate.split == 'holdout']
A('- Discovery per slate: mean legs %.1f; `>=0.97` mean %.2f, median %.1f, sum %d on %d/38 slates; `=0.98` mean %.2f; `>=0.99` mean %.2f; `model_p>=0.98` mean %.2f; `cal_p>=0.97` mean %.2f on 2 slates.' % (
    dps.n_legs.mean(), dps.price_ge_97.mean(), dps.price_ge_97.median(), int(dps.price_ge_97.sum()),
    int((dps.price_ge_97 > 0).sum()), dps.price_eq_98.mean(), dps.price_ge_99.mean(),
    dps.model_p_ge_98.mean(), dps.cal_p_ge_97.mean()))
A('- Holdout per slate: Dec 28 = %d legs/%d games/%d tickets: %d `>=0.97`, %d `=0.98`, %d `>=0.99`, %d `model_p>=0.98`, %d `cal_p>=0.97`, %d `model_confirmed`; Dec 29 = %d legs/%d games: %d `>=0.97`, %d `=0.98`, rest 0.' % (
    int(hps.iloc[0].n_legs), int(hps.iloc[0].n_games), int(hps.iloc[0].n_tickets), int(hps.iloc[0].price_ge_97),
    int(hps.iloc[0].price_eq_98), int(hps.iloc[0].price_ge_99), int(hps.iloc[0].model_p_ge_98),
    int(hps.iloc[0].cal_p_ge_97), int(hps.iloc[0].model_confirmed),
    int(hps.iloc[1].n_legs), int(hps.iloc[1].n_games), int(hps.iloc[1].price_ge_97), int(hps.iloc[1].price_eq_98)))
A('')
A('## Multiple-testing ledger and variant count')
A('')
A('- **Prior pass 0 grid:** 1,090 unique NBA variants.')
A('- **R2 new variants:** **%s** unique non-empty masks (12,951 evaluated; %s exact masks already in prior grid were skipped; %s have discovery n>=20). Every variant is in `refill2_discovery_ledger.jsonl` with p-values, BH q, fold stats.' % (f"{summary['variant_count_new']:,}", f"{summary['skipped_duplicate_of_prior']:,}", f"{summary['variants_n_ge_20']:,}"))
A('- **Cumulative lane grid:** **%s** variants (1,090 prior + 12,951 new). BH q=0.10 edge>0 passes: **0** new, **0** combined; Bonferroni: **0**; BH q=0.10 hit>0.97: **0**.' % f"{summary['variant_count_new'] + 1090:,}")
A('- **R2 discovery screen:** %s variants passed; top 40 frozen. **Holdout scoring:** 55 frozen rules (40 candidates + 15 references) scored once; holdout BH q=0.10 edge>0 passes: **0** of 55; Bonferroni: 0 of 55.' % f"{summary['candidate_pass_count']:,}")
A('- **Red-team diagnostics:** prior 36 frozen rules re-computed with concentration/LOO/ticket diagnostics; not counted as new filter variants.')
A('- **Files:** `research/freebuff_runs/gb200_002_nba_nearlocks_refill2/` — `refill2_discovery_ledger.jsonl`, `refill2_discovery_summary.json`, `refill2_frozen_manifest.json`, `refill2_eval_holdout.json`, `refill2_redteam.json`, `refill2_per_slate_nearlocks.csv/.json`, scripts `refill2_scan.py`, `refill2_holdout_eval.py`, `refill2_redteam.py`, `make_report.py`. No large prediction dumps created (none kept).')
A('')
A('## Verdict and practical takeaway')
A('')
A('- **CONFIRMED near-lock filter: none that is certified.** Mechanically, `n_tickets>=3 & model_p>=0.95` met the pre-set holdout rule (80/81 discovery, 11/11 holdout), but it fails BH/Bonferroni (0 passes), its holdout 11 legs are 3 tickets (9 from one ticket), discovery fold 2 was 3/4, and `n_tickets` is a reuse attribute not proven available at placement. Treat it as a lead to track, not a bulletproof lock or a certified edge.')
A('- **Does price already reflect 97–99%+?** The 0.98 tick is the best observed near-lock pocket: 98/98 (100%) across discovery + holdout at 98.0c, robust to top-date/top-game removal, but the edge over 98c is only +2pp (p=0.138). 0.97 and 0.99 ticks underperform their price on holdout (88.9% and 83.3%). The market is approximately fair at 98c and too high at 97c/99c.')
A('- **For the 4:30 AM ladder (80%+ legs):** this lane found no deployable certified rule; the adjacent 80–95c slice of the new candidate (21/22 discovery, 4/4 holdout) is small and depends on `n_tickets`. The safest measured statement: current near-lock supply is ~6.7 legs >=0.97 per NBA slate in discovery (2.3 at exact 0.98), with 22 such legs on Dec 28 and 2 on Dec 29; do not label any 97–99c leg a lock without forward confirmation, and prefer the 0.98 tick pocket if forced to rank.')
A('')

text = '\n'.join(L).replace('%%', '%')
REPORT.write_text(text, encoding='utf-8')
print('wrote', REPORT, len(L), 'lines')
