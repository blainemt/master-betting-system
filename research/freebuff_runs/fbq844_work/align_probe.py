#!/usr/bin/env python3
"""FBQ-844 probe: event -> next Kalshi snapshot alignment and drift."""
import duckdb, pandas as pd, numpy as np
from pathlib import Path

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/fbq844_work'
con = duckdb.connect()
con.execute("SET memory_limit='400MB'")
con.execute("SET threads=2")

TEAMMAP = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "LA Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NO", "New York Knicks": "NY", "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SA",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTAH", "Washington Wizards": "WSH",
}

# 1. injury events (already tiny)
inj = con.execute("select distinct pid, team, player, status, snap_ts from read_parquet('research/runpod_gpu/batch19_build/data/nba_injury_snapshots.parquet')").df()
inj['snap_ts'] = pd.to_datetime(inj.snap_ts, utc=True)
inj['team_ab'] = inj.team.map(TEAMMAP)
assert inj.team_ab.notna().all(), inj[inj.team_ab.isna()].team.unique()
pid_team = inj.groupby('pid').team_ab.agg(lambda s: s.mode().iloc[0]).to_dict()
pid_name = inj.groupby('pid').player.first().to_dict()
snaps = sorted(pd.to_datetime(inj.snap_ts.unique(), utc=True))
piv = inj.pivot_table(index='pid', columns='snap_ts', values='status', aggfunc='first')
pivf = piv.reindex(columns=snaps).fillna('Available')
events = []
for pid, row in pivf.iterrows():
    vals = row.values
    for i in range(1, len(vals)):
        if vals[i] != vals[i-1]:
            events.append((pid, pid_team.get(pid), snaps[i-1], snaps[i], vals[i-1], vals[i]))
ev = pd.DataFrame(events, columns=['pid', 'team', 'prev_ts', 'ts', 'prev_status', 'status'])
ev['player'] = ev.pid.map(pid_name)
ev['et_date'] = ev.ts.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
print('events', len(ev), ev.groupby(['prev_status','status']).size().to_dict())

# 2. schedule from box (game_id, team, opp) + game_start from ticker meta / nba_games
sched = con.execute("""
    select distinct CAST(game_id AS VARCHAR) gid, CAST(date AS VARCHAR) date_et, team, opp
    from read_parquet('research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet')
""").df()
import unicodedata, re
def norm_name(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z ]', ' ', s)
    return ' '.join(t for t in s.split() if t not in ('jr', 'sr', 'ii', 'iii', 'iv', 'v'))
meta = pd.read_parquet(WORK / 'ticker_meta.parquet')
ros = con.execute("select season_label, team, pid, nn from read_parquet('research/freebuff_runs/fbq795_work/roster.parquet')").df()
ros['nn2'] = ros.nn.map(norm_name)
k26 = {(t, n): p for t, p, n in ros[ros.season_label == '2026-27'][['team', 'pid', 'nn2']].itertuples(index=False, name=None)}
boxm = con.execute("select game_id, team, pid, player, minutes, dnp, date from read_parquet('research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet')").df()
boxm['nn'] = boxm.player.map(norm_name)
kdec = {(t, n): p for t, p, n in boxm[['team', 'pid', 'nn']].itertuples(index=False, name=None) if pd.notna(n)}
injm = {}
for r in inj.itertuples(index=False):
    injm.setdefault((r.team_ab, norm_name(r.player)), str(r.pid))
meta['nn'] = meta.player.map(norm_name)
meta['pid'] = [k26.get((t, n)) or kdec.get((t, n)) or injm.get((t, n)) for t, n in zip(meta.team, meta.nn)]
print('meta pid match', meta.pid.notna().mean(), 'missing players', meta[meta.pid.isna()].player.nunique())
meta.to_parquet(WORK / 'ticker_meta_enriched.parquet', index=False)
gt = meta[['gid', 'game_start_utc']].drop_duplicates('gid')
gt['gs'] = pd.to_datetime(gt.game_start_utc, utc=True)
sched = sched.merge(gt[['gid', 'gs']], on='gid', how='left')
print('sched games', sched.gid.nunique(), 'gs missing', sched.gs.isna().sum())
# If gs missing, use nba_games start_utc
g2 = con.execute("select CAST(gid AS VARCHAR) gid, CAST(date AS VARCHAR) date_et, start_utc from read_parquet('research/runpod_gpu/batch19_build/data/nba_games.parquet') where start_utc is not null").df()
g2['gs'] = pd.to_datetime(g2.start_utc, utc=True).dt.tz_convert('UTC')
sched = sched.merge(g2[['gid', 'gs']].rename(columns={'gs': 'gs2'}), on='gid', how='left')
sched['gs'] = sched.gs.fillna(sched.gs2).dt.tz_convert('UTC')
print('sched gs missing after nba_games', sched.gs.isna().sum())
sched = sched[sched.gs.notna()].copy()

# 3. kalshi pregame snapshot props (pivot yes/no)
con.execute("""
create or replace temp table kp as
select snapshot_id, ticker, game_start_utc, minutes_to_tip, side, bid, ask
from read_parquet('research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet')
where series in ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT') and ask > 0 and ask < 1
""").fetchall()
st = pd.read_parquet(WORK / 'snapshot_times.parquet')
st['snap_ts'] = pd.to_datetime(st.snapshot_ts_utc, utc=True)
con.register('st', st[['snapshot_id','snap_ts']])
con.execute("""
create or replace temp table piv as
select snapshot_id, ticker,
  max(case when side='yes' then bid end) yes_bid,
  max(case when side='yes' then ask end) yes_ask,
  max(case when side='no' then bid end) no_bid,
  max(case when side='no' then ask end) no_ask,
  count(*) nside
from kp group by 1,2
""").fetchall()
print('piv rows', con.execute("select count(*) from piv").fetchall()[0][0])
con.register('meta_df', meta[['ticker','player','team','gid','series','nn','pid','game_start_utc']])
con.execute("""
create or replace temp table panel as
select p.*, s.snap_ts, cast(s.snap_ts as timestamptz) snap_ts_tz, m.player, m.team, m.gid, m.series, m.pid, m.game_start_utc,
  (p.yes_ask - p.yes_bid) spr_yes, (p.no_ask - p.no_bid) spr_no,
  (p.yes_bid + p.yes_ask)/2.0 mid_yes
from piv p join st s using(snapshot_id) join meta_df m using(ticker)
where p.yes_ask is not null and p.no_ask is not null
""").fetchall()
print('panel rows', con.execute("select count(*) from panel").fetchall()[0][0])
print('spread<=.05 both', con.execute("select count(*) from panel where spr_yes<=0.05+1e-9 and spr_no<=0.05+1e-9").fetchall()[0][0])
print('date range', con.execute("select min(cast(timezone('America/New_York', cast(game_start_utc as timestamptz)) as date)), max(cast(timezone('America/New_York', cast(game_start_utc as timestamptz)) as date)) from panel").fetchall())

# 4. align events to next game & next Kalshi snapshot
# team schedule with game info
tsched = sched[['team','gid','gs']].sort_values(['team','gs'])
ev2 = ev.copy()
ev2['gs_event'] = ev2.ts
# for each event find earliest game with gs > ts for that team
# use merge_asof on sorted arrays per team
res = []
for team, sub in ev2.groupby('team'):
    sch = tsched[tsched.team == team].sort_values('gs')
    if sch.empty:
        continue
    # next game: side='right' gives first gs > ts (allow equal? use strict via searchsorted right)
    idx = np.searchsorted(sch.gs.values.astype('datetime64[ns]'), sub.ts.values.astype('datetime64[ns]'), side='right')
    for (i, r), j in zip(sub.iterrows(), idx):
        if j < len(sch):
            row = sch.iloc[j]
            res.append((r.pid, r.team, r.ts, r.prev_ts, r.prev_status, r.status, r.player, row.gid, row.gs))
al = pd.DataFrame(res, columns=['pid','team','ts','prev_ts','prev_status','status','player','next_gid','next_gs'])
print('events with next game', len(al), 'by et month', al.ts.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d').min())
al['lag_to_game_h'] = (al.next_gs - al.ts).dt.total_seconds()/3600
print('lag event->game hours quantiles:', al.lag_to_game_h.quantile([0,.1,.25,.5,.75,.9,1]).to_dict())
print('n events next game within 48h', (al.lag_to_game_h<=48).sum(), 'within 24h', (al.lag_to_game_h<=24).sum())

# For each event, find next game tickers; get first snapshot > ts and baseline <= ts
con.register('al', al)
# team pair (opponent) per gid
gp = sched[['gid','team','opp']].drop_duplicates()
con.register('gp', gp)
# attach props in same game to events
q = """
with evg as (
  select a.*, g.team as ev_team, g.opp as opp_team
  from al a join gp g on a.next_gid=g.gid and a.team=g.team
),
props as (
  select distinct p.ticker, p.team, p.gid, p.series
  from panel p join evg e on p.gid=e.next_gid
)
select count(*) from props
"""
print('props in event games:', con.execute(q).fetchall()[0][0])

# restrict events to Dec 3-26 ET game dates and game in panel
al['game_et'] = pd.to_datetime(al.next_gs, utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
al = al[(al.game_et >= '2026-12-03') & (al.game_et <= '2026-12-26')]
print('events with Dec 3-26 next game:', len(al))
print('event game_et distribution:', al.game_et.value_counts().sort_index().to_dict())
print('train(Dec3-12)/test(Dec13-26):', (al.game_et<='2026-12-12').sum(), (al.game_et>='2026-12-13').sum())

# Next snapshot lag for affected tickers (teammates + opponents)
con.register('al2', al)
con.execute("""
create or replace temp table ev_props as
select a.pid ev_pid, a.team ev_team, a.ts ev_ts, a.prev_ts, a.prev_status, a.status, a.player ev_player,
       a.next_gid gid, a.game_et, gp.opp opp_team,
       p.ticker, p.team prop_team, p.series, p.snap_ts, p.mid_yes, p.yes_ask, p.yes_bid, p.no_ask, p.no_bid,
       p.spr_yes, p.spr_no,
       case when p.team = a.team and p.pid <> a.pid then 'TEAMMATE'
            when p.team = gp.opp then 'OPPONENT'
            when p.team = a.team and p.pid = a.pid then 'SELF'
            else 'OTHER' end cell
from al2 a
join gp on a.next_gid = gp.gid and a.team = gp.team
join panel p on p.gid = a.next_gid
where p.spr_yes <= 0.05 + 1e-9 and p.spr_no <= 0.05 + 1e-9
""").fetchall()
print('ev_props rows', con.execute("select count(*) from ev_props").fetchall()[0][0])
print('cells:', con.execute("select cell, count(*), count(distinct ticker) from ev_props group by 1").fetchall())
# per event-ticker: baseline last <= ts, entry first > ts
q = """
with x as (
  select *, row_number() over (partition by ev_ts, ev_pid, ticker, cell, case when snap_ts <= ev_ts then 0 else 1 end
      order by case when snap_ts <= ev_ts then snap_ts end desc, case when snap_ts > ev_ts then snap_ts end asc) rn_pre
  from ev_props
)
select cell, count(distinct (ev_ts, ev_pid, ticker)) pairs,
  sum(case when snap_ts > ev_ts then 1 else 0 end) post_rows,
  sum(case when snap_ts <= ev_ts then 1 else 0 end) pre_rows
from x group by 1
"""
print('pair counts pre/post:', con.execute(q).fetchall())
# lag to first post snapshot
q2 = """
with post as (
  select distinct ev_ts, ev_pid, ticker, cell, min(snap_ts) first_post
  from ev_props where snap_ts > ev_ts group by 1,2,3,4
)
select cell, count(*) n, quantile_cont(epoch(first_post)-epoch(ev_ts),0.1)/60 q10,
  quantile_cont(epoch(first_post)-epoch(ev_ts),0.5)/60 q50,
  quantile_cont(epoch(first_post)-epoch(ev_ts),0.9)/60 q90,
  min(epoch(first_post)-epoch(ev_ts))/60 mn, max(epoch(first_post)-epoch(ev_ts))/60 mx
from post group by 1
"""
print('lag minutes to first post snapshot:', con.execute(q2).fetchall())
# baseline availability (pre <= ts)
q3 = """
with pre as (
  select distinct ev_ts, ev_pid, ticker, cell, max(snap_ts) last_pre
  from ev_props where snap_ts <= ev_ts group by 1,2,3,4
)
select cell, count(*) n from pre group by 1
"""
print('pairs with pre baseline:', con.execute(q3).fetchall())
