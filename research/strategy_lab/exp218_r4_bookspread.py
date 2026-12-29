"""Exp 218 R4b (addendum 2): cushion legs classified with the book closing spread. PAPER, read-only. Writes exp218_r4b_results.json."""
import sys, os, re, json, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np, pandas as pd
import exp217_lib as L, exp217_retro as R, exp218_lib as M, exp218_retro as X
ROOT = L.ROOT
def book():
    cl = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'closing_lines.parquet')); cl = cl[cl.home_spread.notna()]
    return {str(k): float(v) for k, v in cl.groupby('game_id').home_spread.median().items()}
def side_of(ticker):
    seg = ticker.split('-')[1][7:]; code = re.sub(r'\d+$', '', ticker.split('-')[-1]); st, en = seg.startswith(code), seg.endswith(code)
    return 'home' if (en and not st) else ('away' if (st and not en) else None)
def raw_gid():
    m = {}
    for l in open(os.path.join(L.FT, 'log.jsonl')):
        r = json.loads(l)
        if r.get('sport') == 'ncaab' and r['market'] == 'spread': m[r['ticker']] = str(r['game_id'])
    return m
def run(tr, label, B, gid, Sk):
    c = tr[(tr.sport == 'cbb') & (tr.fam == 'spread')].copy(); o = dict(label=label, games=int(c.game.nunique())); rows = []; skip = 0; nobook = 0; val = []
    for r in c.itertuples():
        g = gid.get(r.ticker); 
        if g not in B: nobook += 1; continue
        sd = side_of(r.ticker)
        if sd is None: skip += 1; continue
        mh = -B[g]; sX = mh if sd == 'home' else -mh; L_ = r.line
        if sX > 0: cls, cu = (('fav_cushion', sX - L_) if r.side == 'yes' else ('dog_cushion', L_ - sX))
        elif sX < 0: cls, cu = (('fav_cushion', abs(sX) + L_) if r.side == 'no' else (None, None))
        else: cls, cu = None, None
        if r.game in Sk:
            ref, s, n = Sk[r.game]; code = re.sub(r'\d+$', '', r.ticker.split('-')[-1]); sXk = s if code == ref else -s; val.append((r.game, sX, sXk))
        if cls is None or not (8 <= cu <= 12): continue
        rows.append(dict(ticker=r.ticker, side=r.side, game=r.game, legdate=r.legdate, y=r.y, ask=r.ask, e=r.e, cls=cls, cushion=cu, abs_s=abs(mh)))
    o.update(legs_no_book=nobook, legs_side_ambiguous=skip)
    if val:
        v = pd.DataFrame(val, columns=['game', 'b', 'k']).drop_duplicates('game'); o['validation'] = dict(games=len(v), corr=round(float(np.corrcoef(v.b, v.k)[0, 1]), 3) if len(v) > 2 else None, mean_abs_diff=round(float((v.b - v.k).abs().mean()), 2), sign_disagree=round(float((np.sign(v.b) != np.sign(v.k)).mean()), 3))
    q = pd.DataFrame(rows)
    if len(q) == 0: o['note'] = 'no cushion legs'; return o
    o['cushion_legs'] = L.idea56(q); o['by_bucket'] = {}
    for nm, lo, hi in [('<5', 0.5, 5), ('5-10', 5, 10), ('10-15', 10, 15), ('15+', 15, 99)]:
        x = q[(q.abs_s >= lo) & (q.abs_s < hi)]; dg = x.cls.eq('dog_cushion').values; fv = x.cls.eq('fav_cushion').values
        o['by_bucket'][nm] = dict(dog=M.stat_cell(x[dg], 'e'), fav=M.stat_cell(x[fv], 'e'), dog_minus_fav_e=M.gap(x, dg, fv, 'e') if (dg.sum() and fv.sum()) else None, mean_cushion_dog=round(float(x[dg].cushion.mean()), 2) if dg.sum() else None, mean_cushion_fav=round(float(x[fv].cushion.mean()), 2) if fv.sum() else None)
    x = q[q.abs_s < 5]; dn = int(x.cls.eq('dog_cushion').sum()); fn = int(x.cls.eq('fav_cushion').sum()); o['testable_primary'] = bool(dn >= 100 and fn >= 100 and x.legdate.nunique() >= 14); o['primary_n'] = dict(dog=dn, fav=fn, dates=int(x.legdate.nunique()))
    return o
def main():
    A, lg, tr, tr8 = X.arms(); B = book(); gid = raw_gid(); Sk = X.implied_s(tr[(tr.sport == 'cbb') & (tr.fam == 'spread')])
    out = dict(ts=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), TR_dec3_7=run(tr, 'TR CBB spread Dec 3-7, book spread', B, gid, Sk), TR_dec8=run(tr8[tr8.legdate == '2026-12-08'] if len(tr8) else tr8, 'TR CBB spread Dec 8 scout cache, book spread', B, gid, {}))
    json.dump(out, open(os.path.join(H, 'exp218_r4b_results.json'), 'w'), indent=1, default=float); print('done', out['ts'])
if __name__ == '__main__': main()
