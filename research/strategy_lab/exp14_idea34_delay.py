#!/usr/bin/env python3
"""Strategy Lab Exp 14 (IDEA-2026-11-29-34): entry delay with a skip rule. PAPER ONLY, no orders/RFQs/resting bids.
Universe: Exp 12 legs (exp12_cache/exp12_legs.json): 6,861 favourite legs, de-vig in [.70,.80), Nov 6-27.
Our price on a print = yp if side == 'yes' else np. A seller of our contract = a taker of the opposite side (tk != side).
snapshot spread s = yes_ask + no_ask - 1; snapshot ask = `ask`.

FROZEN DEFINITIONS (written before any B-A was computed):
  Window W(T) = prints with snapshot < ts <= T, where T = game_start - k min, k in {120, 60, 30}.
  (i)  last-print rule: the last print of our side in W(T) has price <= ask - thr.
  (ii) flow rule: let Cs = contracts on seller-initiated prints (tk != side) and Cb = contracts on buyer-initiated prints in W(T).
       Net seller share NS = (Cs - Cb) / (Cs + Cb). Flow is "down >= thr" iff NS >= 0.5 (at least 75% of contracts were
       seller-initiated) AND the contract-weighted VWAP of our side over W(T) is <= ask - thr.
  PRIMARY skip = (i) OR (ii), thr = 2c. Variant thr = 3c. Ablations (secondary): (i) only, (ii) only.
  SECONDARY reference: the same rules measured against the snapshot MID (ask - s/2) instead of the ask, because with a median
       3c spread an ordinary print at the bid is already >= 2c below the ask.
  No print in W(T): never skip, buy at the snapshot ask (B = A on that leg).
  Bought with a print: PRIMARY price = last print + 0.5*s (can be below the ask); variant 'floor_ask' = max(ask, last + 0.5*s).
  All prices are capped at 0.99. P&L per contract = hit - price (no fees, as in the spec; both arms are takers).
  B - A is per OFFERED leg: B_pnl (0 if skipped) - A_pnl (hit - ask).
Pass bar (late half Nov 21-27, primary cell T-60 / 2c / ask ref / conservative price): B-A >= +1 pt with CI > 0;
skipped legs hit <= snapshot ask - 2 pts; >= 60% bought. Kill if the late-half B-A CI includes 0.
Game-clustered bootstrap with 2,000 draws; night-clustered for the primary cells."""
import json, os, datetime as dt
import numpy as np, pandas as pd
SL = os.path.dirname(os.path.abspath(__file__))
L = json.load(open(os.path.join(SL, 'exp12_cache/exp12_legs.json')))
B_ = 2000
def ts(x): return dt.datetime.fromisoformat(x.replace('Z', '+00:00')).timestamp()
def boot(v, cl, seed=14):
    v = np.asarray(v, float); cl = np.asarray(cl)
    if len(v) < 2: return None
    u, inv = np.unique(cl, return_inverse=True)
    if len(u) < 2: return None
    S = np.bincount(inv, v); N = np.bincount(inv).astype(float)
    idx = np.random.default_rng(seed).integers(0, len(u), (B_, len(u)))
    r = np.sort(S[idx].sum(1) / N[idx].sum(1))
    return [round(float(r[int(.025 * B_)]), 4), round(float(r[int(.975 * B_)]), 4)]
legs = []
for l in L:
    F = l['side']; s = round(l['yes_ask'] + l['no_ask'] - 1, 4); g0 = ts(l['game_start']); sn = ts(l['snapshot_pt'])
    tr = sorted(((ts(t['ts']), t['yp'] if F == 'yes' else t['np'], t['tk'] != F, t['c']) for t in (l['trades'] or [])), key=lambda z: z[0])
    tr = [t for t in tr if sn < t[0] <= g0]
    legs.append(dict(date=l['date'], gk=l['gk'], sport=l['sport'], ask=l['ask'], s=s, hit=l['hit'], g0=g0, tr=tr))
rows = []
for k in (120, 60, 30):
    for lg in legs:
        T = lg['g0'] - 60 * k; w = [t for t in lg['tr'] if t[0] <= T]
        r = dict(k=k, date=lg['date'], gk=lg['gk'], sport=lg['sport'], ask=lg['ask'], s=lg['s'], hit=lg['hit'], anyprint=bool(w))
        if w:
            Cs = sum(t[3] for t in w if t[2]); Cb = sum(t[3] for t in w if not t[2]); tot = Cs + Cb
            r.update(last=w[-1][1], ns=(Cs - Cb) / tot if tot else 0.0, vwap=sum(t[1] * t[3] for t in w) / tot if tot else w[-1][1])
        rows.append(r)
D = pd.DataFrame(rows)
D['half'] = np.where(D.date <= '2026-11-20', 'early_le_11-20', 'late_11-21_27')
D['A'] = D.hit - D.ask
res = dict(paper_only=True, exp='Exp 14', idea='IDEA-2026-11-29-34', n_legs=len(legs), legs_any_print_snapshot_to_start=int(sum(1 for l in legs if l['tr'])),
           definitions=__doc__, cells={})
for ref in ('ask', 'mid'):
    for thr in (0.02, 0.03):
        for rule in ('primary_or', 'lastprint_only', 'flow_only'):
            for price in ('conservative', 'floor_ask'):
                for k in (120, 60, 30):
                    X = D[D.k == k].copy(); refp = X.ask if ref == 'ask' else X.ask - X.s / 2
                    lp = X.anyprint & (X['last'] <= refp - thr + 1e-9)
                    fl = X.anyprint & (X.ns >= 0.5) & (X.vwap <= refp - thr + 1e-9)
                    skip = {'primary_or': lp | fl, 'lastprint_only': lp, 'flow_only': fl}[rule]
                    bp = np.where(X.anyprint, X['last'].fillna(0) + 0.5 * X.s, X.ask)
                    if price == 'floor_ask': bp = np.maximum(bp, X.ask)
                    bp = np.minimum(bp, 0.99)
                    X['skip'] = skip.values; X['bp'] = bp; X['B'] = np.where(X.skip, 0.0, X.hit - X.bp); X['BA'] = X.B - X.A
                    for h in ('late_11-21_27', 'early_le_11-20', 'full'):
                        Y = X if h == 'full' else X[X.half == h]; sk = Y[Y.skip]; bo = Y[~Y.skip]
                        c = dict(n=int(len(Y)), n_games=int(Y.gk.nunique()), n_nights=int(Y.date.nunique()), pct_bought=round(float(1 - Y.skip.mean()), 4), pct_skipped=round(float(Y.skip.mean()), 4),
                                 pct_any_print_by_T=round(float(Y.anyprint.mean()), 4),
                                 B_minus_A=round(float(Y.BA.mean()), 4), B_minus_A_ci_game=boot(Y.BA, Y.gk),
                                 A_pnl=round(float(Y.A.mean()), 4), A_pnl_ci_game=boot(Y.A, Y.gk),
                                 B_pnl_per_offered_leg=round(float(Y.B.mean()), 4),
                                 n_skipped=int(len(sk)), skipped_hit_minus_ask=round(float((sk.hit - sk.ask).mean()), 4) if len(sk) else None,
                                 skipped_hit_minus_ask_ci_game=boot(sk.hit - sk.ask, sk.gk) if len(sk) > 2 else None,
                                 n_bought=int(len(bo)), bought_hit_minus_Bprice=round(float((bo.hit - bo.bp).mean()), 4) if len(bo) else None,
                                 bought_hit_minus_Bprice_ci_game=boot(bo.hit - bo.bp, bo.gk) if len(bo) > 2 else None,
                                 bought_mean_Bprice_minus_ask=round(float((bo.bp - bo.ask).mean()), 4) if len(bo) else None)
                        if ref == 'ask' and rule == 'primary_or' and price == 'conservative':
                            c['B_minus_A_ci_night'] = boot(Y.BA, Y.date); c['skipped_hit_minus_ask_ci_night'] = boot(sk.hit - sk.ask, sk.date) if len(sk) > 2 else None
                            c['by_sport'] = {sp: dict(n=int((Y.sport == sp).sum()), pct_skipped=round(float(Y[Y.sport == sp].skip.mean()), 4), B_minus_A=round(float(Y[Y.sport == sp].BA.mean()), 4)) for sp in sorted(Y.sport.unique())}
                        res['cells'][f'ref={ref}|thr={int(thr*100)}c|{rule}|{price}|T-{k}|{h}'] = c
P = 'ref=ask|thr=2c|primary_or|conservative|T-60|late_11-21_27'; c = res['cells'][P]
res['primary_cell'] = P
res['pass_bar'] = dict(B_minus_A_ge_1pt_ci_gt0=bool(c['B_minus_A'] >= .01 and c['B_minus_A_ci_game'][0] > 0),
                       skipped_hit_le_ask_minus_2pts=bool(c['skipped_hit_minus_ask'] is not None and c['skipped_hit_minus_ask'] <= -.02),
                       bought_ge_60pct=bool(c['pct_bought'] >= .6), kill_late_ci_includes_0=bool(c['B_minus_A_ci_game'][0] <= 0 <= c['B_minus_A_ci_game'][1]))
json.dump(res, open(os.path.join(SL, 'exp14_idea34_results.json'), 'w'), indent=1)
for key in [k for k in res['cells'] if '|primary_or|conservative|' in k and 'ref=ask' in k] + [k for k in res['cells'] if 'T-60|late' in k]:
    c = res['cells'][key]; print(key, {x: c[x] for x in ('n', 'n_games', 'pct_bought', 'pct_any_print_by_T', 'B_minus_A', 'B_minus_A_ci_game', 'skipped_hit_minus_ask', 'skipped_hit_minus_ask_ci_game', 'bought_hit_minus_Bprice', 'A_pnl')})
print(res['pass_bar'])
