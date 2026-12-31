#!/usr/bin/env python3
"""Shared NHL live-state feature derivation + rule matcher for GB200-013 refill pass 2.

New dimensions vs refill pass 1:
  - next-snapshot confirmation (state still same leader >= mval at next captured snapshot <=120s)
  - observation count (obs_count>=2)
  - clock-boundary safety (sec_remaining >= floor)
  - any-goal quiet time (quiet_age = elapsed since any observed score change)
  - lead history (led_since_p2, lead_changes==0)
  - game capture coverage (game_n_ded>=30, clock span>=600s)
  - more sustain thresholds / combos

Research only. No DB access. Reads derived jsonl captures only.
"""
import json, collections, math
from datetime import datetime
from zoneinfo import ZoneInfo

ET = ZoneInfo('America/New_York')


def game_elapsed(period, sec_remaining):
    if period <= 3:
        return 3600.0 - sec_remaining
    if period == 4:
        return 3600.0 + (300.0 - sec_remaining)
    return 3900.0


class Tracker:
    """Tracks lead age, threshold-sustain, goal recency, peak lead, lead changes."""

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
        last_goal_any = None
        if self.last_goal_home is not None or self.last_goal_away is not None:
            last_goal_any = max(
                [x for x in (self.last_goal_home, self.last_goal_away) if x is not None]
            )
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
            'quiet_age': (elapsed - last_goal_any) if last_goal_any is not None else None,
            'goal_seen': last_goal_any is not None,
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
    st = r.get('start_utc') or r.get('fetched_at')
    if st:
        return datetime.fromisoformat(st.replace('Z', '+00:00')).astimezone(ET).strftime('%Y-%m-%d')
    return r.get('date')


def _dt_seconds(a, b):
    try:
        da = datetime.fromisoformat(a.replace('Z', '+00:00'))
        db = datetime.fromisoformat(b.replace('Z', '+00:00'))
        return (db - da).total_seconds()
    except Exception:
        return None


def load_states(paths, min_date=None, max_date=None):
    """Load NHL in-play states, derive R2 features, dedup identical state keys.

    Returns dict with keys: raw_in, ded, finals, bad, date_mismatch.
    Each ded row carries sequence context (obs_count, next_*), p2-end lead,
    and game-level coverage stats.
    """
    raw_in = []
    finals = {}
    bad = 0
    date_mismatch = 0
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
                    d = _et_date(r)
                    if r.get('date') and r.get('start_utc'):
                        d0 = datetime.fromisoformat(
                            str(r['start_utc']).replace('Z', '+00:00')).astimezone(ET).strftime('%Y-%m-%d')
                        if d0 != r['date']:
                            date_mismatch += 1
                    if min_date and d < min_date:
                        continue
                    if max_date and d > max_date:
                        continue
                    r['_et_date'] = d
                    raw_in.append(r)

    by_game = collections.defaultdict(list)
    for r in raw_in:
        by_game[r['event_id']].append(r)

    winner = {}
    final_margin = {}
    for eid, f in finals.items():
        hs, as_ = f.get('home_score'), f.get('away_score')
        if hs is None or as_ is None:
            continue
        winner[eid] = 'home' if hs > as_ else 'away'
        final_margin[eid] = hs - as_

    ded = []
    for eid, rs in by_game.items():
        rs.sort(key=lambda x: (x.get('fetched_at') or '', x.get('period') or 0, -(x.get('sec_remaining') or 0)))
        # lead at end of P2 from raw observations
        p2 = [x for x in rs if int(x['period']) == 2]
        led_p2_end = 'unknown'
        if p2:
            p2.sort(key=lambda x: (float(x.get('sec_remaining') or 0), x.get('fetched_at') or ''))
            lastp2 = p2[0]
            m2 = int(lastp2['home_score']) - int(lastp2['away_score'])
            led_p2_end = 'home' if m2 > 0 else ('away' if m2 < 0 else None)

        tr = Tracker()
        seq = []
        key_obs_count = collections.Counter()
        for x in rs:
            feat = tr.update(int(x['period']), float(x['sec_remaining']),
                             int(x['home_score']), int(x['away_score']))
            row = {
                'event_id': eid, 'et_date': x['_et_date'], 'fetched_at': x.get('fetched_at'),
                'home_abbr': x.get('home_abbr'), 'away_abbr': x.get('away_abbr'),
                'status_detail': x.get('status_detail'),
            }
            row.update(feat)
            key = (int(x['period']), float(x['sec_remaining']),
                   int(x['home_score']), int(x['away_score']))
            row['_key'] = key
            row['_raw_idx'] = len(seq)
            key_obs_count[key] += 1
            seq.append(row)

        # dedup keeping first occurrence (same as refill pass 1)
        seen = set()
        game_rows = []
        n_raw = len(rs)
        for i, row in enumerate(seq):
            key = row['_key']
            if key in seen:
                continue
            seen.add(key)
            base = {k: v for k, v in row.items() if not k.startswith('_')}
            base['obs_count'] = key_obs_count[key]
            # next captured in-state observation after this row
            if i + 1 < len(seq):
                nxt = seq[i + 1]
                base['next_exists'] = True
                base['next_lead_same'] = bool(base['lead_side'] is not None and
                                              nxt['lead_side'] == base['lead_side'])
                base['next_abs_margin'] = nxt['abs_margin']
                base['next_dt_s'] = _dt_seconds(base.get('fetched_at'), nxt.get('fetched_at'))
                base['next_clock_ok'] = bool(
                    base['next_dt_s'] is not None and 0 <= base['next_dt_s'] <= 120.0
                    and nxt['elapsed'] >= base['elapsed'])
            else:
                base['next_exists'] = False
                base['next_lead_same'] = False
                base['next_abs_margin'] = None
                base['next_dt_s'] = None
                base['next_clock_ok'] = False
            base['next_confirm_ok'] = bool(base['next_clock_ok'] and base['next_lead_same'])
            # P2-end lead flag (only meaningful for P3 rows)
            if int(base['period']) == 3:
                base['led_since_p2'] = bool(led_p2_end in ('home', 'away') and
                                            led_p2_end == base['lead_side'])
            else:
                base['led_since_p2'] = False
            base['led_p2_end'] = led_p2_end
            # outcome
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

        n_ded = len(game_rows)
        span = (max(x['elapsed'] for x in game_rows) - min(x['elapsed'] for x in game_rows)) if game_rows else 0.0
        max_period = max(x['period'] for x in game_rows) if game_rows else 0
        for x in game_rows:
            x['game_n_states'] = n_ded
            x['game_n_raw'] = n_raw
            x['game_clock_span'] = span
            x['game_max_period'] = max_period
        ded.extend(game_rows)

    return {'raw_in': raw_in, 'ded': ded, 'finals': finals,
            'bad': bad, 'date_mismatch': date_mismatch}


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
    # ---- new R2 filters ----
    if spec.get('min_sec_remaining') is not None:
        if r['sec_remaining'] < spec['min_sec_remaining']:
            return False
    if spec.get('min_quiet') is not None:
        q = r.get('quiet_age')
        if q is None or q < spec['min_quiet']:
            return False
    if spec.get('next_confirm'):
        na = r.get('next_abs_margin')
        if not r.get('next_confirm_ok') or na is None or na < mv:
            return False
    if spec.get('obs_ge2'):
        if (r.get('obs_count') or 0) < 2:
            return False
    if spec.get('lead_changes_max') is not None:
        lc = r.get('lead_changes')
        if lc is None or lc > spec['lead_changes_max']:
            return False
    if spec.get('led_since_p2') is not None:
        if bool(r.get('led_since_p2')) != bool(spec['led_since_p2']):
            return False
    if spec.get('min_game_states') is not None:
        if (r.get('game_n_states') or 0) < spec['min_game_states']:
            return False
    if spec.get('min_clock_span') is not None:
        if (r.get('game_clock_span') or 0) < spec['min_clock_span']:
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
