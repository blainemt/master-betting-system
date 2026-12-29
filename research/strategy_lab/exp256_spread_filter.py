#!/usr/bin/env python3
"""Exp 256: spread<=2c filter on OUR placed legs (leg_grades rows EXCLUDED). Spec exp256_SPEC_spread_filter.md (hash-locked first). PAPER, read-only.
  python3 exp256_spread_filter.py extract   build tickets + read-only spread observation pass (snapshots.db mode=ro, tracker, recorder) -> exp256_data/
  python3 exp256_spread_filter.py prewarm   public batch GETs for unsettled placed-leg tickers
  python3 exp256_spread_filter.py score     tables, controls, spec curve, ticket level, verdict -> exp256_spread_filter_results.json/.md
  python3 exp256_spread_filter.py freeze --date D | fwd_score   (only used if the PASS rule fires)"""
import os, sys, json, glob, math, collections, datetime, hashlib, sqlite3
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp233_placed_veto as P
import exp239_nba_threes_tails as A9
import exp247_cbb_dog_shadow as S7
import exp253_scout252 as E3
M, F, L = X.M, X.F, X.L
ROOT = X.ROOT; D = os.path.join(H, 'exp256_data'); TK = os.path.join(D, 'tickets.json'); OBS = os.path.join(D, 'spread_obs.json'); E237 = os.path.join(H, 'exp237_backfill'); PT = A9.PT
CAP = os.path.join(ROOT, 'research', 'ncaab', 'capture'); DB = 'file:/workspace/master-betting/data/snapshots.db?mode=ro'
THR = (0.01, 0.02, 0.03, 0.05); LEAD = 3 * 3600
def num(v):
    try: return None if v is None else float(v)
    except Exception: return None
def tparse(s):
    if s is None: return None
    try:
        s = str(s).replace('Z', '+00:00'); d = datetime.datetime.fromisoformat(s)
        if d.tzinfo is None: d = d.replace(tzinfo=PT)
        return d.timestamp()
    except Exception: return None
def sport_of(t):
    for p, s in (('KXNBA', 'nba'), ('KXNHL', 'nhl'), ('KXNFL', 'nfl'), ('KXNCAAMB', 'cbb'), ('KXNCAAF', 'cfb')):
        if t.startswith(p): return s
    return 'other'
def rspread(g):
    s = num(g.get('side_spread'))
    if s is not None and 0 < s < 0.6: return s, 'receipt:side_spread'
    for a, b in (('side_ask', 'side_bid'), ('ask_at_place', 'bid_at_place'), ('yes_ask_at_place', 'yes_bid_at_place'), ('ask_now', 'bid_now'), ('live_ask', 'live_bid')):
        x, y = num(g.get(a)), num(g.get(b))
        if x is not None and y is not None and 0 <= y < x <= 1: return round(x - y, 4), f'receipt:{a}/{b}'
    return None, None
def build_tickets():
    rows = P.jsonl_rows(); placed = {}
    for r in rows:
        if r.get('event') in ('accept_fill', 'accept_fill_reconstructed') or (r.get('event') is None and r.get('order_id')):
            for k in (r.get('ticker'), r.get('market_ticker'), r.get('mve')):
                if k and str(k).startswith('KXMVE'): placed.setdefault(k, r)
    cand = collections.defaultdict(list)
    for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'real_bets', '*.json'))):
        try: d = json.load(open(f))
        except Exception: continue
        legs = P.legs_of(d)
        if not legs: continue
        tk = (d.get('ticker') or d.get('mve')) if isinstance(d, dict) else None; base = os.path.basename(f)
        if tk is None:
            for k in placed:
                if k.split('-')[-1] in base: tk = k; break
        if tk in placed: cand[tk].append(('receipt', legs))
    for f in sorted(glob.glob(os.path.join(ROOT, 'research', 'live_snipe', '*', 'placed*.json'))):
        try: d = json.load(open(f))
        except Exception: continue
        legs = P.legs_of(d); tk = (d.get('ticker') or d.get('mve')) if isinstance(d, dict) else None
        if legs and tk in placed: cand[tk].append(('placed_file', legs))
    for tk, r in placed.items():
        if P.legs_of(r): cand[tk].append(('jsonl_row', P.legs_of(r)))
    lk = json.load(open(os.path.join(E237, 'lacking_tickets.json')))['tickets']; cj = json.load(open(os.path.join(E237, 'raw', 'combo_legs.json'))); ca = json.load(open(os.path.join(E237, 'raw', 'candle_asks.json')))
    T = {}
    for tk, r in placed.items():
        tp = None
        for k in ('placed_at', 'ts_pt', 'fill_time_utc', 'fill_ts_utc', 'ts_rfq'):
            tp = tparse(r.get(k))
            if tp: break
        if tp is None and tk in lk: tp = tparse(lk[tk].get('placed_at'))
        stake = num(r.get('stake')) or num(r.get('stake_allin')) or num(r.get('total_cost')) or ((num(r.get('cost')) or 0) + (num(r.get('fees')) or 0)) or (num(lk.get(tk, {}).get('stake'))); contracts = num(r.get('contracts')) or num(lk.get(tk, {}).get('contracts'))
        legs = collections.OrderedDict(); src = None
        for s, lg in cand.get(tk, []):
            src = src or s
            for g in lg:
                t = g.get('ticker') or g.get('market_ticker')
                if not t: continue
                side = g.get('side') or 'yes'; rec = legs.setdefault((t, side), dict(ticker=t, side=side, ask=None, ask_src=None, spread=None, spread_src=None))
                if rec['ask'] is None:
                    for f_ in ('side_ask', 'ask', 'live_ask'):
                        if num(g.get(f_)) is not None: rec['ask'] = num(g.get(f_)); rec['ask_src'] = 'receipt:' + f_; break
                if rec['spread'] is None:
                    sp, ss = rspread(g)
                    if sp is not None: rec['spread'] = sp; rec['spread_src'] = ss
        if not legs and cj.get(tk, {}).get('status') == 'ok':
            src = 'backfill'
            for l in cj[tk]['legs']:
                a = ca.get(f"{tk}|{l['market_ticker']}|{l['side']}", {}).get('ask'); legs[(l['market_ticker'], l['side'])] = dict(ticker=l['market_ticker'], side=l['side'], ask=a, ask_src='candle' if a is not None else None, spread=None, spread_src=None)
        T[tk] = dict(ticket=tk, placed_at=tp, stake=stake, contracts=contracts, src=src, legs=list(legs.values()))
    return T
def extract():
    os.makedirs(D, exist_ok=True); T = build_tickets(); json.dump(T, open(TK, 'w'), default=float); need = {l['ticker'] for t in T.values() for l in t['legs']}
    tps = [t['placed_at'] for t in T.values() if t['placed_at']]; lo = min(tps) - 86400; print('tickets', len(T), 'with time', len(tps), 'unique tickers', len(need), flush=True)
    obs = collections.defaultdict(list)
    for l in open(S7.LOG):
        try: r = json.loads(l)
        except Exception: continue
        t = r.get('ticker')
        if t in need and r.get('ask') is not None and r.get('bid') is not None and r.get('logged_at'):
            e = tparse(r['logged_at']); a, b = float(r['ask']), float(r['bid'])
            if e and 0 <= b < a <= 1: obs[t].append((e, round(a - b, 4), 'tracker'))
    n1 = sum(len(v) for v in obs.values()); print('tracker obs', n1, flush=True)
    for l in open(os.path.join(CAP, 'quotes.jsonl')):
        if '"ticker": "' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        t = r.get('ticker')
        if t in need and r.get('ya') is not None and r.get('yb') is not None:
            e = tparse(r.get('observed_at'))
            if e and 0 <= r['yb'] < r['ya'] <= 1: obs[t].append((e, round(r['ya'] - r['yb'], 4), 'recorder'))
    n2 = sum(len(v) for v in obs.values()) - n1; print('recorder obs', n2, flush=True)
    c = sqlite3.connect(DB, uri=True, timeout=60); iso = datetime.datetime.fromtimestamp(lo, datetime.timezone.utc).strftime('%Y-%m-%d'); n3 = 0; scanned = 0
    for t, fa, yb, ya in c.execute("select ticker, fetched_at, yes_bid, yes_ask from kalshi_ladder_snapshot where fetched_at >= ?", (iso,)):
        scanned += 1
        if t in need and yb is not None and ya is not None:
            try: yb, ya = float(yb), float(ya)
            except Exception: continue
            if 0 <= yb < ya <= 1:
                e = tparse(fa)
                if e: obs[t].append((e, round(ya - yb, 4), 'snapshots')); n3 += 1
    print('snapshots scanned', scanned, 'obs', n3, flush=True)
    json.dump({k: sorted(v) for k, v in obs.items()}, open(OBS, 'w')); print('wrote', OBS, os.path.getsize(OBS), hashlib.sha256(open(OBS, 'rb').read()).hexdigest())
def prewarm():
    from concurrent.futures import ThreadPoolExecutor
    import exp241_placed_decomp as P41
    T = json.load(open(TK)); tk = sorted({l['ticker'] for t in T.values() for l in t['legs']}); res, scal = A9.load_results(); r2, cp = F.results(); need = [t for t in tk if t not in res and t not in scal and t not in r2]; print('tickers', len(tk), 'missing', len(need), flush=True)
    batches = [need[i:i + 40] for i in range(0, len(need), 40)]
    def one(b):
        d = P41.gj('/trade-api/v2/markets?limit=200&tickers=' + ','.join(b)); got = {m['ticker']: m for m in (d or {}).get('markets', []) or []}; miss = [t for t in b if t not in got]
        if miss:
            d2 = P41.gj('/trade-api/v2/historical/markets?limit=200&tickers=' + ','.join(miss))
            for m in (d2 or {}).get('markets', []) or []: got[m['ticker']] = m
        return got
    n = 0
    with ThreadPoolExecutor(6) as ex:
        for got in ex.map(one, batches):
            for t, m in got.items():
                n += 1
                if m.get('status') in ('finalized', 'settled') and m.get('result') in ('yes', 'no'): open(cp, 'a').write(json.dumps(dict(ticker=t, result=m['result'], fetched_at=F.now_pt())) + '\n')
    print('fetched markets', n)
# ---------------- scoring
def load():
    T = json.load(open(TK)); obs = json.load(open(OBS)); res, scal = A9.load_results(); r2, _ = F.results()
    for k, v in r2.items(): res.setdefault(k, v)
    return T, obs, res, scal
def spread_at(leg, tp, obs):
    if leg['spread'] is not None: return leg['spread'], leg['spread_src'], 0.0
    if tp is None: return None, None, None
    best = None
    for e, sp, src in obs.get(leg['ticker'], []):
        if e <= tp and tp - e <= LEAD and (best is None or e > best[0]): best = (e, sp, src)
    return (None, None, None) if best is None else (best[1], 'obs:' + best[2], (tp - best[0]) / 3600.0)
def period(pd_): return 'LATE' if pd_ >= '2026-12-02' else ('N2829' if '2026-11-28' <= pd_ <= '2026-11-29' else 'EARLY')
def legs_table(T, obs, res, scal):
    U = {}; cnt = collections.Counter(); inst = collections.defaultdict(list)
    for tk in sorted(T, key=lambda t: T[t]['placed_at'] or 1e18):
        t = T[tk]
        for l in t['legs']: inst[(l['ticker'], l['side'])].append((t, l))
    for k, lst in inst.items():
        t0, l0 = lst[0]; ask = next((l['ask'] for t, l in lst if l['ask'] is not None), None)
        if ask is None or not (0.02 < ask < 0.99): cnt['no_or_extreme_ask'] += 1; continue
        r = res.get(k[0])
        if r not in ('yes', 'no'): cnt['unsettled_or_scalar'] += 1; continue
        if t0['placed_at'] is None: cnt['no_time'] += 1; continue
        sp, ss, lead = spread_at(l0, t0['placed_at'], obs); pdate = datetime.datetime.fromtimestamp(t0['placed_at'], PT).strftime('%Y-%m-%d'); y = 1.0 if r == k[1] else 0.0
        U[k] = dict(ticker=k[0], side=k[1], sport=sport_of(k[0]), game=M.gk(k[0]), legdate=pdate, per=period(pdate), y=y, ask=ask, e=X.e_leg(y, ask), spread=sp, spread_src=ss, lead_h=lead, n_tickets=len(lst))
        cnt['spread_known' if sp is not None else 'spread_unknown'] += 1
    return U, cnt
def band_of(a): return '<.60' if a < .60 else ('.60-.80' if a < .80 else ('.80-.90' if a < .90 else '>=.90'))
EE = lambda x: x['e']
def dcell(S, thr, label):
    A = [x for x in S if x['spread'] <= thr + 1e-9]; B = [x for x in S if x['spread'] > thr + 1e-9]; E3.Reg.n += 1; o = dict(label=label, thr=thr, n_kept=len(A), n_dropped=len(B))
    if A: o['kept'] = E3.cl(A, label + ' kept e', EE)
    if B: o['dropped'] = E3.cl(B, label + ' dropped e', EE)
    if len(A) >= 5 and len(B) >= 5:
        d, cg = X.boot_diff([x['e'] for x in A], [x['game'] for x in A], [x['e'] for x in B], [x['game'] for x in B]); dd, cd = X.boot_diff([x['e'] for x in A], [x['legdate'] for x in A], [x['e'] for x in B], [x['legdate'] for x in B])
        o['diff_c'] = X.pp(d); o['CI95_game'] = [X.pp(cg[0]), X.pp(cg[1])]; o['CI95_date'] = [X.pp(dd - 0 if False else cd[0]), X.pp(cd[1])]
        dts = [x['legdate'] for x in S]; o['date_min'] = min(dts); o['date_max'] = max(dts); o['n_days'] = len(set(dts)); o['flag'] = 'TOO SHORT (n_days<14)' if len(set(dts)) < 14 else 'ok'
    return o
def ols(S, sports):
    bands = ['.60-.80', '.80-.90', '>=.90']; cols = []
    for x in S:
        row = [1.0, 1.0 if x['spread'] > 0.02 + 1e-9 else 0.0] + [1.0 if band_of(x['ask']) == b else 0.0 for b in bands] + [1.0 if x['side'] == 'no' else 0.0] + [1.0 if x['sport'] == s else 0.0 for s in sports]; cols.append(row)
    Xm = np.array(cols); y = np.array([x['e'] for x in S]); gm = np.array([x['game'] for x in S]); ug, gi = np.unique(gm, return_inverse=True); idx = [np.where(gi == i)[0] for i in range(len(ug))]
    b0 = np.linalg.lstsq(Xm, y, rcond=None)[0]; rng = np.random.default_rng(20261209); bs = []
    for _ in range(1000):
        pick = np.concatenate([idx[i] for i in rng.integers(0, len(ug), len(ug))]); Xb, yb = Xm[pick], y[pick]
        try: bs.append(np.linalg.lstsq(Xb, yb, rcond=None)[0][1])
        except Exception: pass
    return dict(wide_coef_c=X.pp(b0[1]), CI95_game=[X.pp(np.percentile(bs, 2.5)), X.pp(np.percentile(bs, 97.5))], n=len(S), games=len(ug))
def ols_plain(S):
    y = np.array([x['e'] for x in S]); w = np.array([1.0 if x['spread'] > 0.02 + 1e-9 else 0.0 for x in S]); gm = np.array([x['game'] for x in S]); ug, gi = np.unique(gm, return_inverse=True); idx = [np.where(gi == i)[0] for i in range(len(ug))]; rng = np.random.default_rng(20261209)
    f = lambda ii: y[ii][w[ii] == 1].mean() - y[ii][w[ii] == 0].mean(); bs = []
    for _ in range(1000):
        pick = np.concatenate([idx[i] for i in rng.integers(0, len(ug), len(ug))])
        if 0 < w[pick].sum() < len(pick): bs.append(f(pick))
    return dict(wide_minus_kept_c=X.pp(f(np.arange(len(y)))), CI95_game=[X.pp(np.percentile(bs, 2.5)), X.pp(np.percentile(bs, 97.5))])
def spec_curve(K):
    sc = []
    for thr in THR:
        for side in ('yes', 'no', 'both'):
            for sp in ('all', 'nba', 'nhl', 'cbb', 'nfl'):
                S = [x for x in K if (side == 'both' or x['side'] == side) and (sp == 'all' or x['sport'] == sp)]; nk = sum(1 for x in S if x['spread'] <= thr + 1e-9); nd = len(S) - nk
                if nk < 20 or nd < 20: sc.append(dict(thr=thr, side=side, sport=sp, n_kept=nk, n_dropped=nd, used=False)); continue
                E3.Reg.n += 1; A = [x for x in S if x['spread'] <= thr + 1e-9]; B = [x for x in S if x['spread'] > thr + 1e-9]; d, cg = X.boot_diff([x['e'] for x in A], [x['game'] for x in A], [x['e'] for x in B], [x['game'] for x in B])
                sc.append(dict(thr=thr, side=side, sport=sp, n_kept=nk, n_dropped=nd, used=True, diff_c=X.pp(d), CI95_game=[X.pp(cg[0]), X.pp(cg[1])]))
    ok = [r for r in sc if r['used']]; pos = sum(1 for r in ok if r['diff_c'] > 0); clr = sum(1 for r in ok if r['CI95_game'][0] > 0); sh = pos / max(1, len(ok)); sc2 = clr / max(1, len(ok))
    return dict(specs=sc, n_used=len(ok), share_positive=round(sh, 3), share_CI_lower_gt0=round(sc2, 3), freeze_worthy=bool(sh >= .75 and sc2 >= .25))
def ticket_level(T, obs, res, scal, U):
    out = {}; rows = []; ex = collections.Counter()
    for tk, t in T.items():
        if t['placed_at'] is None or not t['stake'] or not t['contracts'] or not t['legs']: ex['no_time_stake_or_legs'] += 1; continue
        ys = []; sps = []; bad = False
        for l in t['legs']:
            r = res.get(l['ticker'])
            if r not in ('yes', 'no'): bad = True; break
            ys.append(1.0 if r == l['side'] else 0.0); sp, ss, _ = spread_at(l, t['placed_at'], obs); sps.append(sp)
        if bad: ex['unsettled_or_scalar_leg'] += 1; continue
        rows.append(dict(ticket=tk, n=len(ys), win=all(ys), stake=t['stake'], payout=t['contracts'] if all(ys) else 0.0, sp=sps, per=period(datetime.datetime.fromtimestamp(t['placed_at'], PT).strftime('%Y-%m-%d'))))
    out['excluded'] = dict(ex); out['n_tickets_settled'] = len(rows)
    for lab, R in (('all', rows), ('large>=10legs', [r for r in rows if r['n'] >= 10])):
        o = dict(n_tickets=len(R), wins=sum(1 for r in R if r['win']), stake=round(sum(r['stake'] for r in R), 2), payout=round(sum(r['payout'] for r in R), 2), leg_spread_known_share=round(float(np.mean([sum(1 for s in r['sp'] if s is not None) / r['n'] for r in R])), 3) if R else None)
        o['roi_all'] = round((o['payout'] - o['stake']) / o['stake'], 3) if o['stake'] else None; o['by_threshold'] = {}
        ev = [r for r in R if all(s is not None for s in r['sp'])]; o['n_all_legs_known'] = len(ev)
        for thr in THR:
            S_ = [r for r in ev if all(s <= thr + 1e-9 for s in r['sp'])]; stk = sum(r['stake'] for r in S_); pay = sum(r['payout'] for r in S_); o['by_threshold'][f'{int(thr*100)}c'] = dict(survivors=len(S_), wins=sum(1 for r in S_ if r['win']), stake=round(stk, 2), payout=round(pay, 2), roi=round((pay - stk) / stk, 3) if stk else None)
        o['mean_leg_survival_share_2c_known_legs'] = round(float(np.mean([np.mean([1.0 if s <= .02 + 1e-9 else 0.0 for s in r['sp'] if s is not None]) for r in R if any(s is not None for s in r['sp'])])), 3) if R else None; out[lab] = o
    return out
def score():
    E3.Reg.n = 0; T, obs, res, scal = load(); U, cnt = legs_table(T, obs, res, scal); allL = list(U.values()); K = [x for x in allL if x['spread'] is not None]; out = dict(run_at=datetime.datetime.now(PT).isoformat(timespec='seconds'))
    out['tickets'] = dict(n=len(T), by_src=dict(collections.Counter(t['src'] for t in T.values())), with_time=sum(1 for t in T.values() if t['placed_at']))
    out['legs'] = dict(counts=dict(cnt), n_unique_settled=len(allL), n_known=len(K), spread_src=dict(collections.Counter((x['spread_src'] or 'unknown').split(':')[0] + ':' + ((x['spread_src'] or 'unknown').split(':')[1] if ':' in (x['spread_src'] or '') and x['spread_src'].startswith('obs') else '') for x in allL)),
                       known_by_sport=dict(collections.Counter(x['sport'] for x in K)), all_by_sport=dict(collections.Counter(x['sport'] for x in allL)), known_by_period=dict(collections.Counter(x['per'] for x in K)), all_by_period=dict(collections.Counter(x['per'] for x in allL)),
                       known_dates=[min(x['legdate'] for x in K), max(x['legdate'] for x in K)] if K else None)
    out['keep_counts'] = {f'{int(t*100)}c': dict(kept=sum(1 for x in K if x['spread'] <= t + 1e-9), dropped=sum(1 for x in K if x['spread'] > t + 1e-9)) for t in THR}
    P_ = {}
    for per in ('ALL', 'EARLY', 'LATE', 'N2829'):
        S = [x for x in K if per == 'ALL' or x['per'] == per]; o = {'pooled': dcell(S, 0.02, f'{per} pooled 2c')}
        for side in ('yes', 'no'): o[side] = dcell([x for x in S if x['side'] == side], 0.02, f'{per} {side} 2c')
        for sp in ('nba', 'nhl', 'nfl', 'cbb', 'cfb'):
            Z = [x for x in S if x['sport'] == sp]
            if sum(1 for x in Z if x['spread'] <= .02 + 1e-9) >= 30 and sum(1 for x in Z if x['spread'] > .02 + 1e-9) >= 30: o[sp] = dcell(Z, 0.02, f'{per} {sp} 2c')
        P_[per] = o
    out['primary'] = P_
    bt = {}
    for bn in ('<.60', '.60-.80', '.80-.90', '>=.90'):
        for cls in ('kept', 'dropped'):
            Z = [x for x in K if band_of(x['ask']) == bn and ((x['spread'] <= .02 + 1e-9) == (cls == 'kept'))]; bt[f'{bn}|{cls}'] = E3.cl(Z, f'ask {bn} {cls} e', EE) if Z else dict(n=0)
    out['band_x_spread'] = bt; wide = np.array([1.0 if x['spread'] > .02 + 1e-9 else 0.0 for x in K]); out['corr_wide_ask'] = round(float(np.corrcoef(wide, [x['ask'] for x in K])[0, 1]), 3) if K else None
    sports = sorted({x['sport'] for x in K}); ctl = {}
    for per in ('ALL', 'LATE'):
        S = [x for x in K if per == 'ALL' or x['per'] == per]
        if len(S) > 50 and 0 < sum(1 for x in S if x['spread'] > .02 + 1e-9) < len(S): E3.Reg.n += 3; ctl[per] = dict(unadjusted=ols_plain(S), adj_band_side=ols(S, []), adj_band_side_sport=ols(S, sports[1:]))
    out['controls'] = ctl; out['spec_curve'] = spec_curve(K); out['ticket_level'] = ticket_level(T, obs, res, scal, U)
    late = P_['LATE']['pooled']; adj = ctl.get('LATE', {}).get('adj_band_side', {})
    c1 = out['spec_curve']['freeze_worthy']; c2 = bool(late.get('CI95_game') and late['CI95_game'][0] > 0); c3 = bool(adj.get('CI95_game') and adj['CI95_game'][1] < 0)
    out['pass_rule'] = dict(spec_curve_freeze_worthy=c1, late_diff_CI_lower_gt0=c2, late_adjusted_wide_coef_CI_upper_lt0=c3); out['verdict'] = 'PASS: freeze forward ledger' if (c1 and c2 and c3) else 'NOT PASS: no ledger'
    out['m'] = dict(cells=E3.Reg.n); json.dump(out, open(os.path.join(H, 'exp256_spread_filter_results.json'), 'w'), indent=1, default=float)
    def fmt(c): return f"n {c['n']} games {c['n_games']} {c['date_min']}..{c['date_max']} days {c['n_days']} {c['flag']} hit {c['hit']} ask {c['ask']} e {c['value']} g{c['CI95_game']} d{c['CI95_date']}" if c.get('n') else 'n 0'
    t = [f"# Exp 256 ({out['run_at']}) spread<=2c filter on placed legs (no leg_grades); cells {E3.Reg.n}; verdict {out['verdict']}", json.dumps(dict(tickets=out['tickets'], legs=out['legs'], keep_counts=out['keep_counts'], pass_rule=out['pass_rule'], corr_wide_ask=out['corr_wide_ask']), default=float)]
    for per, o in P_.items():
        for k, v in o.items():
            t.append(f"- {per}|{k}: kept {v['n_kept']} dropped {v['n_dropped']} diff {v.get('diff_c')} game{v.get('CI95_game')} date{v.get('CI95_date')} {v.get('date_min')}..{v.get('date_max')} days {v.get('n_days')} {v.get('flag')}")
            for kk in ('kept', 'dropped'):
                if kk in v: t.append(f"    {kk}: {fmt(v[kk])}")
    for k, v in bt.items(): t.append(f"- band {k}: {fmt(v)}")
    t.append('controls: ' + json.dumps(ctl, default=float)); t.append('spec_curve: ' + json.dumps({a: b for a, b in out['spec_curve'].items() if a != 'specs'})); t.append('ticket_level: ' + json.dumps(out['ticket_level'], default=float))
    open(os.path.join(H, 'exp256_spread_filter_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(x[:300] for x in t[:2])); print('cells', E3.Reg.n, out['verdict'], out['pass_rule'])
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    {'extract': extract, 'prewarm': prewarm, 'score': score}.get(c, lambda: print(__doc__))()
