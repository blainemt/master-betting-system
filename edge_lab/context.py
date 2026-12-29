"""Pregame context from cached full outcomes/schedules; no HTTP imports."""
import json
from collections import defaultdict
from datetime import date
import numpy as np
from odds_hist.eval import outcomes, STATS, local_date

# Static venue UTC standard offsets; only absolute zone changes are used.
ZONES = {k:-8 for k in 'LAL LAC SAC GSW POR SEA VAN LAK ANA SJS VGK'.split()}
ZONES.update({k:-7 for k in 'DEN UTA UTAH PHX PHO ARI COL EDM CGY'.split()})
ZONES.update({k:-6 for k in 'DAL HOU SAS OKC MIN MEM NOP CHI MIL WPG NSH STL'.split()})
ZONES.update({k:-5 for k in 'ATL BOS BKN BRK CHA CLE DET IND MIA NY NYK ORL PHI TOR WAS WSH CAR CBJ BUF PIT TBL FLA MTL OTT NJD NYI NYR'.split()})


def season(day, lg):
    y, m = map(int, day[:7].split('-'))
    return y - int(m < (3 if lg == 'nfl' else 7))


def context(root, lg):
    actual = outcomes(root, lg)
    games = {}; meta = {}
    scoreboards = {}
    if lg == 'nba':
        for path in (root/'raw/nba_v2/scoreboard').glob('*.json'):
            for event in json.loads(path.read_text()).get('events',[]):
                scoreboards[str(event['id'])] = event.get('competitions',[{}])[0]
    if lg in ('nba', 'nhl'):
        folders = ('nba_v2/box','nba_box') if lg == 'nba' else ('nhl_v2/box','nhl_box')
        for folder in folders:
            for path in sorted((root/'raw'/folder).glob('*.json')):
                d = json.loads(path.read_text()); gid = str(d['id'])
                if gid in games: continue
                if lg == 'nba':
                    comp = d.get('header',{}).get('competitions',[{}])[0]
                    if not comp.get('competitors'): comp = scoreboards.get(gid,{})
                    cs = comp.get('competitors',[])
                    home = next((c.get('team',{}).get('abbreviation') for c in cs if c.get('homeAway')=='home'), None)
                    scores = {c.get('team',{}).get('abbreviation'): float(c['score']) for c in cs if str(c.get('score','')).isdigit()}
                    teams = [t.get('team',{}).get('abbreviation') for t in d.get('players',[])]
                    day = local_date(d['date'])
                    for t in d.get('players',[]):
                        team = t.get('team',{}).get('abbreviation')
                        for s in t.get('statistics',[])[:1]:
                            for a in s.get('athletes',[]):
                                pid = str(a.get('athlete',{}).get('id',''))
                                v = dict(zip(s.get('keys',[]), a.get('stats',[])))
                                try:
                                    parts = str(v.get('minutes','0')).split(':'); minutes = float(parts[0])+(float(parts[1])/60 if len(parts)>1 else 0)
                                except ValueError: continue
                                pos = a.get('athlete',{}).get('position',{}).get('abbreviation','')
                                meta[gid,pid] = dict(team=team, minutes=minutes, position=pos)
                else:
                    home = d.get('homeTeam',{}).get('abbrev'); day = d['gameDate']
                    teams = [d.get(s,{}).get('abbrev') for s in ('homeTeam','awayTeam')]
                    scores = {d[s].get('abbrev'):d[s].get('score',0) for s in ('homeTeam','awayTeam')}
                    for s in ('homeTeam','awayTeam'):
                        for group in ('forwards','defense'):
                            for a in d.get('playerByGameStats',{}).get(s,{}).get(group,[]):
                                meta[gid,str(a['playerId'])] = dict(team=d[s].get('abbrev'))
                games[gid] = dict(day=day, teams=teams, home=home, scores=scores)
    # Include completed schedule games even when no box/prop contract was cached.
    if lg == 'nba':
        for gid, comp in scoreboards.items():
            if gid in games or not comp.get('status',{}).get('type',{}).get('completed'): continue
            cs = comp.get('competitors',[])
            if len(cs)!=2 or not comp.get('date'): continue
            teams = [c.get('team',{}).get('abbreviation') for c in cs]
            home = next((c.get('team',{}).get('abbreviation') for c in cs if c.get('homeAway')=='home'),None)
            scores = {c.get('team',{}).get('abbreviation'):float(c['score']) for c in cs if str(c.get('score','')).isdigit()}
            games[gid] = dict(day=local_date(comp['date']),teams=teams,home=home,scores=scores)
    elif lg == 'nhl':
        for path in (root/'raw/nhl_v2/schedule').glob('*.json'):
            for week in json.loads(path.read_text()).get('gameWeek',[]):
                for g in week.get('games',[]):
                    gid = str(g['id'])
                    if gid in games or g.get('gameState') not in ('OFF','FINAL'): continue
                    teams = [g.get(side,{}).get('abbrev') for side in ('homeTeam','awayTeam')]
                    scores = {g[side].get('abbrev'):g[side]['score'] for side in ('homeTeam','awayTeam') if 'score' in g.get(side,{})}
                    games[gid] = dict(day=week['date'],teams=teams,home=teams[0],scores=scores)
    schedule = {}; history = defaultdict(list)
    for gid, g in sorted(games.items(), key=lambda kv:(kv[1]['day'],kv[0])):
        day = date.fromisoformat(g['day']); strengths = {}
        for team in g['teams']:
            prev = [x for x in history[team] if x[0] < day]
            known = [x[2] for x in prev if x[2] is not None]
            strengths[team] = np.mean(known) if len(known)>=10 else None
            zone = ZONES.get(g['home']); oldzone = prev[-1][1] if prev else None
            schedule[gid,team] = dict(b2b=bool(prev and (day-prev[-1][0]).days==1),
                three4=sum(0<(day-x[0]).days<=3 for x in prev)>=2,
                travel=bool(prev and zone is not None and oldzone is not None and abs(zone-oldzone)>=2 and (day-prev[-1][0]).days<=2))
        dif = abs(strengths[g['teams'][0]]-strengths[g['teams'][1]]) if len(g['teams'])==2 and all(strengths.get(t) is not None for t in g['teams']) else None
        for team in g['teams']:
            schedule[gid,team]['blowout'] = dif is not None and dif>=10
            scores = g['scores']; other = [t for t in g['teams'] if t!=team]
            if team in scores and other and other[0] in scores:
                history[team].append((day,ZONES.get(g['home']),scores[team]-scores[other[0]]))
            else:
                history[team].append((day,ZONES.get(g['home']),None))
    by = defaultdict(list)
    for a in actual: by[a['pid']].append(a)
    features = {}
    for pid, rows in by.items():
        rows.sort(key=lambda x:x['date'])
        for i, a in enumerate(rows):
            year = season(a['date'],lg)
            prior = [b for b in rows[:i] if season(b['date'],lg)<year]
            feat = dict(meta.get((a['gid'],pid),{}))
            feat.update(schedule.get((a['gid'],feat.get('team')),{}))
            # Position is learned from past appearances, never current outcome metadata.
            oldmeta = [meta.get((b['gid'],pid),{}) for b in prior]
            feat['low_role'] = len(prior)>=10 and np.mean([m.get('minutes',0) for m in oldmeta])<20 and any(m.get('position') in ('C','PF','SF','F','F-C','C-F') for m in oldmeta)
            feat['star'] = len(prior)>=10 and np.mean([m.get('minutes',0) for m in oldmeta])>=32
            for market, stat in STATS[lg].items():
                v = [b[stat] for b in prior]
                f = dict(feat, skew=bool(len(v)>=10 and np.mean(v)-np.median(v)>=.25*np.std(v,ddof=1)), prior_median=float(np.median(v)) if v else None)
                recent = rows[max(0,i-13):i]
                f['hot'] = f['cold'] = f['hot3'] = f['cold3'] = False
                for count, suffix, cutoff in ((1,'',2),(3,'3',1)):
                    if len(recent)>=10+count:
                        base = [x[stat] for x in recent[-(10+count):-count]]; sd = np.std(base,ddof=1)
                        if sd>0:
                            z = (np.mean([x[stat] for x in recent[-count:]])-np.mean(base))/sd
                            f['hot'+suffix] = z>=cutoff; f['cold'+suffix] = z<=-cutoff
                features[a['gid'],pid,market] = f
    return features
