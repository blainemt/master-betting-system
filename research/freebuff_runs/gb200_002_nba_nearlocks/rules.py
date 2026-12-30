#!/usr/bin/env python3
"""Shared NBA rule mask definitions for GB200-002 near-locks."""
import pandas as pd


def _b(col):
    return None


ATOMS = {
    'price>=0.95': lambda d: d['price'] >= 0.95,
    'price>=0.96': lambda d: d['price'] >= 0.96,
    'price>=0.97': lambda d: d['price'] >= 0.97,
    'price>=0.98': lambda d: d['price'] >= 0.98,
    'price>=0.99': lambda d: d['price'] >= 0.99,
    'price_band[0.95,0.97)': lambda d: (d['price'] >= 0.95) & (d['price'] < 0.97),
    'price_band[0.97,0.98)': lambda d: (d['price'] >= 0.97) & (d['price'] < 0.98),
    'price_band[0.98,0.99)': lambda d: (d['price'] >= 0.98) & (d['price'] < 0.99),
    'price_band[0.99,1.0]': lambda d: d['price'] >= 0.99,
    'mtype=prop_reb': lambda d: d['mtype'] == 'prop_reb',
    'mtype=prop_ast': lambda d: d['mtype'] == 'prop_ast',
    'mtype=prop_3pt': lambda d: d['mtype'] == 'prop_3pt',
    'mtype=prop_pts': lambda d: d['mtype'] == 'prop_pts',
    'mtype=spread': lambda d: d['mtype'] == 'spread',
    'mtype=team_total': lambda d: d['mtype'] == 'team_total',
    'mtype=total': lambda d: d['mtype'] == 'total',
    'mtype=props': lambda d: d['mtype'].astype(str).str.startswith('prop_'),
    'mtype=game_lines': lambda d: d['mtype'].isin(['spread', 'total', 'team_total', 'moneyline']),
    'side=yes': lambda d: d['side'] == 'yes',
    'side=no': lambda d: d['side'] == 'no',
    'prot=True': lambda d: d['prot'].astype(bool),
    'prot=False': lambda d: ~d['prot'].astype(bool),
    'live=False': lambda d: ~d['live'].astype(bool),
    'live=True': lambda d: d['live'].astype(bool),
    'b2b=False': lambda d: d['b2b'] == False,  # noqa: E712
    'b2b=True': lambda d: d['b2b'] == True,  # noqa: E712
    'opp_b2b=True': lambda d: d['opp_b2b'] == True,  # noqa: E712
    'rest_days>=2': lambda d: d['rest_days'] >= 2,
    'rest_days==1': lambda d: d['rest_days'] == 1,
    'home_away=home': lambda d: d['home_away'] == 'home',
    'home_away=away': lambda d: d['home_away'] == 'away',
    'abs_spread>=7': lambda d: d['abs_spread'] >= 7,
    'abs_spread>=10': lambda d: d['abs_spread'] >= 10,
    'base_start_rate_l10>=0.8': lambda d: d['base_start_rate_l10'] >= 0.8,
    'base_start_rate_l10==1': lambda d: d['base_start_rate_l10'] == 1,
    'base_start_rate_l10<0.8': lambda d: d['base_start_rate_l10'] < 0.8,
    'base_l5_min>=28': lambda d: d['base_l5_min'] >= 28,
    'base_l5_min<25': lambda d: d['base_l5_min'] < 25,
    'lead_h>=1': lambda d: d['lead_h'] >= 1,
    'lead_h[0,2]': lambda d: (d['lead_h'] >= 0) & (d['lead_h'] <= 2),
    'lead_h>4': lambda d: d['lead_h'] > 4,
    'period=full': lambda d: d['period'] == 'full',
    'model_p>=0.90': lambda d: d['model_p'] >= 0.90,
    'model_p>=0.95': lambda d: d['model_p'] >= 0.95,
    'model_p>=0.97': lambda d: d['model_p'] >= 0.97,
    'model_p>=0.98': lambda d: d['model_p'] >= 0.98,
    'model_p>=price': lambda d: d['model_p'] >= d['price'],
    'model_p-price>=0.03': lambda d: (d['model_p'] - d['price']) >= 0.03,
    'cal_p>=0.90': lambda d: d['cal_p'] >= 0.90,
    'cal_p>=0.95': lambda d: d['cal_p'] >= 0.95,
    'cal_p>=0.96': lambda d: d['cal_p'] >= 0.96,
    'cal_p>=0.97': lambda d: d['cal_p'] >= 0.97,
    'cal_p>=0.98': lambda d: d['cal_p'] >= 0.98,
    'cal_p>=price': lambda d: d['cal_p'] >= d['price'],
}


def mask_for(df, rule):
    """Evaluate a rule string made of atomic names joined by ' & '."""
    parts = [p.strip() for p in rule.split(' & ')]
    m = pd.Series(True, index=df.index)
    for p in parts:
        if p not in ATOMS:
            raise KeyError(f'unknown atom: {p!r}')
        m &= ATOMS[p](df).fillna(False)
    return m
