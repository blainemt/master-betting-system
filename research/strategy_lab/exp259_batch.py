#!/usr/bin/env python3
"""Exp 259-262 (IDEA-319, IDEA-320, IDEA-321, Scout #254). Spec exp259_SPEC_batch.md (hash exp259_SHA256.txt). PAPER, read-only, public GETs only.
  python3 exp259_batch.py e259 | e260 | e261 | e262   -> exp25N_*_results.json/.md"""
import os, sys, json, math, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp225_drift_dose as X
import exp228_band_control as B
import exp252_vetoA_split as V2
import exp253_scout252 as E3
F, M, L = X.F, X.M, X.L
ROOT = L.ROOT; SEED = 20261209
class Reg: n = 0
EE = lambda x: X.e_leg(x['y'], x['ask'])
def info(S):
    dd = [x['legdate'] for x in S]
    return dict(n=len(S), n_games=len({x['game'] for x in S}), date_min=min(dd) if dd else None, date_max=max(dd) if dd else None, n_days=len(set(dd)), flag='TOO SHORT (n_days<14)' if len(set(dd)) < 14 else 'ok')
def cell(S, label, f=EE):
    Reg.n += 1
    if not S: return dict(label=label, n=0)
    v = [f(x) for x in S]; m, cg = X.boot_mean(v, [x['game'] for x in S])
    return dict(label=label, **info(S), hit=round(float(np.mean([x['y'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4), value_c=X.pp(m), CI95_game=[X.pp(cg[0]), X.pp(cg[1])])
def diff(A, Bb, label, f=EE):
    Reg.n += 1
    if len(A) < 3 or len(Bb) < 3: return dict(label=label, n_a=len(A), n_b=len(Bb), diff_c=None)
    d, cg = X.boot_diff([f(x) for x in A], [x['game'] for x in A], [f(x) for x in Bb], [x['game'] for x in Bb])
    return dict(label=label, **info(A + Bb), n_a=len(A), n_b=len(Bb), games_a=len({x['game'] for x in A}), games_b=len({x['game'] for x in Bb}), e_a_c=X.pp(np.mean([f(x) for x in A])), e_b_c=X.pp(np.mean([f(x) for x in Bb])), diff_c=X.pp(d), CI95_game=[X.pp(cg[0]), X.pp(cg[1])])
def ols(S, flag, ctrls, label):
    """e ~ 1 + flag + ctrls (list of functions x->float); game-cluster bootstrap of the flag coefficient."""
    Reg.n += 1
    Xm = np.array([[1.0, float(flag(x))] + [float(c(x)) for c in ctrls] for x in S]); y = np.array([EE(x) for x in S]); gm = np.array([x['game'] for x in S])
    ug, gi = np.unique(gm, return_inverse=True); idx = [np.where(gi == i)[0] for i in range(len(ug))]
    b0 = np.linalg.lstsq(Xm, y, rcond=None)[0]; rng = np.random.default_rng(SEED); bs = []
    for _ in range(1000):
        pick = np.concatenate([idx[i] for i in rng.integers(0, len(ug), len(ug))]); bs.append(np.linalg.lstsq(Xm[pick], y[pick], rcond=None)[0][1])
    return dict(label=label, **info(S), coef_c=X.pp(b0[1]), CI95_game=[X.pp(np.percentile(bs, 2.5)), X.pp(np.percentile(bs, 97.5))])
def opg(S):
    b = {}
    for x in S:
        h = hashlib.sha1(f"{x['ticker']}|{x['side']}".encode()).hexdigest()
        if x['game'] not in b or h < b[x['game']][0]: b[x['game']] = (h, x)
    return [v[1] for v in b.values()]
def dump(name, out):
    out['m_cells'] = Reg.n; json.dump(out, open(os.path.join(H, name + '.json'), 'w'), indent=1, default=float)
    lines = [f"# {name} ({F.now_pt()}) cells {Reg.n}"]
    def walk(d, pre=''):
        for k, v in d.items():
            if isinstance(v, dict) and ('label' in v or 'n' in v) and not any(isinstance(w, dict) for w in v.values()): lines.append(f"- {pre}{k}: {json.dumps(v, default=float)}")
            elif isinstance(v, dict): walk(v, pre + k + '|')
            else: lines.append(f"- {pre}{k}: {json.dumps(v, default=float)}")
    walk(out); open(os.path.join(H, name + '.md'), 'w').write('\n'.join(lines) + '\n'); print('\n'.join(lines))
def bandf(cuts):
    return [(lambda x, lo=lo, hi=hi: lo - 1e-9 <= x['ask'] < hi) for lo, hi in zip(cuts[1:-1], cuts[2:])]
# ---------------- Exp 259 ----------------
def e259():
    Reg.n = 0; U = V2.rows(lambda d: '2026-12-03' <= d <= '2026-12-09'); S, ng = V2.settle(U)
    for x in S: x['p'] = x['cal_p'] if x['cal_p'] is not None else x['model_p']; x['R'] = x['p'] < x['ask'] - 0.02; x['Rm'] = x['model_p'] < x['ask'] - 0.02
    out = dict(spec='exp259_SPEC_batch.md', run_at=F.now_pt(), n_rows=len(U), n_settled=len(S), public_GET=ng, universe=info(S), by_sport=dict(collections.Counter(x['sport'] for x in S)), n_R=sum(x['R'] for x in S))
    R = [x for x in S if x['R']]; K = [x for x in S if not x['R']]
    out['A_primary_R_minus_K'] = diff(R, K, 'tracker Dec3-9 e(p<ask-2pp) - e(rest)')
    out['A_R_e'] = cell(R, 'removed legs e (Exp 217 statistic)'); out['A_K_e'] = cell(K, 'kept legs e')
    oR, oK = opg(R), opg(K); out['A_opg_R_minus_K'] = diff(oR, oK, 'one leg per game R - K')
    sports = sorted({x['sport'] for x in S}); sides = ['no']
    ctr = bandf([0, .78, .85, .90]) + [lambda x: x['side'] == 'no'] + [(lambda x, s=s: x['sport'] == s) for s in sports[1:]]
    out['A_ols_R_band_side_sport'] = ols(S, lambda x: x['R'], ctr, 'R coef | ask band + side + sport')
    out['A_modelp_only_R_minus_K'] = diff([x for x in S if x['Rm']], [x for x in S if not x['Rm']], 'p=model_p only: R - K')
    out['V319a_by_sport'] = {sp: diff([x for x in R if x['sport'] == sp], [x for x in K if x['sport'] == sp], f'{sp} R - K') for sp in ('ncaab', 'nba', 'nhl')}
    ci = out['A_primary_R_minus_K'].get('CI95_game'); out['verdict'] = 'VETO SUPPORTED' if ci and ci[1] < 0 else 'KILLED'
    # B: Exp 217 universe, legs both loaders price
    import exp217_retro as R7, exp258_noLG_loader as N
    lgo = L.lg_unique(L.lg_latest()); lgo = lgo[lgo.ask.notna()]; memb = set(zip(lgo.ticker, lgo.side))   # leg_grades: MEMBERSHIP ONLY
    c = L.lg_unique(N.clean_latest()); c = c[c.ask.notna()].copy(); c['both'] = [(t, s) in memb for t, s in zip(c.ticker, c.side)]
    out['B_counts'] = dict(lg_priced=len(memb), clean_priced=int(len(c)), both=int(c.both.sum()), clean_only=int((~c.both).sum()))
    cx = c[(c.legdate != '2026-12-08') & c.p.notna()]
    def rem(d, lab, col='p'):
        Reg.n += 1; d = d[d[col].notna()]; r = R7.removal(d, (d[col] < d.ask - 0.02).values, lab); return {k: r.get(k) for k in ('label', 'n_legs', 'n_games', 'n_days', 'date_min', 'date_max', 'flag', 'n_removed', 'removed_hit', 'removed_mean_ask', 'removed_e_pp', 'removed_e_CI95_pp', 'p_one_sided')}
    out['B_V1p_both_priced'] = rem(cx[cx.both], 'V1p on legs both loaders price (clean values), ex Dec 8')
    out['B_V1p_clean_only'] = rem(cx[~cx.both], 'V1p on clean-only (added) priced legs, ex Dec 8')
    out['B_V1p_all_clean'] = rem(cx, 'V1p all clean legs, ex Dec 8 (= Exp 258 rerun)')
    cm = c[(c.legdate != '2026-12-08') & c.model_p.notna() & c.both]; out['B_V1p_both_modelp_only'] = rem(cm, 'V1p both-priced, p = model_p only', 'model_p')
    out['B_both_by_month'] = {mo: rem(cx[cx.both & (cx.legdate.str[:7] == mo)], f'V1p both-priced {mo}') for mo in sorted(cx.legdate.str[:7].unique())}
    dump('exp259_idea319_results', out)
# ---------------- Exp 260 ----------------
NBAP = ('KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT')
def tracker_props(series, d0, d1):
    nt = B.near_tip_rows(); U = []
    for (tk, sd), (lead, r) in nt.items():
        ser = tk.split('-')[0]; d = L.tkdate(tk)
        if ser not in series or not d or not (d0 <= d <= d1): continue
        a, b = r.get('ask'), r.get('bid')
        if a is None or b is None or not (0 < float(b) < float(a) < 1): continue
        U.append(dict(ticker=tk, side=sd, series=ser, game=M.gk(tk), legdate=d, ask=float(a), bid=float(b), spread=float(a) - float(b), player=r.get('player'), thr=r.get('threshold')))
    res, cp = F.results(); ng = F.settle_public(sorted({x['ticker'] for x in U}), res, cp, max_get=50000); S = []
    for x in U:
        if res.get(x['ticker']) in ('yes', 'no'): S.append(dict(x, y=1.0 if res[x['ticker']] == x['side'] else 0.0))
    lad = collections.defaultdict(set)
    for x in S:
        if x['thr'] is not None: lad[(x['game'], x['player'], x['series'])].add(float(x['thr']))
    for x in S:
        v = sorted(lad.get((x['game'], x['player'], x['series']), [])); x['rung'] = (v.index(float(x['thr'])) / (len(v) - 1)) if x['thr'] is not None and len(v) > 1 else 0.5
    return S, ng
def e260():
    Reg.n = 0; S, ng = tracker_props(NBAP, '2026-12-02', '2026-12-09'); W = lambda x: x['spread'] > 0.02 + 1e-9
    no = [x for x in S if x['side'] == 'no' and .75 - 1e-9 <= x['ask'] <= .97 + 1e-9]; ye = [x for x in S if x['side'] == 'yes' and .75 - 1e-9 <= x['ask'] <= .97 + 1e-9]
    out = dict(spec='exp259_SPEC_batch.md', run_at=F.now_pt(), exp255_window='2026-10-21..2026-12-01 (snapshots ladder)', this_window='tracker leg dates 2026-12-02..2026-12-09', public_GET=ng, universe_no=info(no))
    out['NO_wide'] = cell([x for x in no if W(x)], 'NBA prop NO wide>2c'); out['NO_tight'] = cell([x for x in no if not W(x)], 'NBA prop NO tight<=2c')
    out['NO_raw_wide_minus_tight'] = diff([x for x in no if W(x)], [x for x in no if not W(x)], 'NO wide - tight raw')
    ctr = bandf([0, .75, .80, .85, .90]) + [lambda x: x['rung']] + [(lambda x, s=s: x['series'] == s) for s in NBAP[1:]]
    out['NO_adj_wide_coef'] = ols(no, W, ctr, 'NO wide coef | ask band + rung + stat')
    a = out['NO_adj_wide_coef']; out['verdict'] = 'KEEP' if a['coef_c'] is not None and a['coef_c'] <= -2 and a['CI95_game'][1] < 0 else 'NOT KEPT'
    out['NO_by_stat'] = {s: diff([x for x in no if x['series'] == s and W(x)], [x for x in no if x['series'] == s and not W(x)], f'{s} NO wide - tight') for s in NBAP}
    out['YES_raw_wide_minus_tight'] = diff([x for x in ye if W(x)], [x for x in ye if not W(x)], 'YES wide - tight raw (context)')
    out['spread_dist_no'] = dict(collections.Counter(int(round(100 * x['spread'])) for x in no))
    # V-320a NHL props
    Sh, _ = tracker_props(('KXNHLPTS',), '2026-12-02', '2026-12-09'); nh = [x for x in Sh if x['side'] == 'no' and .75 - 1e-9 <= x['ask'] <= .97 + 1e-9]
    out['V320a_NHL_NO_raw'] = diff([x for x in nh if W(x)], [x for x in nh if not W(x)], 'NHL pts NO wide - tight raw')
    if len(nh) > 30: out['V320a_NHL_NO_adj'] = ols(nh, W, bandf([0, .75, .80, .85, .90]) + [lambda x: x['rung']], 'NHL NO wide coef | band + rung')
    # V-320b placed legs (Exp 256 table)
    import exp256_spread_filter as S6
    T, obs, res, scal = S6.load()
    for t_ in T.values():
        for l_ in t_['legs']: l_['side'] = (l_['side'] or 'yes').lower()   # side-case fix (NOTE 1:14 PM PT, exp259_SHA256.txt)
    U, _ = S6.legs_table(T, obs, res, scal); P = [dict(x) for x in U.values() if x['spread'] is not None and x['side'] == 'no']
    for x in P: x['series'] = x['ticker'].split('-')[0]
    Pn = [x for x in P if x['series'] in NBAP]
    out['V320b_placed_NO_all'] = diff([x for x in P if W(x)], [x for x in P if not W(x)], 'placed NO legs wide - tight (all sports)')
    out['V320b_placed_NO_all_adj'] = ols(P, W, bandf([0, .60, .80, .90]) + [(lambda x, s=s: x['sport'] == s) for s in sorted({x['sport'] for x in P})[1:]], 'placed NO wide coef | band + sport')
    out['V320b_placed_NBAprop_NO'] = diff([x for x in Pn if W(x)], [x for x in Pn if not W(x)], 'placed NBA prop NO wide - tight')
    out['V320b_placed_NBAprop_NO_ask75'] = diff([x for x in Pn if W(x) and x['ask'] >= .75], [x for x in Pn if not W(x) and x['ask'] >= .75], 'placed NBA prop NO ask>=.75 wide - tight')
    dump('exp260_idea320_results', out)
# ---------------- Exp 261 ----------------
def cv(S, zf, label):
    Reg.n += 1
    e = np.array([EE(x) for x in S]); z = np.array([zf(x) for x in S]); gm = np.array([x['game'] for x in S]); ug, gi = np.unique(gm, return_inverse=True); idx = [np.where(gi == i)[0] for i in range(len(ug))]
    def est(ii):
        ee, zz = e[ii], z[ii]; vz = zz.var(); b = 0.0 if vz <= 0 else np.cov(ee, zz, bias=True)[0, 1] / vz; return ee.mean(), ee.mean() - b * zz.mean(), b
    r0, a0, b0 = est(np.arange(len(e))); rng = np.random.default_rng(SEED); R_, A_ = [], []
    for _ in range(2000):
        pick = np.concatenate([idx[i] for i in rng.integers(0, len(ug), len(ug))]); r, a, _ = est(pick); R_.append(r); A_.append(a)
    cr = [np.percentile(R_, 2.5), np.percentile(R_, 97.5)]; ca = [np.percentile(A_, 2.5), np.percentile(A_, 97.5)]
    return dict(label=label, **info(S), raw_c=X.pp(r0), raw_CI=[X.pp(cr[0]), X.pp(cr[1])], adj_c=X.pp(a0), adj_CI=[X.pp(ca[0]), X.pp(ca[1])], beta=round(float(b0), 4), mean_z=round(float(z.mean()), 4),
                width_ratio=round(float((ca[1] - ca[0]) / (cr[1] - cr[0])), 3), shift_c=X.pp(a0 - r0), corr_e_z=round(float(np.corrcoef(e, z)[0, 1]), 3))
def e261():
    Reg.n = 0; from scipy.special import ndtr
    g = E3.games_df(); ct = E3.closing_tot(); mu, sd, hist = E3.hist_params(g, ct); m, ab = E3.code_maps(g)
    SR, _ = E3.slice_R('KXNCAAMBTOTAL-'); SRS = E3.slice_RS('KXNCAAMBTOTAL-'); excl = {x['game'] for x in SR} | {x['game'] for x in SRS}
    ST, _ = E3.slice_T(g, excl); SR2, _ = E3.slice_R2(g, excl); out = dict(spec='exp259_SPEC_batch.md', run_at=F.now_pt(), mu_hist=round(mu, 3), sd_hist=round(sd, 3), n_hist_games=len(hist))
    for nm, S in (('T_tracker', ST), ('R2_recorder', SR2)):
        E3.attach_book(S, g, ct, mu, sd, m, ab); Bk = [x for x in S if x.get('pbook') is not None]; out[nm] = dict(mapped=len(Bk), of=len(S))
        for side, sn in (('yes', 'over'), ('no', 'under')):
            Z = [x for x in Bk if x['side'] == side]; s = 1.0 if side == 'yes' else -1.0
            if len(Z) < 10: continue
            out[nm][sn] = dict(CV1_total_resid=cv(Z, lambda x, s=s: s * (x['final_tot'] - x['close'] - mu) / sd, f'{nm} {sn} CV1 final-close'),
                               CV2_leg_luck=cv(Z, lambda x: x['y'] - x['pbook'], f'{nm} {sn} CV2 y-pbook'))
        gr = {x['game']: (x['final_tot'] - x['close']) for x in Bk}; v = np.array(list(gr.values()))
        out[nm]['close_check'] = dict(n_games=len(v), mean_final_minus_close=round(float(v.mean()), 2), se=round(float(v.std(ddof=1) / math.sqrt(len(v))), 2) if len(v) > 1 else None, mu_hist=round(mu, 2), within_2se=bool(len(v) > 1 and abs(v.mean() - mu) <= 2 * v.std(ddof=1) / math.sqrt(len(v))))
    hh = hist.copy(); out['hist_by_season'] = {str(s): dict(n=int(len(d)), mean_res=round(float(d.res.mean()), 2), sd_res=round(float(d.res.std()), 2)) for s, d in hh.groupby('season')}
    cal = {}
    for k in (-15, -10, -5, 0, 5, 10, 15):
        K = hh.game_id.map(ct) + k; emp = float((hh.tot > K).mean()); mod = float(np.mean(1 - ndtr((K - (hh.game_id.map(ct) + mu)) / sd))); cal[str(k)] = dict(empirical=round(emp, 4), normal=round(mod, 4), diff_pp=round(100 * (emp - mod), 2))
    out['hist_calibration_over_close_plus_k'] = cal
    cur = g[(g.season >= 2027) & g.game_id.isin(ct.index)].copy(); cur['res'] = cur.tot - cur.game_id.map(ct)
    out['current_season_resid'] = dict(n=int(len(cur)), mean=round(float(cur.res.mean()), 2) if len(cur) else None, se=round(float(cur.res.std() / math.sqrt(max(1, len(cur)))), 2) if len(cur) > 1 else None, date_min=str(cur.start.min())[:10] if len(cur) else None, date_max=str(cur.start.max())[:10] if len(cur) else None)
    dump('exp261_idea321_results', out)
# ---------------- Exp 262 ----------------
def scout_rows():
    res = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'results.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('status') in ('finalized', 'settled') and r.get('result') in ('yes', 'no'): res[r['ticker']] = (r['result'], str(r.get('settled', ''))[:10])
    last = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        tk = r.get('ticker'); a, b = r.get('ask'), r.get('bid')
        if tk not in res or a is None or b is None or a <= b or not r.get('tip') or not r.get('logged_at'): continue
        lead = (X.ep(r['tip'].replace('Z', '+00:00')) - X.ep(r['logged_at'].replace('Z', '+00:00'))) / 3600
        if lead <= 0 or lead > 3: continue
        k = (tk, r.get('side'))
        if k not in last or lead < last[k]['lead']:
            last[k] = dict(lead=lead, ask=float(a), bid=float(b), y=1.0 if res[tk][0] == r.get('side') else 0.0, day=res[tk][1], sport=r.get('sport'), side=r.get('side'), mkt=str(r.get('market')), game=M.gk(tk), ticker=tk, legdate=L.tkdate(tk) or res[tk][1])
    return [x for x in last.values() if 0.03 < (x['ask'] + x['bid']) / 2 < 0.97]
clip = lambda p: np.clip(p, 0.005, 0.995); lgt = lambda p: np.log(clip(p) / (1 - clip(p)))
def feats(rows, top):
    a = np.array([x['ask'] for x in rows]); b = np.array([x['bid'] for x in rows]); sp = a - b; mid = (a + b) / 2; yes = np.array([x['side'] == 'yes' for x in rows], float)
    cols = [lgt(mid), yes, (sp >= 0.025).astype(float), np.array([x['sport'] == 'nba' for x in rows], float), np.array([x['sport'] == 'nhl' for x in rows], float), (mid >= 0.5).astype(float), yes * (mid >= 0.5)]
    cols += [np.array([x['mkt'] == m for x in rows], float) for m in top[1:]]
    return np.column_stack(cols), lgt(mid), mid, np.where(sp >= 0.025, b + 0.85 * sp, mid)
def fit(Xm, y, off, lam=2.0, it=60):
    Xb = np.column_stack([np.ones(len(Xm)), Xm]); w = np.zeros(Xb.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-(off + Xb @ w))); W_ = p * (1 - p) + 1e-9; Hh = Xb.T @ (Xb * W_[:, None]) + lam * np.eye(len(w)); w += np.linalg.solve(Hh, Xb.T @ (y - p) - lam * w)
    return w
def pr(w, Xm, off): return 1 / (1 + np.exp(-(off + np.column_stack([np.ones(len(Xm)), Xm]) @ w)))
def LLv(p, y): return -(y * np.log(clip(p)) + (1 - y) * np.log(1 - clip(p)))
def run_split(rows, trd, ted, top, share, floor, src):
    tr = [x for x in rows if x['day'] in trd]; te = [x for x in rows if x['day'] in ted]
    if not tr or not te: return None, None
    Xt, ot, mt, _ = feats(tr, top); w = fit(Xt, np.array([x['y'] for x in tr]), ot); Xe, oe, me, _ = feats(te, top); pt = pr(w, Xe, oe)
    qtr = pr(w, Xt, ot) - mt; str_ = mt >= floor; s = me >= floor; q = pt - me
    ref = qtr[str_] if src == 'train' else q[s]
    hi_c, lo_c = np.percentile(ref, 100 * (1 - share)), np.percentile(ref, 100 * share)
    T_ = [te[i] for i in np.where(s & (q >= hi_c))[0]]; Bo = [te[i] for i in np.where(s & (q <= lo_c))[0]]
    return T_, Bo
def e262():
    Reg.n = 0; rows = scout_rows(); days = sorted({x['day'] for x in rows}); mk = [x['mkt'] for x in rows]; top = [m for m, _ in collections.Counter(mk).most_common(6)]
    out = dict(spec='exp259_SPEC_batch.md', run_at=F.now_pt(), n_rows=len(rows), settle_days=days, top_markets=top)
    trd, ted = days[:3], days[3:]; tr = [x for x in rows if x['day'] in trd]; te = [x for x in rows if x['day'] in ted]
    Xt, ot, mt, _ = feats(tr, top); w = fit(Xt, np.array([x['y'] for x in tr]), ot); Xe, oe, me, madj = feats(te, top); pt = pr(w, Xe, oe); y = np.array([x['y'] for x in te])
    out['reproduce'] = dict(n_train=len(tr), n_test=len(te), train_days=trd, test_days=ted, test_games=len({x['game'] for x in te}), weights=[round(float(v), 3) for v in w],
                            LL_mid=round(float(LLv(me, y).mean()), 4), LL_mid_adj238=round(float(LLv(madj, y).mean()), 4), LL_model=round(float(LLv(pt, y).mean()), 4))
    d = LLv(pt, y) - LLv(me, y); gm = [x['game'] for x in te]; m_, c_ = X.boot_mean(d, gm); out['reproduce']['LL_model_minus_mid'] = dict(mean=round(m_, 5), CI95_game=[round(c_[0], 5), round(c_[1], 5)]); Reg.n += 1
    d2 = LLv(madj, y) - LLv(me, y); m2, c2 = X.boot_mean(d2, gm); out['reproduce']['LL_adj238_minus_mid'] = dict(mean=round(m2, 5), CI95_game=[round(c2[0], 5), round(c2[1], 5)]); Reg.n += 1
    s = me >= 0.75; q = pt - me; hi = s & (q >= np.percentile(q[s], 75)); lo = s & (q <= np.percentile(q[s], 25))
    HA = lambda x: x['y'] - x['ask']
    Tq = [te[i] for i in np.where(hi)[0]]; Bq = [te[i] for i in np.where(lo)[0]]
    out['reproduce']['scout_quartiles_test_cutoffs'] = dict(top_hit_minus_ask=cell(Tq, 'top q hit-ask', HA), bottom_hit_minus_ask=cell(Bq, 'bottom q hit-ask', HA), top_e=cell(Tq, 'top q e'), bottom_e=cell(Bq, 'bottom q e'), top_minus_bottom_e=diff(Tq, Bq, 'top - bottom e'))
    # composition of the quartiles (leakage / what the rule is)
    out['reproduce']['top_composition'] = dict(collections.Counter(f"{x['sport']}|{x['mkt']}|{x['side']}|{'wide' if x['ask'] - x['bid'] >= 0.025 else 'tight'}" for x in Tq).most_common(8))
    out['reproduce']['bottom_composition'] = dict(collections.Counter(f"{x['sport']}|{x['mkt']}|{x['side']}|{'wide' if x['ask'] - x['bid'] >= 0.025 else 'tight'}" for x in Bq).most_common(8))
    out['leakage'] = dict(features_quote_time=True, note='features = logit(mid), side, spread>=2.5c, sport, mid>=.5, side x fav, market dummies: all known at the quote; outcome enters only y. Scout quartile cutoffs come from the TEST distribution (no labels, but not forward-usable); split is by SETTLE day; metric hit-ask has no fee.',
                       legdate_vs_settleday_mismatch=sum(1 for x in rows if x['legdate'] != x['day']))
    Tt, Bt = run_split(rows, trd, ted, top, 0.25, 0.75, 'train'); out['primary_train_cutoffs'] = diff(Tt, Bt, 'PRIMARY top - bottom e, mid>=.75, 25%, train cutoffs'); out['primary_top'] = cell(Tt, 'top e'); out['primary_bottom'] = cell(Bt, 'bottom e')
    sc = []
    for sh in (0.20, 0.25, 0.33):
        for fl in (0.70, 0.75, 0.80):
            for src in ('train', 'test'):
                for sch in ('first3', 'walkforward'):
                    if sch == 'first3': Tt, Bt = run_split(rows, trd, ted, top, sh, fl, src)
                    else:
                        Tt, Bt = [], []
                        for i in range(1, len(days)):
                            a_, b_ = run_split(rows, days[:i], [days[i]], top, sh, fl, src)
                            if a_ is not None: Tt += a_; Bt += b_
                    r = diff(Tt or [], Bt or [], f'spec share {sh} floor {fl} cut {src} {sch}'); r.update(share=sh, floor=fl, src=src, scheme=sch); sc.append(r)
    ok = [r for r in sc if r.get('diff_c') is not None]; pos = sum(r['diff_c'] > 0 for r in ok); clr = sum(r['CI95_game'][0] > 0 for r in ok)
    out['spec_curve'] = dict(specs=sc, n_used=len(ok), share_positive=round(pos / max(1, len(ok)), 3), share_CI_lower_gt0=round(clr / max(1, len(ok)), 3), freeze_worthy=bool(pos / max(1, len(ok)) >= .75 and clr / max(1, len(ok)) >= .25))
    out['verdict'] = 'FREEZE FORWARD SHADOW' if out['spec_curve']['freeze_worthy'] else 'NO SHADOW'
    dump('exp262_scout254_results', out)
if __name__ == '__main__':
    {'e259': e259, 'e260': e260, 'e261': e261, 'e262': e262}[sys.argv[1]]()
