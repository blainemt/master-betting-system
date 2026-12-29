#!/usr/bin/env python3
"""W2-D27: Build compact secondary real-Kalshi panels (legs_all, combo_legs, forward_legs).
Read-only inputs; outputs only in research/freebuff_runs/w2_d27_floors_work/."""
import json, re, numpy as np, pandas as pd
from pathlib import Path
from datetime import datetime

ROOT = Path('/workspace/master-betting')
RUNS = ROOT/'research/freebuff_runs'
WORK = RUNS/'w2_d27_floors_work'
B19 = ROOT/'research/runpod_gpu/batch19_build/data'
gs = pd.read_csv(WORK/'game_spread_kalshi_full.csv')
gspread = dict(zip(gs['game_key'], gs['game_spread_abs']))

def parse_game_key(sport, ticker):
    m = re.match(r'^[A-Za-z0-9]+-(\d{2}[A-Z]{3}\d{2})([A-Z]+)-', str(ticker))
    if not m:
        return None
    return f"{str(sport).upper()}|{m.group(1)}{m.group(2)}"

def parse_datecode(ticker):
    m = re.search(r'-(\d{2}[A-Z]{3}\d{2})', str(ticker))
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), '%y%b%d').date().isoformat()
    except Exception:
        return None

def band(ask):
    if ask > 0.80 and ask <= 0.85: return '80-85'
    if ask > 0.85 and ask <= 0.90: return '85-90'
    if ask > 0.90 and ask <= 0.95: return '90-95'
    if ask > 0.95 and ask <= 0.96: return '95-96'
    return None

rows = []
# ---- 1. legs_all.jsonl (actual real Kalshi ticket legs, Dec 1-25) ----
la = pd.DataFrame([json.loads(l) for l in open(B19/'legs_all.jsonl')])
la['ask'] = pd.to_numeric(la['ask'], errors='coerce')
la = la[la['side'].astype(str).str.lower() == 'yes'].copy()
la = la[la['result'].isin(['hit', 'miss'])].copy()
la = la[(la['ask'] >= 0.80) & (la['ask'] <= 0.96)].copy()
la['slate_date'] = pd.to_datetime(la['date']).dt.date.astype(str)
la = la[la['slate_date'] <= '2026-12-26'].copy()
la['game_key'] = [parse_game_key(s, t) for s, t in zip(la['sport'], la['ticker'])]
la['game_spread_abs'] = [gspread.get(g, np.nan) for g in la['game_key']]
sp2 = pd.to_numeric(la['spread'], errors='coerce')
la['game_spread_abs'] = la['game_spread_abs'].fillna(sp2.abs())
la['is_prot'] = la['market'].astype(str).str.contains('PROT').astype(int)
la['base_market'] = la['market'].astype(str).str.replace('PROT', '', regex=False)
la['entity'] = la['player'].fillna(la['ticker'])
la['hit'] = (la['result'] == 'hit').astype(int)
la['band'] = la['ask'].map(band)
la['source'] = 'legs_all'
for c in ['n_prior','l5_min','season_min','l10_reach','l10_side_rate','l10_mean','game_margin_abs','team_margin']:
    la[c] = pd.to_numeric(la[c], errors='coerce')
# dedupe repeated appearances of the same real leg across tickets (keep mean ask, unique outcome)
first_cols = ['source','sport','base_market','market','is_prot','side','slate_date','game_key','ticker',
              'entity','line','band','game_spread_abs']
agg_la = la.sort_values('ticker').groupby(['ticker','side'], as_index=False).agg(
    ask=('ask','mean'), hit=('hit','max'),
    n_prior=('n_prior','mean'), l5_min=('l5_min','mean'), season_min=('season_min','mean'),
    l10_reach=('l10_reach','mean'), l10_side_rate=('l10_side_rate','mean'), l10_mean=('l10_mean','mean'),
    game_margin_abs=('game_margin_abs','mean'), team_margin=('team_margin','mean'),
    **{c: (c, 'first') for c in first_cols})
out_la = agg_la[['source','sport','base_market','market','is_prot','side','slate_date','game_key','ticker',
             'entity','line','ask','hit','band','game_spread_abs','n_prior','l5_min','season_min',
             'l10_reach','l10_side_rate','l10_mean','game_margin_abs','team_margin']].copy()
out_la['sport'] = out_la['sport'].str.upper()
rows.append(out_la)
print('legs_all band rows', len(out_la), 'by sport/market top:')
print(out_la.groupby(['sport','base_market']).size().sort_values(ascending=False).head(12).to_string())

# ---- 2. kalshi_combo_legs.parquet (graded combo legs, real asks) ----
cl = pd.read_parquet(B19/'kalshi_combo_legs.parquet')
cl['slate_date'] = cl['market_ticker'].map(parse_datecode)
cl = cl[cl['slate_date'].notna() & (cl['slate_date'] <= '2026-12-26')].copy()
cl = cl[cl['side'].astype(str).str.lower() == 'yes'].copy()
cl = cl[cl['outcome'].isin(['hit', 'miss'])].copy()
cl['ask'] = pd.to_numeric(cl['side_ask'], errors='coerce')
cl = cl[(cl['ask'] >= 0.80) & (cl['ask'] <= 0.96)].copy()
# dedupe repeated appearances of same market leg across combo tickets
cl['hit'] = (cl['outcome'] == 'hit').astype(int)
agg = cl.groupby(['market_ticker','series','sport','slate_date'], as_index=False).agg(
    ask=('ask','mean'), hit=('hit','max'), n_appear=('hit','size'),
    model_p=('model_p','mean'))
agg['ticker'] = agg['market_ticker']
agg['is_prot'] = agg['series'].str.contains('PROT').astype(int)
agg['base_market'] = agg['series'].str.replace('PROT', '', regex=False)
agg['game_key'] = [parse_game_key(s, t) for s, t in zip(agg['sport'], agg['market_ticker'])]
agg['game_spread_abs'] = [gspread.get(g, np.nan) for g in agg['game_key']]
agg['entity'] = agg['market_ticker']
agg['side'] = 'yes'
agg['line'] = np.nan
agg['band'] = agg['ask'].map(band)
agg['source'] = 'combo_legs'
for c in ['n_prior','l5_min','season_min','l10_reach','l10_side_rate','l10_mean','game_margin_abs','team_margin']:
    agg[c] = np.nan
out_cl = agg[['source','sport','base_market','series','is_prot','side','slate_date','game_key','ticker',
              'entity','line','ask','hit','band','game_spread_abs','n_prior','l5_min','season_min',
              'l10_reach','l10_side_rate','l10_mean','game_margin_abs','team_margin','n_appear','model_p']].copy()
out_cl['sport'] = out_cl['sport'].str.upper()
rows.append(out_cl)
print('\ncombo dedup band rows', len(out_cl), 'dates', out_cl.slate_date.nunique(), out_cl.slate_date.min(), out_cl.slate_date.max())
print(out_cl.groupby(['sport','base_market']).size().sort_values(ascending=False).head(15).to_string())

# ---- 3. fs_parlay_forward_legs.parquet (Kalshi-ask legs Oct-Dec 2026) ----
fw = pd.read_parquet(ROOT/'research/runpod_gpu/batch04_build/pod_data/fs_parlay_forward_legs.parquet')
fw = fw[(fw['price_source'] == 'kalshi_ask') & (fw['side'].astype(str).str.upper() == 'YES')].copy()
fw['ask'] = pd.to_numeric(fw['ask'], errors='coerce')
fw = fw[(fw['ask'] >= 0.80) & (fw['ask'] <= 0.96) & (fw['date'] <= '2026-12-26')].copy()
fw['slate_date'] = pd.to_datetime(fw['date']).dt.date.astype(str)
fw = fw[fw['sport'].isin(['NBA','NHL'])].copy()
mk_map = {'points':'KXNBAPTS','rebounds':'KXNBAREB','assists':'KXNBAAST','threes':'KXNBA3PT',
          'goals':'KXNHLGOAL'}
fw['base_market'] = fw['market'].map(lambda m: mk_map.get(m, 'KX' + str(m).upper()))
# dedupe same date/gid/player/market/line/side
fw = fw.sort_values(['sport','date','gid','player_key','market','line']).groupby(
    ['sport','date','gid','player_key','market','line'], as_index=False).agg(
    ask=('ask','mean'), fair=('fair','mean'), hit=('hit','max'), f_p_model=('f_p_model','mean'))
fw['base_market'] = fw['market'].map(lambda m: mk_map.get(m, 'KX' + str(m).upper()))
fw['source'] = 'forward_legs'
fw['sport'] = fw['sport'].str.upper()
fw['side'] = 'yes'
fw['slate_date'] = pd.to_datetime(fw['date']).dt.date.astype(str)
fw['ticker'] = fw['gid'].astype(str) + '|' + fw['player_key'].astype(str) + '|' + fw['market'].astype(str) + '|' + fw['line'].astype(str)
fw['entity'] = fw['player_key']
fw['game_key'] = fw['sport'] + '|' + fw['gid'].astype(str)
fw['game_spread_abs'] = np.nan
fw['band'] = fw['ask'].map(band)
fw['is_prot'] = 0
fw['series'] = fw['base_market']
fw['n_appear'] = 1
for c in ['n_prior','l5_min','season_min','l10_reach','l10_side_rate','l10_mean','game_margin_abs','team_margin']:
    fw[c] = np.nan
out_fw = fw[['source','sport','base_market','series','is_prot','side','slate_date','game_key','ticker',
             'entity','line','ask','hit','band','game_spread_abs','n_prior','l5_min','season_min',
             'l10_reach','l10_side_rate','l10_mean','game_margin_abs','team_margin','n_appear','f_p_model','fair']].copy()
rows.append(out_fw)
print('\nforward band rows', len(out_fw), 'dates', out_fw.slate_date.nunique(), out_fw.slate_date.min(), out_fw.slate_date.max())
print(out_fw.groupby(['sport','base_market','band']).agg(n=('hit','size'),ask=('ask','mean'),hit=('hit','mean')).round(3).to_string())

out = pd.concat(rows, ignore_index=True)
out['series'] = out['base_market']
out['line'] = pd.to_numeric(out['line'].astype(str).str.replace('+', '', regex=False), errors='coerce')
for c in ['ask','hit','game_spread_abs','n_prior','l5_min','season_min','l10_reach','l10_side_rate','l10_mean','game_margin_abs','team_margin','n_appear','model_p','f_p_model','fair']:
    if c in out.columns:
        out[c] = pd.to_numeric(out[c], errors='coerce')
out.to_parquet(WORK/'extra_kalshi_panel.parquet', index=False)
print('\nsaved extra_kalshi_panel rows', len(out), 'sources', out.source.value_counts().to_dict())
print('bands', out.band.value_counts().to_dict())
