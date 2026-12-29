#!/usr/bin/env python3
"""FBQ-844 probe2: event-ticker first-post lag and sample sizes."""
import duckdb, pandas as pd, numpy as np, json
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

inj = con.execute("select distinct pid, team, player, status, snap_ts from read_parquet('research/runpod_gpu/batch19_build/data/nba_injury_snapshots.parquet')").df()
inj['snap_ts'] = pd.to_datetime(inj.snap_ts, utc=True)
inj['team_ab'] = inj.team.map(TEAMMAP)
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
ev = pd.DataFrame(events, columns=['pid','team','prev_ts','ts','prev_status','status'])
ev['player'] = ev.pid.map(pid_name)

# schedule
sched = con.execute("""
    select distinct CAST(game_id AS VARCHAR) gid, CAST(date AS VARCHAR) date_et, team, opp
    from read_parquet('research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet')
""").df()
g2 = con.execute("select CAST(gid AS VARCHAR) gid, start_utc from read_parquet('research/runpod_gpu/batch19_build/data/nba_games.parquet') where start_utc is not null").df()
g2['gs'] = pd.to_datetime(g2.start_utc, utc=True)
sched = sched.merge(g2[['gid','gs']], on='gid', how='left')
sched = sched[sched.gs.notna()].copy()
gp = sched[['gid','team','opp']].drop_duplicates()
tsched = sched[['team','gid','gs']].sort_values(['team','gs'])

res = []
for team, sub in ev.groupby('team'):
    sch = tsched[tsched.team == team].sort_values('gs')
    if sch.empty: continue
    idx = np.searchsorted(sch.gs.values.astype('datetime64[ns]'), sub.ts.values.astype('datetime64[ns]'), side='right')
    for (_, r), j in zip(sub.iterrows(), idx):
        if j < len(sch):
            row = sch.iloc[j]
            res.append((r.pid, r.team, r.ts, r.prev_ts, r.prev_status, r.status, r.player, row.gid, row.gs))
al = pd.DataFrame(res, columns=['pid','team','ts','prev_ts','prev_status','status','player','next_gid','next_gs'])
al['game_et'] = pd.to_datetime(al.next_gs, utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
al = al[(al.game_et >= '2026-12-03') & (al.game_et <= '2026-12-26')].copy()
print('events Dec3-26', len(al))

# panel
st = pd.read_parquet(WORK / 'snapshot_times.parquet')
st['snap_ts'] = pd.to_datetime(st.snapshot_ts_utc, utc=True)
con.register('st', st[['snapshot_id','snap_ts']])
meta = pd.read_parquet(WORK / 'ticker_meta_enriched.parquet')
meta['gs_meta'] = pd.to_datetime(meta.game_start_utc, utc=True)
con.register('meta_df', meta[['ticker','player','team','gid','series','nn','pid','gs_meta']])
con.execute("""
create or replace temp table kp as
select snapshot_id, ticker, side, bid, ask
from read_parquet('research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet')
where series in ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT') and ask > 0 and ask < 1
""").fetchall()
con.execute("""
create or replace temp table piv as
select snapshot_id, ticker,
  max(case when side='yes' then bid end) yes_bid,
  max(case when side='yes' then ask end) yes_ask,
  max(case when side='no' then bid end) no_bid,
  max(case when side='no' then ask end) no_ask
from kp group by 1,2
""").fetchall()
con.execute("""
create or replace temp table panel as
select p.snapshot_id, p.ticker, s.snap_ts, m.player, m.team, m.gid, m.series, m.pid, m.nn, m.gs_meta,
  p.yes_bid, p.yes_ask, p.no_bid, p.no_ask,
  p.yes_ask - p.yes_bid spr_yes, p.no_ask - p.no_bid spr_no,
  (p.yes_bid + p.yes_ask)/2.0 mid_yes
from piv p join st s using(snapshot_id) join meta_df m using(ticker)
where p.yes_ask is not null and p.no_ask is not null
""").fetchall()
print('panel rows', con.execute("select count(*) from panel").fetchall()[0][0],
      'spread core', con.execute("select count(*) from panel where spr_yes<=0.05+1e-9 and spr_no<=0.05+1e-9").fetchall()[0][0])

# outcomes
resd = {}
with open(ROOT / 'research/forward_tracker/results.jsonl') as f:
    for line in f:
        if not line.strip(): continue
        o = json.loads(line)
        t = str(o.get('ticker'))
        if o.get('status') == 'finalized' and str(o.get('result')).lower() in ('yes','no'):
            resd[t] = 1 if str(o.get('result')).lower() == 'yes' else 0
con.register('res', pd.DataFrame({'ticker': list(resd), 'y': list(resd.values())}))

# box for dnp
box = con.execute("select CAST(game_id AS VARCHAR) gid, pid, dnp, minutes from read_parquet('research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet')").df()
box['pid'] = box.pid.astype(str)
con.register('box', box[['gid','pid','dnp','minutes']])

con.register('al', al[['pid','team','ts','prev_ts','prev_status','status','player','next_gid','game_et']])
con.register('gp', gp)
# event-ticker pairs on spread-core tickers, only rows for base/entry/second/follow? first get entry and baseline via window
con.execute("""
create or replace temp table pairs as
select a.pid ev_pid, a.team ev_team, a.ts ev_ts, a.prev_ts, a.prev_status, a.status, a.player ev_player,
  a.next_gid gid, a.game_et, gp.opp opp_team, p.ticker, p.team prop_team, p.series, p.snap_ts, p.mid_yes,
  p.yes_ask, p.yes_bid, p.no_ask, p.no_bid, p.spr_yes, p.spr_no,
  case when p.team = a.team and p.pid <> a.pid then 'TEAMMATE'
       when p.team = gp.opp then 'OPPONENT'
       when p.team = a.team and p.pid = a.pid then 'SELF' else 'OTHER' end cell
from al a join gp on a.next_gid = gp.gid and a.team = gp.team
join panel p on p.gid = a.next_gid
where p.spr_yes <= 0.05 + 1e-9 and p.spr_no <= 0.05 + 1e-9
  and p.snap_ts <= a.ts + interval 1440 minute
""").fetchall()
print('pairs rows', con.execute("select count(*) from pairs").fetchall()[0][0])

# per event-ticker: first post snapshot after ts, last pre snapshot <= ts
q = """
with post as (
  select *, row_number() over (partition by ev_ts, ev_pid, ticker, cell order by snap_ts) rn
  from pairs where snap_ts > ev_ts
), pre as (
  select *, row_number() over (partition by ev_ts, ev_pid, ticker, cell order by snap_ts desc) rn
  from pairs where snap_ts <= ev_ts
)
select 'post' kind, cell, count(*) n, count(distinct ticker) t, min((epoch(snap_ts)-epoch(ev_ts))/60) mn, quantile_cont((epoch(snap_ts)-epoch(ev_ts))/60,0.1) q10,
  quantile_cont((epoch(snap_ts)-epoch(ev_ts))/60,0.5) q50, quantile_cont((epoch(snap_ts)-epoch(ev_ts))/60,0.9) q90
from post where rn=1 group by 1,2
union all
select 'pre' kind, cell, count(*) n, count(distinct ticker) t, min((epoch(ev_ts)-epoch(snap_ts))/60) mn, quantile_cont((epoch(ev_ts)-epoch(snap_ts))/60,0.1) q10,
  quantile_cont((epoch(ev_ts)-epoch(snap_ts))/60,0.5) q50, quantile_cont((epoch(ev_ts)-epoch(snap_ts))/60,0.9) q90
from pre where rn=1 group by 1,2
order by 1,2
"""
print(con.execute(q).df().to_string())

# unique (ticker, entry_snapshot) latency rows for lag<=W
for W in [30,60,90,120,180,240,720]:
    qw = f"""
    with post as (
      select *, row_number() over (partition by ev_ts, ev_pid, ticker, cell order by snap_ts) rn
      from pairs where snap_ts > ev_ts and (epoch(snap_ts)-epoch(ev_ts))/60 <= {W}
    ), x as (
      select distinct ticker, snapshot_id, snap_ts, gid, game_et, cell from (
        select *, snapshot_id from pairs) where false
    )
    select count(*) from (select distinct ev_ts, ev_pid, ticker, cell from post where rn=1) z
    """
    # simpler: need snapshot_id in pairs; use snap_ts as key with ticker
    qw2 = f"""
    with post as (
      select *, row_number() over (partition by ev_ts, ev_pid, ticker, cell order by snap_ts) rn
      from pairs where snap_ts > ev_ts and (epoch(snap_ts)-epoch(ev_ts))/60 <= {W}
    )
    select cell, count(*) pairs,
      count(distinct (ticker, snap_ts)) unique_ticker_snap,
      count(distinct game_et) dates,
      sum(case when game_et<='2026-12-12' then 1 else 0 end) train_pairs,
      sum(case when game_et>='2026-12-13' then 1 else 0 end) test_pairs
    from post where rn=1 group by 1 order by 1
    """
    print('W', W, con.execute(qw2).df().to_dict('records'))

# outcome + dnp match on unique entries for W=120 teammate/opponent
cons = """
with post as (
  select *, row_number() over (partition by ev_ts, ev_pid, ticker, cell order by snap_ts) rn
  from pairs where snap_ts > ev_ts and (epoch(snap_ts)-epoch(ev_ts))/60 <= 120
), e as (
  select distinct ticker, snap_ts, gid, game_et, cell from post where rn=1
)
select e.cell, count(*) rows, count(r.ticker) with_y,
  count(b.pid) with_box, sum(case when b.dnp then 1 else 0 end) dnp
from e left join res r using(ticker)
left join panel p on p.ticker=e.ticker and p.snap_ts=e.snap_ts
left join box b on b.gid=e.gid and b.pid=p.pid
group by 1 order by 1
"""
print('coverage W120:', con.execute(cons).df().to_dict('records'))
