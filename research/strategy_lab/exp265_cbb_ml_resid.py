#!/usr/bin/env python3
"""Exp 265 (IDEA-324): CBB Kalshi winner-mid vs Exp 251 spread-ladder fit residual r. Spec exp265_SPEC_batch.md section B (hash exp265_SHA256.txt). PAPER, read-only; public GET /markets for settlement only (cached).
  python3 exp265_cbb_ml_resid.py build      read-only pass over recorder quotes.jsonl -> exp265_data/events.json (no outcomes)
  python3 exp265_cbb_ml_resid.py settle     public GETs for missing fav-rung results (cache pools/results_public_cache.jsonl)
  python3 exp265_cbb_ml_resid.py score      in-sample tables -> exp265_cbb_ml_resid_results.{json,md}
  python3 exp265_cbb_ml_resid.py freeze     write exp265_forward/frozen.json (quintile cutoffs from in-sample r; once)
  python3 exp265_cbb_ml_resid.py fwd_score  forward ledger (leg date >= 2026-12-10): rebuild + settle + gate"""
import os, sys, json, math, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp251_cbb_normal_fit as E51
import exp247_cbb_dog_shadow as S7
import exp221_forward as F21
import exp239_nba_threes_tails as A9
import exp259_batch as Bt
X, F, M = Bt.X, Bt.F, Bt.M; PT = A9.PT; ROOT = Bt.ROOT
REC = E51.REC; EGM = E51.EGM; D = os.path.join(H, 'exp265_data'); EVF = os.path.join(D, 'events.json'); FW = os.path.join(H, 'exp265_forward'); FWD0 = '2026-12-10'
lg = lambda p: math.log(min(max(p, 1e-4), 1 - 1e-4) / (1 - min(max(p, 1e-4), 1 - 1e-4)))
def tipmap():
    tip = {}; gid = {}; egm = json.load(open(EGM))
    for code, g in egm.items():
        if g and g.get('start_utc'): tip[code] = datetime.datetime.fromisoformat(str(g['start_utc']).replace(' ', 'T')).timestamp(); gid[code] = g.get('game_id')
    for l in open(S7.LOG):
        if '"ncaab"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') != 'ncaab' or not r.get('event') or not r.get('tip'): continue
        code = r['event'].split('-')[1]
        tip.setdefault(code, X.ep(r['tip'])); gid.setdefault(code, r.get('game_id'))
    return tip, gid
def build():
    os.makedirs(D, exist_ok=True); tip, gid = tipmap(); runs = collections.defaultdict(lambda: collections.defaultdict(lambda: dict(g={}, s={}))); n = 0
    for l in open(REC):
        if 'KXNCAAMBGAME' not in l and 'KXNCAAMBSPREAD' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        se = r.get('series')
        if se not in ('KXNCAAMBGAME', 'KXNCAAMBSPREAD'): continue
        code = r['event_ticker'].split('-')[1]
        if code not in tip: continue
        lead = (tip[code] - X.ep(r['observed_at'])) / 3600.0
        if not (0 < lead <= 3): continue
        yb, ya = r.get('yb'), r.get('ya')
        if yb is None or ya is None or not (0 < yb < ya < 1): continue
        n += 1; slot = runs[code][r['run_id']]; slot['lead'] = lead
        if se == 'KXNCAAMBGAME': slot['g'][r['ticker']] = (yb, ya)
        elif r.get('floor_strike') is not None: slot['s'][r['ticker']] = (yb, ya, float(r['floor_strike']))
    ev = {}
    for code, rr in runs.items():
        ok = [(v['lead'], rid) for rid, v in rr.items() if v['g'] and len(v['s']) >= 3]
        if not ok: ev[code] = dict(code=code, status='no_run_with_both', has_game=any(v['g'] for v in rr.values()), has_spread=any(v['s'] for v in rr.values())); continue
        lead, rid = min(ok); v = rr[rid]
        pts = [(S7.team(tk), x, (b + a) / 2) for tk, (b, a, x) in v['s'].items()]
        f = E51.fit(pts)
        tipd = datetime.datetime.fromtimestamp(tip[code], PT).strftime('%Y-%m-%d')
        if f is None or f['fav'] is None: ev[code] = dict(code=code, status='fit_failed', date=tipd); continue
        fav = f['fav']; pw = []
        for tk, (b, a) in v['g'].items():
            t = tk.split('-')[-1]; m = (b + a) / 2
            if t == fav: pw.append(m)
            elif t not in ('TIE',): pw.append(1 - m)
        if not pw: ev[code] = dict(code=code, status='no_winner_quote_usable', date=tipd); continue
        p = float(np.mean(pw)); pl = E51.Phi(f['S'] / f['sd']); r_ = lg(p) - lg(pl)
        legs = [dict(ticker=tk, X=x, bid=b, ask=a, mid=(b + a) / 2) for tk, (b, a, x) in v['s'].items() if S7.team(tk) == fav and 0.03 < (b + a) / 2 < 0.97]
        ev[code] = dict(code=code, status='ok', date=tipd, run_id=rid, lead=round(lead, 3), fav=fav, S=f['S'], sd=f['sd'], rmse=f['rmse'], n_points=f['n_points'], p_win_fav=p, p_ladder=pl, r=r_, n_winner_quotes=len(pw), game_id=gid.get(code), legs=legs)
    json.dump(dict(built_at=F.now_pt(), quotes_used=n, events=ev), open(EVF, 'w')); c = collections.Counter(e['status'] for e in ev.values()); print('quotes', n, dict(c))
def results():
    res, cp = F21.results(); r2, _ = A9.load_results()
    for k, v in r2.items(): res.setdefault(k, v)
    return res, cp
def settle(max_get=4000):
    E = json.load(open(EVF))['events']; res, cp = results(); today = datetime.datetime.now(PT).strftime('%Y-%m-%d')
    tks = [l['ticker'] for e in E.values() if e['status'] == 'ok' and e['date'] < today for l in e['legs']]
    n = F21.settle_public(tks, res, cp, max_get=max_get); print('GETs', n, 'missing after', sum(1 for t in tks if t not in res), 'of', len(tks))
def margins():
    g = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'games.parquet'), columns=['game_id', 'final', 'home_score', 'away_score'])
    g = g[g.final == True]; return {str(int(r.game_id)): float(r.home_score - r.away_score) for r in g.itertuples()}
def rows(dmin=None, dmax=None):
    E = json.load(open(EVF))['events']; res, _ = results(); mg = margins(); evs = []; legs = []; c = collections.Counter(); agree = collections.Counter()
    for code, e in E.items():
        c['status_' + e['status']] += 1
        if e['status'] != 'ok': continue
        if dmin and e['date'] < dmin: continue
        if dmax and e['date'] > dmax: continue
        hm = code.endswith(e['fav']); m = mg.get(str(e.get('game_id'))) if e.get('game_id') else None
        mf = None if m is None else (m if hm else -m); e['margin_fav'] = mf; evs.append(e)
        for l in e['legs']:
            rr = res.get(l['ticker'])
            if rr not in ('yes', 'no'): c['leg_unsettled'] += 1; continue
            y = 1.0 if rr == 'yes' else 0.0
            if mf is not None: agree['agree' if (mf > l['X']) == (y == 1) else 'disagree'] += 1
            legs.append(dict(l, y=y, e=X.e_leg(y, l['ask']), hm=y - l['mid'], game=code, legdate=e['date'], r=e['r'], event=code))
    return evs, legs, c, agree
def info(S):
    dd = sorted({x['legdate'] for x in S}); return dict(n=len(S), n_games=len({x['game'] for x in S}), date_min=dd[0] if dd else None, date_max=dd[-1] if dd else None, n_days=len(dd), flag='ok' if len(dd) >= 14 else 'TOO SHORT')
def cell(S, key, label):
    Bt.Reg.n += 1
    if len(S) < 3: return dict(label=label, n=len(S))
    m, ci = X.boot_mean([x[key] for x in S], [x['game'] for x in S]); return dict(label=label, **info(S), mean_c=X.pp(m), CI95_game=[X.pp(ci[0]), X.pp(ci[1])], ask=round(float(np.mean([x['ask'] for x in S])), 4))
def dif(A, B_, key, label):
    Bt.Reg.n += 1
    if len(A) < 3 or len(B_) < 3: return dict(label=label, n_a=len(A), n_b=len(B_))
    d, ci = X.boot_diff([x[key] for x in A], [x['game'] for x in A], [x[key] for x in B_], [x['game'] for x in B_]); return dict(label=label, **info(A + B_), n_a=len(A), n_b=len(B_), diff_c=X.pp(d), CI95_game=[X.pp(ci[0]), X.pp(ci[1])])
def slope(evs):
    Bt.Reg.n += 1; Z = [(e['r'], e['margin_fav'] - e['S']) for e in evs if e.get('margin_fav') is not None]
    if len(Z) < 10: return dict(n=len(Z))
    r = np.array([z[0] for z in Z]); y = np.array([z[1] for z in Z]); A_ = np.column_stack([np.ones(len(r)), r]); b = np.linalg.lstsq(A_, y, rcond=None)[0]
    rng = np.random.default_rng(20261209); bs = []
    for _ in range(1000):
        ix = rng.integers(0, len(r), len(r)); bs.append(np.linalg.lstsq(A_[ix], y[ix], rcond=None)[0][1])
    dd = sorted({e['date'] for e in evs if e.get('margin_fav') is not None})
    return dict(n_events=len(Z), date_min=dd[0], date_max=dd[-1], n_days=len(dd), intercept=round(float(b[0]), 3), slope_pts_per_logit=round(float(b[1]), 3), CI95_event=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)], r_sd=round(float(r.std()), 4), resid_mean=round(float(y.mean()), 3))
def tables(evs, legs, cuts, tag):
    out = {}
    q = lambda r: int(np.searchsorted(cuts, r, side='right'))
    for x in legs: x['q'] = q(x['r'])
    for k in range(5):
        S = [x for x in legs if x['q'] == k]; out[f'Q{k + 1}_e'] = cell(S, 'e', f'{tag} r quintile {k + 1} e at ask'); out[f'Q{k + 1}_hit_mid'] = cell(S, 'hm', f'{tag} r quintile {k + 1} hit-mid')
    T = [x for x in legs if x['q'] == 4]; Rr = [x for x in legs if x['q'] < 4]
    out['TOP_minus_rest_e'] = dif(T, Rr, 'e', f'{tag} TOP quintile minus rest e'); out['TOP_minus_rest_hit_mid'] = dif(T, Rr, 'hm', f'{tag} TOP quintile minus rest hit-mid')
    out['slope'] = slope(evs); return out
def score():
    Bt.Reg.n = 0; evs, legs, c, agree = rows(dmax='2026-12-09'); out = dict(spec='exp265_SPEC_batch.md section B', run_at=F.now_pt(), coverage=dict(c), margin_vs_kalshi=dict(agree))
    E = json.load(open(EVF))['events']; out['coverage'].update(events_total=len(E), events_ok=len(evs), events_with_margin=sum(1 for e in evs if e.get('margin_fav') is not None), legs_settled=len(legs))
    rs = np.array([e['r'] for e in evs]); cuts = list(np.percentile(rs, [20, 40, 60, 80])); out['r_cutoffs'] = [round(float(v), 5) for v in cuts]
    out['r_summary'] = dict(mean=round(float(rs.mean()), 4), sd=round(float(rs.std()), 4), p5=round(float(np.percentile(rs, 5)), 4), p95=round(float(np.percentile(rs, 95)), 4))
    out['primary'] = tables(evs, legs, cuts, 'IS')
    p = out['primary']; s = p['slope'].get('slope_pts_per_logit'); d = p['TOP_minus_rest_e']
    if s is not None and s <= 0: v = 'KILL'
    elif s is not None and s > 0 and d.get('CI95_game', [0])[0] > 0: v = 'PASS'
    else: v = 'INCONCLUSIVE'
    nd = len({x['legdate'] for x in legs}); out['verdict'] = v + (' (TOO SHORT: n_days %d < 14 -> forward ledger)' % nd if nd < 14 else '')
    out['nov28_29'] = 'none (recorder starts Dec 1)'
    out['V324a_NBA'] = 'no data: no synchronous NBA winner + spread ladder extract exists; not run (no new snapshots.db pass per spec)'
    out['m_cells'] = Bt.Reg.n; json.dump(out, open(os.path.join(H, 'exp265_cbb_ml_resid_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 265 IDEA-324 ({out['run_at']}) cells {Bt.Reg.n}"]
    for k, v_ in out.items():
        if isinstance(v_, dict) and k == 'primary':
            for kk, vv in v_.items(): t.append(f"- {kk}: {json.dumps(vv, default=float)}")
        else: t.append(f"- {k}: {json.dumps(v_, default=float)}")
    open(os.path.join(H, 'exp265_cbb_ml_resid_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(t))
def freeze():
    os.makedirs(FW, exist_ok=True); fp = os.path.join(FW, 'frozen.json')
    if os.path.exists(fp): print('already frozen'); return
    R = json.load(open(os.path.join(H, 'exp265_cbb_ml_resid_results.json')))
    P = dict(r_cutoffs=R['r_cutoffs'], forward_from=FWD0, frozen_at=F.now_pt(), gate=dict(min_leg_dates=14, min_events=150, min_top_legs=300), rule='PASS iff TOP-minus-rest e game CI lower > 0 AND slope > 0; KILL iff slope <= 0; else INCONCLUSIVE; one look')
    json.dump(P, open(fp, 'w'), indent=1); print(json.dumps(P))
def fwd_score():
    P = json.load(open(os.path.join(FW, 'frozen.json'))); build(); settle(max_get=1500); Bt.Reg.n = 0
    evs, legs, c, agree = rows(dmin=FWD0); evs = [e for e in evs if e['date'] < datetime.datetime.now(PT).strftime('%Y-%m-%d')]
    out = dict(ts=F.now_pt(), n_events=len(evs), n_legs=len(legs))
    if legs:
        out.update(tables(evs, legs, P['r_cutoffs'], 'FWD')); nd = len({x['legdate'] for x in legs}); nt = sum(1 for x in legs if x['q'] == 4)
        out['gate_met'] = bool(nd >= 14 and len(evs) >= 150 and nt >= 300); lf = os.path.join(FW, 'LOOK.json')
        if out['gate_met'] and not os.path.exists(lf):
            s = out['slope'].get('slope_pts_per_logit'); d = out['TOP_minus_rest_e']
            out['verdict'] = 'KILL' if s <= 0 else ('PASS' if d['CI95_game'][0] > 0 else 'INCONCLUSIVE'); json.dump(out, open(lf, 'w'), indent=1, default=float)
    open(os.path.join(FW, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float)[:2000])
if __name__ == '__main__': dict(build=build, settle=settle, score=score, freeze=freeze, fwd_score=fwd_score)[sys.argv[1]]()
