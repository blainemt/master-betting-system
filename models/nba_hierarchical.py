"""Research NBA player priors. Pure as-of state; no writes, networking or orders.

Version is deliberately separate from the serving registry until validation passes.
Rates blend current-season games with up to 20 prior-season equivalent games.
New NBA players borrow position/usage/3PA peers, never the all-player league rate.
"""
from collections import defaultdict
from datetime import datetime
import json
import math
from pathlib import Path

VERSION = 'nba-hierarchical-attempts-2026-11-02-v2'
MARKETS = {'player_points': 'points', 'player_rebounds': 'rebounds',
           'player_assists': 'assists', 'player_threes': 'threes',
           'player_points_rebounds_assists': 'pra'}
COUNTS = ('points', 'rebounds', 'assists', 'threes', 'three_attempts', 'usage')


def season(day):
    return int(day[:4]) - (int(day[5:7]) < 8)


def number(value):
    try:
        if ':' in str(value):
            m, s = str(value).split(':')
            return float(m) + float(s) / 60
        return float(value)
    except (ValueError, TypeError):
        return 0.


def load_games(root):
    """Verified completed regular-season boxes, deduplicated by ESPN event ID."""
    root = Path(root)
    events = {}
    for directory in ('scoreboard', 'scoreboard_updates'):
        for p in sorted((root/'data/raw/nba_v2'/directory).glob('*.json')):
            for e in json.loads(p.read_text()).get('events', []):
                if e.get('season', {}).get('type') == 2:
                    events[str(e['id'])] = e
    games = {}
    for directory in ('data/raw/nba_box', 'data/raw/nba_v2/box'):
        for p in sorted((root/directory).glob('*.json')):
            d = json.loads(p.read_text())
            gid = str(d['id']); event = events.get(gid)
            if not event:
                continue
            comp = event['competitions'][0]
            if not comp.get('status', {}).get('type', {}).get('completed'):
                continue
            if comp.get('type', {}).get('abbreviation') == 'CC':
                continue
            if any(not 1 <= int(c['team']['id']) <= 30 for c in comp['competitors']):
                continue
            rows = []
            for t in d.get('players', []):
                for cat in t.get('statistics', [])[:1]:
                    keys = cat.get('keys', [])
                    for a in cat.get('athletes', []):
                        if a.get('didNotPlay') or len(a.get('stats', [])) != len(keys):
                            continue
                        v = dict(zip(keys, a['stats'])); minutes = number(v.get('minutes'))
                        if minutes <= 0:
                            continue
                        made, attempted = str(v.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted', '0-0')).split('-')
                        athlete = a['athlete']; pos = athlete.get('position', {}).get('abbreviation', '')
                        position = 'C' if 'C' in pos else 'G' if 'G' in pos else 'F' if 'F' in pos else None
                        r = dict(pid=str(athlete['id']), name=athlete['displayName'],
                                 team=t['team']['abbreviation'], date=d['date'][:10],
                                 start=event['date'], gid=gid, minutes=minutes,
                                 starter=bool(a.get('starter', athlete.get('starter', False))),
                                 position=position, three_attempts=number(attempted), threes=number(made))
                        for k in ('points', 'rebounds', 'assists'):
                            r[k] = number(v.get(k))
                        r['usage'] = (number(str(v.get('fieldGoalsMade-fieldGoalsAttempted', '0-0')).split('-')[-1])
                                      + .44*number(str(v.get('freeThrowsMade-freeThrowsAttempted', '0-0')).split('-')[-1])
                                      + number(v.get('turnovers')))
                        r['pra'] = r['points'] + r['rebounds'] + r['assists']
                        rows.append(r)
            if rows:
                games[gid] = dict(gid=gid, date=d['date'][:10], start=event['date'],
                                  game=event.get('name', ''), rows=rows)
    return sorted(games.values(), key=lambda g: (g['date'], g['gid']))


def aggregate(rows):
    result = {k: sum(r[k] for r in rows) for k in COUNTS}
    result.update(minutes=sum(r['minutes'] for r in rows), games=len(rows))
    return result


class State:
    def __init__(self, *, prior_policy='games'):
        if prior_policy not in ('games', 'minutes'):
            raise ValueError('Unknown prior policy')
        self.prior_policy = prior_policy
        self.players = defaultdict(list)
        self.totals = defaultdict(lambda: defaultdict(float))
        self.positions = {}
        self.peer_cache = {}

    def update(self, rows):
        # Caller must finish all forecasts for the date before calling update.
        for r in rows:
            self.players[r['pid']].append(r)
            t = self.totals[(season(r['date']), r['pid'])]
            for k in COUNTS + ('minutes',):
                t[k] += r[k]
            t['games'] += 1
            if r.get('position'):
                self.positions[r['pid']] = r['position']

    def peers(self, year):
        if year not in self.peer_cache:
            # Freeze peers from the previous season; first archive season cannot qualify.
            self.peer_cache[year] = [dict(t, pid=pid, position=self.positions.get(pid))
                                    for (s, pid), t in self.totals.items()
                                    if s == year-1 and t['games'] >= 10 and t['minutes'] >= 100]
        return self.peer_cache[year]

    def project(self, pid, day, profile=None):
        """Only prior dates. Optional draft/college profile must be timestamped.

        Profiles supply translated NBA rates (rates) and a role estimate; the
        caller owns the documented translation. Untranslated college stats are
        never silently treated as NBA stats. Existing evidence can use peers.
        """
        profile = dict(profile or {})
        if profile and (not profile.get('asof') or profile['asof'][:10] >= day):
            raise ValueError('profile must have a strictly earlier asof date')
        h = [r for r in self.players.get(str(pid), []) if r['date'] < day]
        year = season(day)
        current = [r for r in h if season(r['date']) == year]
        prior = [r for r in h if season(r['date']) == year-1]
        role = (current or h)[-5:]
        pos = profile.get('position') or (h[-1]['position'] if h else None)
        # Recent starting role, derived only from earlier games. No target starter flag.
        recent_starts = [r for r in role if r['starter']]
        use_starts = len(recent_starts) >= 3 and sum(r['starter'] for r in role[-3:]) >= 2
        minutes_rows = recent_starts if use_starts else role
        minutes = (sum(r['minutes'] for r in minutes_rows)/len(minutes_rows) if minutes_rows
                   else profile.get('projected_minutes'))
        if minutes is None or not pos:
            return None
        minutes = min(42., max(1., float(minutes)))
        own = aggregate(current or role)
        query = {k: own[k]/max(own['minutes'], 1) for k in COUNTS}
        query.update(profile.get('rates', {}) if not h else {})
        peers = [r for r in self.peers(year) if r['pid'] != str(pid) and r['position'] == pos]
        if not peers:
            return None  # no league-average fallback
        def distance(r):
            return ((36*r['usage']/r['minutes'] - 36*query.get('usage', .6))/8)**2 + ((36*r['three_attempts']/r['minutes'] - 36*query.get('three_attempts', .12))/3)**2
        peers = sorted(peers, key=lambda r: (distance(r), r['pid']))[:20]
        weights = [math.exp(-min(distance(r), 20)/2)*min(r['minutes'], 500) for r in peers]
        z = sum(weights)
        peer_rate = {k: sum(w*r[k]/r['minutes'] for w, r in zip(weights, peers))/z for k in COUNTS}
        peer_pct = sum(w*r['threes']/r['minutes'] for w, r in zip(weights, peers))/max(sum(w*r['three_attempts']/r['minutes'] for w, r in zip(weights, peers)), 1e-8)
        # An optional challenger retains career information for a veteran who
        # missed last season, instead of treating that veteran as a new player.
        prior_rows = prior
        if self.prior_policy == 'minutes' and not prior:
            prior_rows = [r for r in h if season(r['date']) < year-1][-60:]
        old = aggregate(prior_rows); cur = aggregate(current)
        # Previous-season personal rate, lightly regularized within own role peers.
        prior_games = min(20., old['games']) if prior_rows else 8.
        anchor = {k: (old[k]+60*peer_rate[k])/(old['minutes']+60) if prior_rows else
                  profile.get('rates', {}).get(k, peer_rate[k]) for k in COUNTS}
        current_weight = float(cur['games'])
        if self.prior_policy == 'minutes':
            prior_minutes = old['minutes']/old['games'] if old['games'] else minutes
            current_weight = cur['minutes']/max(10., prior_minutes)
        rates = {k: (current_weight*(cur[k]/max(cur['minutes'], 1))+prior_games*anchor[k])/(current_weight+prior_games) for k in COUNTS}
        # Beta prior for accuracy; attempts are a separate volume forecast.
        anchor_pct = ((old['threes']+30*peer_pct)/(old['three_attempts']+30) if prior_rows else
                      profile.get('three_pct', peer_pct))
        accuracy_strength = min(200., old['three_attempts']+30) if prior_rows else 50.
        a = anchor_pct*accuracy_strength + cur['threes']
        b = (1-anchor_pct)*accuracy_strength + cur['three_attempts']-cur['threes']
        pct = a/(a+b); pct_var = a*b/((a+b)**2*(a+b+1))
        means = {k: max(.01, minutes*rates[k]) for k in ('points', 'rebounds', 'assists', 'three_attempts')}
        means['threes'] = means['three_attempts']*pct
        means['pra'] = means['points']+means['rebounds']+means['assists']
        older = any(season(r['date']) < year for r in h)
        group = 'veteran' if older else 'new_no_prior_nba' if h and season(h[0]['date']) > 2023 else 'unknown'
        prior_source = ('last_season_player_and_role' if prior else 'career_after_missed_season' if prior_rows else 'draft_profile' if profile.get('rates') else 'position_usage_3pa_peers')
        return dict(policy=VERSION+(':minutes' if self.prior_policy=='minutes' else ''), event_date=day, means=means, minutes=minutes,
                    minutes_source='recent_starts' if use_starts else 'recent_appearances' if role else 'profile',
                    current_n=len(current), prior_n=len(prior), total_n=len(h), group=group,
                    prior_source=prior_source, prior_policy=self.prior_policy, current_equivalent_games=current_weight,
                    prior_equivalent_games=prior_games, peer_n=len(peers), position=pos,
                    three_pct=pct, three_pct_variance=pct_var,
                    features_asof=max((r['date'] for r in h), default=profile.get('asof', '')[:10]),
                    current_rates={k: cur[k]/max(cur['minutes'], 1) for k in COUNTS},
                    anchor_rates=anchor, blended_rates=rates)


def probability(projection, market, line, side, artifact, calibrated=True):
    """Exact strict Over/Under, including push exclusion at integer strikes.

    Threes thin a NB attempts model by beta posterior accuracy. NB moment
    matching retains both attempt overdispersion and accuracy uncertainty.
    PRA dispersion is fitted on the joint observed sum, not independent marginals.
    """
    from scipy.special import expit, logit
    from scipy.stats import nbinom, poisson
    k = MARKETS.get(market.removeprefix('PROP:'))
    if not projection or not k:
        return None
    cutoff = artifact.get('training_cutoff' if calibrated else 'dispersion_cutoff')
    if cutoff and projection.get('event_date') and cutoff >= projection['event_date']:
        raise ValueError('model artifact must be trained strictly before event date')
    mu = projection['means'][k]
    if k == 'threes':
        alpha = artifact['alpha']['three_attempts']
        q = projection['three_pct']
        alpha += (1+alpha)*projection['three_pct_variance']/max(q*q, 1e-8)
    else:
        alpha = artifact['alpha'][k]
    def sf(threshold):
        return float(nbinom.sf(math.floor(threshold), 1/alpha, 1/(1+alpha*mu)) if alpha > 1e-7 else poisson.sf(math.floor(threshold), mu))
    if side == 'over':
        p = sf(line)
    elif side == 'under':
        p = 1-sf(math.ceil(line)-1)
    else:
        raise ValueError('side must be over or under')
    if calibrated:
        # One monotone Over calibrator; reverse its intercept for Under so
        # complementary half-point contracts still sum to one.
        intercept, slope = artifact.get('calibration', {}).get(k, [0., 1.])
        p = float(expit((intercept if side == 'over' else -intercept)+slope*logit(min(1-1e-8, max(1e-8, p)))))
    return min(1-1e-8, max(1e-8, p))
