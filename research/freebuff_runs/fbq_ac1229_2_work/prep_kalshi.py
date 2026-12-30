import json, time
from pathlib import Path
import duckdb, numpy as np, pandas as pd

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/fbq_ac1229_2_work'
Q = ROOT / 'research/freebuff_runs/fbq950_work/quotes_compact.parquet'
RES = ROOT / 'research/forward_tracker/results.jsonl'
T0 = time.time()

def log(m): print(f'[{time.time()-T0:6.1f}s] {m}', flush=True)

con = duckdb.connect()
con.execute("SET memory_limit='1500MB'; SET threads=2")
q = f"""
WITH src AS (
  SELECT ticker, sport, series, market_type, event_ticker, game_key, game_id,
         game_start_utc, ts, minutes_to_tip, yes_bid, yes_ask, yes_bid_size, yes_ask_size,
         volume, open_interest, model_p, model_source, line, player, team,
         main_line_rank, injury_status, proj_minutes, et_date,
         CAST(ts AS TIMESTAMPTZ) AS ts_ts
  FROM read_parquet('{Q}')
  WHERE side = 'yes'
),
valid AS (
  SELECT * FROM src
  WHERE yes_bid >= 0.001 AND yes_bid <= 0.999
    AND yes_ask >= 0.001 AND yes_ask <= 0.999
    AND yes_bid <= yes_ask + 1e-9
),
er AS (
  SELECT *, row_number() OVER (PARTITION BY ticker ORDER BY ts_ts DESC) AS rn
  FROM valid WHERE minutes_to_tip >= 360
),
fr AS (
  SELECT *, row_number() OVER (PARTITION BY ticker ORDER BY ts_ts ASC) AS rn
  FROM valid
),
cr AS (
  SELECT *, row_number() OVER (PARTITION BY ticker ORDER BY ts_ts DESC) AS rn
  FROM valid WHERE minutes_to_tip >= 0
),
e AS (SELECT * FROM er WHERE rn = 1),
f AS (SELECT * FROM fr WHERE rn = 1),
c AS (SELECT * FROM cr WHERE rn = 1),
fut AS (
  SELECT e.ticker,
         min(v.yes_ask) AS min_yes_ask_future,
         max(v.yes_bid) AS max_yes_bid_future,
         count(*) AS n_future,
         min(v.minutes_to_tip) AS min_mtt_future
  FROM e JOIN valid v ON v.ticker = e.ticker AND v.ts_ts > e.ts_ts
  GROUP BY e.ticker
),
pre AS (
  SELECT e.ticker, count(*) AS n_snaps_pre
  FROM e JOIN valid v ON v.ticker = e.ticker AND v.ts_ts <= e.ts_ts
  GROUP BY e.ticker
)
SELECT e.ticker, e.sport, e.series, e.market_type, e.event_ticker, e.game_key, e.game_id,
       e.et_date, e.ts AS entry_ts, e.minutes_to_tip AS entry_mtt,
       e.yes_bid AS e_bid, e.yes_ask AS e_ask, e.yes_bid_size AS e_bid_sz,
       e.yes_ask_size AS e_ask_sz, e.volume AS e_vol, e.open_interest AS e_oi,
       e.model_p AS e_model_p, e.model_source AS e_model_source, e.line AS e_line,
       e.player AS e_player, e.team AS e_team, e.main_line_rank AS e_main_rank,
       e.injury_status AS e_injury, e.proj_minutes AS e_proj_min,
       f.ts AS first_ts, f.minutes_to_tip AS first_mtt,
       f.yes_bid AS f_bid, f.yes_ask AS f_ask, f.yes_bid_size AS f_bid_sz,
       f.yes_ask_size AS f_ask_sz, f.volume AS f_vol, f.open_interest AS f_oi,
       f.model_p AS f_model_p, f.line AS f_line, f.main_line_rank AS f_main_rank,
       c.ts AS close_ts, c.minutes_to_tip AS close_mtt,
       c.yes_bid AS c_bid, c.yes_ask AS c_ask, c.model_p AS c_model_p,
       fut.min_yes_ask_future, fut.max_yes_bid_future, fut.n_future, fut.min_mtt_future,
       pre.n_snaps_pre
FROM e
JOIN f ON f.ticker = e.ticker
JOIN c ON c.ticker = e.ticker
LEFT JOIN fut ON fut.ticker = e.ticker
LEFT JOIN pre ON pre.ticker = e.ticker
"""
p = con.execute(q).df()
con.close()
log(f'entry rows yes: {len(p):,} tickers; dates {p.et_date.min()}..{p.et_date.max()} ({p.et_date.nunique()})')

# outcomes
recs = {}
with open(RES) as fh:
    for line in fh:
        line=line.strip()
        if not line: continue
        o = json.loads(line)
        tk = o.get('ticker')
        if tk:
            recs[tk] = (o.get('result'), o.get('status'), o.get('settled'))
p['result'] = p.ticker.map(lambda t: recs.get(t, (None,None,None))[0])
p['status'] = p.ticker.map(lambda t: recs.get(t, (None,None,None))[1])
p['has_result'] = p.ticker.isin(recs.keys())
ok = p.result.isin(['yes','no']) & p.status.isin(['finalized','determined'])
p = p[ok].copy()
p['y_yes'] = (p.result == 'yes').astype(int)
log(f'settled yes tickers: {len(p):,}; dates {p.et_date.nunique()}')

# audit snapshot duplicate check
p['close_mid_yes'] = 0.5*(p.c_bid.astype(float)+p.c_ask.astype(float))
p['entry_mid_yes'] = 0.5*(p.e_bid.astype(float)+p.e_ask.astype(float))
p['first_mid_yes'] = 0.5*(p.f_bid.astype(float)+p.f_ask.astype(float))
p['entry_spread_yes'] = p.e_ask.astype(float)-p.e_bid.astype(float)
p['first_spread_yes'] = p.f_ask.astype(float)-p.f_bid.astype(float)
p['entry_ts_dt'] = pd.to_datetime(p.entry_ts, utc=True)
p['first_ts_dt'] = pd.to_datetime(p.first_ts, utc=True)
p['close_ts_dt'] = pd.to_datetime(p.close_ts, utc=True)
p['et_date'] = p.et_date.astype(str)
p['gid'] = p.game_key.astype(str)

# build side-expanded legs (yes & no) from canonical yes ticker snapshot
rows=[]
for side in ['yes','no']:
    d = p.copy()
    d['side'] = side
    sgn = 1 if side=='yes' else -1
    if side=='yes':
        d['ask'] = d.e_ask.astype(float); d['bid'] = d.e_bid.astype(float)
        d['first_ask'] = d.f_ask.astype(float); d['first_bid'] = d.f_bid.astype(float)
        d['close_mid'] = d.close_mid_yes
        d['entry_mid'] = d.entry_mid_yes
        d['first_mid'] = d.first_mid_yes
        d['y'] = d.y_yes.astype(float)
        d['model_p_side'] = d.e_model_p.astype(float)
        d['close_bid'] = d.c_bid.astype(float); d['close_ask'] = d.c_ask.astype(float)
        d['min_side_ask_future'] = d.min_yes_ask_future.astype(float)
        d['ask_size_side'] = d.e_ask_sz.astype(float)
        d['bid_size_side'] = d.e_bid_sz.astype(float)
    else:
        d['ask'] = 1.0 - d.e_bid.astype(float); d['bid'] = 1.0 - d.e_ask.astype(float)
        d['first_ask'] = 1.0 - d.f_bid.astype(float); d['first_bid'] = 1.0 - d.f_ask.astype(float)
        d['close_mid'] = 1.0 - d.close_mid_yes
        d['entry_mid'] = 1.0 - d.entry_mid_yes
        d['first_mid'] = 1.0 - d.first_mid_yes
        d['y'] = 1.0 - d.y_yes.astype(float)
        d['model_p_side'] = 1.0 - d.e_model_p.astype(float)
        d['close_bid'] = 1.0 - d.c_ask.astype(float); d['close_ask'] = 1.0 - d.c_bid.astype(float)
        d['min_side_ask_future'] = 1.0 - d.max_yes_bid_future.astype(float)
        d['ask_size_side'] = d.e_bid_sz.astype(float)
        d['bid_size_side'] = d.e_ask_sz.astype(float)
    rows.append(d)
legs = pd.concat(rows, ignore_index=True)
legs['spread'] = legs['ask'] - legs['bid']
legs['first_spread'] = legs['first_ask'] - legs['first_bid']
legs['model_source'] = legs['e_model_source'].fillna('none').astype(str)
legs['has_model_p'] = legs['model_p_side'].notna().astype(int)
legs['injury_filled'] = legs['e_injury'].fillna('none').astype(str)
legs['injury_status'] = legs['e_injury'].fillna('none').astype(str).replace({'':'none'})
legs['espn_injury'] = legs.e_injury.fillna('none').astype(str)
legs['proj_minutes'] = pd.to_numeric(legs.e_proj_min, errors='coerce')
legs['minutes_to_tip'] = pd.to_numeric(legs.entry_mtt, errors='coerce')
legs['minutes_since_first'] = (legs.entry_ts_dt - legs.first_ts_dt).dt.total_seconds()/60.0
legs['entry_et_hour'] = legs.entry_ts_dt.dt.tz_convert('America/New_York').dt.hour
legs['is_prop'] = legs.market_type.str.startswith('prop')
legs['close_mid'] = legs['close_mid'].clip(1e-4, 1-1e-4)
legs['entry_mid'] = legs['entry_mid'].clip(1e-4, 1-1e-4)
legs['first_mid'] = legs['first_mid'].clip(1e-4, 1-1e-4)
legs['e_ask'] = legs['ask']; legs['e_bid'] = legs['bid']
legs['e_mid'] = legs['entry_mid']; legs['e_spread'] = legs['spread']
legs['e_bid_sz'] = legs['bid_size_side']; legs['e_ask_sz'] = legs['ask_size_side']
legs['e_model_p'] = legs['model_p_side']
legs['e_vol'] = legs.e_vol.astype(float); legs['e_oi'] = legs.e_oi.astype(float)
legs['e_main_rank'] = legs.e_main_rank.astype(float)
legs['e_line'] = pd.to_numeric(legs.e_line, errors='coerce')
legs['first_line'] = pd.to_numeric(legs.f_line, errors='coerce')
legs['line_move'] = legs.e_line - legs.first_line
legs['model_minus_mid'] = legs.model_p_side - legs.entry_mid
legs['mid_move_so_far'] = legs.entry_mid - legs.first_mid
legs['ask_move_so_far'] = legs.ask - legs.first_ask
legs['spread_change'] = legs.spread - legs.first_spread
legs['vol_change_log'] = np.log1p(legs.e_vol.clip(lower=0)) - np.log1p(pd.to_numeric(legs.f_vol, errors='coerce').clip(lower=0))
legs['oi_change_log'] = np.log1p(legs.e_oi.clip(lower=0)) - np.log1p(pd.to_numeric(legs.f_oi, errors='coerce').clip(lower=0))
legs['ask_size_share'] = (legs.e_ask_sz / (legs.e_ask_sz + legs.e_bid_sz).replace(0,np.nan)).clip(0,1)
legs['book_imb_signed'] = (legs.e_ask_sz - legs.e_bid_sz) / (legs.e_ask_sz + legs.e_bid_sz).replace(0,np.nan)
legs['close_missing'] = (~np.isfinite(legs.close_mid)).astype(int)
legs['has_future'] = legs.n_future.fillna(0).astype(int) > 0
legs['min_side_ask_pretip'] = legs.min_side_ask_future.astype(float)
legs['spread_bucket'] = pd.cut(legs.spread, bins=[-0.001,0.011,0.021,0.0501,1.001], labels=['1c','2c','3-5c','>5c']).astype(str)
legs['ask_band_35_95'] = legs.ask.between(0.35-1e-9, 0.95+1e-9)
legs['ask_band_35_70'] = legs.ask.between(0.35-1e-9, 0.70+1e-9)
legs['train'] = legs.et_date <= '2026-12-10'
legs['test'] = legs.et_date >= '2026-12-11'

out = WORK / 'kalshi_legs.parquet'
legs.to_parquet(out, index=False)
audit = dict(
    rows_yes=int(len(p)), legs=int(len(legs)),
    settled_yes_tickers=int(len(p)), dates=sorted(p.et_date.unique().tolist()),
    n_dates=int(p.et_date.nunique()),
    train_settled_legs=int(legs.train.sum()), test_settled_legs=int(legs.test.sum()),
    train_band_35_95=int((legs.train & legs.ask_band_35_95).sum()),
    test_band_35_95=int((legs.test & legs.ask_band_35_95).sum()),
    train_band_35_70=int((legs.train & legs.ask_band_35_70).sum()),
    test_band_35_70=int((legs.test & legs.ask_band_35_70).sum()),
    close_mid_missing=int(legs.close_missing.sum()),
    close_mid_dates=int(legs.close_mid.notna().groupby(legs.et_date).any().sum()) if False else None,
)
(WORK / 'kalshi_prep_audit.json').write_text(json.dumps(audit, indent=2))
log(f'wrote {out} rows={len(legs):,}; audit={audit}')
print(legs[['ticker','side','ask','close_mid','y','model_p_side','spread','minutes_to_tip']].head(4).to_string())
