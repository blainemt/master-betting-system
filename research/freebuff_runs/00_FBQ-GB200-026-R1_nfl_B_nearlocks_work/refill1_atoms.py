#!/usr/bin/env python3
"""GB200-026-R1 NFL B_nearlocks refill pass 1: shared atom definitions.

NFL only. All atoms use pregame/posted information only. NaN comparisons are
False. Derived ticket/game/slate features are computed inside each split from
pregame fields (ticket membership, prices, placement date, game date, tags).
"""
import re
import pandas as pd
import numpy as np

MONTHS = {'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MAY': 5, 'JUN': 6,
          'JUL': 7, 'AUG': 8, 'SEP': 9, 'OCT': 10, 'NOV': 11, 'DEC': 12}


def game_date_from_key(k):
    m = re.match(r'^(\d{2})([A-Z]{3})(\d{2})', str(k))
    if not m:
        return None
    return f"20{m.group(1)}-{MONTHS[m.group(2)]:02d}-{int(m.group(3)):02d}"


def prepare_real(df):
    """Add derived pregame features to an NFL split. Does not use outcomes."""
    d = df.copy()
    d['_hi90'] = (d['price'] >= 0.90).astype(float)
    d['_hi95'] = (d['price'] >= 0.95).astype(int)
    g = d.groupby('ticket')
    d['ticket_n_legs'] = g['ticket'].transform('size')
    d['ticket_n_games'] = g['game_key'].transform('nunique')
    d['ticket_mean_price'] = g['price'].transform('mean')
    d['ticket_max_price'] = g['price'].transform('max')
    d['ticket_share_high'] = g['_hi90'].transform('mean')
    d['ticket_n_high95'] = g['_hi95'].transform('sum')
    d['ticket_other_high95'] = (d['ticket_n_high95'] - d['_hi95']) >= 1
    d['game_n_legs'] = d.groupby('game_key')['game_key'].transform('size')
    d['game_n_high95'] = d.groupby('game_key')['_hi95'].transform('sum')
    d['game_other_high95'] = (d['game_n_high95'] - d['_hi95']) >= 1
    d['slate_n_legs'] = d.groupby('placed_date')['placed_date'].transform('size')
    gd = d['game_key'].map(game_date_from_key)
    d['game_date'] = gd
    d['days_before_game'] = (pd.to_datetime(gd, errors='coerce') -
                             pd.to_datetime(d['placed_date'], errors='coerce')).dt.days
    tag = d['tag'].fillna('').astype(str)
    d['tag_present'] = d['tag'].notna()
    d['tag_has_PROT'] = tag.str.contains('PROT', case=False)
    d['tag_has_LIVE'] = tag.str.contains('LIVE', case=False)
    d['tag_has_LOCK'] = tag.str.contains('LOCK', case=False)
    d['tag_has_1000'] = tag.str.contains('1000')
    d['tag_has_90'] = tag.str.contains('_90')
    d['tag_has_85'] = tag.str.contains('_85')
    d['live_missing'] = d['live'].isna()
    d['live_known'] = d['live'].notna()
    d['lead_missing'] = d['lead_h'].isna()
    d['model_p_missing'] = d['model_p'].isna()
    d['cal_p_missing'] = d['cal_p'].isna()
    d['injury_missing'] = d['injury_status'].isna()
    d['model_and_cal_present'] = d['model_p'].notna() & d['cal_p'].notna()
    return d


# Prior pass-0 atoms (copied from prior rules_nfl.py) + new refill atoms.
PRIOR_ATOMS = {
    'price>=0.80': lambda d: d['price'] >= 0.80,
    'price>=0.85': lambda d: d['price'] >= 0.85,
    'price>=0.90': lambda d: d['price'] >= 0.90,
    'price>=0.93': lambda d: d['price'] >= 0.93,
    'price>=0.95': lambda d: d['price'] >= 0.95,
    'price>=0.96': lambda d: d['price'] >= 0.96,
    'price>=0.97': lambda d: d['price'] >= 0.97,
    'price>=0.98': lambda d: d['price'] >= 0.98,
    'price>=0.99': lambda d: d['price'] >= 0.99,
    'price_band[0.80,0.85)': lambda d: (d['price'] >= 0.80) & (d['price'] < 0.85),
    'price_band[0.85,0.90)': lambda d: (d['price'] >= 0.85) & (d['price'] < 0.90),
    'price_band[0.90,0.95)': lambda d: (d['price'] >= 0.90) & (d['price'] < 0.95),
    'price_band[0.95,0.97)': lambda d: (d['price'] >= 0.95) & (d['price'] < 0.97),
    'price_band[0.97,0.98)': lambda d: (d['price'] >= 0.97) & (d['price'] < 0.98),
    'price_band[0.98,0.99)': lambda d: (d['price'] >= 0.98) & (d['price'] < 0.99),
    'price_band[0.99,1.0]': lambda d: d['price'] >= 0.99,
    'mtype=prop_passyds': lambda d: d['mtype'] == 'prop_passyds',
    'mtype=prop_rec': lambda d: d['mtype'] == 'prop_rec',
    'mtype=prop_recyds': lambda d: d['mtype'] == 'prop_recyds',
    'mtype=prop_rshyds': lambda d: d['mtype'] == 'prop_rshyds',
    'mtype=prop_td': lambda d: d['mtype'] == 'prop_td',
    'mtype=prop_passtds': lambda d: d['mtype'] == 'prop_passtds',
    'mtype=spread': lambda d: d['mtype'] == 'spread',
    'mtype=total': lambda d: d['mtype'] == 'total',
    'mtype=team_total': lambda d: d['mtype'] == 'team_total',
    'mtype=moneyline': lambda d: d['mtype'] == 'moneyline',
    'mtype=props': lambda d: d['mtype'].astype(str).str.startswith('prop_'),
    'mtype=game_lines': lambda d: d['mtype'].isin(['spread', 'total', 'team_total', 'moneyline']),
    'mtype2=alt_spread': lambda d: d['mtype2'] == 'alt_spread',
    'prop_recyds_no': lambda d: (d['mtype'] == 'prop_recyds') & (d['side'] == 'no'),
    'not_prop_recyds_no': lambda d: ~((d['mtype'] == 'prop_recyds') & (d['side'] == 'no')),
    'side=yes': lambda d: d['side'] == 'yes',
    'side=no': lambda d: d['side'] == 'no',
    'live=False': lambda d: d['live'] == False,  # noqa: E712
    'live=True': lambda d: d['live'] == True,  # noqa: E712
    'prot=True': lambda d: d['prot'] == True,  # noqa: E712
    'prot=False': lambda d: d['prot'] == False,  # noqa: E712
    'lead_h<0': lambda d: d['lead_h'] < 0,
    'lead_h<1': lambda d: d['lead_h'] < 1,
    'lead_h<3': lambda d: d['lead_h'] < 3,
    'lead_h>=3': lambda d: d['lead_h'] >= 3,
    'lead_h>=8': lambda d: d['lead_h'] >= 8,
    'lead_h>=12': lambda d: d['lead_h'] >= 12,
    'n_tickets>=2': lambda d: d['n_tickets'] >= 2,
    'n_tickets>=3': lambda d: d['n_tickets'] >= 3,
    'n_tickets>=5': lambda d: d['n_tickets'] >= 5,
    'injury_status=Active': lambda d: d['injury_status'] == 'Active',
    'model_p>=0.85': lambda d: d['model_p'] >= 0.85,
    'model_p>=0.90': lambda d: d['model_p'] >= 0.90,
    'model_p>=0.95': lambda d: d['model_p'] >= 0.95,
    'model_p>=0.97': lambda d: d['model_p'] >= 0.97,
    'model_p>=0.98': lambda d: d['model_p'] >= 0.98,
    'model_p>=price': lambda d: d['model_p'] >= d['price'],
    'model_p-price>=0.03': lambda d: (d['model_p'] - d['price']) >= 0.03,
    'model_p<price': lambda d: d['model_p'] < d['price'],
    'model_p<price-0.05': lambda d: (d['model_p'] - d['price']) < -0.05,
    'cal_p>=0.85': lambda d: d['cal_p'] >= 0.85,
    'cal_p>=0.90': lambda d: d['cal_p'] >= 0.90,
    'cal_p>=0.95': lambda d: d['cal_p'] >= 0.95,
    'cal_p>=0.97': lambda d: d['cal_p'] >= 0.97,
    'cal_p>=0.98': lambda d: d['cal_p'] >= 0.98,
    'cal_p>=price': lambda d: d['cal_p'] >= d['price'],
    'cal_p<price': lambda d: d['cal_p'] < d['price'],
}

NEW_ATOMS = {
    # price bands / exact near-lock levels
    'price_band[0.90,0.93)': lambda d: (d['price'] >= 0.90) & (d['price'] < 0.93),
    'price_band[0.93,0.95)': lambda d: (d['price'] >= 0.93) & (d['price'] < 0.95),
    'price_band[0.85,0.88)': lambda d: (d['price'] >= 0.85) & (d['price'] < 0.88),
    'price_band[0.97,0.99)': lambda d: (d['price'] >= 0.97) & (d['price'] < 0.99),
    'price_band[0.95,0.99)': lambda d: (d['price'] >= 0.95) & (d['price'] < 0.99),
    'price==0.97': lambda d: d['price'] == 0.97,
    'price==0.98': lambda d: d['price'] == 0.98,
    'price==0.99': lambda d: d['price'] == 0.99,
    # market types not previously atomized
    'mtype2=spread': lambda d: d['mtype2'] == 'spread',
    'mtype=prop_passcomp': lambda d: d['mtype'] == 'prop_passcomp',
    'mtype2=prop_passcomp': lambda d: d['mtype2'] == 'prop_passcomp',
    # missingness / field-availability indicators
    'live_missing': lambda d: d['live_missing'],
    'live_known': lambda d: d['live_known'],
    'lead_missing': lambda d: d['lead_missing'],
    'model_p_missing': lambda d: d['model_p_missing'],
    'cal_p_missing': lambda d: d['cal_p_missing'],
    'injury_missing': lambda d: d['injury_missing'],
    'injury_status=Not listed': lambda d: d['injury_status'] == 'Not listed',
    'model_and_cal_present': lambda d: d['model_and_cal_present'],
    # model/cal gap thresholds not previously atomized
    'model_p>=0.99': lambda d: d['model_p'] >= 0.99,
    'model_p-price>=0.05': lambda d: (d['model_p'] - d['price']) >= 0.05,
    'model_p-price>=0.10': lambda d: (d['model_p'] - d['price']) >= 0.10,
    'model_p-price<=-0.10': lambda d: (d['model_p'] - d['price']) <= -0.10,
    'cal_p-price>=0.05': lambda d: (d['cal_p'] - d['price']) >= 0.05,
    'cal_p-price>=0.10': lambda d: (d['cal_p'] - d['price']) >= 0.10,
    'cal_p-price<=-0.05': lambda d: (d['cal_p'] - d['price']) <= -0.05,
    # ticket / game / slate structure (pregame-known within split)
    'ticket_n_legs>=2': lambda d: d['ticket_n_legs'] >= 2,
    'ticket_n_legs>=5': lambda d: d['ticket_n_legs'] >= 5,
    'ticket_n_legs>=10': lambda d: d['ticket_n_legs'] >= 10,
    'ticket_n_legs>=20': lambda d: d['ticket_n_legs'] >= 20,
    'ticket_n_games>=2': lambda d: d['ticket_n_games'] >= 2,
    'ticket_n_games>=3': lambda d: d['ticket_n_games'] >= 3,
    'ticket_mean_price>=0.85': lambda d: d['ticket_mean_price'] >= 0.85,
    'ticket_share_high>=0.5': lambda d: d['ticket_share_high'] >= 0.5,
    'ticket_max_price>=0.95': lambda d: d['ticket_max_price'] >= 0.95,
    'ticket_other_high95': lambda d: d['ticket_other_high95'],
    'game_n_legs>=10': lambda d: d['game_n_legs'] >= 10,
    'game_n_legs>=25': lambda d: d['game_n_legs'] >= 25,
    'game_n_legs>=50': lambda d: d['game_n_legs'] >= 50,
    'game_other_high95': lambda d: d['game_other_high95'],
    'slate_n_legs>=50': lambda d: d['slate_n_legs'] >= 50,
    'slate_n_legs>=100': lambda d: d['slate_n_legs'] >= 100,
    # placement timing from placed_date vs game_key date
    'days_before_game==0': lambda d: d['days_before_game'] == 0,
    'days_before_game>=1': lambda d: d['days_before_game'] >= 1,
    'days_before_game>=2': lambda d: d['days_before_game'] >= 2,
    'days_before_game>=3': lambda d: d['days_before_game'] >= 3,
    # tag metadata (availability / strategy labels)
    'tag_present': lambda d: d['tag_present'],
    'tag_has_PROT': lambda d: d['tag_has_PROT'],
    'tag_has_LIVE': lambda d: d['tag_has_LIVE'],
    'tag_has_LOCK': lambda d: d['tag_has_LOCK'],
    'tag_has_1000': lambda d: d['tag_has_1000'],
    'tag_has_90': lambda d: d['tag_has_90'],
    'tag_has_85': lambda d: d['tag_has_85'],
    # ticket multiplicity not previously atomized
    'n_tickets>=10': lambda d: d['n_tickets'] >= 10,
    'n_tickets==1': lambda d: d['n_tickets'] == 1,
}

REAL_ATOMS = {**PRIOR_ATOMS, **NEW_ATOMS}


def mask_for(df, rule):
    """Evaluate a rule string made of atomic names joined by ' & '."""
    parts = [p.strip() for p in rule.split(' & ')]
    m = pd.Series(True, index=df.index)
    for p in parts:
        if p not in REAL_ATOMS:
            raise KeyError(f'unknown atom: {p!r}')
        m = m & REAL_ATOMS[p](df).fillna(False)
    return m


# ------------------------- live states (NFL) -------------------------
LIVE_DYNAMIC_ATOMS = {
    'never_trailed': lambda d: d['trailed_by_max_current'] <= 0,
    'trailed_>=7': lambda d: d['trailed_by_max_current'] >= 7,
    'trailed_>=10': lambda d: d['trailed_by_max_current'] >= 10,
    'lead_streak>=120': lambda d: d['lead_streak_sec'] >= 120,
    'lead_streak>=300': lambda d: d['lead_streak_sec'] >= 300,
    'lead_streak>=600': lambda d: d['lead_streak_sec'] >= 600,
    'lead_changes==0': lambda d: d['lead_changed_count'] <= 0,
    'q4_min_lead>=3': lambda d: d['q4_min_lead_current'] >= 3,
    'q4_min_lead>=7': lambda d: d['q4_min_lead_current'] >= 7,
    'q4_min_lead>=10': lambda d: d['q4_min_lead_current'] >= 10,
    'q4_lead_at_start>=3': lambda d: d['q4_lead_at_start_abs'] >= 3,
    'q4_lead_at_start>=7': lambda d: d['q4_lead_at_start_abs'] >= 7,
    'max_lead>=2x_current': lambda d: d['max_lead_current'] >= 2 * d['abs_margin'],
}


def apply_live_rule(df, spec):
    """spec = dict(scope, margin_min, sec_max, dyn_atom)."""
    scope = spec['scope']
    m = pd.Series(True, index=df.index)
    if scope == 'Q1':
        m &= df['period'] == 1
        col = 'period_clock'
    elif scope == 'Q2':
        m &= df['period'] == 2
        col = 'period_clock'
    elif scope == 'Q3':
        m &= df['period'] == 3
        col = 'period_clock'
    elif scope == 'Q4':
        m &= df['period'] == 4
        col = 'period_clock'
    elif scope == 'Q4_OT':
        m &= df['period'] >= 4
        col = 'period_clock'
    elif scope == 'H1':
        m &= df['period'] <= 2
        col = 'rem_half'
    elif scope == 'H2':
        m &= df['period'] >= 3
        col = 'reg_clock'
    else:
        raise KeyError(scope)
    m &= df['abs_margin'] >= spec['margin_min']
    if spec.get('sec_max') is not None:
        m &= df[col] <= spec['sec_max']
    dyn = spec['dyn_atom']
    m &= LIVE_DYNAMIC_ATOMS[dyn](df).fillna(False)
    return m


def build_live_panel_from_rows(raw_rows, finals):
    """Build deduped non-tied NFL state panel with lead-dynamics features.

    raw_rows: iterable of dicts with league=='nfl', non-final status in,
    non-null scores/period/sec_remaining, fetched_at, start_utc, event_id.
    ET slate date is converted from start_utc via America/New_York.
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo
    ET = ZoneInfo('America/New_York')

    def et_date(start_utc):
        return datetime.fromisoformat(str(start_utc).replace('Z', '+00:00')).astimezone(ET).strftime('%Y-%m-%d')

    # dedupe exact repeated state snapshots within event; keep earliest fetched_at
    seen = set()
    ded = []
    for r in sorted(raw_rows, key=lambda x: (str(x.get('event_id')), str(x.get('fetched_at')))):
        e = str(r['event_id'])
        hs, aw = int(r['home_score']), int(r['away_score'])
        per = int(r['period'])
        sec = float(r['sec_remaining'])
        key = (e, per, sec, hs, aw)
        if key in seen:
            continue
        seen.add(key)
        r = dict(r)
        r['event_id'] = e
        r['et_date'] = et_date(r.get('start_utc'))
        r['fetched_dt'] = pd.to_datetime(str(r.get('fetched_at')), utc=True, errors='coerce')
        ded.append(r)

    ded.sort(key=lambda x: (x['event_id'], str(x.get('fetched_at'))))
    out = []
    state = {}
    for r in ded:
        e = r['event_id']
        hs, aw = int(r['home_score']), int(r['away_score'])
        mh = hs - aw
        per = int(r['period'])
        sec = float(r['sec_remaining'])
        leader = 'home' if mh > 0 else ('away' if mh < 0 else '')
        abs_margin = abs(mh)
        if per <= 4:
            period_clock = max(0.0, sec - 900.0 * (4 - per))
            reg_clock = sec
        else:
            period_clock = max(0.0, sec)
            reg_clock = 0.0
        rem_half = max(0.0, sec - 1800.0) if per <= 2 else 0.0
        st = state.get(e)
        if st is None:
            st = {
                'prev_leader': '', 'lead_changed_count': 0,
                'streak_start': r['fetched_dt'],
                'min_margin_home': mh, 'min_margin_away': -mh,
                'max_margin_home': mh, 'max_margin_away': -mh,
                'ever_neg_home': mh < 0, 'ever_neg_away': -mh < 0,
                'q4_started': False, 'q4_lead_side': '', 'q4_lead_abs': None,
                'q4_min_home': None, 'q4_min_away': None,
            }
            state[e] = st
        else:
            # update lead changes and streak
            if leader != st['prev_leader'] and leader != '':
                st['lead_changed_count'] += 1
                st['streak_start'] = r['fetched_dt']
            # history margin extrema (all snapshots)
            st['min_margin_home'] = min(st['min_margin_home'], mh)
            st['min_margin_away'] = min(st['min_margin_away'], -mh)
            st['max_margin_home'] = max(st['max_margin_home'], mh)
            st['max_margin_away'] = max(st['max_margin_away'], -mh)
            st['ever_neg_home'] = st['ever_neg_home'] or (mh < 0)
            st['ever_neg_away'] = st['ever_neg_away'] or (mh > 0)
            # Q4 tracking
            if per >= 4:
                if not st['q4_started']:
                    st['q4_started'] = True
                    st['q4_lead_side'] = leader
                    st['q4_lead_abs'] = abs_margin
                for side, margin in (('home', mh), ('away', -mh)):
                    key = 'q4_min_home' if side == 'home' else 'q4_min_away'
                    if st[key] is None:
                        st[key] = margin
                    else:
                        st[key] = min(st[key], margin)
        # features for current state
        if leader == 'home':
            trailed_by = max(0, -st['min_margin_home'])
            max_lead_current = st['max_margin_home']
            q4_min_lead_current = st['q4_min_home'] if st['q4_min_home'] is not None else mh
        elif leader == 'away':
            trailed_by = max(0, -st['min_margin_away'])
            max_lead_current = st['max_margin_away']
            q4_min_lead_current = st['q4_min_away'] if st['q4_min_away'] is not None else -mh
        else:
            trailed_by = 0
            max_lead_current = 0
            q4_min_lead_current = 0
        try:
            streak_sec = (r['fetched_dt'] - st['streak_start']).total_seconds()
            if pd.isna(streak_sec) or streak_sec < 0:
                streak_sec = 0.0
        except Exception:
            streak_sec = 0.0
        q4_lead_abs = st['q4_lead_abs'] if st['q4_lead_abs'] is not None else 0
        # only use q4 lead at start if current leader was Q4-start leader
        q4_start_same_leader = (st['q4_lead_side'] == leader and leader != '')
        y = None
        if e in finals:
            fh, fa = finals[e]
            winner = 'home' if fh > fa else ('away' if fa > fh else '')
            if leader != '' and winner != '':
                y = 1 if leader == winner else 0
        grp = 'discovery' if r['et_date'] <= '2026-12-27' else 'holdout'
        out.append({
            'event_id': e, 'et_date': r['et_date'], 'fetched_at': str(r.get('fetched_at')),
            'period': per, 'sec_remaining': sec, 'period_clock': period_clock,
            'reg_clock': reg_clock, 'rem_half': rem_half,
            'home_score': hs, 'away_score': aw, 'abs_margin': abs_margin,
            'leader': leader, 'y': (-1 if y is None else int(y)),
            'lead_changed_count': st['lead_changed_count'],
            'lead_streak_sec': round(streak_sec, 3),
            'trailed_by_max_current': trailed_by,
            'max_lead_current': max_lead_current,
            'q4_min_lead_current': q4_min_lead_current,
            'q4_lead_at_start_abs': q4_lead_abs if q4_start_same_leader else -1,
            'q4_lead_at_start_side': st['q4_lead_side'],
            'split': grp,
        })
        st['prev_leader'] = leader
    return pd.DataFrame(out)
