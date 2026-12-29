"""LA-2 context signals: 12 pregame contextual dimensions for every settled Kalshi leg.
Prereg: PREREG_context_signals_2026-12-16.md (+ addendum). Research/paper only.
Read-only GETs: ESPN public site API, ESPN athlete game logs, api-web.nhle.com, Kalshi public markets.
Reads (read-only): legs_all.jsonl, data/real_kalshi_combos.jsonl, research/availability/snapshots,
research/context/<date>.json, research/context/ref_history/nhl_games_refs_asof.csv.
Writes: legs_context.jsonl, context_signals_oos.json (and cache/ files, gitignored).
Usage: python3 context_signals.py build   # features -> legs_context.jsonl
       python3 context_signals.py eval    # OOS test -> context_signals_oos.json
"""
import json, os, re, sys, time, hashlib, unicodedata, urllib.request, csv, glob
from datetime import date, datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch as F

ROOT = '/workspace/master-betting/'
LA = ROOT + 'research/loss_autopsy/'
CACHE = LA + 'cache/'
TODAY = date.today().isoformat()
UA = {'User-Agent': 'Mozilla/5.0 (loss-autopsy research; read-only)'}
PT = timezone(timedelta(hours=-8))

def _fn(url, tag=''):
    return CACHE + ('cs_' if tag else '') + hashlib.sha1((url + tag).encode()).hexdigest()[:20] + '.json'

def _raw(url, tries=4):
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
                return json.loads(r.read().decode())
        except Exception as e:
            last = e; time.sleep(1.5 * (i + 1))
    print('FETCH FAIL', url, last, flush=True)
    return None

def cget(url, final=None, tag=''):
    """Read shared/tagged cache; fetch otherwise; write cache only when final(d) is True
    (so in-progress games are never cached for the morning autopsy)."""
    fn = _fn(url, tag)
    if os.path.exists(fn):
        try:
            return json.load(open(fn))
        except Exception:
            pass
    d = _raw(url)
    if d is not None and (final is None or final(d)):
        json.dump(d, open(fn, 'w'))
    return d

def pmap(fn, items, w=6):
    with ThreadPoolExecutor(w) as ex:
        return list(ex.map(fn, items))

def drange(a, b):
    d = date.fromisoformat(a); e = date.fromisoformat(b)
    while d <= e:
        yield d.isoformat(); d += timedelta(days=1)

def ymd(d): return d.replace('-', '')
def dminus(d, k): return (date.fromisoformat(d) - timedelta(days=k)).isoformat()

def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z ]', ' ', s)
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', ' ', s)
    return ' '.join(s.split())

def mmss(t):
    try:
        m, s = t.split(':'); return int(m) + int(s) / 60
    except Exception:
        return None

def fnum(x):
    try: return float(x)
    except Exception: return None

def ma(x):  # "40-88" -> (40, 88)
    try:
        a, b = x.split('-'); return float(a), float(b)
    except Exception:
        return None, None

K2E = {'GSW': 'GS', 'NYK': 'NY', 'SAS': 'SA', 'NOP': 'NO', 'UTA': 'UTAH', 'WAS': 'WSH', 'PHO': 'PHX'}
N2E = {'LAK': 'LA', 'SJS': 'SJ', 'NJD': 'NJ', 'TBL': 'TB', 'UTA': 'UTAH'}
STATMAP = {'KXNBAPTS': 'pts', 'KXNBAREB': 'reb', 'KXNBAAST': 'ast', 'KXNBA3PT': 'threes', 'KXNBASTL': 'stl',
           'KXNBABLK': 'blk', 'KXNHLPTS': 'pts', 'KXNHLGOAL': 'goals', 'KXNHLAST': 'ast'}
TOTALS = {'KXNBATOTAL', 'KXNHLTOTAL', 'KXNCAAMBTOTAL'}

# ------------------------------------------------------------------ legs
def kalshi_market(t):
    url = f'https://api.elections.kalshi.com/trade-api/v2/markets/{t}'
    return cget(url, final=lambda d: (d.get('market') or {}).get('result') in ('yes', 'no'), tag='kalshi')

def load_legs():
    legs = []
    for l in open(LA + 'legs_all.jsonl'):
        r = json.loads(l)
        if r.get('result') not in ('hit', 'miss'):
            continue
        legs.append(r)
    rows = [json.loads(l) for l in open(ROOT + 'data/real_kalshi_combos.jsonl') if l.strip()]
    have = {r['slate_date'] for r in legs}
    settled = {r['ticker']: r for r in rows if r.get('event') == 'settlement' and r.get('slate_date') and r['slate_date'] not in have}
    placed = {}
    for r in rows:
        if r.get('legs') and r.get('ticker') in settled and r['ticker'] not in placed and not r.get('topup_of'):
            placed[r['ticker']] = r
    new_legs = []
    for ct, p in placed.items():
        s = settled[ct]
        for lg in p['legs']:
            new_legs.append(dict(tag=s['tag'], combo=ct, date=s['slate_date'], slate_date=s['slate_date'],
                placed=p.get('ts_pt'), ticket_won=bool(s.get('won')), sport=lg.get('sport'), ticker=lg['ticker'],
                side=lg['side'], market=lg['market'], player=lg.get('player'), team_k=lg.get('team'),
                ask=lg.get('side_ask'), model_p=lg.get('model_p'), cal_use=lg.get('p_cal'),
                stat=STATMAP.get(lg['market']), thr=fnum(lg['ticker'].rsplit('-', 1)[-1]), new=True))
    res = dict(zip({l['ticker'] for l in new_legs}, pmap(lambda t: kalshi_market(t), list({l['ticker'] for l in new_legs}))))
    out_new = []
    for l in new_legs:
        m = (res.get(l['ticker']) or {}).get('market') or {}
        if m.get('result') in ('yes', 'no'):
            l['result'] = 'hit' if m['result'] == l['side'] else 'miss'
            l['kalshi_value'] = m.get('expiration_value')
            out_new.append(l)
    n_tickets = {l['combo'] for l in out_new}
    print(f'new settled-ticket legs: {len(new_legs)} slots, {len(out_new)} with final Kalshi result, tickets {len(n_tickets)}', flush=True)
    return legs + out_new, new_legs

# ------------------------------------------------------------------ NBA season
def nba_final(d):
    try:
        return d['header']['competitions'][0]['status']['type']['completed']
    except Exception:
        return False

def build_nba(last):
    sbs = pmap(lambda d: (d, cget(f'{F.ESPN}basketball/nba/scoreboard?dates={ymd(d)}',
                         final=(lambda x: all(e['status']['type']['completed'] for e in x.get('events', []))) if d < TODAY else (lambda x: False))),
               list(drange('2026-10-20', last)))
    evs = []
    for d, sb in sbs:
        for e in (sb or {}).get('events', []):
            evs.append((d, e['id'], e['status']['type']['completed'] or d >= TODAY))
    summ = dict(zip([e[1] for e in evs], pmap(lambda e: cget(f'{F.ESPN}basketball/nba/summary?event={e[1]}', final=nba_final), evs)))
    games = {}   # eid -> {date, home, away, teams{abbr:{...}}, pick, players}
    plog = {}    # athlete id -> list of game dicts
    for d, eid, _ in evs:
        s = summ.get(eid)
        if not s:
            continue
        comp = s['header']['competitions'][0]
        ha = {c['team']['abbreviation']: c['homeAway'] for c in comp['competitors']}
        score = {c['team']['abbreviation']: fnum(c.get('score')) for c in comp['competitors']}
        g = dict(date=d, eid=eid, completed=comp['status']['type']['completed'], ha=ha, teams={}, pick=None, tip=comp.get('date'))
        pc = s.get('pickcenter') or []
        if pc:
            p0 = pc[0]
            g['pick'] = dict(spread=fnum(p0.get('spread')), total=fnum(p0.get('overUnder')), details=p0.get('details'),
                             ml_home=fnum((p0.get('homeTeamOdds') or {}).get('moneyLine')), ml_away=fnum((p0.get('awayTeamOdds') or {}).get('moneyLine')))
        if g['completed']:
            for t in s['boxscore'].get('teams', []):
                ab = t['team']['abbreviation']; st = {x['name']: x.get('displayValue') for x in t.get('statistics', [])}
                fgm, fga = ma(st.get('fieldGoalsMade-fieldGoalsAttempted')); tpm, tpa = ma(st.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted'))
                ftm, fta = ma(st.get('freeThrowsMade-freeThrowsAttempted'))
                tov = fnum(st.get('totalTurnovers') or st.get('turnovers')); oreb = fnum(st.get('offensiveRebounds'))
                rec = dict(pts=score.get(ab), reb=fnum(st.get('totalRebounds')), ast=fnum(st.get('assists')), tpm=tpm, tpa=tpa,
                           fga=fga, fta=fta, tov=tov, oreb=oreb)
                try: rec['poss'] = fga - oreb + tov + 0.44 * fta
                except Exception: rec['poss'] = None
                g['teams'][ab] = rec
            for tp in s['boxscore'].get('players', []):
                ab = tp['team']['abbreviation']; opp = [x for x in ha if x != ab]; opp = opp[0] if opp else None
                for blk in tp.get('statistics', []):
                    keys = blk.get('keys') or []
                    for a in blk.get('athletes', []):
                        aid = str(a['athlete']['id']); sv = a.get('stats') or []
                        rec = dict(date=d, eid=eid, team=ab, opp=opp, home=ha.get(ab) == 'home', starter=bool(a.get('starter')),
                                   name=a['athlete'].get('displayName'), min=0.0)
                        if sv and len(sv) == len(keys):
                            kv = dict(zip(keys, sv))
                            rec['min'] = fnum(kv.get('minutes')) or 0.0
                            rec['pts'] = fnum(kv.get('points')); rec['reb'] = fnum(kv.get('rebounds')); rec['ast'] = fnum(kv.get('assists'))
                            rec['stl'] = fnum(kv.get('steals')); rec['blk'] = fnum(kv.get('blocks'))
                            m3, a3 = ma(kv.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted')); rec['threes'] = m3; rec['tpa'] = a3
                            _, rec['fga'] = ma(kv.get('fieldGoalsMade-fieldGoalsAttempted'))
                        plog.setdefault(aid, []).append(rec)
        games[eid] = g
    for v in plog.values():
        v.sort(key=lambda r: r['date'])
    return games, plog

def nba_prev_season(aid):
    g = cget(f'https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{aid}/gamelog?season=2026')
    out = []
    if not g:
        return out
    names = g.get('names') or []
    for st in g.get('seasonTypes', []):
        if 'Regular Season' not in (st.get('displayName') or ''):
            continue
        for cat in st.get('categories', []):
            for e in cat.get('events', []):
                meta = (g.get('events') or {}).get(e['eventId']) or {}
                kv = dict(zip(names, e.get('stats') or []))
                m3, _ = ma(kv.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted'))
                out.append(dict(date=(meta.get('gameDate') or '')[:10], opp=(meta.get('opponent') or {}).get('abbreviation'),
                                pts=fnum(kv.get('points')), reb=fnum(kv.get('totalRebounds')), ast=fnum(kv.get('assists')),
                                stl=fnum(kv.get('steals')), blk=fnum(kv.get('blocks')), threes=m3, min=fnum(kv.get('minutes'))))
    return out

# ------------------------------------------------------------------ NHL season
def nhl_final(d):
    gs = d.get('games', [])
    return bool(gs) and all(g.get('gameState') in ('OFF', 'FINAL') for g in gs)

def build_nhl(last):
    scs = pmap(lambda d: (d, cget(f'https://api-web.nhle.com/v1/score/{d}', final=nhl_final if d < TODAY else (lambda x: False))),
               list(drange('2026-10-01', last)))
    games = {}
    for d, sc in scs:
        for g in (sc or {}).get('games', []):
            if g.get('gameType') != 2:
                continue
            a, h = g['awayTeam'], g['homeTeam']
            games[str(g['id'])] = dict(date=d, gid=str(g['id']), away=a['abbrev'], home=h['abbrev'],
                                       final=g.get('gameState') in ('OFF', 'FINAL'),
                                       teams={a['abbrev']: dict(gf=a.get('score'), sog=a.get('sog')), h['abbrev']: dict(gf=h.get('score'), sog=h.get('sog'))})
    return games

def nhl_log(pid, season):
    url = f'https://api-web.nhle.com/v1/player/{pid}/game-log/{season}/2'
    if season == '20262027':
        d = cget(url, tag='asof' + TODAY)  # fresh per run day (shared cache may be stale)
    else:
        d = cget(url)
    out = []
    for r in (d or {}).get('gameLog', []):
        out.append(dict(date=r['gameDate'], opp=r.get('opponentAbbrev'), home=r.get('homeRoadFlag') == 'H', pts=r.get('points'),
                        goals=r.get('goals'), ast=r.get('assists'), sog=r.get('shots'), min=mmss(r.get('toi') or ''),
                        ppp=r.get('powerPlayPoints'), team=r.get('teamAbbrev')))
    out.sort(key=lambda r: r['date'])
    return out

def nhl_box(gid):
    d = F.nhl_box(gid) if False else None
    loc = ROOT + f'data/raw/nhl_box/{gid}.json'
    if os.path.exists(loc):
        try:
            d = json.load(open(loc))
        except Exception:
            d = None
    if not d or d.get('gameState') not in ('OFF', 'FINAL'):
        d = cget(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore', final=lambda x: x.get('gameState') in ('OFF', 'FINAL'))
    return d

# ------------------------------------------------------------------ CBB
def build_cbb(last):
    sbs = pmap(lambda d: (d, cget(f'{F.ESPN}basketball/mens-college-basketball/scoreboard?dates={ymd(d)}&groups=50&limit=400',
                         final=(lambda x: all(e['status']['type']['completed'] for e in x.get('events', []))) if d < TODAY else (lambda x: False))),
               list(drange('2026-11-02', last)))
    sched = {}  # team id -> sorted dates
    ev = {}
    for d, sb in sbs:
        for e in (sb or {}).get('events', []):
            c = e['competitions'][0]
            ids = [x['team']['id'] for x in c['competitors']]
            ev[e['id']] = dict(date=d, teams=ids)
            for t in ids:
                sched.setdefault(t, set()).add(d)
    return ev, {k: sorted(v) for k, v in sched.items()}

def espn_pick(sport_path, eid):
    s = cget(f'{F.ESPN}{sport_path}/summary?event={eid}', final=nba_final)
    pc = (s or {}).get('pickcenter') or []
    if not pc:
        return None
    p0 = pc[0]
    return dict(spread=fnum(p0.get('spread')), total=fnum(p0.get('overUnder')), details=p0.get('details'),
                ml_home=fnum((p0.get('homeTeamOdds') or {}).get('moneyLine')), ml_away=fnum((p0.get('awayTeamOdds') or {}).get('moneyLine')))

def ml_prob(ml):
    if ml is None: return None
    return 100 / (ml + 100) if ml > 0 else -ml / (-ml + 100)

def ml_gap(p):
    if not p: return None
    a, b = ml_prob(p.get('ml_home')), ml_prob(p.get('ml_away'))
    if a is None or b is None: return None
    s = a + b
    return abs(a / s - b / s)

# ------------------------------------------------------------------ helpers
def mean(x):
    x = [v for v in x if v is not None]
    return sum(x) / len(x) if x else None

def pct(x, q):
    import numpy as np
    return float(np.percentile(np.array(x, dtype=float), q))

def schedule_feats(dates_sorted, d):
    prior = [x for x in dates_sorted if x < d]
    if not prior:
        return dict(rest=None, b2b=None, three_in_four=None)
    last = prior[-1]
    rest = (date.fromisoformat(d) - date.fromisoformat(last)).days - 1
    n3 = sum(1 for x in prior if x >= dminus(d, 3))
    return dict(rest=rest, b2b=rest == 0, three_in_four=n3 >= 2)

def snap_before(d, prefix, placed):
    folder = ROOT + f'research/availability/snapshots/{d}/'
    if not os.path.isdir(folder):
        return None, None
    try:
        hhmm = datetime.fromisoformat(placed).astimezone(PT).strftime('%H%M') if placed else '2359'
    except Exception:
        hhmm = '2359'
    cands = sorted(f for f in os.listdir(folder) if f.startswith(prefix + '_inj_') and f.endswith('PT.json') and f[-11:-7] < hhmm)
    if not cands:
        return None, None
    try:
        return json.load(open(folder + cands[-1])), cands[-1]
    except Exception:
        return None, None

def out_list(snap, sport):
    outs = []
    for t in (snap or {}).get('injuries', []):
        for i in t.get('injuries', []):
            ok = ('out', 'injured reserve') if sport == 'nhl' else ('out',)
            if (i.get('status') or '').lower() not in ok:
                continue
            a = i.get('athlete') or {}
            href = ' '.join(l.get('href', '') for l in a.get('links', []))
            m = re.search(r'/id/(\d+)', href)
            outs.append(dict(team=t.get('displayName'), aid=m.group(1) if m else None, name=a.get('displayName')))
    return outs


QSET = ('day-to-day', 'questionable', 'doubtful')
POSG = {'reb': {'F', 'PF', 'SF', 'C'}, 'blk': {'F', 'PF', 'SF', 'C'}, 'threes': {'G', 'PG', 'SG', 'SF'}, 'ast': {'G', 'PG', 'SG', 'SF'}, 'stl': {'G', 'PG', 'SG', 'SF'}, 'pts': None}
_SNAPS = {}
def day_snaps(d):
    """[(HHMM, {aid: {status, pos, name}})] for NBA snapshots of the slate date (ESPN feed, timestamped)."""
    if d in _SNAPS: return _SNAPS[d]
    folder = ROOT + f'research/availability/snapshots/{d}/'
    out = []
    if os.path.isdir(folder):
        for fn in sorted(f for f in os.listdir(folder) if f.startswith('nba_inj_') and f.endswith('PT.json')):
            try: s = json.load(open(folder + fn))
            except Exception: continue
            m = {}
            for t in s.get('injuries', []):
                for i in t.get('injuries', []):
                    a = i.get('athlete') or {}
                    href = ' '.join(l.get('href', '') for l in a.get('links', []))
                    mm = re.search(r'/id/(\d+)', href)
                    if mm: m[mm.group(1)] = dict(status=(i.get('status') or '').lower(), pos=(a.get('position') or {}).get('abbreviation'), name=a.get('displayName'))
            out.append((fn[-11:-7], m))
    _SNAPS[d] = out
    return out

def hhmm_pt(iso):
    try: return datetime.fromisoformat(iso.replace('Z', '+00:00')).astimezone(PT).strftime('%H%M')
    except Exception: return None

def transitions(snaps, cutoff, rot, grp, kind):
    before = [x for x in snaps if cutoff and x[0] < cutoff]
    if len(before) < 2: return None
    last = before[-1][1]; earlier = before[:-1]; hits = []
    for aid, nm in rot:
        pos = None
        for _, e in before:
            if aid in e and e[aid].get('pos'): pos = e[aid]['pos']
        if grp is not None and pos not in grp: continue
        wasq = any(e.get(aid, {}).get('status') in QSET for _, e in earlier)
        now = last.get(aid, {}).get('status')
        if not wasq: continue
        if kind == 'out' and now == 'out': hits.append(nm)
        if kind == 'clear' and (now is None or (now not in QSET and now != 'out')): hits.append(nm)
    return hits

# ------------------------------------------------------------------ build
def build():
    legs, new_legs = load_legs()
    last = max(l['date'] for l in legs)
    print('legs', len(legs), 'last date', last, flush=True)
    t0 = time.time()
    nba_games, nba_plog = build_nba(last); print('nba games', len(nba_games), 'players', len(nba_plog), round(time.time() - t0), flush=True)
    nhl_games = build_nhl(last); print('nhl games', len(nhl_games), round(time.time() - t0), flush=True)
    cbb_ev, cbb_sched = build_cbb(last); print('cbb events', len(cbb_ev), round(time.time() - t0), flush=True)

    # NBA team tables
    nba_team = {}
    for g in nba_games.values():
        if not g['completed'] or len(g['teams']) != 2: continue
        a, b = list(g['teams'])
        for t, o in ((a, b), (b, a)):
            T, O = g['teams'][t], g['teams'][o]
            pace = mean([T.get('poss'), O.get('poss')])
            nba_team.setdefault(t, []).append(dict(date=g['date'], opp=o, pace=pace, allowed=O, own=T, eid=g['eid']))
    nba_sched = {t: sorted(r['date'] for r in v) for t, v in nba_team.items()}
    nba_all = [r for v in nba_team.values() for r in v]
    # NHL team tables
    nhl_team = {}
    for g in nhl_games.values():
        if not g['final']: continue
        a, h = g['away'], g['home']
        for t, o in ((a, h), (h, a)):
            nhl_team.setdefault(t, []).append(dict(date=g['date'], opp=o, sa=g['teams'][o]['sog'], ga=g['teams'][o]['gf'], gid=g['gid']))
    nhl_sched = {t: sorted(r['date'] for r in v) for t, v in nhl_team.items()}
    nhl_all = [r for v in nhl_team.values() for r in v]

    # Dec-16-style new legs: map to ESPN event + athlete id
    name_idx = {}
    for aid, v in nba_plog.items():
        for r in v:
            name_idx[(norm(r['name']), r['date'])] = (aid, r['eid'], r['team'])
    for l in legs:
        if l.get('new') and l.get('sport') == 'nba':
            hit = name_idx.get((norm(l['player']), l['date']))
            if hit:
                l['player_id'], l['event_id'], l['player_team'] = hit
            else:
                # player had no box line yet: map by team code via scoreboard event
                tk = K2E.get(l.get('team_k'), l.get('team_k'))
                for g in nba_games.values():
                    if g['date'] == l['date'] and tk in g['ha']:
                        l['event_id'] = g['eid']; l['player_team'] = tk
                ids = [aid for aid, v in nba_plog.items() if v and norm(v[-1]['name']) == norm(l['player'])]
                l['player_id'] = ids[0] if ids else None

    # NBA prior-season logs for vs-opp
    nba_pids = sorted({str(l['player_id']) for l in legs if l.get('sport') == 'nba' and l.get('stat') and l.get('player_id')})
    nba_prev = dict(zip(nba_pids, pmap(nba_prev_season, nba_pids)))
    nhl_pids = sorted({l['player_id'] for l in legs if l.get('sport') == 'nhl' and l.get('stat') and l.get('player_id')})
    nhl_cur = dict(zip(nhl_pids, pmap(lambda p: nhl_log(p, '20262027'), nhl_pids)))
    nhl_prev = dict(zip(nhl_pids, pmap(lambda p: nhl_log(p, '20252026'), nhl_pids)))
    print('player logs done', round(time.time() - t0), flush=True)

    # NHL teammate TOI from box scores of team's last 5 games (only dates with nhl snapshots)
    nhl_snap_dates = {l['date'] for l in legs if l.get('sport') == 'nhl' and os.path.isdir(ROOT + f"research/availability/snapshots/{l['date']}")}
    need_gids = set()
    for l in legs:
        if l.get('sport') == 'nhl' and l['date'] in nhl_snap_dates and l.get('player_team'):
            for r in [x for x in nhl_team.get(l['player_team'], []) if x['date'] < l['date']][-5:]:
                need_gids.add(r['gid'])
    nhl_boxes = dict(zip(sorted(need_gids), pmap(nhl_box, sorted(need_gids))))
    # NHL ESPN events for pickcenter
    nhl_espn = {}
    for d in sorted({l['date'] for l in legs if l.get('sport') == 'nhl'}):
        sb = cget(f'{F.ESPN}hockey/nhl/scoreboard?dates={ymd(d)}', final=(lambda x: all(e['status']['type']['completed'] for e in x.get('events', []))) if d < TODAY else (lambda x: False))
        for e in (sb or {}).get('events', []):
            ab = sorted(c['team']['abbreviation'] for c in e['competitions'][0]['competitors'])
            nhl_espn[(d, tuple(ab))] = e['id']
    picks = {}
    def nhl_pick_for(d, a, h):
        key = (d, tuple(sorted([N2E.get(a, a), N2E.get(h, h)])))
        eid = nhl_espn.get(key)
        if not eid: return None
        if eid not in picks:
            picks[eid] = espn_pick('hockey/nhl', eid)
        return picks[eid]
    cbb_picks = {}
    # refs
    nhl_refs = {}
    try:
        for r in csv.DictReader(open(ROOT + 'research/context/ref_history/nhl_games_refs_asof.csv')):
            nhl_refs[r['gid']] = fnum(r.get('crew_pp_opp'))
    except Exception as e:
        print('nhl refs read fail', e)
    ctx = {}
    for f in glob.glob(ROOT + 'research/context/2026-12-*.json'):
        try:
            d = json.load(open(f))
            for k, g in d.get('games', {}).items():
                if g.get('league') == 'NBA':
                    ci = ((g.get('officials') or {}).get('crew_index_asof_through_2025_26') or {})
                    ctx[str(g.get('espn_event_id'))] = ci.get('fta_z')
        except Exception:
            pass

    out = []
    for l in legs:
        sp, mk, side, d = l.get('sport'), l.get('market'), l.get('side'), l['date']
        yes = side == 'yes'
        stat, thr = l.get('stat'), l.get('thr')
        is_prop = sp in ('nba', 'nhl') and bool(stat) and mk in STATMAP
        is_total = mk in TOTALS
        F_ = {}; X = {}  # flags, raw features
        team = l.get('player_team'); opp = None; home = None; ev = None; pick = None
        if sp == 'nba' and l.get('event_id'):
            ev = nba_games.get(str(l['event_id']))
            if ev:
                pick = ev.get('pick')
                if team and team in ev['ha']:
                    opp = [x for x in ev['ha'] if x != team][0]; home = ev['ha'][team] == 'home'
        elif sp == 'nhl' and l.get('event_id'):
            ev = nhl_games.get(str(l['event_id']))
            if ev:
                pick = nhl_pick_for(d, ev['away'], ev['home'])
                if team in (ev['away'], ev['home']):
                    opp = ev['home'] if team == ev['away'] else ev['away']; home = team == ev['home']
        elif sp == 'cbb' and l.get('event_id'):
            eid = str(l['event_id'])
            if is_total:
                if eid not in cbb_picks:
                    cbb_picks[eid] = espn_pick('basketball/mens-college-basketball', eid)
                pick = cbb_picks[eid]
        X.update(opp=opp, home=home, spread=(pick or {}).get('spread'), game_total=(pick or {}).get('total'), ml_gap=ml_gap(pick))

        # player prior games
        P = []; prev = []
        if is_prop and l.get('player_id'):
            pid = l['player_id']
            if sp == 'nba':
                P = [r for r in nba_plog.get(str(pid), []) if r['date'] < d and (r.get('min') or 0) > 0]
                prev = nba_prev.get(str(pid), [])
            else:
                P = [r for r in nhl_cur.get(pid, []) if r['date'] < d]
                prev = nhl_prev.get(pid, [])
        sk = stat if sp == 'nba' else {'pts': 'pts', 'goals': 'goals', 'ast': 'ast'}.get(stat)
        vals = [r.get(sk) for r in P if r.get(sk) is not None]
        nP = len(vals); X['n_prior'] = nP
        base = mean(vals) if nP >= 8 else None
        X['base'] = base

        # 1 matchup (pace / shots against)
        f = None
        if is_prop and opp:
            if sp == 'nba':
                op = [r['pace'] for r in nba_team.get(opp, []) if r['date'] < d and r['pace']]
                lg = [r['pace'] for r in nba_all if r['date'] < d and r['pace']]
            else:
                op = [r['sa'] for r in nhl_team.get(opp, []) if r['date'] < d and r['sa'] is not None]
                lg = [r['sa'] for r in nhl_all if r['date'] < d and r['sa'] is not None]
            if len(op) >= 5 and lg:
                ratio = mean(op) / mean(lg); X['opp_pace_ratio'] = round(ratio, 4)
                f = (ratio <= 0.97) if yes else (ratio >= 1.03)
        F_['f1_matchup'] = f
        # 9 funnel (stat-specific allowance)
        f = None
        if is_prop and opp:
            if sp == 'nba':
                key = {'pts': ('allowed', 'pts'), 'reb': ('allowed', 'reb'), 'ast': ('allowed', 'ast'), 'threes': ('allowed', 'tpm'),
                       'stl': ('own', 'tov'), 'blk': ('own', 'fga')}.get(stat)
                if key:
                    op = [r[key[0]].get(key[1]) for r in nba_team.get(opp, []) if r['date'] < d]
                    lg = [r[key[0]].get(key[1]) for r in nba_all if r['date'] < d]
                    op = [v for v in op if v is not None]; lg = [v for v in lg if v is not None]
                else:
                    op, lg = [], []
            else:
                op = [r['ga'] for r in nhl_team.get(opp, []) if r['date'] < d and r['ga'] is not None]
                lg = [r['ga'] for r in nhl_all if r['date'] < d and r['ga'] is not None]
            if len(op) >= 5 and lg and mean(lg):
                ratio = mean(op) / mean(lg); X['opp_allow_ratio'] = round(ratio, 4)
                f = (ratio <= 0.95) if yes else (ratio >= 1.05)
        F_['f9_funnel'] = f
        # 2 B2B / rest
        f = None
        sched = nba_sched if sp == 'nba' else nhl_sched if sp == 'nhl' else None
        if is_prop and sched is not None and team and opp:
            st_t = schedule_feats(sched.get(team, []), d); st_o = schedule_feats(sched.get(opp, []), d)
            X.update(team_rest=st_t['rest'], team_b2b=st_t['b2b'], opp_rest=st_o['rest'], opp_b2b=st_o['b2b'], team_3in4=st_t['three_in_four'])
            if st_t['b2b'] is not None and st_o['b2b'] is not None:
                f = st_t['b2b'] if yes else st_o['b2b']
        elif is_total and ev is not None or (is_total and sp == 'cbb'):
            if sp == 'cbb':
                e = cbb_ev.get(str(l.get('event_id')))
                sts = [schedule_feats(cbb_sched.get(t, []), d) for t in (e['teams'] if e else [])]
            elif sp == 'nba' and ev:
                sts = [schedule_feats(nba_sched.get(t, []), d) for t in ev['ha']]
            elif sp == 'nhl' and ev:
                sts = [schedule_feats(nhl_sched.get(t, []), d) for t in (ev['away'], ev['home'])]
            else:
                sts = []
            if len(sts) == 2 and all(s['b2b'] is not None for s in sts):
                anyb = any(s['b2b'] for s in sts); X['any_b2b'] = anyb
                f = anyb if yes else None
        F_['f2_rest'] = f
        # 3 usage / volume
        f = None
        if is_prop and base is not None:
            vk = ('tpa' if stat == 'threes' else 'fga') if sp == 'nba' else 'sog'
            vv = [r.get(vk) for r in P if r.get(vk) is not None]
            if len(vv) >= 8 and mean(vv):
                vr = mean(vv[-5:]) / mean(vv); X['vol_ratio_l5'] = round(vr, 3)
                f = (vr <= 0.80) if yes else (vr >= 1.20)
        F_['f3_usage'] = f
        # 4 hot streak
        f = None
        if is_prop and nP >= 5 and thr is not None:
            c5 = sum(1 for v in vals[-5:] if v >= thr); X['clear5'] = c5
            if base: X['l3_ratio'] = round(mean(vals[-3:]) / base, 3) if base else None
            f = (c5 <= 2) if yes else (c5 >= 3)
        F_['f4_hot'] = f
        # 6 tail
        f = None
        if is_prop and nP >= 8 and thr is not None:
            p80, p20 = pct(vals, 80), pct(vals, 20); X['p80'] = p80; X['p20'] = p20
            f = (p20 < thr) if yes else (p80 >= thr)
        F_['f6_tail'] = f
        # 8 role / minutes
        f = None
        if is_prop and nP >= 8:
            mins = [r.get('min') for r in P if r.get('min') is not None]
            if len(mins) >= 8:
                bm = mean(mins); l3 = mean(mins[-3:]); X['min_l3_minus_base'] = round(l3 - bm, 2)
                k = 3.0 if sp == 'nba' else 2.0
                surge = l3 >= bm + k
                if sp == 'nba':
                    stv = [bool(r.get('starter')) for r in P]
                    early = stv[:-3]
                    if len(early) >= 5 and sum(stv[-3:]) >= 2 and sum(early) / len(early) < 0.5:
                        surge = True; X['new_starter'] = True
                f = (l3 <= bm - k) if yes else surge
        F_['f8_role'] = f
        # 10 home/away split
        f = None
        if is_prop and base and home is not None:
            sv = [r.get(sk) for r in P if r.get('home') == home and r.get(sk) is not None]
            if len(sv) >= 3:
                sr = mean(sv) / base; X['split_ratio'] = round(sr, 3)
                f = (sr <= 0.90) if yes else (sr >= 1.10)
            X['altitude'] = (not home and opp in ('DEN', 'UTAH', 'UTA')) or (home and team in ('DEN', 'UTAH', 'UTA'))
        F_['f10_homeaway'] = f
        # 12 player vs opponent
        f = None
        if is_prop and opp and thr is not None:
            oppn = {opp, N2E.get(opp, opp)}
            vs = [r.get(sk) for r in (P + [r for r in prev if r.get('date', '') < d]) if r.get('opp') in oppn and r.get(sk) is not None]
            X['vs_n'] = len(vs)
            if len(vs) >= 2:
                vr = sum(1 for v in vs if v >= thr) / len(vs); X['vs_reach'] = round(vr, 3)
                f = (vr < 0.50) if yes else (vr >= 0.50)
        F_['f12_vs_opp'] = f
        # 7 game environment
        f = None
        if is_prop and pick:
            if sp == 'nba' and pick.get('spread') is not None:
                s_ = abs(pick['spread']); f = (s_ >= 10.0) if yes else (s_ <= 3.0)
            elif sp == 'nhl':
                gp = ml_gap(pick)
                if gp is not None:
                    f = (gp >= 0.40) if yes else (gp <= 0.10)
        elif is_total and pick:
            if sp in ('nba', 'cbb') and pick.get('spread') is not None:
                s_ = abs(pick['spread']); f = (s_ >= 12.0) if yes else (s_ <= 3.0)
            elif sp == 'nhl':
                gp = ml_gap(pick)
                if gp is not None and not yes:
                    f = gp <= 0.10
        F_['f7_env'] = f
        # 5 teammate out (pregame snapshot only)
        f = None
        if is_prop and team and not yes:
            snap, sname = snap_before(d, sp, l.get('placed'))
            if snap:
                outs = out_list(snap, sp)
                X['inj_snapshot'] = sname
                hu = []
                if sp == 'nba':
                    tg = [r for r in nba_team.get(team, []) if r['date'] < d][-5:]
                    eids = {r['eid'] for r in tg}
                    agg = {}
                    for aid, v in nba_plog.items():
                        if str(aid) == str(l.get('player_id')): continue
                        ms = [r['min'] for r in v if r['eid'] in eids and r['team'] == team]
                        if ms: agg[aid] = (sum(ms) / max(len(eids), 1), v[-1]['name'])
                    hu = [(aid, nm) for aid, (m, nm) in agg.items() if m >= 28]
                    outset = {o['aid'] for o in outs if o['aid']}
                    hit = [nm for aid, nm in hu if aid in outset]
                else:
                    tg = [r for r in nhl_team.get(team, []) if r['date'] < d][-5:]
                    agg = {}
                    for r in tg:
                        b = nhl_boxes.get(r['gid']) or {}
                        pg = b.get('playerByGameStats') or {}
                        for side_k in ('awayTeam', 'homeTeam'):
                            if (b.get(side_k) or {}).get('abbrev') != team: continue
                            for grp in ('forwards', 'defense'):
                                for p in (pg.get(side_k) or {}).get(grp, []):
                                    nm = (p.get('name') or {}).get('default', '')
                                    agg.setdefault(p.get('playerId'), [nm, 0.0])[1] += (mmss(p.get('toi') or '') or 0)
                    hu = [(pid, v[0]) for pid, v in agg.items() if tg and v[1] / len(tg) >= 18 and pid != l.get('player_id')]
                    def key(n):
                        n = norm(n).split(); return (n[0][0], n[-1]) if n else None
                    outk = {key(o['name']) for o in outs if o['name']}
                    hit = [nm for pid, nm in hu if key(nm) in outk]
                X['teammates_out'] = hit; X['n_high_usage_teammates'] = len(hu)
                f = bool(hit) if hu else False
        F_['f5_teammate_out'] = f
        # 13 opponent position-specific late out (NO) / 14 teammate cleared off Q (YES) -- NBA only
        f13 = f14 = None
        if is_prop and sp == 'nba' and team and opp and ev:
            snaps = day_snaps(d)
            if snaps:
                def rot(tm, excl=None):
                    tg = [r for r in nba_team.get(tm, []) if r['date'] < d][-5:]
                    eids = {r['eid'] for r in tg}; res = []
                    for aid, v in nba_plog.items():
                        if excl is not None and str(aid) == str(excl): continue
                        ms = [r['min'] for r in v if r['eid'] in eids and r['team'] == tm]
                        if ms and sum(ms) / max(len(eids), 1) >= 20: res.append((str(aid), v[-1]['name']))
                    return res
                grp = POSG.get(stat)
                cut_p = hhmm_pt(l.get('placed') or ''); cut_t = hhmm_pt(ev.get('tip') or '')
                ro, rt = rot(opp), rot(team, l.get('player_id'))
                X['opp_late_out_by_tip'] = transitions(snaps, cut_t, ro, grp, 'out')
                X['teammate_cleared_by_tip'] = transitions(snaps, cut_t, rt, grp, 'clear')
                if not yes:
                    h = transitions(snaps, cut_p, ro, grp, 'out')
                    if h is not None: f13 = bool(h); X['opp_late_out'] = h
                else:
                    h = transitions(snaps, cut_p, rt, grp, 'clear')
                    if h is not None: f14 = bool(h); X['teammate_cleared'] = h
        F_['f13_opp_late_out'] = f13; F_['f14_teammate_cleared'] = f14
        # 11 refs
        f = None
        if is_prop:
            if sp == 'nba' and stat in ('pts', 'threes') and l.get('event_id'):
                z = ctx.get(str(l['event_id']))
                if z is not None:
                    X['crew_fta_z'] = z; f = (z <= -0.5) if yes else (z >= 0.5)
            elif sp == 'nhl' and l.get('event_id'):
                z = nhl_refs.get(str(l['event_id']))
                if z is not None:
                    X['crew_pp_opp'] = z; f = (z <= -0.10) if yes else (z >= 0.10)
        F_['f11_refs'] = f
        # reference: post-game blowout (hindsight)
        gm = l.get('game_margin_abs')
        X['postgame_blowout'] = None if gm is None else (gm >= (3 if sp == 'nhl' else 15))
        rec = {k: l.get(k) for k in ('tag', 'combo', 'date', 'sport', 'market', 'ticker', 'side', 'ask', 'model_p', 'cal_use', 'player', 'player_id',
                                     'player_team', 'event_id', 'stat', 'thr', 'result', 'actual', 'kalshi_value', 'ticket_won', 'new', 'placed')}
        rec['scope'] = 'prop' if is_prop else 'total' if is_total else 'other'
        rec['flags'] = F_; rec['feat'] = X
        out.append(rec)
    with open(LA + 'legs_context.jsonl', 'w') as fh:
        for r in out:
            fh.write(json.dumps(r, default=str) + '\n')
    print('wrote legs_context.jsonl', len(out), round(time.time() - t0), flush=True)

if __name__ == '__main__':
    if sys.argv[1:] == ['build']:
        build()


# ------------------------------------------------------------------ eval
FLAGS = ['f1_matchup', 'f2_rest', 'f3_usage', 'f4_hot', 'f5_teammate_out', 'f6_tail', 'f7_env', 'f8_role', 'f9_funnel', 'f10_homeaway', 'f11_refs', 'f12_vs_opp', 'f13_opp_late_out', 'f14_teammate_cleared']
# in-scope legs used as the coverage denominator for each flag
def in_scope(f, u):
    if f in ('f2_rest', 'f7_env'): return u['scope'] in ('prop', 'total')
    if u['scope'] != 'prop': return False
    if f == 'f5_teammate_out': return u['side'] == 'no'
    if f == 'f13_opp_late_out': return u['sport'] == 'nba' and u['side'] == 'no'
    if f == 'f14_teammate_cleared': return u['sport'] == 'nba' and u['side'] == 'yes'
    return True
SCOPE = {'f2_rest': ('prop', 'total'), 'f7_env': ('prop', 'total')}

def split_of(d):
    return 'discovery' if d <= '2026-12-09' else 'oos'

def distinct(rows):
    g = {}
    for r in sorted(rows, key=lambda r: (r.get('placed') or '')):
        k = (r['date'], r['ticker'], r['side'])
        if k not in g:
            g[k] = dict(r, asks=[], slots=0)
        if r.get('ask') is not None:
            g[k]['asks'].append(float(r['ask']))
        g[k]['slots'] += 1
    out = []
    for v in g.values():
        if not v['asks']:
            continue
        v['ask_m'] = sum(v['asks']) / len(v['asks']); v['y'] = 1.0 if v['result'] == 'hit' else 0.0
        out.append(v)
    return out

def wilson(k, n, z=1.96):
    if n == 0: return (None, None)
    p = k / n; den = 1 + z * z / n; c = (p + z * z / (2 * n)) / den; h = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5 / den
    return (round(c - h, 4), round(c + h, 4))

def stats_for(units, flag, rng, nboot=5000, nperm=10000):
    import numpy as np
    el = [u for u in units if u['flags'].get(flag) is not None]
    fl = [u for u in el if u['flags'][flag]]; kp = [u for u in el if not u['flags'][flag]]
    res = dict(n_eligible=len(el), n_flagged=len(fl), misses_removed=sum(1 for u in fl if u['y'] == 0), hits_lost=sum(1 for u in fl if u['y'] == 1))
    res['ratio'] = round(res['misses_removed'] / res['hits_lost'], 3) if res['hits_lost'] else None
    res['slots_flagged'] = sum(u['slots'] for u in fl)
    if not fl or not kp:
        return res
    fd = np.array([u['y'] - u['ask_m'] for u in fl]); kd = np.array([u['y'] - u['ask_m'] for u in kp])
    res.update(flagged_hit=round(float(np.mean([u['y'] for u in fl])), 4), flagged_ask=round(float(np.mean([u['ask_m'] for u in fl])), 4),
               flagged_hit_wilson=wilson(int(sum(u['y'] for u in fl)), len(fl)),
               kept_hit=round(float(np.mean([u['y'] for u in kp])), 4), kept_ask=round(float(np.mean([u['ask_m'] for u in kp])), 4))
    res['flagged_diff'] = round(float(fd.mean()), 4); res['kept_diff'] = round(float(kd.mean()), 4)
    res['delta'] = round(float(fd.mean() - kd.mean()), 4)
    bf = rng.choice(fd, (nboot, len(fd))).mean(1); bk = rng.choice(kd, (nboot, len(kd))).mean(1)
    res['flagged_diff_ci'] = [round(float(x), 4) for x in np.percentile(bf, [2.5, 97.5])]
    res['delta_ci'] = [round(float(x), 4) for x in np.percentile(bf - bk, [2.5, 97.5])]
    alld = np.concatenate([fd, kd]); nf = len(fd); obs = abs(res['delta']); cnt = 0
    for _ in range(nperm):
        p = rng.permutation(alld)
        if abs(p[:nf].mean() - p[nf:].mean()) >= obs - 1e-12: cnt += 1
    res['perm_p'] = round((cnt + 1) / (nperm + 1), 4)
    return res

def bh(ps):
    idx = [i for i, p in enumerate(ps) if p is not None]
    m = len(idx); q = [None] * len(ps)
    order = sorted(idx, key=lambda i: ps[i]); prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]; prev = min(prev, ps[i] * m / rank); q[i] = round(prev, 4)
    return q

def tickets_saved(slot_rows, flag):
    by = {}
    for r in slot_rows:
        by.setdefault(r['combo'], []).append(r)
    saved = 0; lost = 0
    for c, rs in by.items():
        miss = [r for r in rs if r['result'] == 'miss']
        if not miss: continue
        lost += 1
        if all(r['flags'].get(flag) for r in miss): saved += 1
    return saved, lost

def evaluate():
    import numpy as np
    rows = [json.loads(l) for l in open(LA + 'legs_context.jsonl')]
    rng = np.random.default_rng(16)
    out = dict(generated=datetime.now(PT).isoformat(timespec='seconds'), prereg=['PREREG_context_signals_2026-12-16.md', 'PREREG_context_signals_addendum_2026-12-16.md'],
               n_slots=len(rows), n_distinct=0, coverage={}, results={}, verdicts={}, reference={})
    U = distinct(rows); out['n_distinct'] = len(U)
    out['dates'] = [min(u['date'] for u in U), max(u['date'] for u in U)]
    for sp_ in ('nba', 'nhl', 'cbb'):
        for sc in ('prop', 'total'):
            us = [u for u in U if u['sport'] == sp_ and u['scope'] == sc]
            if not us: continue
            out['coverage'][f'{sp_}_{sc}'] = dict(n=len(us), **{f: (round(sum(1 for u in us if in_scope(f, u) and u['flags'].get(f) is not None) / max(1, sum(1 for u in us if in_scope(f, u))), 3) if any(in_scope(f, u) for u in us) else None) for f in FLAGS})
    for sp in ('discovery', 'oos'):
        us = [u for u in U if split_of(u['date']) == sp]; sl = [r for r in rows if split_of(r['date']) == sp]
        out['results'][sp] = {}
        for f in FLAGS:
            r = stats_for(us, f, rng); r['tickets_saved'], r['tickets_lost'] = tickets_saved(sl, f)
            out['results'][sp][f] = r
        qs = bh([out['results'][sp][f].get('perm_p') for f in FLAGS])
        for f, q in zip(FLAGS, qs): out['results'][sp][f]['bh_q'] = q
        # reference: hindsight blowout on props
        for u in us: u['flags']['ref_postgame_blowout'] = u['feat'].get('postgame_blowout') if u['scope'] == 'prop' else None
        out['reference'][sp] = stats_for(us, 'ref_postgame_blowout', rng)
    for f in FLAGS:
        o = out['results']['oos'][f]; dsc = out['results']['discovery'][f]
        el = o.get('n_eligible', 0)
        scope_n = sum(1 for u in U if split_of(u['date']) == 'oos' and in_scope(f, u))
        cov = el / scope_n if scope_n else 0
        if cov < 0.20: v = 'NO-DATA'
        elif o.get('n_flagged', 0) < 20: v = 'INSUFFICIENT-N'
        elif o.get('delta') is not None and o['delta_ci'][0] > 0 and o['perm_p'] < 0.05: v = 'REVERSED'
        else:
            ok = (o['flagged_diff'] <= -0.03 and o['delta'] < 0 and o['delta_ci'][1] < 0 and o['perm_p'] < 0.05 and (o.get('bh_q') or 1) < 0.10)
            if not ok: v = 'FAIL'
            elif dsc.get('n_flagged', 0) < 10 or dsc.get('delta') is None: v = 'FORWARD-TEST (direction unverified)'
            elif dsc['delta'] < 0: v = 'PASS'
            else: v = 'FAIL (direction flipped vs discovery)'
        out['verdicts'][f] = dict(verdict=v, oos_coverage=round(cov, 3))
    json.dump(out, open(LA + 'context_signals_oos.json', 'w'), indent=1)
    for f in FLAGS:
        o = out['results']['oos'][f]; dsc = out['results']['discovery'][f]
        print(f, out['verdicts'][f], {k: o.get(k) for k in ('n_eligible', 'n_flagged', 'misses_removed', 'hits_lost', 'flagged_hit', 'flagged_ask', 'flagged_diff', 'flagged_diff_ci', 'kept_hit', 'kept_ask', 'kept_diff', 'delta', 'delta_ci', 'perm_p', 'bh_q', 'tickets_saved')},
              'DISC', {k: dsc.get(k) for k in ('n_flagged', 'flagged_diff', 'delta', 'perm_p')})
    print('REF', out['reference'])
    print('coverage', json.dumps(out['coverage']))

if __name__ == '__main__' and sys.argv[1:] == ['eval']:
    evaluate()
