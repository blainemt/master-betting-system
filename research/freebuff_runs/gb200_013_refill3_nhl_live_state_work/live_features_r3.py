#!/usr/bin/env python3
"""Shared NHL live-state feature derivation + rule matcher for GB200-013 refill pass 3.

Keeps ALL refill pass-2 fields/behaviour (so prior rules can be re-scored and
validated) and adds NEW pass-3 dimensions:

  - peak-margin history detail (peak_margin, shrink_amt, peak_eq filters)
  - trailing/leading goal recency thresholds (trail_goal_age_eff, lead_goal_age_eff)
  - trailing/leading recent goal counts (trail_goals_300/600/1200)
  - last observed goal side (last_goal_by_trailer)
  - margin trajectory over 300s (margin_change_300, same_leader_300s)
  - time since the current lead last decreased (since_lead_decrease)
  - P3 history (p3_start_leader_same, p3_entry_margin, tied_in_p3,
    min_abs_margin_p3, both_scored_p3)
  - score context (leader_score, trailer_score)
  - two-snapshot forward confirmation (next2_confirm) and prior-snapshot
    confirmation (prev_confirm)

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
    """Tracks R2 features plus R3 history/momentum/P3-context features."""

    def __init__(self):
        # --- R2 state ---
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
        # --- R3 state ---
        self.goal_history_complete = True
        self.goal_events = []          # (elapsed, side)
        self.last_goal_elapsed = {'home': None, 'away': None}
        self.last_dec = {'home': None, 'away': None}
        self.p3_first_sec = None
        self.p3_start_known = False
        self.p3_entry_margin = None
        self.p3_entry_leader = None
        self.p3_min_abs = None
        self.p3_tied = False
        self.p3_goals = {'home': 0, 'away': 0}

    def update(self, period, sec_remaining, hs, as_):
        elapsed = game_elapsed(period, sec_remaining)
        if not self.started:
            self.goal_history_complete = bool(hs == 0 and as_ == 0)
            self.started = True
        else:
            dh = hs - self.prev_hs
            da = as_ - self.prev_as
            if dh > 0:
                for _ in range(int(dh)):
                    self.goal_events.append((elapsed, 'home'))
                self.last_goal_home = elapsed
                self.last_goal_elapsed['home'] = elapsed
                if period == 3:
                    self.p3_goals['home'] += int(dh)
            if da > 0:
                for _ in range(int(da)):
                    self.goal_events.append((elapsed, 'away'))
                self.last_goal_away = elapsed
                self.last_goal_elapsed['away'] = elapsed
                if period == 3:
                    self.p3_goals['away'] += int(da)

        m = hs - as_
        sign = 1 if m > 0 else (-1 if m < 0 else 0)
        prev_sign = self.prev_sign
        prev_abs = abs(self.prev_hs - self.prev_as) if self.prev_hs is not None else None
        if sign == 0:
            self.streak_start = None
            self.start_ge = {}
        else:
            if prev_sign != sign:
                if prev_sign != 0 and sign != 0:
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
            # track last time the leading side's margin decreased
            lead_side_now = 'home' if sign > 0 else 'away'
            if prev_sign == sign and prev_abs is not None and a < prev_abs:
                self.last_dec[lead_side_now] = elapsed
        if m > 0:
            self.max_margin_home = max(self.max_margin_home, m)
        else:
            self.max_margin_away = max(self.max_margin_away, -m)
        self.prev_sign = sign
        self.prev_hs = hs
        self.prev_as = as_

        # P3 history (only observed rows in P3)
        if period == 3:
            if self.p3_first_sec is None:
                self.p3_first_sec = sec_remaining
                self.p3_start_known = bool(sec_remaining >= 1100.0)
                self.p3_entry_margin = abs(m)
                self.p3_entry_leader = ('home' if sign > 0 else ('away' if sign < 0 else None))
            if self.p3_min_abs is None or abs(m) < self.p3_min_abs:
                self.p3_min_abs = abs(m)
            if m == 0:
                self.p3_tied = True

        lead_side = 'home' if sign > 0 else ('away' if sign < 0 else None)
        last_goal_any = None
        if self.last_goal_home is not None or self.last_goal_away is not None:
            last_goal_any = max([x for x in (self.last_goal_home, self.last_goal_away)
                                 if x is not None])
        out = {
            'period': period, 'sec_remaining': sec_remaining,
            'home_score': hs, 'away_score': as_, 'margin_home': m,
            'abs_margin': abs(m), 'lead_side': lead_side,
            'total': hs + as_, 'elapsed': elapsed,
            'lead_age': (elapsed - self.streak_start)
                        if (sign != 0 and self.streak_start is not None) else None,
            'sustain': {M: (elapsed - self.start_ge[M]) for M in self.start_ge},
            'peak_margin': (self.max_margin_home if sign > 0 else
                            (self.max_margin_away if sign < 0 else 0)),
            'was_behind': (self.was_behind_home if sign > 0 else
                           (self.was_behind_away if sign < 0 else None)),
            'lead_changes': self.lead_changes,
            'quiet_age': (elapsed - last_goal_any) if last_goal_any is not None else None,
            'goal_seen': last_goal_any is not None,
            'goal_history_complete': self.goal_history_complete,
        }
        if sign != 0:
            trail_side = 'away' if sign > 0 else 'home'
            trail_goal = self.last_goal_elapsed[trail_side]
            tage = (elapsed - trail_goal) if trail_goal is not None else None
            out['trailing_goal_age'] = tage
            out['trailing_recent'] = bool(tage is not None and tage <= 300.0)
            out['lead_shrank'] = bool(abs(m) < out['peak_margin'])
            out['shrink_amt'] = int(out['peak_margin'] - abs(m))
            out['leader_score'] = hs if sign > 0 else as_
            out['trailer_score'] = as_ if sign > 0 else hs
            lgoal = self.last_goal_elapsed[lead_side]
            lage = (elapsed - lgoal) if lgoal is not None else None
            out['leader_goal_age'] = lage
            if self.goal_history_complete:
                out['trail_goal_age_eff'] = tage if tage is not None else elapsed
                out['lead_goal_age_eff'] = lage if lage is not None else elapsed
            else:
                out['trail_goal_age_eff'] = None
                out['lead_goal_age_eff'] = None
            if self.goal_events:
                last_side = self.goal_events[-1][1]
                out['last_goal_by_trailer'] = bool(last_side == trail_side)
            else:
                out['last_goal_by_trailer'] = None
            # recent goal counts by side
            for W, key in ((300.0, '300'), (600.0, '600'), (1200.0, '1200')):
                ct = sum(1 for (t, s) in self.goal_events
                         if s == trail_side and elapsed - t <= W + 1e-9)
                cl = sum(1 for (t, s) in self.goal_events
                         if s == lead_side and elapsed - t <= W + 1e-9)
                out[f'trail_goals_{key}'] = ct
                if key in ('300', '600'):
                    out[f'lead_goals_{key}'] = cl
            # time since current lead last decreased (or lead established)
            if self.streak_start is not None:
                base = self.streak_start
                ld = self.last_dec[lead_side]
                if ld is not None and ld > base:
                    base = ld
                out['since_lead_decrease'] = elapsed - base
            else:
                out['since_lead_decrease'] = None
        else:
            out['trailing_goal_age'] = None
            out['trailing_recent'] = False
            out['lead_shrank'] = False
            out['shrink_amt'] = 0
            out['leader_score'] = None
            out['trailer_score'] = None
            out['leader_goal_age'] = None
            out['trail_goal_age_eff'] = None
            out['lead_goal_age_eff'] = None
            out['last_goal_by_trailer'] = None
            out['trail_goals_300'] = None
            out['trail_goals_600'] = None
            out['trail_goals_1200'] = None
            out['lead_goals_300'] = None
            out['lead_goals_600'] = None
            out['since_lead_decrease'] = None

        out['p3_start_known'] = self.p3_start_known
        out['p3_entry_margin'] = self.p3_entry_margin
        out['p3_entry_leader'] = self.p3_entry_leader
        out['p3_min_abs'] = self.p3_min_abs
        out['tied_in_p3'] = self.p3_tied
        out['both_scored_p3'] = (self.p3_goals['home'] > 0 and self.p3_goals['away'] > 0)
        out['p3_history_ok'] = bool(self.p3_start_known and self.goal_history_complete)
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


def annotate_sequence(seq, ts_list):
    """Attach sequence-context fields (prev/next/next2 confirm, 300s trajectory)."""
    n = len(seq)
    for i, r in enumerate(seq):
        # --- 300s trajectory ---
        target = r['elapsed'] - 300.0
        j = None
        for k in range(i - 1, -1, -1):
            if seq[k]['elapsed'] <= target + 1e-9:
                j = k
                break
            # sequence is chronological; if we hit earlier elapsed, safe to break only
            # when elapsed is monotonic. Keep scanning defensively.
        if j is not None:
            p = seq[j]
            same = bool(r.get('lead_side') is not None and
                        p.get('lead_side') == r.get('lead_side'))
            r['same_leader_300s'] = same
            r['margin_change_300'] = (r['abs_margin'] - p['abs_margin']) if same else None
        else:
            r['same_leader_300s'] = None
            r['margin_change_300'] = None
        # --- prev snapshot ---
        if i > 0:
            p = seq[i - 1]
            dt = ts_list[i] - ts_list[i - 1]
            r['prev_exists'] = True
            r['prev_lead_same'] = bool(r.get('lead_side') is not None and
                                       p.get('lead_side') == r.get('lead_side'))
            r['prev_abs_margin'] = p.get('abs_margin')
            r['prev_dt_s'] = dt
            r['prev_clock_ok'] = bool(dt is not None and 0 <= dt <= 120.0 and
                                      p['elapsed'] <= r['elapsed'])
        else:
            r['prev_exists'] = False
            r['prev_lead_same'] = False
            r['prev_abs_margin'] = None
            r['prev_dt_s'] = None
            r['prev_clock_ok'] = False
        r['prev_confirm_ok'] = bool(r['prev_clock_ok'] and r['prev_lead_same'])
        # --- next snapshot (R2-compatible) ---
        if i + 1 < n:
            nxt = seq[i + 1]
            dt = ts_list[i + 1] - ts_list[i]
            r['next_exists'] = True
            r['next_lead_same'] = bool(r.get('lead_side') is not None and
                                       nxt.get('lead_side') == r.get('lead_side'))
            r['next_abs_margin'] = nxt.get('abs_margin')
            r['next_dt_s'] = dt
            r['next_clock_ok'] = bool(dt is not None and 0 <= dt <= 120.0 and
                                      nxt['elapsed'] >= r['elapsed'])
        else:
            r['next_exists'] = False
            r['next_lead_same'] = False
            r['next_abs_margin'] = None
            r['next_dt_s'] = None
            r['next_clock_ok'] = False
        r['next_confirm_ok'] = bool(r['next_clock_ok'] and r['next_lead_same'])
        # --- next two snapshots ---
        if i + 2 < n:
            n1, n2 = seq[i + 1], seq[i + 2]
            dt1 = ts_list[i + 1] - ts_list[i]
            dt2 = ts_list[i + 2] - ts_list[i + 1]
            clock_ok = bool(dt1 is not None and dt2 is not None and
                            0 <= dt1 <= 120.0 and 0 <= dt2 <= 120.0 and
                            n1['elapsed'] >= r['elapsed'] and
                            n2['elapsed'] >= n1['elapsed'])
            lead_same = bool(r.get('lead_side') is not None and
                             n1.get('lead_side') == r.get('lead_side') and
                             n2.get('lead_side') == r.get('lead_side'))
            r['next2_exists'] = True
            r['next2_lead_same'] = lead_same
            r['next2_abs_margin'] = min(n1.get('abs_margin'), n2.get('abs_margin'))
            r['next2_clock_ok'] = clock_ok
        else:
            r['next2_exists'] = False
            r['next2_lead_same'] = False
            r['next2_abs_margin'] = None
            r['next2_clock_ok'] = False
        r['next2_confirm_ok'] = bool(r['next2_clock_ok'] and r['next2_lead_same'])


def load_states(paths, min_date=None, max_date=None):
    """Load NHL in-play states, derive R3 features, dedup identical state keys."""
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
        rs.sort(key=lambda x: (x.get('fetched_at') or '', x.get('period') or 0,
                               -(x.get('sec_remaining') or 0)))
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
        ts_list = []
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
            try:
                dtv = datetime.fromisoformat((x.get('fetched_at') or '').replace('Z', '+00:00')).timestamp()
            except Exception:
                dtv = row['elapsed']
            ts_list.append(dtv)

        # sequence context on raw observations (pre-dedup)
        annotate_sequence(seq, ts_list)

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
            # P3 start / P2-end flags
            if int(base['period']) == 3:
                base['led_since_p2'] = bool(led_p2_end in ('home', 'away') and
                                            led_p2_end == base['lead_side'])
            else:
                base['led_since_p2'] = False
            base['led_p2_end'] = led_p2_end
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
    # ---- R2 filters ----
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
    # ---- R3 new filters ----
    if spec.get('peak_min') is not None and (r.get('peak_margin') or 0) < spec['peak_min']:
        return False
    if spec.get('peak_max') is not None and (r.get('peak_margin') or 0) > spec['peak_max']:
        return False
    if spec.get('peak_eq') is not None and (r.get('peak_margin') or 0) != spec['peak_eq']:
        return False
    if spec.get('min_trail_goal_age') is not None:
        v = r.get('trail_goal_age_eff')
        if v is None or v < spec['min_trail_goal_age']:
            return False
    if spec.get('max_trail_goal_age') is not None:
        v = r.get('trail_goal_age_eff')
        if v is None or v > spec['max_trail_goal_age']:
            return False
    if spec.get('min_lead_goal_age') is not None:
        v = r.get('lead_goal_age_eff')
        if v is None or v < spec['min_lead_goal_age']:
            return False
    if spec.get('max_lead_goal_age') is not None:
        v = r.get('lead_goal_age_eff')
        if v is None or v > spec['max_lead_goal_age']:
            return False
    if spec.get('last_goal_by_trailer') is not None:
        v = r.get('last_goal_by_trailer')
        if v is None or bool(v) != bool(spec['last_goal_by_trailer']):
            return False
    for key in ('trail_goals_300', 'trail_goals_600', 'trail_goals_1200',
                'lead_goals_300', 'lead_goals_600'):
        mn = spec.get(key + '_min')
        mx = spec.get(key + '_max')
        if mn is not None or mx is not None:
            v = r.get(key)
            if v is None or not r.get('goal_history_complete'):
                return False
            if mn is not None and v < mn:
                return False
            if mx is not None and v > mx:
                return False
    if spec.get('margin_change_300_min') is not None:
        v = r.get('margin_change_300')
        if v is None or v < spec['margin_change_300_min']:
            return False
    if spec.get('margin_change_300_max') is not None:
        v = r.get('margin_change_300')
        if v is None or v > spec['margin_change_300_max']:
            return False
    if spec.get('same_leader_300s') is not None:
        v = r.get('same_leader_300s')
        if v is None or bool(v) != bool(spec['same_leader_300s']):
            return False
    if spec.get('min_since_lead_decrease') is not None:
        v = r.get('since_lead_decrease')
        if v is None or v < spec['min_since_lead_decrease']:
            return False
    if spec.get('max_since_lead_decrease') is not None:
        v = r.get('since_lead_decrease')
        if v is None or v > spec['max_since_lead_decrease']:
            return False
    if spec.get('min_abs_margin_p3_min') is not None:
        v = r.get('p3_min_abs')
        if not r.get('p3_start_known') or v is None or v < spec['min_abs_margin_p3_min']:
            return False
    if spec.get('tied_in_p3') is not None:
        if not r.get('p3_start_known'):
            return False
        if bool(r.get('tied_in_p3')) != bool(spec['tied_in_p3']):
            return False
    if spec.get('p3_start_leader_same') is not None:
        if not r.get('p3_start_known') or r.get('p3_entry_leader') is None:
            return False
        same = bool(r.get('p3_entry_leader') == r.get('lead_side'))
        if same != bool(spec['p3_start_leader_same']):
            return False
    if spec.get('p3_entry_margin_min') is not None:
        v = r.get('p3_entry_margin')
        if not r.get('p3_start_known') or v is None or v < spec['p3_entry_margin_min']:
            return False
    if spec.get('both_scored_p3') is not None:
        if not r.get('p3_history_ok'):
            return False
        if bool(r.get('both_scored_p3')) != bool(spec['both_scored_p3']):
            return False
    if spec.get('leader_score_min') is not None:
        v = r.get('leader_score')
        if v is None or v < spec['leader_score_min']:
            return False
    if spec.get('leader_score_max') is not None:
        v = r.get('leader_score')
        if v is None or v > spec['leader_score_max']:
            return False
    if spec.get('trailer_score_min') is not None:
        v = r.get('trailer_score')
        if v is None or v < spec['trailer_score_min']:
            return False
    if spec.get('trailer_score_max') is not None:
        v = r.get('trailer_score')
        if v is None or v > spec['trailer_score_max']:
            return False
    if spec.get('next2_confirm'):
        na = r.get('next2_abs_margin')
        if not r.get('next2_confirm_ok') or na is None or na < mv:
            return False
    if spec.get('prev_confirm'):
        pa = r.get('prev_abs_margin')
        if not r.get('prev_confirm_ok') or pa is None or pa < mv:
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
