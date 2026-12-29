#!/usr/bin/env python3
"""Paper-only frozen CBB M_all capture: no settlement, trading, or production writes."""
import argparse, hashlib, json, math, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
SOURCE=ROOT/'research/model_continuous/cbb_rest_form_2026-12-02'
CAP=ROOT/'research/ncaab/capture'
DATA=ROOT/'data/cbb'
PT=ZoneInfo('America/Los_Angeles')
sys.path.insert(0,str(SOURCE))
from common import build_travel, REST_CAP, SHORT_DAYS, FORM_N, FORM_SHRINK, FORM_WINSOR
sys.path.insert(0,str(CAP))
from build_event_map import name_key

def now(): return datetime.now(timezone.utc)
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def parse(s): return pd.Timestamp(s).to_pydatetime().astimezone(timezone.utc)
def keyset(row, side):
    return {name_key(str(row[f'{side}_{k}'])) for k in ('name','display','abbr') if pd.notna(row.get(f'{side}_{k}'))}

def calc_p(model, vals):
    if any(not math.isfinite(float(v)) for v in vals): raise ValueError('missing_feature')
    z=float(model['intercept'])+sum(c*(float(v)-m)/s for c,v,m,s in zip(model['coef'],vals,model['mean'],model['sd']))
    return 1/(1+math.exp(-z)) if z>=0 else math.exp(z)/(1+math.exp(z))

def valid_pair(forecast_at, ask_at, tip, bid, ask):
    return forecast_at <= ask_at < tip and forecast_at < tip and 0 < bid <= ask < 1

def feature_rows(forecasts,games,hist,travel,model,today):
    # Only prior Pacific dates. The historical raw-margin reconstructions are
    # observed now, not representations of original issued forecasts.
    games=games.copy(); hist=hist.copy()
    rows=[]
    for r in forecasts.itertuples(index=False):
        base={'game_id':int(r.game_id),'game_day':str(r.game_day),'start_utc':str(r.start_utc),
              'home_id':int(r.home_id),'away_id':int(r.away_id), 'home_name':r.home_name,'away_name':r.away_name,
              'home_display':r.home_display,'away_display':r.away_display,'home_abbr':r.home_abbr,'away_abbr':r.away_abbr}
        try:
            if str(r.game_day)!=today: raise ValueError('different_day')
            if parse(r.start_utc)<=now(): raise ValueError('game_started')
            vals=[]; forms=[]
            for team in [r.home_id,r.away_id]:
                relevant=games[(games.game_day<today)&((games.home_id==team)|(games.away_id==team))]
                incomplete=relevant[(~relevant.final.fillna(False)) & (relevant.game_day >= (pd.Timestamp(today)-pd.Timedelta(days=14)).strftime('%Y-%m-%d'))]
                if len(incomplete): raise ValueError('prior_game_not_final')
                fin=relevant[relevant.final.fillna(False)&relevant.home_score.notna()&relevant.away_score.notna()]
                last=fin.game_day.max() if len(fin) else None
                days=(pd.Timestamp(today)-pd.Timestamp(last)).days if last else REST_CAP+30
                vals.append((min(days,REST_CAP),float(days<=SHORT_DAYS)))
                hh=hist[(hist.game_day<today)&(hist.season==r.season)&hist.final.fillna(False)&((hist.home_id==team)|(hist.away_id==team))].sort_values(['game_day','game_id']).tail(FORM_N)
                ids=set(fin.loc[fin.season==r.season].sort_values(['game_day','game_id']).tail(FORM_N).game_id)
                if ids!=set(hh.game_id) or hh[['raw_margin','home_score','away_score']].isna().any().any(): raise ValueError('prior_form_history_missing')
                residual=np.clip(hh.home_score-hh.away_score-model['b0']*hh.raw_margin,-FORM_WINSOR,FORM_WINSOR)
                forms.append(float((residual*np.where(hh.home_id==team,1,-1)).sum()/(len(hh)+FORM_SHRINK)))
            if int(r.game_id) not in travel.index: raise ValueError('missing_travel')
            tr=travel.loc[int(r.game_id)]
            if isinstance(tr,pd.DataFrame): raise ValueError('duplicate_travel')
            features={'raw_margin':float(r.raw_margin),'neutral':float(r.neutral),'rest_diff':float(vals[0][0]-vals[1][0]),'short_diff':vals[0][1]-vals[1][1], 'form_diff':forms[0]-forms[1], 'travel_diff':float((tr.away_miles-tr.home_miles)/1000)}
            p=calc_p(model,[features[k] for k in model['columns']])
            base.update(status='ok',features=features,p_home=p)
        except (ValueError,TypeError,OverflowError) as e: base.update(status='excluded',reason=str(e))
        rows.append(base)
    return rows

def matched(markets, forecasts):
    groups={}
    for m in markets:
        event=m.get('event_ticker',''); groups.setdefault(event,[]).append(m)
    output=[]; rejected=[]
    for event,ms in groups.items():
        try: day=datetime.strptime(event.split('-')[1][:7],'%y%b%d').date()
        except (ValueError,IndexError): continue
        if len(ms)!=2: rejected.append({'event':event,'reason':'not_two_contracts'}); continue
        names=[name_key(str(m.get('yes_sub_title') or '')) for m in ms]
        matches=[]
        for f in forecasts:
            if f['status']!='ok' or abs((datetime.fromisoformat(f['game_day']).date()-day).days)>1: continue
            h=keyset(f,'home'); a=keyset(f,'away')
            if len(set(names))==2 and sum(n in h for n in names)==1 and sum(n in a for n in names)==1: matches.append(f)
        if len(matches)!=1: rejected.append({'event':event,'reason':'identity_not_unique'}); continue
        f=matches[0]; ht=keyset(f,'home'); tip=parse(f['start_utc']); ft=parse(f['observed_at'])
        for m,n in zip(ms,names):
            try:
                bid=float(m['yes_bid_dollars']); ask=float(m['yes_ask_dollars']); observed_at=parse(m['_received_at'])
                if m.get('status') not in ('active','open') or not valid_pair(ft,observed_at,tip,bid,ask): raise ValueError('invalid_or_late_quote')
                p=f['p_home'] if n in ht else 1-f['p_home']
                output.append({'game_id':f['game_id'],'game_day':f['game_day'],'start_utc':f['start_utc'],'event_ticker':event,'ticker':m['ticker'],'side':'yes','team':m.get('yes_sub_title'),'model_p':p,'features':f['features'],'forecast_at':f['observed_at'],'ask_at':observed_at.isoformat(),'ask':ask,'bid':bid,'ask_size':m.get('yes_ask_size_fp'),'market_status':m['status']})
            except (TypeError,ValueError,KeyError): rejected.append({'ticker':m.get('ticker'),'reason':'invalid_or_late_quote'})
    return output,rejected

def get_markets():
    result=[]; cursor=''
    for _ in range(20):
        params={'series_ticker':'KXNCAAMBGAME','status':'open','limit':'1000'}
        if cursor: params['cursor']=cursor
        url='https://api.elections.kalshi.com/trade-api/v2/markets?'+urllib.parse.urlencode(params)
        req=urllib.request.Request(url,headers={'User-Agent':'CBB-paper-research/1.0'})
        with urllib.request.urlopen(req,timeout=20) as resp: obj=json.load(resp)
        at=now(); ms=obj.get('markets',[])
        for m in ms: m['_received_at']=at.isoformat()
        result.extend(ms); cursor=obj.get('cursor') or ''
        if not cursor or not ms: return result,at
        time.sleep(.35)
    raise RuntimeError('market pagination incomplete')

def write(path, obj):
    with path.open('x') as f: json.dump(obj,f,default=str,allow_nan=False,indent=1); f.write('\n'); f.flush(); os.fsync(f.fileno())

def once():
    started=now(); today=started.astimezone(PT).date().isoformat(); stamp=started.strftime('%Y%m%dT%H%M%S%fZ')
    out=HERE/'data'; out.mkdir(exist_ok=True)
    model=json.loads((HERE/'frozen_model.json').read_text())
    manifest=[json.loads(x) for x in (CAP/'forecasts/manifest.jsonl').read_text().splitlines() if x.strip()]
    entry=manifest[-1]; forecast_file=CAP/'forecasts'/entry['file']; history_file=CAP/'forecast_scratch/features.parquet'
    if sha(forecast_file)!=entry['output_sha256']: raise RuntimeError('forecast_hash_mismatch')
    if sha(DATA/'games.parquet')!=entry['inputs']['games.parquet']: raise RuntimeError('games_changed_since_forecast')
    if sha(ROOT/'research/cbb/model.py')!=entry['model_sha256']: raise RuntimeError('ratings_code_changed_since_forecast')
    if now()-parse(entry['created_at'])>timedelta(hours=4): raise RuntimeError('stale_forecast')
    # Copy bytes once in memory to avoid reading an actively replaced scratch file twice.
    import io
    history_bytes=history_file.read_bytes(); history=pd.read_parquet(io.BytesIO(history_bytes))
    games=pd.read_parquet(DATA/'games.parquet'); fc=pd.read_parquet(forecast_file)
    fc=fc[fc.game_day.astype(str)==today].copy()
    check=fc.merge(history[['game_id','raw_margin']],on='game_id',suffixes=('','_check'),validate='one_to_one')
    if len(check)!=len(fc) or (check.raw_margin-check.raw_margin_check).abs().max()>1e-10: raise RuntimeError('history_forecast_mismatch')
    schedule_files=[DATA/f'schedule_{y}.parquet' for y in range(2023,2028)]
    schedule_hashes={p.name:sha(p) for p in schedule_files}
    sched=pd.concat([pd.read_parquet(p) for p in schedule_files])
    travel=build_travel(sched,games).set_index('game_id')
    forecasts=feature_rows(fc,games,history,travel,model,today)
    observed=now()
    for f in forecasts:
        f['observed_at']=observed.isoformat()
        if f['status']=='ok' and observed>=parse(f['start_utc']): f.update(status='excluded',reason='forecast_late')
    meta={'run':stamp,'observed_at':observed.isoformat(),'forecast_manifest':entry,'history_sha256':hashlib.sha256(history_bytes).hexdigest(),'frozen_model_sha256':sha(HERE/'frozen_model.json'),'capture_script_sha256':sha(HERE/'capture.py'),'games_sha256':sha(DATA/'games.parquet'),'schedule_sha256':schedule_hashes,'forecast_count':len(forecasts),'forecasts':forecasts}
    if meta['games_sha256']!=entry['inputs']['games.parquet'] or any(sha(p)!=schedule_hashes[p.name] for p in schedule_files): raise RuntimeError('inputs_changed_during_read')
    write(out/f'{stamp}_forecasts.json',meta) # committed before any quote GET
    markets,at=get_markets()
    paired,rejected=matched(markets,forecasts)
    write(out/f'{stamp}_quotes.json',{'run':stamp,'quote_observed_at':at.isoformat(),'api':'https://api.elections.kalshi.com/trade-api/v2/markets','n_markets':len(markets),'paired':paired,'rejected':rejected})
    print(json.dumps({'run':stamp,'forecast_rows':len(forecasts),'eligible_forecasts':sum(f['status']=='ok' for f in forecasts),'paired_sides':len(paired),'rejected':len(rejected)}),flush=True)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--once',action='store_true'); args=ap.parse_args()
    deadline=time.monotonic()+2*60*60+20*60
    while time.monotonic()<deadline:
        try: once()
        except Exception as e:
            print(json.dumps({'at':now().isoformat(),'error':str(e)}),flush=True)
            if args.once: raise
        if args.once: return
        remaining=deadline-time.monotonic()
        if remaining>0: time.sleep(min(3600,remaining))
if __name__=='__main__': main()
