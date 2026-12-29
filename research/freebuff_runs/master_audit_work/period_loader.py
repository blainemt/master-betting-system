#!/usr/bin/env python3
"""Shared loader for real Kalshi period-market pregame snapshots (READ-ONLY).

Inputs:
  research/strategy_lab/leg_selection_grid_data/periods/snapshots.json
    (one pre-tip top-of-book quote per ticker; quote lag 120-300 min)
  research/strategy_lab/leg_selection_grid_data/periods/mk_<FAM>.json
    (settled result + floor_strike)
Guardrails:
  - ET slate_date derived from close_time UTC -> America/New_York (fallback ticker date token).
  - max slate_date <= 2026-12-26 (Dec 27 holdout excluded).
  - Nov 28-29 excluded (guardrail used by W1/W2).
  - No synthetic/zero-vig asks; only real Kalshi bid/ask.
"""
import os, json, glob, re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import pandas as pd
import numpy as np

ROOT = '/workspace/master-betting'
PERIOD_DIR = os.path.join(ROOT, 'research/strategy_lab/leg_selection_grid_data/periods')
ET = ZoneInfo('America/New_York')

FAM_META = {}
for fam in ['KXNBA1Q', 'KXNBA2Q', 'KXNBA3Q', 'KXNBA4Q', 'KXNBA1H', 'KXNBA2H']:
    FAM_META[fam] = ('NBA', fam.replace('KXNBA', ''), 'WINNER')
for fam in ['KXNBA1QSPREAD', 'KXNBA2QSPREAD', 'KXNBA3QSPREAD', 'KXNBA4QSPREAD', 'KXNBA1HSPREAD', 'KXNBA2HSPREAD']:
    FAM_META[fam] = ('NBA', fam.replace('KXNBA', '').replace('SPREAD', ''), 'SPREAD')
for fam in ['KXNBA1QTOTAL', 'KXNBA2QTOTAL', 'KXNBA3QTOTAL', 'KXNBA4QTOTAL', 'KXNBA1HTOTAL', 'KXNBA2HTOTAL']:
    FAM_META[fam] = ('NBA', fam.replace('KXNBA', '').replace('TOTAL', ''), 'TOTAL')
FAM_META['KXNBA1HTEAMTOTAL'] = ('NBA', '1H', 'TEAMTOTAL')
FAM_META['KXNHL1P'] = ('NHL', '1P', 'WINNER')
FAM_META['KXNHL2P'] = ('NHL', '2P', 'WINNER')
FAM_META['KXNHL3P'] = ('NHL', '3P', 'WINNER')
for fam in ['KXNHL1PSPREAD', 'KXNHL2PSPREAD', 'KXNHL3PSPREAD']:
    FAM_META[fam] = ('NHL', fam.replace('KXNHL', '').replace('SPREAD', ''), 'SPREAD')
for fam in ['KXNHL1PTOTAL', 'KXNHL2PTOTAL', 'KXNHL3PTOTAL']:
    FAM_META[fam] = ('NHL', fam.replace('KXNHL', '').replace('TOTAL', ''), 'TOTAL')

WINNER_OF_SPREAD = {
    'KXNBA1QSPREAD': 'KXNBA1Q', 'KXNBA2QSPREAD': 'KXNBA2Q', 'KXNBA3QSPREAD': 'KXNBA3Q',
    'KXNBA4QSPREAD': 'KXNBA4Q', 'KXNBA1HSPREAD': 'KXNBA1H', 'KXNBA2HSPREAD': 'KXNBA2H',
    'KXNHL1PSPREAD': 'KXNHL1P', 'KXNHL2PSPREAD': 'KXNHL2P', 'KXNHL3PSPREAD': 'KXNHL3P',
}
Q_TOTALS = {
    '1H': ('KXNBA1QTOTAL', 'KXNBA2QTOTAL'),
    '2H': ('KXNBA3QTOTAL', 'KXNBA4QTOTAL'),
}


def parse_ticker_date(ticker):
    m = re.search(r'-(\d{2}[A-Z]{3}\d{2})', ticker)
    if not m:
        return None
    tok = m.group(1)
    mon = {'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MAY': 5, 'JUN': 6, 'JUL': 7,
           'AUG': 8, 'SEP': 9, 'OCT': 10, 'NOV': 11, 'DEC': 12}[tok[2:5]]
    return f"20{tok[0:2]}-{mon:02d}-{int(tok[5:7]):02d}"


def load_period_panel():
    snaps_obj = json.load(open(os.path.join(PERIOD_DIR, 'snapshots.json')))
    snaps = snaps_obj['snaps']

    # outcomes + floor strikes from mk_*.json
    meta = {}
    for f in glob.glob(os.path.join(PERIOD_DIR, 'mk_*.json')):
        try:
            rows = json.load(open(f))
        except Exception:
            continue
        for r in rows:
            t = r.get('ticker')
            if not t:
                continue
            res = str(r.get('result') or '').lower()
            y = 1 if res == 'yes' else (0 if res == 'no' else None)
            fs = r.get('floor_strike')
            try:
                fs = float(fs) if fs is not None and fs != '' else np.nan
            except Exception:
                fs = np.nan
            close_time = r.get('close_time')
            meta[t] = (y, fs, close_time, r.get('event_ticker'))

    rows = []
    for t, s in snaps.items():
        fam = t.split('-')[0]
        if fam not in FAM_META:
            continue
        if t not in meta:
            continue
        y, fs, close_time, ev = meta[t]
        if y is None:
            continue
        c = s.get('c') or {}
        try:
            bid = float(c.get('bid')); ask = float(c.get('ask')); qts = float(c.get('ts'))
        except Exception:
            continue
        if not (0 < bid <= ask < 1):
            continue
        tip_ts = s.get('S')
        if tip_ts is not None and qts >= tip_ts:
            continue
        # ET slate date from close_time UTC -> America/New_York (guardrail), fallback token
        et_date = None
        if close_time:
            try:
                dt = pd.to_datetime(close_time, utc=True)
                et_date = dt.tz_convert(ET).strftime('%Y-%m-%d')
            except Exception:
                et_date = None
        if not et_date:
            et_date = parse_ticker_date(t)
        if not et_date:
            continue
        if et_date > '2026-12-26' or et_date in ('2026-11-28', '2026-11-29'):
            continue
        sport, period, mtype = FAM_META[fam]
        event = ev or '-'.join(t.split('-')[:-1])
        gkey = event.split('-', 1)[1] if '-' in event else event
        suffix = t.split('-')[-1]
        if mtype == 'WINNER':
            team = suffix
        elif mtype in ('SPREAD', 'TEAMTOTAL'):
            team = re.sub(r'\d+$', '', suffix)
        else:
            team = None
        rows.append(dict(ticker=t, family=fam, event=event, game_key=gkey, sport=sport,
                         period=period, mtype=mtype, team=team, suffix=suffix,
                         strike=fs, bid=bid, ask=ask, y=int(y), quote_ts=qts,
                         tip_ts=float(tip_ts) if tip_ts is not None else np.nan,
                         lag_min=(float(tip_ts) - qts) / 60.0 if tip_ts is not None else np.nan,
                         et_date=et_date))
    df = pd.DataFrame(rows)
    if len(df):
        df = df.sort_values(['ticker', 'quote_ts']).drop_duplicates('ticker', keep='last')
        df['spread'] = df['ask'] - df['bid']
    return df


def kalshi_fee_1(price):
    """Exact Kalshi taker fee for 1 contract, dollars."""
    p = np.asarray(price, dtype=float)
    cents = 0.07 * p * (1 - p) * 100.0
    return np.ceil(np.round(cents, 6) - 1e-9) / 100.0


if __name__ == '__main__':
    df = load_period_panel()
    print('rows', len(df), 'tickers', df['ticker'].nunique(), 'dates', df['et_date'].nunique())
    print('date range', df['et_date'].min(), df['et_date'].max())
    print(df.groupby(['sport', 'mtype']).size().to_string())
    print('ask bands 80-97 rows:', int(((df['ask'] >= 0.8) & (df['ask'] < 0.97)).sum()))
    print('spread<=0.05 share:', float((df['spread'] <= 0.05).mean()))
