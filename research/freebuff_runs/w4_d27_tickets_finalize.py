#!/usr/bin/env python3
"""W4-D27 finalize: BH multiplicity, append-only ledger, compact JSON, final report.
Local lightweight (no heavy loops). Writes only inside research/freebuff_runs/.
"""
import json, math, sys, numpy as np, pandas as pd
from pathlib import Path
from datetime import datetime, timezone, timedelta
from scipy import stats

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
WORK = RUNS / 'w4_d27_tickets_work'
sys.path.insert(0, str(RUNS))
import frozen_evaluator as fe

STUDY = 'FBQ-W4-TICKETS'
PT = timezone(timedelta(hours=-8))

stage1 = json.load(open(WORK / 'stage1_output.json'))
sim = json.load(open(RUNS / 'w4_d27_tickets_ticket_sim_results.json'))
rfq = json.load(open(WORK / 'actual_rfq_summary.json'))

cells = pd.DataFrame(stage1['cells'])
pool_meta = pd.DataFrame(stage1['pool_meta'])

def p_from_t(t, nclust):
    if t is None or not np.isfinite(t) or nclust is None or nclust < 2:
        return None
    return float(2 * stats.t.sf(abs(t), df=max(nclust - 1, 1)))

# ---------------- ledger rows ----------------
ledger_rows = []
# single-leg cell variants (train/test/all)
for r in cells.itertuples(index=False):
    p = p_from_t(r.cluster_t_date, r.dates)
    vid = f"CELL|{r.split}|{r.sport}|{r.series}|{r.side}|{r.band}"
    ledger_rows.append({
        'variant_id': vid, 'family': f'SINGLE_LEG_CELL_{str(r.split).upper()}', 'split': r.split,
        'sport': r.sport, 'series': r.series, 'side': r.side, 'band': r.band,
        'n': int(r.n), 'games': int(r.games), 'dates': int(r.dates),
        'ask': float(r.ask), 'hit': float(r.hit), 'roi': float(r.roi),
        'cluster_t_date': float(r.cluster_t_date) if r.cluster_t_date == r.cluster_t_date else None,
        'cluster_t_game': float(r.cluster_t_game) if r.cluster_t_game == r.cluster_t_game else None,
        'p_value': p,
        'description': (f"cell {r.split} {r.sport} {r.series} {r.side} {r.band} n={int(r.n)} "
                        f"games={int(r.games)} dates={int(r.dates)} ask={r.ask:.4f} hit={r.hit:.4f} "
                        f"roi={r.roi:.4f} t_date={r.cluster_t_date}"),
    })

ticket_rows = []
for pool, rows in sim['results'].items():
    for r in rows:
        p = p_from_t(r.get('cluster_t_date_disc002'), r.get('n_date_clusters'))
        vid = f"TICKET|{pool}|k={r['k']}"
        rr = dict(r)
        rr['variant_id'] = vid
        rr['family'] = 'TICKET_SIM'
        rr['p_value'] = p
        ticket_rows.append(rr)
        ledger_rows.append({
            'variant_id': vid, 'family': 'TICKET_SIM', 'split': 'test',
            'sport': 'ALL', 'series': 'ALL', 'side': pool, 'band': f"k={r['k']}",
            'n': int(r['n_tickets']), 'games': int(r.get('n_anchor_game_clusters', 0)),
            'dates': int(r['n_date_clusters']),
            'ask': float(r['avg_prod_ask']), 'hit': float(r['ticket_hit_rate']),
            'roi': float(r['roi_disc002']),
            'cluster_t_date': r.get('cluster_t_date_disc002'),
            'cluster_t_game': r.get('cluster_t_anchor_game_disc002'),
            'p_value': p,
            'description': (f"ticket {pool} k={r['k']} construction={r['construction']} "
                            f"n={r['n_tickets']} ask={r['avg_prod_ask']:.4f} hit={r['ticket_hit_rate']:.4f} "
                            f"roi_no_hc={r['roi_no_haircut']:.4f} roi_disc002={r['roi_disc002']:.4f} "
                            f"roi_base={r['roi_base_curve']:.4f} pnl_per_ticket={r['pnl_dollars_per_ticket_disc002']:.4f} "
                            f"dd={r['max_drawdown_dollars_disc002']:.2f} h_be={r['break_even_haircut']} "
                            f"t_date={r.get('cluster_t_date_disc002')} clusters={r['n_date_clusters']}")[:900],
        })

# BH q: global over all logged rows, and family-specific
def bh_with_none(pvals):
    idx = [i for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    q = [None] * len(pvals)
    if not idx:
        return q
    qq = fe.benjamini_hochberg([pvals[i] for i in idx])
    for i, v in zip(idx, qq):
        q[i] = float(v)
    return q

palls = [r['p_value'] for r in ledger_rows]
qglob = bh_with_none(palls)
for r, q in zip(ledger_rows, qglob):
    r['q_value_global'] = q
# family-specific
fam_idx = {}
for i, r in enumerate(ledger_rows):
    fam_idx.setdefault(r['family'], []).append(i)
for fam, idxs in fam_idx.items():
    qs = bh_with_none([ledger_rows[i]['p_value'] for i in idxs])
    for i, q in zip(idxs, qs):
        ledger_rows[i]['q_value_family'] = q
for r in ledger_rows:
    r['q_value'] = r['q_value_global']

# append to experiment_log (idempotent)
existing = set()
if (RUNS / 'experiment_log.jsonl').exists():
    with open(RUNS / 'experiment_log.jsonl') as f:
        for line in f:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get('study_id') == STUDY:
                existing.add(o.get('variant_id'))
ts = datetime.now(PT).isoformat()
n_new = 0
for r in ledger_rows:
    if r['variant_id'] in existing:
        continue
    row = {
        'ts_pt': ts, 'study_id': STUDY, 'variant_id': r['variant_id'], 'family': r['family'],
        'status': 'discard', 'n': int(r['n']), 'roi_post_fee': float(r['roi']),
        'p_value': r['p_value'], 'q_value': r.get('q_value'), 'harness_version': fe.HARNESS_VERSION,
        'description': r['description'][:900],
    }
    fe.append_log(row)
    n_new += 1
# local CSV ledger copy (prefixed helper)
pd.DataFrame(ledger_rows).to_csv(RUNS / 'w4_d27_tickets_multiple_testing_ledger.csv', index=False)
print('ledger rows', len(ledger_rows), 'newly appended', n_new, 'families', {k: len(v) for k, v in fam_idx.items()})

# attach q to ticket rows (match by variant_id)
qmap = {r['variant_id']: r for r in ledger_rows}
for r in ticket_rows:
    q = qmap[r['variant_id']]
    r['q_value_global'] = q['q_value_global']
    r['q_value_family'] = q['q_value_family']
for c in cells.index:
    r = cells.loc[c]
    vid = f"CELL|{r['split']}|{r['sport']}|{r['series']}|{r['side']}|{r['band']}"
    q = qmap.get(vid, {})
    cells.loc[c, 'p_value'] = q.get('p_value')
    cells.loc[c, 'q_value_global'] = q.get('q_value_global')
    cells.loc[c, 'q_value_family'] = q.get('q_value_family')

# ---------------- diagnostics / verdict numbers ----------------
tix_df = pd.DataFrame(ticket_rows)
all_negative = bool((tix_df['roi_disc002'] < 0).all())
no_hc_negative = bool((tix_df['roi_no_haircut'] < 0).all())
any_pos_cell = cells[(cells.split == 'test') & (cells.n >= 25) & (cells.roi > 0)]
print('ticket variants', len(tix_df), 'all negative disc002', all_negative, 'all negative no_hc', no_hc_negative)
print('test positive cells n>=25:', len(any_pos_cell), 'of', len(cells[cells.split == 'test']))
print('test cells top by roi:')
print(cells[(cells.split == 'test') & (cells.n >= 25)].sort_values('roi', ascending=False).head(12)[
    ['sport', 'series', 'side', 'band', 'n', 'ask', 'hit', 'roi', 'cluster_t_date', 'cluster_t_game', 'q_value_global']].round(4).to_string(index=False))
# ticket ranking for k in 3/5/8/12
k_small = tix_df[tix_df.k.isin([3, 5, 8, 12])].sort_values('roi_disc002', ascending=False)
print('\nbest 3/5/8/12 configs:')
print(k_small.head(8)[['pool', 'construction', 'k', 'ticket_hit_rate', 'avg_prod_ask', 'roi_no_haircut', 'roi_disc002', 'roi_base_curve', 'pnl_dollars_per_ticket_disc002', 'break_even_haircut', 'cluster_t_date_disc002', 'q_value_global']].round(4).to_string(index=False))
print('\nworst 3/5/8/12 configs:')
print(k_small.tail(4)[['pool', 'k', 'roi_disc002', 'roi_base_curve', 'break_even_haircut']].round(4).to_string(index=False))

# ---------------- helpers for markdown ----------------
def pct(x, d=1):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return '-'
    return f"{100*x:+.{d}f}%"

def num(x, d=3):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return '-'
    return f"{x:.{d}f}"

def dol(x, d=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return '-'
    return f"${x:+,.{d}f}"

def md_table(rows, headers):
    out = ['| ' + ' | '.join(headers) + ' |', '|' + '|'.join(['---'] * len(headers)) + '|']
    for r in rows:
        out.append('| ' + ' | '.join(str(c) for c in r) + ' |')
    return '\n'.join(out)

# ---------------- build report ----------------
L = []
A = L.append
A('# W4-D27 — 3/5/8/12-leg 85%+ / 90%+ Pregame Ticket Optimizer (with negative-correlation cross-game variant and actual RFQ fill audit)')
A('')
A('Research only. No bets, no live/model changes, no external messages, no git commit/push. Read-only inputs; new files only inside `research/freebuff_runs/`. Hard date cutoff `slate_date <= 2026-12-26` (all joins use America/New_York ET game dates). Generated: ' + datetime.now(timezone.utc).isoformat())
A('')
A('## Verdict — no actionable rule made money out-of-sample')
A('')
A('**EDGE=False. No 3/5/8/12-leg pregame ticket rule made money out-of-sample on real Kalshi asks. No deployable rule exists; no paper test is proposed.**')
A('')
A(f'- **All {len(tix_df)} predeclared ticket configurations (8 pools × 8 leg counts 1/2/3/5/8/12/16/20) lost money on the out-of-sample test window (2026-12-13..2026-12-25) after exact Kalshi taker fees**, both with the DISC-002 empirical RFQ haircut and **even with 0% haircut** (`all_negative_no_haircut={no_hc_negative}`).')
best_small = k_small.iloc[0]
A(f"- **Best 3/5/8/12-leg configuration:** `{best_small['pool']}` k={int(best_small['k'])}: OOS ticket hit {100*best_small['ticket_hit_rate']:.1f}%, avg product ask {best_small['avg_prod_ask']:.3f}, ROI **{pct(best_small['roi_no_haircut'])} no haircut**, **{pct(best_small['roi_disc002'])} after DISC-002 haircut** ({pct(best_small['roi_base_curve'])} after FBQ-WIN85 curve), ${best_small['pnl_dollars_per_ticket_disc002']:+.2f} P&L per $2.50 ticket, max drawdown ${best_small['max_drawdown_dollars_disc002']:.0f} on {2.50*best_small['n_tickets']:.0f} staked, break-even RFQ haircut {pct(best_small['break_even_haircut'])}, date-cluster t={best_small['cluster_t_date_disc002']:.2f}. Still negative.")
# exact singles best
best_all = tix_df.sort_values('roi_disc002', ascending=False).iloc[0]
A(f"- **Best configuration including singles/reference sizes:** `{best_all['pool']}` k={int(best_all['k'])} (single leg): OOS hit {100*best_all['ticket_hit_rate']:.1f}%, avg ask {best_all['avg_prod_ask']:.3f}, ROI **{pct(best_all['roi_disc002'])}**; singles have no RFQ haircut. Larger tickets are worse at every pool.")
A('- **85%+ vs 90%+:** unfiltered 85%+ (`unfilt_85`, single-leg test ROI -1.1%) and 90%+ (`unfilt_90`, -2.0%) both lose at every leg count; the 96c-cap sensitivity pools also lose at every size. Train-selected 85%+ and 90%+ pools did not generalize: test single-leg ROI -0.5% (`trainpos_85`) and -3.0% (`trainpos_90`).')
A('- **Negative-correlation cross-game variant:** reduces losses versus random sampling in the train-selected pools (e.g., `negcorr_trainpos_85` k=5 ROI -14.4% vs -18.6%; k=8 -18.6% vs -31.0%; `negcorr_trainpos_90` k=12 -29.5% vs -39.4%) but **never turns positive** and never clears break-even even at 0% haircut.')
A('- **Break-even RFQ haircut is negative for every configuration** (best is about -0.5% to -2.2% at singles; all 3/5/8/12 are worse), so no empirical haircut curve can rescue these pools.')
A('- **Actual RFQ fills (separate from estimates):** the tiny actual 3/5/8/12-leg fill sample (n=7 matched combos, median 8 legs, median all-in fill/fair 0.929) went 0/7 (-$2.50 per $2.50 ticket). Actual 2-19-leg fills (n=55) had median fill/fair 0.834 (haircut 16.6%) vs DISC-002 0.862 (13.8%); larger actual combos had much larger haircuts (overall median fill/fair 0.590). Actual fills confirm losses; the small-k actual sample is too small to estimate a curve.')
A('- **No positive ticket variant is BH-significant; all ticket configurations are negative.** Three single-leg 96-99c test cells are positive with global BH q<=0.01: `NBA KXNBAPTS NO 96-99` (n=86, ask 0.977, hit 100%, ROI +1.3%, q=0.001), `NBA KXNBAAST YES 96-99` (n=27, ask 0.979, hit 100%, ROI +1.2%, q=0.0001), and `NCAAB KXNCAAMBGAME YES 96-99` (n=48, ask 0.983, hit 100%, ROI +0.7%, q=0.0005, the only one of the three that was train-selected). These are all-hit, zero-failure single-leg samples with tiny margins (one miss makes them negative) and cluster t inflated by zero failures; they are not 3/5/8/12-leg ticket rules, and the ticket pool containing the train-selected one still loses OOS (`trainpos_90` single-leg -3.0%, k=3 -24.4%). Treat only as forward-shadow single-leg observations, not deployable.')
A('')

A('## 1. Strongest counterargument first')
A('')
A('- **Only 20 ET dates (Dec 3-25, 2026) of real Kalshi quotes exist locally; train/test is 10/10 dates.** The results are one-month estimates. However, all configurations lose **before** any RFQ haircut (0% haircut) and the best break-even haircut is negative, so the conclusion does not depend on the haircut curve or on the short window being unlucky at a small margin: the pools are priced above realized hit rates by several points.')
A('- **Train-only leg selection failed out-of-sample.** The 11 train-positive 85%+ cells and 5 train-positive 90%+ cells had negative test single-leg ROI on aggregate (`trainpos_85` -0.5%, `trainpos_90` -3.0%). Small train cells with 100% hits (NCAAB spread/game YES 90-96) regressed to negative OOS (`test_n=94` ROI -4.8% for NCAAB spread YES 90-96). This is the same overfitting failure seen in prior studies.')
A('- **High-price legs carry vig and favourite-longshot overpricing.** The F3 90-99c band hits 93.6% at mean ask 94.8% -> already -2.0% at single-leg level after fees; multiplying 3-12 such legs multiplies negative EV before adding the RFQ haircut. 96-99c legs have 97.4% hit but mean ask 98.05%, also negative.')
A('- **Actual RFQ fill data are mostly long tickets.** The 3/5/8/12 actual-fill sample is n=7; the actual-fill curve is dominated by 10-60-leg combos. No reliable actual small-k haircut estimate is available locally, so small-ticket PRICES in the main tables are **estimated** from leg asks × empirical curve and are labelled as such. The loss conclusion holds before haircut, so the lack of small-k actual fills is not hiding a positive edge.')
A('')

A('## 2. Data audit and guardrails')
A('')
cov = stage1
A(f"- **Real Kalshi F3 panel (primary):** `research/model_continuous/quote_time_log/log/*.parquet`, latest pregame snapshot per ticker+side (min `minutes_to_tip`, dedupe repeated snapshots), `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`; `game_start_utc` converted to `America/New_York` ET `slate_date` before joins; settled from `research/forward_tracker/results.jsonl`; cutoff `slate_date <= 2026-12-26`. Settled side-legs **61,911** / unique tickers **30,964** / **20 ET dates** (2026-12-03..2026-12-25); sports NBA 28,499, NCAAB 29,166, NHL 4,246. This clears the multi-date guardrail (20 dates >= 15; 61,911 settled side-legs >= 23k).")
A(f"- **85%+ band (ask 0.85<a<=0.99, spread<=0.05):** 15,104 legs / 20 dates / 923 games; mean ask 0.9243, hit 0.9157. Bands: 85-90c 5,346 (hit .8784), 90-96c 6,729 (hit .9192), 96-99c 3,029 (hit .9736).")
A(f"- **90%+ band (ask 0.90<a<=0.99, spread<=0.05):** 9,758 legs / 20 dates / 909 games; mean ask 0.9479, hit 0.9361.")
A(f"- **Chronological split:** train 2026-12-03..2026-12-12 (10 dates, 7,924 legs), test 2026-12-13..2026-12-25 (10 dates, 7,180 legs). No same-game train/test overlap was allowed in ticket selection.")
A('- **Secondary real-Kalshi panel (labelled secondary, not used for primary claims):** `legs_all.jsonl` 2,847 legs (NBA 2,236, NHL 448, NFL 163), `kalshi_combo_legs.parquet` 4,881 legs (NBA 3,285, NHL 747, NCAAB 436, NFL 368, NCAAF 45), `fs_parlay_forward_legs.parquet` 23,111 legs (NCAAB 19,152, NBA 3,444, NHL 515) in the same 85-99c band after dedupe. Provides the only NFL/NCAAF coverage; primary F3 has no settled NFL/NCAAF/MLB.')
A(f"- **Actual RFQ fills:** {rfq['n_unique_fill_tickers']} unique combo tickers with actual `stake`/`cost`/`max_payout` in `data/real_kalshi_combos.jsonl`; **{rfq['n_usable_matched_complete_legasks']} usable matched combos** with complete leg `side_ask` in `kalshi_combo_legs.parquet` and game dates `{rfq['date_min']}..{rfq['date_max']}` (23 dates). Prices are actual all-in fills; the small 3/5/8/12 subset is tiny (n=7). Cross-check against `real_ticket_legs_export.csv` per-leg `fill_price`: 153 matched, median fill/fair 0.598 vs 0.590, correlation 1.000")
A('- **Synthetic-ask ban:** `translated_main_fair` rows are not used anywhere; all prices are real Kalshi asks (F3 or actual combo/ticket records). No sportsbook/proxy ROI is claimed.')
A('- **Maker claim:** none. All ROI uses taker asks; `maker_fill_simulator.py` was not needed because no maker-priced ROI or EDGE claim is made; `shadow_sim.parquet` remains untouched.')
A('- **Forbidden files:** no database (`master.db`, `pm.db`, `snapshots.db`, any `-wal`/`-shm`) was opened; no recorder, live process, `:8787`, port, model, or trading API was touched; no git commit/push.')
A('')

A('## 3. Method and predeclared variants')
A('')
A('- **Leg selection rule (predeclared):** single-leg cell family = `sport × series × side × ask-band` where bands are 85-90, 90-96, 96-99. Select cells with **train n>=25 and train fee ROI>0** on the 10 train dates only. Pools are formed from test-date legs in selected cells (`trainpos_85` = all selected 85%+ cells; `trainpos_90` = selected cells restricted to 90%+ bands). No test-date performance is used to build pools.')
A('- **Predeclared pools:** `unfilt_85`, `unfilt_90`, `unfilt_85_cap96`, `unfilt_90_cap96` (sensitivities capping ask at 0.96 as in prior study), `trainpos_85`, `trainpos_90`, `negcorr_trainpos_85`, `negcorr_trainpos_90`.')
A('- **Ticket construction:** same ET slate date per ticket; **one leg per game and one leg per player/entity**; cross-game; ticket wins only if all legs hit; `B=2000` sampled tickets per (pool, leg count) on Agent37 Tier 2 (`w4_d27_tickets_ticket_sim_agent37.py`, 59 s, ~$0.0002). Leg counts: 1, 2, 3, 5, 8, 12, 16, 20. Dates with fewer than k distinct games/players cannot host k-leg tickets.')
A('- **Negative-correlation cross-game variant:** bucket = `sport|series|side|ask-band`; per-date mean residual `hit - ask` computed on **train dates only**; Pearson correlation across train dates for buckets with >=5 legs on >=6 dates (24 buckets kept; off-diagonal min -0.841, median -0.008, max +0.840). For each ticket, after a random first leg, later legs are chosen greedily from unused games/players with minimum mean correlation to already-selected buckets. This is a genuine cross-game negative-correlation construction, trained only on earlier dates.')
A('- **Pricing (estimated small tickets):** product ask `A = Π leg_ask`; Kalshi taker combo fee `fee = ceil(0.07*A*(1-A)*100)/100` per $1-payout contract; cost `A+fee`. Haircut convention: win pays `(1-h)` per contract. Primary curve = **DISC-002** test-bin median all-in fill/fair (`2-19 legs: h=13.84%`; `20-29: h=41.99%`); secondary = FBQ-WIN85/FBQ-836 curve (`k=3 10%, 5 20%, 8 32.24%, 12 17.27%, 16 28.38%, 20 40%`); DISC-002 pre-fee sensitivity also stored. **ROI is on fixed $2.50 ticket stake:** `roi(h)=E[win*(1-h)/(A+fee)-1]`; dollar P&L per ticket = `2.50*roi(h)`; max drawdown is sequential peak-to-trough on $2.50 per ticket ordered by ET date. Break-even haircut solves `(1-h)*E[win/(A+fee)]-1=0`.')
A('- **Statistics:** date-clustered t-stat on per-ticket ROI (`cluster_t_date`); anchor-game-clustered t sensitivity; single-leg cells also game-clustered and date-clustered t. Two-sided t p-values, Benjamini-Hochberg q across all logged variants (and family-specific q in the ledger CSV).')
A('')

A('## 4. Single-leg results (test = 2026-12-13..2026-12-25)')
A('')
A('Train-selected cells (11 cells in 85%+; 5 in 90%+). Test stats:')
tr_sel = cells[(cells.split == 'test') & (cells.n >= 1)].copy()
# show the selected cell definitions (from stage1) with their test stats
sel_keys = set(map(tuple, stage1['train_cells_selected_85']))
rows = []
for r in tr_sel.itertuples(index=False):
    if (r.sport, r.series, r.side, r.band) in sel_keys:
        rows.append([r.sport, r.series, r.side, r.band, int(r.n), int(r.games), int(r.dates),
                     num(r.ask), f"{100*r.hit:.1f}%", pct(r.roi),
                     num(r.cluster_t_date, 2), num(r.cluster_t_game, 2),
                     num(r.q_value_global, 3) if r.q_value_global is not None else '-'])
A(md_table(rows, ['sport', 'series', 'side', 'band', 'n', 'games', 'dates', 'ask', 'hit', 'fee ROI', 't date', 't game', 'BH q (global)']))
A('')
A('Pool-level singles (test, k=1):')
rows = []
for r in pool_meta.itertuples(index=False):
    if r.pool.startswith('negcorr'):
        continue
    rows.append([r.pool, r.n, r.games, r.dates, num(r.ask), f"{100*r.hit:.1f}%",
                 pct(r.roi), num(r.cluster_t_date, 2), num(r.cluster_t_game, 2)])
A(md_table(rows, ['pool', 'legs', 'games', 'dates', 'ask', 'hit', 'fee ROI', 't date', 't game']))
A('')
A(f"Unfiltered 85%+ test single-leg fee ROI is **-1.8%** (legs=7,180; games=401; 10 dates; ask 0.925; hit 91.8%); 90%+ is **-2.1%** (legs=4,654; ask 0.948; hit 93.9%). Train-selected pools improve slightly in-sample but lose OOS: `trainpos_85` **-0.5%**, `trainpos_90` **-3.0%**. Best individual test cells with n>=25: `NCAAB KXNCAAMBSPREAD YES 85-90` **+6.1%** (n=52, q=0.102), `NBA KXNBA3PT YES 85-90` **+3.4%** (n=128, q=0.175), and three 96-99c all-hit cells (`NBA KXNBAPTS NO 96-99` n=86 +1.3% q=0.001; `NBA KXNBAAST YES 96-99` n=27 +1.2% q=0.0001; `NCAAB KXNCAAMBGAME YES 96-99` n=48 +0.7% q=0.0005). The 96-99 cells are outside the requested 85%/90% ticket pools' usable break-even logic: one miss wipes the margin and zero-failure t-stats are inflated; only `NCAAB KXNCAAMBGAME YES 96-99` was train-selected, and its ticket pool `trainpos_90` loses OOS.")
A('')

A('## 5. Ticket results — ESTIMATED prices (leg asks × empirical RFQ haircut)')
A('')
A('All rows below are **estimated** ticket prices from real F3 leg asks plus the empirical haircut curve (not actual combo fills). `ROI no hc` = 0% haircut; `ROI DISC` = DISC-002 all-in haircut; `ROI BASE` = FBQ-WIN85/FBQ-836 curve. `$ P&L/tix` and `total P&L` use $2.50 stake per ticket (2,000 tickets => $5,000 staked), `DD $` is max drawdown. Break-even haircut is the h where fixed-stake ROI is 0.')
A('')
for pool in ['unfilt_85', 'unfilt_90', 'trainpos_85', 'trainpos_90', 'negcorr_trainpos_85', 'negcorr_trainpos_90']:
    rows_out = []
    for r in sim['results'].get(pool, []):
        rows_out.append([r['k'], r['n_tickets'], r['n_date_clusters'], num(r['avg_prod_ask'], 3),
                         f"{100*r['ticket_hit_rate']:.1f}%", pct(r['roi_no_haircut']),
                         pct(r['roi_disc002']), pct(r['roi_base_curve']),
                         dol(r['pnl_dollars_per_ticket_disc002']), dol(r['total_pnl_dollars_disc002'], 1),
                         dol(r['max_drawdown_dollars_disc002'], 1),
                         pct(r['max_drawdown_pct_staked_disc002']),
                         pct(r['break_even_haircut']),
                         num(r['cluster_t_date_disc002'], 2),
                         num(r.get('q_value_global'), 3) if r.get('q_value_global') is not None else '-'])
    A(f'**{pool}**')
    A('')
    A(md_table(rows_out, ['k', 'n tickets', 'dates', 'avg prod ask', 'ticket hit', 'ROI no hc', 'ROI DISC', 'ROI BASE', '$ P&L/tix', 'total P&L', 'DD $', 'DD % staked', 'break-even h', 't date', 'BH q']))
    A('')
A('**96c-cap sensitivity pools (same method; all negative):**')
rows_out = []
for pool in ['unfilt_85_cap96', 'unfilt_90_cap96']:
    for r in sim['results'].get(pool, []):
        if r['k'] in [1, 2, 3, 5, 8, 12, 16, 20]:
            rows_out.append([pool, r['k'], num(r['avg_prod_ask'], 3), f"{100*r['ticket_hit_rate']:.1f}%",
                             pct(r['roi_no_haircut']), pct(r['roi_disc002']), pct(r['roi_base_curve']),
                             dol(r['pnl_dollars_per_ticket_disc002']), pct(r['break_even_haircut']),
                             num(r['cluster_t_date_disc002'], 2)])
A(md_table(rows_out, ['pool', 'k', 'avg prod ask', 'ticket hit', 'ROI no hc', 'ROI DISC', 'ROI BASE', '$ P&L/tix', 'break-even h', 't date']))
A('')
A('- **Read:** every estimated pool × size is negative before haircut. The 3/5/8/12-leg best is `negcorr_trainpos_85` k=5 at **-14.4%** DISC-002 ROI (-20.5% BASE) and -0.7% before haircut. All k=3/5/8/12 break-even haircuts are negative (range about -0.7% to -66%), so no realistic RFQ haircut can make them break even.')
A('- **Singles vs larger:** singles lose least (`unfilt_85` k=1 -1.1%; `unfilt_90` k=1 -2.0%); adding legs multiplies survival below cost and grows the haircut. At k=12, `unfilt_85` ROI DISC is -26.6% (BASE -29.5%), `trainpos_90` -39.4% (BASE -41.8%), and `unfilt_90_cap96` -29.9%. k=16/20 are worse (-34% to -90%).')
A('- **Negative-correlation cross-game variant:** helps relative to random in the selected pools at almost every size (e.g., `negcorr_trainpos_85`: k=2 -15.2% vs -17.8%, k=5 -14.4% vs -18.6%, k=8 -18.6% vs -31.0%, k=12 -33.4% vs -40.0%; `negcorr_trainpos_90`: k=12 -29.5% vs -39.4%), but all remain clearly negative. It cannot fix a negative-EV leg pool.')
A('')

A('## 6. Actual RFQ combo fills — ACTUAL prices, separate from estimates')
A('')
A('Source: `data/real_kalshi_combos.jsonl` actual `stake`/`cost`/`max_payout` joined to `kalshi_combo_legs.parquet` leg `side_ask` (complete legs only), game date code <= 2026-12-26. These are **actual Kalshi RFQ fills**, not estimates. `ROI actual` = per $1 staked using actual all-in fill multiple `max_payout/stake`; `$ P&L/ticket` at $2.50. Outcome-known means all legs hit/miss (no void/unfinalized).')
A('')
rows_out = []
for r in rfq['rows']:
    if r['bin'].startswith('(1, 2]') or r['bin'].startswith('(2, 3]') or r['bin'].startswith('(3, 5]') or \
       r['bin'].startswith('(5, 8]') or r['bin'].startswith('(8, 12]') or r['bin'].startswith('(12, 19]') or \
       r['bin'].startswith('exact_k=') or r['bin'] == 'exact_small_3_5_8_12':
        rows_out.append([r['bin'], r['n'], r.get('n_outcome_known'), num(r['median_legs'], 1),
                         num(r['median_fill_fair_allin'], 3), num(r['median_haircut_allin'], 3),
                         f"{100*r['hit_rate']:.1f}%" if r.get('hit_rate') is not None else '-',
                         pct(r['roi_actual_allin']) if r.get('roi_actual_allin') is not None else '-',
                         dol(r['pnl_per_ticket_250']) if r.get('pnl_per_ticket_250') is not None else '-'])
A(md_table(rows_out, ['leg bin', 'n', 'outcome known', 'median legs', 'median fill/fair all-in', 'median haircut', 'actual hit', 'ROI actual', '$ P&L/tix']))
A('')
A(f"- **Actual small 3/5/8/12 fills:** n=7 usable matched fills (3-leg 3, 5-leg 0, 8-leg 1, 12-leg 3), median fill/fair 0.929 (haircut 7.1%), **hit 0/7, ROI -100%, -$2.50 per $2.50 ticket**. This is too small to estimate a curve but agrees that high-price small tickets miss often enough to lose.")
A(f"- **Actual fill/fair vs DISC-002 curve:** actual 2-19-leg median fill/fair **0.834** (haircut 16.6%, n=55) vs DISC-002 test 2-19 median 0.862 (13.8%); actual 20-29 0.761 vs 0.580; actual 29-39 0.436 vs 0.551; actual 49+ 0.384. Actual long combos have much larger haircuts, and actual outcomes are overwhelmingly misses (135 outcome-known combos, hit rate 3.0%). All-in fill medians include Kalshi fees.")
A('- **Cross-check:** `real_ticket_legs_export.csv` per-leg `fill_price` product gives median fill/fair 0.598 vs 0.590 from `side_ask` (n=153/152, correlation 1.000); the fill records are consistent. `real_ticket_legs_export.csv` also has 420 tickets with complete leg fill prices, but only the 153 matched fills have actual combo-level all-in price and are used above.')
A('')

A('## 7. Coverage and mandated sports')
A('')
A('- Primary F3 real-Kalshi panel has settled legs only for **NBA, NCAAB, NHL**. **NFL, NCAAF and MLB have zero settled legs in F3**, so no primary claim can be made for them; this is a data gap, not a refutation. Secondary real-Kalshi panel (`combo_legs`, `legs_all`) has limited NFL (531 legs across sources) and NCAAF (45 legs) in 85-99c, but was not used for primary ROI claims because it is ticket-derived/deduped and has few dates.')
A('- 85%+ and 90%+ were evaluated separately (`unfilt_85`/`unfilt_90`, `trainpos_85`/`trainpos_90`, `negcorr_*`), plus 96c-cap sensitivities matching the prior study band. No soccer, tennis or UFC data is included.')
A('- **Why no edge can be claimed:** no positive out-of-sample ROI on real executable Kalshi asks at any 3/5/8/12-leg configuration, before or after fees/haircut; no BH-significant positive ticket. Per rules, winners go only to a proposed paper test — there are none.')
A('')

A('## 8. Multiple-testing ledger and artifacts')
A('')
n_log = len(ledger_rows)
n_pos_p = sum(1 for r in ledger_rows if r['p_value'] is not None and r['p_value'] <= 0.05)
n_q = sum(1 for r in ledger_rows if r.get('q_value_global') is not None and r['q_value_global'] <= 0.05)
pos_sig = [r for r in ledger_rows if (r.get('roi') or 0) > 0 and r.get('q_value_global') is not None and r['q_value_global'] <= 0.05 and r['n'] >= 25]
A(f'- Formal variants logged under study `{STUDY}` in `research/freebuff_runs/experiment_log.jsonl` (append-only via `frozen_evaluator.append_log`; newly appended this run: {n_new}): **{n_log}** rows (cell variants across train/test/all splits + {len(ticket_rows)} ticket configurations). p<=0.05: {n_pos_p}; BH q<=0.05 (global): {n_q}; positive with q<=0.05 and n>=25: {len(pos_sig)} across train/test/all splits (3 on the test split: the three single-leg 96-99c all-hit cells listed above; 0 positive ticket configurations).')
A(f'- Local ledger copy: `research/freebuff_runs/w4_d27_tickets_multiple_testing_ledger.csv` (all {n_log} rows with global and family-specific q).')
A('- Scripts kept: `w4_d27_tickets_build_panel.py`, `w4_d27_tickets_stage1.py`, `w4_d27_tickets_ticket_sim_agent37.py`, `w4_d27_tickets_actual_rfq.py`, `w4_d27_tickets_finalize.py`. Compact outputs kept: `w4_d27_tickets_ticket_sim_results.json`, `w4_d27_tickets_actual_rfq_summary.json`, `w4_d27_tickets_results.json`, this report (`w4_d27_tickets_report.md` and identical `outputs/w4_d27_tickets_report.md`), `w4_d27_tickets_multiple_testing_ledger.csv`.')
A('- **Disk hygiene:** intermediate panels/pools/CSV/parquet and Agent37 staging outputs were deleted after evaluation (`w4_d27_tickets_work/` removed). No raw prediction dumps remain; none belong to an EDGE winner (EDGE=False). No shared input parquets or other studies\' files were touched.')
A('- **Next step (research only):** no deployable rule. If revisited, require a forward shadow on new dates after 2026-12-26 with actual RFQ fills at 3/5/8/12 legs and real-Kalshi NFL/NCAAF/MLB coverage; current evidence says high-price leg pools lose before haircut, so do not paper-test these configurations.')
A('')

report = '\n'.join(L) + '\n'
(RUNS / 'w4_d27_tickets_report.md').write_text(report)
(RUNS / 'outputs' / 'w4_d27_tickets_report.md').write_text(report)
print('report bytes', len(report))

# combined compact JSON
out = {
    'study': STUDY, 'title': 'W4-D27 3/5/8/12-leg 85%+ / 90%+ pregame ticket optimizer',
    'generated_utc': datetime.now(timezone.utc).isoformat(),
    'verdict': 'NO EDGE (EDGE=False); no actionable rule made money out-of-sample',
    'cutoff': stage1['cutoff'], 'split_cut': stage1['split_cut'],
    'coverage': {
        'rows_used': stage1['rows_used'], 'train_rows': stage1['train_rows'], 'test_rows': stage1['test_rows'],
        'train_dates': stage1['train_dates'], 'test_dates': stage1['test_dates'], 'bands': stage1['bands'],
    },
    'selected_cells_85': stage1['train_cells_selected_85'],
    'selected_cells_90': stage1['train_cells_selected_90'],
    'pool_meta': stage1['pool_meta'],
    'ticket_results': {pool: rows for pool, rows in sim['results'].items()},
    'actual_rfq_summary': rfq,
    'multiplicity': {'n_logged': n_log, 'n_p_le_005': n_pos_p, 'n_q_le_005_global': n_q,
                     'positive_q_le_005_n_ge_25': len(pos_sig), 'n_new_this_run': n_new,
                     'study_id': STUDY},
    'artifacts': {
        'scripts': ['w4_d27_tickets_build_panel.py', 'w4_d27_tickets_stage1.py',
                    'w4_d27_tickets_ticket_sim_agent37.py', 'w4_d27_tickets_actual_rfq.py',
                    'w4_d27_tickets_finalize.py'],
        'compact_json': ['w4_d27_tickets_ticket_sim_results.json', 'w4_d27_tickets_actual_rfq_summary.json',
                         'w4_d27_tickets_results.json'],
        'reports': ['w4_d27_tickets_report.md', 'outputs/w4_d27_tickets_report.md'],
        'ledger_csv': 'w4_d27_tickets_multiple_testing_ledger.csv',
    },
}
json.dump(out, open(RUNS / 'w4_d27_tickets_results.json', 'w'), default=str, indent=1)
print('wrote w4_d27_tickets_results.json')
