#!/usr/bin/env python3
"""Exp 249: IDEA-316 reuse vs hit on real-ticket legs. Spec exp249_SPEC_reuse.md (rerun skipping leg_grades rows) (hash exp249_SHA256.txt). PAPER, read-only.  python3 exp249_reuse.py prewarm | score"""
import os, sys, json, math, datetime, collections
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp239_nba_threes_tails as A9
import exp241_placed_decomp as B1
F, M, L = X.F, X.M, X.L
ROOT = os.path.abspath(os.path.join(H, '..', '..')); COMBOS = os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl'); E237 = os.path.join(H, 'exp237_backfill')
def num(v):
    try: return None if v is None or isinstance(v, bool) else float(v)
    except Exception: return None
def tickets():
    T = {}
    for l in open(COMBOS):
        try: r = json.loads(l)
        except Exception: continue
        if not isinstance(r, dict) or r.get("event") is not None or r.get("row_type") == "leg_grades" or not isinstance(r.get("legs"), list): continue
        tid = r.get('ticker') or r.get('order_id')
        if not tid: continue
        lg = []
        for g in r['legs']:
            if not isinstance(g, dict): continue
            tk = g.get('market_ticker') or g.get('ticker'); sd = g.get('side')
            if not tk or sd not in ('yes', 'no'): continue
            lg.append(dict(ticker=tk, side=sd, ask=num(g.get('side_ask')), p_cal=num(g.get('p_cal')), src='combos'))
        if lg: T[tid] = dict(placed_at=r.get('placed_at'), legs=lg)
    lk = json.load(open(os.path.join(E237, 'lacking_tickets.json')))['tickets']; cj = json.load(open(os.path.join(E237, 'raw', 'combo_legs.json'))); ca = json.load(open(os.path.join(E237, 'raw', 'candle_asks.json'))); nb = 0
    for t, c in cj.items():
        if t in T or c.get('status') != 'ok': continue
        T[t] = dict(placed_at=lk.get(t, {}).get('placed_at'), legs=[dict(ticker=l['market_ticker'], side=l['side'], ask=ca.get(f"{t}|{l['market_ticker']}|{l['side']}", {}).get('ask'), p_cal=None, src='backfill') for l in c['legs']]); nb += 1
    return T, nb
def unique_legs():
    T, nb = tickets(); reuse = collections.Counter(); U = {}
    for tid in sorted(T, key=lambda t: (T[t]['placed_at'] or '')):
        seen = set()
        for g in T[tid]['legs']:
            k = (g['ticker'], g['side'])
            if k in seen: continue
            seen.add(k); reuse[k] += 1; u = U.setdefault(k, dict(ticker=k[0], side=k[1], ask=None, p_cal=None, ask_src=None))
            if g['src'] == 'combos' and u['ask_src'] != 'combos' and g['ask'] is not None: u['ask'] = g['ask']; u['ask_src'] = 'combos'
            elif u['ask'] is None and g['ask'] is not None: u['ask'] = g['ask']; u['ask_src'] = g['src']
            if u['p_cal'] is None and g['p_cal'] is not None: u['p_cal'] = g['p_cal']
    lk = json.load(open(os.path.join(E237, 'lacking_tickets.json')))['tickets']; cj = json.load(open(os.path.join(E237, 'raw', 'combo_legs.json'))); ca = json.load(open(os.path.join(E237, 'raw', 'candle_asks.json')))
    for t in sorted(cj, key=lambda t: lk.get(t, {}).get('placed_at') or ''):   # fix 12:04 PM: fill missing asks from the backfill candles even when the ticket is also in combos
        c = cj[t]
        if c.get('status') != 'ok': continue
        for l in c['legs']:
            u = U.get((l['market_ticker'], l['side'])); a = ca.get(f"{t}|{l['market_ticker']}|{l['side']}", {}).get('ask')
            if u is not None and u['ask'] is None and a is not None: u['ask'] = a; u['ask_src'] = 'backfill'
    for k, u in U.items(): u['reuse'] = reuse[k]
    return list(U.values()), dict(tickets=len(T), backfill_tickets=nb)
def prewarm():
    U, _ = unique_legs(); res, scal = A9.load_results(); need = sorted({u['ticker'] for u in U if u['ticker'] not in res and u['ticker'] not in scal}); print('legs', len(U), 'missing', len(need)); r2, cp = F.results(); n = 0
    def one(b):
        d = B1.gj('/trade-api/v2/markets?limit=200&tickers=' + ','.join(b)); got = {m['ticker']: m for m in (d or {}).get('markets', []) or []}
        miss = [t for t in b if t not in got]
        if miss:
            d2 = B1.gj('/trade-api/v2/historical/markets?limit=200&tickers=' + ','.join(miss))
            for m in (d2 or {}).get('markets', []) or []: got[m['ticker']] = m
        return got
    with ThreadPoolExecutor(4) as ex:
        for got in ex.map(one, [need[i:i + 40] for i in range(0, len(need), 40)]):
            for t, m in got.items():
                n += 1
                if m.get('status') in ('finalized', 'settled') and m.get('result') in ('yes', 'no'): open(cp, 'a').write(json.dumps(dict(ticker=t, result=m['result'], fetched_at=F.now_pt())) + '\n')
    print('fetched', n)
def logit_fit(Xm, y, g):
    Xm = np.asarray(Xm, float); y = np.asarray(y, float); b = np.zeros(Xm.shape[1])
    for _ in range(100):
        p = 1 / (1 + np.exp(-Xm @ b)); W = p * (1 - p); Hs = Xm.T @ (Xm * W[:, None]); step = np.linalg.solve(Hs, Xm.T @ (y - p)); b += step
        if np.max(np.abs(step)) < 1e-10: break
    p = 1 / (1 + np.exp(-Xm @ b)); Hi = np.linalg.inv(Xm.T @ (Xm * (p * (1 - p))[:, None])); sc = Xm * (y - p)[:, None]
    ug, gi = np.unique(np.asarray(g), return_inverse=True); Sg = np.zeros((len(ug), Xm.shape[1]))
    np.add.at(Sg, gi, sc); G = len(ug); V = Hi @ (Sg.T @ Sg) @ Hi * G / (G - 1); se = np.sqrt(np.diag(V)); return b, se, G
def coef(b, se, i, label, n, G):
    return dict(label=label, coef=round(float(b[i]), 4), se_cluster=round(float(se[i]), 4), CI95=[round(float(b[i] - 1.96 * se[i]), 4), round(float(b[i] + 1.96 * se[i]), 4)], z=round(float(b[i] / se[i]), 2), n=n, games=G, excludes_0=bool(abs(b[i] / se[i]) > 1.96))
def cl(S, label, f):
    if not S: return dict(label=label, n=0)
    g = [x['game'] for x in S]; dd = [x['legdate'] for x in S if x['legdate']]; v = [f(x) for x in S]; m, cg = X.boot_mean(v, g)
    return dict(label=label, n=len(S), n_games=len(set(g)), date_min=min(dd) if dd else None, date_max=max(dd) if dd else None, n_days=len(set(dd)), flag='TOO SHORT (n_days<14)' if len(set(dd)) < 14 else 'ok', hit=round(float(np.mean([x['y'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4), value=X.pp(m), CI95_game=[X.pp(cg[0]), X.pp(cg[1])])
def score():
    U, info = unique_legs(); res, scal = A9.load_results(); c = collections.Counter(); S = []
    for u in U:
        if u['ask'] is None or not (0.02 < u['ask'] < 0.99): c['no_or_extreme_ask'] += 1; continue
        r = res.get(u['ticker'])
        if r not in ('yes', 'no'): c['unsettled_or_scalar'] += 1; continue
        y = 1.0 if r == u['side'] else 0.0; S.append(dict(u, y=y, e=X.e_leg(y, u['ask']), game=M.gk(u['ticker']), legdate=L.tkdate(u['ticker'])))
    out = dict(spec='exp249_SPEC_reuse.md (rerun skipping leg_grades rows)', run_at=F.now_pt(), info=info, counts=dict(c, unique_legs=len(U), settled=len(S), with_p_cal=sum(1 for x in S if x['p_cal'] is not None)), reuse_dist=dict(collections.Counter(min(x['reuse'], 8) for x in S)))
    lg = lambda a: math.log(a / (1 - a)); P = [x for x in S if x['p_cal'] is not None and 0 < x['p_cal'] < 1]
    b, se, G = logit_fit([[1, lg(x['ask']), math.log1p(x['reuse'])] for x in S], [x['y'] for x in S], [x['game'] for x in S]); out['M1_reuse_all'] = coef(b, se, 2, 'M1 all legs reuse', len(S), G); out['M1_logit_ask'] = coef(b, se, 1, 'M1 logit(ask)', len(S), G)
    if len(P) >= 50:
        b, se, G = logit_fit([[1, lg(x['ask']), math.log1p(x['reuse'])] for x in P], [x['y'] for x in P], [x['game'] for x in P]); out['M2_reuse_pcal_subset'] = coef(b, se, 2, 'M2 p_cal subset reuse (no gap)', len(P), G)
        b, se, G = logit_fit([[1, lg(x['ask']), x['p_cal'] - x['ask'], math.log1p(x['reuse'])] for x in P], [x['y'] for x in P], [x['game'] for x in P]); out['M3_reuse_with_gap'] = coef(b, se, 3, 'M3 reuse with gap', len(P), G); out['M3_gap'] = coef(b, se, 2, 'M3 gap (p_cal-ask)', len(P), G)
    else: out['M2_M3_skipped'] = f'p_cal subset has {len(P)} legs (<50) once leg_grades rows are skipped'
    out['corr_reuse_gap_pcal_subset'] = round(float(np.corrcoef([math.log1p(x['reuse']) for x in P], [x['p_cal'] - x['ask'] for x in P])[0, 1]), 3) if len(P) > 2 else None
    tb = {}
    for bn, f in (('ask<.80', lambda a: a < 0.80), ('ask>=.80', lambda a: a >= 0.80)):
        for rn, lo, hi in (('1', 1, 2), ('2-3', 2, 4), ('4-7', 4, 8), ('8+', 8, 10 ** 6)):
            Z = [x for x in S if f(x['ask']) and lo <= x['reuse'] < hi]; tb[f'{bn}|{rn}'] = dict(hit_minus_ask_pp=cl(Z, f'{bn} reuse {rn} hit-ask', lambda x: x['y'] - x['ask']), e_c=cl(Z, f'{bn} reuse {rn} e', lambda x: x['e']))
    for rn, lo, hi in (('1', 1, 2), ('2-3', 2, 4), ('4-7', 4, 8), ('8+', 8, 10 ** 6)): tb[f'all|{rn}'] = dict(e_c_uncounted=cl([x for x in S if lo <= x['reuse'] < hi], f'all asks reuse {rn} e (uncounted)', lambda x: x['e']))
    out['tables'] = tb
    m3 = out.get('M3_reuse_with_gap'); m2 = out.get('M2_reuse_pcal_subset')
    out['reading'] = 'NO EVIDENCE either way (p_cal subset too small without leg_grades rows)' if m3 is None else 'CAP-SUPPORTED' if (m3['coef'] < 0 and m3['excludes_0']) else ('CURSE-NOT-CONCENTRATION' if (m2['coef'] < 0 and m2['excludes_0'] and not m3['excludes_0']) else 'NO EVIDENCE either way')
    out['m'] = dict(cells=20); json.dump(out, open(os.path.join(H, 'exp249b_reuse_noLG_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 249 ({out['run_at']}) reuse vs hit; reading {out['reading']}", f"info {info} counts {out['counts']} reuse dist (8=8+) {out['reuse_dist']} corr(log reuse, gap) {out.get('corr_reuse_gap_pcal_subset')}"]
    for k in ('M1_reuse_all', 'M1_logit_ask', 'M2_reuse_pcal_subset', 'M3_reuse_with_gap', 'M3_gap'):
        if k in out: t.append(f"- {json.dumps(out[k])}")
    for k, v in tb.items():
        for mm, r in v.items(): t.append(f"- {k} {mm}: n {r.get('n')} games {r.get('n_games')} {r.get('date_min')}..{r.get('date_max')} days {r.get('n_days')} hit {r.get('hit')} ask {r.get('ask')} value {r.get('value')} g{r.get('CI95_game')}")
    open(os.path.join(H, 'exp249b_reuse_noLG_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(t))
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    {'prewarm': prewarm, 'score': score}.get(c, lambda: print(__doc__))()
