"""Chronological early-clinch replay; NEW E artifacts only."""
import os
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
import sys,json,math,sqlite3,importlib.util,hashlib
from pathlib import Path
from collections import defaultdict,Counter,deque
from datetime import datetime,date,timedelta
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy.special import expit,logit
from scipy.optimize import minimize
from scipy.stats import nbinom,poisson,norm
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from engine.matchup.early_clinch import Profile,GROUPS,rank_score
from models.harness import norm_name
OUT=ROOT/'research/loop_runs/matchup_2026-10-30';RAW=ROOT/'data/raw/matchup_E';SEED=103035

def collect():
    from scripts.model_reliability import model_source
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True,timeout=30);c.row_factory=sqlite3.Row
    fields="p.id,p.shown_at,p.league,p.event_id,p.player,p.market,p.selection,p.line,p.model_prob,p.cal_p,p.ranking_source,p.flags,p.start_utc,p.result,p.graded_at,p.model_version,e.completed,case when json_valid(p.entry_snapshot_json) then json_extract(p.entry_snapshot_json,'$.prob_source') else null end as prob_source"
    rows=[];excluded=Counter()
    for raw in c.execute("select "+fields+" from pick_log p left join events e on p.event_id=e.event_id where p.league in ('nba','nhl','nfl','cfb') and p.result in ('win','loss') and p.model_prob is not null order by p.shown_at,p.id"):
        r=dict(raw);p=r.get('cal_p') if isinstance(r.get('cal_p'),(int,float)) else r.get('model_prob')
        if not isinstance(p,(float,int)) or not 0<=p<=1 or not model_source(r) or r.get('prob_source') not in [None,'model'] or 'placed_in_game' in (r.get('flags') or ''):excluded['not_model_source']+=1;continue
        if not r.get('completed') or not r.get('start_utc') or not r.get('shown_at'):excluded['incomplete_or_missing_timestamp']+=1;continue
        start=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00'));capture=datetime.fromisoformat(r['shown_at'].replace('Z','+00:00'))
        if start.tzinfo is None or capture.tzinfo is None or capture>=start:excluded['not_proven_pregame']+=1;continue
        if r['selection'] not in ['over','under'] or not (r['market'] or '').removeprefix('PROP:').startswith('player_'):excluded['not_fullgame_player_prop']+=1;continue
        day=start.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
        if day>'2026-10-30':continue
        rows.append(dict(route='pick_log',league=r['league'],date=day,event_id=str(r['event_id']),player=norm_name(r['player']),market=(r['market'] or '').removeprefix('PROP:'),line=r['line'],side=r['selection'],p=float(p),capture=r['shown_at'],graded_at=r['graded_at'],y=int(r['result']=='win'),id=r['id'],model_version=r['model_version']))
    c.close();unique={}
    for r in rows:
        key=tuple(r[k] for k in ['league','date','event_id','player','market','line','side']);unique.setdefault(key,r)
    out=list(unique.values());(OUT/'E_POSTED_INPUTS.json').write_text(json.dumps(dict(extracted_at=datetime.now().astimezone().isoformat(),rows=out,excluded=dict(excluded),limitation='pick_log issuance snapshots only; current source parity uncertified; list payloads not assumed raw model'),indent=1));print('posted frozen',len(out),flush=True)
    return out

def pseudo_p(own,line,side,stat):
    x=np.array([r['full'] for r in own[-10:]]);mu=float(x.mean());var=float(x.var())
    if 'yds' in stat:
        sd=max(float(x.std()),abs(mu)*.35,5);p=float(norm.sf(line,mu,sd)) if side=='over' else float(norm.cdf(line,mu,sd))
    else:
        v=max(var,mu*1.2,mu+.01);n=mu*mu/max(v-mu,.01);pr=n/(n+mu) if mu>0 else .999
        p=float(nbinom.sf(math.floor(line),max(n,.01),pr)) if side=='over' else float(nbinom.cdf(math.ceil(line)-1,max(n,.01),pr))
    return float(np.clip(p,.001,.999))

def build(sport,posted,pseudo=True,suffix="",pseudo_start="2024-01-01",panel_tag=""):
    f=pd.read_pickle(RAW/f'{sport}{panel_tag}_panel.pkl.gz');f['path']=f.path.apply(lambda p:np.asarray(p,dtype=np.float32));records=f.to_dict('records');del f
    byday=defaultdict(list);requests=defaultdict(list);excluded=Counter();names=defaultdict(set);outcomes={}
    bridge_path=OUT/'E_EVENT_BRIDGES.json'
    if bridge_path.exists():events=json.loads(bridge_path.read_text())
    else:
        c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
        events={str(e['event_id']):dict(e) for e in c.execute("select event_id,league,home_abbr,away_abbr,start_utc from events where league in ('nba','nhl','nfl','cfb')")};c.close();bridge_path.write_text(json.dumps(events,indent=1))
    schedules=pd.read_csv(ROOT/'data/raw/nfl_games.csv').fillna('') if sport=='nfl' else None
    native_espn={str(r['game_id']):str(int(float(r['espn']))) for r in schedules.to_dict('records') if r.get('espn') not in ['',None]} if schedules is not None else {}
    def canonical(a):
        return {'NJ':'NJD','LA':'LAK','SJ':'SJS','TB':'TBL','MON':'MTL','UTAH':'UTA'}.get(a,a)
    def bridge_ok(r,game):
        if sport in ['nba','cfb']:return game==r['event_id']
        if sport=='nfl':return native_espn.get(game)==r['event_id']
        e=events.get(r['event_id'],{});p=ROOT/'data/raw/nhl_box'/f'{game}.json'
        if not p.exists():p=RAW/f'nhl_box_{game}.json'
        if not p.exists() or not e.get('home_abbr') or not e.get('away_abbr'):return False
        bb=json.loads(p.read_text());return (canonical(e['home_abbr']),canonical(e['away_abbr']))==(canonical(bb['homeTeam']['abbrev']),canonical(bb['awayTeam']['abbrev']))

    for r in records:
        byday[r['date']].append(r);names[(r['date'],norm_name(r['name']),r['stat'])].add((r['game'],r['player']));outcomes[(r['game'],r['player'],r['stat'])]=r
    statmap={'player_shots_on_goal':'shots','player_points_rebounds_assists':'pra'}
    for r in posted:
        if r['league']!=sport:continue
        stat=statmap.get(r['market'],r['market'].removeprefix('player_'));keys=names.get((r['date'],r['player'],stat),set())
        if len(keys)!=1:excluded['missing_or_ambiguous_PBP_name_date_stat']+=1;continue
        game,player=next(iter(keys));box=outcomes[(game,player,stat)]
        # NBA uses ESPN native event identity. Other native IDs bridge unique same-day name.
        if not bridge_ok(r,game):excluded['event_native_bridge_missing_or_mismatch']+=1;continue
        if r['line'] is None:excluded['missing_line']+=1;continue
        y=int(box['full']>r['line']) if r['side']=='over' else int(box['full']<r['line'])
        if box['full']==r['line'] or (r['y'] is not None and y!=r['y']):excluded['push_or_box_grade_mismatch']+=1;continue
        cut=min(r['date'],datetime.fromisoformat(r['capture'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat())
        requests[cut].append(dict(r,game=game,player_id=player,stat=stat,actual=box['full'],cp=box['cp'],path=box['path'],cut=cut))
    own=defaultdict(lambda:deque(maxlen=40));league=defaultdict(deque);result=[];timing=[];duration={'nba':12,'nhl':20,'nfl':15,'cfb':15}[sport];ncp=2 if sport=='nhl' else 3
    first_test='2025-01-01' if sport=='nfl' else '2026-01-01'
    for day in sorted(set(byday)|set(requests)):
        lower=(date.fromisoformat(day)-timedelta(days=365)).isoformat();priors={}
        for stat,h in league.items():
            while h and h[0]['date']<lower:h.popleft()
            z=list(h);priors[stat]=[z[i] for i in np.linspace(0,len(z)-1,min(len(z),256),dtype=int)] if z else []
        cache={}
        def profile(player,stat):
            k=(player,stat)
            if k not in cache:cache[k]=Profile(list(own[k]),priors.get(stat,[]),day,ncp,duration)
            return cache[k]
        def emit(box,line,side,p,cohort,extra=None):
            pf=profile(box['player'],box['stat']);d=pf.predict(line,side)
            if d is None:
                excluded['insufficient_own_history_or_league_prior']+=1;return
            assert d['features_asof']<day
            if box['full']==line:return
            y=int(box['full']>line) if side=='over' else int(box['full']<line)
            d['empirical_gap']=d['empirical']-p;d['late_bust_missing']=d['late_bust'] is None;d['late_bust']=d['late_bust'] if d['late_bust'] is not None else 1.
            r=dict(sport=sport,date=box['date'],cut=day,game=box['game'],player=box['player'],name=box['name'],stat=box['stat'],side=side,line=line,p=p,y=y,cohort=cohort,early=d['checkpoint'][1],safe_half=d['half_safe'],late_bust=d['late_bust'],empirical=d['empirical'],features_asof=d['features_asof'],cp_pred=d['checkpoint'],actual=box['full'],q1=box['cp'][0],half=box['cp'][1],q3=box['cp'][2] if ncp==3 else None)
            for col in GROUPS['combined']:r[col]=float(d[col])
            r['rank_early']=rank_score(p,d,side);r['exposure_available']=d['exposure_available'];r['history_n']=d['history_n']
            if extra:r.update(extra)
            result.append(r)
            if cohort=='posted_saved_model':
                td=d;timing.append(dict(actual_path=np.asarray(box['path']).tolist(),actual_full=box['full'],game=box['game'],date=box['date'],player=box['player'],stat=box['stat'],line=line,side=side,full_p=td['empirical'],checkpoint=td['checkpoint'],late_bust=td['late_bust'],time_cdf_file=f'E_{sport.upper()}_TIMING_DISTRIBUTIONS.json',features_asof=td['features_asof']))
        for r in requests.get(day,[]):
            box=outcomes[(r['game'],r['player_id'],r['stat'])];emit(box,float(r['line']),r['side'],r['p'],'posted_saved_model',dict(route=r['route'],capture=r['capture'],graded_at=r['graded_at'] or datetime.now().astimezone().isoformat(),grade_source='completed_box_reconciled_E' if r['y'] is None else 'saved_pick_log'))
        # Include earlier feature rows for monthly fits, not only the test window.
        if pseudo and day>=pseudo_start:
            for box in sorted(byday.get(day,[]),key=lambda b:hashlib.sha256((sport+'|'+b['game']+'|'+b['player']+'|'+b['stat']).encode()).digest())[:64]:
                h=list(own[(box['player'],box['stat'])])
                if len(h)<5:continue
                mu=np.mean([r['full'] for r in h[-10:]])
                for line in sorted(set(max(.5,math.floor(mu*m)+.5) for m in [.5,.8,1.2,1.5])):
                    for side in ['over','under']:emit(box,line,side,pseudo_p(h,line,side,box['stat']),'pseudo')
        for box in byday.get(day,[]):
            own[(box['player'],box['stat'])].append(box);league[box['stat']].append(box)
        if day.endswith('01'):print(sport,day,'feature rows',len(result),flush=True)
    df=pd.DataFrame(result) if result else pd.read_pickle(OUT/f'E_{sport.upper()}_FEATURES.pkl.gz').head(0).copy();df['is_test']=df.date>=first_test
    df.to_pickle(OUT/f'E_{sport.upper()}{suffix}_FEATURES.pkl.gz');(OUT/f'E_{sport.upper()}{suffix}_TIMING.json').write_text(json.dumps(timing,indent=1));(OUT/f'E_{sport.upper()}{suffix}_JOIN.json').write_text(json.dumps(dict(posted_rows=int((df.cohort=='posted_saved_model').sum()),exclusions=dict(excluded),timing_rows=len(timing)),indent=2));return df

def fit_predict(df):
    fits=[];test_parts=[]
    for (cohort,stat,side),frame in df.groupby(['cohort','stat','side']):
        frame=frame.copy();frame['fold']=frame.cut.str[:7]+'-01'
        for fold,test in frame[frame.is_test].groupby('fold'):
            train=frame[frame.date<fold]
            # Saved grades must already be available by fit midnight PT.
            if cohort=='posted_saved_model':
                cutoff=datetime.fromisoformat(fold).replace(tzinfo=ZoneInfo('America/Los_Angeles')).isoformat()
                train=train.loc[train.graded_at.apply(lambda s:bool(s) and datetime.fromisoformat(s.replace('Z','+00:00'))<datetime.fromisoformat(cutoff)).astype(bool)]
            part=test.copy();part['empirical_blend']=.75*part.p+.25*part.empirical
            for group,cols in GROUPS.items():
                part[group]=part.p
                if len(train)<200 or train.game.nunique()<20:
                    fits.append(dict(cohort=cohort,stat=stat,side=side,fold=fold,group=group,n=len(train),games=int(train.game.nunique()),status='blocked_insufficient_earlier_rows_games'));continue
                assert train.date.max()<fold
                x=train[cols].to_numpy(float);xt=part[cols].to_numpy(float);scale=np.maximum(x.std(axis=0),.1);x=np.nan_to_num(x/scale);xt=np.nan_to_num(xt/scale);x=np.clip(x,-10,10);xt=np.clip(xt,-10,10)
                off=logit(np.clip(train.p.to_numpy(),.001,.999));y=train.y.to_numpy();age=(pd.Timestamp(fold)-pd.to_datetime(train.date)).dt.days.to_numpy();w=2**(-age/60)
                def objective(b):
                    z=off+x@b;pr=expit(z);return float(np.sum(w*(np.logaddexp(0,z)-y*z))+10*b@b),x.T@(w*(pr-y))+20*b
                opt=minimize(objective,np.zeros(len(cols)),jac=True,method='L-BFGS-B',options={'maxiter':100})
                if not opt.success:fits.append(dict(cohort=cohort,stat=stat,side=side,fold=fold,group=group,status='optimizer_failed',message=str(opt.message)));continue
                part[group]=expit(logit(np.clip(part.p.to_numpy(),.001,.999))+np.clip(xt@opt.x,-.5,.5))
                fits.append(dict(cohort=cohort,stat=stat,side=side,fold=fold,group=group,n=len(train),games=int(train.game.nunique()),train_max_date=train.date.max(),status='fit',coefficients=opt.x.tolist(),scale=scale.tolist()))
            test_parts.append(part)
    return pd.concat(test_parts,ignore_index=True),fits

def metrics(df,col):
    p=df[col].to_numpy();y=df.y.to_numpy();pc=np.clip(p,1e-6,1-1e-6);rel=[]
    for i in range(10):
        mask=np.minimum((p*10).astype(int),9)==i;rel.append(dict(decile=i,n=int(mask.sum()),pred=float(p[mask].mean()) if mask.any() else None,hit=float(y[mask].mean()) if mask.any() else None))
    tiers=[]
    for lo,hi in [(.6,.7),(.7,.85),(.85,1.000001)]:
        ix=(p>=lo)&(p<hi);tiers.append(dict(tier=f'{lo:.2f}-{min(hi,1):.2f}',n=int(ix.sum()),mean_p=float(p[ix].mean()) if ix.any() else None,hit=float(y[ix].mean()) if ix.any() else None))
    return dict(n=len(df),games=int(df.game.nunique()),dates=int(df.date.nunique()),brier=float(np.mean((p-y)**2)) if len(df) else None,ll=float(np.mean(-y*np.log(pc)-(1-y)*np.log1p(-pc))) if len(df) else None,ece=sum(r['n']*abs(r['pred']-r['hit']) for r in rel if r['n'])/max(len(df),1),deciles=rel,tiers=tiers)

def bootstrap(a):
    # a game × [Brier gain sum, LL gain sum, row count], bounded batch memory.
    if not len(a):return None
    rng=np.random.default_rng(SEED);samples=[]
    for k in range(0,5000,50):
        ix=rng.integers(0,len(a),(min(50,5000-k),len(a)));s=a[ix].sum(axis=1);samples.append(s[:,:2]/s[:,2,None])
    z=np.concatenate(samples);s=a.sum(axis=0);return dict(brier_gain=float(s[0]/s[2]),ll_gain=float(s[1]/s[2]),brier_ci=np.quantile(z[:,0],[.025,.975]).tolist(),ll_ci=np.quantile(z[:,1],[.025,.975]).tolist(),draws=5000,clusters=len(a))

def gain(df,col):
    if not len(df):return None
    p=np.clip(df.p.to_numpy(),1e-6,1-1e-6);q=np.clip(df[col].to_numpy(),1e-6,1-1e-6);y=df.y.to_numpy();a=pd.DataFrame(dict(game=df.game.to_numpy(),b=(p-y)**2-(q-y)**2,l=-y*np.log(p)-(1-y)*np.log1p(-p)+y*np.log(q)+(1-y)*np.log1p(-q),n=1)).groupby('game')[['b','l','n']].sum().to_numpy();return bootstrap(a)

def select(df,score,n,mode):
    out=[];short=[]
    for day,z in df.groupby('date'):
        z=z[z.p>=.6].sort_values([score,'game','player','stat','line','side'],ascending=[False,True,True,True,True,True]);seen=set();legs=[]
        for ix,r in z.iterrows():
            # Never put two conflicting/overlapping lines for one player in an entry.
            key=r.game if mode=='one_per_game' else (r.game,r.player)
            if key in seen:continue
            seen.add(key);legs.append(ix)
            if len(legs)==n:break
        if len(legs)<n:short.append(day);continue
        out.extend(legs)
    return df.loc[out],short

def selectors(df,col):
    result={};df=df.copy();factor=.75+.25*np.where(df.side=='over',df.early,1-df.late_bust);df['weighted']=df[col]*factor
    for mode in ['one_per_game','same_game_unique_player']:
        for n in [6,10,16]:
            a,sa=select(df,'p',n,mode);b,sb=select(df,'weighted',n,mode);common=sorted(set(a.date)&set(b.date));a=a[a.date.isin(common)];b=b[b.date.isin(common)]
            ba={d:dict(hit=float(z.y.mean()),all_hit=int(z.y.all()),games=sorted(set(z.game))) for d,z in a.groupby('date')};bb={d:dict(hit=float(z.y.mean()),all_hit=int(z.y.all()),games=sorted(set(z.game))) for d,z in b.groupby('date')}
            # Slate clusters are connected sets of games and preserve within-slate dependence.
            deltas=np.array([[bb[d]['hit']-ba[d]['hit'],bb[d]['all_hit']-ba[d]['all_hit'],1.] for d in common]);ci=bootstrap(deltas)
            if ci:ci=dict(hit_gain=ci['brier_gain'],hit_ci=ci['brier_ci'],all_hit_gain=ci['ll_gain'],all_hit_ci=ci['ll_ci'],draws=ci['draws'],slate_clusters=ci['clusters'])
            # Also required game-clustered top-N mean-leg noninferiority.
            sums=defaultdict(lambda:np.zeros(4))
            for arm,z in enumerate([a,b]):
                for g,gg in z.groupby('game'):sums[g][arm*2:arm*2+2]+=[gg.y.sum(),len(gg)]
            top_ci=None
            if sums:
                arr=np.array(list(sums.values()));rng=np.random.default_rng(SEED);ds=[]
                for k in range(0,5000,100):
                    zz=arr[rng.integers(0,len(arr),(100,len(arr)))].sum(axis=1);ok=(zz[:,1]>0)&(zz[:,3]>0);ds.extend((zz[ok,2]/zz[ok,3]-zz[ok,0]/zz[ok,1]).tolist())
                top_ci=np.quantile(ds,[.025,.975]).tolist() if ds else None
            result[f'{mode}/{n}']=dict(slates=len(common),legs_before=len(a),legs_after=len(b),games=len(set(a.game)|set(b.game)),dates=common,insufficient_before=len(sa),insufficient_after=len(sb),hit_before=float(a.y.mean()) if len(a) else None,hit_after=float(b.y.mean()) if len(b) else None,all_hit_before=sum(r['all_hit'] for r in ba.values()),all_hit_after=sum(r['all_hit'] for r in bb.values()),slate_paired_gain=ci,topN_game_cluster_hit_ci=top_ci,decision='RESEARCH ONLY: no certified current-incumbent/parlay promotion')
    return result

def evaluate(df,sport):
    results={};cols=['empirical_blend']+list(GROUPS)
    for cohort,part in df.groupby('cohort'):
        for col in cols:
            affected=part[abs(part[col]-part.p)>1e-10];r=dict(n=len(part),affected_n=len(affected),gain=gain(affected,col),sides={})
            for side,z in part.groupby('side'):r['sides'][side]=dict(before=metrics(z,'p'),after=metrics(z,col),gain=gain(z,col))
            r['decision']='NOT PROMOTED: pseudo baseline' if cohort=='pseudo' else 'NOT PROMOTED: saved historical model provenance; insufficient earlier fit/selector gate may additionally fail'
            results[f'{cohort}/{col}']=r
        # Ranking-only scores keep the exact incumbent probabilities: proper gains0.
        results[f'{cohort}/selectors_rank_only']=selectors(part,'p')
        results[f'{cohort}/selectors_combined']=selectors(part,'combined')
        results[f'{cohort}/timing_diagnostic']=dict(n=len(part),games=int(part.game.nunique()),dates=int(part.date.nunique()),first_date=part.date.min(),last_date=part.date.max(),half_cross_over=float((part[part.side=='over'].half>part[part.side=='over'].line).mean()),half_safe_under=float((part[part.side=='under'].half<part[part.side=='under'].line).mean()),late_bust_observed_under=float((part[(part.side=='under')&(part.half<part.line)].y==0).mean()))
    (OUT/f'E_{sport.upper()}_RESULTS.json').write_text(json.dumps(results,indent=2,allow_nan=False));return results

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--sport',required=True);p.add_argument('--reuse',action='store_true');p.add_argument('--collect',action='store_true');p.add_argument('--oct30',action='store_true');p.add_argument('--features-only',action='store_true');a=p.parse_args()
    posted=collect() if a.collect or not (OUT/'E_POSTED_INPUTS.json').exists() else json.loads((OUT/'E_POSTED_INPUTS.json').read_text())['rows']
    if a.oct30:
        extra=build(a.sport,json.loads((OUT/'E_OCT30_POSTED_INPUTS.json').read_text())['rows'],pseudo=True,suffix='_OCT30',pseudo_start='2026-10-30')
        before=OUT/f'E_{a.sport.upper()}_RESULTS.json';(OUT/f'E_{a.sport.upper()}_PRE_OCT30_RESULTS.json').write_bytes(before.read_bytes())
        base=pd.read_pickle(OUT/f'E_{a.sport.upper()}_FEATURES.pkl.gz');base=base[base.date!='2026-10-30']
        df=pd.concat([base,extra],ignore_index=True).drop_duplicates(['cohort','game','player','stat','line','side'])
        df.to_pickle(OUT/f'E_{a.sport.upper()}_FEATURES_WITH_OCT30.pkl.gz')
    else:df=pd.read_pickle(OUT/f'E_{a.sport.upper()}_FEATURES.pkl.gz') if a.reuse else build(a.sport,posted)
    print(a.sport,'features',len(df),flush=True)
    if a.features_only:return
    scored,fits=fit_predict(df);del df
    scored.to_pickle(OUT/f'E_{a.sport.upper()}_SCORED.pkl.gz');(OUT/f'E_{a.sport.upper()}_FITS.json').write_text(json.dumps(fits,indent=1));evaluate(scored,a.sport);print(a.sport,'COMPLETE; no promotion',flush=True)
if __name__=='__main__':main()
