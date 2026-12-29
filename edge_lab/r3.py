"""Run frozen R3 (research/edge_lab/HYPOTHESES_R3.md). Read-only; no network.
MB_DATA_DIR=... OPENBLAS_NUM_THREADS=1 python3 -m edge_lab.r3"""
import bisect, csv, glob, hashlib, json, math, os, pickle
from collections import defaultdict, Counter
from pathlib import Path
import numpy as np
from scipy.stats import nbinom, poisson
from odds_hist.edge_search import fit_residual
from .context import season
from .stats import bh, earlier
from .r2 import price, settle, summary, OUT
from .r2_data import minutes as mins

ROOT = Path(os.environ.get('MB_DATA_DIR', '/workspace/master-betting/data'))
REG = OUT/'HYPOTHESES_R3.md'


def load_panel():
    ps = sorted(glob.glob(str(OUT/'cache/r2-panel-*.pickle')), key=os.path.getmtime)
    rows, cov, ctx = pickle.loads(Path(ps[-1]).read_bytes())
    return [r for r in rows if r.get('graded', True)], ctx, Path(ps[-1]).name


def split(v):
    a, b = str(v).split('-'); return float(a), float(b)

# ---------------------------------------------------------------- NBA boxes
def nba_boxes(games):
    teams = {}; players = defaultdict(list); seen = set()
    for folder in ('nba_v2/box', 'nba_box'):
        for p in sorted((ROOT/'raw'/folder).glob('*.json')):
            d = json.loads(p.read_text()); gid = str(d['id'])
            if gid in seen or gid not in games: continue
            seen.add(gid); g = games[gid]; tt = {}
            for t in d.get('players', []):
                ab = t['team']['abbreviation']; tot = Counter(); ps = []; ok = True
                for s in t.get('statistics', [])[:1]:
                    for a in s.get('athletes', []):
                        v = dict(zip(s.get('keys', []), a.get('stats', [])))
                        if not v or not a.get('stats'): continue
                        try:
                            fgm, fga = split(v['fieldGoalsMade-fieldGoalsAttempted']); ftm, fta = split(v['freeThrowsMade-freeThrowsAttempted'])
                            rec = dict(pos=next((c for c in ('C','G','F') if c in a['athlete'].get('position',{}).get('abbreviation','')),None), min=mins(v['minutes']), pts=float(v['points']), ast=float(v['assists']), oreb=float(v['offensiveRebounds']), dreb=float(v['defensiveRebounds']), fgm=fgm, fga=fga, ftm=ftm, fta=fta, to=float(v['turnovers']), pf=float(v['fouls']))
                        except (KeyError, ValueError): ok = False; continue
                        tot.update({k:x for k,x in rec.items() if k!='pos'}); ps.append((str(a['athlete']['id']), rec))
                if ps and ok: tt[ab] = (dict(tot), ps)
            if len(tt) != 2: continue
            for ab, (tot, ps) in tt.items():
                opp = next(x for x in tt if x != ab)
                teams[gid, ab] = dict(tot=tot, opp=tt[opp][0], oppab=opp, day=g['day'], season=season(g['day'], 'nba'), home=g.get('home'))
                for pid, rec in ps: players[pid].append(dict(rec, gid=gid, team=ab, day=g['day'], season=season(g['day'], 'nba')))
    for v in players.values(): v.sort(key=lambda r: (r['day'], r['gid']))
    tg = defaultdict(list)
    for (gid, ab), t in teams.items(): tg[ab].append(dict(t, gid=gid))
    for v in tg.values(): v.sort(key=lambda r: (r['day'], r['gid']))
    return teams, players, tg


def before(hist, cutoff):
    i = bisect.bisect_left([h['day'] for h in hist], cutoff); return hist[:i]

# ------------------------------------------------------------------ A1
def a1_index(teams, S, arena, exclude_lac=False):
    """Shrunk arena assist-generosity index from training seasons S only."""
    tm = defaultdict(list)
    for (gid, ab), t in teams.items():
        if t['season'] in S and t['tot'].get('fgm'): tm[ab].append((t['home'], t['tot']['ast']/t['tot']['fgm']))
    out = {}
    for H in {h for v in tm.values() for h, _ in v if h}:
        res = []; n_games = set()
        for (gid, ab), t in teams.items():
            if t['season'] not in S or t['home'] != H or not t['tot'].get('fgm'): continue
            base = [x for h, x in tm[ab] if h != H]
            if not base: continue
            res.append(t['tot']['ast']/t['tot']['fgm'] - np.mean(base)); n_games.add(gid)
        n = len(n_games)
        if n >= 30: out[H] = (float(np.mean(res))*n/(n+41), float(np.mean(res)), n)
    return out


def a1(rows, teams, ctxgames, diag):
    idx = {}
    for y in (2024, 2025):
        S = {s for s in (2023, 2024) if s < y}; idx[y] = a1_index(teams, S, None)
        if y == 2025 and 'LAC' in idx[y]:
            lac = a1_index(teams, {2024}, None).get('LAC'); idx[y]['LAC'] = lac if lac else None
        if y == 2024: idx[y].pop('LAC', None)
    i23 = a1_index(teams, {2023}, None); i24 = a1_index(teams, {2024}, None)
    common = sorted(set(i23) & set(i24) - {'LAC'})
    rel = float(np.corrcoef([i23[h][1] for h in common], [i24[h][1] for h in common])[0, 1])
    i24b = a1_index(teams, {2024}, None); i25 = a1_index(teams, {2025}, None); c2 = sorted(set(i24b) & set(i25))
    diag['A1'] = dict(split_half_r_2023_vs_2024=rel, arenas=len(common), descriptive_r_2024_vs_2025=float(np.corrcoef([i24b[h][1] for h in c2], [i25[h][1] for h in c2])[0, 1]), kill=rel < .30)
    sd = {y: float(np.std([v[0] for v in idx[y].values() if v], ddof=1)) for y in idx}
    diag['A1']['sd'] = sd; diag['A1']['index'] = {y: {h: v[0] for h, v in idx[y].items() if v} for y in idx}
    over, under = [], []
    for r in rows:
        if r['market'] != 'player_assists' or r['season'] not in idx: continue
        H = ctxgames.get(r['gid'], {}).get('home'); v = idx[r['season']].get(H)
        if not v: continue
        r.setdefault('features', {})['A1'] = [v[0]]
        if v[0] >= sd[r['season']]: over.append(r)
        if v[0] <= -sd[r['season']]: under.append(r)
    return over, under, rel < .30

# ------------------------------------------------------------------ A2
def officials():
    out = {}
    for p in (ROOT/'raw/nba_v2/summary').glob('*.json'):
        d = json.loads(p.read_text()); o = [x.get('fullName') or x.get('displayName') for x in d.get('gameInfo', {}).get('officials', [])]
        if len(o) >= 3: out[p.stem] = o
    return out


def a2(rows, teams, players, diag):
    offs = officials(); games = defaultdict(dict)
    for (gid, ab), t in teams.items(): games[gid][ab] = t
    rate = {}
    for gid, tt in games.items():
        if len(tt) != 2 or gid not in offs: continue
        a = list(tt.values())[0]; T = [a['tot'], a['opp']]
        poss = sum(x['fga']+.44*x['fta']-x['oreb']+x['to'] for x in T)
        if poss > 0: rate[gid] = (sum(x['pf']+x['fta'] for x in T)/poss*100, a['season'])
    seasons = sorted({s for _, s in rate.values()}); diag['A2'] = dict(official_seasons=seasons, games_with_officials=len(rate))
    crew = {}; sds = {}
    for y in seasons:
        tr = [(g, v) for g, (v, s) in rate.items() if s < y]
        if not tr: continue
        lg = np.mean([v for _, v in tr]); per = defaultdict(list)
        for g, v in tr:
            for o in offs[g]: per[o].append(v)
        oi = {o: (len(v)*np.mean(v)+30*lg)/(len(v)+30)-lg for o, v in per.items()}
        ci = lambda g: float(np.mean([oi.get(o, 0.) for o in offs[g]]))
        sds[y] = float(np.std([ci(g) for g, _ in tr], ddof=1))
        for g, (v, s) in rate.items():
            if s == y: crew[g] = ci(g)
    diag['A2']['sd'] = sds
    over, under = [], []
    for r in rows:
        if r['market'] != 'player_points' or r['gid'] not in crew: continue
        prev = [h for h in players.get(r['pid'], []) if h['season'] == r['season']-1]
        share = sum(h['ftm'] for h in prev)/sum(h['pts'] for h in prev) if len(prev) >= 10 and sum(h['pts'] for h in prev) > 0 else None
        c = crew[r['gid']]; r.setdefault('features', {})['A2'] = [c, c*(share or 0.)]
        if share is not None and share >= .25:
            if c >= sds[r['season']]: over.append(r)
            if c <= -sds[r['season']]: under.append(r)
    return over, under

# ------------------------------------------------------------------ A6
def a6(rows, teams, players, tg, ctxgames, diag):
    def miss(t): return t['fga']-t['fgm']
    def proj(r):
        h = before(players.get(r['pid'], []), r['feature_cutoff']); pos = r.get('prior_position')
        if len(h) < 10 or pos not in ('G', 'F', 'C'): return None
        team = h[-1]['team']; gm = ctxgames.get(r['gid'], {}); teams_ = gm.get('teams', [])
        if team not in teams_: return None
        opp = next(t for t in teams_ if t != team)
        th = before(tg.get(team, []), r['feature_cutoff'])[-10:]; oh = before(tg.get(opp, []), r['feature_cutoff'])[-10:]
        if len(th) < 10 or len(oh) < 10: return None
        dch = och = ds = os_ = 0.
        for x in h:
            t = teams.get((x['gid'], x['team']))
            if not t: continue
            dch += miss(t['opp'])*x['min']/48; och += miss(t['tot'])*x['min']/48; ds += x['dreb']; os_ += x['oreb']
        return pos, ds, dch, os_, och, float(np.mean([x['min'] for x in h[-10:]])), float(np.mean([miss(x['tot']) for x in oh])), float(np.mean([miss(x['tot']) for x in th]))
    L = {}
    for y in (2024, 2025):
        acc = defaultdict(lambda: [0., 0., 0., 0.])
        for pid, hs in players.items():
            for x in hs:
                t = teams.get((x['gid'], x['team']))
                if x['season'] >= y or not t or not x['pos']: continue
                a = acc[x['pos']]; a[0] += x['dreb']; a[1] += miss(t['opp'])*x['min']/48; a[2] += x['oreb']; a[3] += miss(t['tot'])*x['min']/48
        L[y] = {k: (v[0]/v[1], v[2]/v[3]) for k, v in acc.items() if v[1] > 0 and v[3] > 0}
    reb = [r for r in rows if r['market'] == 'player_rebounds']
    P = {id(r): proj(r) for r in reb}
    def mu(r, y):
        p = P[id(r)]
        if not p or p[0] not in L.get(y, {}): return None
        Ld, Lo = L[y][p[0]]
        return p[5]/48*(p[6]*(p[1]+100*Ld)/(p[2]+100) + p[7]*(p[3]+100*Lo)/(p[4]+100))
    phi = {}
    for y in (2024, 2025):
        z = [(r['actual'], mu(r, y)) for r in reb if r['season'] < y]; z = [(a, m) for a, m in z if m]
        phi[y] = sum((a-m)**2 for a, m in z)/sum(m for a, m in z) if z else None
    n = 0; crps_like = []
    for r in reb:
        y = r['season']
        if y not in phi or not phi[y]: continue
        m = mu(r, y)
        if not m: continue
        f = phi[y]; dist = nbinom(m/(f-1), 1/f) if f > 1 else poisson(m); Lr = r['line']
        if float(Lr).is_integer(): po, pu = dist.sf(Lr), dist.cdf(Lr-1)
        else: po, pu = dist.sf(math.floor(Lr)), dist.cdf(math.floor(Lr))
        if po+pu <= 0: continue
        p = min(max(po/(po+pu), 1e-6), 1-1e-6)
        r.setdefault('features', {})['A6'] = [math.log(p/(1-p))-math.log(r['market_p']/(1-r['market_p']))]; r['a6_p'] = p; r['a6_mu'] = m; n += 1
    diag['A6'] = dict(league_rates={y: {k: [round(a, 4), round(b, 4)] for k, (a, b) in d.items()} for y, d in L.items()}, phi=phi, featured_rows=n,
                      mean_abs_err_model={y: float(np.mean([abs(r['actual']-r['a6_mu']) for r in reb if r['season'] == y and 'a6_mu' in r])) for y in (2024, 2025)})

# ------------------------------------------------------------------ A10
def a10(rows, players, ctxgames, diag):
    hist = defaultdict(list)
    for gid, g in sorted(ctxgames.items(), key=lambda kv: (kv[1]['day'], kv[0])):
        if len(g.get('teams', [])) != 2 or len(g.get('scores', {})) != 2: continue
        a, b = g['teams']
        if a not in g['scores'] or b not in g['scores']: continue
        hist[a].append((g['day'], g['scores'][a]-g['scores'][b])); hist[b].append((g['day'], g['scores'][b]-g['scores'][a]))
    def strength(t, cutoff):
        v = [m for d, m in hist.get(t, []) if d < cutoff]
        return np.mean(v) if len(v) >= 10 else None
    pts, rebs = [], []; cache = {}
    for r in rows:
        if r['market'] not in ('player_points', 'player_rebounds'): continue
        g = ctxgames.get(r['gid'], {})
        if len(g.get('teams', [])) != 2: continue
        key = r['gid']
        if key not in cache:
            s = [strength(t, r['feature_cutoff']) for t in g['teams']]
            cache[key] = None if None in s else abs(s[0]-s[1])
        if cache[key] is None or cache[key] < 10: continue
        h = before(players.get(r['pid'], []), r['feature_cutoff'])
        if len(h) < 10: continue
        m = np.mean([x['min'] for x in h[-10:]])
        if 10 <= m <= 22: (pts if r['market'] == 'player_points' else rebs).append(r)
    diag['A10'] = dict(blowout_games=sum(v is not None and v >= 10 for v in cache.values()), proxy_games=len(cache))
    return pts, rebs

# ------------------------------------------------------------------ A4 NHL
def nhl_goalies():
    games = {}; seen = set()
    for folder in ('nhl_v2/box', 'nhl_box'):
        for p in sorted((ROOT/'raw'/folder).glob('*.json')):
            d = json.loads(p.read_text()); gid = str(d['id'])
            if gid in seen: continue
            seen.add(gid); day = d.get('gameDate', '')[:10]; rec = {}
            for s in ('homeTeam', 'awayTeam'):
                ab = d[s]['abbrev']; gs = d.get('playerByGameStats', {}).get(s, {}).get('goalies', [])
                st = [g for g in gs if g.get('starter')]
                rec[ab] = dict(starter=str(st[0]['playerId']) if len(st) == 1 else None, goalies=[(str(g['playerId']), float(g.get('saves') or 0), float(g.get('shotsAgainst') or 0)) for g in gs])
                for ab2, pl in ((ab, [str(a['playerId']) for grp in ('forwards', 'defense') for a in d.get('playerByGameStats', {}).get(s, {}).get(grp, [])]),):
                    rec[ab]['skaters'] = pl
            games[gid] = dict(day=day, season=season(day, 'nhl'), teams=rec) if day else None
    return {k: v for k, v in games.items() if v}


def a4(rows, diag):
    G = nhl_goalies(); order = sorted(G.items(), key=lambda kv: (kv[1]['day'], kv[0]))
    ghist = defaultdict(list); starts = defaultdict(list); skater_team = defaultdict(list)
    for gid, g in order:
        for ab, t in g['teams'].items():
            for pid, sv, sh in t['goalies']: ghist[pid].append((g['day'], g['season'], sv, sh))
            starts[ab].append((g['day'], g['season'], t['starter']))
            for p in t['skaters']: skater_team[p].append((g['day'], ab))
    lg = {}
    for y in sorted({g['season'] for g in G.values()}):
        tr = [(sv, sh) for v in ghist.values() for d, s, sv, sh in v if s < y]
        if tr: lg[y] = sum(a for a, b in tr)/sum(b for a, b in tr)
    def quality(pid, cutoff, y, L):
        v = [(sv, sh) for d, s, sv, sh in ghist.get(pid, []) if d < cutoff and s in (y-1, y)]
        sv = sum(a for a, b in v); sh = sum(b for a, b in v)
        return (sv+1500*L)/(sh+1500)
    def backup(ab, pid, cutoff, y):
        st = [s for d, ss, s in starts.get(ab, []) if d < cutoff and ss == y]
        return len(st) >= 10 and sum(s == pid for s in st)/len(st) < .25
    terc = {}
    for y in lg:
        q = [quality(t['starter'], g['day'], g['season'], lg[y]) for gid, g in order for t in g['teams'].values() if g['season'] < y and t['starter']]
        if len(q) > 100: terc[y] = tuple(np.percentile(q, [100/3, 200/3]))
    diag['A4'] = dict(league_sv=lg, terciles={y: list(v) for y, v in terc.items()})
    out = defaultdict(list); nfeat = 0
    for r in rows:
        if r['lg'] != 'nhl': continue
        g = G.get(r['gid']); y = r['season']
        if not g or y not in lg: continue
        tm = [ab for d, ab in skater_team.get(r['pid'], []) if d < r['feature_cutoff']]
        team = r.get('team') or (tm[-1] if tm else None)
        if team not in g['teams']: continue
        opp = next(a for a in g['teams'] if a != team); st = g['teams'][opp]['starter']
        if not st: continue
        q = quality(st, r['feature_cutoff'], y, lg[y]); b = backup(opp, st, r['feature_cutoff'], y)
        r.setdefault('features', {})['A4'] = [q, float(b)]; nfeat += 1
        if y not in terc: continue
        lo, hi = terc[y]
        if b or q <= lo: out[r['market'], 'over'].append(r)
        elif q >= hi: out[r['market'], 'under'].append(r)
    diag['A4']['featured_rows'] = nfeat
    return out

# ------------------------------------------------------------------ NFL
def nfl(rows, diag):
    sched = [r for r in csv.DictReader((ROOT/'raw/nfl_games.csv').open()) if r['game_type'] == 'REG']
    G = {r['game_id']: r for r in sched}
    byteam = defaultdict(list)
    for r in sched:
        for side in ('home', 'away'): byteam[r['season'], r[side+'_team']].append((int(r['week']), r[side+'_qb_id'], r['game_id']))
    change = {}
    for (s, t), v in byteam.items():
        v.sort()
        for i in range(1, len(v)):
            if v[i][1] and v[i-1][1]: change[v[i][2], t] = v[i][1] != v[i-1][1]
    weekly = defaultdict(list)
    for p in sorted((ROOT/'raw').glob('nfl_week_*.csv')):
        for w in csv.DictReader(p.open()):
            if w.get('season_type', 'REG') != 'REG': continue
            weekly[w['player_id']].append(w)
    def prior(pid, gid, key):
        g = G[gid]; out = []
        for w in weekly.get(pid, []):
            if w['season'] == g['season'] and int(w['week']) < int(g['week']):
                try: out.append(float(w[key]))
                except (ValueError, TypeError): pass
        return out
    A5 = defaultdict(list); A8 = defaultdict(list); buckets = defaultdict(list)
    rb = defaultdict(list)
    for r in rows:
        if r['lg'] != 'nfl' or r['gid'] not in G or not r.get('team'): continue
        g = G[r['gid']]; pos = r.get('prior_position')
        try: sl = float(g['spread_line'])
        except ValueError: sl = None
        if change.get((r['gid'], r['team'])):
            if pos in ('WR', 'TE') and r['market'] in ('player_receptions', 'player_reception_yds'):
                ts = prior(r['pid'], r['gid'], 'target_share')
                if len(ts) >= 3 and np.mean(ts) >= .15: A5['rec_under' if r['market'] == 'player_receptions' else 'yds_under'].append(r)
            if pos == 'RB' and r['market'] == 'player_receptions': A5['rb_rec_over'].append(r)
        if sl is None: continue
        m = sl if r['team'] == g['home_team'] else -sl; r['team_spread_margin'] = m
        role = 'fav' if m >= 7 else 'dog' if m <= -7 else None
        if pos == 'RB' and r['market'] == 'player_rush_yds':
            c = prior(r['pid'], r['gid'], 'carries'); rb[r['gid'], r['team']].append((np.mean(c) if len(c) >= 2 else None, r))
        if pos == 'WR' and r['market'] == 'player_receptions':
            if role: A8[role, 'wr_rec'].append(r)
            buckets['wr_rec', bucket(m)].append(r)
    for k, v in rb.items():
        v = [x for x in v if x[0] is not None]
        if not v: continue
        v.sort(key=lambda x: -x[0])
        if len(v) > 1 and v[0][0] == v[1][0]: continue
        r = v[0][1]; m = r['team_spread_margin']; role = 'fav' if m >= 7 else 'dog' if m <= -7 else None
        if role: A8[role, 'rb1_rush'].append(r)
        buckets['rb1_rush', bucket(m)].append(r)
    diag['NFL'] = dict(qb_change_team_games=sum(change.values()), qb_change_team_games_with_props=len({(r['gid'], r['team']) for v in A5.values() for r in v}))
    return A5, A8, buckets


def bucket(m):
    a = abs(m); side = 'fav' if m > 0 else 'dog' if m < 0 else 'pk'
    return side+(':<3' if a < 3 else ':3-6.5' if a < 7 else ':7-9.5' if a < 10 else ':>=10')

# ------------------------------------------------------------------ evaluation
def fixed(rows, side):
    return [settle(r, side) for r in rows]


def offset(rows, fam, e):
    preds = []; folds = []
    for yr in sorted({r['season'] for r in rows}):
        train = [r for r in rows if earlier(r['season'], yr) and fam in r.get('features', {}) and r['actual'] != r['line']]
        val = [r for r in rows if r['season'] == yr and fam in r.get('features', {})]
        f = dict(season=yr, train_n=len(train), train_games=len({r['event_id'] for r in train}), eligible=len(val), predicted=0)
        if len(train) >= 500 and f['train_games'] >= 50 and val:
            pp = fit_residual([r['features'][fam] for r in train], [r['y'] for r in train], [r['market_p'] for r in train], [r['features'][fam] for r in val], [r['market_p'] for r in val], penalty=20.)
            preds += [(r, float(np.clip(p, 1e-6, 1-1e-6))) for r, p in zip(val, pp)]; f['predicted'] = len(val)
        folds.append(f)
    bets = []
    for r, p in preds:
        d = p-r['market_p']
        if abs(d) < e: continue
        side = 'over' if d > 0 else 'under'
        if (p if side == 'over' else 1-p)*price(r, side)-1 > 0: bets.append(settle(r, side))
    def ll(y, p): return -y*math.log(p)-(1-y)*math.log(1-p)
    z = [(r, p) for r, p in preds if r['actual'] != r['line']]
    sc = dict(n=len(z), model_ll=float(np.mean([ll(r['y'], p) for r, p in z])) if z else None, close_ll=float(np.mean([ll(r['y'], r['market_p']) for r, p in z])) if z else None)
    return bets, folds, sc


def result(tid, bets, note=None, extra=None):
    s = summary(bets); s.pop('concentration', None)
    o = summary([b for b in bets if b['season'] >= 2025]); o.pop('concentration', None)
    seas = {}
    for y in sorted({b['season'] for b in bets}):
        x = summary([b for b in bets if b['season'] == y]); seas[y] = dict(n=x['n'], games=x['games'], roi=x['median_roi'])
    return dict(id=tid, **s, oos=dict(n=o['n'], games=o['games'], median_roi=o['median_roi'], median_ci=o['median_ci']), seasons=seas, note=note, **(extra or {}))


def main():
    rows, ctx, panel_name = load_panel(); diag = dict(panel=panel_name, registration_sha256=hashlib.sha256(REG.read_bytes()).hexdigest())
    nba_games = ctx['nba'][3]; tests = []
    nba = [r for r in rows if r['lg'] == 'nba']
    teams, players, tg = nba_boxes(nba_games); print('boxes', len(teams), len(players), flush=True)
    o, u, kill = a1(nba, teams, nba_games, diag)
    ast = [r for r in nba if r['market'] == 'player_assists']
    if kill:
        for t in ('A1-over', 'A1-under', 'A1-off-e03', 'A1-off-e05'): tests.append(result(t, [], 'abandoned: split-half reliability < .30'))
    else:
        tests.append(result('A1-over', fixed(o, 'over'))); tests.append(result('A1-under', fixed(u, 'under')))
        for e in (.03, .05):
            b, f, sc = offset(ast, 'A1', e); tests.append(result(f'A1-off-e0{int(e*100)}', b, extra=dict(folds=f, scores=sc)))
    print('A1', flush=True)
    o, u = a2(nba, teams, players, diag); pts = [r for r in nba if r['market'] == 'player_points']
    tests.append(result('A2-over', fixed(o, 'over'), 'close-time-known; officials cached only 2023-24 seasons'))
    tests.append(result('A2-under', fixed(u, 'under'), 'close-time-known'))
    for e in (.03, .05):
        b, f, sc = offset(pts, 'A2', e); tests.append(result(f'A2-off-e0{int(e*100)}', b, 'close-time-known', dict(folds=f, scores=sc)))
    print('A2', flush=True)
    A = a4([r for r in rows if r['lg'] == 'nhl'], diag); npts = [r for r in rows if r['lg'] == 'nhl' and r['market'] == 'player_points']
    tests.append(result('A4-over', fixed(A['player_points', 'over'], 'over'), 'close-time-known'))
    tests.append(result('A4-under', fixed(A['player_points', 'under'], 'under'), 'close-time-known'))
    for e in (.03, .05):
        b, f, sc = offset(npts, 'A4', e); tests.append(result(f'A4-off-e0{int(e*100)}', b, 'close-time-known', dict(folds=f, scores=sc)))
    desc = dict(A4_sog_over=result('A4-sog-over(desc)', fixed(A['player_shots_on_goal', 'over'], 'over')), A4_sog_under=result('A4-sog-under(desc)', fixed(A['player_shots_on_goal', 'under'], 'under')))
    print('A4', flush=True)
    A5, A8, bk = nfl(rows, diag)
    tests.append(result('A5-rec-under', fixed(A5['rec_under'], 'under'), 'underpowered by declaration'))
    tests.append(result('A5-yds-under', fixed(A5['yds_under'], 'under'), 'underpowered by declaration'))
    tests.append(result('A5-rb-rec-over', fixed(A5['rb_rec_over'], 'over'), 'underpowered by declaration'))
    a6(nba, teams, players, tg, nba_games, diag); reb = [r for r in nba if r['market'] == 'player_rebounds']
    for e in (.03, .05):
        b, f, sc = offset(reb, 'A6', e); tests.append(result(f'A6-e0{int(e*100)}', b, extra=dict(folds=f, scores=sc)))
    print('A6', flush=True)
    for role, mk, side in (('fav', 'rb1_rush', 'over'), ('fav', 'rb1_rush', 'under'), ('fav', 'wr_rec', 'under'), ('fav', 'wr_rec', 'over'), ('dog', 'wr_rec', 'over'), ('dog', 'wr_rec', 'under'), ('dog', 'rb1_rush', 'under'), ('dog', 'rb1_rush', 'over')):
        tests.append(result(f'A8-{role}-{mk}-{side}', fixed(A8[role, mk], side)))
    desc['A8_buckets'] = {f'{mk} {b} {side}': (lambda x: dict(n=x['n'], games=x['games'], roi=x['median_roi'], effect=x['effect']))(summary(fixed(v, side))) for (mk, b), v in sorted(bk.items()) for side in ('over', 'under')}
    p, rb_ = a10(nba, players, nba_games, diag)
    tests.append(result('A10-pts-over', fixed(p, 'over'), 'strength proxy, not a real spread'))
    tests.append(result('A10-reb-over', fixed(rb_, 'over'), 'strength proxy, not a real spread'))
    assert len(tests) == 27, len(tests)
    for t, q in zip(tests, bh([t['p'] for t in tests])):
        t['q'] = q; powered = t['n'] >= 300 and t['games'] >= 30 and not t['inference_safeguard']
        t['verdict'] = 'SURVIVES' if powered and q <= .10 and t['oos']['n'] > 0 and (t['oos']['median_roi'] or -1) > 0 else 'abandoned' if (t.get('note') or '').startswith('abandoned') else 'rejected' if powered else 'underpowered'
    out = dict(protocol='HYPOTHESES_R3.md', diag=diag, tests=tests, descriptive=desc)
    (OUT/'results_r3.json').write_text(json.dumps(out, indent=1, default=str)); print('DONE', sum(t['verdict'] == 'SURVIVES' for t in tests), flush=True)


if __name__ == '__main__':
    main()
