#!/usr/bin/env python3
"""Backtest of pre-game minutes/TOI-drop and teammate-out flags on graded legs (Dec 3-8).
Phases:  map   -> build player maps from local box files (read-only) and write needed NBA athlete ids
         fetch -> paced ESPN gamelog GETs for those NBA athletes into /workspace/correlation_work/lineup_backtest/nba_gl
         test  -> compute flags per leg using only games before the leg's game date, then evaluate
Inputs: /workspace/correlation_work/legs.csv (graded legs), data/raw/nba_box, data/raw/nhl_box (files), research/availability/snapshots (ESPN injury snapshots).
No live DB is opened.
"""
import csv, glob, json, math, os, random, re, sys, time, unicodedata, urllib.request, collections
from datetime import datetime, timedelta, timezone
REPO = '/workspace/master-betting'; W = '/workspace/correlation_work'; B = W + '/lineup_backtest'
os.makedirs(B + '/nba_gl', exist_ok=True)
phase = sys.argv[1]
ET = timezone(timedelta(hours=-5)); PT = timezone(timedelta(hours=-8))
def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z]', '', s)
def mmss(t):
    try: m, s = str(t).split(':'); return int(m) + int(s) / 60
    except Exception: return None
MONS = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def tok(player):  # TEAM+INITIAL+LAST+JERSEY e.g. PORJHOLIDAY5 (team 2-4 letters is given separately)
    return player
def legs():
    out = []
    for x in csv.DictReader(open(W + '/legs.csv')):
        if x['source'] in ('forward_tracker', 'real_ticket') and '2026-12-03' <= x['date'] <= '2026-12-08' and x['sport'] in ('nba', 'nhl') and x['kind'] == 'prop' and x['family'] in ('pts', 'reb', 'ast', 'threes', 'goal') and x['cal_p'] not in ('', None) and x['player']:
            m = re.match(r'^' + re.escape(x['team']) + r'([A-Z])([A-Z\-\.\']+?)(\d+)$', x['player'])
            if m: x['_init'], x['_last'], x['_jersey'] = m.group(1), m.group(2), m.group(3); out.append(x)
    return out
# ---- NBA index from local box: (jersey, last) -> set of athlete ids
def nba_index():
    idx = collections.defaultdict(set); info = {}; team_of = {}; tname = {}
    for f in glob.glob(REPO + '/data/raw/nba_box/*.json'):
        try: b = json.load(open(f))
        except Exception: continue
        for tm in b.get('players', []):
            ab = tm['team']['abbreviation']; tname[tm['team']['displayName']] = ab
            for s in tm.get('statistics', []):
                for a in s.get('athletes', []):
                    at = a['athlete']; nm = at['displayName']; parts = nm.replace('.', '').split()
                    last = norm(' '.join(parts[1:])) if len(parts) > 1 else norm(nm)
                    idx[(str(at.get('jersey')), last, norm(parts[0])[:1])].add(at['id'])
                    info[at['id']] = nm; team_of[at['id']] = ab
    return idx, info, team_of, tname
def nba_ids(L, idx):
    m = {}
    for x in L:
        if x['sport'] != 'nba': continue
        lastn = norm(x['_last']); ids = set()
        for (j, ln, fi), v in idx.items():
            if j == x['_jersey'] and fi == x['_init'].lower() and (ln == lastn or ln.endswith(lastn) or lastn.endswith(ln) or lastn in ln): ids |= v
        if len(ids) == 1: m[x['leg']] = next(iter(ids))
    return m
if phase == 'map':
    L = legs(); idx, info, team_of, tname = nba_index(); m = nba_ids(L, idx)
    nb = [x for x in L if x['sport'] == 'nba']
    print('nba legs', len(nb), 'mapped', sum(1 for x in nb if x['leg'] in m), 'distinct athletes', len(set(m.values())))
    json.dump(sorted(set(m.values())), open(B + '/nba_ids.json', 'w'))
    sys.exit()
if phase == 'fetch':
    ids = json.load(open(B + '/nba_ids.json')); n = 0
    for i in ids:
        p = f'{B}/nba_gl/{i}.json'
        if os.path.exists(p): continue
        try:
            req = urllib.request.Request(f'https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{i}/gamelog', headers={'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) lineup-backtest/1.0'})
            d = urllib.request.urlopen(req, timeout=40).read(); json.loads(d); open(p, 'wb').write(d); n += 1
        except Exception as e:
            print('fail', i, e)
        time.sleep(1.2)
    print('fetched', n, 'of', len(ids)); sys.exit()

# ================================================================= test phase
if phase == 'test':
    random.seed(7)
    L = legs()
    # ---------- NHL histories from local box (complete season)
    nhl_idx = collections.defaultdict(set); toi = collections.defaultdict(list); team_games = collections.defaultdict(dict)  # team -> date -> set(pid)
    for f in glob.glob(REPO + '/data/raw/nhl_box/*.json'):
        try: b = json.load(open(f))
        except Exception: continue
        gd = b.get('gameDate'); pb = b.get('playerByGameStats') or {}
        for side in ('awayTeam', 'homeTeam'):
            ab = b[side]['abbrev']; t = pb.get(side) or {}; present = set()
            for pos in ('forwards', 'defense'):
                for p in t.get(pos, []):
                    nm = p['name']['default']; last = norm(nm.split('.', 1)[-1] if '.' in nm else nm.split()[-1])
                    nhl_idx[(ab, str(p['sweaterNumber']), last)].add(p['playerId']); m = mmss(p.get('toi'))
                    if m is not None and m > 0: toi[p['playerId']].append((gd, m)); present.add(p['playerId'])
            team_games[ab][gd] = present
    # ---------- NBA histories from gamelogs
    idx, info, team_of, tname = nba_index(); idmap = nba_ids(L, idx)
    nba_series = {}   # id -> list of (et_date, minutes)
    for p in glob.glob(B + '/nba_gl/*.json'):
        i = os.path.basename(p)[:-5]; d = json.load(open(p)); ev = d.get('events', {}); rows = []
        for st in d.get('seasonTypes', []):
            for cat in st.get('categories', []):
                for x in cat.get('events', []):
                    gdate = (ev.get(x['eventId'], {}).get('gameDate') or '')
                    try: dt = datetime.fromisoformat(gdate.replace('Z', '+00:00')).astimezone(ET).strftime('%Y-%m-%d')
                    except Exception: continue
                    try: rows.append((dt, float(x['stats'][0])))
                    except Exception: pass
        nba_series[i] = sorted(set(rows))
    nba_team_dates = collections.defaultdict(set)   # ESPN team abbr -> game dates (from any player log)
    for i, rows in nba_series.items():
        for dt, _ in rows: nba_team_dates[team_of.get(i)].add(dt)
    def ld(x): return x['date']
    def trend(series, date, n_recent=5, min_base=5):
        prev = [m for d, m in series if d < date]
        if len(prev) < n_recent + min_base: return None
        r = sum(prev[-n_recent:]) / n_recent; base = sum(prev[:-n_recent]) / len(prev[:-n_recent])
        return base, r, 100 * (base - r) / base if base else None
    rows = []; nomap = 0
    for x in L:
        date = x['date']; ser = None; base_gate = None; tm_new_out = tm_ret = None
        if x['sport'] == 'nba':
            pid = idmap.get(x['leg'])
            if not pid or pid not in nba_series: nomap += 1; continue
            ser = nba_series[pid]; gate = 15.0
            tmab = team_of.get(pid)
            # teammates (any in our logs) newly out / returning, ex-post from logs
            tgames = sorted(d for d in nba_team_dates[tmab] if d < date)
            last5 = tgames[-5:]
            new_out = ret = 0
            for j, rws in nba_series.items():
                if team_of.get(j) != tmab or j == pid: continue
                dd = dict(rws); prev = [m for d, m in rws if d < date]
                if len(prev) < 8 or sum(prev) / len(prev) < 24: continue
                played_tonight = date in dd
                pl5 = sum(1 for d in last5 if d in dd)
                if (not played_tonight) and pl5 >= 3: new_out += 1
                if played_tonight and len(last5) >= 3 and pl5 <= 1: ret += 1
            tm_new_out, tm_ret = new_out, ret
        else:
            ids = nhl_idx.get((x['team'], x['_jersey'], norm(x['_last'])))
            if not ids or len(ids) != 1: nomap += 1; continue
            pid = next(iter(ids)); ser = sorted(toi[pid]); gate = 10.0
            tgames = sorted(d for d in team_games[x['team']] if d < date); last5 = tgames[-5:]
            new_out = ret = 0
            for q, rws in toi.items():
                pass
            # teammates: players whose team games show them; use team_games presence sets
            team_players = set().union(*[team_games[x['team']][d] for d in tgames]) if tgames else set()
            for q in team_players:
                if q == pid: continue
                prev = [m for d, m in toi[q] if d < date]
                if len(prev) < 8 or sum(prev) / len(prev) < 17: continue
                tonight = team_games[x['team']].get(date); 
                if tonight is None: continue
                pl5 = sum(1 for d in last5 if q in team_games[x['team']][d])
                if q not in tonight and pl5 >= 3: new_out += 1
                if q in tonight and len(last5) >= 3 and pl5 <= 1: ret += 1
            tm_new_out, tm_ret = new_out, ret
        tr = trend(ser, date)
        if tr is None or tr[0] < gate: continue
        rows.append(dict(sport=x['sport'], date=date, game=x['game'], family=x['family'], side=x['side'], cal=float(x['cal_p']), price=float(x['price']) if x['price'] else None, hit=int(x['hit']), base=tr[0], recent5=tr[1], drop=tr[2], tm_new_out=tm_new_out, tm_ret=tm_ret, leg=x['leg']))
    print('legs eligible', len(rows), 'unmapped/no history', nomap, collections.Counter((r['sport'], r['date']) for r in rows).most_common(0))
    json.dump(rows, open(B + '/rows.json', 'w'))
    def stat(rs):
        n = len(rs)
        if n == 0: return None
        hit = sum(r['hit'] for r in rs) / n; cal = sum(r['cal'] for r in rs) / n
        # game-clustered bootstrap of excess
        cl = collections.defaultdict(list)
        for r in rs: cl[r['game']].append(r['hit'] - r['cal'])
        keys = list(cl); ex = []
        for _ in range(400):
            tot = c = 0
            for _ in keys:
                v = cl[random.choice(keys)]; tot += sum(v); c += len(v)
            ex.append(tot / c)
        ex.sort()
        return dict(n=n, games=len(keys), hit=hit, cal=cal, excess=hit - cal, lo=ex[10], hi=ex[389])
    FIT = lambda r: r['date'] <= '2026-12-05'; TEST = lambda r: r['date'] >= '2026-12-06'
    out = []
    def line(name, sport, side, sel):
        for per, f in (('fit', FIT), ('test', TEST), ('all', lambda r: True)):
            fl = [r for r in rows if r['sport'] == sport and r['side'] == side and f(r) and sel(r)]
            s = stat(fl)
            out.append(dict(flag=name, sport=sport, side=side, period=per, **(s or dict(n=0, games=0, hit='', cal='', excess='', lo='', hi=''))))
    for sport in ('nba', 'nhl'):
        for side in ('yes', 'no'):
            line('all_legs', sport, side, lambda r: True)
            for X in (10, 15, 20, 25):
                line(f'drop>={X}%', sport, side, lambda r, X=X: r['drop'] is not None and r['drop'] >= X)
                line(f'drop<{X}%', sport, side, lambda r, X=X: r['drop'] is not None and r['drop'] < X)
            line('teammate_newly_out', sport, side, lambda r: r['tm_new_out'] >= 1)
            line('no_teammate_newly_out', sport, side, lambda r: r['tm_new_out'] == 0)
            line('teammate_returning', sport, side, lambda r: r['tm_ret'] >= 1)
            line('drop>=15%_and_no_new_out', sport, side, lambda r: r['drop'] >= 15 and r['tm_new_out'] == 0)
    with open(B + '/lineup_signal_tests.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=['flag', 'sport', 'side', 'period', 'n', 'games', 'hit', 'cal', 'excess', 'lo', 'hi']); w.writeheader()
        for o in out: w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in o.items()})
    for o in out:
        if o['period'] in ('fit', 'test') and (o['n'] or 0) >= 20 and o['flag'] in ('all_legs', 'drop>=15%', 'drop>=20%', 'teammate_newly_out', 'teammate_returning'):
            print(o['flag'], o['sport'], o['side'], o['period'], 'n', o['n'], 'g', o['games'], 'hit %.3f cal %.3f ex %+.3f [%+.3f,%+.3f]' % (o['hit'], o['cal'], o['excess'], o['lo'], o['hi']))
