#!/usr/bin/env python3
"""Shared NFL rule mask definitions for GB200-026 near-locks (NFL only).

All atoms use pregame/posted information only. NaN comparisons evaluate False.
The NFL real-leg extract has no rest/minutes/spread/venue fields, so the grid
uses only fields that are populated for NFL: price, market type, side, live,
prot, lead_h, n_tickets, injury_status, model_p and cal_p.
"""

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
    # specific recurring high-price market/side cells
    'prop_recyds_no': lambda d: (d['mtype'] == 'prop_recyds') & (d['side'] == 'no'),
    'not_prop_recyds_no': lambda d: ~((d['mtype'] == 'prop_recyds') & (d['side'] == 'no')),
    # side
    'side=yes': lambda d: d['side'] == 'yes',
    'side=no': lambda d: d['side'] == 'no',
    # live / protected flags
    'live=False': lambda d: d['live'] == False,  # noqa: E712
    'live=True': lambda d: d['live'] == True,  # noqa: E712
    'prot=True': lambda d: d['prot'] == True,  # noqa: E712
    'prot=False': lambda d: d['prot'] == False,  # noqa: E712
    # time between placement and start (hours; NaN -> False)
    'lead_h<0': lambda d: d['lead_h'] < 0,
    'lead_h<1': lambda d: d['lead_h'] < 1,
    'lead_h<3': lambda d: d['lead_h'] < 3,
    'lead_h>=3': lambda d: d['lead_h'] >= 3,
    'lead_h>=8': lambda d: d['lead_h'] >= 8,
    'lead_h>=12': lambda d: d['lead_h'] >= 12,
    # ticket multiplicity
    'n_tickets>=2': lambda d: d['n_tickets'] >= 2,
    'n_tickets>=3': lambda d: d['n_tickets'] >= 3,
    'n_tickets>=5': lambda d: d['n_tickets'] >= 5,
    # injury status
    'injury_status=Active': lambda d: d['injury_status'] == 'Active',
    # model probability
    'model_p>=0.85': lambda d: d['model_p'] >= 0.85,
    'model_p>=0.90': lambda d: d['model_p'] >= 0.90,
    'model_p>=0.95': lambda d: d['model_p'] >= 0.95,
    'model_p>=0.97': lambda d: d['model_p'] >= 0.97,
    'model_p>=0.98': lambda d: d['model_p'] >= 0.98,
    'model_p>=price': lambda d: d['model_p'] >= d['price'],
    'model_p-price>=0.03': lambda d: (d['model_p'] - d['price']) >= 0.03,
    'model_p<price': lambda d: d['model_p'] < d['price'],
    'model_p<price-0.05': lambda d: (d['model_p'] - d['price']) < -0.05,
    # calibrated probability
    'cal_p>=0.85': lambda d: d['cal_p'] >= 0.85,
    'cal_p>=0.90': lambda d: d['cal_p'] >= 0.90,
    'cal_p>=0.95': lambda d: d['cal_p'] >= 0.95,
    'cal_p>=0.97': lambda d: d['cal_p'] >= 0.97,
    'cal_p>=0.98': lambda d: d['cal_p'] >= 0.98,
    'cal_p>=price': lambda d: d['cal_p'] >= d['price'],
    'cal_p<price': lambda d: d['cal_p'] < d['price'],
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
