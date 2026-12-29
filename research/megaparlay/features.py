"""Strictly prior-date role/minutes features and timestamped news joins.

Unknown is retained as missing. A new player is never silently assigned the
hundred-game model sample count as a hundred current-season appearances.
"""
from collections import defaultdict
from datetime import date
import math
from pathlib import Path
import numpy as np
from research.megaparlay.common import ROOT, PT, key, read, stamp


def number(v):
    try:
        if ':' in str(v):
            m, s = str(v).split(':'); return float(m)+float(s)/60
        return float(v)
    except (TypeError, ValueError):
        return 0.


class Context:
    def __init__(self, news=True):
        self.players = defaultdict(list); self.team_days = defaultdict(set)
        self.lookup = {}; self.news = defaultdict(list); self.lineups = defaultdict(list)
        # Reverse source precedence retains the same preferred box per game,
        # while keeping only one raw box in memory. Never cache a whole season
        # of ESPN payloads (including play-by-play).
        paths = [(p, False) for folder in ('data/raw/nba_v2/box', 'data/raw/nba_box')
                 for p in sorted((ROOT/folder).glob('*.json'), reverse=True)]
        paths += [(p, True) for p in sorted(
            (ROOT/'research/codex_live_2026-11-03/evidence').glob('*.json.gz'), reverse=True)]
        seen = set()
        for p, evidence in paths:
            d = read(p)
            if evidence:
                h = d.get('header', {}); competitions = h.get('competitions', [])
                if not competitions or not competitions[0].get('status', {}).get('type', {}).get('completed'):
                    continue
                if h.get('season', {}).get('type') != 2:
                    continue
                d = dict(d.get('boxscore', {}), id=h['id'], date=competitions[0]['date'])
            if not d.get('id') or not d.get('date') or str(d['id']) in seen:
                continue
            gid = str(d['id']); seen.add(gid)
            ts = stamp(d['date'])
            day = ts.astimezone(PT).date().isoformat() if ts else d['date'][:10]
            for t in d.get('players', []):
                team = t.get('team', {}).get('abbreviation')
                if not team:
                    continue
                self.team_days['nba', team].add(day)
                for s in t.get('statistics', [])[:1]:
                    for a in s.get('athletes', []):
                        athlete = a.get('athlete', {}); name = key(athlete.get('displayName', ''))
                        stats = dict(zip(s.get('keys', []), a.get('stats', [])))
                        mins = number(stats.get('minutes'))
                        if not name or mins <= 0 or a.get('didNotPlay'):
                            continue
                        pid = str(athlete['id']); self.lookup[name] = pid
                        self.players['nba', pid].append(dict(day=day, gid=gid, team=team, minutes=mins,
                            starter=int(a.get('starter', athlete.get('starter', False))),
                            points=number(stats.get('points')), rebounds=number(stats.get('rebounds')),
                            assists=number(stats.get('assists'))))
        # NHL exposure supports TOI uncertainty features on captured NHL props.
        self.nhl_records = None
        for rows in self.players.values():
            rows.sort(key=lambda r: (r['day'], r['gid']))
        if news:
            p = ROOT/'research/codex_parlay_strategy_2026-11-04/news_features.json.gz'
            d = read(p)
            for r in d['news']:
                self.news[r['sport'], key(r.get('player', ''))].append(r)
            for r in d['lineups']:
                self.lineups[r['league'], str(r['event_id']), key(r.get('player', ''))].append(r)

    def features(self, sport, name, day, issued, event_id=None, team=None, player=None):
        player = player or {}; at = stamp(issued)
        pid = str(player.get('athlete_id') or self.lookup.get(key(name), ''))
        hist = [r for r in self.players.get((sport, pid), []) if r['day'] < day]
        same = [r for r in hist if team is None or r['team'] == team]
        recent = same[-10:]; mm = [r['minutes'] for r in recent]
        cur = [r for r in hist if r['day'] >= f'{int(day[:4])-(int(day[5:7])<8)}-08-01']
        mu = float(np.mean(mm)) if mm else None
        sd = float(np.std(mm)) if mm else None
        # Lower-tail empirical exposure; confidence is a feature, not a CI claim.
        q10 = float(np.quantile(mm, .1)) if len(mm) >= 5 else None
        confidence = max(0., min(1., q10/mu)) if q10 is not None and mu and len(mm) >= 5 else None
        role_change = (float(np.mean(mm[-3:]))-float(np.mean(mm))) if len(mm) >= 5 else None
        team_hist = sorted(d for d in self.team_days.get((sport, team), []) if d < day)
        rest = (date.fromisoformat(day)-date.fromisoformat(team_hist[-1])).days if team_hist else None
        records = [r for r in self.news.get((sport, key(name)), [])
                   if at and stamp(r.get('first_seen_at')) and stamp(r['first_seen_at']) <= at
                   and (not r.get('event_id') or str(r['event_id']) == str(event_id))]
        latest = max(records, key=lambda r: stamp(r['first_seen_at']), default={})
        status = latest.get('new_status')
        # Current supplied forecasts may contain availability; use only if the
        # caller has established their generated timestamp is before decision.
        if status is None:
            status = player.get('injury_status')
        starter = [r for r in self.lineups.get((sport, str(event_id), key(name)), [])
                   if at and stamp(r.get('fetched_at')) and stamp(r['fetched_at']) <= at]
        lineup = max(starter, key=lambda r: stamp(r['fetched_at']), default={})
        age = (at-stamp(latest['first_seen_at'])).total_seconds()/3600 if latest and at else None
        history_day=max((r['day'] for r in hist),default=None)
        starts=[r['starter'] for r in recent if r.get('starter') is not None]
        return dict(projected_minutes=player.get('projected_minutes_adjusted') or mu,
                    exposure_unit='minutes' if sport=='nba' else 'TOI minutes' if sport=='nhl' else 'snaps or team-play proxy',
                    minutes_mean10=mu, minutes_sd10=sd, minutes_q10=q10,
                    projected_minutes_confidence=confidence, minutes_history_n=len(recent),
                    history_n=len(hist), current_season_games=len(cur),
                    few_current_games=len(cur) < 10, newcomer_without_prior=len(hist) < 10,
                    starter_rate10=float(np.mean(starts)) if starts else None,
                    back_to_back=int(rest == 1) if rest is not None else None,
                    rest_days=rest, role_change_minutes=role_change,
                    team_changed=bool(hist and team and hist[-1]['team'] != team),
                    injury_status=status, injury_news_known=status is not None, injury_news_age_hours=age,
                    lineup_status=lineup.get('status'), lineup_starter=lineup.get('starter'),
                    history_features_asof=history_day,
                    stat_history_age_days=(date.fromisoformat(day)-date.fromisoformat(history_day)).days if history_day else None,
                    minutes_distribution_conditional_on_playing=True)


def stable_low_rung(row):
    f = row.get('risk_features', {})
    mean = row.get('projected_stat') or row.get('model_mean')
    line = row.get('line')
    return bool(mean and line is not None and line/max(mean, .01) <= .45
                and (f.get('projected_minutes') or 0) >= 28
                and (f.get('minutes_q10') or 0) >= 24
                and (f.get('projected_minutes_confidence') or 0) >= .75
                and (f.get('history_n') or 0) >= 25
                and f.get('role_change_minutes') is not None and abs(f['role_change_minutes']) <= 3
                and f.get('blowout_probability') is not None and f['blowout_probability'] <= .25
                and f.get('back_to_back') == 0
                and str(f.get('injury_status', '')).lower() in ('active', 'probable', 'not listed')
                and not f.get('team_changed'))
