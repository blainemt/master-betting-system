"""Exp 220 (was 219) IDEA-289 selection lift (spec exp220_SPEC_idea289_matched.md (written as 'Exp 219', renumbered after a collision), sha in exp220_SHA256.txt). PAPER, read-only.
usage: python3 exp220_idea289_matched.py [--forward]"""
import os, sys, json, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np, pandas as pd
import exp217_lib as L, exp217_retro as R, exp218_lib as M
D9 = '2026-12-09'
def prep(lg, tr):
    tr = tr.copy(); tr['series'] = [str(t).split('-')[0] for t in tr.ticker]
    tr = tr.drop_duplicates(['legdate', 'ticker', 'side'])
    pk = set(zip(lg.legdate, lg.ticker, lg.side))
    tr['picked'] = [(a, b, c) in pk for a, b, c in zip(tr.legdate, tr.ticker, tr.side)]
    tr['stratum'] = [f'{dt}|{s}|{sd}|{int(np.floor(a / 0.05 + 1e-9))}' for dt, s, sd, a in zip(tr.legdate, tr.series, tr.side, tr.ask)]  # spec: skipped = same legdate
    return tr[tr.y.notna() & tr.ask.notna()]
def lift(d):
    g = d.groupby('stratum').picked.agg(['sum', 'count']); g['skip'] = g['count'] - g['sum']
    ok = set(g[(g['sum'] >= 1) & (g.skip >= 3)].index); x = d[d.stratum.isin(ok)].copy()
    if len(x) == 0 or x.picked.sum() == 0: return dict(n_picked_matched=0, note='no eligible strata')
    cell = [f'{s}|{"P" if p else "S"}' for s, p in zip(x.stratum, x.picked)]
    strata = sorted(ok)
    def stat(S):
        num = den = 0.0
        for s in strata:
            P, Q = S.get(f'{s}|P'), S.get(f'{s}|S')
            if P is None or Q is None or P[2] == 0 or Q[2] == 0: continue
            num += P[2] * (P[0] / P[2] - Q[0] / Q[2]); den += P[2]
        return num / den if den else np.nan
    pt, ci, bs = R.cellboot(x, cell, stat); bs = bs[~np.isnan(bs)]
    p = x[x.picked]; s = x[~x.picked]
    return dict(n_picked_matched=int(len(p)), n_skipped_matched=int(len(s)), n_strata=len(ok), dates_picked=int(p.legdate.nunique()), games_picked=int(p.game.nunique()),
                picked_hit=round(float(p.y.mean()), 4), picked_ask=round(float(p.ask.mean()), 4), picked_e_pp=L.pp(p.e.mean()), skipped_e_pp=L.pp(s.e.mean()),
                lift_pp=L.pp(pt), CI95_pp=[L.pp(ci[0]), L.pp(ci[1])], p_one_sided_gt0=round(float(max(np.mean(bs <= 0), 1 / (L.B + 1))), 4))
def raw_gap(d):
    return M.gap(d, d.picked.values, ~d.picked.values, 'e')
def block(d):
    o = dict(n_pool=int(len(d)), n_picked_in_pool=int(d.picked.sum()), dates=sorted(d.legdate.unique().tolist()), lift=lift(d), raw_gap=raw_gap(d) if d.picked.any() else None)
    o['by_cat'] = {c: lift(x) for c, x in d.groupby('cat') if x.picked.sum() >= 30}
    return o
def verdict(f):
    l = f.get('lift', {}); n = l.get('n_picked_matched', 0); nd = l.get('dates_picked', 0)
    if n == 0: return 'NOT SCOREABLE (no Dec 9+ pool/picked overlap yet)'
    if n < 300 or nd < 10: return f'NO LOOK (n {n} / dates {nd}; trigger 300 / 10)'
    if l['lift_pp'] >= 2 and l['CI95_pp'][0] > 0: return 'PASS'
    if l['CI95_pp'][1] < 0: return 'KILL'
    return 'INCONCLUSIVE'
def main():
    fwd = '--forward' in sys.argv
    lg = M.load_lg()
    now = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    if fwd:
        tr = M.load_tr(D9, '2027-12-31', scout_dec8=False)
        f = block(prep(lg[lg.legdate >= D9], tr)) if len(tr) else dict(n_pool=0, lift=dict(n_picked_matched=0))
        rec = dict(ts=now, mode='forward', verdict=verdict(f), lift=f.get('lift'), n_pool=f.get('n_pool'))
        with open(os.path.join(H, 'exp220_forward_log.jsonl'), 'a') as fh: fh.write(json.dumps(rec) + '\n')
        print(json.dumps(rec)); return
    tr1 = prep(lg, M.load_tr('2026-12-03', '2026-12-07')); tr2 = prep(lg, M.load_tr('2026-12-08', '2026-12-08', scout_dec8=True))
    out = dict(exp=220, spec_sha=open(os.path.join(H, 'exp220_SHA256.txt')).read().split()[0], generated_at=now,
               R1_dec3_7=block(tr1), R2_dec8_scout=block(tr2), R12=block(pd.concat([tr1, tr2], ignore_index=True)))
    out['n_lg_picked_by_date'] = lg[lg.legdate >= '2026-12-03'].groupby('legdate').size().to_dict()
    out['lg_picked_not_in_pool_by_date'] = {k: int(v) for k, v in lg[lg.legdate >= '2026-12-03'].assign(inpool=lambda z: [(a, b, c) in set(zip(pd.concat([tr1, tr2]).legdate, pd.concat([tr1, tr2]).ticker, pd.concat([tr1, tr2]).side)) for a, b, c in zip(z.legdate, z.ticker, z.side)]).query('~inpool').groupby('legdate').size().items()}
    json.dump(out, open(os.path.join(H, 'exp220_retro_results.json'), 'w'), indent=1, default=str)
    print(json.dumps(out, indent=1, default=str))
if __name__ == '__main__': main()
