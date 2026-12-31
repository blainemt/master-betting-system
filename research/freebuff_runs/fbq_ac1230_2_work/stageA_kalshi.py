#!/usr/bin/env python3
"""Stage A (Agent37): join Dec-2026 settled legs to quote-snapshot attention features.

Inputs in AGENT37_INPUT_DIR:
  dec_legs.parquet, quotes_compact.parquet, league_game_flags.parquet, star_map.parquet
Outputs in AGENT37_OUTPUT_DIR:
  kalshi_attn.parquet, attn_audit.json
"""
import json
import math
import os
import re
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ.get('AGENT37_INPUT_DIR', '.'))
OUT = Path(os.environ.get('AGENT37_OUTPUT_DIR', '.'))
OUT.mkdir(parents=True, exist_ok=True)


def norm_name(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ''
    s = str(s).lower().strip()
    s = s.replace('.', ' ').replace("'", '').replace('-', ' ')
    s = re.sub(r'[^a-z0-9 ]+', ' ', s)
    toks = [t for t in s.split() if t]
    toks = [t for t in toks if t not in {'jr', 'sr', 'ii', 'iii', 'iv', 'v'}]
    return ' '.join(toks)


def norm_li(s):
    toks = norm_name(s).split()
    if not toks:
        return ''
    if len(toks) == 1:
        return toks[0]
    return toks[0][0] + '|' + toks[-1]


def safe_q(s, probs):
    x = pd.to_numeric(s, errors='coerce').dropna()
    if len(x) == 0:
        return {str(p): None for p in probs}
    vals = np.quantile(x.to_numpy(), probs)
    return {str(p): float(v) for p, v in zip(probs, vals)}


def main():
    dec = pd.read_parquet(IN / 'dec_legs.parquet')
    dec['sec'] = dec['side'].astype(str).str.lower()
    dec['game_id_s'] = dec['game_id'].astype(str)
    dec['ts'] = pd.to_datetime(dec['snapshot_ts_utc'], utc=True, errors='coerce')
    dec['ts_str'] = dec['ts'].astype(str)

    q = pd.read_parquet(
        IN / 'quotes_compact.parquet',
        columns=['ticker', 'side', 'event_ticker', 'ts', 'bid', 'ask', 'volume',
                 'open_interest', 'minutes_to_tip', 'yes_bid', 'yes_ask']
    )
    q['sec'] = q['side'].astype(str).str.lower()
    q['ts'] = pd.to_datetime(q['ts'], utc=True, errors='coerce')
    for c in ['bid', 'ask', 'volume', 'open_interest', 'minutes_to_tip', 'yes_bid', 'yes_ask']:
        q[c] = pd.to_numeric(q[c], errors='coerce')
    q_raw_rows = len(q)
    q_dups = int(q.duplicated(['ticker', 'sec', 'ts']).sum())
    q = q.drop_duplicates(['ticker', 'sec', 'ts'], keep='first')
    q = q.dropna(subset=['ticker', 'sec', 'ts'])

    # event snapshot aggregates: dedupe sides per ticker
    u = q[['event_ticker', 'ts', 'ticker', 'volume', 'open_interest']].drop_duplicates(
        ['event_ticker', 'ts', 'ticker'], keep='first')
    ev = u.groupby(['event_ticker', 'ts'], as_index=False).agg(
        event_vol=('volume', 'sum'),
        event_oi=('open_interest', 'sum'),
        event_n_tickers=('ticker', 'size'),
    )
    ev['event_vol'] = ev['event_vol'].fillna(0.0)
    ev['event_oi'] = ev['event_oi'].fillna(0.0)
    ev = ev.rename(columns={'event_ticker': 'event_ticker_q'})
    del u

    qj = q[['ticker', 'sec', 'ts', 'event_ticker', 'bid', 'ask', 'volume',
            'open_interest', 'minutes_to_tip', 'yes_bid', 'yes_ask']].rename(columns={
        'event_ticker': 'event_ticker_q', 'bid': 'quote_bid', 'ask': 'quote_ask',
        'volume': 'market_vol', 'open_interest': 'market_oi',
        'minutes_to_tip': 'quote_minutes_to_tip',
        'yes_bid': 'quote_yes_bid', 'yes_ask': 'quote_yes_ask',
    })
    del q

    m = dec.merge(qj, on=['ticker', 'sec', 'ts'], how='left', validate='many_to_one')
    m['quote_join'] = m['event_ticker_q'].notna()
    m = m.merge(ev, on=['event_ticker_q', 'ts'], how='left', validate='many_to_one')
    m['event_join'] = m['event_ticker_q'].notna()
    m['market_spread'] = m['quote_ask'] - m['quote_bid']
    m['market_mid_q'] = (m['quote_ask'] + m['quote_bid']) / 2.0
    m['event_vol_per_ticker'] = m['event_vol'] / m['event_n_tickers'].replace(0, np.nan)
    m['event_vol_share'] = m['market_vol'] / m['event_vol'].replace(0, np.nan)
    m['event_oi_share'] = m['market_oi'] / m['event_oi'].replace(0, np.nan)
    for c in ['market_vol', 'market_oi', 'event_vol', 'event_oi', 'event_n_tickers']:
        m['log_' + c] = np.log1p(pd.to_numeric(m[c], errors='coerce').clip(lower=0))

    # league flags
    fl = pd.read_parquet(IN / 'league_game_flags.parquet')
    fl['game_id_s'] = fl['game_id'].astype(str)
    fl = fl.drop_duplicates(['sport', 'game_id_s'], keep='last')
    fl = fl[['sport', 'game_id_s', 'national_tv', 'national_any', 'holiday',
             'game_date_et', 'broadcast_market', 'broadcast_name']]
    m = m.merge(fl, on=['sport', 'game_id_s'], how='left', validate='many_to_one')
    m['flags_join'] = m['national_tv'].notna()
    m['national_tv'] = m['national_tv'].fillna(False).astype(bool)
    m['national_any'] = m['national_any'].fillna(False).astype(bool)

    # fallback holiday from et_date if flags missing
    et = pd.to_datetime(m['et_date'], errors='coerce')
    hol_fallback = ((et.dt.month == 12) & (et.dt.day >= 24)) | ((et.dt.month == 1) & (et.dt.day == 1))
    m['holiday'] = m['holiday'].fillna(hol_fallback).astype(bool)

    # stars: Dec 2026 target label 2026-27
    sm = pd.read_parquet(IN / 'star_map.parquet')
    sm = sm[sm['target_label'] == '2026-27']
    star_sets = {sp: set(g['star_key']) for sp, g in sm.groupby('sport')}
    is_prop = m['market_type'].astype(str).str.startswith('prop')
    star_vals = []
    for sp, prop, player in zip(m['sport'].values, is_prop.values, m['player'].values):
        if not prop or sp not in star_sets or not isinstance(player, str) or not player:
            star_vals.append(False)
        else:
            key = norm_li(player) if sp == 'NHL' else norm_name(player)
            star_vals.append(key in star_sets[sp])
    m['is_prop'] = is_prop
    m['star'] = star_vals

    # quote sanity
    ask_diff = (pd.to_numeric(m['ask'], errors='coerce') - pd.to_numeric(m['quote_ask'], errors='coerce')).abs()
    sample = m[m['quote_join']].head(300)

    audit = dict(
        dec_rows=int(len(dec)),
        quote_rows_raw=int(q_raw_rows),
        quote_duplicate_ticker_side_ts=int(q_dups),
        quote_join_rate=float(m['quote_join'].mean()),
        quote_join_rows=int(m['quote_join'].sum()),
        event_join_rate=float(m['event_join'].mean()),
        flag_join_rate=float(m['flags_join'].mean()),
        flags_join_by_sport=m.groupby('sport')['flags_join'].mean().to_dict(),
        quote_join_by_sport=m.groupby('sport')['quote_join'].mean().to_dict(),
        quote_ask_abs_diff_sample_mean=float(ask_diff[m['quote_join']].head(300).mean()),
        quote_ask_abs_diff_all_median=float(ask_diff[m['quote_join']].median()),
        quote_ask_abs_diff_all_p99=float(ask_diff[m['quote_join']].quantile(0.99)),
        event_join_rows=int(m['event_join'].sum()),
        dec_ts_nat=int(dec['ts'].isna().sum()),
        event_n_tickers_quantiles=safe_q(m['event_n_tickers'], [0.01, 0.1, 0.25, 0.5, 0.75, 0.9, 0.99]),
        event_vol_quantiles=safe_q(m['event_vol'], [0.01, 0.1, 0.25, 0.5, 0.75, 0.9, 0.99]),
        market_vol_quantiles=safe_q(m['market_vol'], [0.01, 0.1, 0.25, 0.5, 0.75, 0.9, 0.99]),
        national_tv_rows=int(m['national_tv'].sum()),
        national_tv_by_sport=m.groupby('sport')['national_tv'].mean().to_dict(),
        holiday_rows=int(m['holiday'].sum()),
        star_prop_by_sport=m[m['is_prop']].groupby('sport')['star'].mean().to_dict(),
        sample_no_80_97=int(((m['sec'] == 'no') & (m['ask'] >= 0.80) & (m['ask'] <= 0.97)).sum()),
        sample_no_80_97_quote_join=int(((m['sec'] == 'no') & (m['ask'] >= 0.80) &
                                        (m['ask'] <= 0.97) & m['quote_join']).sum()),
    )
    json.dump(audit, open(OUT / 'attn_audit.json', 'w'), indent=2, default=str)
    m.to_parquet(OUT / 'kalshi_attn.parquet', index=False)
    print(json.dumps(audit, indent=2, default=str))


if __name__ == '__main__':
    main()
