#!/usr/bin/env python3
"""Strategy Lab Exp 12 (IDEA-2026-11-29-33): virtual resting bids on 70-80% de-vig favourite props. PAPER ONLY, NO ORDERS.
Input exp12_cache/exp12_legs.json (exp12_collect.py: public trades between the build snapshot and /milestones game start).
Favourite side F; bid_F = 1 - ask_other (snapshot), mid = (bid_F + ask_F)/2.
Bid variants: mid (exact), mid floored to the cent tick, de-vig p.
Fill definitions (public trades only, after snapshot and before start; F-side price = yes_price or no_price):
  touch_any        : any trade with F price <= bid (lenient; a print at our price does not prove queue priority)
  touch_seller     : taker bought the OTHER side (i.e. someone sold F into bids) at F price <= bid
  through_seller   : taker_seller and F price < bid strictly (trade-through: a resting bid at our price would have filled first)
Fees (Kalshi fee schedule PDF eff. Jul 7 2026 + public /series fee_type): maker fee = roundup(M*0.0175*C*P*(1-P)), M default 0;
prop series fee_type='quadratic' (no maker fees) -> maker fee 0. Sensitivity with M=1 (0.0175) reported because the
historical (Nov 6-27) series setting is not verifiable. Taker baseline: buy at ask, fee 0.07*P*(1-P)."""
import json, os, math, collections
import numpy as np, pandas as pd
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SL = os.path.join(ROOT, 'research/strategy_lab')
L = json.load(open(os.path.join(SL, 'exp12_cache/exp12_legs.json')))
def cc(x): return math.ceil(x * 10000 - 1e-9) / 10000  # round up to centicent
def boot(vals, cl, B=2000, seed=21):
    df = pd.DataFrame(dict(v=vals, c=cl)).groupby('c')['v'].agg(['sum', 'count']); S, N = df['sum'].values, df['count'].values
    if len(S) < 2: return None
    r = np.random.default_rng(seed); out = sorted(S[i].sum() / N[i].sum() for i in (r.integers(0, len(S), len(S)) for _ in range(B)))
    return [round(float(out[int(.025 * B)]), 4), round(float(out[int(.975 * B)]), 4)]
def boot_gap(df, col, B=2000, seed=22):
    g = df.groupby(['gk', 'filled'])[col].agg(['sum', 'count']).unstack(fill_value=0)
    if ('sum', True) not in g.columns or ('sum', False) not in g.columns: return None, None
    Sf, Nf, Su, Nu = g[('sum', True)].values, g[('count', True)].values, g[('sum', False)].values, g[('count', False)].values
    if Nf.sum() < 5 or Nu.sum() < 5: return None, None
    pt = Sf.sum() / Nf.sum() - Su.sum() / Nu.sum(); r = np.random.default_rng(seed); out = []
    for _ in range(B):
        i = r.integers(0, len(Sf), len(Sf))
        if Nf[i].sum() and Nu[i].sum(): out.append(Sf[i].sum() / Nf[i].sum() - Su[i].sum() / Nu[i].sum())
    out.sort(); return round(float(pt), 4), [round(float(out[int(.025 * len(out))]), 4), round(float(out[int(.975 * len(out))]), 4)]
rows, excl = [], collections.Counter(); subcent = tot_tr = 0
for l in L:
    if not l['game_start']: excl['no game start'] += 1; continue
    if l['trades'] is None: excl['trade fetch failed'] += 1; continue
    F = l['side']; askF = l['ask']; askO = l['no_ask'] if F == 'yes' else l['yes_ask']; bidF = round(1 - askO, 4)
    if bidF <= 0: excl['no bid (other ask = 1)'] += 1; continue
    mid = (bidF + askF) / 2
    tp = [(t['yp'] if F == 'yes' else t['np'], t['tk']) for t in l['trades']]
    tot_tr += len(tp); subcent += sum(1 for p, _ in tp if abs(p * 100 - round(p * 100)) > 1e-6)
    r = dict(date=l['date'], gk=l['gk'], sport=l['sport'], ticker=l['ticker'], side=F, p_dv=l['p_dv'], ask=askF, bidF=bidF, spread=round(askF - bidF, 4), hit=l['hit'],
             n_trades=len(tp), min_price_any=min((p for p, _ in tp), default=None))
    for vn, b in (('mid', mid), ('mid_floor_cent', math.floor(mid * 100 + 1e-9) / 100), ('devig', l['p_dv'])):
        r[f'bid_{vn}'] = b
        r[f'{vn}|touch_any'] = any(p <= b + 1e-9 for p, _ in tp)
        r[f'{vn}|touch_seller'] = any(p <= b + 1e-9 and tk != F for p, tk in tp)
        r[f'{vn}|through_seller'] = any(p < b - 1e-9 and tk != F for p, tk in tp)
    rows.append(r)
D = pd.DataFrame(rows)
res = dict(paper_only=True, no_orders=True, exp='Exp 12', idea='IDEA-2026-11-29-33', n_universe_70_80=len(L), n_used=int(len(D)), excluded=dict(excl),
           trades_total=int(tot_tr), trades_subcent_share=round(subcent / tot_tr, 4) if tot_tr else None,
           legs_with_any_trade=int((D.n_trades > 0).sum()), median_spread=float(D.spread.median()), mean_spread=round(float(D.spread.mean()), 4),
           fee_sources=dict(schedule='https://kalshi.com/docs/kalshi-fee-schedule.pdf (Last updated and effective: July 7, 2026): taker roundup(M*0.07*C*P*(1-P)); maker roundup(M*0.0175*C*P*(1-P)), maker M default 0 unless listed; prop series not listed',
                            series_api='GET /series/<ticker> on 2026-11-29: KXNBAPTS/REB/AST/3PT/PRA, KXNHLPTS, KXNFLRECYDS/REC/RSHYDS/PASSYDS fee_type=quadratic, fee_multiplier=1 (no maker fees); KXNFLTOTAL/SPREAD quadratic_with_maker_fees',
                            caveat='series fee_type read today; Nov 6-27 historical setting not verifiable'),
           taker_baseline=dict(n=int(len(D)), hit=round(float(D.hit.mean()), 4), mean_ask=round(float(D.ask.mean()), 4),
                               pnl_per_contract=round(float((D.hit - D.ask - D.ask.map(lambda a: cc(0.07 * a * (1 - a)))).mean()), 4),
                               ci_game=boot(D.hit - D.ask - D.ask.map(lambda a: cc(0.07 * a * (1 - a))), D.gk)), cells={})
n_days = D.date.nunique()
for vn in ('mid', 'mid_floor_cent', 'devig'):
    for ft in ('touch_any', 'touch_seller', 'through_seller'):
        k = f'{vn}|{ft}'; X = D.assign(filled=D[k], bid=D[f'bid_{vn}'])
        f = X[X.filled]; u = X[~X.filled]
        c = dict(fill_rate=round(float(X.filled.mean()), 4), n_filled=int(len(f)), n_unfilled=int(len(u)))
        if len(f) >= 5:
            for M_, lab in ((0.0, 'maker_fee_0'), (0.0175, 'maker_fee_0175')):
                pnl = f.hit - f.bid - f.bid.map(lambda b: cc(M_ * b * (1 - b)))
                c[f'pnl_per_contract_{lab}'] = round(float(pnl.mean()), 4); c[f'pnl_ci_game_{lab}'] = boot(pnl, f.gk)
            c.update(hit_filled=round(float(f.hit.mean()), 4), mean_bid_filled=round(float(f.bid.mean()), 4), hit_minus_bid_filled=round(float((f.hit - f.bid).mean()), 4),
                     hit_unfilled=round(float(u.hit.mean()), 4), devig_filled=round(float(f.p_dv.mean()), 4), devig_unfilled=round(float(u.p_dv.mean()), 4))
            tk = f.hit - f.ask - f.ask.map(lambda a: cc(0.07 * a * (1 - a)))
            c['taker_pnl_same_filled_legs'] = round(float(tk.mean()), 4); c['taker_pnl_same_filled_legs_ci_game'] = boot(tk, f.gk)
            c['taker_pnl_unfilled_legs'] = round(float((u.hit - u.ask - u.ask.map(lambda a: cc(0.07 * a * (1 - a)))).mean()), 4)
            c['fills_per_day'] = round(len(f) / n_days, 1)
            X2 = X.assign(hmd=X.hit - X.p_dv)
            c['hit_gap_filled_minus_unfilled'] = boot_gap(X2, 'hit'); c['hit_minus_devig_gap_filled_minus_unfilled'] = boot_gap(X2, 'hmd')
            c['by_sport'] = {sp: dict(n_filled=int((f.sport == sp).sum()), fill_rate=round(float(X[X.sport == sp].filled.mean()), 4),
                                      pnl0=round(float((f[f.sport == sp].hit - f[f.sport == sp].bid).mean()), 4) if (f.sport == sp).sum() else None) for sp in sorted(X.sport.unique())}
            c['by_half'] = {h: dict(n_filled=int(len(f[s(f)])), fill_rate=round(float(X[s(X)].filled.mean()), 4), pnl0=round(float((f[s(f)].hit - f[s(f)].bid).mean()), 4) if len(f[s(f)]) else None,
                                    ci_game=boot(f[s(f)].hit - f[s(f)].bid, f[s(f)].gk) if len(f[s(f)]) > 5 else None)
                            for h, s in (('early_le_11-20', lambda z: z.date <= '2026-11-20'), ('late_11-21_27', lambda z: z.date > '2026-11-20'))}
        res['cells'][k] = c
n_days = D.date.nunique(); res['n_days'] = int(n_days)
json.dump(res, open(os.path.join(SL, 'exp12_idea33_results.json'), 'w'), indent=1, default=float)
print({k: v for k, v in res.items() if k not in ('cells', 'fee_sources')})
for k, c in res['cells'].items(): print(k, {kk: vv for kk, vv in c.items() if kk not in ('by_sport',)})
