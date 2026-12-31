#!/usr/bin/env python3
"""GB200-002 R3 — build the lane report markdown from compact JSON/CSV outputs."""
import json
import subprocess
from pathlib import Path

import pandas as pd

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/gb200_002_nba_nearlocks_refill3'
REPORT = ROOT / 'research/gb200_zero_miss/lane_reports/00_FBQ-GB200-002-R3_nba_B_nearlo.md'

if REPORT.exists():
    tracked = subprocess.run(['git', '-C', str(ROOT), 'ls-files', '--error-unmatch', str(REPORT)],
                             capture_output=True).returncode == 0
    if tracked:
        raise SystemExit(f'NO-OVERWRITE GUARD: {REPORT} is git-tracked; aborting')

summary = json.load(open(OUT / 'r3_discovery_summary.json'))
man = json.load(open(OUT / 'r3_frozen_manifest.json'))
ev = json.load(open(OUT / 'r3_eval_holdout.json'))
rt = json.load(open(OUT / 'r3_redteam.json'))
ps = pd.read_csv(OUT / 'r3_per_slate_nearlocks.csv')
ticks = json.load(open(OUT / 'r3_tick_calibration.json'))
led = pd.read_json(OUT / 'r3_discovery_ledger.jsonl', lines=True)
fmap = {r['rule']: r for r in led.to_dict('records')}

res = ev['results']
cands = [r for r in res if r['group'] == 'candidate']
new_refs = [r for r in res if r['group'] == 'new_ref']
prior_refs = [r for r in res if r['group'] == 'prior_ref']


def f3(x):
    return '—' if x is None else f'{x:.3f}'


def fold_str(rule):
    rec = fmap.get(rule)
    if rec is None:
        return '—'
    parts = []
    for f in (1, 2, 3):
        n = int(rec.get(f'fold{f}_n') or 0)
        h = rec.get(f'fold{f}_hit')
        if n:
            parts.append(f'F{f} {int(round(h * n))}/{n}')
        else:
            parts.append(f'F{f} 0')
    return '; '.join(parts) + f" ({int(rec.get('folds_tested') or 0)} folds>=5)"


def cand_row(r):
    d_ = r['disc']; h_ = r['hold']
    return (f"| NBA | `{r['rule']}` | {d_['n']} | {f3(d_['hit'])} | {f3(d_['price'])} | "
            f"{fold_str(r['rule'])} | {h_['n']} | {f3(h_['hit'])} | {f3(h_['price'])} | "
            f"{r['verdict']} |")


def ref_row(r):
    d_ = r['disc']; h_ = r['hold']
    return (f"| NBA | {r['group']} | `{r['rule']}` | {d_['n']} | {f3(d_['hit'])} | {f3(d_['price'])} | "
            f"{h_['n']} | {f3(h_['hit'])} | {f3(h_['price'])} | {r['verdict']} |")


verdict_counts = pd.Series([r['verdict'] for r in cands]).value_counts().to_dict()
all_verdict = pd.Series([r['verdict'] for r in res]).value_counts().to_dict()
disc_slates = ps[ps['split'] == 'discovery']
hold_slates = ps[ps['split'] == 'holdout']

fc = rt['focal_rules']
prov = rt['n_tickets_provenance']
fsn = rt['fs_multiseason_descriptive']
kal = rt['kalshi_85_95_descriptive']
t1 = rt['t1_nba_sweep_crosscheck']

L = []
A = L.append

A('# 00_FBQ-GB200-002-R3 — GB-200 zero-miss NBA B_nearlocks (refill pass 3): near-locks 97–99%+')
A('')
A('**Lane:** B_nearlocks (NBA only, never pooled) · **Pass:** refill pass 3 · **Date:** 2026-12-30 (PT) · '
  '**Research only — no bets, no orders, no DB writes, no git push.**')
A('')
A('## Summary')
A('')
A(f"- **Scope and data.** NBA distinct real Kalshi ticket legs only (`real_distinct_legs.parquet`, `sport == \"nba\"`): "
  f"**{summary['discovery_n']:,} discovery legs** (placed 2026-10-21..2026-12-27; {summary['discovery_dates']} slates, "
  f"{summary['discovery_games']} games) and **{summary['holdout_n_no_outcomes']} untouched holdout legs** "
  f"(2026-12-28: 168 legs / 4 games; 2026-12-29: 139 legs / 6 games). Holdout outcomes were not used to pick, tune or "
  f"filter anything; the R3 candidates and references were frozen in `r3_frozen_manifest.json` before the single holdout scoring pass.")
A(f"- **Variant count.** Prior lane grid = **14,041** variants (R1 1,090 + R2 12,951). R3 adds **{summary['variant_count_new']:,} "
  f"NEW unique NBA leg-filter variants** with masks checked by MD5 against all 14,041 prior masks "
  f"({summary['skipped_duplicate_of_prior']:,} duplicate-of-prior masks skipped; {summary['skipped_internal_dup']:,} internal duplicates skipped; "
  f"{summary['variants_n_ge_20']:,} have discovery n>=20). **Cumulative B-lane grid = 24,802 variants.**")
A(f"- **Multiplicity result (new variants).** **0 of {summary['variant_count_new']:,}** pass BH q=0.10 for edge > price, "
  f"**0** pass Bonferroni (0.10/m), **0** pass BH q=0.10 for hit > 0.97, and **0 of 24,802** pass BH in the combined R1+R2+R3 lane grid. "
  f"No new filter has a multiplicity-certified edge over price.")
A(f"- **New frozen candidates (40 discovery-selected).** Holdout verdicts: **CONFIRMED={verdict_counts.get('CONFIRMED', 0)}, "
  f"NOT CONFIRMED={verdict_counts.get('NOT CONFIRMED', 0)}, INCONCLUSIVE={verdict_counts.get('INCONCLUSIVE', 0)}**. "
  f"Across all {ev['frozen_rule_count']} frozen rules (40 candidates + 19 new refs + 12 prior refs), holdout BH q=0.10 passes: **0**, "
  f"Bonferroni passes: **0**.")
A(f"- **Strongest new discovery signals did not survive.** "
  f"`confirm_score>=3 & l10_minus_season>=1` went 140/140 (100%) discovery at 97.4c but only 5/5 holdout at 98.2c "
  f"(2 tickets, 1 top ticket = 80%; exact p=0.913) → INCONCLUSIVE. "
  f"`ticket_is_max_price & price_band[0.95,0.97)` went 81/81 discovery at 95.5c (+4.5pp, p_cons=0.024, 15 dates, 43 tickets) "
  f"but only 2/2 holdout (1 date, 2 tickets) → INCONCLUSIVE. "
  f"`price>=0.975 & game_hi_other>=3 & live=False` went 123/123 discovery at 98.4c but 11/12 (91.7%) holdout at 98.5c "
  f"(all 12 legs from 1 ticket) → NOT CONFIRMED. "
  f"`price>=0.97 & price_below_game_max & base_l5_min>=28` went 67/67 discovery but 4/5 (80%) holdout → NOT CONFIRMED.")
ref_by_rule = {r['rule']: r for r in res}
_t3 = ref_by_rule['ticket_size>=3']['disc']; _gh = ref_by_rule['game_hi_other>=1']['disc']; _th = ref_by_rule['ticket_other_highprice>=1']['disc']
A(f"- **New context/model features are not near-lock edges at the market level.** Whole-universe ticket context atoms have no edge: "
  f"`ticket_size>=3` discovery {_t3['n']:,} legs hit {_t3['hit']:.3f} vs price {_t3['price']:.3f} (edge {_t3['edge']*100:+.2f}pp); "
  f"`game_hi_other>=1` {_gh['n']:,} legs hit {_gh['hit']:.3f} vs {_gh['price']:.3f} (edge {_gh['edge']*100:+.2f}pp); "
  f"`ticket_other_highprice>=1` {_th['n']:,} legs hit {_th['hit']:.3f} vs {_th['price']:.3f} (edge {_th['edge']*100:+.2f}pp). "
  f"Inside the price>=0.97 slice they give no multiplicity-certified edge and underperform on holdout "
  f"(`price>=0.97 & ticket_size>=3`: 24 holdout legs 91.7% at 97.9c; `price>=0.97 & game_hi_other>=1`: 24 legs 91.7%).")
A(f"- **Prior candidates unchanged.** `price==0.98` / `price_band[0.98,0.99)` stays **89/89 discovery + 9/9 holdout = 98/98 (100%) at 98.0c** "
  f"(holdout 9 legs from 4 tickets, top ticket 66.7%; exact p=0.138 combined) → **INCONCLUSIVE**. "
  f"`price==0.99` 67/64 discovery (95.5%) → 6/5 holdout (83.3%, all 6 from 1 ticket) → **NOT CONFIRMED**. "
  f"`price>=0.97` 255/246 (96.5%) → 24/22 (91.7%) at 97.9c → **NOT CONFIRMED**. "
  f"`model_p>=0.98` 38/38 → 5/5 (1 ticket) → **INCONCLUSIVE**. `cal_p>=0.97` 114/113 discovery, 0 holdout → **INCONCLUSIVE**. "
  f"`prot=True & price>=0.97` 81/81 discovery → 14/16 (87.5%) holdout → **NOT CONFIRMED**.")
A(f"- **Mechanical CONFIRMED only (accuracy observation, not an edge).** New reference `price==0.96` scored 11/11 holdout at 96.0c "
  f"(6 games, 2 tickets, top ticket 63.6%; exact p=0.638, holdout BH q=1.0); its discovery hit is 116/121 = 95.9% at 96.0c "
  f"(edge −0.13pp, p=0.645), so it fails the discovery hit>=0.97 screen and is not a candidate. "
  f"Prior `n_tickets>=3 & model_p>=0.95` re-scores 11/11 holdout (3 tickets; exact p=0.658) but its discovery edge p=0.165 and "
  f"it fails BH; it is again mechanical-CONFIRMED only.")
A(f"- **Red-team of `n_tickets` (new, decisive).** Using `real_legs_preholdout.jsonl`, **0 of 81** legs in the "
  f"`n_tickets>=3 & model_p>=0.95` rule have 3+ tickets containing that leg at or before its own placement time "
  f"(1 has 2, 37 have 1, 43 have 0 matched pre-holdout rows). Its `n_tickets>=3` is a future-ticket reuse artifact, "
  f"not a pregame-available feature; treat the rule as non-deployable.")
A(f"- **Multi-season NBA base-rate red-team (descriptive only, zero-vig).** In `fs_parlay_legs.parquet` NBA "
  f"(3 seasons, 2023-24..2025-26; 99.99% of ask>=0.97 rows are `translated_main_fair`, fair==ask — **no ROI/EDGE claim**), "
  f"hit by fair-ask band: 0.95 → 94.0% (n=18,564), 0.96 → 94.7% (20,890), 0.97 → 95.9% (23,655), 0.98 → 96.7% (34,297), "
  f"0.99 → 97.9% (26,528). By season for ask>=0.97: 96.4%, 97.1%, 97.0% hit vs 98.5c. No tick is 100% at scale; "
  f"the 0.98 pocket's 98/98 is consistent with a small-sample fluctuation around ~96–97%.")
A(f"- **Does price already reflect near-locks?** Mostly yes, and for 97c/99c it overstates. Real tick table (discovery -> holdout): "
  f"0.95 97.5% -> 90.0%, 0.96 95.9% -> 100.0% (n=11), 0.97 93.8% -> 88.9%, 0.98 100% -> 100% (n=9), 0.99 95.5% -> 83.3%. "
  f"The Kalshi NBA 85–95c quote universe (13,615 quotes, 55 dates, no holdout) shows ask 0.94 -> 92.5% hit and ask 0.95 -> 92.9% hit "
  f"(mid 93.9c), i.e. the market overstates the top of the 80–95% band; A_band R2 already showed most of that is bid-ask spread cost.")
A(f"- **Near-lock supply per slate (NBA).** Discovery averages **6.71 legs >=0.97 per slate** (255 legs / 38 slates; 21/38 slates have >=1), "
  f"**2.34 legs at exact 0.98** (89 legs), **1.82 >=0.99** (69 legs); `model_p>=0.98` averages 1.00/slate on 10 slates; "
  f"`confirm_score>=3` averages 5.37/slate on 12 slates; `ticket_is_max_price & [0.95,0.97)` averages 2.13/slate on 15 slates. "
  f"Holdout: Dec 28 has 22 legs >=0.97 (7 at 0.98, 6 >=0.99, 5 model_p>=0.98, 4 confirm_score>=3); "
  f"Dec 29 has 2 legs >=0.97 (both 0.98, 1 confirm_score>=3).")
A('')
A('## Data and method')
A('')
A('- **Sport:** `sport == "nba"` only. No cross-sport pooling.')
A('- **Holdout:** placed on/after 2026-12-28 (`is_holdout == 1`). Used once on the frozen R3 manifest (40 candidates + 19 new refs + 12 prior refs). '
  'Disclosure: this is the 3rd B-lane look at the same Dec 28–29 holdout (R1, R2, R3); candidates were frozen before this pass\'s single scoring.')
A('- **Time folds:** same chronological 3-fold split as prior passes (Fold 1 = 23 slates / 1,685 legs; Fold 2 = 9 slates / 1,639 legs; '
  'Fold 3 = 6 slates / 2,151 legs).')
A('- **New R3 variant families (none identical to prior B-lane grids):** '
  '(1) **ticket-context atoms** (`ticket_size` single/pairs, other-leg high-price count, ticket is max/min-price leg, ticket all-high, '
  'ticket yes-share, ticket has same market other side, ticket game-count / mtype2-count, other-leg max/min price, ticket size>=2/3/5/10); '
  '(2) **game/player/team context atoms** (`game_hi_other`, `game_props_hi_other`, `leg_is_game_max_price`, `price_below_game_max`, '
  '`same_player_legs`, `same_player_hi_other`, `same_team_hi_other`); '
  '(3) **model/calibration structure atoms** (fine model_p bands 0.90/0.95/0.97/0.98/0.99, cal_p bands 0.85/0.90/0.95/0.97/0.98/0.99, '
  'both-model sign agreement, model-vs-cal gap bands, composite `confirm_score>=2/3/4`, price-model confirmation pairs); '
  '(4) **new price boundaries** (0.95, 0.96, >=0.955, >=0.965); '
  '(5) **refined role/rest atoms** (l5/l10/season minute trends, l10>=28, l5>=26/34, base_n<15/>=20, start<0.5/>=0.95, rest>=4/==4, '
  'b2b×opp_b2b combos, spread<2/>=12, prop_stock); '
  '(6) all new-atom × any old/new atom pairs; '
  '(7) 8 price-focus × new context/model atom × 18 old situational atoms triples; '
  '(8) 10 curated OR composites. Every non-empty new mask is logged; MD5 dedup against the 14,041 prior R1+R2 masks.')
A('- **Statistics:** Wilson 95% interval; cluster-robust one-sided t test on edge for game, slate date and ticket; exact binomial edge test vs mean price; '
  'conservative p = max(game-cluster, date-cluster, binomial); BH q=0.10 and Bonferroni 0.10/m; hit>0.97 binomial family with its own BH q=0.10. '
  'Holdout BH q=0.10 computed over the frozen rules.')
A('- **Pre-holdout candidate screen (fixed before scoring):** discovery n>=20, hit>=0.97, Wilson lower>=0.93, >=2 folds with n>=5, min fold hit>=0.93, '
  'edge>0 in >=2 folds. 223 variants passed; top 40 frozen.')
A('- **Holdout verdict rule (fixed):** CONFIRMED needs holdout n>=10, hit>=0.97 and edge>=-0.01; NOT CONFIRMED if n>=10 with hit<0.97 or edge<-0.01, '
  'or n=5–9 with hit<0.90/edge<-0.02; otherwise INCONCLUSIVE. Verdicts are mechanical; multiplicity and red-team caveats are reported separately.')
A('- **Guardrails:** no synthetic-ask (`translated_main_fair`) ROI/EDGE claim (fs rows are descriptive only); no maker/ROI claims; '
  'no SQLite/DB files opened; no live process or port touched; no secrets printed; no git commit/push.')
A('')
A('## New candidate filters (NBA, frozen pre-holdout)')
A('')
A('All 40 frozen candidates, sorted by verdict then discovery n. Columns: sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict.')
A('')
A('| Sport | Rule | Disc n | Disc hit | Disc price | Fold stability | Hold n | Hold hit | Hold price | Verdict |')
A('|---|---|---:|---:|---:|---|---:|---:|---:|---|')
for r in sorted(cands, key=lambda x: (x['verdict'] != 'CONFIRMED', -x['disc']['n'])):
    A(cand_row(r))
A('')
A(f"Candidate verdicts: CONFIRMED={verdict_counts.get('CONFIRMED', 0)}, NOT CONFIRMED={verdict_counts.get('NOT CONFIRMED', 0)}, "
  f"INCONCLUSIVE={verdict_counts.get('INCONCLUSIVE', 0)}. **No R3 candidate is CONFIRMED.**")
A('')
A('## Reference rules (frozen; new + prior continuity)')
A('')
A('| Sport | Group | Rule | Disc n | Disc hit | Disc price | Hold n | Hold hit | Hold price | Verdict |')
A('|---|---|---|---:|---:|---:|---:|---:|---:|---|')
for r in new_refs + prior_refs:
    A(ref_row(r))
A('')
_ref_counts = {k: int(v) for k, v in pd.Series([r['verdict'] for r in new_refs + prior_refs]).value_counts().items()}
A(f"Reference verdicts: {_ref_counts}. "
  f"`price==0.96` is mechanical CONFIRMED (11/11 holdout, 2 tickets) but discovery 95.9% < 97% and edge -0.13pp; accuracy-only, not an edge. "
  f"`n_tickets>=3 & model_p>=0.95` is again mechanical CONFIRMED (see red-team: not point-in-time available).")
A('')
A('## Red-team diagnostics (new checks this pass)')
A('')
A('### 1. Point-in-time `n_tickets` provenance (decisive)')
A('')
A(f"- `real_legs_preholdout.jsonl` (pre-holdout only, no holdout rows) matches {prov['matched_rows']:,} of {prov['matched_rows'] + prov['unmatched_rows']:,} "
  f"NBA discovery rows by ticker+side; `n_tickets` equals total combos in {prov['n_tickets_matches_total_share']:.1%} of matched rows "
  f"(mean n_tickets {prov['mean_n_tickets_matched']}, mean total combos {prov['mean_total_combos_matched']}, mean point-in-time combos {prov['mean_point_in_time_combos_matched']}).")
r = prov['rule_n_tickets3_model95']
A(f"- Rule `n_tickets>=3 & model_p>=0.95` (n={r['n']} discovery, hit {r['hit_all']:.3f}): **{r['n_total_ge3']}** have 3+ total combos, "
  f"but **{r['n_point_in_time_ge3']}** have 3+ combos at or before placement time ({r['n_point_in_time_eq2']} has 2, {r['n_point_in_time_eq1']} has 1). "
  f"Re-evaluated with point-in-time count>=3, the rule has **0 discovery legs**. "
  f"This confirms `n_tickets` is a future-ticket reuse artifact, not deployable at entry.")
A('')
A('### 2. Multi-season NBA 97–99c descriptive base rates (zero-vig, NO ROI/EDGE claim)')
A('')
A(f"**Guardrail:** {fsn['disclaimer']}")
A('')
A('| Ask/fair band | n | Hit | Ask | Hit − Ask | Seasons |')
A('|---|---:|---:|---:|---:|---:|')
for r in fsn['band_rows']:
    A(f"| {r['band']} | {r['n']:,} | {r['hit']:.4f} | {r['ask']:.4f} | {r['edge']:+.4f} | {r['seasons']} |")
A('')
A('Season rows for ask>=0.97: ' + '; '.join(
    f"{r['season']} n={r['n']:,} hit={r['hit']:.4f} ask={r['ask']:.4f} edge={r['edge']:+.4f}" for r in fsn['season_rows']) + '. '
  'By source: ' + '; '.join(f"{r['price_source']} n={r['n']:,} hit={r['hit']:.4f}" for r in fsn['by_source']) + '.')
A('')
A('### 3. Kalshi NBA 85–95c quote universe (descriptive, no new filter variants)')
A('')
A(f"{kal['note']} (n={kal['n']:,}, dates={kal['dates']}, max ask={kal['max_ask']:.2f})")
A('')
A('| Ask | n | Hit | Mean bid | Mean mid | Hit − Ask | Hit − Mid |')
A('|---:|---:|---:|---:|---:|---:|---:|')
for r in kal['ticks']:
    A(f"| {r['ask']:.2f} | {r['n']} | {r['hit']:.4f} | {r['bid']:.4f} | {r['mid']:.4f} | {r['edge_vs_ask']:+.4f} | {r['edge_vs_mid']:+.4f} |")
A('')
A('### 4. Cluster concentration / ICC for focal rules')
A('')
A('Effective-sample ICC on hit is ~0 for the all-hit 0.98 pocket (no within-slice misses to estimate correlation), so cluster concentration '
  'below is the useful diagnostic (top-group share, leave-one-group-out).')
A('')
A('| Rule | Split | n | Hit | Price | Games | Dates | Tickets | Top ticket share | Top date share | LOO-ticket edge range |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|')
for rule in ['price==0.98', 'price==0.99', 'price>=0.97', 'price==0.96', 'price==0.95',
             'n_tickets>=3 & model_p>=0.95', 'confirm_score>=3 & l10_minus_season>=1',
             'ticket_is_max_price & price_band[0.95,0.97)',
             'price>=0.975 & game_hi_other>=3 & live=False',
             'price>=0.97 & price_below_game_max & base_l5_min>=28']:
    v = fc[rule]
    for split, st, conc in (('disc', v['disc'], v['disc_conc']), ('hold', v['hold'], v['hold_conc'])):
        if st['n'] == 0:
            continue
        sh_t = conc['ticket'].get('top_share')
        sh_d = conc['date'].get('top_share')
        loto = ('—' if 'hold_loto_edge_min' not in v or split != 'hold' or v['hold_loto_edge_min'] is None
                else f"[{v['hold_loto_edge_min']:+.4f}, {v['hold_loto_edge_max']:+.4f}]")
        A(f"| `{rule}` | {split} | {st['n']} | {f3(st['hit'])} | {f3(st['price'])} | {st['n_games']} | {st['n_dates']} | "
          f"{st['n_tickets']} | {('—' if sh_t is None else f'{sh_t:.1%}')} | {('—' if sh_d is None else f'{sh_d:.1%}')} | {loto} |")
A('')
A('### 5. T1 NBA sweep ledger cross-check (`outputs/`)')
A('')
A(f"Scanned {t1.get('ledger_files', 0)} `ledger_T1_NBA_w*.csv` files ({t1.get('cells', 0):,} cells): "
  + '; '.join(f"{k}: cells={v['cells']:,}, disc_pass={v['disc_pass']:,}, candidates={v['candidates']:,}"
              for k, v in t1.get('by_src', {}).items()) + '.')
A('')
A(t1.get('note', ''))
A('')
A('### 6. Frozen candidate-pool independence')
A('')
cp = rt['candidate_pool_independence']
A(f"- {cp['rules_considered']} candidate/ref rule strings produce only **{cp['distinct_holdout_row_sets']} distinct holdout row sets**; "
  f"the largest shared groups are nested subsets of the same 0.98/0.96 holdout legs: "
  + '; '.join(f"{g['n_rules']} rules share one mask (e.g. `{g['example']}`)" for g in cp['largest_shared_holdout_groups'][:5]) + '. '
  'The 40 candidates are therefore not 40 independent findings.')
A('')
A('## Price-tick calibration (NBA real distinct legs, descriptive)')
A('')
A('| Split | Tick | n | Hits | Hit | Price | Edge |')
A('|---|---|---:|---:|---:|---:|---:|')
for r in ticks:
    A(f"| {r['split']} | `{r['tick']}` | {r['n']} | {r['hits']} | {r['hit']:.3f} | {r['price']:.3f} | {r['edge']:+.3f} |")
A('')
A('## Near-lock legs per slate (NBA)')
A('')
A('Counts are distinct NBA legs in `real_distinct_legs.parquet` per ET slate date (`placed_date` as stored). '
  '`model_confirmed` = `price>=0.97 & (model_p>=0.98 | cal_p>=0.97)`. `confirm3` = confirm_score>=3. '
  '`tmax_95_97` = ticket_is_max_price & price in [0.95,0.97). `ntix3_m95` = n_tickets>=3 & model_p>=0.95 (not point-in-time deployable).')
A('')
A('| Slate date | Split | Legs | Games | Tickets | >=0.95 | >=0.97 | =0.98 | >=0.99 | model_p>=.98 | cal_p>=.97 | model_confirmed | confirm3 n/hit | tmax_95_97 n/hit | ntix3_m95 n/hit | >=.97 props | >=.97 game lines |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
for _, row in ps.iterrows():
    A(f"| {row['slate_date']} | {row['split']} | {int(row['n_legs'])} | {int(row['n_games'])} | {int(row['n_tickets'])} | "
      f"{int(row['price_ge_95'])} | {int(row['price_ge_97'])} | {int(row['price_eq_98'])} | {int(row['price_ge_99'])} | "
      f"{int(row['model_p_ge_98'])} | {int(row['cal_p_ge_97'])} | {int(row['model_confirmed'])} | "
      f"{int(row['confirm_score_ge3'])}/{int(row['confirm_score_ge3_hits'])} | "
      f"{int(row['ticket_max_95_97'])}/{int(row['ticket_max_95_97_hits'])} | "
      f"{int(row['ntix3_model95'])}/{int(row['ntix3_model95_hits'])} | "
      f"{int(row['price_ge_97_props'])} | {int(row['price_ge_97_game_lines'])} |")
A('')
A(f"Discovery per slate (38 slates): mean legs {disc_slates['n_legs'].mean():.1f}; `>=0.97` mean {disc_slates['price_ge_97'].mean():.2f} "
  f"(sum {int(disc_slates['price_ge_97'].sum())} on {int((disc_slates['price_ge_97'] >= 1).sum())}/38 slates); "
  f"`=0.98` sum {int(disc_slates['price_eq_98'].sum())} (mean {disc_slates['price_eq_98'].mean():.2f}); "
  f"`>=0.99` sum {int(disc_slates['price_ge_99'].sum())} (mean {disc_slates['price_ge_99'].mean():.2f}); "
  f"`model_p>=0.98` sum {int(disc_slates['model_p_ge_98'].sum())} (mean {disc_slates['model_p_ge_98'].mean():.2f}); "
  f"`confirm3` sum {int(disc_slates['confirm_score_ge3'].sum())} (mean {disc_slates['confirm_score_ge3'].mean():.2f}); "
  f"`tmax_95_97` sum {int(disc_slates['ticket_max_95_97'].sum())} (mean {disc_slates['ticket_max_95_97'].mean():.2f}).")
A('')
for _, row in hold_slates.iterrows():
    A(f"- Holdout {row['slate_date']}: {int(row['n_legs'])} legs / {int(row['n_games'])} games / {int(row['n_tickets'])} tickets: "
      f"{int(row['price_ge_97'])} `>=0.97`, {int(row['price_eq_98'])} `=0.98`, {int(row['price_ge_99'])} `>=0.99`, "
      f"{int(row['model_p_ge_98'])} `model_p>=0.98`, {int(row['cal_p_ge_97'])} `cal_p>=0.97`, "
      f"{int(row['model_confirmed'])} `model_confirmed`, {int(row['confirm_score_ge3'])} confirm3, "
      f"{int(row['ticket_max_95_97'])} tmax_95_97.")
A('')
A('## Multiple-testing ledger and variant count')
A('')
A(f"- **Prior B-lane grid:** 14,041 unique NBA variants (R1 1,090 + R2 12,951).")
A(f"- **R3 new variants:** **{summary['variant_count_new']:,}** unique non-empty non-prior masks evaluated "
  f"({summary['skipped_duplicate_of_prior']:,} duplicates of prior masks skipped; {summary['skipped_internal_dup']:,} internal dups skipped; "
  f"{summary['variants_n_ge_20']:,} with discovery n>=20). Every variant is in `r3_discovery_ledger.jsonl` with n, hit, price, edge, Wilson, "
  f"game/date/ticket p, exact p, q_bh_edge, Bonferroni flag, q_bh_hit_gt97, combined BH q, fold stats.")
A(f"- **Cumulative B-lane grid:** **24,802** variants. BH q=0.10 edge>0 passes: **0** new, **0** combined; Bonferroni: **0**; "
  f"BH q=0.10 hit>0.97: **0**.")
A(f"- **R3 discovery screen:** {summary['candidate_pass_count']} variants passed; top 40 frozen. "
  f"**Holdout scoring:** {ev['frozen_rule_count']} frozen rules scored once; holdout BH q=0.10 passes: **0**; Bonferroni: **0**.")
A('- **Red-team diagnostics:** 14 focal rules re-computed with new concentration/LOTO/ICC checks; point-in-time n_tickets check; '
  'fs multi-season descriptive rows; Kalshi 85-95 tick table; T1 NBA sweep cross-check. These are diagnostics, not new filter variants.')
A('- **Files:** `research/freebuff_runs/gb200_002_nba_nearlocks_refill3/` — `r3_defs.py`, `r3_scan.py`, `r3_holdout_eval.py`, `r3_redteam.py`, '
  '`make_report.py`, `r3_discovery_ledger.jsonl`, `r3_discovery_summary.json`, `r3_frozen_manifest.json`, `r3_eval_holdout.json`, `r3_redteam.json`, '
  '`r3_per_slate_nearlocks.csv/.json`, `r3_tick_calibration.json`. No raw prediction dumps created or kept.')
A('')
A('## Verdict and practical takeaway')
A('')
A('- **No new CONFIRMED near-lock filter and no certified edge.** 0 of 10,761 new variants (0 of 24,802 cumulative) pass BH q=0.10 or Bonferroni. '
  'All 40 frozen R3 candidates were INCONCLUSIVE (38) or NOT CONFIRMED (2) on the single holdout scoring. '
  'The only mechanical CONFIRMED rows are accuracy observations (`price==0.96` 11/11 at 96.0c, discovery 95.9%; and prior '
  '`n_tickets>=3 & model_p>=0.95`), neither an edge and the latter not point-in-time deployable.')
A('- **What the data supports for the 4:30 AM ladder (80%+ legs).** The market is approximately fair to slightly overpriced at the top: '
  'in the real Kalshi legs, 0.98 was 98/98 (p=0.138 vs 98c, holdout 9 legs < 10 threshold) and 0.97/0.99 overstate. '
  'Across 3 extra NBA seasons of zero-vig descriptive rows, the 0.98 band hits ~96.7% and the 0.99 band ~97.9% — not locks. '
  'In the 85–95c quote universe (55 dates), 0.94–0.95 asks hit ~92.5–92.9%, below ask. '
  'The best observed near-lock pocket remains exact 0.98 (98/98 across discovery+holdout, +2.0pp, not significant), and the new '
  '`ticket_is_max_price & [0.95,0.97)` pocket (81/81 discovery, only 2/2 holdout, +4.5pp discovery) is a lead, not a confirmed rule.')
A('- **Per-leg accuracy in the 80–95% band (Blaine priority):** this pass found no new confirmed 80–95% edge; R3 new context/model rules '
  'concentrated at price>=0.97. Prior A_band/G/F lane reports already found no confirmed 80–95 edge (band approx fair; holders at 0.94–0.95 hit ~92.5–92.9%). '
  'Use price plus caution flags, not new filters, for that band.')
A('- **For deployment:** do not label any 97–99c leg a lock. If forced to rank near-locks, prefer exact 0.98 and legs that are the '
  'highest-priced leg in their ticket inside 0.95–0.97, but treat both as unconfirmed leads; reject `n_tickets>=3` rules because '
  '0/81 of their discovery legs had the ticket count at placement time.')
A('')

REPORT = REPORT
REPORT.write_text('\n'.join(L) + '\n', encoding='utf-8')
print('wrote', REPORT, len(L), 'lines')
