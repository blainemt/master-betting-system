#!/usr/bin/env python3
"""Shared NHL rule mask definitions for GB200-010 near-locks (NHL only)."""

ATOMS = {
    # price levels and bands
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
    # market type
    'mtype=prop_pts': lambda d: d['mtype'] == 'prop_pts',
    'mtype=prop_goal': lambda d: d['mtype'] == 'prop_goal',
    'mtype=prop_ast': lambda d: d['mtype'] == 'prop_ast',
    'mtype=team_total': lambda d: d['mtype'] == 'team_total',
    'mtype=total': lambda d: d['mtype'] == 'total',
    'mtype=spread': lambda d: d['mtype'] == 'spread',
    'mtype=moneyline': lambda d: d['mtype'] == 'moneyline',
    'mtype=props': lambda d: d['mtype'].astype(str).str.startswith('prop_'),
    'mtype=game_lines': lambda d: d['mtype'].isin(['spread', 'total', 'team_total', 'moneyline']),
    'mtype2=alt_spread': lambda d: d['mtype2'] == 'alt_spread',
    # side
    'side=yes': lambda d: d['side'] == 'yes',
    'side=no': lambda d: d['side'] == 'no',
    # live / rest / schedule / venue
    'live=False': lambda d: d['live'] == False,  # noqa: E712
    'live=True': lambda d: d['live'] == True,  # noqa: E712
    'b2b=True': lambda d: d['b2b'] == True,  # noqa: E712
    'b2b=False': lambda d: d['b2b'] == False,  # noqa: E712
    'opp_b2b=True': lambda d: d['opp_b2b'] == True,  # noqa: E712
    'rest_days>=2': lambda d: d['rest_days'] >= 2,
    'rest_days==1': lambda d: d['rest_days'] == 1,
    'home_away=home': lambda d: d['home_away'] == 'home',
    'home_away=away': lambda d: d['home_away'] == 'away',
    'abs_spread>=1.5': lambda d: d['abs_spread'] >= 1.5,
    # lead time before start
    'lead_h>=1': lambda d: d['lead_h'] >= 1,
    'lead_h[0,2]': lambda d: (d['lead_h'] >= 0) & (d['lead_h'] <= 2),
    'lead_h>4': lambda d: d['lead_h'] > 4,
    # model and calibrated probabilities (NaN comparisons -> False)
    'model_p>=0.90': lambda d: d['model_p'] >= 0.90,
    'model_p>=0.95': lambda d: d['model_p'] >= 0.95,
    'model_p>=0.97': lambda d: d['model_p'] >= 0.97,
    'model_p>=0.98': lambda d: d['model_p'] >= 0.98,
    'model_p>=price': lambda d: d['model_p'] >= d['price'],
    'model_p-price>=0.03': lambda d: (d['model_p'] - d['price']) >= 0.03,
    'cal_p>=0.90': lambda d: d['cal_p'] >= 0.90,
    'cal_p>=0.95': lambda d: d['cal_p'] >= 0.95,
    'cal_p>=0.97': lambda d: d['cal_p'] >= 0.97,
    'cal_p>=0.98': lambda d: d['cal_p'] >= 0.98,
    'cal_p>=price': lambda d: d['cal_p'] >= d['price'],
    # ticket multiplicity
    'n_tickets>=2': lambda d: d['n_tickets'] >= 2,
    'n_tickets>=3': lambda d: d['n_tickets'] >= 3,
}


def mask_for(df, rule):
    """Evaluate a rule string made of atomic names joined by ' & '."""
    parts = [p.strip() for p in rule.split(' & ')]
    m = True
    for p in parts:
        if p not in ATOMS:
            raise KeyError(f'unknown atom: {p!r}')
        m = m & ATOMS[p](df).fillna(False)
    return m
