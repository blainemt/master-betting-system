#!/usr/bin/env python3
"""Build consolidated report/JSON/ledger for FBQ-FS-20261229-1846-0141 (local, light)."""
import json, subprocess
from pathlib import Path
import pandas as pd

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/fbq_fs_20261229_1846_0141_work'
SRC = WORK / 'agent37_out/000/output/result.json'
OUT_MD = ROOT / 'research/freebuff_runs/FBQ-FS-20261229-1846-0141_1q_1h_mispricing_report.md'
OUT_JSON = ROOT / 'research/freebuff_runs/FBQ-FS-20261229-1846-0141_1q_1h_mispricing_results.json'
OUT_CSV = ROOT / 'research/freebuff_runs/FBQ-FS-20261229-1846-0141_1q_1h_mispricing_multiple_testing_ledger.csv'

for p in (OUT_MD, OUT_JSON, OUT_CSV):
    if p.exists():
        raise SystemExit(f'NO-OVERWRITE GUARD: {p} exists')
    r = subprocess.run(['git', 'ls-files', '--error-unmatch', str(p.relative_to(ROOT))],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode == 0:
        raise SystemExit(f'NO-OVERWRITE GUARD: {p} is git-tracked')

d = json.loads(SRC.read_text())
led = pd.DataFrame(d['ledger_rows'])
formal = led[led['in_primary_bh'] == True].copy()
repro = d['primary_85_90_reproduction']

# add compute metadata
d['compute'] = dict(
    plane='Agent37 Tier 2 batch 08b53e5107a04b72968b839e80b9e085',
    resources='4 vCPU / 8 GB RAM',
    job_seconds=60.593, runtime_seconds=91.709,
    estimated_cost_usd=0.00063562,
    local_python='report formatting only (<512 MB)',
    first_attempt_note='Initial batch 088d1acb67d14a21b0d1e17521179413 failed on missing pyarrow; rerun with pyarrow succeeded.',
)
d['method_notes'] = dict(
    r1_sigma_note=(
        'Train-only median split of absolute ladder-implied sigma: sigma drifted lower after the '
        'train period (1H TOTAL OOS high-n=6 NO / 10 YES; 1Q TOTAL OOS high-n=0 both sides), so '
        'the high-sigma cells failed the predeclared n>=30 OOS filter. 8 of 12 possible cells passed.'),
    r2_spacing_note=(
        'Train-only median split of adjacent-strike spacing: train medians were 2.0 (NBA) and 1.0 '
        '(NHL 1P TOTAL), and nearly all OOS legs had spacing >= threshold, so the wide cell '
        'degenerated to the base 85-90 cell (e.g. NBA 1H TEAMTOTAL YES spacing_wide n=265 equals '
        'base n=265); narrow cells had <30 OOS legs. 7 of 16 possible cells passed.'),
    r4_note='7 of 10 possible cells passed the n>=30/dates>=6 OOS filter.',
    r5_note='3 of 5 newly covered boundary near-miss cells passed the OOS filter.',
)

OUT_JSON.write_text(json.dumps(d, indent=1))
pd.DataFrame(d['ledger_rows']).to_csv(OUT_CSV, index=False)

def pct(x):
    return 'n/a' if x is None or pd.isna(x) else f'{x*100:.2f}%'
def num(x, n=2):
    return 'n/a' if x is None or pd.isna(x) else f'{x:.{n}f}'

L = []
A = L.append
A('# FBQ-FS-20261229-1846-0141 — 1q 1h mispricing (ALL sports): new walk-forward variants, near-miss lines and inverse side\n')
A('**Verdict: NO DEPLOYABLE EDGE (WATCH only).** `EDGE=False`, `DEPLOYABLE_FIX=False`.')
A('Research only. No orders, bets, trading APIs, live-model edits, DB writes, or git commit/push.\n')

A('## 1. Hypothesis, audit rows and new predeclared variants')
A('- Family `1q_1h_mispricing` (ledger name `1q_1h_period_markets`); best prior variant '
  '`NBA 1H TEAMTOTAL YES 85-90c (MA-01)`. Prior runs (1733-0021, 2322-0045 v1/v2, 0502-0054, '
  '1534-0093, 1715-0117, 1749-0126) tested price bands 70-97c, pooled cells, adjacent strikes, '
  'opening full-game line context, parity, rest, tip slot/weekend, variance-scaling ratio, '
  'team-sum basis, open share, half-split skew, team-total ratio skew, period-sum vs opener, '
  'ladder width, home/away, strike gap, market-vs-model, ladder distance, and near-miss bands.')
A('- **6 untested audit rows** in the family: FBQ-296 (NFL pre-kickoff), FBQ-336 (multi-stream '
  'escape), FBQ-381 (live Q3/Q4 blowout), FBQ-516 (early-period non-sqrt(t) variance scaling), '
  'FBQ-537 and SCOUT-399 (live 1H->2H). These need live in-game capture or NFL props not present '
  'in the frozen pregame period panel; out of scope. This run extends the pregame period-market '
  'branch with new context variants.')
A('- **New predeclared real-ask variants (37 cells passed the predeclared min-n filter, from 55 possible):**')
A('  - **R1_implied_sigma_level (8):** 85-90c legs split by train-median absolute same-game '
  'ladder-implied sigma (volatility level; prior P3 tested only the sigma ratio residual) on '
  'NBA 1H TEAMTOTAL, NBA 1H TOTAL and NBA 1Q TOTAL, both sides.')
A('  - **R2_rung_spacing (7):** 85-90c legs split by train-median adjacent-strike spacing of the '
  'same-game period ladder (granularity; prior Q4 tested quoted bid-ask width) on NBA 1H '
  'TEAMTOTAL, NBA 1H TOTAL, NBA 1Q TOTAL and NHL 1P TOTAL, both sides.')
A('  - **R3_nba_spread_open_ctx (12):** NBA 1H/1Q SPREAD NO 85-90c split by train-median opening '
  'full-game total, opening spread magnitude, and favourite/underdog team role (prior N5 context '
  'tested TOTAL/TEAMTOTAL only, not SPREAD).')
A('  - **R4_nhl_full_game_ctx (7):** NHL 1P TOTAL YES and NHL 1P SPREAD NO 85-90c split by '
  'opening full-game total, spread magnitude and team role (prior context joins were NBA-only).')
A('  - **R5_nearmiss_spread_nhl (3):** newly covered boundary near-miss cells on NBA 1H/1Q '
  'SPREAD NO 90-92 and NHL 1P SPREAD NO 90-92 (5 possible; 2 failed min-n OOS).')
A('- Data limitation persists: the frozen Kalshi panel has `KXNBA1HTEAMTOTAL` (7,179 rows) but '
  '**no `KXNBA1QTEAMTOTAL` family** (0 rows); 1Q is tested via `KXNBA1QTOTAL` as the early-period '
  'proxy. This is a genuine data gap, not a silent substitution.\n')

A('## 2. Data, leakage and guardrails')
dd = d['data']
A(f"- Source: real Kalshi pre-tip top-of-book quotes (`periods/snapshots.json` + `mk_*.json`, "
  f"read-only): **{dd['panel_rows']:,} raw ticker rows, {dd['panel_et_dates']} ET dates "
  f"({dd['panel_date_min']}..{dd['panel_date_max']})**; {dd['spread_le_5c_rows']:,} rows after "
  f"bid-ask <=5c filter; {dd['early_legs']:,} early-period two-side legs "
  f"({dd['early_legs_85_90']:,} at 85-90c).")
A(f"- ET slate date derived from `tip_ts` UTC -> `America/New_York` for all legs; loader-date "
  f"match share = {d['guardrails']['et_tip_vs_loader_date_match_share']*100:.1f}%; no raw UTC slicing.")
jd = dd['full_game_join']
A(f"- Full-game context uses **opening consensus lines only** (`consensus_games.parquet`): "
  f"NBA join {jd['NBA']['n_games_joined']}/{jd['NBA']['n_games']} games "
  f"({jd['NBA']['join_share']*100:.1f}%); NHL join {jd['NHL']['n_games_joined']}/{jd['NHL']['n_games']} "
  f"({jd['NHL']['join_share']*100:.0f}%). Opening lines only; no closing-line information.")
cd = d['context_diag']
A(f"- Context coverage across {cd['total_legs']:,} legs: opening-line context {cd['open_total_ctx_nonnull']:,}; "
  f"ladder-implied sigma {cd['implied_sigma_nonnull']:,}; rung spacing {cd['rung_spacing_nonnull']:,}; "
  f"{cd['n_full_game_context']} games with full-game metadata.")
A("- Max date 2026-12-26; Nov 28-29 excluded (rows after filter = 0); `quote_ts < tip_ts` true for "
  "100% of rows; `0 < bid <= ask < 1` true for 100% of rows; spread <=5c filter applied.")
A("- Real asks/bids only; no `translated_main_fair`/zero-vig synthetic asks; exact Kalshi taker fee "
  "`ceil(0.07*p*(1-p)*100)/100`; no maker-priced ROI/EDGE claim (taker ROI only, so no maker-fill "
  "simulator claim is made).")
A("- 3 expanding ET-date OOS folds: F1 train<=11-30 / test 12-01..12-10; F2 train<=12-10 / "
  "test 12-11..12-18; F3 train<=12-18 / test 12-19..12-26 (24 OOS ET dates total; no single-date artifact).")
A("- All split thresholds fitted on train dates <=2026-11-30 only. Train medians (R1 sigma): "
  "1H TEAMTOTAL NO 8.303 (n=54), YES 8.235 (n=34); 1H TOTAL NO 12.456 (n=183), YES 12.402 (n=190); "
  "1Q TOTAL NO 8.809 (n=127), YES 8.797 (n=123). R2 spacing medians: 2.0 (NBA markets), 1.0 "
  "(NHL 1P TOTAL YES). R3 opening-line medians (both 1H/1Q SPREAD NO): open_total 225.5, "
  "open_spread_size 5.5. R4 NHL medians: 1P TOTAL YES open_total 6.5, open_spread_size 1.5; "
  "1P SPREAD NO open_total 6.5 (n=59), open_spread_size 1.5.\n")

A('## 3. Out-of-sample results — new predeclared variants (real asks, exact taker fee)')
A('Top new variants by OOS ROI (all 37 formal variants in the ledger; none BH-significant):')
A('| family | variant | n_oos | dates | mean ask | hit | hit−ask pp | OOS ROI | date t | game t | BH q | exact-inverse ROI | inverse hit |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
for r in d['top_new_oos'][:15]:
    A(f"| {r['family']} | {r['variant']} | {r['n_oos']} | {r['dates_oos']} | {r['mean_price']:.3f} | "
      f"{r['hit']:.4f} | {r['hit_minus_price_pp']:+.2f} | {r['roi_oos']*100:+.2f}% | {r['t_oos']:+.2f} | "
      f"{r['game_t_oos']:+.2f} | {num(r['bh_q'],3)} | {r['inv_roi']*100:+.2f}% | {r['inv_hit']:.4f} |")
fm = formal.groupby('phase').agg(n=('variant','size'), mean_roi=('roi_oos','mean'),
                                 pos=('roi_oos', lambda x: int((x>0).sum())),
                                 mean_inv=('inv_roi','mean'))
A('')
A('- **All 37 formal new variants:** mean OOS ROI **-1.76%**, 11/37 positive; '
  '**BH q<=0.05: 0 of 37**; **certified gate-pass rows: 0**.')
for ph, row in fm.iterrows():
    A(f"  - {ph}: {int(row['n'])} cells, mean OOS ROI {row['mean_roi']*100:+.2f}%, "
      f"{int(row['pos'])} positive, mean exact-inverse ROI {row['mean_inv']*100:+.2f}%.")
A('- **Best cells are small/fragile and fail the certification gate:**')
A('  - `NHL|1P|SPREAD|85-90|NO|opentotal_high`: OOS n=61 / 20 dates, mean ask 0.875, hit 0.9508 '
  '(+7.54pp), ROI **+7.39%**, date t=1.92, game t=2.17, BH q=0.433, train n=39 ROI -7.73% '
  '(negative train ROI), folds 3/3 positive, exact inverse ROI -68.09%.')
A('  - `NBA|1H|TEAMTOTAL|85-90|YES|sigma_high`: OOS n=76 / 18 dates, mean ask 0.870, hit 0.9079 '
  '(+3.75pp), ROI **+3.12%**, date t=2.50, game t=1.47, BH q=0.424, train n=17 ROI +0.74%, '
  'folds 2/3 positive, exact inverse ROI -46.28%.')
A('  - `NBA|1H|SPREAD|85-90|NO|opentotal_high`: OOS n=156 / 21 dates, hit 0.9038 (+3.29pp), '
  'ROI **+2.60%**, date t=1.97, game t=0.47, BH q=0.433, train ROI -1.59%, exact inverse ROI -38.30%.')
A('- **Feature drift / degeneracy (important method note):**')
A('  - R1 absolute sigma drifted lower after the train period (1H TOTAL OOS high-n=6 NO / 10 YES; '
  '1Q TOTAL OOS high-n=0 both sides), so the high-sigma cells failed the predeclared n>=30 OOS '
  'filter; 8 of 12 possible cells passed. This is not a usable OOS condition.')
A('  - R2 train spacing medians (2.0 NBA, 1.0 NHL) were below nearly all OOS legs, so the wide '
  'cell degenerates to the base 85-90 cell (e.g. NBA 1H TEAMTOTAL YES spacing_wide n=265 equals '
  'base n=265, ROI +2.32%) and narrow cells had <30 OOS legs; 7 of 16 possible cells passed.\n')

A('## 4. Primary 85-90c reproduction and MA-01 benchmark (real asks, exact fee)')
A('| variant | n_oos | dates | mean ask | hit | hit−ask pp | OOS ROI | date t | cons. BH q | exact-inverse ROI | inverse hit |')
A('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
for r in repro:
    A(f"| {r['variant']} | {r['n_oos']} | {r['dates_oos']} | {r['mean_price']:.3f} | {r['hit']:.4f} | "
      f"{r['hit_minus_price_pp']:+.2f} | {r['roi_oos']*100:+.2f}% | {r['t_oos']:+.2f} | "
      f"{num(r['bh_q_conservative_all'],3)} | {r['inv_roi']*100:+.2f}% | {r['inv_hit']:.4f} |")
A('')
A('- **MA-01 reproduction** (`NBA|1H|TEAMTOTAL|85-90|YES`): OOS n=265, 24 dates, mean ask 0.8714, '
  'hit 0.9019 (+3.05pp), ROI **+2.32%**, date t=-0.55, game t=+1.35, train n=40 ROI +5.74%, '
  'folds 3/3 positive, exact inverse ROI -41.04% (inverse hit 0.0981). This reproduces prior runs; '
  'not certified.')
A('- New SPREAD/NHL 85-90 cells are all negative or flat OOS: NBA 1H SPREAD NO -0.20% (t +0.64), '
  'NBA 1Q SPREAD NO -1.88% (t +0.29), NHL 1P SPREAD NO -1.54% (t -1.30), NHL 1P TOTAL YES -7.31% '
  '(t -1.16). No 85-90 cell is significant after BH.\n')

A('## 5. Near-miss lines, exact inverse side and walk-forward selector')
ns = d['near_miss_and_inverse']
A("- **Boundary near-miss reproduction** (bands 80-85, 82-85, 90-92, 92-95 across all early markets/sides): "
  f"{ns['n_nearmiss_cells']} cells; mean OOS ROI **{ns['mean_oos_roi']*100:+.2f}%** "
  f"({ns['n_positive']}/{ns['n_nearmiss_cells']} positive); mean exact-inverse OOS ROI "
  f"**{ns['mean_exact_inverse_roi']*100:+.2f}%**.")
A('Top near-miss cells:')
A('| variant | n_oos | dates | mean ask | hit | hit−ask pp | OOS ROI | date t | exact-inverse ROI | inverse hit |')
A('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
nm = led[led['family'] == 'boundary_nearmiss_repro'].sort_values('roi_oos', ascending=False)
for r in nm.head(6).itertuples():
    A(f"| {r.variant} | {r.n_oos} | {r.dates_oos} | {r.mean_price:.3f} | {r.hit:.4f} | "
      f"{r.hit_minus_price_pp:+.2f} | {r.roi_oos*100:+.2f}% | {r.t_oos:+.2f} | "
      f"{r.inv_roi*100:+.2f}% | {r.inv_hit:.4f} |")
A('')
A('- New R5 boundary cells: `NBA|1Q|SPREAD|90-92|NO` +0.29% (n=133, t=1.39, BH q=0.829, inverse '
  '-33.89%); `NHL|1P|SPREAD|90-92|NO` -2.72% (n=73, inverse -10.71%); `NBA|1H|SPREAD|90-92|NO` '
  '-2.94% (n=188, inverse -8.50%). None certify.')
A('- **Exact same-ticker inverse** (YES at ask p <-> NO at 1-bid on the same contract) is strongly '
  'negative in nearly every cell because it pays the spread plus a second taker fee plus fee drag; '
  'any high-vs-inverse gap is a price-band/vig effect, not a two-way mispricing.')
A('- **Strict walk-forward train-only top-8 near-miss selector on the boundary grid:**')
for r in d['selector_folds']:
    A(f"  - {r['fold']}: n={r['n_oos']} ({r['dates_oos']} dates), OOS ROI {r['roi_oos']*100:+.2f}% "
      f"(t={r['t_oos']:+.2f}), exact-inverse ROI {r['inv_roi']*100:+.2f}%.")
A('  Train-selected cells were negative/flat in 2 of 3 folds, confirming the hindsight-selection trap.\n')

A('## 6. Calibration (OOS pooled early legs, exact ask/bid)')
A('| side | band | n | mean price | hit | hit−price pp | ROI post-fee | Brier |')
A('|---|---|---:|---:|---:|---:|---:|---:|')
for c in d['calibration_oos']:
    A(f"| {c['side']} | {c['band']} | {c['n']} | {c['mean_price']:.3f} | {c['hit']:.4f} | "
      f"{c['hit_minus_price_pp']:+.2f} | {c['roi_post_fee']*100:+.2f}% | {c['brier']:.4f} |")
A('')
A('YES legs show small positive hit-minus-price gaps at 70-80c and 90-95c but turn negative after '
  'fees/spread in 80-87c; NO legs are negative across every band (fee/spread drag).\n')

A('## 7. Leakage and validation checks')
A('- [x] No protected DB opened (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, any `-wal/-shm`).')
A('- [x] ET slate dates derived from `tip_ts` UTC -> `America/New_York`; no raw UTC slicing. '
  f"Loader-date match = {d['guardrails']['et_tip_vs_loader_date_match_share']*100:.1f}%.")
A('- [x] All rows satisfy `quote_ts < tip_ts` (True) and `0 < bid <= ask < 1` (True); spread <=5c applied.')
A('- [x] Max date 2026-12-26; Nov 28-29 rows = 0; no future fitting data.')
A('- [x] Full-game context uses opening consensus lines only; no closing lines enter selection.')
A('- [x] All split thresholds and selector rankings fitted on train dates <=2026-11-30 only.')
A('- [x] Real Kalshi asks/bids only; `synthetic_ask_used=False`; no `translated_main_fair`/zero-vig asks.')
A('- [x] No maker-priced ROI/EDGE claim (taker fee only; maker adverse-selection simulator not claimed).')
A('- [x] Every tested variant is listed in the ledger; primary BH over the 37 new formal variants '
  'and conservative BH over all 77 ledger rows both show 0 hits at q<=0.05.')
A('- [x] No-overwrite guard checked: all target output paths absent/untracked in git before write; '
  'prior 1q/1h reports and ledgers were not modified.')
A('- [x] Disk hygiene: no raw prediction CSV/parquet dumps were created; only compact JSON, ledger CSV, '
  'report MD, study/build scripts, and Agent37 logs remain; copied Agent37 input bundle removed after the run.\n')

A('## 8. Compute')
cm = d['compute']
A(f"- Full scan ran on Agent37 Tier 2 (`agent37_runner.py run-batch`, 4 vCPU / 8 GB), batch "
  f"`{cm['plane'].split()[-1]}`, job {cm['job_seconds']} s, runtime {cm['runtime_seconds']} s, "
  f"estimated cost ${cm['estimated_cost_usd']:.6f}; local Python only formatted this report. "
  f"({cm['first_attempt_note']})")
A('- Multiple-testing ledger: 77 rows = 37 formal new variants (R1-R5) + 10 base 85-90 reproduction '
  'cells + 27 boundary near-miss reproduction cells + 3 walk-forward selector folds.\n')

A('## 9. Disposition and files')
A('- **Disposition**: No variant promoted. Read-only research artifact. Keep MA-01 '
  '(`NBA 1H TEAMTOTAL YES 85-90c`) as WATCH forward-shadow only on ET dates after 2026-12-26 with '
  'pre-registered BH across the full grid; never quote full-sample ROI without OOS folds and the '
  'exact-inverse side. The family already has dreamer verdict NO EDGE / retired dead-end; this run '
  'adds no certified evidence to change that.')
A('- `research/freebuff_runs/FBQ-FS-20261229-1846-0141_1q_1h_mispricing_report.md` (this report)')
A('- `research/freebuff_runs/FBQ-FS-20261229-1846-0141_1q_1h_mispricing_results.json` (consolidated results)')
A('- `research/freebuff_runs/FBQ-FS-20261229-1846-0141_1q_1h_mispricing_multiple_testing_ledger.csv` (all 77 variants)')
A('- `research/freebuff_runs/fbq_fs_20261229_1846_0141_work/` (study script, report builder, Agent37 outputs/run log)')

OUT_MD.write_text('\n'.join(L) + '\n')
print('WROTE', OUT_MD, OUT_JSON, OUT_CSV)
