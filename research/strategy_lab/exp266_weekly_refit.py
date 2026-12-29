#!/usr/bin/env python3
"""Exp 266 (IDEA-325): (1) freeze week-0 model of the V-322a weekly expanding refit as a forward shadow/veto (exp266_forward/), (2) 15-leg ticket EV of TOP vs BOTTOM on the Exp 264 V-322a walk-forward legs.
Spec exp265_SPEC_batch.md section C (hash exp265_SHA256.txt). PAPER, read-only, no network.
  python3 exp266_weekly_refit.py freeze_week0    (once)
  python3 exp266_weekly_refit.py ticket_ev       -> exp266_ticket_ev_results.{json,md}"""
import os, sys, json, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp259_batch as Bt
import exp264_frozen_on_ladder as E64
X, F = Bt.X, Bt.F
FW = os.path.join(H, 'exp266_forward'); TOPM = E64.TOP; FWD0 = '2026-12-10'
def fit_rows(tr):
    Xt, ot, mt, _ = Bt.feats(tr, TOPM); w = Bt.fit(Xt, np.array([x['y'] for x in tr]), ot); q = Bt.pr(w, Xt, ot) - mt; s = mt >= 0.75
    return dict(weights=[float(v) for v in w], cut_hi=float(np.percentile(q[s], 75)), cut_lo=float(np.percentile(q[s], 25)), n_train=len(tr), n_train_mid75=int(s.sum()))
def freeze_week0():
    os.makedirs(FW, exist_ok=True); fp = os.path.join(FW, 'week_models.jsonl')
    if os.path.exists(fp): print('already frozen'); return
    rows, _ = E64.load(3.0); m = fit_rows(rows); dd = sorted({x['legdate'] for x in rows})
    m.update(week=0, week_start=FWD0, train=f'Exp 264 ladder legs {dd[0]}..{dd[-1]} (lead<=3h), no forward legs', top_markets=TOPM, fitted_at=F.now_pt())
    open(fp, 'w').write(json.dumps(m) + '\n'); print(json.dumps(m))
def walkforward_legs(only=None):
    rows, _ = E64.load(3.0)
    if only: rows = [x for x in rows if x['sport'] == only]
    d0 = datetime.date(2026, 10, 21)
    for x in rows: x['day'] = 'w%d' % ((datetime.date.fromisoformat(x['legdate']) - d0).days // 7)
    wks = sorted({x['day'] for x in rows}); TT, BB = [], []
    for k in range(1, len(wks)):
        a, b = Bt.run_split(rows, set(wks[:k]), {wks[k]}, TOPM, 0.25, 0.75, 'train')
        if a: TT += a
        if b: BB += b
    return TT, BB
def prep(S):
    """per date: list of games, each with arrays of (ask, y)."""
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for x in S: by[x['legdate']][x['game']].append((x['ask'], x['y']))
    return {d: [np.array(v) for v in g.values()] for d, g in by.items()}
def sample(pools, variant, n, rng, K=15):
    """pools: list of per-date game lists (dates may repeat). returns (payout sum, cost sum, n tickets)."""
    pay = 0.0; cost = 0.0; nt = 0
    if variant == 'pooled_one_per_game':
        games = [g for p in pools for g in p]
        if len(games) < K: return None
        G = len(games); idx = np.argsort(rng.random((n, G)), axis=1)[:, :K]; cnt = np.array([len(g) for g in games])
        pick = (rng.random((n, K)) * cnt[idx]).astype(int); A = np.empty((n, K)); Y = np.empty((n, K))
        for j in range(K):
            for t in range(n): g = games[idx[t, j]]; A[t, j], Y[t, j] = g[pick[t, j]]
        P = A.prod(1); return float(Y.prod(1).sum()), float((P + 0.07 * P * (1 - P)).sum()), n
    if variant == 'same_date_one_per_game': ok = [i for i, p in enumerate(pools) if len(p) >= K]
    else: ok = [i for i, p in enumerate(pools) if sum(len(g) for g in p) >= K]
    if not ok: return None
    ch = rng.choice(ok, n)
    for i, c in collections.Counter(ch.tolist()).items():
        p = pools[i]
        if variant == 'same_date_one_per_game':
            G = len(p); idx = np.argsort(rng.random((c, G)), axis=1)[:, :K]
            A = np.empty((c, K)); Y = np.empty((c, K))
            for t in range(c):
                for j in range(K): g = p[idx[t, j]]; A[t, j], Y[t, j] = g[rng.integers(0, len(g))]
        else:
            flat = np.vstack(p); idx = np.argsort(rng.random((c, len(flat))), axis=1)[:, :K]; A = flat[idx, 0]; Y = flat[idx, 1]
        P = A.prod(1); pay += float(Y.prod(1).sum()); cost += float((P + 0.07 * P * (1 - P)).sum()); nt += c
    return pay, cost, nt
def ev_arm(S, variant, seed, n=20000, nb=500, nbt=2000):
    pr = prep(S); dates = sorted(pr); rng = np.random.default_rng(seed); r = sample([pr[d] for d in dates], variant, n, rng)
    if r is None: return None, None
    pt = r[0] / r[1]; bs = []
    for _ in range(nb):
        dd = rng.choice(len(dates), len(dates)); rr = sample([pr[dates[i]] for i in dd], variant, nbt, rng)
        if rr: bs.append(rr[0] / rr[1])
    return pt, bs
def ticket_table(TT, BB, tag, seed0):
    out = {}
    for vi, variant in enumerate(('same_date_one_per_game', 'same_date_free', 'pooled_one_per_game')):
        Bt.Reg.n += 3
        t, tb = ev_arm(TT, variant, seed0 + 10 * vi); b, bb = ev_arm(BB, variant, seed0 + 10 * vi + 1)
        if t is None or b is None: out[variant] = dict(note='not enough games/legs per date', top=t, bottom=b); continue
        m = min(len(tb), len(bb)); rat = np.array(tb[:m]) / np.array(bb[:m])
        pdd = prep(TT); pdb = prep(BB); K = 15
        elig = lambda pd_: sum(1 for d in pd_ if (len(pd_[d]) >= K if variant == 'same_date_one_per_game' else sum(len(g) for g in pd_[d]) >= K)) if variant != 'pooled_one_per_game' else len(pd_)
        out[variant] = dict(top_ev_ratio=round(t, 4), top_CI95_date=[round(float(np.percentile(tb, 2.5)), 4), round(float(np.percentile(tb, 97.5)), 4)],
                            bottom_ev_ratio=round(b, 4), bottom_CI95_date=[round(float(np.percentile(bb, 2.5)), 4), round(float(np.percentile(bb, 97.5)), 4)],
                            top_over_bottom=round(t / b, 3), top_over_bottom_CI95_date=[round(float(np.percentile(rat, 2.5)), 3), round(float(np.percentile(rat, 97.5)), 3)],
                            eligible_dates_top=elig(pdd), eligible_dates_bottom=elig(pdb), boot_draws=m)
    def bench(S):
        h = np.mean([x['y'] for x in S]); a = np.mean([x['ask'] for x in S]); P = a ** 15; return round(float(h ** 15 / (P + 0.07 * P * (1 - P))), 4)
    out['analytic_independence_(hit/ask)^15'] = dict(top=bench(TT), bottom=bench(BB))
    out['legs'] = dict(top=Bt.info(TT), bottom=Bt.info(BB), top_games_per_date_median=float(np.median([len(v) for v in prep(TT).values()])), bottom_games_per_date_median=float(np.median([len(v) for v in prep(BB).values()])))
    out['per_leg'] = dict(top=Bt.cell(TT, f'{tag} TOP e'), bottom=Bt.cell(BB, f'{tag} BOTTOM e')); Bt.Reg.n -= 2  # already counted in Exp 264 (pooled); NHL cells counted below
    return out
def ticket_ev():
    Bt.Reg.n = 0; out = dict(spec='exp265_SPEC_batch.md section C', run_at=F.now_pt(), fee_assumption='combo cost P = prod(asks); fee 0.07*P*(1-P) per $1 contract, unrounded; payout $1 iff all 15 legs hit')
    TT, BB = walkforward_legs(); out['all'] = ticket_table(TT, BB, 'WF', 266)
    T2, B2 = walkforward_legs('nhl'); out['V325a_nhl_refit_nhl_only'] = ticket_table(T2, B2, 'NHL-only WF', 2660); Bt.Reg.n += 2
    T3 = [x for x in TT if x['sport'] == 'nhl']; B3 = [x for x in BB if x['sport'] == 'nhl']
    out['V325a_nhl_legs_of_pooled_refit'] = dict(n_top=len(T3), n_bottom=len(B3), table=ticket_table(T3, B3, 'NHL legs pooled WF', 2670) if len(B3) >= 100 else 'BOTTOM too small'); Bt.Reg.n += 2
    out['m_cells'] = Bt.Reg.n; json.dump(out, open(os.path.join(H, 'exp266_ticket_ev_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 266 ticket EV ({out['run_at']}) cells {Bt.Reg.n}"]
    def walk(d, pre=''):
        for k, v in d.items():
            if isinstance(v, dict) and not any(isinstance(w, dict) for w in v.values()): t.append(f"- {pre}{k}: {json.dumps(v, default=float)}")
            elif isinstance(v, dict): walk(v, pre + k + '|')
            else: t.append(f"- {pre}{k}: {json.dumps(v, default=float)}")
    walk(out); open(os.path.join(H, 'exp266_ticket_ev_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(t))
if __name__ == '__main__': dict(freeze_week0=freeze_week0, ticket_ev=ticket_ev)[sys.argv[1]]()
