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


# =====================================================================
# R2 additions (refill pass 2): new atoms + prepared features
# =====================================================================
def prepare_real2(df):
    """R1 prepare_real plus extra pregame-derived structure fields (R2)."""
    d = prepare_real(df)
    g = d.groupby('ticket')
    d['ticket_min_price'] = g['price'].transform('min')
    d['ticket_all_ge_0.85'] = d['ticket_min_price'] >= 0.85
    d['ticket_all_ge_0.90'] = d['ticket_min_price'] >= 0.90
    d['game_share_high95'] = d['game_n_high95'] / d['game_n_legs'].clip(lower=1)
    d['slate_n_games'] = d.groupby('placed_date')['game_key'].transform('nunique')
    d['slate_n_high95'] = d.groupby('placed_date')['_hi95'].transform('sum')
    d['slate_n_tickets'] = d.groupby('placed_date')['ticket'].transform('nunique')
    d['placed_weekday'] = pd.to_datetime(d['placed_date'], errors='coerce').dt.dayofweek
    d['placed_is_weekend'] = d['placed_weekday'] >= 5
    d['placed_is_sunday'] = d['placed_weekday'] == 6
    ser = d['series'].fillna('').astype(str)
    d['series_prot'] = ser.str.contains('PROT')
    d['model_minus_cal'] = d['model_p'] - d['cal_p']
    d['cal_minus_price'] = d['cal_p'] - d['price']
    d['model_minus_price'] = d['model_p'] - d['price']
    return d


REAL2_NEW_ATOMS = {
    # price bands / exact prices not atomized in pass 0 or R1
    'price_band[0.80,0.85)': lambda d: (d['price'] >= 0.80) & (d['price'] < 0.85),
    'price_band[0.80,0.95)': lambda d: (d['price'] >= 0.80) & (d['price'] < 0.95),
    'price_band[0.85,0.87)': lambda d: (d['price'] >= 0.85) & (d['price'] < 0.87),
    'price_band[0.87,0.89)': lambda d: (d['price'] >= 0.87) & (d['price'] < 0.89),
    'price_band[0.89,0.91)': lambda d: (d['price'] >= 0.89) & (d['price'] < 0.91),
    'price_band[0.91,0.93)': lambda d: (d['price'] >= 0.91) & (d['price'] < 0.93),
    'price_band[0.93,0.95)': lambda d: (d['price'] >= 0.93) & (d['price'] < 0.95),
    'price_band[0.94,0.96)': lambda d: (d['price'] >= 0.94) & (d['price'] < 0.96),
    'price_band[0.95,0.96)': lambda d: (d['price'] >= 0.95) & (d['price'] < 0.96),
    'price_band[0.96,0.97)': lambda d: (d['price'] >= 0.96) & (d['price'] < 0.97),
    'price_band[0.96,0.98)': lambda d: (d['price'] >= 0.96) & (d['price'] < 0.98),
    'price_band[0.98,0.99)': lambda d: (d['price'] >= 0.98) & (d['price'] < 0.99),
    'price==0.90': lambda d: d['price'] == 0.90,
    'price==0.91': lambda d: d['price'] == 0.91,
    'price==0.92': lambda d: d['price'] == 0.92,
    'price==0.93': lambda d: d['price'] == 0.93,
    'price==0.94': lambda d: d['price'] == 0.94,
    'price==0.95': lambda d: d['price'] == 0.95,
    'price==0.96': lambda d: d['price'] == 0.96,
    # series / PROT ticker families (new granularity vs mtype)
    'series=KXNFLRECYDS': lambda d: d['series'] == 'KXNFLRECYDS',
    'series=KXNFLRECYDSPROT': lambda d: d['series'] == 'KXNFLRECYDSPROT',
    'series=KXNFLTD': lambda d: d['series'] == 'KXNFLTD',
    'series=KXNFLRSHYDS': lambda d: d['series'] == 'KXNFLRSHYDS',
    'series=KXNFLREC': lambda d: d['series'] == 'KXNFLREC',
    'series=KXNFLPASSYDS': lambda d: d['series'] == 'KXNFLPASSYDS',
    'series=KXNFLRECPROT': lambda d: d['series'] == 'KXNFLRECPROT',
    'series=KXNFLSPREAD': lambda d: d['series'] == 'KXNFLSPREAD',
    'series=KXNFLTEAMTOTAL': lambda d: d['series'] == 'KXNFLTEAMTOTAL',
    'series=KXNFLTOTAL': lambda d: d['series'] == 'KXNFLTOTAL',
    'series=KXNFLGAME': lambda d: d['series'] == 'KXNFLGAME',
    'series=KXNFLRSHYDSPROT': lambda d: d['series'] == 'KXNFLRSHYDSPROT',
    'series=KXNFLPASSYDSPROT': lambda d: d['series'] == 'KXNFLPASSYDSPROT',
    'series_contains_PROT': lambda d: d['series_prot'],
    # tag metadata labels (non-date-coded)
    'tag_has_BIG': lambda d: d['tag'].fillna('').astype(str).str.contains('BIG', case=False),
    'tag_has_YN': lambda d: d['tag'].fillna('').astype(str).str.contains('YN', case=False),
    'tag_has_250X': lambda d: d['tag'].fillna('').astype(str).str.contains('250X', case=False),
    'tag_has_1000X': lambda d: d['tag'].fillna('').astype(str).str.contains('1000X', case=False),
    'tag_has_P90': lambda d: d['tag'].fillna('').astype(str).str.contains('P90', case=False),
    'tag_has_P80': lambda d: d['tag'].fillna('').astype(str).str.contains('P80', case=False),
    'tag_has_NFL': lambda d: d['tag'].fillna('').astype(str).str.contains('NFL', case=False),
    'tag_has_50': lambda d: d['tag'].fillna('').astype(str).str.contains('_50', case=False),
    'tag_has_TD': lambda d: d['tag'].fillna('').astype(str).str.contains('TD', case=False),
    # model / calibration agreement and bands
    'model_p>=cal_p': lambda d: d['model_p'] >= d['cal_p'],
    'model_p-cal_p>=0.05': lambda d: d['model_minus_cal'] >= 0.05,
    'model_p-cal_p>=0.10': lambda d: d['model_minus_cal'] >= 0.10,
    'cal_p-model_p>=0.05': lambda d: (d['cal_p'] - d['model_p']) >= 0.05,
    'model_p_band[0.80,0.90)': lambda d: (d['model_p'] >= 0.80) & (d['model_p'] < 0.90),
    'model_p_band[0.90,0.95)': lambda d: (d['model_p'] >= 0.90) & (d['model_p'] < 0.95),
    'model_p_band[0.95,0.98)': lambda d: (d['model_p'] >= 0.95) & (d['model_p'] < 0.98),
    'cal_p_band[0.80,0.85)': lambda d: (d['cal_p'] >= 0.80) & (d['cal_p'] < 0.85),
    'cal_p_band[0.85,0.90)': lambda d: (d['cal_p'] >= 0.85) & (d['cal_p'] < 0.90),
    'cal_p_band[0.90,0.95)': lambda d: (d['cal_p'] >= 0.90) & (d['cal_p'] < 0.95),
    'both_model_cal_ge_90': lambda d: (d['model_p'] >= 0.90) & (d['cal_p'] >= 0.90),
    'both_model_cal_ge_85': lambda d: (d['model_p'] >= 0.85) & (d['cal_p'] >= 0.85),
    'model_ge_price_hi90': lambda d: (d['price'] >= 0.90) & (d['model_p'] >= d['price']),
    'cal_ge_price_hi90': lambda d: (d['price'] >= 0.90) & (d['cal_p'] >= d['price']),
    # lead-time bins
    'lead_h>=16': lambda d: d['lead_h'] >= 16,
    'lead_h>=20': lambda d: d['lead_h'] >= 20,
    'lead_h>=24': lambda d: d['lead_h'] >= 24,
    'lead_h<6': lambda d: d['lead_h'] < 6,
    'lead_h_band[0,1)': lambda d: (d['lead_h'] >= 0) & (d['lead_h'] < 1),
    'lead_h_band[1,3)': lambda d: (d['lead_h'] >= 1) & (d['lead_h'] < 3),
    'lead_h_band[3,8)': lambda d: (d['lead_h'] >= 3) & (d['lead_h'] < 8),
    # ticket / game / slate structures
    'ticket_n_legs==2': lambda d: d['ticket_n_legs'] == 2,
    'ticket_n_legs==3': lambda d: d['ticket_n_legs'] == 3,
    'ticket_n_legs<=5': lambda d: d['ticket_n_legs'] <= 5,
    'ticket_n_games==1': lambda d: d['ticket_n_games'] == 1,
    'ticket_max_price>=0.97': lambda d: d['ticket_max_price'] >= 0.97,
    'ticket_max_price>=0.99': lambda d: d['ticket_max_price'] >= 0.99,
    'ticket_min_price>=0.85': lambda d: d['ticket_min_price'] >= 0.85,
    'ticket_min_price>=0.90': lambda d: d['ticket_min_price'] >= 0.90,
    'ticket_n_high95>=2': lambda d: d['ticket_n_high95'] >= 2,
    'ticket_share_high>=0.75': lambda d: d['ticket_share_high'] >= 0.75,
    'ticket_mean_price_band[0.85,0.90)': lambda d: (d['ticket_mean_price'] >= 0.85) & (d['ticket_mean_price'] < 0.90),
    'ticket_mean_price>=0.90': lambda d: d['ticket_mean_price'] >= 0.90,
    'ticket_mean_price>=0.95': lambda d: d['ticket_mean_price'] >= 0.95,
    'ticket_all_ge_0.85': lambda d: d['ticket_all_ge_0.85'],
    'ticket_all_ge_0.90': lambda d: d['ticket_all_ge_0.90'],
    'game_n_legs<=5': lambda d: d['game_n_legs'] <= 5,
    'game_n_legs==1': lambda d: d['game_n_legs'] == 1,
    'game_n_legs_band[5,10)': lambda d: (d['game_n_legs'] >= 5) & (d['game_n_legs'] < 10),
    'game_n_high95>=2': lambda d: d['game_n_high95'] >= 2,
    'game_share_high95>=0.05': lambda d: d['game_share_high95'] >= 0.05,
    'slate_n_games>=5': lambda d: d['slate_n_games'] >= 5,
    'slate_n_games>=8': lambda d: d['slate_n_games'] >= 8,
    'slate_n_high95>=10': lambda d: d['slate_n_high95'] >= 10,
    'slate_n_high95>=20': lambda d: d['slate_n_high95'] >= 20,
    'slate_n_tickets>=10': lambda d: d['slate_n_tickets'] >= 10,
    'n_tickets>=4': lambda d: d['n_tickets'] >= 4,
    'n_tickets==2': lambda d: d['n_tickets'] == 2,
    'placed_is_weekend': lambda d: d['placed_is_weekend'],
    'placed_is_sunday': lambda d: d['placed_is_sunday'],
    'days_before_game==1': lambda d: d['days_before_game'] == 1,
}
REAL_ATOMS = {**REAL_ATOMS, **REAL2_NEW_ATOMS}

# ---------------- Kalshi 85-95 atoms (prior + R1 + R2) ----------------
KALSHI_ATOMS = {
    'ask_band[0.85,0.88)': lambda d: (d['ask'] >= 0.85) & (d['ask'] < 0.88),
    'ask_band[0.88,0.90)': lambda d: (d['ask'] >= 0.88) & (d['ask'] < 0.90),
    'ask_band[0.90,0.92)': lambda d: (d['ask'] >= 0.90) & (d['ask'] < 0.92),
    'ask_band[0.92,0.94)': lambda d: (d['ask'] >= 0.92) & (d['ask'] < 0.94),
    'ask_band[0.94,0.95]': lambda d: (d['ask'] >= 0.94) & (d['ask'] <= 0.95),
    'ask>=0.88': lambda d: d['ask'] >= 0.88,
    'ask>=0.90': lambda d: d['ask'] >= 0.90,
    'ask>=0.92': lambda d: d['ask'] >= 0.92,
    'ask>=0.94': lambda d: d['ask'] >= 0.94,
    'spread<=0.01': lambda d: d['spread'] <= 0.01,
    'spread>=0.02': lambda d: d['spread'] >= 0.02,
    'spread>=0.03': lambda d: d['spread'] >= 0.03,
    'leg_type=player_no': lambda d: d['leg_type'] == 'player_no',
    'leg_type=player_yes': lambda d: d['leg_type'] == 'player_yes',
    'leg_type=game_team': lambda d: d['leg_type'] == 'game_team',
    'leg_type=game_total': lambda d: d['leg_type'] == 'game_total',
    'stat_family=Receiving': lambda d: d['stat_family'] == 'Receiving',
    'stat_family=Rushing': lambda d: d['stat_family'] == 'Rushing',
    'stat_family=Passing': lambda d: d['stat_family'] == 'Passing',
    'stat_family=Spread': lambda d: d['stat_family'] == 'Spread',
    'stat_family=Total': lambda d: d['stat_family'] == 'Total',
    'stat_family=ML': lambda d: d['stat_family'] == 'ML',
    'side=no': lambda d: d['side'] == 'no',
    'side=yes': lambda d: d['side'] == 'yes',
    'quote_min<=10': lambda d: d['quote_minutes_before_start'] <= 10,
    'quote_min<=30': lambda d: d['quote_minutes_before_start'] <= 30,
    'quote_min>60': lambda d: d['quote_minutes_before_start'] > 60,
    'ask_band[0.85,0.86)': lambda d: (d['ask'] >= 0.85) & (d['ask'] < 0.86),
    'ask_band[0.86,0.87)': lambda d: (d['ask'] >= 0.86) & (d['ask'] < 0.87),
    'ask_band[0.90,0.91)': lambda d: (d['ask'] >= 0.90) & (d['ask'] < 0.91),
    'ask_band[0.91,0.92)': lambda d: (d['ask'] >= 0.91) & (d['ask'] < 0.92),
    'ask>=0.95': lambda d: d['ask'] >= 0.95,
    'ask==0.95': lambda d: d['ask'] == 0.95,
    'qmin<=5': lambda d: d['quote_minutes_before_start'] <= 5,
    'qmin_5_10': lambda d: (d['quote_minutes_before_start'] > 5) & (d['quote_minutes_before_start'] <= 10),
    'qmin_10_20': lambda d: (d['quote_minutes_before_start'] > 10) & (d['quote_minutes_before_start'] <= 20),
    'qmin_20_30': lambda d: (d['quote_minutes_before_start'] > 20) & (d['quote_minutes_before_start'] <= 30),
    'qmin_30_60': lambda d: (d['quote_minutes_before_start'] > 30) & (d['quote_minutes_before_start'] <= 60),
    'qmin>120': lambda d: d['quote_minutes_before_start'] > 120,
    'spread==0.01': lambda d: d['spread'] == 0.01,
    'spread==0.02': lambda d: d['spread'] == 0.02,
    'spread>=0.04': lambda d: d['spread'] >= 0.04,
    'date>=2026-12-01': lambda d: d['date'] >= '2026-12-01',
    'date>=2026-11-15': lambda d: d['date'] >= '2026-11-15',
    'date<=2026-10-31': lambda d: d['date'] <= '2026-10-31',
    'leg_type=game_team & side=no': lambda d: (d['leg_type'] == 'game_team') & (d['side'] == 'no'),
    'leg_type=game_team & side=yes': lambda d: (d['leg_type'] == 'game_team') & (d['side'] == 'yes'),
    'leg_type=player_yes & stat_family=Passing': lambda d: (d['leg_type'] == 'player_yes') & (d['stat_family'] == 'Passing'),
    'leg_type=player_yes & stat_family=Receiving': lambda d: (d['leg_type'] == 'player_yes') & (d['stat_family'] == 'Receiving'),
    'leg_type=player_no & stat_family=Rushing': lambda d: (d['leg_type'] == 'player_no') & (d['stat_family'] == 'Rushing'),
    'leg_type=player_no & stat_family=Receiving': lambda d: (d['leg_type'] == 'player_no') & (d['stat_family'] == 'Receiving'),
    'leg_type=player_no & stat_family=Passing': lambda d: (d['leg_type'] == 'player_no') & (d['stat_family'] == 'Passing'),
    # R2 new Kalshi atoms
    'ticker=KXNFLRECYDS': lambda d: d['ticker'] == 'KXNFLRECYDS',
    'ticker=KXNFLREC': lambda d: d['ticker'] == 'KXNFLREC',
    'ticker=KXNFLRSHYDS': lambda d: d['ticker'] == 'KXNFLRSHYDS',
    'ticker=KXNFLPASSYDS': lambda d: d['ticker'] == 'KXNFLPASSYDS',
    'ticker=KXNFLSPREAD': lambda d: d['ticker'] == 'KXNFLSPREAD',
    'ticker=KXNFLTOTAL': lambda d: d['ticker'] == 'KXNFLTOTAL',
    'ticker=KXNFLGAME': lambda d: d['ticker'] == 'KXNFLGAME',
    'ask_band[0.87,0.88)': lambda d: (d['ask'] >= 0.87) & (d['ask'] < 0.88),
    'ask_band[0.88,0.89)': lambda d: (d['ask'] >= 0.88) & (d['ask'] < 0.89),
    'ask_band[0.89,0.90)': lambda d: (d['ask'] >= 0.89) & (d['ask'] < 0.90),
    'ask_band[0.92,0.93)': lambda d: (d['ask'] >= 0.92) & (d['ask'] < 0.93),
    'ask_band[0.93,0.94)': lambda d: (d['ask'] >= 0.93) & (d['ask'] < 0.94),
    'ask_band[0.94,0.95)': lambda d: (d['ask'] >= 0.94) & (d['ask'] < 0.95),
    'qmin==15': lambda d: d['quote_minutes_before_start'] == 15,
    'qmin==20': lambda d: d['quote_minutes_before_start'] == 20,
    'qmin==25': lambda d: d['quote_minutes_before_start'] == 25,
    'qmin==30': lambda d: d['quote_minutes_before_start'] == 30,
    'qmin_60_120': lambda d: (d['quote_minutes_before_start'] > 60) & (d['quote_minutes_before_start'] <= 120),
    'qmin_90_120': lambda d: (d['quote_minutes_before_start'] > 90) & (d['quote_minutes_before_start'] <= 120),
    'qmin>=15': lambda d: d['quote_minutes_before_start'] >= 15,
    'qmin>=25': lambda d: d['quote_minutes_before_start'] >= 25,
    'spread==0.00': lambda d: d['spread'] <= 0.001,
    'spread>=0.05': lambda d: d['spread'] >= 0.05,
    'game_n_legs>=10': lambda d: d['game_n_legs'] >= 10,
    'game_n_legs>=20': lambda d: d['game_n_legs'] >= 20,
    'game_n_legs<=5': lambda d: d['game_n_legs'] <= 5,
    'player_n_legs>=5': lambda d: d['player_n_legs'] >= 5,
    'player_n_legs>=10': lambda d: d['player_n_legs'] >= 10,
    'bid>=0.85': lambda d: d['bid'] >= 0.85,
    'bid>=0.90': lambda d: d['bid'] >= 0.90,
    'bid<=0.80': lambda d: d['bid'] <= 0.80,
    'mid>=0.88': lambda d: ((d['bid'] + d['ask']) / 2.0) >= 0.88,
    'mid>=0.90': lambda d: ((d['bid'] + d['ask']) / 2.0) >= 0.90,
}


def prepare_kalshi(d):
    x = d.copy()
    x['ticker'] = x['kalshi_ticker'].astype(str).str.split('-').str[0]
    x['spread'] = (x['ask'] - x['bid']).round(4)
    x['game_n_legs'] = x.groupby('game')['game'].transform('size')
    x['player_n_legs'] = x.groupby('player')['player'].transform('size')
    return x


def kalshi_mask_for(df, rule):
    return resolve_rule(df, rule, KALSHI_ATOMS)


# ---------------- fs_parlay_legs atoms (prior + R1 + R2) ----------------
FS_ATOMS = {
    'ask_band[0.80,0.85)': lambda d: (d['ask'] >= 0.80) & (d['ask'] < 0.85),
    'ask_band[0.85,0.88)': lambda d: (d['ask'] >= 0.85) & (d['ask'] < 0.88),
    'ask_band[0.88,0.90)': lambda d: (d['ask'] >= 0.88) & (d['ask'] < 0.90),
    'ask_band[0.90,0.93)': lambda d: (d['ask'] >= 0.90) & (d['ask'] < 0.93),
    'ask_band[0.93,0.95)': lambda d: (d['ask'] >= 0.93) & (d['ask'] < 0.95),
    'ask>=0.70': lambda d: d['ask'] >= 0.70,
    'ask>=0.75': lambda d: d['ask'] >= 0.75,
    'ask>=0.78': lambda d: d['ask'] >= 0.78,
    'ask>=0.80': lambda d: d['ask'] >= 0.80,
    'ask>=0.85': lambda d: d['ask'] >= 0.85,
    'ask>=0.90': lambda d: d['ask'] >= 0.90,
    'f_rest>=10': lambda d: d['f_rest'] >= 10,
    'f_rest>=12': lambda d: d['f_rest'] >= 12,
    'f_rest<=4': lambda d: d['f_rest'] <= 4,
    'f_wind>=10': lambda d: d['f_wind'] >= 10,
    'f_wind>=15': lambda d: d['f_wind'] >= 15,
    'f_temp<=32': lambda d: d['f_temp'] <= 32,
    'f_temp<=20': lambda d: d['f_temp'] <= 20,
    'f_temp<=40': lambda d: d['f_temp'] <= 40,
    'f_abs_spread>=10': lambda d: d['f_abs_spread'] >= 10,
    'f_abs_spread<=2': lambda d: d['f_abs_spread'] <= 2,
    'f_total>=48': lambda d: d['f_total'] >= 48,
    'f_total>=50': lambda d: d['f_total'] >= 50,
    'f_total<=38': lambda d: d['f_total'] <= 38,
    'f_implied>=28': lambda d: d['f_implied'] >= 28,
    'f_implied<=15': lambda d: d['f_implied'] <= 15,
    'f_alt_line>=50': lambda d: d['f_alt_line'] >= 50,
    'f_alt_line>=80': lambda d: d['f_alt_line'] >= 80,
    'f_line_vs_modal>=3': lambda d: d['f_line_vs_modal'] >= 3,
    'f_line_vs_modal<=-3': lambda d: d['f_line_vs_modal'] <= -3,
    'f_snap>=0.80': lambda d: d['f_snap'] >= 0.80,
    'f_snap>=0.90': lambda d: d['f_snap'] >= 0.90,
    'f_route>=0.45': lambda d: d['f_route'] >= 0.45,
    'f_route>=0.55': lambda d: d['f_route'] >= 0.55,
    'f_target_share>=0.22': lambda d: d['f_target_share'] >= 0.22,
    'f_target_share>=0.30': lambda d: d['f_target_share'] >= 0.30,
    'f_wopr>=0.50': lambda d: d['f_wopr'] >= 0.50,
    'f_wopr>=0.65': lambda d: d['f_wopr'] >= 0.65,
    'f_ewm5_usage>=10': lambda d: d['f_ewm5_usage'] >= 10,
    'f_ewm5_usage>=15': lambda d: d['f_ewm5_usage'] >= 15,
    'f_ewm5_stat>=60': lambda d: d['f_ewm5_stat'] >= 60,
    'f_is_qb==1': lambda d: d['f_is_qb'] == 1,
    'f_is_rb==1': lambda d: d['f_is_rb'] == 1,
    'f_is_wr==1': lambda d: d['f_is_wr'] == 1,
    'f_is_te==1': lambda d: d['f_is_te'] == 1,
    'side=NO': lambda d: d['side'] == 'NO',
    'side=YES': lambda d: d['side'] == 'YES',
    'market=player_reception_yds': lambda d: d['market'] == 'player_reception_yds',
    'market=player_rush_yds': lambda d: d['market'] == 'player_rush_yds',
    'market=player_receptions': lambda d: d['market'] == 'player_receptions',
    # R2 new finer thresholds / interactions
    'ask_band[0.80,0.82)': lambda d: (d['ask'] >= 0.80) & (d['ask'] < 0.82),
    'ask_band[0.82,0.84)': lambda d: (d['ask'] >= 0.82) & (d['ask'] < 0.84),
    'ask_band[0.84,0.86)': lambda d: (d['ask'] >= 0.84) & (d['ask'] < 0.86),
    'ask_band[0.86,0.88)': lambda d: (d['ask'] >= 0.86) & (d['ask'] < 0.88),
    'ask_band[0.88,0.90)2': lambda d: (d['ask'] >= 0.88) & (d['ask'] < 0.90),
    'ask_band[0.90,0.92)': lambda d: (d['ask'] >= 0.90) & (d['ask'] < 0.92),
    'ask_band[0.92,0.94)': lambda d: (d['ask'] >= 0.92) & (d['ask'] < 0.94),
    'ask_band[0.94,0.95]': lambda d: (d['ask'] >= 0.94) & (d['ask'] <= 0.95),
    'f_rest==7': lambda d: d['f_rest'] == 7,
    'f_rest>=9': lambda d: d['f_rest'] >= 9,
    'f_rest<=5': lambda d: d['f_rest'] <= 5,
    'f_wind>=8': lambda d: d['f_wind'] >= 8,
    'f_wind>=12': lambda d: d['f_wind'] >= 12,
    'f_wind<=5': lambda d: d['f_wind'] <= 5,
    'f_temp<=45': lambda d: d['f_temp'] <= 45,
    'f_temp>=60': lambda d: d['f_temp'] >= 60,
    'f_abs_spread>=7': lambda d: d['f_abs_spread'] >= 7,
    'f_abs_spread<=3': lambda d: d['f_abs_spread'] <= 3,
    'f_total<=42': lambda d: d['f_total'] <= 42,
    'f_total>=45': lambda d: d['f_total'] >= 45,
    'f_implied>=24': lambda d: d['f_implied'] >= 24,
    'f_implied<=18': lambda d: d['f_implied'] <= 18,
    'f_line_vs_modal>=5': lambda d: d['f_line_vs_modal'] >= 5,
    'f_line_vs_modal>=10': lambda d: d['f_line_vs_modal'] >= 10,
    'f_line_vs_modal<=-5': lambda d: d['f_line_vs_modal'] <= -5,
    'f_snap>=0.60': lambda d: d['f_snap'] >= 0.60,
    'f_snap>=0.70': lambda d: d['f_snap'] >= 0.70,
    'f_route>=0.30': lambda d: d['f_route'] >= 0.30,
    'f_route>=0.40': lambda d: d['f_route'] >= 0.40,
    'f_target_share>=0.18': lambda d: d['f_target_share'] >= 0.18,
    'f_target_share>=0.25': lambda d: d['f_target_share'] >= 0.25,
    'f_wopr>=0.35': lambda d: d['f_wopr'] >= 0.35,
    'f_wopr>=0.45': lambda d: d['f_wopr'] >= 0.45,
    'f_ewm5_usage>=6': lambda d: d['f_ewm5_usage'] >= 6,
    'f_ewm5_usage>=12': lambda d: d['f_ewm5_usage'] >= 12,
    'f_ewm5_usage>=20': lambda d: d['f_ewm5_usage'] >= 20,
    'f_ewm5_stat>=30': lambda d: d['f_ewm5_stat'] >= 30,
    'f_ewm5_stat>=80': lambda d: d['f_ewm5_stat'] >= 80,
    'f_alt_line<=20': lambda d: d['f_alt_line'] <= 20,
    'wr_rcvyds': lambda d: (d['f_is_wr'] == 1) & (d['market'] == 'player_reception_yds'),
    'wr_rec': lambda d: (d['f_is_wr'] == 1) & (d['market'] == 'player_receptions'),
    'te_rec': lambda d: (d['f_is_te'] == 1) & (d['market'] == 'player_receptions'),
    'te_rcvyds': lambda d: (d['f_is_te'] == 1) & (d['market'] == 'player_reception_yds'),
    'rb_rushyds': lambda d: (d['f_is_rb'] == 1) & (d['market'] == 'player_rush_yds'),
    'rb_rec': lambda d: (d['f_is_rb'] == 1) & (d['market'] == 'player_receptions'),
    'wr_rcvyds_hi_snap': lambda d: (d['f_is_wr'] == 1) & (d['market'] == 'player_reception_yds') & (d['f_snap'] >= 0.70),
    'wr_rcvyds_lo_snap': lambda d: (d['f_is_wr'] == 1) & (d['market'] == 'player_reception_yds') & (d['f_snap'] < 0.70),
    'wr_rcvyds_hi_route': lambda d: (d['f_is_wr'] == 1) & (d['market'] == 'player_reception_yds') & (d['f_route'] >= 0.45),
    'rb_rushyds_hi_usage': lambda d: (d['f_is_rb'] == 1) & (d['market'] == 'player_rush_yds') & (d['f_ewm5_usage'] >= 10),
    'rb_rushyds_lo_usage': lambda d: (d['f_is_rb'] == 1) & (d['market'] == 'player_rush_yds') & (d['f_ewm5_usage'] < 10),
}
FS_BASE_NAMES = ['ask>=0.80', 'ask>=0.85', 'ask>=0.90', 'side=NO', 'side=YES',
                 'market=player_reception_yds', 'market=player_rush_yds', 'market=player_receptions']


def fs_mask_for(df, rule):
    return resolve_rule(df, rule, FS_ATOMS)


# ---------------- generic rule resolver (handles atoms containing ' & ') ----
def resolve_rule(df, rule, atoms):
    cache = {}

    def parse(s):
        if s in cache:
            return cache[s]
        if s in atoms:
            res = atoms[s](df).fillna(False)
            cache[s] = res
            return res
        # try longest atom prefix followed by ' & '
        cands = sorted([k for k in atoms if s.startswith(k + ' & ')], key=len, reverse=True)
        for k in cands:
            rest = s[len(k) + 3:]
            res = atoms[k](df).fillna(False) & parse(rest)
            cache[s] = res
            return res
        raise KeyError(f'unknown atom in rule: {s!r}')

    return parse(rule.strip())


# ---------------- live-state R2 dynamic atoms -------------------------------
LIVE2_DYNAMIC_ATOMS = {
    'lead_changes<=1': lambda d: d['lead_changed_count'] <= 1,
    'lead_changes<=2': lambda d: d['lead_changed_count'] <= 2,
    'trailed_>=14': lambda d: d['trailed_by_max_current'] >= 14,
    'trailed_>=17': lambda d: d['trailed_by_max_current'] >= 17,
    'lead_streak>=900': lambda d: d['lead_streak_sec'] >= 900,
    'lead_streak>=1200': lambda d: d['lead_streak_sec'] >= 1200,
    'q4_min_lead>=14': lambda d: d['q4_min_lead_current'] >= 14,
    'q4_min_lead>=17': lambda d: d['q4_min_lead_current'] >= 17,
    'q4_lead_at_start>=10': lambda d: d['q4_lead_at_start_abs'] >= 10,
    'q4_lead_at_start>=14': lambda d: d['q4_lead_at_start_abs'] >= 14,
    'max_lead>=3x_current': lambda d: d['max_lead_current'] >= 3 * d['abs_margin'],
    'never_trailed_hi': lambda d: d['trailed_by_max_current'] <= 0,
    'never_trailed2': lambda d: d['trailed_by_max_current'] <= 0,
}
# avoid duplicate-mask dummy names: keep only meaningful additions
del LIVE2_DYNAMIC_ATOMS['never_trailed_hi']
del LIVE2_DYNAMIC_ATOMS['never_trailed2']
LIVE_DYNAMIC_ATOMS = {**LIVE_DYNAMIC_ATOMS, **LIVE2_DYNAMIC_ATOMS}

# prior pass-0 fs atoms needed to parse prior rules for dedupe
FS_ATOMS = {**FS_ATOMS, **{
    'ask>=0.95': lambda d: d['ask'] >= 0.95,
    'ask>=0.97': lambda d: d['ask'] >= 0.97,
    'ask_band[0.85,0.90)': lambda d: (d['ask'] >= 0.85) & (d['ask'] < 0.90),
    'ask_band[0.90,0.95)': lambda d: (d['ask'] >= 0.90) & (d['ask'] < 0.95),
    'ask_band[0.95,0.97)': lambda d: (d['ask'] >= 0.95) & (d['ask'] < 0.97),
    'ask_band[0.97,0.98)': lambda d: (d['ask'] >= 0.97) & (d['ask'] < 0.98),
    'ask_band[0.98,0.99)': lambda d: (d['ask'] >= 0.98) & (d['ask'] < 0.99),
    'ask_band[0.99,1.0]': lambda d: d['ask'] >= 0.99,
    'season=2023-24': lambda d: d['season'] == '2023-24',
    'season=2024-25': lambda d: d['season'] == '2024-25',
    'season=2025-26': lambda d: d['season'] == '2025-26',
}}
