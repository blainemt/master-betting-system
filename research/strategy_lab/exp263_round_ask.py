#!/usr/bin/env python3
"""Exp 263 (Scout #255): round-ask cent clustering back-OOS. Spec exp263_SPEC_round_ask.md (hash exp263_SHA256.txt). PAPER, read-only, no network.
  python3 exp263_round_ask.py  -> exp263_round_ask_results.{json,md}"""
import os, sys, json, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp239_nba_threes_tails as A9
M = X.M; PT = A9.PT; SEED = 263; B = 2000
BANDS = [(.70, .75), (.75, .80), (.80, .85), (.85, .90), (.90, .97001)]
class Reg: n = 0
def cent(a): return int(round(100 * a))
def ladder(lead_cap=3.0, lo=.70, hi=.97):
    res, scal = A9.load_results(); out = []; excl = 0
    for f, sp in (('exp239_data/neartip6h_nba.json', 'nba'), ('exp240_data/neartip6h_nhl.json', 'nhl')):
        for r in json.load(open(os.path.join(H, f)))['legs']:
            if not (0 < r['lead_h'] <= lead_cap): continue
            for side, b, a in (('yes', r['yes_bid'], r['yes_ask']), ('no', r['no_bid'], r['no_ask'])):
                if a is None or b is None: continue
                a, b = float(a), float(b)
                if not (0 < b < a < 1) or not (lo - 1e-9 <= a <= hi + 1e-9): continue
                rr = res.get(r['ticker'])
                if rr not in ('yes', 'no'): excl += 1; continue
                y = 1.0 if rr == side else 0.0
                ld = datetime.datetime.fromtimestamp(A9.T(r['start_utc']), PT).strftime('%Y-%m-%d')
                out.append(dict(ticker=r['ticker'], side=side, sport=sp, ask=a, y=y, e=X.e_leg(y, a), game=M.gk(r['ticker']), legdate=ld, tag=cent(a) % 5 == 1, c5=cent(a) % 5))
    return out, excl
def placed():
    import exp256b_sidecase_rescore as W
    T, obs, res, scal = W.load(); seen = {}; out = []
    for tk in sorted(T, key=lambda t: T[t]['placed_at'] or 1e18):
        t = T[tk]
        for l in t['legs']:
            k = (l['ticker'], l['side'])
            if k in seen: continue
            seen[k] = 1
            a = l['ask']
            if a is None or l.get('ask_src') == 'candle' or not (.70 - 1e-9 <= a <= .97 + 1e-9): continue
            rr = res.get(l['ticker'])
            if rr not in ('yes', 'no') or t['placed_at'] is None: continue
            y = 1.0 if rr == l['side'] else 0.0
            out.append(dict(ticker=l['ticker'], side=l['side'], ask=a, y=y, e=X.e_leg(y, a), game=M.gk(l['ticker']), legdate=datetime.datetime.fromtimestamp(t['placed_at'], PT).strftime('%Y-%m-%d'), tag=cent(a) % 5 == 1, c5=cent(a) % 5, ask_src=l.get('ask_src')))
    return out
def bandof(a):
    for i, (lo, hi) in enumerate(BANDS):
        if lo - 1e-9 <= a < hi: return i
    return None
def _agg(S, key):
    gs = sorted({x[key] for x in S}); ix = {g: i for i, g in enumerate(gs)}; nb = len(BANDS)
    Su = np.zeros((len(gs), nb, 2)); Nn = np.zeros((len(gs), nb, 2))
    for x in S: j = ix[x[key]]; Su[j, x['band'], int(x['tag'])] += x['e']; Nn[j, x['band'], int(x['tag'])] += 1
    return Su, Nn
def _stat_from(Su, Nn, adj):
    with np.errstate(invalid='ignore', divide='ignore'):
        if adj:
            mt = Su[..., 1] / Nn[..., 1]; mu = Su[..., 0] / Nn[..., 0]; ok = (Nn[..., 1] > 0) & (Nn[..., 0] > 0)
            w = np.where(ok, Nn[..., 1], 0); d = np.where(ok, mt - mu, 0)
            return (w * d).sum(-1) / w.sum(-1)
        return Su[..., 1].sum(-1) / Nn[..., 1].sum(-1) - Su[..., 0].sum(-1) / Nn[..., 0].sum(-1)
def stat(S, adj=True):
    Su, Nn = _agg(S, 'game'); return float(_stat_from(Su.sum(0), Nn.sum(0), adj))
def boot(S, key, adj=True):
    Su, Nn = _agg(S, key); G = len(Su); rng = np.random.default_rng(SEED)
    W = np.stack([np.bincount(rng.integers(0, G, G), minlength=G) for _ in range(B)]).astype(float)
    v = _stat_from(np.einsum('bg,gkt->bkt', W, Su), np.einsum('bg,gkt->bkt', W, Nn), adj)
    return [round(100 * np.nanpercentile(v, 2.5), 2), round(100 * np.nanpercentile(v, 97.5), 2)]
def contrast(S, label, adj=True, date_ci=True):
    Reg.n += 1
    for x in S: x['band'] = bandof(x['ask'])
    if len(S) < 30: return dict(label=label, n=len(S))
    dd = {x['legdate'] for x in S}
    return dict(label=label, adj=adj, n=len(S), n_tag=sum(x['tag'] for x in S), n_games=len({x['game'] for x in S}), n_days=len(dd), dates=[min(dd), max(dd)], flag='ok' if len(dd) >= 14 else 'TOO SHORT',
                diff_c=round(100 * stat(S, adj), 2), ci_game=boot(S, 'game', adj), ci_date=boot(S, 'legdate', adj) if date_ci else None)
def grp(S, label):
    Reg.n += 1; m, ci = X.boot_mean([x['e'] for x in S], [x['game'] for x in S])
    return dict(label=label, n=len(S), e_c=round(100 * m, 2), ci_game=[round(100 * ci[0], 2), round(100 * ci[1], 2)], ask=round(float(np.mean([x['ask'] for x in S])), 4), hit=round(float(np.mean([x['y'] for x in S])), 4))
def main():
    L, excl = ladder(); R = dict(spec='exp263_SPEC_round_ask.md', run_at=datetime.datetime.now(PT).isoformat(timespec='seconds'), ladder_n=len(L), ladder_excluded_unsettled_or_scalar=excl)
    R['L_pooled'] = contrast(L, 'L pooled adj'); R['L_raw'] = contrast(L, 'L pooled raw', adj=False)
    R['L_H1'] = contrast([x for x in L if x['legdate'] <= '2026-11-10'], 'L H1 adj'); R['L_H2'] = contrast([x for x in L if x['legdate'] > '2026-11-10'], 'L H2 adj')
    for k in ('nba', 'nhl'): R['L_' + k] = contrast([x for x in L if x['sport'] == k], f'L {k} adj')
    for k in ('yes', 'no'): R['L_' + k] = contrast([x for x in L if x['side'] == k], f'L {k} adj')
    R['L_groups'] = [grp([x for x in L if x['c5'] in cs], f'L cent%5 in {cs}') for cs in ((0,), (1,), (4,), (2, 3))]
    P = placed(); R['P_n'] = len(P); R['P_ask_src'] = dict(__import__('collections').Counter(x['ask_src'] for x in P))
    R['P_pooled'] = contrast(P, 'P placed adj'); R['P_raw'] = contrast(P, 'P placed raw', adj=False)
    lp = R['L_pooled']; h1, h2 = R['L_H1']['diff_c'], R['L_H2']['diff_c']
    if lp['diff_c'] > 0 and lp['ci_game'][0] > 0 and h1 > 0 and h2 > 0: v = 'REPLICATED -> spec curve'
    elif lp['diff_c'] <= 0: v = 'KILLED'
    else: v = 'INCONCLUSIVE'
    R['verdict'] = v
    if v.startswith('REPLICATED'):
        sc = []
        for cap in (1, 2, 3, 6):
            LL, _ = ladder(cap, .70, .97)
            for lo, hi in ((.70, .97), (.80, .97), (.70, .90)):
                for sd in ('all', 'yes', 'no'):
                    S = [x for x in LL if lo - 1e-9 <= x['ask'] <= hi + 1e-9 and (sd == 'all' or x['side'] == sd)]
                    sc.append(contrast(S, f'spec cap{cap} {lo}-{hi} {sd}', date_ci=False))
        pos = sum(1 for c in sc if c.get('diff_c', 0) > 0); clr = sum(1 for c in sc if c.get('ci_game', [0])[0] > 0)
        R['spec_curve'] = dict(n=len(sc), positive=pos, ci_gt0=clr, freeze=pos / len(sc) >= .75 and clr / len(sc) >= .25, rows=sc)
    R['m_cells'] = Reg.n
    json.dump(R, open(os.path.join(H, 'exp263_round_ask_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 263 Scout #255 round-ask back-OOS ({R['run_at']})", f"ladder legs {len(L)} (excluded unsettled/scalar {excl}); placed legs {len(P)} {R['P_ask_src']}", f"VERDICT {v}; m cells {Reg.n}", '']
    for k, c in R.items():
        if isinstance(c, dict) and 'label' in c: t.append(f"- {json.dumps(c)}")
    for c in R['L_groups']: t.append(f"- {json.dumps(c)}")
    if 'spec_curve' in R: t.append(f"- spec curve: {R['spec_curve']['n']} specs, {R['spec_curve']['positive']} positive, {R['spec_curve']['ci_gt0']} CI>0, freeze={R['spec_curve']['freeze']}")
    open(os.path.join(H, 'exp263_round_ask_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(t))
if __name__ == '__main__': main()
