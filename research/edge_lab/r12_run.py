"""Preregistered NFL compound-play shape comparison; offline, read-only inputs."""
from collections import defaultdict, Counter
import csv
import gzip
import json
import math
from pathlib import Path
import sqlite3
import subprocess
import sys
import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import norm
from scipy.fft import rfft, irfft, next_fast_len

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r5_run as r5
from edge_lab.stats import bh
ROOT=r5.ROOT
RUN=ROOT/'research/loop_runs/edge_r12_2026-10-31'
COMMIT='72b33e8'
CONFIG=[('player_reception_yds',('WR',),'receiving'),('player_reception_yds',('TE',),'receiving'),
 ('player_reception_yds',('RB',),'receiving'),('player_rush_yds',('RB',),'rushing'),
 ('player_rush_yds',('QB',),'rushing'),('player_receptions',('WR','TE','RB'),'catch')]
COLS=['game_id','game_date','season','season_type','week','receiver_player_id','rusher_player_id',
 'pass_attempt','rush_attempt','receiving_yards','rushing_yards','complete_pass','two_point_attempt','play_type']


def sources():
    paths={}
    for p in (ROOT/'data/raw/nfl_v2/sources').glob('*.json'):
        d=json.loads(p.read_text());url=d.get('url','')
        for year in range(2020,2026):
            if f'/pbp/play_by_play_{year}.csv.gz' in url:
                body=p.with_suffix('.csv.gz')
                if body.is_file(): paths[year]=(body,p,url)
    if set(paths)!=set(range(2020,2026)): raise ValueError('Missing registered play sources')
    return paths


def load_history():
    games={r['game_id']:r for r in csv.DictReader((ROOT/'data/raw/nfl_games.csv').open())}
    weekly={}
    files=[ROOT/'data/raw/nfl_games.csv']
    for year in range(2020,2026):
        p=ROOT/f'data/raw/nfl_week_{year}.csv';files.append(p)
        for row in csv.DictReader(p.open()):
            if row['season_type']!='REG' or not 1<=int(row['week'])<=18 or row['game_id'] not in games: continue
            key=(row['game_id'],row['player_id'])
            if key in weekly: raise ValueError('Ambiguous weekly identity')
            weekly[key]=dict(row,date=games[row['game_id']]['gameday'])
    plays=defaultdict(lambda:dict(receiving=[],catch=[],rushing=[]))
    manifest=[]
    for year,(path,meta,url) in sorted(sources().items()):
        files.extend([path,meta]); count=0
        for chunk in pd.read_csv(path,usecols=COLS,chunksize=30000,low_memory=False):
            chunk=chunk[(chunk.season_type=='REG') & chunk.week.between(1,18) & (chunk.two_point_attempt!=1) & (chunk.play_type!='no_play')]
            for row in chunk.itertuples(index=False):
                if row.pass_attempt==1 and isinstance(row.receiver_player_id,str) and row.complete_pass in (0,1):
                    gain=0. if row.complete_pass==0 else row.receiving_yards
                    if pd.notna(gain) and float(gain).is_integer():
                        key=(row.game_id,row.receiver_player_id)
                        if key in weekly and weekly[key]['date']==row.game_date:
                            plays[key]['receiving'].append(int(gain));plays[key]['catch'].append(int(row.complete_pass));count+=1
                if row.rush_attempt==1 and isinstance(row.rusher_player_id,str) and pd.notna(row.rushing_yards) and float(row.rushing_yards).is_integer():
                    key=(row.game_id,row.rusher_player_id)
                    if key in weekly and weekly[key]['date']==row.game_date:
                        plays[key]['rushing'].append(int(row.rushing_yards));count+=1
        manifest.append(dict(year=year,path=str(path.relative_to(ROOT)),url=url,marks=count))
        print('plays',year,count,flush=True)
    history=defaultdict(list); exclusions=Counter()
    for key,row in sorted(weekly.items()):
        marks=plays.get(key,dict(receiving=[],catch=[],rushing=[]))
        for kind in ('receiving','rushing','catch'):
            if kind in ('receiving','catch'):
                ok=(sum(marks['receiving'])==float(row['receiving_yards'] or 0) and sum(marks['catch'])==float(row['receptions'] or 0))
            else: ok=sum(marks[kind])==float(row['rushing_yards'] or 0)
            if not ok: exclusions[kind+'_weekly_reconciliation_mismatch']+=1;continue
            history[row['player_id'],kind].append(dict(gid=key[0],date=row['date'],position=row['position'],marks=marks[kind]))
    for rows in history.values():rows.sort(key=lambda r:(r['date'],r['gid']))
    return weekly,history,files,dict(exclusions),manifest


def compound(marks,m,line):
    marks=np.asarray(marks,dtype=int);lo=int(marks.min());hi=int(marks.max())
    mu=float(m*marks.mean());var=float(m*marks.var())
    if var==0: return float(mu>line),float(mu>line),mu,var
    pmf=np.bincount(marks-lo,minlength=hi-lo+1)/len(marks)
    size=m*(hi-lo)+1;nfft=next_fast_len(size)
    out=irfft(rfft(pmf,nfft)**m,nfft)[:size]
    if out.min() < -1e-10: raise ValueError('Convolution numerical fault')
    out=np.maximum(out,0);out/=out.sum()
    support=np.arange(size)+m*lo
    # Engineering invariants ensure no circular convolution or moment advantage.
    if not np.isclose(out@support,mu,atol=1e-7) or not np.isclose(out@((support-mu)**2),var,atol=1e-5):
        raise ValueError('Convolution moment mismatch')
    return float(out[support>line].sum()),float(norm.sf((math.floor(line)+.5-mu)/math.sqrt(var))),mu,var


def build(weekly,history):
    path=ROOT/'data/odds_hist.db';db=sqlite3.connect(f'file:{path}?mode=ro',uri=True);db.row_factory=sqlite3.Row
    db.execute('BEGIN')
    _,modal,cov=r5.ev.contracts(db,ROOT/'data','americanfootball_nfl',sorted({c[0] for c in CONFIG}),include_quotes=True)
    db.close()
    panels=defaultdict(list);exclusions=defaultdict(Counter)
    with gzip.open(RUN/'quote_history_receipts.jsonl.gz','wt') as receipt:
        for h,(market,positions,kind) in enumerate(CONFIG,1):
            for row in modal:
                if row['market']!=market or int(row['gid'][:4]) not in (2023,2024,2025):continue
                wk=weekly.get((row['gid'],row['pid']))
                if not wk or wk['position'] not in positions:continue
                qs=[q for q in row['quotes'] if r5.valid(q)]
                reason=None
                if not r5.half(row['line']):reason='non_half_target'
                elif len(qs)<2:reason='fewer_than_two_books'
                elif len({r5.ev.utc(q['commence_time']) for q in qs})!=1:reason='conflicting_game_starts'
                if reason:exclusions[h][reason]+=1;continue
                cutoff=min([row['date']]+[r5.ev.local_date(q['snapshot_ts']) for q in qs])
                past=[r for r in history.get((row['pid'],kind),[]) if r['date']<cutoff and r['position']==wk['position']][-25:]
                marks=[v for r in past for v in r['marks']]
                if len(past)<10 or len(marks)<30:exclusions[h]['insufficient_prior_games_or_marks']+=1;continue
                m=max(1,math.floor(np.mean([len(r['marks']) for r in past])+.5))
                if m>80 or max(abs(v) for v in marks)>150:exclusions[h]['unsupported_mark_or_count']+=1;continue
                cp,gp,mu,var=compound(marks,m,row['line'])
                cp=float(np.clip(cp,1e-6,1-1e-6));gp=float(np.clip(gp,1e-6,1-1e-6))
                p0=float(np.median([r5.ev.devig(q['over_price'],q['under_price']) for q in qs]))
                z={k:row[k] for k in ('event_id','gid','pid','date','player','line','actual','y')}
                z.update(season=int(row['gid'][:4]),sport='americanfootball_nfl',position=wk['position'],
                    p0=p0,books=len(qs),features=[math.log(row['line']+.5),float(logit(cp)-logit(p0))],
                    normal_features=[math.log(row['line']+.5),float(logit(gp)-logit(p0))],
                    raw_candidate=cp,raw_base=gp,mu=mu,variance=var,opportunities=m,
                    feature_max_date=max(r['date'] for r in past),quote_cutoff=cutoff)
                for side in ('over','under'):
                    z[side+'_decimal'],z[side+'_book'],z[side+'_snapshot']=r5.observed_median(qs,side)
                assert z['feature_max_date']<z['quote_cutoff']<=z['date']
                receipt.write(json.dumps(dict(hypothesis=f'R12-{h:02}',event_id=row['event_id'],pid=row['pid'],
                    quotes=qs,history=past,opportunities=m,mu=mu,variance=var,raw_candidate=cp,raw_base=gp))+'\n')
                panels[h].append(z)
    return panels,{str(k):dict(v) for k,v in exclusions.items()},{k:v for k,v in cov.items() if k not in ('unmatched','push_modal_references','push_contracts')}


def evaluate(h,cohort):
    cohort=sorted(cohort,key=lambda r:(r['date'],r['event_id'],r['pid']))
    train=[r for r in cohort if r['season'] in (2023,2024)];test=[r for r in cohort if r['season']==2025]
    info=dict(id=f'R12-{h:02}',market=CONFIG[h-1][0],positions=CONFIG[h-1][1],
        train_n=len(train),train_games=len({r['event_id'] for r in train}),test_n=len(test),test_games=len({r['event_id'] for r in test}),
        train_dates=[min((r['date'] for r in train),default=None),max((r['date'] for r in train),default=None)],
        test_dates=[min((r['date'] for r in test),default=None),max((r['date'] for r in test),default=None)])
    rows=[]
    if len(train)<500 or info['train_games']<50 or not test: info['unavailable']='insufficient earlier fit or test cohort'
    else:
        assert max(r['date'] for r in train)<min(r['date'] for r in test)
        try:
            normal_train=[dict(r,features=r['normal_features']) for r in train]
            normal_test=[dict(r,features=r['normal_features']) for r in test]
            base,info['basefit']=r5.fit_predict(normal_train,normal_test,21,True)
            cand,info['candidatefit']=r5.fit_predict(train,test,21,True)
            for r,b,c in zip(test,base,cand):
                oe=c*r['over_decimal']-1;ue=(1-c)*r['under_decimal']-1
                side='over' if oe>=ue else 'under';selected=bool(max(oe,ue)>=.03 and abs(c-r['p0'])>=.03)
                profit=float(r[side+'_decimal']-1 if bool(r['y'])==(side=='over') else -1) if selected else None
                rows.append(dict(r,base=float(b),candidate=float(c),selected=selected,selected_side=side if selected else '',profit=profit))
        except RuntimeError as error:info['unavailable']=str(error)
    y=np.array([r['y'] for r in rows]);p0=np.array([r['p0'] for r in rows]);b=np.array([r['base'] for r in rows]);c=np.array([r['candidate'] for r in rows])
    vals=dict(A=r5.loss(y,p0)-r5.loss(y,c),B=r5.loss(y,b)-r5.loss(y,c),
        C=[r['profit'] for r in rows if r['selected']],D=(y-b)**2-(y-c)**2)
    info['endpoints']={}
    for e,k in enumerate('ABCD',1):
        seed=20261101+100*h+e
        events=[r['event_id'] for r in rows if k!='C' or r['selected']]
        info['endpoints'][k]=dict(r5.infer(vals[k],events,seed),seed=seed)
    if rows:
        info['scores']={name:dict(logloss=float(np.mean(r5.loss(y,p))),brier=float(np.mean((y-p)**2))) for name,p in [('market',p0),('base',b),('candidate',c)]}
    bets=[r for r in rows if r['selected']]
    info['bet_summary']=dict(wins=sum(r['profit']>0 for r in bets),losses=sum(r['profit']<0 for r in bets),sides=dict(Counter(r['selected_side'] for r in bets)))
    return info,rows


def main():
    RUN.mkdir(exist_ok=True,parents=True)
    assert subprocess.check_output(['git','show',COMMIT+':research/edge_lab/HYPOTHESES_R12.md'],cwd=ROOT)==(HERE/'HYPOTHESES_R12.md').read_bytes()
    weekly,history,files,history_exclusions,plays=load_history()
    panels,exclusions,coverage=build(weekly,history)
    result=dict(prereg_commit=COMMIT,protocol_sha256=r5.digest(HERE/'HYPOTHESES_R12.md'),runner_sha256=r5.digest(Path(__file__)),
        family_size=24,bootstrap_reps=9999,bh_level=.1,history_exclusions=history_exclusions,play_sources=plays,coverage=coverage,
        hypotheses=[],live_comparison='Unavailable: no certified timestamp-safe current-serving forecasts for this historical cohort',
        measured_clv=False,network_calls=0,odds_api_spend=0)
    with gzip.open(RUN/'predictions.jsonl.gz','wt') as f:
        for h in range(1,7):
            info,rows=evaluate(h,panels[h]);info['exclusions']=exclusions.get(str(h),{})
            result['hypotheses'].append(info)
            for row in rows:f.write(json.dumps(dict(hypothesis=info['id'],**row))+'\n')
            print(info['id'],info['endpoints'],flush=True)
    endpoints=[h['endpoints'][k] for h in result['hypotheses'] for k in 'ABCD']
    for e,q in zip(endpoints,bh([e['p'] for e in endpoints])):e['q']=q
    for h in result['hypotheses']:
        c=h['endpoints']['C']
        h['roi_bh_discovery']=bool(c['q']<=.1 and c['effect'] is not None and c['effect']>0)
        h['go']=bool(c['n']>=200 and c['games']>=100 and all(e['q']<=.1 and e['ci'][0] is not None and e['ci'][0]>0 for e in h['endpoints'].values()))
        h['promoted']=False;h['flag']='OFF'
    result['survivors']=[h['id'] for h in result['hypotheses'] if h['roi_bh_discovery']]
    result['go']=[h['id'] for h in result['hypotheses'] if h['go']]
    files.append(ROOT/'data/odds_hist.db')
    result['source_files']=[dict(path=str(p.relative_to(ROOT)),sha256=r5.digest(p)) for p in sorted(set(files))]
    for name in ['quote_history_receipts.jsonl.gz','predictions.jsonl.gz']:
        result[name+'_sha256']=r5.digest(RUN/name)
    (HERE/'results_r12.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print('Survivors',result['survivors'],'GO',result['go'],flush=True)

if __name__=='__main__':main()
