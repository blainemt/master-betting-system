#!/usr/bin/env python3
"""Generate append-only, pre-tip college paper forecasts; never reads prices.

Uses only results before the embargo-safe historical cutoff, not fresh game results.
No network, orders, live code, processes, or database access. Run from any directory.
"""
import argparse, hashlib, json, os, sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
sys.dont_write_bytecode = True
import numpy as np
import pandas as pd
import ratings_engine as re
P=Path(__file__).resolve().parent
ROOT=P.parents[3]
CBB=ROOT/'data/cbb'
HIST_CUTOFF='2026-11-26'  # exclusive ET game day; safely before r223 window
MODEL='cbb_eff_presafe_v1'

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def load_data(date):
    # Predicate excludes all 2026-27 results on/after Nov 26; no sealed outcomes.
    games=pd.read_parquet(P/'history_pre_2026-11-26.parquet')
    if not (games.game_day < HIST_CUTOFF).all(): raise ValueError('History crosses the embargo cutoff')
    games=games[games.final & games.season.between(2023,2027)].copy()
    # Schedule only: never load score/status/result columns for any later game.
    cols=['game_id','season','date','neutral_site','home_id','away_id','home_abbreviation','away_abbreviation']
    s=pd.read_parquet(CBB/'schedule_2027.parquet',columns=cols)
    s['start_utc']=pd.to_datetime(s.date,utc=True,errors='coerce')
    s=s[s.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')==date].copy()
    s=s.drop_duplicates('game_id')
    s['game_day']=s.start_utc.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    s['neutral']=s.neutral_site.fillna(False).astype(bool)
    s['home_abbr']=s.home_abbreviation; s['away_abbr']=s.away_abbreviation
    s['final']=False; s['home_conference']=np.nan; s['away_conference']=np.nan
    return games,s

def generate(date, now):
    expected = {
        'ratings_engine.py': '1e0ab8c9d9f053223ececd9aa051f10f83c4baa8e1fd6c4ce10fa2a17302e6fa',
        'calibration.json': '9dbf9f88622313675dba2cab92a897291efeba7bf5185bd59d690f6db892729f',
        'history_pre_2026-11-26.parquet': 'e3bfb128edff43d4c1aa1862b1346cc1c2544b3816496d2f515b843bf1575c66',
    }
    for name, digest in expected.items():
        if sha(P/name) != digest: raise ValueError('Frozen input changed: '+name)
    games,slate=load_data(date)
    slate=slate[slate.start_utc>pd.Timestamp(now)].copy()
    if slate.empty: return [],{'n_future':0,'history_games':len(games)}
    ids=pd.concat([games[['home_id','away_id']],slate[['home_id','away_id']]]).dropna()
    games=games[games.home_id.isin(ids.home_id) | games.away_id.isin(ids.away_id)]
    # Empty participation avoids backdating rosters; unknown continuity is shrunk.
    participation=pd.DataFrame(columns=['season','game_id','team_id','athlete_id','minutes'])
    universe=pd.concat([games,slate],ignore_index=True,sort=False)
    engine=re.RatingEngine(universe,participation)
    for season in (2023,2024,2025,2026,2027):
        before=games[games.season==season].copy()
        if before.empty: continue
        day=HIST_CUTOFF if season==2027 else '2026-09-01'
        ratings=engine.fit(season,day,before)
        if season!=2027: engine.previous=ratings
    cal=json.loads((P/'calibration.json').read_text())
    rows=[]
    for g in slate.itertuples(index=False):
        if pd.isna(g.home_id) or pd.isna(g.away_id): continue
        raw=engine.predict(ratings,g)
        group='early' if raw['min_games']<5 else 'regular'
        m=cal['targets']['margin']; t=cal['targets']['total']
        margin=m['intercept']+m['slope']*raw['raw_margin']; msd=m['residual_groups'][group]['sd']
        total=t['intercept']+t['slope']*raw['raw_total']; tsd=t['residual_groups'][group]['sd']
        spreads={str(x):float(re.gt_probability(margin,msd,-x,no_ties=True)) for x in (-20.5,-10.5,-5.5,-0.5,0.5,5.5,10.5,20.5)}
        totals={str(x):float(re.gt_probability(total,tsd,x)) for x in (120.5,130.5,140.5,150.5,160.5,170.5)}
        rows.append({'model_id':MODEL,'paper_only':True,'known_at':now.isoformat(),'game_id':int(g.game_id),
          'start_utc':g.start_utc.isoformat(),'slate_pt':date,'home':g.home_abbr,'away':g.away_abbr,
          'neutral':bool(g.neutral),'home_win_prob':float(re.gt_probability(margin,msd,0,no_ties=True)),
          'away_win_prob':float(1-re.gt_probability(margin,msd,0,no_ties=True)),
          'mean_home_margin':margin,'sd_home_margin':msd,'mean_total':total,'sd_total':tsd,
          'p_home_cover_by_home_handicap':spreads,'p_over_by_total':totals,
          'p_away_cover_by_home_handicap':{k:1-v for k,v in spreads.items()},
          'p_under_by_total':{k:1-v for k,v in totals.items()},'rating_input_cutoff_et_exclusive':HIST_CUTOFF,
          'ratings_min_games':raw['min_games'],'data_stale_by_design':True,
          'history_sha256':sha(P/'history_pre_2026-11-26.parquet'),
          'schedule_sha256':sha(CBB/'schedule_2027.parquet'),
          'engine_sha256':sha(P/'ratings_engine.py'),'calibration_sha256':sha(P/'calibration.json'),
          'prediction_code_sha256':sha(P/'predict.py')})
    return rows,{'n_future':len(rows),'history_games':len(games)}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--date',default=datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat()); a=ap.parse_args()
    datetime.strptime(a.date,'%Y-%m-%d')
    if a.date<'2026-12-04': raise SystemExit('Forward cohort begins Dec 4 PT')
    now=datetime.now(timezone.utc)
    rows,meta=generate(a.date,now)
    target=P/'forward_forecasts.jsonl'
    existing=set()
    if target.exists():
        for line in target.read_text().splitlines():
            r=json.loads(line); existing.add((r['model_id'],r['game_id']))
    add=[r for r in rows if (r['model_id'],r['game_id']) not in existing]
    if add:
        # Recheck the actual clock after computation: never write a tipped game.
        written_at=datetime.now(timezone.utc)
        add=[r for r in add if pd.Timestamp(r['start_utc'])>pd.Timestamp(written_at)]
        for r in add: r['known_at']=written_at.isoformat()
        with target.open('a') as f:
            for r in add: f.write(json.dumps(r,sort_keys=True,allow_nan=False)+'\n')
            f.flush(); os.fsync(f.fileno())
    print(json.dumps({'date':a.date,**meta,'written':len(add),'already_recorded':len(rows)-len(add),'path':str(target)}))
if __name__=='__main__': main()
