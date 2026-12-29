#!/usr/bin/env python3
"""Independently check the saved cohort, feature joins and score calculations."""
import hashlib, json, math
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[3]; HERE=Path(__file__).resolve().parent
result=json.loads((HERE/'results.json').read_text()); rows=json.loads((HERE/'rows.json').read_text())
for name,digest in result['sha256'].items(): assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest
g=pd.read_parquet(ROOT/'research/cbb_track_2026-11-30/data/games.parquet'); g['gid']=g.game_id.astype(str); g=g[~g.gid.duplicated(False)].set_index('gid')
s=pd.read_parquet(ROOT/'data/cbb/schedule_2027.parquet');s['gid']=s.game_id.astype(str);s['start']=pd.to_datetime(s.start_date,utc=True,errors='coerce');s=s.drop_duplicates('gid',keep='last').set_index('gid')
p=pd.read_parquet(ROOT/'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet');p=p[(p.series=='KXNCAAMBGAME')&(p.horizon=='last')];p=p[~p.ticker.duplicated(False)].set_index('ticker')
source=pd.read_parquet(ROOT/'research/cbb_track_2026-11-30/data/scored_contracts.parquet');source=source[(source.phase=='replay_2026')&(source.family=='winner')];source=source[~source.ticker.duplicated(False)].set_index('ticker')
fore=pd.read_parquet(ROOT/'research/cbb_track_2026-11-30/data/forecasts.parquet');fore['gid']=fore.game_id.astype(str);fore=fore[~fore.gid.duplicated(False)].set_index('gid')
assert len({r['gid'] for r in rows})==len({r['ticker'] for r in rows})==len(rows)==result['n']
for r in rows:
    gg=g.loc[r['gid']];ss=s.loc[r['gid']];pp=p.loc[r['ticker']];orig=source.loc[r['ticker']];ff=fore.loc[r['gid']];start=pd.Timestamp(r['start'])
    assert gg.neutral and ss.neutral_site and int(ss.venue_id)==r['venue_id'] and int(gg.home_id)==r['home_id'] and int(gg.away_id)==r['away_id']
    assert pd.Timestamp(gg.start_utc)==ss.start==start==pd.Timestamp(pp.scheduled_start_utc) and pd.Timestamp(pp.candle_end_utc)<start
    assert str(pp.game_id)==r['gid'] and pp.yes_sub_title==gg.home_name and pp.result in ('yes','no')
    assert r['y']==int(pp.result=='yes')==int(orig.y) and abs(r['ask']-float(pp.yes_ask))<1e-12 and abs(r['model']-float(orig.model))<1e-12
    assert abs(r['home_miles']-float(ff.home_travel_miles))<1e-4 and abs(r['away_miles']-float(ff.away_travel_miles))<1e-4
    for team,key in [(r['home_id'],'home_prior'),(r['away_id'],'away_prior')]:
        mask=(s.neutral_site==True)&(s.venue_id==r['venue_id'])&(s.start>=start-pd.Timedelta(days=7))&(s.start<start)&((s.home_id==team)|(s.away_id==team));c=s[mask]
        expected=set()
        for gid,z in c.iterrows():
            if z.start.date()>=start.date() or gid not in g.index:continue
            zgame=g.loc[gid]
            if zgame.final==True and zgame.neutral==True and pd.Timestamp(zgame.start_utc)==z.start and int(zgame.home_id)==int(z.home_id) and int(zgame.away_id)==int(z.away_id):expected.add(gid)
        assert expected=={z['game_id'] for z in r[key]}
    f=int(bool(r['home_prior']))-int(bool(r['away_prior']));d=max(-3,min(3,(r['away_miles']-r['home_miles'])/1000));assert f==r['f'] and abs(d*f-r['x'])<1e-12
    odds=math.log(r['model']/(1-r['model']))
    for key,adj in [('positive',.15*f*d),('negative',-.15*f*d),('positive_main',.15*f),('negative_main',-.15*f)]:assert abs(r[key]-1/(1+math.exp(-odds-adj)))<1e-12
for k,v in result['metrics'].items():
    bri=sum((r[k]-r['y'])**2 for r in rows)/len(rows)
    ll=sum(-(r['y']*math.log(max(.001,min(.999,r[k])))+(1-r['y'])*math.log(1-max(.001,min(.999,r[k])))) for r in rows)/len(rows)
    assert abs(v['brier']-bri)<1e-12 and abs(v['logloss']-ll)<1e-12
assert sum(r['y'] for r in rows)==result['hits'] and len({r['date'] for r in rows})==result['dates'] and sum(abs(r['x'])>1e-12 for r in rows)==result['nonzero_interaction']
out={'verified_rows':len(rows),'verified_input_hashes':len(result['sha256']),'scores':'independent direct sum','prior_history':'recomputed from schedule and final flags','bootstrap':'not independently reproduced','limitations':'does not independently verify geographic coordinates, complete historical schedule or historical quote/final custody'}
(HERE/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
