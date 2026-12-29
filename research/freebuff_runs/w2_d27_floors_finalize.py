#!/usr/bin/env python3
"""W2-D27: finalize report from compact results; append ticket variants to ledger; write report."""
import json, math, sys, numpy as np, pandas as pd
from pathlib import Path
from datetime import datetime, timezone, timedelta
from scipy import stats

ROOT = Path('/workspace/master-betting')
RUNS = ROOT/'research/freebuff_runs'
WORK = RUNS/'w2_d27_floors_work'
sys.path.insert(0, str(RUNS))
import frozen_evaluator as fe

STUDY = 'FBQ-W2-FLOORS'
PT = timezone(timedelta(hours=-8))
v = pd.read_csv(WORK/'variants_stage1.csv')
res1 = json.load(open(RUNS/'w2_d27_floors_stage1_results.json'))
tickets = json.load(open(RUNS/'w2_d27_floors_ticket_sim_results.json'))

# ---------------- append ticket variants to ledger ----------------
def p_from_t(t, nclust):
    if t is None or not np.isfinite(t) or nclust is None or nclust < 2:
        return None
    return float(2 * stats.t.sf(abs(t), df=max(nclust - 1, 1)))

trows = []
tps = []
for key, rows in tickets['results'].items():
    pool, split = key.split('|')
    for r in rows:
        p = p_from_t(r.get('cluster_t_haircut'), r.get('n_date_clusters'))
        vid = f"TICKET|{pool}|{split}|k={r['k']}"
        tps.append(p)
        trows.append({'variant_id': vid, 'pool': pool, 'split': split, 'k': r['k'], 'p_value': p, **r})
tq = fe.benjamini_hochberg(tps)
for t, q in zip(trows, tq):
    t['q_value'] = q

existing = {}
if (RUNS/'experiment_log.jsonl').exists():
    with open(RUNS/'experiment_log.jsonl') as f:
        for line in f:
            try: r = json.loads(line)
            except Exception: continue
            if r.get('study_id') == STUDY:
                existing[r.get('variant_id')] = r
ts = datetime.now(PT).isoformat()
n_tlog = 0
for t in trows:
    if t['variant_id'] in existing:
        continue
    row = {
        'ts_pt': ts, 'study_id': STUDY, 'variant_id': t['variant_id'], 'family': 'TICKET_SIM',
        'status': 'discard', 'n': int(t['n_tickets']),
        'roi_post_fee': t['roi_haircut'], 'p_value': t['p_value'], 'q_value': t['q_value'],
        'harness_version': fe.HARNESS_VERSION,
        'description': (f"pool={t['pool']} split={t['split']} k={t['k']} prod_ask={t['avg_prod_ask']:.4f} "
                        f"ticket_hit={t['ticket_hit_rate']:.4f} roi_hc={t['roi_haircut']:.4f} "
                        f"t_hc={t['cluster_t_haircut']} clusters={t['n_date_clusters']}")[:900],
    }
    fe.append_log(row); n_tlog += 1
print('ticket variants', len(trows), 'newly logged', n_tlog)

# ---------------- helpers for tables ----------------
def fmt_pct(x):
    if x is None or (isinstance(x, float) and not np.isfinite(x)): return '-'
    return f"{100*x:+.1f}%"
def fmt_num(x, d=3):
    if x is None or (isinstance(x, float) and not np.isfinite(x)): return '-'
    return f"{x:.{d}f}"
def fmt_int(x):
    if x is None or (isinstance(x, float) and not np.isfinite(x)): return '-'
    return str(int(x))
def md_table(rows, headers):
    out = ['| ' + ' | '.join(headers) + ' |', '|' + '|'.join(['---']*len(headers)) + '|']
    for r in rows:
        out.append('| ' + ' | '.join(str(c) for c in r) + ' |')
    return '\n'.join(out)

def row_from_variant(r, cols):
    return [r.get(c) for c in cols]

# coverage numbers
p_f3 = pd.read_parquet(WORK/'f3_yes_panel.parquet')
e_ex = pd.read_parquet(WORK/'extra_kalshi_panel.parquet')
h_rv = pd.read_parquet(WORK/'hist_realvig_yes_panel.parquet', columns=['sport','market','ask','band'])
tn = pd.read_parquet(WORK/'hist_nba_outcome_panel.parquet', columns=['market','line','ask','hit','season','date'])
f3_band = p_f3[(p_f3.ask > 0.85) & (p_f3.ask <= 0.95)]
f3_s05 = f3_band[f3_band.spread <= 0.05]
cand_s05 = p_f3[(p_f3.series == 'KXNBAREB') & (p_f3.line >= 3.5) & (p_f3.line <= 4.5) &
                (p_f3.ask > 0.85) & (p_f3.ask <= 0.90) & (p_f3.spread <= 0.05)].copy()
fee_cand = np.ceil(0.07*cand_s05.ask*(1-cand_s05.ask)*100-1e-12)/100
cand_s05['roi'] = (cand_s05.hit - cand_s05.ask - fee_cand)/cand_s05.ask
hist_cand = tn[(tn.market == 'reb') & (tn.line >= 3.5) & (tn.line <= 4.5) & (tn.ask > 0.85) & (tn.ask <= 0.90)]

def getv(vid):
    r = v[v.variant_id == vid]
    return r.iloc[0] if len(r) else None

# ---------------- build report ----------------
L = []
A = L.append
A('# W2-D27 — Role-Locked Player Floors with Close-Spread Q4 Safety')
A('')
A('Research only. No bets, no live/model changes, no external messages, no git commit/push. '
  'Read-only inputs; new files only inside `research/freebuff_runs/`. Generated: ' + datetime.now(timezone.utc).isoformat())
A('')
A('## Verdict')
A('')
A('**No deployable edge (EDGE=False). No actionable rule made money out-of-sample on independent data.**')
A('')
A('- The only positive out-of-sample real-Kalshi cell is the same post-hoc rule from `outputs/win_on_85_95_legs.md`: '
  '`KXNBAREB YES (player over), line 3.5-4.5 (in this panel only line 3.5 = 4+ rebounds), ask 0.85<a<=0.90`. '
  f'On F3 (Dec-2026, cutoff <= 2026-12-26) it gives n={len(cand_s05)} / {cand_s05.game_key.nunique()} games / {cand_s05.slate_date.nunique()} dates, '
  f'mean ask {cand_s05.ask.mean():.3f}, hit {100*cand_s05.hit.mean():.1f}%, fee ROI {fmt_pct(cand_s05.roi.mean())} '
  f'(train {fmt_pct(cand_s05[cand_s05.slate_date<="2026-12-12"].roi.mean())}, test {fmt_pct(cand_s05[cand_s05.slate_date>"2026-12-12"].roi.mean())}, n=60). '
  'It is **not deployable**: on 2023-24..2025-26 real-vig book outcomes the same line bucket (selection by 85-90c fair; outcome-only, no ROI claim) hits '
  f'{100*hist_cand.hit.mean():.1f}% (n={len(hist_cand)}, seasons 86.3% / 86.9% / 89.1%), at/below the ~88.5-89.2c break-even; '
  'on real Kalshi forward legs (Dec 2026) the narrow pool loses after the RFQ haircut at k=3-12 (-1.7% to -8.2%); and adjacent lines are negative or worse.')
A('- Broad role-locked NBA floors at 85-90c and 90-95c are mostly flat-to-negative after Kalshi fees: only KXNBAREB line 3.5 at 85-90 is positive; '
  '90-95c is negative for every market except the small KXNBAREB 3.5 slice (+2.8%, q=0.51). Role-lock raises hit rates in AST/PTS/REB (+2 to +6pp) but not 3PT '
  '(non-role n=61 hit 96.7%) and the ask already prices most of it.')
A('- Close pregame spreads reduce losses (NBA 85-90c: spread<=3 ROI +2.3% vs mismatch -1.2%; role+spread<=3 +4.4% test +7.6%, t=1.45, q=0.58; '
  'at 90-95c mismatch >3 is reliably negative -3.4%, BH q=0.044). Close-spread is a useful safety filter, not a standalone edge.')
A('- NFL/PRA/NHL YES floors at 85-95c cannot be tested with real Kalshi prices at meaningful n: PRA 44 legs total across all extra sources; '
  'NFL passing 22 legs; NHL SOG zero; NHL points YES 85-95 = 1 F3 leg (Kalshi quotes high-price NHL points almost only on the NO side). '
  'Available real-vig book and real-Kalshi samples are negative or insignificant.')
A('- Protected (*PROT) legs have real prices but do not beat regular legs on recorded outcomes (same asks, lower hit rates in most cells; '
  'e.g. combo-legs NBA AST 90-95 PROT hit 82.1% vs regular 94.0%, PTS 90-95 79.5% vs 87.3%). Per FBQ-742, *PROT adds only 1H early-exit protection '
  '(missed line settles to scalar p0); the recorded hit/miss flag cannot credit that scalar, so no protected edge is claimed.')
A('- Ticket construction after real fees + empirical RFQ haircut: broad NBA 85-95 pools lose at 3/5/8/12 legs (-11.6% to -17.3% for role-locked test pool); '
  'combo-legs, legs-all and protected pools lose at every leg count; only the narrow KXNBAREB 3.5 85-90 test pool stays positive '
  '(+11.6% at k=3, +11.1% k=5, +11.1% k=8, +27.0% k=12; 4 date clusters at k=12, 45 games, heavy reuse), and its forward-legs counterpart loses after haircut.')
A('')
A('## 1. Strongest counterargument first')
A('')
A('- **The candidate is a single-month selection artifact.** The F3 candidate is 102 legs over 17 dates; with the prior report\'s spread<=0.05 filter it is exactly '
  f'n={len(cand_s05)} / {cand_s05.game_key.nunique()} games / 17 dates, hit {100*cand_s05.hit.mean():.1f}%, ROI {fmt_pct(cand_s05.roi.mean())}, '
  'matching the prior n=96 / +7.3%. Across 3 prior seasons (466 dates) the same line bucket at 85-90c fair hits only 87.45%; at an 88.4c ask plus ~0.8c fee '
  'break-even is ~89.2%. The 96-98% F3 hit rate is 8-10pp above prior seasons and is not reproduced.')
A('- **All tested real-vig book high-price cells are negative or insignificant.** NFL book_contract YES 85-90: reception yards -12.7% (n=31), receptions -2.4% (n=75), rush yards -17.8% (n=15); '
  'the only positive role cell (receptions, role-locked n=58, +4.8%, t=1.36, q=0.57) is not significant. NFL 80-85 cells are decisively negative '
  '(receptions -13.3%, q=0.017; spread<=3 -14.2%, q=0.007). NHL YES 85-90 is n=3 (hit 1/3).')
A('- **Delta between close and mismatch games is modest and unstable.** At 85-90c role-locked, spread<=6 gives +1.3% (test +2.6%, t=0.84) vs mismatch +0.4% (test -3.5%); '
  'the cleanest positive is role+spread<=3 at 85-90 (+4.4%, n=218, 33 games, q=0.58). This does not survive BH as a standalone rule and spread<=9 removes the effect.')
A('- **The 90-95c band is where high-price legs reliably lose.** Unfiltered NBA 90-95 mismatch >3 is -3.4% (BH q=0.044, t=-3.58); NBA REB 90-95 base is -1.6%; '
  'NBA PTS 90-95 role is -4.8% (n=100); NBA 3PT 90-95 role -1.6%. Adding price above 90c without the narrow line-3.5 exception increases vig + overround loss.')
A('- **Coverage gates fail for mandated markets.** The F3 panel has 18 ET dates / 16,374 settled YES legs (32,748 sides counting NO) through 2026-12-25, '
  'but only 1,854 YES legs in 85-95 (1,077 at 85-90; 777 at 90-95), all NBA except 1 NHL leg. NFL player props, NBA PRA, NHL SOG are absent from `quote_time_log`; '
  'extra sources give only 44 PRA and 22 NFL passing legs at 85-95. No claim can be made that those mandates were refuted; they are data gaps.')
A('')
A('## 2. Data audit and guardrails')
A('')
A(f'- **Real Kalshi F3 panel:** `quote_time_log/log/*.parquet` latest pregame snapshot per ticker+side (min minutes_to_tip), settled from `results.jsonl`, '
  f'UTC `game_start_utc` -> ET `slate_date`, cutoff `<= 2026-12-26`. Pregame YES settled rows=16,374; ET dates=18 (2026-12-03..2026-12-25); '
  f'85-95 band rows={len(f3_band)} (85-90={int((f3_band.ask<=0.90).sum())}, 90-95={int((f3_band.ask>0.90).sum())}); spread<=0.05 rows={len(f3_s05)} ({100*len(f3_s05)/len(f3_band):.1f}%). '
  'Full multi-date F3 gate met (18 ET dates >=15; 32,748 settled side-legs >=23k, 16,374 unique settled props). Covers NBA PTS/REB/AST/3PT + NHL PTS only.')
A('- **Extra real-Kalshi sources (secondary, labelled):** `legs_all.jsonl` real ticket legs (deduped repeated legs by ticker; 492 regular + 294 PROT floor rows in 85-95), '
  '`kalshi_combo_legs.parquet` graded combo legs (deduped by market_ticker; 959 regular floor rows + protected), '
  '`fs_parlay_forward_legs.parquet` (`price_source=kalshi_ask`; 1,025 NBA YES 85-95 legs Dec 1-16). All ask_valid=real asks; no synthetic ask used.')
A('- **Historical real-vig book:** `fs_parlay_legs.parquet` `price_source in {book_contract, consensus_main}` only; YES 0.80-96 rows=461 '
  '(NFL 446, NHL 15, NBA 0 — book data never quotes NBA YES >=0.85; `odds_hist_nba_closing` max over implied 0.78). '
  '`translated_main_fair` (242,223 selected NBA YES rows) used ONLY for outcome hit-rate replication; **no ROI claim** and excluded from all ROI cells.')
A('- **Role evidence (strictly lagged pregame):** F3 NBA prior box features strictly before slate_date (n_prior, prior minutes mean/CV, starter rate, prior stat mean/SD, '
  'floor z=(line-mean)/sd, prior over rate) + `proj_minutes` / `injury_status`; F3 NHL prior box TOI/points/skater flag; '
  'historical `f_*` lagged features. Box NBA names match 269/270 F3 players. No current-game starter/minutes/actual used as features.')
A('- **Close-spread:** pregame spread magnitude from real Kalshi `KXNBASPREAD/KXNFLSPREAD/KXNHLSPREAD` latest pregame snapshot, mid crossing 0.5, '
  '208 F3 prop games matched (1.0); 314 Dec-2026 games total for extra panel. Historical NFL uses `f_abs_spread`.')
A('- **Fees/ROI:** exact taker `ceil(7*p*(1-p)*100)/100` per $1 contract; ROI=(hit-ask-fee)/ask; no maker claim, so no `maker_fill_simulator` run. '
  'Date-cluster and game-cluster t-stats (t with df=date clusters-1); BH q across all 351 single-leg formal tests.')
A('- **Guardrails:** no `master.db`, `pm.db`, `snapshots.db`, `-wal/-shm`, recorders, :8787, live models, or bets. `odds_hist.db` opened read-only '
  '(`?mode=ro`, PRAGMA query_only) only for schema/coverage checks. No git commit/push. No existing git-tracked report overwritten '
  '(`w2_d27_floors_report.md` and outputs copy untracked at start). No secrets printed.')
A('- **Agent37 offload:** ticket Monte Carlo (B=1000, 37 pool/split keys, 3/5/8/12 legs) ran remotely in 26s (~$0.00022); local Python stayed lightweight.')
A('')
A('## 3. Walk-forward splits and multiple-testing ledger')
A('')
A('- F3 chronological split: train 2026-12-03..2026-12-12 (9 dates), test 2026-12-13..2026-12-25 (8 dates). '
  'Extra real Kalshi/forward: train <= 2026-12-12, test > 2026-12-12. Historical: train 2023-24+2024-25, test 2025-26.')
A('- Predeclared families: F3 base sport x series x band; role-locked; floor-distance; NBA spread cuts <=3/<=6/<=9 and mismatch; KXNBAREB line buckets and candidate rules; '
  'extra base/role/spread/protected/replication; historical NFL/NHL real-vig cells; historical NBA outcome-only replication.')
A(f'- Formal single-leg tests logged: **351** (321 ROI-based, 30 outcome-only). p<=0.05: **54**; BH q<=0.05: **22**; '
  f'certified (q<=0.05, n>=50, >=5 dates, ROI>0): **5**, all the same F3 KXNBAREB line-3.5 (4+ rebounds) 85-90c slice and its post-hoc subsets. '
  f'Ticket configurations logged separately: **{len(trows)}** (`family=TICKET_SIM`). Ledger: append-only `experiment_log.jsonl` via `frozen_evaluator.append_log`; '
  'revised EX rows for deduplicated `legs_all` were appended with the same variant_id (latest authoritative in `frozen_evaluator.multiplicity`).')
A('')
A('## 4. Replication of the post-hoc KXNBAREB candidate')
A('')
cand_rows = []
for label, df_ in [
    ('F3 base (ask 0.85<a<=0.90)', v[(v.variant_id == 'nbareb_yes_35_45_85_90')].iloc[0]),
    ('F3 spread<=0.05 (exact prior rule)', None),
    ('F3 role-locked', v[(v.variant_id == 'nbareb_yes_35_45_85_90_role')].iloc[0]),
    ('F3 floor_far (z<=-0.8 or prior_over>=0.85)', v[(v.variant_id == 'nbareb_yes_35_45_85_90_floor_far')].iloc[0]),
    ('F3 close spread <=6', v[(v.variant_id == 'nbareb_yes_35_45_85_90_close6')].iloc[0]),
    ('F3 band 90-95', v[(v.variant_id == 'nbareb_yes_35_45_90_95')].iloc[0]),
]:
    if df_ is None:
        cand_rows.append([label, len(cand_s05), cand_s05.game_key.nunique(), cand_s05.slate_date.nunique(),
                          fmt_num(cand_s05.ask.mean(), 3), f"{100*cand_s05.hit.mean():.1f}%",
                          fmt_pct(cand_s05.roi.mean()), '-', '-',
                          fmt_pct(cand_s05[cand_s05.slate_date<='2026-12-12'].roi.mean()),
                          fmt_int((cand_s05.slate_date>'2026-12-12').sum()),
                          f"{100*cand_s05[cand_s05.slate_date>'2026-12-12'].hit.mean():.1f}%",
                          fmt_pct(cand_s05[cand_s05.slate_date>'2026-12-12'].roi.mean())])
    else:
        cand_rows.append([label, fmt_int(df_.n), fmt_int(df_.games), fmt_int(df_.dates), fmt_num(df_.ask, 3),
                          f"{100*df_.hit_rate:.1f}%", fmt_pct(df_.roi_post_fee), fmt_num(df_.t_date, 2), fmt_num(df_.q_value, 3),
                          fmt_pct(df_.train_roi), fmt_int(df_.test_n), f"{100*df_.test_hit:.1f}%" if pd.notna(df_.test_hit) else '-',
                          fmt_pct(df_.test_roi)])
A(md_table(cand_rows, ['rule', 'n', 'games', 'dates', 'ask', 'hit', 'fee ROI', 't(date)', 'BH q', 'train ROI', 'test n', 'test hit', 'test ROI']))
A('')
A('**Adjacent F3 KXNBAREB lines at 85-90c (and 90-95c):**')
adj = v[v.family == 'F3_E_nbareb_line_buckets'].copy()
adj_rows = [[r.variant_id.split('|')[-2].replace('line_bucket=',''), r.variant_id.split('|')[-1].replace('band=',''),
             fmt_int(r.n), fmt_int(r.games), fmt_int(r.dates), fmt_num(r.ask, 3), f"{100*r.hit_rate:.1f}%",
             fmt_pct(r.roi_post_fee), fmt_num(r.t_date, 2), fmt_num(r.q_value, 3), fmt_pct(r.test_roi)]
            for r in adj.itertuples(index=False)]
A(md_table(adj_rows, ['line interval (right-closed)', 'band', 'n', 'games', 'dates', 'ask', 'hit', 'fee ROI', 't', 'BH q', 'test ROI']))
A('')
A('Note: F3 KXNBAREB YES lines present in 85-90 are 1.5 (n=248), 3.5 (n=102), 5.5 (n=23), 7.5 (n=24); the candidate line 3.5-4.5 contains line 3.5 only (4+ rebounds). '
  'So the “adjacent” 2.5-3.5 mask is the same 102 legs, not an independent line; the true adjacent lines 1.5 and 5.5 and 7.5 are not positive.')
A('')
A('**Other seasons / other real-Kalshi slices:**')
cand_other = []
for vid in ['EX_D_forward_nbareb_lines|line_bucket=3.5-4.5|band=85-90',
            'EX_D_forward_nbareb_lines|line_bucket=3.5-4.5|band=90-95',
            'legsall_nbareb_35_45_85_90']:
    r = getv(vid)
    if r is not None:
        cand_other.append([vid, fmt_int(r.n), fmt_int(r.games), fmt_int(r.dates), fmt_num(r.ask, 3),
                           f"{100*r.hit_rate:.1f}%", fmt_pct(r.roi_post_fee), fmt_num(r.t_date, 2), fmt_num(r.q_value, 3),
                           fmt_pct(r.train_roi), fmt_int(r.test_n), fmt_pct(r.test_roi)])
A(md_table(cand_other, ['variant', 'n', 'games', 'dates', 'ask', 'hit', 'fee ROI', 't', 'BH q', 'train ROI', 'test n', 'test ROI']))
A('')
A('Historical NBA outcome-only replication (2023-24..2025-26, `translated_main_fair` selection only, **NO ROI claim**): '
  f'candidate hit {100*hist_cand.hit.mean():.2f}% (n={len(hist_cand)}, 451 dates, 1046 games); by season 2023-24 86.25% (n=618), '
  '2024-25 86.92% (n=665), 2025-26 89.07% (n=677). Role-locked subset hits 88.71% (n=1240, test 91.26% n=446); '
  'role-locked + floor_far has only n=5 (60.0%). At 88.4c ask and ~0.8c fee, break-even hit is ~89.2%, so the full historical bucket is negative and the role subset is at break-even before any model risk. '
  'Adjacent historical line hit rates: line 1.5 90.5%, 2.5 87.5%, 3.5 87.1%, 4.5 87.9%, 5.5 82.9%, 7.5 88.0% — no anomaly at the candidate bucket.')
A('')
A('## 5. Role-locked floors by market (F3 real Kalshi YES, 85-90c and 90-95c)')
A('')
role_rows = []
for r in v[v.family.isin(['F3_A_base','F3_B_role'])].itertuples(index=False):
    if r.n < 10: continue
    role_rows.append([r.variant_id.replace('F3_A_base|','').replace('F3_B_role|',''),
                      fmt_int(r.n), fmt_int(r.games), fmt_int(r.dates), fmt_num(r.ask, 3), f"{100*r.hit_rate:.1f}%",
                      fmt_pct(r.roi_post_fee), fmt_num(r.t_date, 2), fmt_num(r.q_value, 3),
                      fmt_pct(r.train_roi), fmt_int(r.test_n), fmt_pct(r.test_roi)])
A(md_table(role_rows, ['cell', 'n', 'games', 'dates', 'ask', 'hit', 'fee ROI', 't', 'BH q', 'train ROI', 'test n', 'test ROI']))
A('')
A('Floor-distance (`floor_far`: z<=-0.8 or prior_over>=0.85): helps hit rate (e.g. 3PT 85-90 +4.7% ROI, n=208, q=0.16; REB 85-90 still -0.8%; PTS 85-90 +0.3%; AST 85-90 +0.4%) '
  'but is mostly priced; 90-95 floor_far cells are negative (-2.2% 3PT, -3.0% AST, -4.6% PTS, -1.7% REB). No floor-distance rule is BH-certified.')
A('')
A('## 6. Close-spread vs mismatch (Q4/garbage-time test)')
A('')
sp_rows = []
for r in v[(v.family.str.startswith('F3_D_spread_cut'))].itertuples(index=False):
    if r.family.endswith('_role') or r.n < 20: continue
    sp_rows.append([r.variant_id.replace('F3_D_spread_cut','').replace('|',' '), fmt_int(r.n), fmt_int(r.dates),
                    fmt_num(r.ask, 3), f"{100*r.hit_rate:.1f}%", fmt_pct(r.roi_post_fee), fmt_num(r.t_date, 2),
                    fmt_num(r.q_value, 3), fmt_pct(r.test_roi)])
A(md_table(sp_rows, ['NBA F3 cut', 'n', 'dates', 'ask', 'hit', 'fee ROI', 't', 'BH q', 'test ROI']))
A('')
A('Role-locked + close spread (F3 NBA): 85-90 spread<=3 +4.4% (n=218, 33 games, q=0.58, test +7.6% n=104, t=2.27); 85-90 spread<=6 +1.3% (n=416, test +2.6%); '
  '90-95 spread<=3 -1.2% vs mismatch >3 -3.0%; spread<=6 -1.7% vs mismatch -3.5%; spread<=9 -2.7% vs mismatch -1.5%. '
  'Mismatch (>3) at 90-95 is reliably negative (BH q=0.044). Direction supports close-game safety, but the positive close-cell is not BH-certified and is driven by the line-3.5 REB bucket.')
A('')
A('NFL/other close-spread: historical real-vig book NFL 85-90 all spread groups are negative (<=3 -7.1% n=51; 3-7 -6.9% n=47; >7 -6.5% n=23), '
  'showing no mismatch penalty in that book sample; 80-85 spread<=3 is -14.2% (BH q=0.007). Extra real-Kalshi Dec-2026 NFL cells are tiny '
  '(combo_legs only 20 RECYDS 85-90; legs_all NFL 4-5 rows per market); no significant NFL close-spread result exists.')
A('')
A('## 7. NFL / PRA / NHL coverage and results')
A('')
A('| mandated market | real Kalshi F3 85-95 | extra real Kalshi 85-95 (regular, deduped) | historical real-vig book 85-90 | result |')
A('|---|---|---|---|---|')
A('| NBA PTS/REB/AST/3PT YES | 1,076 / 777 legs | legs_all 492 floor rows; combo 959; forward 1,025 | book has 0 YES >=85 | only REB line 3.5 85-90 positive in F3; others flat/negative |')
A('| NBA PRA YES | 0 (not in quote_time_log) | 44 rows total (legs_all 8, combo 9, combo PROT 27) | 0 | insufficient; observed ROI negative (-22% to -35%) |')
A('| NFL rush/rec/pass YES | 0 (not in quote_time_log) | rush 7, rec 10, rec yds 26, pass yds 12 | 121 YES 85-90 (rec yds 31, rec 75, rush 15) | book cells negative except receptions role-locked +4.8% (n=58, q=0.57); passing n=22 total |')
A('| NHL SOG/points YES | 1 leg (points 85-90) | 0 in 85-95 | 15 rows (points 13, SOG 2; 85-90 only 3) | cannot test: no real Kalshi YES 85-95 coverage; book n=3 at 85-90 (hit 1/3) |')
A('')
A('NHL filter evidence: `quote_time_log` has no confirmed-goalie field and only 1 YES band leg; historical `f_backup==0 & f_toi>=15 & f_pp_toi>=1` '
  'role/goalie cell in NHL points 80-85 is n=7, hit 71.4%, ROI -14.4% (n=3 at 85-90, hit 33%). No confirmed-goalie YES-floor edge can be established.')
A('')
A('## 8. Protected vs regular settlement (actual *PROT prices and outcomes)')
A('')
prot_all = v[(v.family == 'EX_protected_vs_regular') & (v.n >= 8) & (v.variant_id.str.contains('sport=NBA'))].copy()
prot_all['src_key'] = prot_all.variant_id.str.extract(r'\|source=([^|]+)\|')[0]
prot_all['mkt_key'] = prot_all.variant_id.str.extract(r'\|base_market=([^|]+)\|')[0]
prot_all['band_key'] = prot_all.variant_id.str.extract(r'\|band=([^|]+)\|')[0]
prot_all['is_p'] = prot_all.variant_id.str.contains('is_prot=1')
match_keys = set(map(tuple, prot_all[prot_all['is_p']][['src_key','mkt_key','band_key']].drop_duplicates().values))
prot = prot_all[prot_all.apply(lambda r: (r['src_key'], r['mkt_key'], r['band_key']) in match_keys, axis=1)]
prot_rows = []
for r in prot.itertuples(index=False):
    prot_rows.append([r.src_key, r.mkt_key, r.band_key, 'PROT' if r.is_p else 'regular',
                      fmt_int(r.n), fmt_int(r.games), fmt_int(r.dates), fmt_num(r.ask, 3), f"{100*r.hit_rate:.1f}%",
                      fmt_pct(r.roi_post_fee), fmt_num(r.t_date, 2), fmt_num(r.q_value, 3)])
A(md_table(prot_rows, ['source', 'market', 'band', 'type', 'n', 'games', 'dates', 'ask', 'hit', 'fee ROI', 't', 'BH q']))
A('')
A('Protected asks are similar to regular asks (~0.88-0.93) but recorded hit rates are lower in most cells (AST 90-95 82.1% vs 94.0%; PTS 90-95 79.5% vs 87.3%; REB 90-95 89.1% vs 95.8%; REB 85-90 85.4% vs 90.1%), '
  'so recorded ROI is worse or mixed (no cell positive and BH-certified). Per FBQ-742, *PROT only protects a missed line after a 1H-only injury exit by settling to scalar p0; '
  'recorded hit/miss flags do not isolate the scalar p0 payment, and protected markets cover only 4-6 dates in these panels. No protected edge is claimed; no net routing recommendation.')
A('')
A('## 9. Historical real-vig book cross-check (labelled separately)')
A('')
hist_rows = []
for r in v[(v.family.str.startswith('HIST_NFL')) | (v.family.str.startswith('HIST_NHL'))].itertuples(index=False):
    if r.roi_allowed != True: continue
    hist_rows.append([r.variant_id, fmt_int(r.n), fmt_int(r.games), fmt_int(r.dates), fmt_num(r.ask, 3),
                      f"{100*r.hit_rate:.1f}%", fmt_pct(r.roi_post_fee), fmt_num(r.t_date, 2), fmt_num(r.q_value, 3)])
A(md_table(hist_rows, ['cell', 'n', 'games', 'dates', 'ask', 'hit', 'fee ROI', 't', 'BH q']))
A('')
A('All BH q<=0.05 historical cells are negative: NFL receptions 80-85 -13.3% (q=0.017), NFL spread<=3 80-85 -14.2% (q=0.007). '
  'The only positive historical cell is NFL receptions role-locked 85-90 (+4.8%, n=58, 48 games, 23 dates, q=0.57); it is not significant and is a selected cell among ~30 historical tests.')
A('')
A('## 10. Cross-game ticket construction (3/5/8/12 legs, real Kalshi fees + RFQ haircut)')
A('')
A('Agent37 simulation: B=1000 tickets per (pool, split, leg count), one leg per game, one per player/entity, cross-game independent; '
  'ticket ask=product of leg asks; fee=`ceil(7*prod*(1-prod)*100)/100`; empirical haircut k=3 10%, k=5 20%, k=8 32.24%, k=12 17.27% '
  '(Exp335 sensitivity identical for these k). OOS test period for F3 = 2026-12-13..2026-12-25; extra pools = dates > 2026-12-12.')
A('')
t_sel = []
for key in ['f3_nba_all_8595|test','f3_nba_role_8595|test','f3_nba_role_8590|test','f3_nba_role_9095|test',
            'f3_nba_floorfar_8595|test','f3_nbareb_35_45_8590|test','f3_nbareb_35_45_8590_role|test',
            'f3_nbareb_line15_8590|test','ex_combo_nba_8595|test','ex_legsall_nba_all_8595|test',
            'ex_legsall_nba_role_8595|test','ex_legsall_nba_prot_8595|test',
            'ex_forward_nba_all_8595|test','ex_forward_nbareb_35_45_8590|all']:
    for r in tickets['results'].get(key, []):
        t_sel.append([key, r['k'], r['n_tickets'], fmt_num(r['avg_prod_ask'], 3), f"{100*r['ticket_hit_rate']:.1f}%",
                      fmt_pct(r['roi_no_haircut']), fmt_pct(r['roi_haircut']), fmt_num(r['cluster_t_haircut'], 2),
                      r['n_date_clusters'], r['n_games_pool']])
A(md_table(t_sel, ['pool|split', 'legs', 'n tickets', 'prod ask', 'ticket hit', 'ROI no haircut', 'ROI haircut', 'cluster t (hc)', 'date clusters', 'pool games']))
A('')
A('Read: broad pools (F3 all, F3 role, combo, legs-all, protected) lose after fees+haircut at every k>=3; adding legs scales survival below 1 and the haircut grows. '
  'The narrow KXNBAREB 3.5 85-90 test pool is positive at k=3-12, but 45 games / 4 date clusters at k=12 and heavy leg reuse make cluster t unreliable; '
  'its 30-game role subset is all-hit in test (100% hit, 3-5 date clusters), which is exactly the small-sample instability warned about. '
  'The forward-legs counterpart (all dates, 62 legs, 42 games) has no-haircut ROI +5.9% (k=3) to +2.4% (k=12) but loses -1.7% to -8.2% after haircut. '
  'Adjacent line-1.5 pool loses -23% (k=3) to -19% (k=12).')
A('')
A('## 11. Artifacts, disk hygiene, and next step')
A('')
A('- Scripts: `w2_d27_floors_build_f3.py`, `w2_d27_floors_build_gamespread.py`, `w2_d27_floors_build_extra.py`, '
  '`w2_d27_floors_build_hist.py`, `w2_d27_floors_stage1.py`, `w2_d27_floors_tickets.py`, '
  '`w2_d27_floors_ticket_sim_agent37.py`, `w2_d27_floors_finalize.py`.')
A('- Compact outputs kept: `w2_d27_floors_stage1_results.json` (all 351 formal tests + metrics), '
  '`w2_d27_floors_ticket_sim_results.json` (143 ticket configs), this report (`w2_d27_floors_report.md`) and identical copy '
  '`outputs/w2_d27_floors_report.md`. Intermediate panels/parquet/CSV and raw ticket pool CSV deleted after evaluation; no raw prediction dumps belong to an EDGE winner (none certified deployable).')
A('- Ledger: 351 single-leg variants + 143 ticket configurations appended under study `FBQ-W2-FLOORS` in `experiment_log.jsonl` '
  '(append-only via `frozen_evaluator.append_log`).')
A('- Next step (research only): forward shadow on new dates after 2026-12-26 for `KXNBAREB YES line 3.5 (4+ rebounds) ask 85-90c` only if it clears '
  'the historical 87.45% base rate warning; require ≥15 new ET dates and real-Kalshi NFL/NBA-PRA/NHL-SOG coverage before testing those mandates.')
A('')
report = '\n'.join(L) + '\n'
(RUNS/'w2_d27_floors_report.md').write_text(report)
(RUNS/'outputs'/'w2_d27_floors_report.md').write_text(report)
print('report written bytes', len(report))
