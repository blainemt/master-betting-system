"""R21 run (prereg HYPOTHESES_R21.md, commit 75096a1a). Read-only: r18 ladder cache, hunt_b settlements, r21_lineups cache. Zero network."""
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


PROPK = {'nba': ('P', 'R', 'A', 'T3'), 'nhl': ('G', 'P')}
# ---------- unit residuals e per ladder ----------
E = {}   # (eid, kind, who) -> (date, e, sport)
RUNGS = collections.defaultdict(list)  # (sport, kind, date) -> [y-mid]
for (eid, kind, who), L in ladders.items():
    lgu, d = evinfo[eid]
    if kind == 'SPREAD': continue
    if kind != 'TOTAL' and kind not in PROPK[lgu]: continue
    rs = rows_of(eid, kind, who)
    if not rs: continue
    E[(eid, kind, who)] = (d, sum(r['y'] - r['mid'] for r in rs), lgu)
    if kind != 'TOTAL':
        for r in rs: RUNGS[(lgu, kind, d)].append(r['y'] - r['mid'])
by_player = collections.defaultdict(list)   # (sport, kind, who) -> [(date, e)]
by_team_tot = collections.defaultdict(list)  # (sport, team) -> [(date, e)]
for (eid, kind, who), (d, e, lgu) in E.items():
    if kind == 'TOTAL':
        for tm in TEAMS[eid]: by_team_tot[(lgu, tm)].append((d, e))
    else: by_player[(lgu, kind, who)].append((d, e))
for k in by_player: by_player[k].sort()
from datetime import date as _date
def prev_dates(d, k):
    x = _date.fromisoformat(d); return [(x - timedelta(days=i)).isoformat() for i in range(1, k + 1)]

def all_rows(sports, kinds=None):
    R = []
    for (eid, kind, who) in list(ladders):
        lgu = evinfo[eid][0]
        if lgu not in sports or kind in ('TOTAL', 'SPREAD'): continue
        if kind not in PROPK[lgu]: continue
        R += rows_of(eid, kind, who)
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

rng = np.random.default_rng(21)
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

# ================= R21 features (prereg HYPOTHESES_R21.md, commit 75096a1a) =================
import unicodedata
LU = json.load(open('research/edge_lab/cache/r21_lineups.json'))
def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r"[^a-z ]", ' ', s); w = s.split()
    while w and w[-1] in ('jr', 'sr', 'ii', 'iii', 'iv'): w = w[:-1]
    return ' '.join(w)
def utc(s):
    d = datetime.fromisoformat(s.replace('Z', '+00:00'))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
NHLMAP = {'LA': 'LAK', 'NJ': 'NJD', 'SJ': 'SJS', 'TB': 'TBL'}
# DFO snapshots: team -> captured_at -> rows ; snapshot_day per capture
DFO = collections.defaultdict(lambda: collections.defaultdict(list)); DFODAY = {}
for sd, ca, tm, src_, nm, pos, grp, cat, inj, gtd in LU['dfo']:
    DFO[tm][ca].append(dict(name=norm(nm), pos=pos, grp=grp, cat=cat, inj=inj, gtd=gtd)); DFODAY[ca] = sd
def cur_snap(D, key, d, start):
    st = utc(start); best = None
    for ca in D.get(key, {}):
        u = utc(ca)
        if u < st and ptdate(ca) == d and (best is None or u > utc(best)): best = ca
    return best
def prior_snaps(D, key, d, DAY):   # latest capture per snapshot_day < d, sorted by day
    per = {}
    for ca in D.get(key, {}):
        sd = DAY[ca]
        if sd < d and (sd not in per or utc(ca) > utc(per[sd])): per[sd] = ca
    return [per[k] for k in sorted(per)]
def fline(rows, nm):
    for r in rows:
        if r['name'] == nm and r['cat'] == 'ev' and r['grp'] in ('f1', 'f2', 'f3', 'f4'): return int(r['grp'][1])
    return None
def g1(rows):
    for r in rows:
        if r['grp'] == 'g' and r['pos'] == 'g1': return r['name']
    return None
def backup(tm, d, start):
    ca = cur_snap(DFO, tm, d, start)
    if not ca: return None
    cur = g1(DFO[tm][ca]); pr = [g1(DFO[tm][c]) for c in prior_snaps(DFO, tm, d, DFODAY)]
    pr = [x for x in pr if x]
    if cur is None or len(pr) < 2: return None
    cnt = collections.Counter(pr); top = max(cnt.values())
    modal = [x for x in reversed(pr) if cnt[x] == top][0]
    return 1.0 if cur != modal else 0.0
def nhl_teams(eid): return tuple(NHLMAP.get(t, t) for t in TEAMS[eid])
# RW: (team) -> captured_at -> rows ; player -> list
RW = collections.defaultdict(lambda: collections.defaultdict(list)); RWDAY = {}
for sd, ca, sp_, tm, home, pw, nm, mins in LU['rw']:
    if sp_ != 'nba': continue
    RW[tm][ca].append(dict(name=norm(nm), pw=pw, mins=mins)); RWDAY[ca] = sd
RW_BY_CA = collections.defaultdict(dict)  # ca -> name -> (team, mins)
for tm in RW:
    for ca, rows in RW[tm].items():
        for r in rows:
            if not r['pw'] and r['mins'] is not None: RW_BY_CA[ca][r['name']] = (tm, r['mins'])
def rw_cur(nm, d, start):
    st = utc(start); best = None
    for ca, m in RW_BY_CA.items():
        if nm in m and utc(ca) < st and ptdate(ca) == d and (best is None or utc(ca) > utc(best)): best = ca
    return best
def rw_prior(nm, d):
    per = {}
    for ca, m in RW_BY_CA.items():
        sd = RWDAY[ca]
        if nm in m and sd < d and (sd not in per or utc(ca) > utc(per[sd])): per[sd] = ca
    return [RW_BY_CA[per[k]][nm][1] for k in sorted(per)]
def team_list(tm, ca): return {r['name']: r['mins'] for r in RW[tm][ca] if not r['pw'] and r['mins'] is not None}
def steep(eid, kind, who):
    L = ladders[(eid, kind, who)]
    if len(L) < 3: return None
    M, _ = centre(L)
    if M is None: return None
    xs = np.array([r['x'] for r in L], float); ys = np.array([lg(r['mid']) for r in L])
    if np.ptp(xs) <= 0: return None
    s = float(np.polyfit(xs, ys, 1)[0])
    if s >= 0: return None
    return math.log(-s * math.sqrt(max(M, 0.5)))
DESC = collections.Counter()
def cohort(hid):
    n = int(hid[-1]); R = []
    if n == 4:
        for (eid, kind, who) in list(ladders):
            if kind != 'TOTAL' or evinfo[eid][0] != 'nhl': continue
            d = evinfo[eid][1]; st = evstart[eid]; b = [backup(t, d, st) for t in nhl_teams(eid)]
            if None in b: continue
            for r in rows_of(eid, 'TOTAL', ''): R.append(dict(r, f=lambda dd_, f=sum(b): f))
        return R
    sp = 'nhl' if n in (1, 2, 3, 8) else 'nba'
    cache = {}
    for r in all_rows((sp,)):
        key = (r['game'], r['kind'], r['who'])
        if key not in cache:
            f = None; eid = r['game']; d = r['date']; st = r['start']; nm = norm(r['pn'])
            if n in (7, 8):
                k = steep(eid, r['kind'], r['who']); f = ('steep', k) if k is not None else None
            elif sp == 'nhl':
                tms = nhl_teams(eid); mine = None; snaps = {}
                for t in tms:
                    ca = cur_snap(DFO, t, d, st)
                    if ca: snaps[t] = ca
                    if ca and any(x['name'] == nm for x in DFO[t][ca]): mine = t
                if mine is not None:
                    rows_ = DFO[mine][snaps[mine]]
                    if n == 1:
                        f = 1.0 if any(x['name'] == nm and x['grp'] == 'pp1' for x in rows_) else 0.0
                        DESC['dfo_inj_' + str(next((x['inj'] for x in rows_ if x['name'] == nm), None))] += 1
                    elif n == 2:
                        cl = fline(rows_, nm); ps = prior_snaps(DFO, mine, d, DFODAY)
                        pl = fline(DFO[mine][ps[-1]], nm) if ps else None
                        f = float(pl - cl) if cl is not None and pl is not None else None
                    elif n == 3:
                        opp = [t for t in tms if t != mine]
                        f = backup(opp[0], d, st) if opp else None
            else:
                ca = rw_cur(nm, d, st)
                if ca:
                    tm, mins = RW_BY_CA[ca][nm]
                    if n == 5:
                        pr = rw_prior(nm, d); f = float(mins - sum(pr) / len(pr)) if pr else None
                    elif n == 6:
                        cl = team_list(tm, ca)
                        ps = prior_snaps(RW, tm, d, RWDAY)
                        if len(cl) >= 10 and ps:
                            last = team_list(tm, ps[-1]); vac = 0.0
                            for p2, m2 in last.items():
                                if p2 == nm or m2 < 20 or p2 in cl: continue
                                hist = [RW_BY_CA[c][p2][1] for c in prior_snaps(RW, tm, d, RWDAY) if p2 in RW_BY_CA[c] and RW_BY_CA[c][p2][0] == tm]
                                vac += sum(hist) / len(hist)
                            f = vac / 10
            cache[key] = f
        f = cache[key]
        if f is None: continue
        if isinstance(f, tuple): R.append(dict(r, f=lambda dd_, k=f[1], m=r['mid']: lg(m) * k))
        else: R.append(dict(r, f=lambda dd_, f=f: f))
    return R

HYP = ['R21-0%d' % i for i in range(1, 9)]
results = {}; endpoints = []
for hid in HYP:
    R = cohort(hid)
    P, coefs = walk(R)
    res = dict(rows_all=len(R), games_all=len({r['game'] for r in R}), oos_rows=len(P),
               f_dist=dict(collections.Counter(round(r['f'](None), 1) for r in R).most_common(8)) if hid[-1] in '1234' else None)
    if P:
        dll = boot_mean(P, lambda r: ll(r['y'], r['pC']) - ll(r['y'], r['pB']))
        dbr = boot_mean(P, lambda r: (r['y'] - r['pB']) ** 2 - (r['y'] - r['pC']) ** 2)
        mll = boot_mean(P, lambda r: ll(r['y'], r['pB']) - ll(r['y'], r['mid']))
        res.update(dLL=dll[:3], dLL_p=dll[3], games=dll[4], dBrier=dbr[:3], B_vs_mid_LL=mll[:3],
                   c_last=coefs[max(coefs)][1][-1], c_by_date={k: round(v[1][-1], 4) for k, v in coefs.items()},
                   g_sd=float(np.std([r['g'] for r in P])), g_mean=float(np.mean([r['g'] for r in P])),
                   oos_dates=sorted({r['date'] for r in P}))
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
results['_meta'] = dict(prereg='75096a1a', test_dates=TEST, endpoints=m, seed=21, reps=4000, Q=Q, desc=dict(DESC),
                        ladder_sha256='4120d4fb852296a0a4a699727d831f113c31a70d518a9bf2101374a036c999fa',
                        settlements_sha256='e501be9a624caf762227e7efd68f506e3fbbc45746a34eb3dec8196a5771a958',
                        lineups_cache_sha256='365a8e19c68a57e5849c56cb9ef1b219d4c53635541d79f591db2f983884e335')
json.dump(results, open('research/edge_lab/results_r21.json', 'w'), indent=1, default=float)
for k, v in Q.items(): print(k, 'p=%.4f q=%.4f' % v)
for hid, res in results.items():
    if hid != '_meta': print(hid, res['verdict'])
