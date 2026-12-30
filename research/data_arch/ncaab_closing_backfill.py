#!/usr/bin/env python3
"""Backfill NCAAB closing lines (ESPN core odds, free) for seasons 2014-2023 into the lake.
Completed games: ESPN's listed line is the final/closing line. Resumable via sqlite checkpoint.
Read-only on all existing DBs. Output: data/lake/sport=ncaab/table=closing_lines_espn/season=YYYY/part.parquet
"""
import json, sqlite3, time, os, sys, urllib.request, concurrent.futures as cf
import duckdb, pyarrow as pa, pyarrow.parquet as pq
ROOT='/workspace/master-betting'
OUT=f'{ROOT}/data/lake/sport=ncaab/table=closing_lines_espn'
CKPT=f'{ROOT}/data/lake/_raw/ncaab_odds_ckpt.sqlite'
os.makedirs(os.path.dirname(CKPT), exist_ok=True)
db=sqlite3.connect(CKPT, check_same_thread=False)
db.execute('create table if not exists done(game_id integer primary key, season integer, status text, payload text)')
db.commit()
seasons=[int(x) for x in (sys.argv[1:] or range(2014,2024))]
games=duckdb.sql(f"select season, cast(id as bigint) id, game_date from '{ROOT}/data/lake/sport=ncaab/table=schedule/*/*.parquet' where season in ({','.join(map(str,seasons))}) and status_type_completed").fetchall()
done={r[0] for r in db.execute('select game_id from done where status in (\'ok\',\'none\')')}
todo=[g for g in games if g[1] not in done]
print(time.strftime('%H:%M:%S'), 'games', len(games), 'todo', len(todo), flush=True)
def num(x):
    try: return float(x)
    except: return None
def fetch(g):
    season, gid, gd = g
    url=f'https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/events/{gid}/competitions/{gid}/odds?limit=100'
    for a in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'}), timeout=30) as r:
                d=json.load(r)
            rows=[]
            for i in d.get('items',[]):
                h=i.get('homeTeamOdds') or {}; aw=i.get('awayTeamOdds') or {}
                cl=i.get('close') if isinstance(i.get('close'), dict) else None
                sp=num(i.get('spread')); tot=num(i.get('overUnder'))
                if sp is None and tot is None and h.get('moneyLine') is None: continue
                rows.append(dict(game_id=gid, season=season, game_date=str(gd), provider_id=str((i.get('provider') or {}).get('id')),
                    book=(i.get('provider') or {}).get('name'), home_spread=sp, away_spread=(-sp if sp is not None else None),
                    home_spread_odds=num(h.get('spreadOdds')), away_spread_odds=num(aw.get('spreadOdds')),
                    home_ml=num(h.get('moneyLine')), away_ml=num(aw.get('moneyLine')), total=tot,
                    over_odds=num(i.get('overOdds')), under_odds=num(i.get('underOdds')), has_close_block=bool(cl), source_url=url))
            return g, ('ok' if rows else 'none'), rows
        except urllib.error.HTTPError as e:
            if e.code==404: return g, 'none', []
            time.sleep(2*(a+1))
        except Exception:
            time.sleep(2*(a+1))
    return g, 'error', []
n=0; t0=time.time()
with cf.ThreadPoolExecutor(6) as ex:
    for g, st, rows in ex.map(fetch, todo):
        db.execute('insert or replace into done values (?,?,?,?)', (g[1], g[0], st, json.dumps(rows)))
        n+=1
        if n%500==0:
            db.commit(); print(time.strftime('%H:%M:%S'), n, '/', len(todo), f'{n/(time.time()-t0):.1f}/s', flush=True)
db.commit()
# write parquet per season
allrows=[]
for gid, season, st, payload in db.execute('select * from done'):
    allrows += json.loads(payload)
if allrows:
    t=pa.Table.from_pylist(allrows)
    for s in sorted(set(t.column('season').to_pylist())):
        sub=t.filter(pa.compute.equal(t.column('season'), s))
        d=f'{OUT}/season={s}'; os.makedirs(d, exist_ok=True)
        pq.write_table(sub, f'{d}/part.parquet')
    cov=duckdb.sql(f"select season, count(distinct game_id) games_with_lines, count(*) rows from '{OUT}/season=*/*.parquet' group by 1 order by 1").fetchall()
    print('coverage', cov, flush=True)
print(time.strftime('%H:%M:%S'), 'DONE', flush=True)
