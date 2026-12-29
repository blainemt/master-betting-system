"""Exp 174: IDEA-220 ladder runway frontier, V-205a regression, IDEA-221 nested rungs in one ticket. Prereg exp174_PREREG_ladder_runway_nested.md"""
import json, re, math, itertools, collections, datetime, importlib.util
import numpy as np
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; SEED, B = 174, 4000
spec = importlib.util.spec_from_file_location('v2', f'{SD}/exp157_floor_tier_score_v2.py'); v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
def parse(t):
    p = t.split('-'); ser, game = p[0], p[1]; kind = 'spread' if 'SPREAD' in ser else 'total' if 'TOTAL' in ser else 'ml' if ser.endswith('GAME') else 'prop'
    if kind == 'spread': m = re.match(r'^(.*?)(\d+)$', p[2]); return dict(ser=ser, game=game, kind=kind, subj=m.group(1), line=float(m.group(2)))
    if kind == 'total': return dict(ser=ser, game=game, kind=kind, subj=None, line=float(p[2]))
    if kind == 'ml': return dict(ser=ser, game=game, kind=kind, subj=p[2], line=None)
    return dict(ser=ser, game=game, kind=kind, subj=p[2], line=float(p[3]) if len(p) > 3 and p[3].replace('.', '').isdigit() else None)
def sport(t): return 'NHL' if t.startswith('KXNHL') else 'CBB' if t.startswith('KXNCAAMB') else 'NBA' if t.startswith('KXNBA') else 'OTHER'
def gkey(t, side):  # nested group key
    i = parse(t)
    return (i['ser'], i['game'], i['subj'], side) if i['kind'] in ('spread', 'total', 'prop') and i['line'] is not None else None
def strict_rank(t, side):  # higher = stricter
    l = parse(t)['line']; return l if side == 'yes' else -l
def gdate(g): return datetime.datetime.strptime(g[:7], '%y%b%d').strftime('%Y-%m-%d')
def q(x, p): return float(np.percentile(x, p))
rows = [json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl')]
tk = lambda r: r.get('ticker') or r.get('market_ticker')
ALL = {}
for r in rows:
    if r.get('legs'): ALL[tk(r)] = r
T = {k: r for k, r in ALL.items() if str(r.get('ts_pt') or r.get('placed_at') or '')[:10] in ('2026-12-01', '2026-12-02', '2026-12-03')}
res = json.load(open(f'{SD}/exp174_leg_results.json'))['markets']
side_of = {l['ticker']: l['side'] for r in T.values() for l in r['legs']}
def won(t):
    r = res.get(t, {})
    if r.get('status') in ('finalized', 'settled', 'determined') and r.get('result') in ('yes', 'no'): return 1 if r['result'] == side_of[t] else 0
    return None
WON = {t: won(t) for t in side_of}
asks = collections.defaultdict(list); cals = collections.defaultdict(list)
for r in T.values():
    for l in r['legs']:
        a = v2.ask_of(l)
        if a is not None: asks[l['ticker']].append(a)
        if l.get('cal_use') is not None: cals[l['ticker']].append(l['cal_use'])
ASK = {t: float(np.mean(v)) for t, v in asks.items()}; CAL = {t: min(float(np.mean(cals[t])), ASK[t]) for t in ASK if t in cals}
CALRAW = {t: float(np.mean(v)) for t, v in cals.items()}
def meta(r):
    L = r['legs']; ts = [l['ticker'] for l in L]
    a = [v2.ask_of(l) for l in L]
    return dict(tag=r.get('tag'), night=r['ts_pt'][:10], ts=r['ts_pt'], n=r['n_legs'], legs=[(l['ticker'], l['side']) for l in L], games=sorted({parse(t)['game'] for t in ts}),
        s=float(r['stake_allin']), m=r.get('filled_allin_mult'), P=float(r['posted_mult']), p_cal=float(r['cal_joint']), p_cap=float(np.prod([min(l.get('cal_use') if l.get('cal_use') is not None else 1, v2.ask_of(l)) for l in L])),
        p_ask=float(np.prod(a)), p_ask_receipt=r.get('ask_joint'), high=('high-payout' in str(r.get('label'))) and r['n_legs'] >= 3, label=r.get('label'), fill_pct=r.get('filled_pct_of_posted'))
TM = sorted((meta(r) | dict(key=k) for k, r in T.items()), key=lambda x: x['ts'])
for x in TM: x['R'] = (x['m'] / x['P']) if x['m'] else None
H = [x for x in TM if x['high'] and x['m']]
out = dict(prereg_sha256=open(f'{SD}/exp174_PREREG_SHA256.txt').read().split()[0], seed=SEED, B=B)
allgames = lambda S: sorted({g for x in S for g in x['games']})
def idea56(S):
    g = allgames(S); d = sorted({gdate(x) for x in g}); return dict(date_min=d[0], date_max=d[-1], n_days=len(d), n_games=len(g), too_short=len(d) < 14)
# ---------- clustering helpers
def components(S, thresh=None):
    n = len(S); par = list(range(n))
    def f(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for i, j in itertools.combinations(range(n), 2):
        a, b = set(S[i]['games']), set(S[j]['games']); k = len(a & b)
        if (thresh is None and k >= 1) or (thresh is not None and k > thresh * min(len(a), len(b))): par[f(i)] = f(j)
    cl = collections.defaultdict(list)
    for i in range(n): cl[f(i)].append(i)
    return list(cl.values())
def neff(S):
    gs = allgames(S); V = np.zeros((len(S), len(gs)))
    for i, x in enumerate(S):
        for t, _ in x['legs']: V[i, gs.index(parse(t)['game'])] += 1
    Vn = V / np.linalg.norm(V, axis=1, keepdims=True); ev = np.clip(np.linalg.eigvalsh(Vn @ Vn.T), 0, None); return float(ev.sum() ** 2 / (ev ** 2).sum())
def pat_least1(ps): return 1 - float(np.prod([1 - p for p in ps]))
def ladder_stats(S, key):
    ps = np.array([x[key] for x in S]); s = np.array([x['s'] for x in S]); m = np.array([x['m'] for x in S]); stake = s.sum(); ep = float((ps * m * s).sum())
    c_any = components(S); c_50 = components(S, .5)
    return dict(sum_p=round(float(ps.sum()), 5), expected_payout=round(ep, 3), expected_burn=round(float(stake - ep), 2), EV_per_dollar=round(ep / stake, 3), P_ge1_independent=round(pat_least1(ps), 4),
        P_ge1_clustered_any_shared_game=round(pat_least1([max(ps[i] for i in c) for c in c_any]), 4), n_clusters_any_shared_game=len(c_any),
        P_ge1_clustered_overlap_gt50=round(pat_least1([max(ps[i] for i in c) for c in c_50]), 4), n_clusters_overlap_gt50=len(c_50))
night_out = {}
for nm in ('2026-12-01', '2026-12-02', '2026-12-03', 'pooled'):
    S = [x for x in H if nm == 'pooled' or x['night'] == nm]
    if not S: continue
    d = dict(n_tickets=len(S), stake_allin=round(sum(x['s'] for x in S), 2), N_eff_exp169=round(neff(S), 2), idea56=idea56(S))
    for key in ('p_cal', 'p_cap', 'p_ask'): d[key] = ladder_stats(S, key)
    d['p_ask_receipt_sum'] = round(sum(x['p_ask_receipt'] or 0 for x in S), 5); night_out[nm] = d
out['part1_nights'] = night_out
out['part1_dec1_low_payout_not_high'] = [dict(tag=x['tag'], n=x['n'], posted=x['P'], p_cal=round(x['p_cal'], 3), stake=x['s']) for x in TM if not x['high']]
# ---------- check figures (Ideas)
def ticket_status(x):
    st = [WON[t] for t, _ in x['legs']]
    if any(w == 0 for w in st): return 'dead'
    if all(w == 1 for w in st): return 'won'
    return 'pending'
chk = {}
def chk_set(nm, S):
    S2 = [x for x in S if ticket_status(x) in ('dead', 'won')]
    return dict(n_settled=len(S2), n_won=sum(ticket_status(x) == 'won' for x in S2), sum_cal=round(sum(x['p_cal'] for x in S2), 4), sum_cal_cap=round(sum(x['p_cap'] for x in S2), 4), sum_ask_joint_v2=round(sum(x['p_ask'] for x in S2), 4),
        sum_ask_joint_receipt=round(sum(x['p_ask_receipt'] or 0 for x in S2), 4), stake=round(sum(x['s'] for x in S2), 2))
chk['H_all_nights'] = chk_set('', H)
for nm in ('2026-12-01', '2026-12-02', '2026-12-03'): chk[f'H_{nm}'] = chk_set(nm, [x for x in H if x['night'] == nm])
_d3 = [x for x in H if x['night'] == '2026-12-03' and ticket_status(x) == 'dead']
chk['H_dec03_first8_dead_by_time'] = dict(tags=[x['tag'] for x in _d3[:8]], **chk_set('', _d3[:8]))
chk['H_plus_QDa_all'] = chk_set('', [x for x in TM if x['high'] or x['tag'] == 'QDa'])
chk['H_dec03_settled_dead_tags'] = [x['tag'] for x in H if x['night'] == '2026-12-03' and ticket_status(x) == 'dead']
chk['H_status_counts'] = dict(collections.Counter((x['night'], ticket_status(x)) for x in H).items().__iter__().__class__ and {f'{k[0]}|{k[1]}': v for k, v in collections.Counter((x['night'], ticket_status(x)) for x in H).items()})
out['check_figures_ideas'] = dict(ideas_claim=dict(n=8, sum_cal=0.0217, sum_ask=0.0451, stake=8.35), computed=chk)
# ---------- V-205a regression
def lite(k, r):
    L = r['legs']; ts = str(r.get('ts_pt') or r.get('placed_at') or 'None')
    return dict(key=k, tag=r.get('tag'), night=ts[:10], ts=ts, n=len(L), legs=[(l['ticker'], l['side']) for l in L if l.get('ticker')], games=sorted({parse(l['ticker'])['game'] for l in L if l.get('ticker')}), m=r.get('filled_allin_mult'), P=r.get('posted_mult'), fill_pct=r.get('filled_pct_of_posted'))
D = []
for k, r in ALL.items():
    try:
        x = lite(k, r)
        if x['m'] and x['P'] and x['n'] >= 3 and len(x['legs']) == x['n'] and x['night'] != 'None': D.append(x)
    except Exception: pass
def design(S, ln=False):
    X = []
    for x in S:
        ts = [t for t, _ in x['legs']]; n = len(ts)
        row = [1, x['n'], sum(sport(t) == 'NHL' for t in ts) / n, sum(sport(t) == 'CBB' for t in ts) / n]
        if ln: row.append(math.log(x['P']))
        X.append(row)
    return np.array(X, float)
y = np.array([x['m'] / x['P'] for x in D]); X1 = design(D); X2 = design(D, True)
def ols(X, y): b, *_ = np.linalg.lstsq(X, y, rcond=None); return b
rng = np.random.default_rng(SEED); idx = rng.integers(0, len(D), (B, len(D)))
reg = {}
for nm, X, names in (('M1', X1, ['const', 'n_legs', 'share_NHL', 'share_CBB']), ('M2', X2, ['const', 'n_legs', 'share_NHL', 'share_CBB', 'ln_posted'])):
    b = ols(X, y); bs = np.array([ols(X[i], y[i]) for i in idx]); resid = y - X @ b
    reg[nm] = dict(coef={n: dict(b=round(float(v), 4), ci=[round(q(bs[:, j], 2.5), 4), round(q(bs[:, j], 97.5), 4)]) for j, (n, v) in enumerate(zip(names, b))}, R2=round(float(1 - resid.var() / y.var()), 3), resid_sd=round(float(resid.std()), 3), resid_quartiles=[round(q(resid, 25), 3), round(q(resid, 75), 3)])
    reg[nm]['_b'] = b.tolist(); reg[nm]['_rq'] = [q(resid, 25), q(resid, 75)]
dts = [x['ts'][:10] for x in D]; reg['n'] = len(D); reg['by_night'] = dict(collections.Counter(dts)); reg['R_median'] = round(float(np.median(y)), 3); reg['R_quartiles'] = [round(q(y, 25), 3), round(q(y, 75), 3)]
reg['idea56'] = idea56([x for x in D if x['night'] >= '2026-11-01']) if D else None
d3 = [x for x in D if x['night'] == '2026-12-03' and x['n'] > 2]
reg['dec3_gt2_legs_check'] = dict(n=len(d3), fill_pct_min=min((x['fill_pct'], x['tag']) for x in d3), fill_pct_max=max((x['fill_pct'], x['tag']) for x in d3), R_min=min((round(x['m'] / x['P'], 3), x['tag']) for x in d3), R_max=max((round(x['m'] / x['P'], 3), x['tag']) for x in d3))
out['v205a_regression'] = reg
b2 = np.array(reg['M2']['_b']); rq = reg['M2']['_rq']
def rhat(P, n, shares, which=1):
    v = b2[0] + b2[1] * n + b2[2] * shares['NHL'] + b2[3] * shares['CBB'] + b2[4] * math.log(P)
    return float(np.clip(v + (0 if which == 1 else rq[0] if which == 0 else rq[1]), .05, 1.0))
# ---------- shapes
def pool_of(night):
    S = [x for x in H if x['night'] == night]; legs = {}
    for x in S:
        for t, sd in x['legs']:
            if t in ASK and t in CAL: legs[(t, sd)] = dict(t=t, side=sd, ask=ASK[t], cal=CAL[t], game=parse(t)['game'], grp=gkey(t, sd), sp=sport(t))
    return S, legs
def build_ticket(games, pool, Pp):
    cand = sorted([l for l in pool.values() if l['game'] in games], key=lambda l: (math.log(l['cal']) / math.log(l['ask']) if l['ask'] < .9999 else 9, l['ask']))
    used_g = collections.Counter(); grps = set(); chosen = []; cap = 0.0
    for l in cand:
        if cap >= math.log(Pp): break
        if used_g[l['game']] >= 2 or (l['grp'] is not None and l['grp'][:1] + l['grp'][2:] in grps): continue
        chosen.append(l); used_g[l['game']] += 1; cap += -math.log(l['ask'])
        if l['grp'] is not None: grps.add(l['grp'][:1] + l['grp'][2:])
    return chosen, cap >= math.log(Pp) - 1e-9
def shares_of(ch):
    n = len(ch); return {k: sum(l['sp'] == k for l in ch) / n for k in ('NHL', 'CBB', 'NBA')}
def solve_ticket(games, pool, M, which):
    best = None
    for Pp in np.unique(np.round(np.geomspace(max(M, 2), 6000, 60), 1)):
        ch, ok = build_ticket(games, pool, Pp)
        if not ch: continue
        pa = float(np.prod([l['ask'] for l in ch])); post = 1 / pa; r = rhat(post, len(ch), shares_of(ch), which); fill = post * r
        if FCAP: fill = min(fill, FCAP); r = fill / post
        cand = dict(ch=ch, ok=ok, post=post, r=r, fill=fill, Pp=float(Pp))
        if ok and fill >= M: return cand | dict(reachable=True)
        if best is None or (ok and fill > best['fill']): best = cand
    return best | dict(reachable=False)
def build_shape(night, targets, which):
    S, pool = pool_of(night); gs = sorted({l['game'] for l in pool.values()}); k = len(targets)
    cap = {g: sum(-math.log(l['ask']) for l in pool.values() if l['game'] == g) for g in gs}; need = [math.log(M / .6 + 1) for M in targets]
    asg = [[] for _ in range(k)]; load = [0.0] * k
    for g in sorted(gs, key=lambda g: -cap[g]):
        j = int(np.argmin([load[i] / need[i] for i in range(k)])); asg[j].append(g); load[j] += cap[g]
    return [solve_ticket(set(asg[i]), pool, targets[i], which) | dict(M=targets[i]) for i in range(k)]
def shape_stats(tks, stake, which_note=''):
    s = stake / len(tks); out_ = {}
    for nm, key in (('cal', 'cal'), ('ask', 'ask')):
        ps = [float(np.prod([l[key] for l in t['ch']])) for t in tks]; ms = [t['r'] / float(np.prod([l['ask'] for l in t['ch']])) for t in tks]
        ep = sum(p * m * s for p, m in zip(ps, ms)); burn = stake - ep; P1 = pat_least1(ps)
        out_[nm] = dict(p=[float('%.4g' % p) for p in ps], P_ge1=round(P1, 4), expected_burn=round(burn, 2), EV_per_dollar=round(ep / stake, 3), P_per_burn=round(P1 / burn, 5))
    out_['tickets'] = [dict(M=t['M'], n_legs=len(t['ch']), posted=round(t['post'], 1), r_hat=round(t['r'], 3), fill=round(t['fill'], 1), reachable=t['reachable'], games=len({l['game'] for l in t['ch']})) for t in tks]
    return out_
FCAP = None
FMAX = max(x['m'] for x in D)
SHAPES = {'S_three': (50, 80, 130), 'S_one': (1000,), 'S_mid': (30, 130), 'S_big': (750, 1000)}
shapes_variants = {}; goal_variants = {}; hind_variants = {}
for VAR, FC in (('unclamped_prereg', None), ('clamped_fmax', FMAX)):
    FCAP = FC; shp = {}
    for night in ('2026-12-02', '2026-12-03'):
        S, pool = pool_of(night); stake = sum(x['s'] for x in S); nd = {}
        act = {}
        for nm, key in (('cal', 'p_cap'), ('ask', 'p_ask')):
            ps = np.array([x[key] for x in S]); sv = np.array([x['s'] for x in S]); mv = np.array([x['m'] for x in S]); ep = float((ps * mv * sv).sum()); burn = stake - ep
            c_any = components(S); act[nm] = dict(P_ge1_independent=round(pat_least1(ps), 4), P_ge1_clustered=round(pat_least1([max(ps[i] for i in c) for c in c_any]), 4), expected_burn=round(burn, 2), EV_per_dollar=round(ep / stake, 3), P_per_burn_independent=round(pat_least1(ps) / burn, 5), P_per_burn_clustered=round(pat_least1([max(ps[i] for i in c) for c in c_any]) / burn, 5))
        nd['S_actual'] = dict(n_tickets=len(S), stake=round(stake, 2), **act)
        nd['pool'] = dict(n_legs=len(pool), n_games=len({l['game'] for l in pool.values()}))
        for nm, tg in SHAPES.items():
            nd[nm] = {w: shape_stats(build_shape(night, tg, wi), stake) for w, wi in (('R_low', 0), ('R_mid', 1), ('R_high', 2))}
        # fixed-ratio sensitivity
        nd['stake'] = round(stake, 2); shp[night] = nd
    def ratio(nd, a, b, w, meas): return nd[a][w][meas]['P_per_burn'] / nd[b][w][meas]['P_per_burn']
    goal = {}
    for a, b in (('S_three', 'S_one'), ('S_mid', 'S_big')):
        g = {}
        for night in shp:
            g[night] = {w: {m: round(ratio(shp[night], a, b, w, m), 2) for m in ('cal', 'ask')} for w in ('R_low', 'R_mid', 'R_high')}
            g[night]['pass_all_six_ge_1.25'] = all(g[night][w][m] >= 1.25 for w in ('R_low', 'R_mid', 'R_high') for m in ('cal', 'ask'))
        g['pass_both_nights'] = all(g[n]['pass_all_six_ge_1.25'] for n in shp); goal[f'{a}_vs_{b}'] = g
    for a in ('S_three', 'S_mid', 'S_one', 'S_big'):
        g = {}
        for night in shp:
            base = {m: shp[night]['S_actual'][m]['P_per_burn_independent'] for m in ('cal', 'ask')}
            basec = {m: shp[night]['S_actual'][m]['P_per_burn_clustered'] for m in ('cal', 'ask')}
            g[night] = dict(vs_independent={w: {m: round(shp[night][a][w][m]['P_per_burn'] / base[m], 2) for m in ('cal', 'ask')} for w in ('R_low', 'R_mid', 'R_high')}, vs_clustered={w: {m: round(shp[night][a][w][m]['P_per_burn'] / basec[m], 2) for m in ('cal', 'ask')} for w in ('R_low', 'R_mid', 'R_high')})
        goal[f'{a}_vs_actual_independent'] = g
    # realized hindsight (Dec 2 settled)
    rz = {}
    for night in ('2026-12-02',):
        for nm, tg in SHAPES.items():
            tks = build_shape(night, tg, 1); rz[nm] = [dict(M=t['M'], n_legs=len(t['ch']), all_hit=all(WON[l['t']] == 1 for l in t['ch']) if all(WON[l['t']] is not None for l in t['ch']) else None, n_lost=sum(WON[l['t']] == 0 for l in t['ch'])) for t in tks]

    shapes_variants[VAR] = shp; goal_variants[VAR] = goal; hind_variants[VAR] = rz
FCAP = None
out['fmax_observed'] = FMAX
out['part2_shapes'] = shapes_variants; out['goal_check_P_per_burn'] = goal_variants; out['hindsight_dec2_realized_uncounted'] = hind_variants
# ---------- IDEA-221 rebuild
def true_p(legs, which):  # legs = list of (t, side); collapse nested groups to strictest
    best = {}; ind = []
    for t, sd in legs:
        g = gkey(t, sd)
        if g is None: ind.append((t, sd)); continue
        if g not in best or strict_rank(t, sd) > strict_rank(best[g][0], sd): best[g] = (t, sd)
    ts = ind + list(best.values())
    return float(np.prod([(ASK[t] if which == 'ask' else CAL[t]) for t, _ in ts]))
def ask_prod(legs): return float(np.prod([ASK[t] for t, _ in legs]))
def rebuild(night, classes, balance=False):
    S, pool = pool_of(night); new = {x['key']: dict(legs=list(x['legs'])) for x in S}; byk = {x['key']: x for x in S}
    groups = collections.defaultdict(list)
    for x in S:
        for t, sd in x['legs']:
            g = gkey(t, sd)
            if g is not None: groups[g].append((x['key'], t, sd))
    def cls(g, t): return 'NBA_PTS' if g[0] == 'KXNBAPTS' else 'NBA_other' if g[0].startswith('KXNBA') else 'CBB' if g[0].startswith('KXNCAAMB') else 'NHL' if g[0].startswith('KXNHL') else 'OTHER'
    moved = []; ginfo = []
    for g, mem in sorted(groups.items(), key=lambda kv: str(kv[0])):
        lines = {t for _, t, _ in mem}
        if len(lines) < 2 or cls(g, mem[0][1]) not in classes: continue
        home = max(mem, key=lambda m: (strict_rank(m[1], m[2]), -ts_idx[m[0]]))[0]
        ginfo.append(dict(group=list(map(str, g)), class_=cls(g, mem[0][1]), n_lines=len(lines), n_tickets=len({m[0] for m in mem}), home=byk[home]['tag']))
        for k_, t, sd in mem:
            if k_ == home: continue
            moved.append((k_, home, t, sd))
    for k_, home, t, sd in moved:
        if (t, sd) in new[k_]['legs']: new[k_]['legs'].remove((t, sd))
        if (t, sd) not in new[home]['legs']: new[home]['legs'].append((t, sd))
        # (b) home drops non-nested leg nearest in ask
        hl = [l for l in new[home]['legs'] if gkey(*l) is None or sum(1 for z in new[home]['legs'] if gkey(*z) == gkey(*l)) == 1]
        hl = [l for l in hl if l != (t, sd) and l in byk[home]['legs']]
        if hl:
            drop = min(hl, key=lambda l: abs(ASK[l[0]] - ASK[t]))
            new[home]['legs'].remove(drop)
        # (a) donor takes a replacement from a game where it has no leg
        on_games = {parse(l[0])['game'] for l in new[k_]['legs']}; on_t = {l[0] for l in new[k_]['legs']}
        cands = [l for l in pool.values() if l['game'] not in on_games and l['t'] not in on_t and l['grp'] is None or (l['grp'] is not None and l['game'] not in on_games and l['t'] not in on_t)]
        cands = [l for l in cands if not any(gkey(l['t'], l['side']) is not None and gkey(l['t'], l['side']) == gkey(*z) for z in new[k_]['legs'])]
        if cands:
            rep = min(cands, key=lambda l: (abs(l['ask'] - ASK[t]), -l['cal'])); new[k_]['legs'].append((rep['t'], rep['side']))
    if balance:
        protected = collections.defaultdict(set)
        for k_, home, t, sd in moved: protected[home].add((t, sd))
        for x in S:
            k_ = x['key']; L = new[k_]['legs']; tgt = math.log(1 / ask_prod(x['legs']))
            for _ in range(15):
                d = math.log(1 / ask_prod(L)) - tgt
                if abs(d) <= math.log(1.10): break
                if d > 0:
                    prot = protected[k_] | {l for l in L if sum(1 for z in L if gkey(*z) is not None and gkey(*z) == gkey(*l)) > 1}
                    c = [l for l in L if l not in prot]
                    if not c: break
                    L.remove(min(c, key=lambda l: abs(-math.log(ASK[l[0]]) - d)))
                else:
                    on_g = {parse(l[0])['game'] for l in L}; on_t = {l[0] for l in L}
                    c = [l for l in pool.values() if l['game'] not in on_g and l['t'] not in on_t and not any(gkey(l['t'], l['side']) is not None and gkey(l['t'], l['side']) == gkey(*z) for z in L)]
                    if not c: break
                    r_ = min(c, key=lambda l: abs(-math.log(l['ask']) + d)); L.append((r_['t'], r_['side']))
    return S, new, moved, ginfo
ts_idx = {x['key']: i for i, x in enumerate(TM)}
def eval_rebuild(night, classes, balance=False):
    S, new, moved, ginfo = rebuild(night, classes, balance)
    orig = [dict(x, legs_true=x['legs']) for x in S]
    rb = []
    for x in S:
        L = new[x['key']]['legs']; rb.append(dict(x, legs=L, games=sorted({parse(t)['game'] for t, _ in L}), p_cap=true_p(L, 'cal'), p_ask=true_p(L, 'ask'), payout_ratio=ask_prod(x['legs']) / ask_prod(L), m=x['m'] * ask_prod(x['legs']) / ask_prod(L)))
    o_cap = [true_p(x['legs'], 'cal') for x in S]; o_ask = [true_p(x['legs'], 'ask') for x in S]
    ds = {}
    for nm, pk, ok in (('cal', 'p_cap', o_cap), ('ask', 'p_ask', o_ask)):
        for tag, SS, ps in (('original', S, ok), ('rebuilt', rb, [x[pk] for x in rb])):
            c_any = components(SS); c_50 = components(SS, .5); s_ = np.array([x['s'] for x in SS]); m_ = np.array([x['m'] for x in SS]); stake = s_.sum()
            ds[f'{nm}_{tag}'] = dict(P_ge1_independent=round(pat_least1(ps), 4), P_ge1_clustered_any=round(pat_least1([max(ps[i] for i in c) for c in c_any]), 4), P_ge1_clustered_gt50=round(pat_least1([max(ps[i] for i in c) for c in c_50]), 4), EV_per_dollar=round(float((np.array(ps) * m_ * s_).sum() / stake), 3), N_eff=round(neff(SS), 2), sum_p=round(float(sum(ps)), 5))
    lifts = [1 / ASK[t] for _, _, t, sd in moved]
    pr = [x['payout_ratio'] for x in rb]; ch = [x for x in rb if abs(x['payout_ratio'] - 1) > 1e-9]
    return dict(n_groups=len(ginfo), groups=ginfo, n_moved_legs=len(moved), payout_ratio_changed_tickets=dict(n=len(ch), median=round(float(np.median([x['payout_ratio'] for x in ch])), 3) if ch else None, min=round(min(pr), 3), max=round(max(pr), 3)),
        unrepaired_merge_payout_lift_per_moved_leg=dict(mean=round(float(np.mean(lifts)), 3) if lifts else None, min=round(min(lifts), 3) if lifts else None, max=round(max(lifts), 3) if lifts else None),
        **ds), S, new
r221v = {}
for VAR, BAL in (('one_pass_prereg', False), ('balanced_amended', True)):
    r221 = {}
    for night in ('2026-12-02', '2026-12-03'):
        nd = {}
        for nm, cl in (('all', {'NBA_PTS', 'NBA_other', 'CBB', 'NHL', 'OTHER'}), ('V221a_NBA_PTS', {'NBA_PTS'}), ('NBA_other', {'NBA_other'}), ('CBB', {'CBB'}), ('NHL', {'NHL'})):
            e, S, new = eval_rebuild(night, cl, BAL); nd[nm] = e
            if nm == 'all' and night == '2026-12-02':
                real = []
                for x in S:
                    L = new[x['key']]['legs']; st = [WON[t] for t, _ in L]; real.append(dict(tag=x['tag'], hit=all(w == 1 for w in st) if all(w is not None for w in st) else None, n_lost=sum(w == 0 for w in st)))
                nd['hindsight_realized_uncounted'] = dict(n_hit=sum(1 for r in real if r['hit']), n_tickets=len(real), orig_n_lost_tickets=sum(1 for x in S if any(WON[t] == 0 for t, _ in x['legs'])), rebuilt_n_dead=sum(1 for r in real if r['n_lost'] > 0))
        nd['idea56'] = idea56([x for x in H if x['night'] == night]); r221[night] = nd

    r221v[VAR] = r221
out['idea221'] = r221v
json.dump(out, open(f'{SD}/exp174_ladder_runway_nested_results.json', 'w'), indent=1, default=str)
print('done')
