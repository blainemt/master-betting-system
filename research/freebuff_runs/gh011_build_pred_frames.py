#!/usr/bin/env python3
"""Build GH-011 evaluation prediction frames from the GH-011 leg tables.

Inputs (read-only derived files):
  gh011_work/gh011_hist_hp_legs.parquet  (historical high-prob legs, seasons 2023-24..2025-26)
  gh011_work/gh011_forward_legs.parquet  (forward 2026-27 real Kalshi ask legs)
Outputs (under gh011_work/):
  gh011_pred_base_hist.parquet, gh011_pred_model_hist.parquet, gh011_pred_hazard_hist.parquet
  gh011_pred_base_fwd.parquet,  gh011_pred_model_fwd.parquet,  gh011_pred_hazard_fwd.parquet
Frame columns: date, gid, outcome, price, p_model  (canonical frozen-evaluator table).
"""
import os
import sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, 'gh011_work')
ROOT = HERE

def load_hist():
    return pd.read_parquet(os.path.join(WORK, 'gh011_hist_hp_legs.parquet'))

def load_fwd():
    df = pd.read_parquet(os.path.join(WORK, 'gh011_forward_legs.parquet'))
    # high-prob legs only (ask >= 0.80), matching the historical high-prob universe
    return df[df['ask'] >= 0.80].copy()

def base_prob(row):
    return float(row.ask)

def model_prob(row):
    return float(row.fair)

def hazard_prob(row):
    p = float(row.fair)
    if int(row.get('late_to_out_final', 0) or 0) == 1:
        p = 1.0 - p
    return p

def build(df, prob_fn, out_path):
    out = pd.DataFrame({
        'date': df['date'].astype(str),
        'gid': df['gid'].astype(str),
        'outcome': df['hit'].astype(int),
        'price': df['ask'].astype(float),
        'p_model': df.apply(prob_fn, axis=1).astype(float),
    })
    out.to_parquet(out_path, index=False)
    return out

def main():
    h = load_hist()
    f = load_fwd()
    # sanity
    for name, df in (('hist', h), ('fwd', f)):
        print(name, df.shape)
        print(' nulls:', {c: int(df[c].isna().sum()) for c in ['date','gid','hit','ask','fair']})
    for src, df in (('hist', h), ('fwd', f)):
        for tag, fn in (('base', base_prob), ('model', model_prob), ('hazard', hazard_prob)):
            p = os.path.join(WORK, f'gh011_pred_{tag}_{src}.parquet')
            build(df, fn, p)
            d = pd.read_parquet(p)
            print(p, d.shape, 'p_model range', d.p_model.min(), d.p_model.max(),
                  'n_lateout', int(df['late_to_out_final'].sum()) if 'late_to_out_final' in df else 'na')

if __name__ == '__main__':
    main()
