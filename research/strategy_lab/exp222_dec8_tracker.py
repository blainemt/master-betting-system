"""Exp 222 (spec exp222_SPEC.md, sha in exp222_SHA256.txt). PAPER, read-only. Reuses exp220/exp217 definitions unchanged."""
import os, sys, json, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import pandas as pd, numpy as np
import exp217_lib as L, exp217_retro as R, exp218_lib as M, exp220_idea289_matched as X
def tot283(d, lab):
    x = d[(d.sport == 'ncaab') & (d.fam == 'total') & (d.cal_p >= 0.80)]
    if len(x) == 0: return {lab: dict(n_legs=0)}
    x = x.loc[R.cap_deepest(x, ['game', 'side'])]
    return {lab: R.contrast(x, (x.side == 'no').values, (x.side == 'yes').values, lab + ': NO minus YES, deepest rung >= .80 per game-side'),
            lab + '_NO_level': R.legsum(x[x.side == 'no'], 'NO'), lab + '_YES_level': R.legsum(x[x.side == 'yes'], 'YES')}
def main():
    now = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    lg = M.load_lg()
    t8 = M.load_tr('2026-12-08', '2026-12-08', scout_dec8=False); t17 = M.load_tr('2026-12-03', '2026-12-07')
    A1 = X.prep(lg, t8); A17 = X.prep(lg, t17)
    cbb = M.SPORT.get('ncaab', 'ncaab')
    out = dict(exp=222, spec_sha=open(os.path.join(H, 'exp222_SHA256.txt')).read().split()[0], generated_at=now,
               tracker_dec8_rows=int(len(t8)), tracker_dec8_by_cat=t8.cat.value_counts().to_dict(), tracker_dec8_src=t8.src.value_counts().to_dict())
    out['A1_dec8_tracker'] = X.block(A1)
    out['A1p_dec8_props'] = X.block(A1[A1.sport != cbb])
    out['A13_dec3_8_tracker'] = X.block(pd.concat([A17, A1], ignore_index=True))
    lg8 = lg[lg.legdate == '2026-12-08']; pool8 = set(zip(t8.ticker, t8.side))
    out['dec8_picked_legs'] = int(len(lg8)); out['dec8_picked_in_tracker_pool'] = int(sum((a, b) in pool8 for a, b in zip(lg8.ticker, lg8.side)))
    out['dec8_picked_by_cat_in_pool'] = {f'{k[0]}|{k[1]}': int(v) for k, v in lg8.assign(inp=[(a, b) in pool8 for a, b in zip(lg8.ticker, lg8.side)]).groupby(['cat', 'inp']).size().astype(int).items()}
    sc = {}
    for l in open(os.path.join(L.ROOT, 'research', 'market_scout', 'sweep17_settlements.jsonl')):
        t = json.loads(l)
        if t.get('result') in ('yes', 'no'): sc[t['ticker']] = t['result']
    tr = {}
    for l in open(os.path.join(L.FT, 'results.jsonl')):
        t = json.loads(l)
        if t.get('status') == 'finalized' and t.get('result') in ('yes', 'no') and '-26DEC08' in t['ticker']: tr[t['ticker']] = t['result']
    both = set(sc) & set(tr); out['integrity_tracker_vs_scout'] = dict(n_tracker_dec8=len(tr), n_scout=len(sc), n_both=len(both), n_same=int(sum(sc[k] == tr[k] for k in both)))
    out['B_idea283_dec8_tracker'] = tot283(L.tracker('2026-12-08', '2026-12-08'), 'TR_dec8_tracker')
    nhl = collections.Counter()
    for l in open(os.path.join(L.FT, 'log.jsonl')):
        r = json.loads(l)
        if r.get('sport') == 'nhl': nhl[r.get('market')] += 1
    out['C_v292a'] = dict(tracker_nhl_markets=dict(nhl), leg_grades_nhl_series=dict(collections.Counter(str(t).split('-')[0] for t in lg.ticker if str(t).startswith('KXNHL'))))
    json.dump(out, open(os.path.join(H, 'exp222_results.json'), 'w'), indent=1, default=str); print(json.dumps(out, indent=1, default=str))
if __name__ == '__main__': main()
