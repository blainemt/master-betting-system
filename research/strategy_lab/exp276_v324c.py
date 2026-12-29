#!/usr/bin/env python3
"""Exp 276 (V-324c fat-tail refit of Exp 265 r) + Exp 277 (|S|>=30 NO rungs, DEC09A check). Spec exp276_SPEC_v324c_fattail.md (hash exp276_SHA256.txt). PAPER, read-only.
  python3 research/strategy_lab/exp276_v324c.py extract   recorder -> exp276_data/spread_runs.json (no outcomes)
  python3 research/strategy_lab/exp276_v324c.py score     Exp 276 + 277 cells -> exp276_results.json"""
import os, sys, json, math, datetime, collections, warnings
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True; warnings.filterwarnings('ignore')
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import t as tdist, skewnorm, norm
import exp265_cbb_ml_resid as E65
import exp251_cbb_normal_fit as E51
import exp247_cbb_dog_shadow as S7
X, F = E65.X, E65.F; PT = E65.PT; ROOT = E65.ROOT; SEED = 20261209
DD = os.path.join(H, 'exp276_data'); RF = os.path.join(DD, 'spread_runs.json'); lg = E65.lg
FAMS = ['normal', 't3', 't5', 't8', 't15', 'skewnorm']
def extract():
    os.makedirs(DD, exist_ok=True); tip, gid = E65.tipmap(); runs = collections.defaultdict(lambda: collections.defaultdict(dict)); lead = {}
    for l in open(E65.REC):
        if 'KXNCAAMBSPREAD' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('series') != 'KXNCAAMBSPREAD' or r.get('floor_strike') is None: continue
        code = r['event_ticker'].split('-')[1]
        if code not in tip: continue
        ld = (tip[code] - X.ep(r['observed_at'])) / 3600.0
        if not (0 < ld <= 3): continue
        yb, ya = r.get('yb'), r.get('ya')
        if yb is None or ya is None or not (0 < yb < ya < 1): continue
        runs[code][r['run_id']][r['ticker']] = (float(yb), float(ya), float(r['floor_strike'])); lead[(code, r['run_id'])] = ld
    out = {}
    for code, rr in runs.items():
        d = datetime.datetime.fromtimestamp(tip[code], PT).strftime('%Y-%m-%d')
        out[code] = dict(date=d, game_id=gid.get(code), runs={rid: dict(lead=lead[(code, rid)], q={k: list(v) for k, v in q.items()}) for rid, q in rr.items() if len(q) >= 3})
    json.dump(dict(built_at=F.now_pt(), events=out), open(RF, 'w')); print('events', len(out), 'size MB', round(os.path.getsize(RF) / 1e6, 2))
# ---- families ----
def Cfun(fam):
    if fam.startswith('t'): df = int(fam[1:]); return lambda z, a=0.0: tdist.cdf(z, df)
    return lambda z, a=0.0: skewnorm.cdf(z, a)
def fit_fam(pts, fam):
    pts = [(t, x, p) for t, x, p in pts if 0.02 <= p <= 0.98]; teams = sorted({t for t, _, _ in pts})
    if len(pts) < 3 or len({x for _, x, _ in pts}) < 2 or not (1 <= len(teams) <= 2): return None
    A = teams[0]; isA = np.array([t == A for t, _, _ in pts]); xs = np.array([x for _, x, _ in pts]); ps = np.array([p for _, _, p in pts]); C = Cfun(fam); sk = fam == 'skewnorm'
    def prob(th, xs=xs, isA=isA):
        loc, sc = th[0], th[1]; a = th[2] if sk else 0.0
        return np.where(isA, 1 - C((xs - loc) / sc, a), C((-xs - loc) / sc, a))
    best = None
    for s0 in (-30, -15, 0, 15, 30):
        for a0 in ((-2.0, 0.0, 2.0) if sk else (None,)):
            th0 = [s0, 11.0] + ([a0] if sk else []); lo = [-80, 3] + ([-8] if sk else []); hi = [80, 40] + ([8] if sk else [])
            try: o = least_squares(lambda th: prob(th) - ps, th0, bounds=(lo, hi))
            except Exception: continue
            if o.success and (best is None or o.cost < best.cost): best = o
    if best is None: return None
    th = best.x; loc, sc = float(th[0]), float(th[1]); a = float(th[2]) if sk else 0.0
    med = loc if not sk else float(loc + sc * skewnorm.ppf(0.5, a))
    fav = A if med > 0 else (teams[1] if len(teams) > 1 else None)
    if fav is None: return None
    pA = float(1 - C((0 - loc) / sc, a)); pfav = pA if fav == A else 1 - pA
    atb = bool(abs(loc) >= 79.9 or sc <= 3.001 or sc >= 39.99 or (sk and abs(a) >= 7.99))
    return dict(fam=fam, A=A, loc=loc, scale=sc, shape=a, S=abs(med), fav=fav, p_fav=pfav, rmse=float(np.sqrt(np.mean((prob(th) - ps) ** 2))), at_bound=atb, n_points=len(pts))
def fit_any(pts, fam):
    if fam == 'normal':
        f = E51.fit(pts)
        if not f or f['fav'] is None: return None
        teams = sorted({t for t, _, p in pts if 0.02 <= p <= 0.98}); A = teams[0]; loc = f['S'] if f['fav'] == A else -f['S']
        return dict(fam='normal', A=A, loc=loc, scale=f['sd'], shape=0.0, S=f['S'], fav=f['fav'], p_fav=E51.Phi(f['S'] / f['sd']), rmse=f['rmse'], at_bound=bool(f['sd'] <= 3.001 or f['sd'] >= 39.99 or f['S'] >= 79.9), n_points=f['n_points'])
    return fit_fam(pts, fam)
def rung_p(f, team, x):
    """P(team wins by over x) under fit f"""
    if f['fam'] == 'normal': C = lambda z, a=0.0: norm.cdf(z)
    else: C = Cfun(f['fam'])
    return float(1 - C((x - f['loc']) / f['scale'], f['shape'])) if team == f['A'] else float(C((-x - f['loc']) / f['scale'], f['shape']))
def pts_of(q): return [(S7.team(tk), x, (b + a) / 2) for tk, (b, a, x) in q.items()]
# ---- stats helpers (same as E65) ----
def slope(Z, nd_events):
    if len(Z) < 10: return dict(n=len(Z))
    r = np.array([z[0] for z in Z]); y = np.array([z[1] for z in Z]); A_ = np.column_stack([np.ones(len(r)), r]); b = np.linalg.lstsq(A_, y, rcond=None)[0]; rng = np.random.default_rng(SEED); bs = []
    for _ in range(1000): ix = rng.integers(0, len(r), len(r)); bs.append(np.linalg.lstsq(A_[ix], y[ix], rcond=None)[0][1])
    dd = sorted(nd_events)
    return dict(n_events=len(Z), date_min=dd[0], date_max=dd[-1], n_days=len(dd), flag='TOO SHORT' if len(dd) < 14 else 'ok', slope_pts_per_logit=round(float(b[1]), 3), CI95_event=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)])
def info(S):
    dd = sorted({x['legdate'] for x in S}); return dict(n=len(S), n_games=len({x['game'] for x in S}), date_min=dd[0] if dd else None, date_max=dd[-1] if dd else None, n_days=len(dd), flag='ok' if len(dd) >= 14 else 'TOO SHORT')
def mean_cell(S, key='e'):
    if len(S) < 3: return dict(n=len(S), note='too few')
    m, ci = X.boot_mean([x[key] for x in S], [x['game'] for x in S]); return dict(**info(S), mean_c=X.pp(m), CI95_game=[X.pp(ci[0]), X.pp(ci[1])], mean_ask=round(float(np.mean([x['ask'] for x in S])), 4), hit=round(float(np.mean([x['y'] for x in S])), 4))
def diff_cell(A, B_):
    if len(A) < 3 or len(B_) < 3: return dict(n_a=len(A), n_b=len(B_), note='too few')
    d, ci = X.boot_diff([x['e'] for x in A], [x['game'] for x in A], [x['e'] for x in B_], [x['game'] for x in B_]); return dict(**info(A + B_), n_a=len(A), n_b=len(B_), diff_c=X.pp(d), CI95_game=[X.pp(ci[0]), X.pp(ci[1])])
# ---- Exp 276 ----
def exp276(R, universe='orig'):
    live_evf = E65.EVF
    if universe == 'orig': E65.EVF = os.path.join(DD, 'exp265_events_orig_12c444222.json')
    evs, legs, cov, agree = E65.rows(dmax='2026-12-09'); E65.EVF = live_evf
    if universe == 'orig':
        tip, _ = E65.tipmap(); late = lambda c: (lambda d: d.strftime('%Y-%m-%d') == '2026-12-09' and d.hour >= 13)(datetime.datetime.fromtimestamp(tip[c], PT))
        drop = {e['code'] for e in evs if late(e['code'])}; evs = [e for e in evs if e['code'] not in drop]; legs = [x for x in legs if x['event'] not in drop]; cov['dropped_dec9_tip_ge_1pm_PT'] = len(drop)
    out = dict(universe=universe, coverage=dict(cov), n_events_ok=len(evs), n_events_with_margin=sum(1 for e in evs if e.get('margin_fav') is not None), n_legs=len(legs)); fits = {}; mism = 0; missing = 0
    for e in evs:
        rr = R['events'].get(e['code'], {}).get('runs', {}).get(e['run_id'])
        if rr is None: missing += 1; continue
        pts = pts_of(rr['q']); fits[e['code']] = {fam: fit_any(pts, fam) for fam in FAMS}
        f0 = fits[e['code']]['normal']
        if f0 is None or abs(f0['S'] - e['S']) > 1e-6 or abs(f0['scale'] - e['sd']) > 1e-6: mism += 1
    out['ladder_missing'] = missing; out['normal_mismatch_vs_events_json'] = mism; out['cells'] = 0
    legs_by = collections.defaultdict(list)
    for x in legs: legs_by[x['event']].append(x)
    sign = collections.defaultdict(list); table = {}
    for fam in FAMS:
        rows = []; flips = fails = bound = 0; rm = []
        for e in evs:
            f = fits.get(e['code'], {}).get(fam)
            if f is None: fails += 1; continue
            bound += f['at_bound']; rm.append(f['rmse'])
            pfav = e['p_win_fav'] if f['fav'] == e['fav'] else 1 - e['p_win_fav']; r = lg(pfav) - lg(f['p_fav'])
            mf = e.get('margin_fav'); mfk = None if mf is None else (mf if f['fav'] == e['fav'] else -mf)
            rows.append(dict(code=e['code'], date=e['date'], r=r, S=f['S'], mf=mfk, same_fav=(f['fav'] == e['fav']), r0=e['r']))
            flips += f['fav'] != e['fav']
        Zf = [(x['r'], x['mf'] - x['S']) for x in rows if x['mf'] is not None]; df_ = {x['date'] for x in rows if x['mf'] is not None}
        full = slope(Zf, df_); Zs = [(x['r'], x['mf'] - x['S']) for x in rows if x['mf'] is not None and x['S'] < 15]; small = slope(Zs, {x['date'] for x in rows if x['mf'] is not None and x['S'] < 15})
        use = [x for x in rows if x['same_fav']]; cuts = np.percentile([x['r'] for x in use], [20, 40, 60, 80]); qd = {x['code']: int(np.searchsorted(cuts, x['r'], side='right')) for x in use}
        L = [dict(l, q=qd[l['event']]) for l in legs if l['event'] in qd]; T = [x for x in L if x['q'] == 4]; Rr = [x for x in L if x['q'] < 4]; top = diff_cell(T, Rr)
        out['cells'] += 3; table[fam] = dict(n_fits=len(rows), fit_failures=fails, fav_flips_vs_normal=flips, mean_rmse=round(float(np.mean(rm)), 5), share_at_bound=round(bound / max(1, len(rows)), 3), corr_r_vs_r0=round(float(np.corrcoef([x['r'] for x in rows], [x['r0'] for x in rows])[0, 1]), 3), r_sd=round(float(np.std([x['r'] for x in rows])), 4), FULL_slope=full, SMALL_S_slope=small, TOP_minus_rest_e=top)
        for k, v in (('FULL', full), ('SMALL', small)): sign[k].append((fam, v.get('slope_pts_per_logit'), (v.get('CI95_event') or [None])[0]))
        sign['TOP'].append((fam, top.get('diff_c'), (top.get('CI95_game') or [None])[0]))
    out['families'] = table
    b = table['normal']; out['baseline_check'] = dict(FULL_expected=[9.482, 2.823, 19.932], FULL_got=[b['FULL_slope'].get('slope_pts_per_logit')] + b['FULL_slope'].get('CI95_event', []), SMALL_expected=[8.825, -23.039, 39.52], SMALL_got=[b['SMALL_S_slope'].get('slope_pts_per_logit')] + b['SMALL_S_slope'].get('CI95_event', []), TOP_expected=[7.0, -1.21, 15.17], TOP_got=[b['TOP_minus_rest_e'].get('diff_c')] + b['TOP_minus_rest_e'].get('CI95_game', []))
    sh = {k: dict(positive_point=sum(1 for _, p, _ in v if p is not None and p > 0), CI_lower_gt0=sum(1 for _, _, lo in v if lo is not None and lo > 0), of=len(v), detail=[(f, p, lo) for f, p, lo in v]) for k, v in sign.items()}; out['sign_share'] = sh
    nn = [x for x in sign['FULL'] if x[0] != 'normal']
    surv = sh['FULL']['positive_point'] == 6 and sh['FULL']['CI_lower_gt0'] >= 4 and sh['SMALL']['positive_point'] >= 5
    dns = sum(1 for _, p, lo in nn if lo is None or lo <= 0) >= 3 or sum(1 for _, p, lo in nn if p is None or p <= 0) >= 2
    out['verdict'] = 'SURVIVES (lead only)' if surv else ('DOES NOT SURVIVE' if dns else 'MIXED'); out['verdict'] += ' | IN-SAMPLE, n_days 9 = TOO SHORT'; out['fits'] = fits; return out
# ---- Exp 277 ----
def exp277(R, fits):
    import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    ev = {}; cov = collections.Counter()
    for code, e in R['events'].items():
        if not ('2026-12-01' <= e['date'] <= '2026-12-09') or not e['runs']: cov['no_spread_run_or_out_of_dates'] += 1; continue
        rid = min(e['runs'], key=lambda k: e['runs'][k]['lead']); q = e['runs'][rid]['q']; f = fit_any(pts_of(q), 'normal')
        if f is None: cov['fit_failed'] += 1; continue
        ev[code] = dict(date=e['date'], rid=rid, q=q, f=f, lead=e['runs'][rid]['lead'])
    cov['events'] = len(ev); cov['events_S_ge_30'] = sum(1 for v in ev.values() if v['f']['S'] >= 30)
    cand = []
    for code, v in ev.items():
        for tk, (b, a, x) in v['q'].items():
            ask, bid = 1 - b, 1 - a
            if not (0 < bid < ask < 1 and 0.85 <= ask <= 0.95): continue
            team = S7.team(tk); cand.append(dict(code=code, tk=tk, team=team, x=x, ask=ask, mid=(ask + bid) / 2, S=v['f']['S'], date=v['date'], role='fav' if team == v['f']['fav'] else 'dog'))
    need = sorted({c['tk'] for c in cand if c['tk'] not in res and c['tk'] not in voids})
    if need: r = SS.settle_status(need, res=res, voids=voids, label='exp277'); cov['settle_gets'] = r.get('status_gets')
    legs = []
    for c in cand:
        r = res.get(c['tk'])
        if r not in ('yes', 'no'): cov['unsettled_or_void_excluded'] += 1; continue
        y = 1.0 if r == 'no' else 0.0; legs.append(dict(c, y=y, e=X.e_leg(y, c['ask']), game=c['code'], legdate=c['date']))
    A = [x for x in legs if x['S'] >= 30]; C = [x for x in legs if x['S'] < 30]
    for x in A:
        f_n = ev[x['code']]['f']; x['pNO_normal'] = 1 - rung_p(f_n, x['team'], x['x']); ft = fit_any(pts_of(ev[x['code']]['q']), 't5'); x['pNO_t5'] = None if ft is None else 1 - rung_p(ft, x['team'], x['x'])
    out = dict(coverage=dict(cov), a_S_ge_30=dict(**mean_cell(A), TOO_FEW=len({x['game'] for x in A}) < 20), b_control_S_lt_30=mean_cell(C), c_diff=diff_cell(A, C), cells=3)
    out['a_role_split'] = {r: mean_cell([x for x in A if x['role'] == r]) for r in ('fav', 'dog')}
    if A: out['a_model_fair_NO'] = dict(mean_pNO_normal=round(float(np.mean([x['pNO_normal'] for x in A])), 4), mean_pNO_t5=round(float(np.mean([x['pNO_t5'] for x in A if x['pNO_t5'] is not None])), 4), mean_ask=round(float(np.mean([x['ask'] for x in A])), 4), hit=round(float(np.mean([x['y'] for x in A])), 4))
    out['a_legs'] = [dict(code=x['code'], tk=x['tk'], date=x['date'], S=round(x['S'], 1), x=x['x'], ask=x['ask'], y=x['y'], role=x['role']) for x in A]
    # DEC09A check
    tk = 'KXNCAAMBSPREAD-26DEC09UNHMARQ-MARQ50'; code = '26DEC09UNHMARQ'; d = dict(ticker=tk)
    if code in R['events'] and R['events'][code]['runs']:
        e = R['events'][code]; rid = min(e['runs'], key=lambda k: e['runs'][k]['lead']); q = e['runs'][rid]['q']; d.update(run=rid, lead_h=round(e['runs'][rid]['lead'], 3), rung_quote=q.get(tk), n_rungs=len(q))
        pts = pts_of(q); d['fits'] = {}
        for fam in FAMS:
            f = fit_any(pts, fam)
            if f is None: d['fits'][fam] = None; continue
            sd_eq = f['scale']; d['fits'][fam] = dict(S_median=round(f['S'], 2), fav=f['fav'], scale=round(f['scale'], 2), shape=round(f['shape'], 2), rung_x=49.5, rung_minus_S_in_scale_units=round((49.5 - f['S']) / f['scale'], 2), pNO=round(1 - rung_p(f, 'MARQ', 49.5), 4), rmse=round(f['rmse'], 5), at_bound=f['at_bound'])
        d['quote_ask_NO'] = None if q.get(tk) is None else round(1 - q[tk][0], 3)
        res_ = res.get(tk); d['settlement'] = res_
    else: d['note'] = 'no spread run in recorder for this event'
    import pandas as pd
    g = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'games.parquet'), columns=['game_id', 'final', 'game_day', 'home_abbr', 'away_abbr', 'home_score', 'away_score']); gg = g[(g.game_day == '2026-12-09') & ((g.home_abbr == 'MARQ') | (g.away_abbr == 'MARQ'))]
    d['games_parquet'] = gg.to_dict('records'); out['DEC09A_marquette'] = d; return out
def score():
    R = json.load(open(RF)); a = exp276(R, 'orig'); a.pop('fits'); s_ = exp276(R, 'refreshed'); s_.pop('fits'); b = exp277(R, None); out = dict(run_at=F.now_pt(), exp276_PRIMARY_original_universe=a, exp276_SENSITIVITY_refreshed_universe=s_, exp277=b, m_cells=a['cells'] + b['cells'])
    json.dump(out, open(os.path.join(H, 'exp276_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, indent=1, default=float)[:9000])
if __name__ == '__main__': dict(extract=extract, score=score)[sys.argv[1]]()
