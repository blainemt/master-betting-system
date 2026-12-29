"""Exp 219 retrospective (spec exp219_SPEC.md, hashed before this ran). PAPER, read-only. Writes exp219_sl_retro_results.json."""
import sys, os, json, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np, pandas as pd
import exp217_lib as L, exp217_retro as R, exp218_lib as M, exp219_lib as X
def pool_ex(P, K):
    pk = set(zip(P.ticker, P.side)); return K[[(t, s) not in pk for t, s in zip(K.ticker, K.side)]].copy()
def per_date(P, K, dates):
    out = {}
    for d in dates:
        p = P[P.legdate == d]; k = K[K.legdate == d]
        out[d] = X.lift(p, k, f'{d}', min_skip=3) if len(p) and len(k) else dict(note='empty')
    return out
def v289a(P, K, col):
    out = {}; pc = P[P[col].map(len) > 0]
    for s in sorted({x for l in pc[col] for x in l}):
        p = pc[pc[col].map(lambda l: s in l)]; r = X.lift(p, K, s)
        out[s] = {k: r.get(k) for k in ('picked_matched', 'lift_pp', 'CI95_pp', 'skipped_matched', 'strata')}
    return out
def exp283_read(tr, tr8):
    out = {}
    for lab, d in (('TR_dec3_7', tr), ('TR_dec8_scoutcache', tr8)):
        x = d[(d.sport == 'cbb') & (d.fam == 'total') & (d.cal_p >= 0.80)].copy()
        if len(x) == 0: continue
        x = x.loc[R.cap_deepest(x, ['game', 'side'])]
        no = (x.side == 'no').values; yes = (x.side == 'yes').values
        r = R.contrast(x, no, yes, lab + ' IDEA-283 NO minus YES (deepest rung per game-side, cal_p>=.80)')
        r['level_all'] = M.stat_cell(x, 'e'); r['level_no'] = M.stat_cell(x[no], 'e'); r['level_yes'] = M.stat_cell(x[yes], 'e')
        out[lab] = r
        a = d[(d.sport == 'cbb') & (d.fam == 'total')].copy()
        out[lab + '_all_rungs_all_p'] = R.contrast(a, (a.side == 'no').values, (a.side == 'yes').values, lab + ' all CBB total rungs NO minus YES')
    return out
def main():
    o = dict(ts=datetime.datetime.now().astimezone().isoformat(timespec='seconds'))
    P = X.picked(); TR = X.pool('2026-12-03', '2026-12-07'); T8 = X.pool(X.D8, X.D8, scout_dec8=True); T8 = T8[T8.legdate == X.D8] if len(T8) else T8
    TR_ex = pool_ex(P, TR); T8_ex = pool_ex(P, T8)
    P37 = P[(P.legdate >= '2026-12-03') & (P.legdate <= '2026-12-07')]; P8 = P[P.legdate == X.D8]
    o['data'] = dict(picked_all=L.idea56(P), picked_dec3_7=L.idea56(P37), picked_dec8=L.idea56(P8), tracker_pool_dec3_7=L.idea56(TR), tracker_pool_dec3_7_skipped=L.idea56(TR_ex), tracker_pool_dec8_cbb_scoutcache=L.idea56(T8))
    o['picked_by_market_dec3_7'] = {f'{a}|{b}': int(n) for (a, b), n in P37.groupby(['sport', 'fam'], dropna=False).size().items()}
    o['lift_dec3_7'] = X.lift(P37, TR_ex, 'Dec 3-7 picked vs skipped, matched (sport, market, side, .05 ask band)')
    o['lift_dec3_7_samedate_dup_of_idea289'] = X.lift(P37, TR_ex, 'same-date stratum (definition of exp219_idea289.py)', with_date=True)
    o['lift_dec3_7_minskip1'] = X.lift(P37, TR_ex, 'sensitivity min_skip=1', min_skip=1)
    o['lift_dec8_cbb'] = X.lift(P8[P8.sport == 'cbb'], T8_ex, 'Dec 8 CBB (scout cache) picked vs skipped')
    o['per_date_dec3_7'] = per_date(P, TR_ex, ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07'])
    o['V289a_model_source'] = v289a(P37, TR_ex, 'model_sources'); o['V289a_placement_dir'] = v289a(P37, TR_ex, 'placement_dirs')
    o['V289a_coverage'] = dict(picked_dec3_7=int(len(P37)), with_model_source=int((P37.model_sources.map(len) > 0).sum()), with_placement_dir=int((P37.placement_dirs.map(len) > 0).sum()))
    o['exp283_read'] = exp283_read(TR, T8)
    json.dump(o, open(os.path.join(H, 'exp219_sl_retro_results.json'), 'w'), indent=1, default=float); print('done', o['ts'])
if __name__ == '__main__': main()
