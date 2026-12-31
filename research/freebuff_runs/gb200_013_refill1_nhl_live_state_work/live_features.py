#!/usr/bin/env python3
"""Shared NHL live-state feature derivation + rule matcher for GB200-013 refill pass 1.
Research only. No DB access. Reads derived jsonl captures only.
"""
import json, collections, math
from datetime import datetime
from zoneinfo import ZoneInfo

ET = ZoneInfo('America/New_York')


def game_elapsed(period, sec_remaining):
    """Seconds elapsed since game start (continuous regulation clock; OT period 4 + 300-clock)."""
    if period <= 3:
        return 3600.0 - sec_remaining
    if period == 4:
        return 3600.0 + (300.0 - sec_remaining)
    return 3900.0


class Tracker:
    """Tracks lead age, threshold-sustain, recent trailing-team goal, peak lead, comeback flag."""

    def __init__(self):
        self.prev_sign = 0
        self.started = False
        self.prev_hs = None
        self.prev_as = None
        self.streak_start = None
        self.start_ge = {}
        self.last_goal_home = None
        self.last_goal_away = None
        self.max_margin_home = 0
        self.max_margin_away = 0
        self.was_behind_home = False
        self.was_behind_away = False
        self.lead_changes = 0

    def update(self, period, sec_remaining, hs, as_):
        elapsed = game_elapsed(period, sec_remaining)
        if self.started:
            if hs > self.prev_hs:
                self.last_goal_home = elapsed
            if as_ > self.prev_as:
                self.last_goal_away = elapsed
        m = hs - as_
        sign = 1 if m > 0 else (-1 if m < 0 else 0)
        if sign == 0:
            self.streak_start = None
            self.start_ge = {}
        else:
            if self.prev_sign != sign:
                if self.prev_sign != 0 and sign != 0:
                    self.lead_changes += 1
                self.streak_start = elapsed
                self.start_ge = {}
            if sign == 1:
                self.was_behind_away = True
            else:
                self.was_behind_home = True
            a = abs(m)
            for M in range(1, 6):
                if a >= M:
                    if M not in self.start_ge:
                        self.start_ge[M] = elapsed
                else:
                    if M in self.start_ge:
                        del self.start_ge[M]
        if m > 0:
            self.max_margin_home = max(self.max_margin_home, m)
        else:
            self.max_margin_away = max(self.max_margin_away, -m)
        self.prev_sign = sign
        self.prev_hs = hs
        self.prev_as = as_
        self.started = True

        lead_side = 'home' if sign > 0 else ('away' if sign < 0 else None)
        out = {
            'period': period, 'sec_remaining': sec_remaining,
            'home_score': hs, 'away_score': as_, 'margin_home': m,
            'abs_margin': abs(m), 'lead_side': lead_side,
            'total': hs + as_, 'elapsed': elapsed,
            'lead_age': (elapsed - self.streak_start) if (sign != 0 and self.streak_start is not None) else None,
            'sustain': {M: (elapsed - self.start_ge[M]) for M in self.start_ge},
            'peak_margin': (self.max_margin_home if sign > 0 else (self.max_margin_away if sign < 0 else 0)),
            'was_behind': (self.was_behind_home if sign > 0 else (self.was_behind_away if sign < 0 else None)),
            'lead_changes': self.lead_changes,
        }
        if sign != 0:
            trail_goal = self.last_goal_away if sign > 0 else self.last_goal_home
            tage = (elapsed - trail_goal) if trail_goal is not None else None
            out['trailing_goal_age'] = tage
            out['trailing_recent'] = bool(tage is not None and tage <= 300.0)
            out['lead_shrank'] = bool(abs(m) < out['peak_margin'])
        else:
            out['trailing_goal_age'] = None
            out['trailing_recent'] = False
            out['lead_shrank'] = False
        return out


def _et_date(r):
    if r.get('date'):
        return r['date']
    st = r.get('start_utc') or r.get('fetched_at')
    return datetime.fromisoformat(st.replace('Z', '+00:00')).astimezone(ET).strftime('%Y-%m-%d')


def load_states(paths, min_date=None, max_date=None, dedup=True):
    """Load NHL in-play states from jsonl captures, derive features, attach final outcome.

    Returns (raw_states, rows, finals, bad_lines).
    """
    raw_states = []
    finals = {}
    bad = 0
    for p in paths:
        with open(p) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    bad += 1
                    continue
                if r.get('league') != 'nhl':
                    continue
                if r.get('is_final'):
                    finals[r['event_id']] = r
                elif r.get('status') == 'in' and r.get('period') is not None:
                    raw_states.append(r)

    rows = []
    for r in raw_states:
        r['et_date'] = _et_date(r)
        if min_date and r['et_date'] < min_date:
            continue
        if max_date and r['et_date'] > max_date:
            continue
        rows.append(r)

    by_game = collections.defaultdict(list)
    for r in rows:
        by_game[r['event_id']].append(r)

    winner = {}
    final_margin = {}
    for eid, f in finals.items():
        winner[eid] = 'home' if f['home_score'] > f['away_score'] else 'away'
        final_margin[eid] = f['home_score'] - f['away_score']

    out = []
    for eid, rs in by_game.items():
        rs.sort(key=lambda x: (x.get('fetched_at') or '', x.get('period') or 0, -(x.get('sec_remaining') or 0)))
        tr = Tracker()
        seen = set()
        game_rows = []
        n_raw = len(rs)
        for r in rs:
            feat = tr.update(r['period'], float(r['sec_remaining']), int(r['home_score']), int(r['away_score']))
            key = (eid, r['period'], float(r['sec_remaining']), int(r['home_score']), int(r['away_score']))
            if dedup and key in seen:
                continue
            seen.add(key)
            base = {
                'event_id': eid, 'et_date': r['et_date'], 'fetched_at': r.get('fetched_at'),
                'period': r['period'], 'sec_remaining': float(r['sec_remaining']),
                'home_score': int(r['home_score']), 'away_score': int(r['away_score']),
                'margin_home': int(r['home_score']) - int(r['away_score']),
                'home_abbr': r.get('home_abbr'), 'away_abbr': r.get('away_abbr'),
                'status_detail': r.get('status_detail'),
            }
            base.update(feat)
            ls = base['lead_side']
            if ls is None or eid not in winner:
                base['y'] = None
                base['y_by2'] = None
            else:
                base['y'] = 1 if winner[eid] == ls else 0
                fm = final_margin[eid]
                lm = fm if ls == 'home' else -fm
                base['y_by2'] = 1 if lm >= 2 else 0
            game_rows.append(base)
        # game coverage stats attached to every row
        n_ded = len(game_rows)
        span = (max(x['elapsed'] for x in game_rows) - min(x['elapsed'] for x in game_rows)) if game_rows else 0.0
        max_period = max(x['period'] for x in game_rows) if game_rows else 0
        for x in game_rows:
            x['game_n_states'] = n_ded
            x['game_n_raw'] = n_raw
            x['game_clock_span'] = span
            x['game_max_period'] = max_period
        out.extend(game_rows)
    return rows, out, finals, bad


def match_rule(spec, r):
    if r.get('lead_side') is None:
        return False
    p = r['period']
    if p < spec['pmin'] or p > spec['pmax']:
        return False
    a = r['abs_margin']
    mv = spec['mval']
    if spec['mop'] == '>=':
        if a < mv:
            return False
    elif spec['mop'] == '==':
        if a != mv:
            return False
    if not (spec['tlo'] <= r['sec_remaining'] <= spec['thi']):
        return False
    if spec.get('total_min') is not None and r['total'] < spec['total_min']:
        return False
    if spec.get('total_max') is not None and r['total'] > spec['total_max']:
        return False
    if spec.get('side') is not None and r['lead_side'] != spec['side']:
        return False
    if spec.get('min_lead_age') is not None:
        la = r.get('lead_age')
        if la is None or la < spec['min_lead_age']:
            return False
    if spec.get('min_sustain') is not None:
        s = (r.get('sustain') or {}).get(mv)
        if s is None or s < spec['min_sustain']:
            return False
    if spec.get('trailing_recent') is not None:
        if bool(r.get('trailing_recent')) != bool(spec['trailing_recent']):
            return False
    if spec.get('lead_shrank') is not None:
        if bool(r.get('lead_shrank')) != bool(spec['lead_shrank']):
            return False
    if spec.get('was_behind') is not None:
        if r.get('was_behind') is None or bool(r.get('was_behind')) != bool(spec['was_behind']):
            return False
    return True


def norm_sf(z):
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def cluster_se(rows):
    n = len(rows)
    if n == 0:
        return 0.0
    p = sum(r['y'] for r in rows) / n
    by = collections.defaultdict(list)
    for r in rows:
        by[r['event_id']].append(r['y'] - p)
    G = len(by)
    if G < 2:
        return 0.0
    s = sum((sum(v)) ** 2 for v in by.values())
    var = (G / (G - 1.0)) * s / (n * n)
    return math.sqrt(max(var, 0.0))
