#!/usr/bin/env python3
"""Generate FBQ-053 markdown report from the saved JSON (no invented numbers)."""
import json, math

j = json.load(open('fbq053_line_placement_count_discreteness.json'))
cells = j['cells']
key = j['key_pooled_rows']


def f(x, d=4, pct=False, sign=False):
    if x is None:
        return 'NA'
    try:
        v = float(x)
    except Exception:
        return 'NA'
    if not math.isfinite(v):
        return 'NA'
    if pct:
        v *= 100.0
    return f'{v:+.{d}f}' if sign else f'{v:.{d}f}'


def pp(x, d=2):
    return 'NA' if x is None else f'{float(x)*100:+.{d}f}'


def cipp(ci, d=2):
    if not ci or ci[0] is None or ci[1] is None:
        return 'NA'
    return f'[{float(ci[0])*100:+.{d}f}, {float(ci[1])*100:+.{d}f}]'


def cinum(ci, d=5):
    if not ci or ci[0] is None or ci[1] is None:
        return 'NA'
    return f'[{float(ci[0]):+.{d}f}, {float(ci[1]):+.{d}f}]'


def cell(stat, period, bucket):
    for x in cells:
        if x.get('stat_id') == stat and x.get('period') == period and x.get('bucket') == bucket:
            return x
    return None


def fwd_pool(bucket):
    for e in j['forward_dec2026']:
        if 'pooled_summary' in e and e['pooled_summary'].get('bucket') == bucket:
            return e['pooled_summary']
    return None


L = []
L.append('# FBQ-053: Line-placement regime: count-pmf discreteness and prop mispricing')
L.append('')
L.append('## Hypothesis')
L.append('Books that use continuous/normal approximations misprice half-point lines adjacent to a high-mass integer of a low-count pmf. Calibration error and main-line under-bias should concentrate in a predictable discreteness regime (high pmf mass at the integers bracketing the line), while high-count points (NBA PTS) are a placebo. Coherent ZINB/Hurdle pmfs (FBQ-023/035) quantify the mass; FBQ-011/021 found persistent main-line under-bias.')
L.append('')
L.append('## Data and fixed split')
L.append('- NBA main-line props: `fs_nba_base.parquet`, stats AST/REB/3PT/PTS, 2023-24..2025-26; fair = `nv_over` (vig-free consensus over prob), over/under best-book implied prices = `best_po`/`best_pu` (book proxy).')
L.append('- NFL receptions and NHL SOG/points main-line (`alt_dist==0`) props: `fs_parlay_legs.parquet` (`book_contract`; vig-inclusive `ask` price proxy, vig-free `fair`).')
L.append('- NHL 2026-27 YTD fold: `fs_nhl_contracts_features.parquet` (2026-10-07..2026-10-20, deduplicated to main line by most books then closest to 50/50; `market_p` fair, `over_decimal`/`under_decimal` book implied prices).')
L.append('- Secondary forward check: `fs_parlay_forward_legs.parquet` (`price_source=kalshi_ask`), Dec 1-16 2026 only, zero refit.')
L.append('- Excluded from all fitting: 2026-11-28 and 2026-11-29. Strict season walk-forward; zero `gid` overlap between train and test in every fold.')
L.append('- Pregame features only. Same-game leakage columns (`actual`, `over`, `hit`, `t_blowout_game`, `t_garbage_game`, etc.) are never features; `f_p_model`/`f_p_market` were not used.')
L.append('')
L.append('## Folds and sample sizes')
L.append('| stat | test season | train seasons | n_train | n_test |')
L.append('|---|---|---|---:|---:|')
for fi in j['folds']:
    L.append(f"| {fi['stat_id']} | {fi['test_season']} | {', '.join(fi['train_seasons'])} | {fi['n_train']} | {fi['n_test']} |")
L.append('')
L.append('## Method')
L.append('- Per fold and stat, fit NB2 mean/dispersion regressions with ZINB and Hurdle zero parts (copied FBQ-023/035 code; pregame features; anchor = rolling mean count). Primary model per FBQ-023 mapping: Hurdle for NBA PTS, ZINB for other props. Both pmfs are stored.')
L.append('- Per test row compute pmf mass at the two integers bracketing the count threshold (`m_floor` + `m_ceil`; for half-point lines floor/ceil, for integer Kalshi strike lines floor and floor+1), pmf over probability `P(Y > line)`, and a normal-approximation over probability from the same pmf mean/sd.')
L.append('- Regime buckets: tertiles (low/mid/high) of adjacency mass, cutpoints estimated on each train fold only. High-minus-low contrasts use cluster bootstrap.')
L.append('- PMF-minus-market correction: 2-feature logistic blend of logit(market fair) and logit(pmf over prob), fitted on train fold rows only, applied OOS. `p_gap = market + (pmf - normal)` is also stored.')
L.append('- Statistics: 1,000-draw game-clustered (`gid`) and date-clustered bootstrap 95% CIs and p-values; ROI uses exact Kalshi taker fee `ceil(7*a*(1-a))/100` per $1-face contract and `ROI=sum(y-a-fee)/sum(a+fee)`. Historical prices are book/proxy implied probabilities, labelled proxies.')
L.append('- Multiplicity: Benjamini-Hochberg and Holm over every bootstrap test run (primary + per-stat + pooled + contrasts + forward), counting both game- and date-cluster p-values.')
L.append('- Headline canonical slices were logged through `frozen_evaluator.py eval` (23 variants) and checked with `blind_recompute.py`.')
L.append('')
L.append('## Results: pooled low-count OOS by adjacency-mass bucket')
L.append('Sign of `hit - fair`: negative means the vig-free market over probability exceeds the realized over rate (equivalently the under side is under-bias/underpriced by +abs(pp), consistent with parent FBQ-011/021).')
L.append('')
L.append('| bucket | n | hit | mean fair over | hit-fair pp | CI game (pp) | CI date (pp) | Brier mkt | Brier pmf | Brier corr | dBrier corr | CI game | CI date | BH q | ROI all post-fee | ROI CI game | ROI edge>=2pp (n) |')
L.append('|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|---|---:|---|---:|---|')
for bkn in ['all', 'low', 'mid', 'high']:
    r = cell('LOWCOUNT', 'pooled', bkn)
    if not r:
        continue
    L.append(f"| {bkn} | {r['n']} | {f(r['hit_rate'])} | {f(r['mean_p_market'])} | {pp(r['under_bias'])} | {cipp(r['under_bias_ci_game'])} | {cipp(r['under_bias_ci_date'])} | {f(r['brier_market'],5)} | {f(r['brier_model'],5)} | {f(r['brier_corr'],5)} | {f(r['brier_diff_corr'],5,True)} | {cinum(r['brier_diff_corr_ci_game'])} | {cinum(r['brier_diff_corr_ci_date'])} | {f(r.get('brier_diff_corr_q_bh'),4)} | {f(r['roi_all'],4,True)} | {cipp(r['roi_all_ci_game'])} | {f(r['roi_sel'],4,True) if r.get('roi_sel') is not None else 'NA'} ({r.get('n_sel',0)}) |")
cx = cell('LOWCOUNT', 'pooled', 'high_minus_low')
L.append('')
L.append(f"High-minus-low pooled contrast: hit-fair difference {pp(cx['under_bias_contrast'])} pp (game CI {cipp(cx.get('under_bias_contrast_ci_game'))}, p={f(cx.get('under_bias_contrast_p_game'),3)}); dBrier corr difference {f(cx['brier_diff_corr_contrast'],5,True)} (CI {cinum(cx.get('brier_diff_corr_contrast_ci_game'))}, p={f(cx.get('brier_diff_corr_contrast_p_game'),3)}).")
L.append('')
L.append('### Per-season low-count pooled tables')
for per in ['2024-25', '2025-26', '2026-27']:
    L.append('')
    L.append(f'**{per}**')
    L.append('| bucket | n | hit | mean fair | hit-fair pp | CI game | CI date | Brier mkt | Brier corr | dBrier corr | CI game | BH q | ROI all | ROI edge>=2pp (n) |')
    L.append('|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|---:|---:|---|')
    for bkn in ['all', 'low', 'mid', 'high']:
        r = cell('LOWCOUNT', per, bkn)
        if not r:
            continue
        L.append(f"| {bkn} | {r['n']} | {f(r['hit_rate'])} | {f(r['mean_p_market'])} | {pp(r['under_bias'])} | {cipp(r['under_bias_ci_game'])} | {cipp(r['under_bias_ci_date'])} | {f(r['brier_market'],5)} | {f(r['brier_corr'],5)} | {f(r['brier_diff_corr'],5,True)} | {cinum(r['brier_diff_corr_ci_game'])} | {f(r.get('brier_diff_corr_q_bh'),4)} | {f(r['roi_all'],4,True)} | {f(r['roi_sel'],4,True) if r.get('roi_sel') is not None else 'NA'} ({r.get('n_sel',0)}) |")
L.append('')
L.append('### Per-stat pooled OOS (all / high / low)')
L.append('| stat | bucket | n | hit | mean fair | hit-fair pp | CI game | CI date | Brier mkt | Brier pmf | Brier corr | dBrier corr | CI game | CI date | BH q | ROI all post-fee | ROI CI game | ROI edge>=2pp (n) |')
L.append('|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|---|---:|---|---:|---|')
for r in key:
    if r.get('stat_id') == 'LOWCOUNT' or r.get('bucket') not in ('all', 'high', 'low'):
        continue
    L.append(f"| {r['stat_id']} | {r['bucket']} | {r['n']} | {f(r['hit_rate'])} | {f(r['mean_p_market'])} | {pp(r['under_bias'])} | {cipp(r['under_bias_ci_game'])} | {cipp(r['under_bias_ci_date'])} | {f(r['brier_market'],5)} | {f(r['brier_model'],5)} | {f(r['brier_corr'],5)} | {f(r['brier_diff_corr'],5,True)} | {cinum(r['brier_diff_corr_ci_game'])} | {cinum(r['brier_diff_corr_ci_date'])} | {f(r.get('brier_diff_corr_q_bh'),4)} | {f(r['roi_all'],4,True)} | {cipp(r['roi_all_ci_game'])} | {f(r['roi_sel'],4,True) if r.get('roi_sel') is not None else 'NA'} ({r.get('n_sel',0)}) |")
L.append('')
pts = [r for r in key if r['stat_id'] == 'NBA_pts' and r['bucket'] == 'high'][0]
L.append(f"PTS placebo pooled high bucket: n={pts['n']}, hit-fair {pp(pts['under_bias'])} pp CI {cipp(pts['under_bias_ci_game'])}, dBrier corr {f(pts['brier_diff_corr'],5,True)} CI {cinum(pts['brier_diff_corr_ci_game'])} (q={f(pts.get('brier_diff_corr_q_bh'),4)}), ROI all {f(pts['roi_all'],4,True)}.")
L.append('')
L.append('### Per-stat per-season high-adjacency bucket')
L.append('| stat | season | n | hit-fair pp | CI game | Brier mkt | Brier corr | dBrier corr | CI game | BH q | ROI all post-fee |')
L.append('|---|---|---:|---:|---|---:|---:|---:|---|---:|---:|')
for r in cells:
    if r.get('stat_id') == 'LOWCOUNT' or r.get('bucket') != 'high' or r.get('period') not in ['2024-25', '2025-26', '2026-27']:
        continue
    L.append(f"| {r['stat_id']} | {r['period']} | {r['n']} | {pp(r['under_bias'])} | {cipp(r['under_bias_ci_game'])} | {f(r['brier_market'],5)} | {f(r['brier_corr'],5)} | {f(r['brier_diff_corr'],5,True)} | {cinum(r['brier_diff_corr_ci_game'])} | {f(r.get('brier_diff_corr_q_bh'),4)} | {f(r['roi_all'],4,True)} |")
L.append('')
L.append('## Dec 2026 forward sanity check (zero refit, Kalshi asks)')
L.append('Zero-refit market-anchored NB2 shape model: train-only dispersion alpha, logistic blend and bucket cutpoints from 2023-24..2025-26; Dec 1-16 2026 rows only. Kalshi integer strike lines bracket floor(line) and floor(line)+1. NHL SOG and NFL receptions have no Dec 2026 forward rows in the panel. Positive `hit-fair` below means over-equivalent realized rate exceeds fair over prob (over underpriced).')
L.append('')
L.append('| stat/group | bucket | n | hit | mean fair | hit-fair pp | CI game | Brier mkt | Brier corr | dBrier corr | CI game | ROI selected post-fee | n_sel | ROI CI game |')
L.append('|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---|')
for e in j['forward_dec2026']:
    if 'rows' in e:
        for r in e['rows']:
            L.append(f"| {e['stat_id']} | {r['bucket']} | {r['n']} | {f(r['hit_rate'])} | {f(r['mean_p_market'])} | {pp(r['under_bias'])} | {cipp(r.get('under_bias_ci_game'))} | {f(r['brier_market'],5)} | {f(r['brier_corr'],5)} | {f(r['brier_diff_corr'],5,True)} | {cinum(r.get('brier_diff_corr_ci_game'))} | {f(r['roi_sel'],4,True) if r.get('roi_sel') is not None else 'NA'} | {r.get('roi_sel_n',0)} | {cipp(r.get('roi_sel_ci_game'))} |")
    else:
        rr = e['pooled_summary']
        L.append(f"| LOWCOUNT_FWD | {rr['bucket']} | {rr['n']} | {f(rr['hit_rate'])} | {f(rr['mean_p_market'])} | {pp(rr['under_bias'])} | {cipp(rr.get('under_bias_ci_game'))} | {f(rr['brier_market'],5)} | {f(rr['brier_corr'],5)} | {f(rr['brier_diff_corr'],5,True)} | {cinum(rr.get('brier_diff_corr_ci_game'))} | {f(rr['roi_sel'],4,True) if rr.get('roi_sel') is not None else 'NA'} | {rr.get('roi_sel_n',0)} | {cipp(rr.get('roi_sel_ci_game'))} |")
L.append('')
L.append('## Multiplicity, frozen evaluation and blind recompute')
n_bh = sum(1 for t in j['multiplicity']['tests'] if t.get('q_bh') is not None and t['q_bh'] <= 0.05)
n_holm = sum(1 for t in j['multiplicity']['tests'] if t.get('q_holm') is not None and t['q_holm'] <= 0.05)
L.append(f"- Own all-tests BH/Holm table: {j['multiplicity']['n_tests']} bootstrap tests recorded (every metric x cluster type x cell, including forward and contrasts). BH q<=0.05: {n_bh} tests; Holm q<=0.05: {n_holm} tests (Holm minimum achievable p is about 0.001 with 1,000 bootstrap draws, below 0.05/2920).")
hlv = j['frozen_evaluator_variants'].get('headline_lowcount_high_over', {})
fwv = j['frozen_evaluator_variants'].get('fwd_dec_lowcount_high', {})
L.append(f"- 23 variants logged via `frozen_evaluator.py eval` (status discard). Headline `headline_lowcount_high_over`: n={hlv.get('n')}, Brier skill vs best-book ask {f(hlv.get('brier_skill_vs_market'),5)}, post-fee ROI {f(hlv.get('roi_post_fee'),4,True)} (p={f(hlv.get('p_value_roi_post_fee_le0'),3)}). Forward `fwd_dec_lowcount_high`: n={fwv.get('n')}, post-fee ROI {f(fwv.get('roi_post_fee'),4,True)}.")
br = j['blind_recompute']
L.append(f"- Blind recompute on headline slice `fbq053_eval/headline_lowcount_high_over.csv` with claims path `blind_headline_claim`: result `{br.get('result')}`, split status `{br.get('split',{}).get('status')}`. Claims: n={j['blind_headline_claim'].get('n')}, brier_model={f(j['blind_headline_claim'].get('brier_model'),6)}, brier_market={f(j['blind_headline_claim'].get('brier_market'),6)}, roi_post_fee={f(j['blind_headline_claim'].get('roi_post_fee'),5)}.")
L.append('')
L.append('## Verdict')
L.append('**NO EDGE**.')
ca = cell('LOWCOUNT', 'pooled', 'all'); ch = cell('LOWCOUNT', 'pooled', 'high'); cl = cell('LOWCOUNT', 'pooled', 'low'); cm = cell('LOWCOUNT', 'pooled', 'mid')
L.append(f"- Main-line calibration gap (`hit - fair_over`) is real and negative overall: pooled low-count all buckets {pp(ca['under_bias'])} pp (game CI {cipp(ca['under_bias_ci_game'])}, date CI {cipp(ca['under_bias_ci_date'])}, BH q={f(ca.get('under_bias_q_bh'),4)}), i.e. under-side under-bias of about +{abs(float(ca['under_bias'])*100):.2f} pp, consistent with FBQ-011/021. But it does not concentrate in the high-adjacency discreteness regime: high bucket {pp(ch['under_bias'])} pp vs low {pp(cl['under_bias'])} pp; high-minus-low contrast {pp(cx['under_bias_contrast'])} pp (CI {cipp(cx.get('under_bias_contrast_ci_game'))}, p={f(cx.get('under_bias_contrast_p_game'),3)}).")
L.append(f"- Normal approximation is sharply worse than the discrete pmf: pooled low-count Brier normal {f(ca['brier_norm'],5)} vs pmf {f(ca['brier_model'],5)} and market {f(ca['brier_market'],5)}; the discreteness gap is large but does not translate into market mispricing by bucket.")
L.append(f"- PMF-minus-market correction does not improve Brier robustly: pooled low-count high bucket dBrier corr {f(ch['brier_diff_corr'],5,True)} (CI {cinum(ch['brier_diff_corr_ci_game'])}, q={f(ch.get('brier_diff_corr_q_bh'),4)}); 2024-25 high {f(cell('LOWCOUNT','2024-25','high')['brier_diff_corr'],5,True)}; 2025-26 high {f(cell('LOWCOUNT','2025-26','high')['brier_diff_corr'],5,True)}; on Dec 2026 real Kalshi asks, pooled low-count correction is significantly worse ({f(fwd_pool('all')['brier_diff_corr'],5,True)}, CI {cinum(fwd_pool('all').get('brier_diff_corr_ci_game'))}). The mid-adjacency pooled historical improvement ({f(cm['brier_diff_corr'],5,True)}, CI {cinum(cm['brier_diff_corr_ci_game'])}) is small and not the hypothesized high-mass regime.")
L.append(f"- No fee-adjusted positive ROI survives: pooled low-count all-rows model-favored ROI {f(ca['roi_all'],4,True)} (CI {cipp(ca['roi_all_ci_game'])}); high bucket {f(ch['roi_all'],4,True)} (CI {cipp(ch['roi_all_ci_game'])}); edge>=2pp selected ROI {f(ca['roi_sel'],4,True)} (n={ca.get('n_sel',0)}). Forward Kalshi selected ROI {f(fwd_pool('all')['roi_sel'],4,True)} (n={fwd_pool('all').get('roi_sel_n',0)}, CI {cipp(fwd_pool('all').get('roi_sel_ci_game'))}). No variant meets EDGE; calibration fix is not robust enough for DEPLOYABLE FIX.")
L.append('')
L.append('## Limitations')
L.append('- Historical prices are consensus/best-book implied probabilities (proxies), not live executable Kalshi asks; the Kalshi taker fee is applied to them for comparability as required. Proxy ROI alone cannot establish EDGE.')
L.append('- Forward Dec 2026 panel has no actual count, so its pmf uses a train-fit market-anchored NB2 shape rather than row-level features; it has no NFL receptions and no NHL SOG rows, and Kalshi integer strike lines differ from historical half-point book lines (handled with adjacent-integer bracketing).')
L.append('- NBA 2026-27 YTD and NFL 2026-27 are not present in the primary datasets; NHL 2026-27 YTD is only Oct 7-20, 2026.')
L.append('- PMF fit error can vary by regime; train-only fits and zero test-season tuning were enforced. Bucket cutpoints are train-fold tertiles.')
L.append('- Multiplicity is severe (2,920 tests); BH finds many small-p clusters including calibration improvement in the mid bucket for some seasons, but Holm is empty and forward real-ask evidence is negative.')
L.append('')
L.append('## Five-line summary')
L.append(f"1. OOS metric: pooled low-count main-line `hit - fair_over` = {pp(ca['under_bias'])} pp (game CI {cipp(ca['under_bias_ci_game'])}, date CI {cipp(ca['under_bias_ci_date'])}, n={ca['n']}, BH q={f(ca.get('under_bias_q_bh'),4)}); high-adjacency bucket {pp(ch['under_bias'])} pp vs low {pp(cl['under_bias'])} pp, high-minus-low {pp(cx['under_bias_contrast'])} pp (CI {cipp(cx.get('under_bias_contrast_ci_game'))}, p={f(cx.get('under_bias_contrast_p_game'),3)}).")
L.append(f"2. 95% CI: pooled low-count `hit - fair_over` game CI {cipp(ca['under_bias_ci_game'])}, date CI {cipp(ca['under_bias_ci_date'])}; Brier correction high-bucket dBrier {f(ch['brier_diff_corr'],5,True)} CI {cinum(ch['brier_diff_corr_ci_game'])}; forward Dec low-count dBrier {f(fwd_pool('all')['brier_diff_corr'],5,True)} CI {cinum(fwd_pool('all').get('brier_diff_corr_ci_game'))}.")
L.append(f"3. Mechanism: coherent ZINB/Hurdle pmfs differ sharply from normal approximations near integer counts (Brier normal {f(ca['brier_norm'],5)} vs pmf {f(ca['brier_model'],5)}), but main-line under-bias is broad and not concentrated in high-adjacency buckets; pmf-minus-market correction fails on forward real asks.")
L.append(f"4. Verdict: NO EDGE. No fee-adjusted positive ROI survives; calibration fix not robust (Holm significant tests 0; forward Brier worsens; blind recompute {br.get('result')} on headline slice).")
L.append('5. Artifacts: `fbq053_line_placement_count_discreteness.py`, `fbq053_line_placement_count_discreteness.md`, `fbq053_line_placement_count_discreteness.json`, `fbq053_line_placement_count_discreteness_preds.csv`, `fbq053_forward_dec2026_preds.csv`, `fbq053_eval/headline_lowcount_high_over.csv`, `logs_fbq053_run.txt`.')

open('fbq053_line_placement_count_discreteness.md', 'w').write('\n'.join(L) + '\n')
print('wrote report lines', len(L))
