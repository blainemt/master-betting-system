"""Fixed wave C experiments; writes only C research artifacts."""
import sys,json,math
from pathlib import Path
from collections import defaultdict,Counter
from datetime import datetime,timezone,date
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'research/loop_runs/gap_register_2026-10-30'))
from engine.matchup.calib_cells import earlier,tier,cell_predict,beta_predict,consensus,blend_predict,decay,stamp,stat_blend_predict
import h_calibration
h_calibration.SEED=103031
from h_calibration import stats,paired,selection
OUT=ROOT/'research/loop_runs/matchup_2026-10-30'


def wilson(w,n):
    if not n:return None
    z=1.95996398454;p=w/n;den=1+z*z/n
    mid=(p+z*z/(2*n))/den;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [mid-h,mid+h]


def descriptive(rs,key='p'):
    v=stats(rs,key);v['wilson95']=wilson(sum(r['y'] for r in rs),len(rs))
    for b in v['reliability']:
        b['wilson95']=wilson(round(b['hit']*b['n']),b['n']) if b['n'] else None
    return v


def report(rs):
    v=dict(before=descriptive(rs),after=descriptive(rs,'q'),gain=paired(rs))
    v['score_pass']=bool(v['gain'] and v['gain']['brier_ci'][0]>0 and v['gain']['logloss_ci'][0]>0 and v['before']['games']>=2)
    return v


def tier_report(rs):
    return {t:report([r for r in rs if tier(r['p'])==t]) for t in ('<60','60-70','70-85','85+')}


def main():
    rows=json.loads((OUT/'C_ROWS.json').read_text())
    for r in rows:
        try:q=json.loads(r.get('book_prices') or '[]')
        except (ValueError,TypeError):q=[]
        r.update(consensus(q,r) if isinstance(q,list) else consensus([],r))
        r.pop('book_prices',None)
    cohorts=defaultdict(list)
    for r in rows:cohorts[(r['route'],r['league'])].append(r)
    reliability={};results={};predictions=[];folds=[];market_coverage={};regimes={}
    for (route,lg),rs in sorted(cohorts.items()):
        label=route+'|'+lg
        reliability[label]={}
        for market in ['ALL']+sorted({r['market'] for r in rs}):
            for side in ('over','under'):
                ss=[r for r in rs if r['side']==side and (market=='ALL' or r['market']==market)]
                for t in ('<60','60-70','70-85','85+'):
                    reliability[label][market+'|'+side+'|'+t]=descriptive([r for r in ss if tier(r['p'])==t])
        market_coverage[label]=dict(rows=len(rs),multi_book=sum(r['consensus'] is not None for r in rs),raw_market=sum(r.get('m') is not None and r.get('raw_p') is not None for r in rs),sharp_soft=sum(r['sharp'] is not None and r['soft'] is not None for r in rs),books=dict(Counter(b for r in rs for b in r['books'])))
        anchors={'nba':'2026-10-20','nhl':'2026-10-06','nfl':'2026-09-10','cfb':'2026-08-29'}
        weeks=defaultdict(list)
        for r in rs:
            week=(date.fromisoformat(r['date'])-date.fromisoformat(anchors[lg])).days//7
            weeks[str(week)].append(r)
        regimes[label]={k:descriptive(v) for k,v in weeks.items()}
        for mode in ('cell','tail','cap','beta','recency','consensus','stack','stack_stat','sharp_soft'):
            scored=[]
            for day in sorted({r['date'] for r in rs}):
                test=[r for r in rs if r['date']==day];cut=min(r['capture'] for r in test);train=earlier(rs,day,cut)
                if len(train)<100 or len({r['event_id'] for r in train})<10:continue
                assert all(r['date']<day and stamp(r['graded_at'])<stamp(cut) for r in train)
                params=None
                if mode in ('cell','tail','cap','recency'):
                    ss=[dict(r,q=cell_predict(train,r,mode)) for r in test]
                elif mode=='beta':ss=[dict(r,q=q) for r,q in zip(test,beta_predict(train,test))]
                elif mode=='stack_stat':ss,params=stat_blend_predict(train,test)
                elif mode in ('consensus','stack'):
                    ss,params=blend_predict(train,test,mode)
                else:
                    def agree(r):return (r['p']-.5)*(r['sharp']-r['soft'])>0
                    tr=[r for r in train if r['sharp'] is not None and r['soft'] is not None]
                    ss=[];params={}
                    if len(tr)>=100 and len({r['event_id'] for r in tr})>=10:
                        for flag in (False,True):
                            sub=[r for r in tr if agree(r)==flag];ws=[decay(r,day) for r in sub]
                            params[str(flag)]=max(-.15,min(.15,sum(w*(r['y']-r['p']) for w,r in zip(ws,sub))/(100+sum(ws))))
                        ss=[dict(r,q=max(1e-6,min(1-1e-6,r['p']+params[str(agree(r))]))) for r in test if r['sharp'] is not None and r['soft'] is not None]
                if not ss:continue
                folds.append(dict(panel=label,candidate=mode,date=day,train_n=len(train),train_games=len({r['event_id'] for r in train}),train_max_date=max(r['date'] for r in train),max_grade=max(r['graded_at'] for r in train),test_capture=cut,test_n=len(ss),params=params))
                scored.extend(ss)
            result=report(scored);result['tiers']=tier_report(scored)
            result['candidate_tiers']={t:descriptive([r for r in scored if tier(r['q'])==t],'q') for t in ('<60','60-70','70-85','85+')}
            result['by_side']={s:dict(report([r for r in scored if r['side']==s]),tiers=tier_report([r for r in scored if r['side']==s]),top10=selection([r for r in scored if r['side']==s])) for s in ('over','under')}
            result['by_stat']={m:dict(report([r for r in scored if r['market']==m]),by_side={s:dict(report([r for r in scored if r['market']==m and r['side']==s]),tiers=tier_report([r for r in scored if r['market']==m and r['side']==s])) for s in ('over','under')}) for m in sorted({r['market'] for r in scored})}
            result['gate_pass']=bool(result['score_pass'] and all(result['tiers'][t]['score_pass'] for t in ('70-85','85+')) and all(v['top10']['pass_noninferiority'] for v in result['by_side'].values()))
            result['promoted']=False
            result['decision']='NOT PROMOTED: current-live parity unverified; historical saved-route diagnostic only'+('' if result['gate_pass'] else '; score/tier/selector gate also fails')
            results[label+'|'+mode]=result
            predictions.extend(dict(r,candidate=mode) for r in scored)
            print(label,mode,'n',result['before']['n'],'gain',result['gain'],'gate',result['gate_pass'],flush=True)
    obj=dict(generated=datetime.now(timezone.utc).isoformat(),reliability=reliability,candidates=results,folds=folds,market_coverage=market_coverage,regime_by_week=regimes,promotion=False,sports_coverage={lg:dict(n=sum(r['league']==lg for r in rows),routes=sorted({r['route'] for r in rows if r['league']==lg})) for lg in ('nba','nhl','nfl','cfb')},notes=['Historical saved-route probabilities, not certified current-live incumbent.','Routes overlap; do not sum n across routes.','Wilson intervals descriptive and do not account for game clustering.','Week anchors are calendar proxies; insufficient weeks cannot establish drift.'])
    (OUT/'C_RESULTS.json').write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
    with (OUT/'C_OOS.jsonl').open('w') as f:
        for r in predictions:f.write(json.dumps(r,allow_nan=False)+'\n')
    print('NO PROMOTION; flags remain default OFF')

if __name__=='__main__':main()
