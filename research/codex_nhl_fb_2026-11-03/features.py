"""Earlier-date player context. Reads upstream data; writes only local cache."""
from collections import defaultdict
from datetime import date
from itertools import groupby
import csv
import gzip
import json
import math
import pickle
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import numpy as np
from common import ROOT, PRIOR, CACHE, read_rows, write_rows
from models.sport_priors.data import load, MARKETS, minutes, num

BASE_KEYS = ['mean', 'baseline_mean', 'n_current', 'n_last', 'n_career',
             'last_season_rate', 'career_rate', 'archetype_rate',
             'projected_exposure', 'projected_snap_share', 'opponent_factor']
EXTRA_KEYS = ['home', 'is_defense', 'is_qb', 'is_rb', 'is_te', 'rest', 'b2b',
              'opp_rest', 'opp_b2b', 'toi3', 'toi10', 'toi_sd', 'pp3', 'pp10',
              'pp_missing', 'pp_rank', 'pp1', 'partner_rate', 'partner_missing',
              'sf10', 'sa10', 'opp_sf10', 'opp_sa10', 'gf10', 'ga10',
              'opp_gf10', 'opp_ga10', 'goalie_sv', 'opp_goalie_sv',
              'recent3', 'recent10', 'recent_sd', 'zero_rate',
              'targets3', 'targets10', 'carries3', 'carries10',
              'attempts3', 'attempts10', 'catch_rate', 'yards_per_target',
              'yards_per_carry', 'team_plays', 'snap3', 'snap_sd', 'volume_missing']
KEYS = BASE_KEYS + EXTRA_KEYS


def exposure_cv(x):
    level=x[KEYS.index('toi10')];spread=x[KEYS.index('toi_sd')]
    if level is None or spread is None or not math.isfinite(level) or not math.isfinite(spread):return .2
    return float(np.clip(spread/max(level,1.),.02,.45))


def canonicalize_nfl_teams(rows):
    from games import team_key
    for r in rows:
        r['team']=team_key('nfl',r['team']);r['opp']=team_key('nfl',r['opp'])
    return rows


def avg(h, key, n, default):
    vals = [r[key] for r in h[-n:] if r.get(key) is not None and math.isfinite(r[key])]
    return float(np.mean(vals)) if vals else default


def sd(h, key, n, default):
    vals = [r[key] for r in h[-n:] if r.get(key) is not None]
    return float(np.std(vals)) if len(vals) > 1 else default


def enrich_raw(sport):
    rows, games = load(sport)
    if sport=='nfl':canonicalize_nfl_teams(rows)
    rows.sort(key=lambda r: (r['date'], r['gid'], r['pid']))
    if sport == 'nfl':
        volume = {}
        for p in sorted((ROOT/'data/raw').glob('nfl_week_*.csv')):
            with p.open() as f:
                for r in csv.DictReader(f):
                    volume[(r['game_id'], r['player_id'])] = {
                        k: num(r.get(k)) for k in ['targets', 'carries', 'attempts',
                        'receptions', 'receiving_yards', 'rushing_yards']}
        for r in rows:
            r['volume'] = volume.get((r['gid'], r['pid']), {})
    if sport == 'nhl':
        split = {}
        for p in sorted((ROOT/'data/raw/nhl_v2/complete_stats').glob('*timeonice*.json')):
            for r in json.loads(p.read_text()).get('data', []):
                vals = [num(r.get(k)) for k in ['evTimeOnIce', 'ppTimeOnIce', 'shTimeOnIce']]
                if None not in vals and min(vals) >= 0 and sum(vals) > 0:
                    split[(str(r['gameId']), str(r['playerId']))] = vals[1]/60
        game_meta = {}
        for folder in ['data/raw/nhl_v2/box', 'data/raw/nhl_box']:
            for p in sorted((ROOT/folder).glob('*.json')):
                d = json.loads(p.read_text())
                if not d.get('playerByGameStats'):
                    continue
                game_meta[str(d['id'])] = d
        by_game = defaultdict(list)
        for r in rows:
            by_game[r['gid']].append(r)
        for gid, batch in by_game.items():
            d = game_meta[gid]
            path = ROOT/f'data/projection_cache/nhl_r2/{gid}.pkl'
            parsed, partners = {}, defaultdict(list)
            if path.exists():
                # Read existing locally produced sufficient statistics; never
                # invoke load_game(), which can rewrite the upstream cache.
                with path.open('rb') as f:
                    v = pickle.load(f)
                if v.get('has_shifts'):
                    parsed = {str(r['pid']): r for r in v['players'].to_dict('records')}
                    for q in v['partners'].to_dict('records'):
                        partners[str(q['pid'])].append((str(q['partner']), q['seconds']))
            for r in batch:
                side, other = ('homeTeam', 'awayTeam') if r['home'] else ('awayTeam', 'homeTeam')
                r['team_context'] = {k: num(d[s].get(field)) for k, s, field in
                    [('sf', side, 'sog'), ('sa', other, 'sog'), ('gf', side, 'score'), ('ga', other, 'score')]}
                shots = saves = 0.
                for g in d['playerByGameStats'][side].get('goalies', []):
                    if '/' in str(g.get('saveShotsAgainst', '')):
                        sv, sh = map(float, g['saveShotsAgainst'].split('/'))
                    else:
                        sv, sh = num(g.get('saves'), 0), num(g.get('shotsAgainst'), 0)
                    saves += sv; shots += sh
                r['team_context'].update(saves=saves, shots=shots)
                r['pp'] = split.get((gid, r['pid']))
                if r['pp'] is None and r['pid'] in parsed:
                    r['pp'] = parsed[r['pid']]['pp_seconds']/60
                r['partners'] = sorted(partners[r['pid']], key=lambda z: z[1], reverse=True)[:4]
    return rows, games


class Context:
    def __init__(self, sport):
        self.sport = sport
        self.players = defaultdict(list)
        self.teams = defaultdict(list)
        self.asof = '1900-01-01'

    def make(self, r, market):
        if self.asof >= r['date']:
            raise ValueError('Target date must follow all performance sources')
        h = self.players.get(r['pid'], [])
        own, opp = self.teams.get(r['team'], []), self.teams.get(r['opp'], [])
        v = {k: float('nan') for k in EXTRA_KEYS}
        v.update(home=float(r['home']), is_defense=float(r['pos']=='D'),
                 is_qb=float(r['pos']=='QB'), is_rb=float(r['pos'] in ('RB','FB')),
                 is_te=float(r['pos']=='TE'))
        for prefix, hist in [('', own), ('opp_', opp)]:
            rest = min(90, (date.fromisoformat(r['date'])-date.fromisoformat(hist[-1]['date'])).days) if hist else 7
            v[prefix+'rest'] = rest; v[prefix+'b2b'] = float(rest==1)
        vals = [x['y'][market] for x in h[-10:] if market in x['y']]
        if vals:
            v.update(recent3=float(np.mean(vals[-3:])), recent10=float(np.mean(vals)),
                     recent_sd=float(np.std(vals)), zero_rate=float(np.mean(np.array(vals)==0)))
        if self.sport == 'nhl':
            v.update(toi3=avg(h,'exposure',3,14), toi10=avg(h,'exposure',10,14),
                     toi_sd=sd(h,'exposure',10,3), pp3=avg(h,'pp',3,float('nan')),
                     pp10=avg(h,'pp',10,float('nan')), pp_missing=float(not any(x.get('pp') is not None for x in h[-10:])))
            # Prior shared-shift partners only; no target-game linemate oracle.
            co = defaultdict(float)
            for x in h[-3:]:
                if x['team'] == r['team']:
                    for pid, sec in x.get('partners', []):
                        co[pid] += sec
            partners = sorted(co, key=co.get, reverse=True)[:3]
            rates = []
            for pid in partners:
                ph = [x for x in self.players.get(pid, [])[-10:] if x['team']==r['team']]
                if ph:
                    rates.append((sum(x['y'].get('player_points',0) for x in ph)+1.8)/
                                 (sum(x['exposure'] for x in ph)+60))
            v['partner_rate'] = float(np.mean(rates)) if rates else float('nan')
            v['partner_missing'] = float(not rates)
            peers = own[-1].get('pp_peers', []) if own else []
            pp = v['pp3']
            v['pp_rank'] = 1+sum(p>pp for pid,p in peers if pid!=r['pid']) if math.isfinite(pp) else float('nan')
            v['pp1'] = float(v['pp_rank']<=5 and pp>.3) if math.isfinite(pp) else float('nan')
            for prefix, hist in [('',own),('opp_',opp)]:
                for k, default in [('sf',30),('sa',30),('gf',3),('ga',3)]:
                    v[prefix+k+'10'] = avg(hist,k,10,default)
                recent = hist[-20:]
                v[prefix+'goalie_sv'] = (sum(x.get('saves',0) for x in recent)+180)/(sum(x.get('shots',0) for x in recent)+200)
        else:
            vols = [dict(x.get('volume',{}), snap=x.get('snap_share')) for x in h]
            for k in ['targets','carries','attempts']:
                for n in [3,10]:
                    v[k+str(n)] = avg(vols,k,n,float('nan'))
            for key, numerator, denominator, prior, strength in [
                ('catch_rate','receptions','targets',.65,20),
                ('yards_per_target','receiving_yards','targets',7,20),
                ('yards_per_carry','rushing_yards','carries',4.2,30)]:
                obs = [x for x in vols[-20:] if x.get(numerator) is not None and x.get(denominator) is not None]
                v[key] = (sum(x[numerator] for x in obs)+prior*strength)/(sum(x[denominator] for x in obs)+strength)
            v.update(team_plays=avg(own,'plays',10,63), snap3=avg(vols,'snap',3,float('nan')),
                     snap_sd=sd(vols,'snap',10,.15), volume_missing=float(not any(x.get('targets') is not None for x in vols[-10:])))
        return v

    def update(self, batch):
        if not batch:
            return
        days = {r['date'] for r in batch}
        if len(days)!=1 or min(days)<=self.asof:
            raise ValueError('Updates require exactly one new whole date')
        teams = defaultdict(list)
        for r in batch:
            self.players[r['pid']].append(r)
            teams[(r['gid'],r['team'])].append(r)
        for (_,team), rs in teams.items():
            r = rs[0]
            item = dict(date=r['date'], **r.get('team_context',{}), plays=r.get('team_plays'))
            if self.sport=='nhl':
                item['pp_peers'] = [(x['pid'], avg(self.players[x['pid']],'pp',3,-1)) for x in rs if x['pos']!='G']
            self.teams[team].append(item)
        self.asof = min(days)


def build_players(sport):
    raw, _ = enrich_raw(sport)
    state = Context(sport)
    lookup = {(r['gid'],r['pid']):r for r in raw}
    groups = {day:list(rs) for day,rs in groupby(raw,key=lambda r:r['date'])}
    def generate():
        last_cached='1900-01-01'
        def attach(b,r):
            ex=state.make(r,b['market'])
            values={k:b.get(k) for k in BASE_KEYS};values.update(ex)
            x=[None if values[k] is None or not math.isfinite(values[k]) else values[k] for k in KEYS]
            return {k:b[k] for k in ['pid','name','team','opp','pos','date','season','gid','market','y','mean','baseline_mean']} | dict(x=x,features_asof=state.asof)
        for day, batch in groupby(read_rows(PRIOR/f'{sport}_features.jsonl.gz'),key=lambda r:r['date']):
            batch = list(batch)
            for b in batch:
                r = lookup[(b['gid'], b['pid'])]
                yield attach(b,r)
            state.update(groups[day])
            last_cached=day
        # The upstream feature snapshot stops Nov 1. Extend it from newer raw
        # results with the same hierarchical implementation, without editing it.
        if any(day>last_cached for day in groups):
            from models.sport_priors.core import State
            baseline=State(sport)
            for day,rs in sorted(groups.items()):
                if day>last_cached:
                    for r in rs:
                        for market in r['y']:
                            if market in MARKETS[sport]:
                                yield attach(baseline.make(r,market),r)
                    state.update(rs)
                baseline.update_batch(rs)
    write_rows(CACHE/f'{sport}_features.jsonl.gz',generate())


if __name__=='__main__':
    import sys
    build_players(sys.argv[1])
