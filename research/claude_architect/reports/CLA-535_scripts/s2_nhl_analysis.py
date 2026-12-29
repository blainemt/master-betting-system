"""CLA-535 S2: NHL transition (rush / forecheck-turnover) vs settled possession types.
Inputs (read-only): S1 output nhl_types_games.jsonl; CLA-068 joined.jsonl (production v3 SOG/points pmfs);
CLA-152 legs_trk.jsonl (tracked Kalshi NHL points legs with mid/ask/outcome).
All features strictly as-of (games on earlier Pacific dates only). No game dated 2026-12-27+ is in S1.
Writes res_nhl535.json.
"""
import json, math, unicodedata, collections, statistics
import numpy as np

S = '/workspace/master-betting/research/claude_architect/reports/CLA-535_scripts/'
R = '/workspace/master-betting/research/claude_architect/reports/'
OUT = {}


def nk(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode()
    return ''.join(ch for ch in s.lower() if ch.isalpha())


def corr(a, b):
    a = np.asarray(a, float); b = np.asarray(b, float)
    if len(a) < 3 or a.std() == 0 or b.std() == 0:
        return None
    return float(np.corrcoef(a, b)[0, 1])


def sb(r):
    return None if r is None else 2 * r / (1 + r)


G = [json.loads(l) for l in open(S + 'nhl_types_games.jsonl')]
G.sort(key=lambda g: g['ts'])

# ---------- A. shares and conversion by class ----------
tot = collections.Counter()
for g in G:
    for t in g['teams']:
        for k in ('att', 'sog', 'g', 'rush', 'rush_sog', 'rush_g', 'to_rush', 'reb', 'reb_sog', 'fc', 'set', 'set_sog', 'set_g',
                  'rush8', 'rush8_g', 'ev_att', 'ev_rush'):
            tot[k] += t.get(k, 0)
OUT['A_shares'] = {
    'games': len(G), 'att': tot['att'],
    'rush4_share': tot['rush'] / tot['att'], 'rush8_share': tot['rush8'] / tot['att'],
    'to_rush_share': tot['to_rush'] / tot['att'], 'reb_share': tot['reb'] / tot['att'],
    'fc_share': tot['fc'] / tot['att'], 'set_share': tot['set'] / tot['att'],
    'g_per_att_all': tot['g'] / tot['att'], 'g_per_att_rush4': tot['rush_g'] / max(tot['rush'], 1),
    'g_per_att_rush8': tot['rush8_g'] / max(tot['rush8'], 1), 'g_per_att_set': tot['set_g'] / max(tot['set'], 1),
    'sog_per_att_rush4': tot['rush_sog'] / max(tot['rush'], 1), 'sog_per_att_set': tot['set_sog'] / max(tot['set'], 1),
}

# ---------- B. persistence (team split-half by game index parity; player split-half) ----------
team_games = collections.defaultdict(list)
for g in G:
    a, b = g['teams']
    for me, op in ((a, b), (b, a)):
        team_games[me['ab']].append({'att': me['att'], 'rush8': me['rush8'], 'fc': me['fc'], 'reb': me['reb'],
                                     'rush8A': op['rush8'], 'fcA': op['fc'], 'attA': op['att'], 'g': me['g'], 'gA': op['g']})


def halves(rows, num, den=None):
    h = [[], []]
    for i, r in enumerate(rows):
        h[i % 2].append(r)
    out = []
    for hh in h:
        n = sum(r[num] for r in hh)
        d = sum(r[den] for r in hh) if den else len(hh)
        out.append(n / d if d else None)
    return out


pers = {}
for name, num, den in (('att_pg', 'att', None), ('attA_pg', 'attA', None), ('rush8_share', 'rush8', 'att'),
                       ('rush8_pg', 'rush8', None), ('rush8A_pg', 'rush8A', None), ('fc_share', 'fc', 'att'),
                       ('fcA_pg', 'fcA', None), ('reb_share', 'reb', 'att'), ('goals_pg', 'g', None)):
    xs, ys = [], []
    for t, rows in team_games.items():
        if len(rows) < 10:
            continue
        a, b = halves(rows, num, den)
        if a is not None and b is not None:
            xs.append(a); ys.append(b)
    r = corr(xs, ys)
    pers[name] = {'teams': len(xs), 'r_half': r, 'sb_full': sb(r)}
# player split-half rush8 share (players with 40+ attempts per half)
pl_games = collections.defaultdict(list)
for g in G:
    for p in g['P']:
        if p.get('pos') == 'G':
            continue
        pl_games[p['id']].append(p)
xs, ys, xv, yv = [], [], [], []
for pid, rows in pl_games.items():
    h = [rows[0::2], rows[1::2]]
    att = [sum(r['att'] for r in hh) for hh in h]
    if min(att) >= 20:
        xs.append(sum(r.get('rush8', 0) for r in h[0]) / att[0]); ys.append(sum(r.get('rush8', 0) for r in h[1]) / att[1])
        xv.append(att[0] / len(h[0])); yv.append(att[1] / len(h[1]))
pers['player_rush8_share'] = {'players': len(xs), 'r_half': corr(xs, ys), 'sb_full': sb(corr(xs, ys)),
                              'mean_share': float(np.mean(xs + ys)) if xs else None}
pers['player_att_pg'] = {'players': len(xv), 'r_half': corr(xv, yv), 'sb_full': sb(corr(xv, yv))}
OUT['B_persistence'] = pers

# ---------- as-of state builder ----------
LG_RUSH = tot['rush8'] / tot['att']
by_date = collections.OrderedDict()
for g in G:
    by_date.setdefault(g['d'], []).append(g)
TS = {}   # team state: games, att, rush8, fc, attA, rush8A, fcA
PS = {}   # player state: att, rush8, games
team_asof = {}   # (gid, team ab) -> features
pl_asof = {}     # (date, namekey) -> features
pl_by_gid = {}   # (ESPN gid, namekey) -> same features
for d, games in by_date.items():
    for g in games:
        a, b = g['teams']
        for me, op in ((a, b), (b, a)):
            s, o = TS.get(me['ab']), TS.get(op['ab'])
            if s and o and s['n'] >= 5 and o['n'] >= 5:
                team_asof[(g['gid'], me['ab'])] = {
                    'n': s['n'], 'rushF': s['rush8'] / s['n'], 'rushA': s['rush8A'] / s['n'],
                    'fcF': s['fc'] / s['n'], 'fcA': s['fcA'] / s['n'], 'attF': s['att'] / s['n'], 'attA': s['attA'] / s['n'],
                    'o_rushF': o['rush8'] / o['n'], 'o_rushA': o['rush8A'] / o['n'], 'o_fcF': o['fc'] / o['n'],
                    'o_fcA': o['fcA'] / o['n'], 'o_attF': o['att'] / o['n'], 'o_attA': o['attA'] / o['n'],
                    'gF': s['g'] / s['n'], 'gA': s['gA'] / s['n'], 'o_gF': o['g'] / o['n'], 'o_gA': o['gA'] / o['n']}
        for p in g['P']:
            st = PS.get(p['id'])
            if st and st['n'] >= 5:
                k = 30.0
                pl_asof[(g['d'], nk(p['nm']))] = pl_by_gid[(g['gid'], nk(p['nm']))] = {
                    'gid': g['gid'], 'd': g['d'], 'tm': next(t['ab'] for t in g['teams'] if t['tid'] == p['t']),
                    'op': next(t['ab'] for t in g['teams'] if t['tid'] != p['t']),
                    'pn': st['n'], 'p_rush': (st['rush8'] + k * LG_RUSH) / (st['att'] + k),
                    'p_att': st['att'] / st['n'], 'p_fc': (st['fc'] + 30 * tot['fc'] / tot['att']) / (st['att'] + 30)}
    # update after the whole date
    for g in games:
        a, b = g['teams']
        for me, op in ((a, b), (b, a)):
            s = TS.setdefault(me['ab'], collections.Counter())
            s['n'] += 1; s['att'] += me['att']; s['rush8'] += me['rush8']; s['fc'] += me['fc']; s['g'] += me['g']
            s['attA'] += op['att']; s['rush8A'] += op['rush8']; s['fcA'] += op['fc']; s['gA'] += op['g']
        for p in g['P']:
            st = PS.setdefault(p['id'], collections.Counter())
            st['n'] += 1; st['att'] += p['att']; st['rush8'] += p.get('rush8', 0); st['fc'] += p.get('fc', 0)

# ---------- C. game totals ----------
rows = []
for g in G:
    a, b = g['teams']
    fa, fb = team_asof.get((g['gid'], a['ab'])), team_asof.get((g['gid'], b['ab']))
    if not fa or not fb or g['ou'] is None:
        continue
    goals = a['sc'] + b['sc']
    rows.append({'d': g['d'], 'res': goals - g['ou'], 'ou': g['ou'], 'goals': goals,
                 'rush_idx': fa['rushF'] + fa['rushA'] + fb['rushF'] + fb['rushA'],
                 'fc_idx': fa['fcF'] + fa['fcA'] + fb['fcF'] + fb['fcA'],
                 'att_idx': fa['attF'] + fa['attA'] + fb['attF'] + fb['attA'],
                 'g_idx': fa['gF'] + fa['gA'] + fb['gF'] + fb['gA']})


def ols_slope(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    z = (x - x.mean()) / x.std()
    X = np.column_stack([np.ones_like(z), z])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ beta
    XtXi = np.linalg.inv(X.T @ X)
    V = XtXi @ (X.T * e ** 2) @ X @ XtXi
    return float(beta[1]), float(math.sqrt(V[1, 1]))


C = {'games': len(rows)}
for f in ('rush_idx', 'fc_idx', 'att_idx', 'g_idx'):
    b, se = ols_slope([r[f] for r in rows], [r['res'] for r in rows])
    xs = sorted(r[f] for r in rows)
    c1, c2 = xs[len(xs) // 3], xs[2 * len(xs) // 3]
    terc = []
    for lo, hi in ((-1e9, c1), (c1, c2), (c2, 1e9)):
        cell = [r for r in rows if lo <= r[f] < hi]
        terc.append({'n': len(cell), 'mean_res': float(np.mean([r['res'] for r in cell])),
                     'over_by_3plus': float(np.mean([r['goals'] >= r['ou'] + 2.5 for r in cell])),
                     'under_by_3plus': float(np.mean([r['goals'] <= r['ou'] - 2.5 for r in cell])),
                     'goals_9plus': float(np.mean([r['goals'] >= 9 for r in cell]))})
    C[f] = {'slope_goals_per_sd': b, 'se': se, 'z': b / se, 'terciles': terc}
C['base_over_by_3plus'] = float(np.mean([r['goals'] >= r['ou'] + 2.5 for r in rows]))
C['base_goals_9plus'] = float(np.mean([r['goals'] >= 9 for r in rows]))
C['date_range'] = [rows[0]['d'], rows[-1]['d']] if rows else None
OUT['C_totals'] = C

# ---------- walk-forward offset logistic helpers ----------


def lg(p):
    p = min(max(p, 1e-3), 1 - 1e-3)
    return math.log(p / (1 - p))


def sg(x):
    return 1 / (1 + math.exp(-x))


def fit(o, y, Z):
    """offset logistic: logit P = o + a + Z b ; Newton"""
    o = np.asarray(o); y = np.asarray(y, float)
    X = np.column_stack([np.ones(len(o))] + ([Z] if Z is not None else []))
    w = np.zeros(X.shape[1])
    for _ in range(25):
        eta = o + X @ w
        p = 1 / (1 + np.exp(-eta))
        g = X.T @ (y - p)
        H = (X.T * (p * (1 - p))) @ X + 1e-6 * np.eye(X.shape[1])
        w = w + np.linalg.solve(H, g)
    return w


def walk_forward(rows, feats, start='2026-11-20', key='d'):
    """rows: dicts with y, p (baseline prob), d (date), gid, and feature values. Refit each test date on earlier rows."""
    rows = [r for r in rows if all(r.get(f) is not None for f in feats)]
    dates = sorted(set(r[key] for r in rows if r[key] >= start))
    res = {'n_test': 0, 'dates': len(dates)}
    out_rows = []
    for D in dates:
        tr = [r for r in rows if r[key] < D]
        te = [r for r in rows if r[key] == D]
        if len(tr) < 200 or not te:
            continue
        o_tr = np.array([lg(r['p']) for r in tr]); y_tr = np.array([r['y'] for r in tr])
        a0 = fit(o_tr, y_tr, None)
        rec = {'D': D}
        mu = {f: np.mean([r[f] for r in tr]) for f in feats}
        sd = {f: (np.std([r[f] for r in tr]) or 1.0) for f in feats}
        wf = {}
        for f in feats:
            z = np.array([(r[f] - mu[f]) / sd[f] for r in tr])
            wf[f] = fit(o_tr, y_tr, z.reshape(-1, 1))
        for r in te:
            o = lg(r['p'])
            row = {'D': D, 'gid': r.get('gid'), 'y': r['y'], 'p': r['p'], 'pb': sg(o + a0[0])}
            for f in feats:
                z = (r[f] - mu[f]) / sd[f]
                row['pf_' + f] = sg(o + wf[f][0] + wf[f][1] * z)
                row['z_' + f] = z
                row['b_' + f] = float(wf[f][1])
            out_rows.append(row)
    if not out_rows:
        return res, out_rows
    y = np.array([r['y'] for r in out_rows])
    res['n_test'] = len(out_rows)
    res['hit'] = float(y.mean()); res['p_mean'] = float(np.mean([r['p'] for r in out_rows]))
    res['brier_raw'] = float(np.mean([(r['p'] - r['y']) ** 2 for r in out_rows]))
    res['brier_base'] = float(np.mean([(r['pb'] - r['y']) ** 2 for r in out_rows]))
    res['feat'] = {}
    for f in feats:
        diffs = collections.defaultdict(float)
        for r in out_rows:
            diffs[r['D']] += (r['pf_' + f] - r['y']) ** 2 - (r['pb'] - r['y']) ** 2
        a = np.array(list(diffs.values())); Gn = len(a)
        se = math.sqrt(Gn / (Gn - 1) * ((a - a.mean()) ** 2).sum()) if Gn > 1 else float('nan')
        terc = []
        zs = [r['z_' + f] for r in out_rows]
        for lo, hi in ((-1e9, -0.43), (-0.43, 0.43), (0.43, 1e9)):
            cell = [r for r in out_rows if lo <= r['z_' + f] < hi]
            if not cell:
                continue
            gsum = collections.defaultdict(float)
            for r in cell:
                gsum[r['gid'] or r['D']] += r['y'] - r['pb']
            e = np.array(list(gsum.values()))
            sez = math.sqrt(len(e) / max(len(e) - 1, 1) * (e ** 2).sum())
            terc.append({'n': len(cell), 'games': len(e), 'hit': float(np.mean([r['y'] for r in cell])),
                         'pb': float(np.mean([r['pb'] for r in cell])),
                         'z_game_clustered': float((sum(r['y'] - r['pb'] for r in cell)) / sez) if sez > 0 else None})
        res['feat'][f] = {'brier': float(np.mean([(r['pf_' + f] - r['y']) ** 2 for r in out_rows])),
                          'dBrier': float(a.sum() / len(out_rows)), 'z_date_clustered': float(a.sum() / se) if se else None,
                          'last_slope_logit_per_sd': out_rows[-1]['b_' + f], 'terciles': terc}
    return res, out_rows


# ---------- D. production SOG / points pmf legs ----------
J = [json.loads(l) for l in open(R + 'CLA-068_scripts/joined.jsonl')]
panel = []
for j in J:
    f = pl_asof.get((j['d'], nk(j['nm'])))
    if not f:
        continue
    ta = team_asof.get((f['gid'], f['tm']))
    if not ta:
        continue
    sp = j['sp']
    tail = lambda k: sum(sp[k:])
    kf = max([k for k in range(1, 5) if tail(k) >= 0.80], default=None)
    kt = min([k for k in range(3, 9) if tail(k) <= 0.20], default=None)
    base = {'d': j['d'], 'gid': f['gid'], 'pos': j['pos'], 'p_rush': f['p_rush'], 'p_fc': f['p_fc'],
            'opp_rushA': ta['o_rushA'], 'team_rushF': ta['rushF'], 'opp_fcA': ta['o_fcA'], 'opp_attA': ta['o_attA'],
            'p_x_opp': (f['p_rush'] - LG_RUSH) * 100 * ta['o_rushA']}
    if kf:
        panel.append({**base, 'leg': 'sog_floor', 'p': tail(kf), 'y': int(j['s'] >= kf)})
    if kt:
        panel.append({**base, 'leg': 'sog_tail', 'p': tail(kt), 'y': int(j['s'] >= kt)})
    if j['pos'] != 'D':
        panel.append({**base, 'leg': 'pts1', 'p': 1 - j['pp'][0], 'y': int(j['pts'] >= 1)})
feats = ['p_rush', 'opp_rushA', 'team_rushF', 'opp_fcA', 'p_x_opp']
D = {'panel_rows': len(panel)}
for leg in ('sog_floor', 'sog_tail', 'pts1'):
    res, _ = walk_forward([r for r in panel if r['leg'] == leg], feats)
    D[leg] = res
OUT['D_production_pmf'] = D

# ---------- E. tracked Kalshi NHL points legs vs mid ----------
L = [json.loads(l) for l in open(R + 'CLA-152_scripts/legs_trk.jsonl')]
# map (date, surname-ish key) -> player features: legs carry nk like AOVECHKIN (first initial + surname, upper)
pk = {}
for (d, k), f in pl_asof.items():
    pass
first_sur = {}
for g in G:
    for p in g['P']:
        nm = unicodedata.normalize('NFKD', p['nm']).encode('ascii', 'ignore').decode()
        parts = [x for x in nm.replace('-', ' ').split(' ') if x]
        if len(parts) >= 2:
            key = (parts[0][0] + ''.join(parts[1:])).upper()
            key = ''.join(ch for ch in key if ch.isalpha())
            first_sur[(g['gid'], key)] = nk(p['nm'])
legs = []
miss = 0
for l in L:
    if l['m'] is None or l['d'] >= '2026-12-27':
        continue
    full = first_sur.get((l['gid'], l['nk']))
    f = pl_by_gid.get((l['gid'], full)) if full else None
    if not f:
        miss += 1
        continue
    ta = team_asof.get((f['gid'], f['tm']))
    if not ta:
        miss += 1
        continue
    # a, m, y in legs_trk are bet-side prices and bet-side outcome; convert to YES terms for the fit
    yY = l['y'] if l['sd'] == 'yes' else 1 - l['y']
    pY = l['m'] if l['sd'] == 'yes' else 1 - l['m']
    legs.append({'d': f['d'], 'gid': l['gid'], 'y': yY, 'p': min(max(pY, 0.01), 0.99), 'sd': l['sd'],
                 'm_side': l['m'], 'y_side': l['y'],
                 'ask': l['a'], 'p_rush': f['p_rush'], 'opp_rushA': ta['o_rushA'], 'team_rushF': ta['rushF'],
                 'opp_fcA': ta['o_fcA'], 'p_x_opp': (f['p_rush'] - LG_RUSH) * 100 * ta['o_rushA']})
E = {'legs_joined': len(legs), 'legs_unjoined': miss, 'dates': sorted(set(r['d'] for r in legs))[:1] + sorted(set(r['d'] for r in legs))[-1:]}
res, wrows = walk_forward(legs, feats, start='2026-12-08')
E['wf_vs_mid'] = res
# high-probability side cells (side-signed: probability of the bet side by mid >= 0.85)
hp = []
for r in legs:
    pside = r['m_side']
    yside = r['y_side']
    if pside >= 0.85:
        hp.append({**r, 'pside': pside, 'yside': yside})
cells = {}
for f in ('p_rush', 'opp_rushA'):
    xs = sorted(r[f] for r in hp)
    if len(xs) < 30:
        continue
    c1, c2 = xs[len(xs) // 3], xs[2 * len(xs) // 3]
    out = []
    for lo, hi in ((-1e9, c1), (c1, c2), (c2, 1e9)):
        cell = [r for r in hp if lo <= r[f] < hi]
        gsum = collections.defaultdict(float)
        for r in cell:
            gsum[r['gid']] += r['yside'] - r['pside']
        e = np.array(list(gsum.values()))
        sez = math.sqrt(len(e) / max(len(e) - 1, 1) * (e ** 2).sum()) if len(e) else 0
        out.append({'n': len(cell), 'games': len(e), 'hit': float(np.mean([r['yside'] for r in cell])),
                    'mid': float(np.mean([r['pside'] for r in cell])),
                    'z': float(e.sum() / sez) if sez else None})
    cells[f] = out
E['side85_terciles'] = cells
E['side85_n'] = len(hp)
OUT['E_kalshi_pts'] = E

json.dump(OUT, open(S + 'res_nhl535.json', 'w'), indent=1)
print(json.dumps(OUT, indent=1)[:9000])
