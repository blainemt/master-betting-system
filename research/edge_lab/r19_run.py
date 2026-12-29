"""R19 run (prereg HYPOTHESES_R19.md, commit 37ce8043).
Read-only on research/edge_lab/cache/r18/ladder_last.json + hunt_b_settlements.json. Zero network."""
import json, math, re, collections
from datetime import datetime, timedelta, timezone
import numpy as np
from scipy.stats import poisson
from scipy.optimize import brentq

LAD = json.load(open('research/edge_lab/cache/r18/ladder_last.json'))
S = json.load(open('research/grok_work/edge_hunts_2026-11-14/hunt_b_settlements.json'))
def ptdate(s):
    d = datetime.fromisoformat(s.replace('Z', '+00:00'))
    if d.tzinfo is None: d = d.replace(tzinfo=timezone.utc)
    off = -7 if d < datetime(2026, 11, 1, 9, tzinfo=timezone.utc) else -8
    return (d + timedelta(hours=off)).date().isoformat()
fee = lambda p: math.ceil(7 * p * (1 - p) - 1e-9) / 100
clip = lambda p: min(.99, max(.01, p))
lg = lambda p: math.log(clip(p) / (1 - clip(p)))
TEST = [(datetime(2026, 10, 28) + timedelta(days=i)).date().isoformat() for i in range(17)]  # Oct28..Nov13

import sqlite3
MK = {'PROP:player_points': 'P', 'PROP:player_rebounds': 'R', 'PROP:player_assists': 'A', 'PROP:player_threes': 'T3',
      'PROP:player_goals': 'G', 'TOTAL': 'TOTAL', 'SPREAD': 'SPREAD'}
ladders = collections.defaultdict(list)   # (eid, kind, who) -> rows
evcode = {}; evinfo = {}; evstart = {}
for t, lgu, eid, start, ser, mk, pn, line, yb, ya, nb, na, yas, nas, fa in LAD:
    if mk not in MK or line is None or yb is None or ya is None or lgu not in ('nba', 'nhl'): continue
    kind = MK[mk]
    if lgu == 'nba' and kind == 'G': continue
    if lgu == 'nhl' and kind in ('R', 'A', 'T3'): continue
    parts = t.split('-')
    if len(parts) < 3: continue
    evcode[eid] = parts[1][7:]; evinfo[eid] = (lgu, ptdate(start)); evstart[eid] = start
    if kind == 'SPREAD': who = re.sub(r'\d+$', '', parts[2]); x = -line
    elif kind == 'TOTAL': who = ''; x = line
    else: who = parts[2]; x = line
    ladders[(eid, kind, who)].append(dict(t=t, x=x, yb=yb, ya=ya, na=na, mid=(yb + ya) / 2, yas=yas, fa=fa, pn=pn, line=line, start=start))

def team_split(eid):
    s = evcode[eid]; whos = [w for (e, k, w) in ladders if e == eid and w]
    sp = {w for (e, k, w) in ladders if e == eid and k == 'SPREAD'}
    best = None
    for i in range(2, len(s) - 1):
        a, h = s[:i], s[i:]
        exact = int(a in sp) + int(h in sp)          # spread suffixes are exact team codes (bug fix: MINMIA split as MI/NMIA)
        na_ = sum(1 for w in whos if w.startswith(a)); nh_ = sum(1 for w in whos if w.startswith(h))
        sc = (exact, min(na_, nh_) > 0, na_ + nh_)
        if best is None or sc > best[0]: best = (sc, a, h)
    return best[1], best[2]
TEAMS = {eid: team_split(eid) for eid in evcode}
def team_of(eid, w):
    a, h = TEAMS[eid]; c = [x for x in (a, h) if w.startswith(x)]
    return max(c, key=len) if c else None

def centre(L):
    L = sorted(L, key=lambda r: r['x']); xs = [r['x'] for r in L]; ls = [lg(r['mid']) for r in L]
    if len(L) < 2: return None, False
    for i in range(len(L) - 1):
        if ls[i] >= 0 >= ls[i + 1]:
            if ls[i] == ls[i + 1]: return (xs[i] + xs[i + 1]) / 2, True
            return xs[i] + (xs[i + 1] - xs[i]) * ls[i] / (ls[i] - ls[i + 1]), True
    j = (len(L) - 2, len(L) - 1) if ls[-1] > 0 else (0, 1)
    dx = xs[j[1]] - xs[j[0]]
    if dx <= 0: return None, False
    s = (ls[j[1]] - ls[j[0]]) / dx
    if s >= 0: return None, False
    if ls[-1] > 0:
        mu = xs[-1] - ls[-1] / s
        return (mu, False) if mu - xs[-1] <= dx else (None, False)
    mu = xs[0] - ls[0] / s
    return (mu, False) if xs[0] - mu <= dx else (None, False)

def settle(t):
    r = S.get(t)
    if not r or r[0] not in ('yes', 'no'): return None
    return 1.0 if r[0] == 'yes' else 0.0


def rows_of(eid, kind, who):
    out = []
    lgu, d = evinfo[eid]
    for r in ladders.get((eid, kind, who), []):
        y = settle(r['t'])
        if y is None: continue
        out.append(dict(ticker=r['t'], game=eid, date=d, sport=lgu, kind=kind, y=y, mid=r['mid'], ya=r['ya'], na=r['na'],
                        width=r['ya'] - r['yb'], yas=r['yas'], fa=r['fa'], pn=r['pn'], line=r['line'], start=r['start'], who=who))
    return out

# ---------- schedule / rest ----------
G = sqlite3.connect('file:data/game_lines.db?mode=ro', uri=True)
GE = G.execute("select source_event_id,sport,game_date,home,away from game_events where season=2026 and sport in ('NBA','NHL')").fetchall()
from datetime import date as _date
def dd(s): return _date.fromisoformat(s)
games_by_team = collections.defaultdict(list)
for sid, sp, gd, h, a in GE:
    games_by_team[(sp, h)].append(gd); games_by_team[(sp, a)].append(gd)
for k in games_by_team: games_by_team[k].sort()
GEI = {sid: (sp, gd, h, a) for sid, sp, gd, h, a in GE}
def b2b(sp, team_name, gd):
    prev = [x for x in games_by_team[(sp, team_name)] if x < gd]
    if not prev: return None
    return 1 if (dd(gd) - dd(prev[-1])).days == 1 else 0
TEAMS = {eid: team_split(eid) for eid in evcode}   # (away code, home code)
def team_of(eid, w):
    a, h = TEAMS[eid]; c = [x for x in (a, h) if w.startswith(x)]
    return max(c, key=len) if c else None
def ev_rest(eid):
    """returns (b2b_away, b2b_home) or None"""
    if eid not in GEI: return None
    sp, gd, h, a = GEI[eid]
    ba, bh = b2b(sp, a, gd), b2b(sp, h, gd)
    if ba is None or bh is None: return None
    return ba, bh
def side_of(eid, who):
    t = team_of(eid, who); a, h = TEAMS[eid]
    if t is None: return None
    return 'away' if t == a and t != h else ('home' if t == h else None)

# ---------- spread centres ----------
SC = {}
for (eid, kind, who), Lr in ladders.items():
    if kind != 'SPREAD' or evinfo[eid][0] != 'nba': continue
    mu, interp = centre(Lr)
    if mu is not None and interp: SC[(eid, who)] = mu
def abs_M(eid):
    a, h = TEAMS[eid]
    v = [abs(SC[(eid, t)]) for t in (a, h) if (eid, t) in SC]
    return v[0] if v else None

# ---------- Dabble ----------
D = sqlite3.connect('file:data/dabble_board.db?mode=ro', uri=True)
DB = collections.defaultdict(list)
SM = {('nba', 'points'): 'P', ('nba', 'rebounds'): 'R', ('nba', 'assists'): 'A', ('nba', 'threes'): 'T3', ('nhl', 'goals'): 'G', ('nhl', 'points'): 'P'}
for fa, lgx, fx, st, pk, stat, line, o, u in D.execute("select fetched_at,league,fixture_id,start_utc,player_key,stat,line,over_price,under_price from board where league in ('nba','nhl') and over_price>1 and under_price>1"):
    k = SM.get((lgx, stat))
    if k: DB[(lgx, pk, k, round(line, 2))].append((fa, st, (1 / o) / ((1 / o) + (1 / u))))
for k in DB: DB[k].sort()
def parse_t(s):
    d = datetime.fromisoformat(s.replace('Z', '+00:00'))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
def dabble_p(r):
    best = None
    tk = parse_t(r['fa']); ts = parse_t(r['start'])
    for fa, st, p in DB.get((r['sport'], r['pn'], r['kind'], round(r['line'], 2)), []):
        tf = parse_t(fa)
        if abs((parse_t(st) - ts).total_seconds()) > 3 * 3600: continue
        if tf <= tk and tf <= ts and (tk - tf).total_seconds() <= 240 * 60: best = p
    return best

PROPK = {'nba': ('P', 'R', 'A', 'T3'), 'nhl': ('G', 'P')}
def all_rows(sports, kinds=None):
    R = []
    for (eid, kind, who) in list(ladders):
        lgu = evinfo[eid][0]
        if lgu not in sports or kind in ('TOTAL', 'SPREAD'): continue
        if kinds is not None and kind not in kinds: continue
        if kind not in PROPK[lgu]: continue
        R += rows_of(eid, kind, who)
    return R

def cohort(hid):
    R = []
    if hid in ('R19-01', 'R19-03'):
        sp = 'nba' if hid == 'R19-01' else 'nhl'
        for r in all_rows((sp,)):
            rr = ev_rest(r['game']); sd = side_of(r['game'], r['who'])
            if rr is None or sd is None: continue
            f = (rr[0] - rr[1]) if sd == 'away' else (rr[1] - rr[0])
            R.append(dict(r, f=lambda d, f=f: float(f)))
    elif hid in ('R19-02', 'R19-04'):
        sp = 'nba' if hid == 'R19-02' else 'nhl'
        for (eid, kind, who) in list(ladders):
            if kind != 'TOTAL' or evinfo[eid][0] != sp: continue
            rr = ev_rest(eid)
            if rr is None: continue
            for r in rows_of(eid, 'TOTAL', ''): R.append(dict(r, f=lambda d, f=float(sum(rr)): f))
    elif hid == 'R19-05':
        for r in all_rows(('nba', 'nhl')):
            if r['yas'] is None or r['yas'] < 0: continue
            R.append(dict(r, f=lambda d, f=math.log1p(r['yas']): f))
    elif hid == 'R19-06':
        for r in all_rows(('nba', 'nhl')):
            p = dabble_p(r)
            if p is None: continue
            R.append(dict(r, f=lambda d, f=lg(p) - lg(r['mid']): f))
    elif hid == 'R19-07':
        for r in all_rows(('nba', 'nhl')):
            sd = side_of(r['game'], r['who'])
            if sd is None: continue
            R.append(dict(r, f=lambda d, f=(1.0 if sd == 'home' else -1.0): f))
    elif hid == 'R19-08':
        for r in all_rows(('nba',), ('P', 'R', 'A')):
            m = abs_M(r['game'])
            if m is None: continue
            R.append(dict(r, f=lambda d, f=m: f))
    return R

def fit(X, y, ridge=1e-6):
    b = np.zeros(X.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-X @ b)); W = p * (1 - p)
        H = X.T @ (X * W[:, None]) + ridge * np.eye(X.shape[1]); gr = X.T @ (y - p) - ridge * b
        st = np.linalg.solve(H, gr); b += st
        if np.abs(st).max() < 1e-9: break
    return b

def walk(R):
    out = []; coefs = {}
    for d in TEST:
        tr = [(r, r['f'](d)) for r in R if r['date'] < d]; tr = [(r, g) for r, g in tr if g is not None]
        te = [(r, r['f'](d)) for r in R if r['date'] == d]; te = [(r, g) for r, g in te if g is not None]
        if len(tr) < 200 or not te: continue
        yt = np.array([r['y'] for r, _ in tr])
        XB = lambda rs: np.array([[1, lg(r['mid'])] for r, _ in rs]); XC = lambda rs: np.array([[1, lg(r['mid']), g] for r, g in rs])
        bB = fit(XB(tr), yt); bC = fit(XC(tr), yt); coefs[d] = (bB.tolist(), bC.tolist())
        pB = 1 / (1 + np.exp(-XB(te) @ bB)); pC = 1 / (1 + np.exp(-XC(te) @ bC))
        for (r, g), a, b in zip(te, pB, pC):
            o = {k: v for k, v in r.items() if k != 'f'}; o.update(g=g, pB=float(a), pC=float(b)); out.append(o)
    return out, coefs

def bets(P, pk):
    B = []
    for r in P:
        p = r[pk]
        if r['width'] > .06 + 1e-9: continue
        ya, na = r['ya'], r['na']
        if ya is not None and .05 <= ya <= .95 and p - ya - fee(ya) > .02: B.append((r['game'], r['y'] - ya - fee(ya), ya + fee(ya)))
        elif na is not None and .05 <= na <= .95 and (1 - p) - na - fee(na) > .02: B.append((r['game'], (1 - r['y']) - na - fee(na), na + fee(na)))
    return B

rng = np.random.default_rng(19)
def boot_mean(P, f, reps=4000):
    G = collections.defaultdict(list)
    for r in P: G[r['game']].append(f(r))
    keys = list(G); Sx = np.array([sum(G[k]) for k in keys]); N = np.array([len(G[k]) for k in keys])
    I = rng.integers(0, len(keys), (reps, len(keys))); bs = Sx[I].sum(1) / N[I].sum(1)
    return float(Sx.sum() / N.sum()), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)), float((bs <= 0).mean()), len(keys)
def boot_roi(B, reps=4000):
    if not B: return None, None, None, 1.0, 0, 0
    G = collections.defaultdict(lambda: [0.0, 0.0])
    for gm, pr, cost in B: G[gm][0] += pr; G[gm][1] += cost
    keys = list(G); Pp = np.array([G[k][0] for k in keys]); Cc = np.array([G[k][1] for k in keys])
    I = rng.integers(0, len(keys), (reps, len(keys))); bs = Pp[I].sum(1) / Cc[I].sum(1)
    return float(Pp.sum() / Cc.sum()), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)), float((bs <= 0).mean()), len(B), len(keys)
def ll(y, p):
    p = max(min(p, 1 - 1e-12), 1e-12); return y * math.log(p) + (1 - y) * math.log(1 - p)


HYP = ['R19-0%d' % i for i in range(1, 9)]
results = {}; endpoints = []
for hid in HYP:
    R = cohort(hid)
    P, coefs = walk(R)
    res = dict(rows_all=len(R), games_all=len({r['game'] for r in R}), oos_rows=len(P))
    if P:
        dll = boot_mean(P, lambda r: ll(r['y'], r['pC']) - ll(r['y'], r['pB']))
        dbr = boot_mean(P, lambda r: (r['y'] - r['pB']) ** 2 - (r['y'] - r['pC']) ** 2)
        mll = boot_mean(P, lambda r: ll(r['y'], r['pB']) - ll(r['y'], r['mid']))
        res.update(dLL=dll[:3], dLL_p=dll[3], games=dll[4], dBrier=dbr[:3], B_vs_mid_LL=mll[:3],
                   c_last=coefs[max(coefs)][1][-1], c_by_date={k: round(v[1][-1], 4) for k, v in coefs.items()},
                   g_sd=float(np.std([r['g'] for r in P])), g_mean=float(np.mean([r['g'] for r in P])))
        rC = boot_roi(bets(P, 'pC')); rB = boot_roi(bets(P, 'pB'))
        res.update(roi=rC[:3], roi_p=rC[3], bets=rC[4], bet_games=rC[5], control_roi_B=rB[:3], control_bets=rB[4])
        endpoints += [(hid + 'a', dll[3]), (hid + 'b', rC[3])]
    else:
        endpoints += [(hid + 'a', 1.0), (hid + 'b', 1.0)]
    results[hid] = res; print(hid, json.dumps({k: v for k, v in res.items() if k != 'c_by_date'}), flush=True)
m = len(endpoints); order = sorted(range(m), key=lambda i: endpoints[i][1]); q = [0] * m; prev = 1.0
for rank, i in reversed(list(enumerate(order, 1))):
    prev = min(prev, endpoints[i][1] * m / rank); q[i] = prev
Q = {endpoints[i][0]: (endpoints[i][1], q[i]) for i in range(m)}
for hid, res in results.items():
    res['q_dLL'] = Q[hid + 'a'][1]; res['q_roi'] = Q[hid + 'b'][1]
    ok = bool(res.get('dLL') and res['q_dLL'] <= .10 and res['q_roi'] <= .10 and res['dLL'][1] > 0 and res.get('roi')
          and res['roi'][1] is not None and res['roi'][1] > 0 and res['dBrier'][0] > 0)
    if ok: res['verdict'] = 'GO' if res['bets'] >= 200 and res['bet_games'] >= 60 else 'PAPER_LEAD'
    else: res['verdict'] = 'EMPTY' if not res['oos_rows'] else 'NOT_GO'
results['_meta'] = dict(prereg='37ce8043', test_dates=TEST, endpoints=m, seed=19, reps=4000, Q=Q,
                        ladder_sha256='4120d4fb852296a0a4a699727d831f113c31a70d518a9bf2101374a036c999fa',
                        settlements_sha256='e501be9a624caf762227e7efd68f506e3fbbc45746a34eb3dec8196a5771a958')
json.dump(results, open('research/edge_lab/results_r19.json', 'w'), indent=1, default=float)
for k, v in Q.items(): print(k, 'p=%.4f q=%.4f' % v)
for hid, res in results.items():
    if hid != '_meta': print(hid, res['verdict'])
