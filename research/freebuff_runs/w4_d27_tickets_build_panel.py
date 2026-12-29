#!/usr/bin/env python3
"""W4-D27 build compact F3 real-Kalshi pregame panel (latest pregame snapshot per ticker+side).
Read-only inputs; writes only inside research/freebuff_runs/. Hard cutoff slate_date <= 2026-12-26.
Also builds secondary real-Kalshi panel (legs_all, combo_legs, forward_legs) and actual RFQ
fill summary. No raw prediction dumps kept at finalize.
"""
import json, re, numpy as np, pandas as pd, duckdb
from pathlib import Path
from datetime import datetime

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
WORK = RUNS / 'w4_d27_tickets_work'
WORK.mkdir(parents=True, exist_ok=True)
QTL = str(ROOT / 'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
B19 = ROOT / 'research/runpod_gpu/batch19_build/data'
CUTOFF = '2026-12-26'
CORE = ['NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB']

# ---------------- 1. F3 panel ----------------
con = duckdb.connect()
con.execute("SET memory_limit='380MB'; SET threads=1;")
q = f"""
WITH raw AS (
  SELECT snapshot_ts_utc, sport, series, market_type, ticker, line, strike_type,
         game_key, event_ticker, game_id, player, team, game_start_utc, game_date_pt,
         minutes_to_tip, pregame, side, bid, ask, ask_valid, model_p, model_p_raw,
         main_line_rank, proj_minutes, injury_status, yes_sub_title
  FROM read_parquet('{QTL}', union_by_name=true)
  WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
),
ranked AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
  FROM raw
)
SELECT * FROM ranked WHERE rn = 1
"""
df = con.execute(q).fetchdf()
con.close()
print('F3 latest pregame rows', len(df), 'tickers', df.ticker.nunique())
gs = pd.to_datetime(df['game_start_utc'], utc=True)
df['slate_date'] = gs.dt.tz_convert('America/New_York').dt.date.astype(str)
df = df[df['slate_date'] <= CUTOFF].copy()
df['sport'] = df['sport'].astype(str).str.upper()
df = df[df['sport'].isin(CORE)].copy()
print('after cutoff/core', len(df), 'dates', df.slate_date.nunique(), df.slate_date.min(), df.slate_date.max())

# outcomes: only map tickers in panel; never use post-cutoff games (already filtered by slate_date)
tickers = set(df['ticker'].astype(str))
res = {}
with open(RESULTS) as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        # cheap prefilter before full parse: only keep if ticker in panel
        try:
            r = json.loads(line)
        except Exception:
            continue
        tk = r.get('ticker')
        if tk in tickers:
            res[tk] = r.get('result')
df['result'] = df['ticker'].map(res)
df = df[df['result'].isin(['yes', 'no'])].copy()
df['hit'] = (df['side'].astype(str).str.lower() == df['result']).astype(int)
df['spread'] = (pd.to_numeric(df['ask'], errors='coerce') - pd.to_numeric(df['bid'], errors='coerce')).clip(lower=0).round(4)
df['ask'] = pd.to_numeric(df['ask'], errors='coerce')
df['bid'] = pd.to_numeric(df['bid'], errors='coerce')
df['model_p'] = pd.to_numeric(df['model_p'], errors='coerce')
df['line'] = pd.to_numeric(df['line'], errors='coerce')
df['player_n'] = df['player'].astype(str).str.lower().str.replace(r"[.'']", '', regex=True).str.replace(r'\s+', ' ', regex=True).str.strip()
df['entity'] = df['player_n'].where(df['player_n'].notna() & (df['player_n'] != '') & (df['player_n'] != 'nan'), df['ticker'])
df.to_parquet(WORK / 'f3_panel.parquet', index=False)

print('settled rows', len(df), 'legs', df.ticker.nunique(), 'dates', df.slate_date.nunique(), df.slate_date.min(), df.slate_date.max())
print('sports', df.sport.value_counts().to_dict())
print('sides', df.side.value_counts().to_dict())
print('band counts all sports, spread<=.05:')
for lo, hi in [(0.85, 0.90), (0.90, 0.96), (0.96, 0.99), (0.85, 0.99), (0.90, 0.99)]:
    x = df[(df.ask > lo) & (df.ask <= hi) & (df.spread <= 0.05)]
    print(f'  ({lo},{hi}] rows={len(x)} legs={x.ticker.nunique()} dates={x.slate_date.nunique()} '
          f'games={x.game_key.nunique()} hit={x.hit.mean():.4f} ask={x.ask.mean():.4f}')
print('\nhigh-price counts by sport/series side (0.85-0.99 spread<=.05):')
x = df[(df.ask > 0.85) & (df.ask <= 0.99) & (df.spread <= 0.05)]
print(x.groupby(['sport', 'series']).agg(n=('hit', 'size'), dates=('slate_date', 'nunique'),
      ask=('ask', 'mean'), hit=('hit', 'mean')).round(3).to_string())

# ---------------- 2. extra real Kalshi panel ----------------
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

def dt_et_from_utc(s):
    try:
        return pd.to_datetime(s, utc=True).tz_convert('America/New_York').date().isoformat()
    except Exception:
        return None

rows = []
# legs_all.jsonl (real ticket legs, both sides)
try:
    la = pd.DataFrame([json.loads(l) for l in open(B19 / 'legs_all.jsonl')])
    la['ask'] = pd.to_numeric(la['ask'], errors='coerce')
    la = la[la['result'].isin(['hit', 'miss'])].copy()
    la = la[(la['ask'] > 0.85) & (la['ask'] <= 0.99)].copy()
    la['slate_date'] = pd.to_datetime(la['date']).dt.date.astype(str)
    la = la[la['slate_date'] <= CUTOFF].copy()
    la['sport'] = la['sport'].astype(str).str.upper()
    la = la[la['sport'].isin(CORE)].copy()
    la['game_key'] = [parse_game_key(s, t) for s, t in zip(la['sport'], la['ticker'])]
    la['spread'] = pd.to_numeric(la.get('spread'), errors='coerce').abs()
    la['is_prot'] = la['market'].astype(str).str.contains('PROT').astype(int)
    la['base_market'] = la['market'].astype(str).str.replace('PROT', '', regex=False)
    la['entity'] = la['player'].astype(str).str.lower().where(la['player'].notna(), la['ticker'])
    la['hit'] = (la['result'] == 'hit').astype(int)
    la['source'] = 'legs_all'
    la['series'] = la['base_market']
    la['side_l'] = la['side'].astype(str).str.lower()
    la['line'] = pd.to_numeric(la.get('line'), errors='coerce')
    la['model_p'] = np.nan
    # dedupe repeated appearances of same real leg across tickets
    agg = la.sort_values('ticker').groupby(['ticker', 'side_l'], as_index=False).agg(
        ask=('ask', 'mean'), hit=('hit', 'max'), **{c: (c, 'first') for c in
        ['source', 'sport', 'series', 'is_prot', 'base_market', 'slate_date', 'game_key', 'entity', 'line', 'spread']})
    rows.append(agg)
    print('legs_all broader panel rows', len(agg), 'sports', agg.sport.value_counts().to_dict())
except Exception as e:
    print('legs_all failed', e)

# kalshi_combo_legs.parquet (graded combo legs, both sides, real asks)
try:
    cl = pd.read_parquet(B19 / 'kalshi_combo_legs.parquet')
    cl['slate_date'] = cl['market_ticker'].map(parse_datecode)
    cl = cl[cl['slate_date'].notna() & (cl['slate_date'] <= CUTOFF)].copy()
    cl = cl[cl['outcome'].isin(['hit', 'miss'])].copy()
    cl['ask'] = pd.to_numeric(cl['side_ask'], errors='coerce')
    cl = cl[(cl['ask'] > 0.85) & (cl['ask'] <= 0.99)].copy()
    cl['hit'] = (cl['outcome'] == 'hit').astype(int)
    cl['sport'] = cl['sport'].astype(str).str.upper()
    cl = cl[cl['sport'].isin(CORE)].copy()
    cl['side_l'] = cl['side'].astype(str).str.lower()
    agg = cl.groupby(['market_ticker', 'side_l'], as_index=False).agg(
        ask=('ask', 'mean'), hit=('hit', 'max'), n_appear=('hit', 'size'))
    agg['ticker'] = agg['market_ticker']
    agg['series'] = agg['market_ticker'].str.extract(r'^([A-Z0-9]+)-')[0]
    agg['is_prot'] = agg['series'].fillna('').str.contains('PROT').astype(int)
    agg['base_market'] = agg['series'].fillna('').str.replace('PROT', '', regex=False)
    agg['slate_date'] = agg['market_ticker'].map(parse_datecode)
    agg['sport'] = agg['market_ticker'].map(lambda t: next((s for s in cl['sport'].unique()
                                                if False), 'NBA'))
    # recover sport by mapping from cl unique pairs
    sport_map = cl.drop_duplicates('market_ticker').set_index('market_ticker')['sport'].to_dict()
    agg['sport'] = agg['market_ticker'].map(sport_map)
    agg['game_key'] = [parse_game_key(s, t) for s, t in zip(agg['sport'], agg['market_ticker'])]
    agg['entity'] = agg['market_ticker']
    agg['line'] = np.nan
    agg['spread'] = np.nan
    agg['model_p'] = np.nan
    agg['source'] = 'combo_legs'
    rows.append(agg.drop(columns=['market_ticker']))
    print('combo_legs broader panel rows', len(agg), 'sports', agg.sport.value_counts().to_dict())
except Exception as e:
    print('combo_legs failed', e)

# fs_parlay_forward_legs.parquet (kalshi_ask legs)
try:
    fw = pd.read_parquet(ROOT / 'research/runpod_gpu/batch04_build/pod_data/fs_parlay_forward_legs.parquet')
    fw = fw[fw['price_source'] == 'kalshi_ask'].copy()
    fw['ask'] = pd.to_numeric(fw['ask'], errors='coerce')
    fw = fw[(fw['ask'] > 0.85) & (fw['ask'] <= 0.99) & (fw['date'].astype(str) <= CUTOFF)].copy()
    fw['sport'] = fw['sport'].astype(str).str.upper()
    fw = fw[fw['sport'].isin(CORE)].copy()
    fw['slate_date'] = pd.to_datetime(fw['date']).dt.date.astype(str)
    fw['side_l'] = fw['side'].astype(str).str.lower()
    fw['hit'] = pd.to_numeric(fw['hit'], errors='coerce')
    fw = fw[fw['hit'].isin([0, 1])].copy()
    fw = fw.sort_values(['sport', 'date', 'gid', 'player_key', 'market', 'line']).groupby(
        ['sport', 'date', 'gid', 'player_key', 'market', 'line', 'side_l'], as_index=False).agg(
        ask=('ask', 'mean'), hit=('hit', 'max'))
    fw['slate_date'] = pd.to_datetime(fw['date']).dt.date.astype(str)
    fw['ticker'] = (fw['gid'].astype(str) + '|' + fw['player_key'].astype(str) + '|' +
                    fw['market'].astype(str) + '|' + fw['line'].astype(str) + '|' + fw['side_l'])
    fw['entity'] = fw['player_key'].astype(str).str.lower()
    fw['game_key'] = fw['sport'] + '|' + fw['gid'].astype(str)
    fw['series'] = fw['market'].astype(str).str.upper()
    fw['is_prot'] = 0
    fw['base_market'] = fw['series']
    fw['line'] = pd.to_numeric(fw['line'], errors='coerce')
    fw['spread'] = np.nan
    fw['model_p'] = np.nan
    fw['source'] = 'forward_legs'
    rows.append(fw[['ticker', 'side_l', 'ask', 'hit', 'source', 'sport', 'series', 'is_prot', 'base_market',
                    'slate_date', 'game_key', 'entity', 'line', 'spread', 'model_p']])
    print('forward broader panel rows', len(fw), 'sports', fw.sport.value_counts().to_dict())
except Exception as e:
    print('forward failed', e)

extra = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
if len(extra):
    extra['side'] = extra['side_l']
    extra['band85'] = ((extra.ask > 0.85) & (extra.ask <= 0.90)).astype(int)
    extra['band90'] = ((extra.ask > 0.90) & (extra.ask <= 0.96)).astype(int)
    extra.to_parquet(WORK / 'extra_panel.parquet', index=False)
    print('extra saved rows', len(extra), 'sources', extra.source.value_counts().to_dict())
    print(extra.groupby(['source', 'sport']).agg(n=('hit', 'size'), dates=('slate_date', 'nunique'),
          ask=('ask', 'mean'), hit=('hit', 'mean')).round(3).to_string())

# ---------------- 3. actual RFQ fills summary ----------------
fills = [json.loads(l) for l in open(ROOT / 'data/real_kalshi_combos.jsonl')]
cand = [r for r in fills if r.get('market_ticker') and r.get('stake') and r.get('cost') and r.get('max_payout')]
print('\nactual candidate fills', len(cand), 'unique tickers', len({r['market_ticker'] for r in cand}))
# keep first/best record per ticker (if addons, take total stake/max_payout? simplest: latest/first; report count)
fd = {}
for r in cand:
    tk = r['market_ticker']
    if tk not in fd:
        fd[tk] = r
# combo legs match
cl = pd.read_parquet(B19 / 'kalshi_combo_legs.parquet')
cl['dc'] = cl['market_ticker'].map(parse_datecode)
agg = cl.groupby('ticker').agg(
    n_legs=('leg_idx', 'size'),
    prod_ask=('side_ask', lambda s: np.prod(pd.to_numeric(s, errors='coerce')) if pd.to_numeric(s, errors='coerce').notna().all() else np.nan),
    all_hit=('outcome', lambda s: int((s == 'hit').all()) if set(s) <= {'hit', 'miss'} else np.nan),
    any_void=('outcome', lambda s: int((s == 'void').sum() > 0)),
    slate_date=('dc', 'first'),
)
matched = [t for t in agg.index if t in fd and agg.loc[t, 'prod_ask'] == agg.loc[t, 'prod_ask']]
print('matched usable combos', len(matched))
rfq_rows = []
for t in matched:
    r = fd[t]
    a = agg.loc[t]
    if a['slate_date'] and str(a['slate_date']) > CUTOFF:
        continue
    allin_mult = float(r['max_payout']) / float(r['stake'])
    gross_mult = float(r['max_payout']) / float(r['cost'])
    fair_mult = 1.0 / float(a['prod_ask']) if a['prod_ask'] > 0 else np.nan
    rfq_rows.append(dict(ticker=t, n_legs=int(a['n_legs']), slate_date=a['slate_date'],
                         allin_mult=allin_mult, gross_mult=gross_mult, fair_mult=fair_mult,
                         fill_fair_allin=allin_mult / fair_mult,
                         fill_fair_gross=gross_mult / fair_mult if fair_mult else np.nan,
                         all_hit=a['all_hit'], any_void=int(a['any_void']),
                         stake=float(r['stake']), fees=float(r.get('fees') or 0.0)))
rfq = pd.DataFrame(rfq_rows)
print('actual RFQ usable rows', len(rfq), 'leg counts', rfq.n_legs.describe().to_dict())
rfq.to_parquet(WORK / 'actual_rfq.parquet', index=False)
print(rfq.groupby(pd.cut(rfq.n_legs, [1, 2, 3, 5, 8, 12, 19, 29, 39, 49, 200])).agg(
    n=('ticker', 'size'), med_allin=('fill_fair_allin', 'median'),
    med_gross=('fill_fair_gross', 'median'), hit=('all_hit', 'mean')).round(3).to_string())

summary = {
    'f3_rows': int(len(df)), 'f3_legs': int(df.ticker.nunique()), 'f3_dates': int(df.slate_date.nunique()),
    'f3_date_min': df.slate_date.min(), 'f3_date_max': df.slate_date.max(),
    'f3_sports': df.sport.value_counts().to_dict(),
    'f3_series': df.series.value_counts().to_dict(),
    'extra_rows': int(len(extra)) if len(extra) else 0,
    'actual_rfq_rows': int(len(rfq)),
    'cutoff': CUTOFF,
}
json.dump(summary, open(WORK / 'panel_summary.json', 'w'), default=str, indent=1)
print('\nDONE panel build; summary written', WORK / 'panel_summary.json')
