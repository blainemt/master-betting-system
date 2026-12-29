"""Wave H: read-only saved-route chronological tests. Never writes production data."""
import sys, json, sqlite3, math
from pathlib import Path
from collections import defaultdict, Counter
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
from sklearn.isotonic import IsotonicRegression
ROOT=Path(__file__).resolve().parents[3]; OUT=Path(__file__).parent
sys.path.insert(0,str(ROOT))
from scripts.model_reliability import model_source
from models.harness import norm_name
PT=ZoneInfo('America/Los_Angeles'); SEED=103030; DRAWS=5000

def stamp(s):
    if not s:return None
    d=datetime.fromisoformat(s.replace('Z','+00:00'))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)

def number(x):return isinstance(x,(float,int)) and not isinstance(x,bool) and math.isfinite(x) and 0<=x<=1

def unique_key(r):return tuple(r[k] for k in ('route','league','date','event_id','player','market','line','side'))

def collect():
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    c.execute('BEGIN')  # One stable read-only snapshot while recorder continues.
    ev={str(r['event_id']):dict(r) for r in c.execute('select * from events')}
    picks={r['id']:dict(r) for r in c.execute('select * from pick_log')}
    grades={(r['snapshot_id'],r['idx']):dict(r) for r in c.execute('select * from list_grades')}
    raw=[];excluded=Counter();live=Counter()
    def add(r,route,p,capture,grade,graded_at,version=None):
        lg=r.get('league');eid=str(r.get('event_id'));e=ev.get(eid,{})
        start=r.get('start_utc') or e.get('start_utc');side=r.get('selection');market=(r.get('market') or '').removeprefix('PROP:')
        if lg not in ('nba','nhl') or not r.get('player') or not market.startswith('player_') or side not in ('over','under'):return
        if not number(p):excluded[route+':missing_p']+=1;return
        if not start or not capture or stamp(capture)>=stamp(start):excluded[route+':not_pregame']+=1;return
        date=stamp(start).astimezone(PT).date().isoformat()
        if date>'2026-10-30':return
        live[(route,lg,date,str(grade))]+=1
        m=r.get('market_nv');m=m if number(m) else r.get('fair_prob');m=m if number(m) else r.get('market_prob')
        raw.append(dict(route=route,league=lg,date=date,event_id=eid,player=norm_name(r['player']),market=market,line=r.get('line'),side=side,p=float(p),m=float(m) if number(m) else None,capture=capture,graded_at=graded_at,y=int(grade=='win') if grade in ('win','loss') else None,model_version=version or r.get('model_version'),id=r.get('id'),game_complete=bool(e.get('completed')),blowout_high=r.get('blowout_high'),known_injury=r.get('known_injury')))
    for r in sorted(picks.values(),key=lambda r:(r.get('shown_at') or '',r['id'])):
        if not model_source(r):continue
        # cal_p is the saved presentation probability when available; raw otherwise.
        p=r.get('cal_p') if number(r.get('cal_p')) else r.get('model_prob')
        add(r,'pick_log',p,r.get('shown_at'),r.get('result'),r.get('graded_at'))
        add(r,'pick_log_raw',r.get('model_prob'),r.get('shown_at'),r.get('result'),r.get('graded_at'))
    for s in c.execute('select * from list_snapshots order by created_at,id'):
        if not s['tag'].startswith(('list:top100_all:','list:top50_props:','list:alt50:','list:unders')):continue
        route=s['tag'].rsplit(':',1)[0] if s['tag']!='list:unders' else 'list:unders'
        for i,r in enumerate(json.loads(s['rows_json'])):
            if r.get('prob_source') not in (None,'model') or r.get('calibration')=='market_blend':continue
            # Older list rows without source are not certified model rows.
            if r.get('prob_source') is None and s['tag']!='list:unders':continue
            g=grades.get((s['id'],i),{});pk=picks.get(r.get('pick_log_id'),{})
            grade=g.get('result') or pk.get('result') or r.get('result')
            ga=g.get('graded_at') or pk.get('graded_at') or r.get('graded_at')
            p=r.get('cal_p') if route=='list:unders' and number(r.get('cal_p')) else r.get('hit_prob')
            add(r,route,p,r.get('frozen_at') or r.get('shown_at') or s['created_at'],grade,ga)
    # Locked forecasts are a separate coverage comparator, not a new ranked board.
    for r0 in c.execute('select * from forecasts order by locked_at,id'):
        r=dict(r0);r['selection']='over';r['market']='PROP:'+(r['market'] or '')
        add(r,'forecast:'+r['model'],r['prob'],r['locked_at'],'win' if r['y']==1 else 'loss' if r['y']==0 else None,r['graded_at'],r['model'])
    c.close()
    unique={}
    for r in sorted(raw,key=lambda r:(stamp(r['capture']),str(r['id']))):
        k=unique_key(r)
        if k not in unique:unique[k]=r.copy()
        elif r['y'] is not None and (unique[k]['graded_at'] is None or stamp(r['graded_at'])<stamp(unique[k]['graded_at'])):
            unique[k].update(y=r['y'],graded_at=r['graded_at'],game_complete=r['game_complete'])
    # A full-game contract only enters evaluation after terminal completion.
    rows=[r for r in unique.values() if r['y'] is not None and r['game_complete']]
    return rows,dict(excluded),[dict(route=k[0],league=k[1],date=k[2],grade=k[3],raw_n=v) for k,v in sorted(live.items())],list(unique.values())

def stats(rows,key='p'):
    if not rows:return dict(n=0,games=0,dates=[],brier=None,logloss=None,ece=None,hit=None,reliability=[])
    p=np.array([r[key] for r in rows]);y=np.array([r['y'] for r in rows]);pc=np.clip(p,1e-6,1-1e-6);rel=[]
    for j in range(10):
        ix=np.minimum((p*10).astype(int),9)==j
        rel.append(dict(decile=j,n=int(ix.sum()),model=float(p[ix].mean()) if ix.any() else None,hit=float(y[ix].mean()) if ix.any() else None))
    return dict(n=len(rows),games=len(set((r['league'],r['event_id']) for r in rows)),dates=sorted(set(r['date'] for r in rows)),brier=float(np.mean((p-y)**2)),logloss=float(np.mean(-y*np.log(pc)-(1-y)*np.log1p(-pc))),ece=sum(v['n']*abs(v['model']-v['hit']) for v in rel if v['n'])/len(rows),hit=float(y.mean()),mean_p=float(p.mean()),reliability=rel)

def paired(rows):
    if not rows:return None
    games=sorted(set((r['league'],r['event_id']) for r in rows));ix={g:i for i,g in enumerate(games)};a=np.zeros((len(games),3))
    for r in rows:
        p,q=np.clip([r['p'],r['q']],1e-6,1-1e-6);y=r['y']
        a[ix[(r['league'],r['event_id'])]] += [(p-y)**2-(q-y)**2,-y*math.log(p)-(1-y)*math.log1p(-p)+y*math.log(q)+(1-y)*math.log1p(-q),1]
    draws=np.random.default_rng(SEED).integers(0,len(games),(DRAWS,len(games)));s=a[draws].sum(axis=1);z=s[:,:2]/s[:,2,None];v=a.sum(axis=0)
    return dict(brier_gain=float(v[0]/v[2]),logloss_gain=float(v[1]/v[2]),brier_ci=np.quantile(z[:,0],[.025,.975]).tolist(),logloss_ci=np.quantile(z[:,1],[.025,.975]).tolist(),draws=DRAWS)

def report(rows):return dict(before=stats(rows),after=stats(rows,'q') if rows and all('q' in r for r in rows) else None,gain=paired(rows) if rows and all('q' in r for r in rows) else None)

def earlier(rows,date,cut):return [r for r in rows if r['date']<date and r.get('graded_at') and stamp(r['graded_at'])<stamp(cut)]

def calibrate(rows):
    groups=defaultdict(list)
    for r in rows:groups[(r['route'],r['league'],r['side'])].append(r)
    scored=[];folds=[]
    for group,rs in sorted(groups.items()):
        for date in sorted(set(r['date'] for r in rs)):
            test=[r for r in rs if r['date']==date];cut=min(r['capture'] for r in test);train=earlier(rs,date,cut)
            if len(train)<100 or len(set(r['event_id'] for r in train))<10:continue
            iso=IsotonicRegression(out_of_bounds='clip').fit([r['p'] for r in train],[r['y'] for r in train]);w=len(train)/(len(train)+500)
            for r in test:scored.append(dict(r,q=float(np.clip((1-w)*r['p']+w*iso.predict([r['p']])[0],1e-6,1-1e-6))))
            folds.append(dict(group=group,date=date,n=len(train),games=len(set(r['event_id'] for r in train)),train_max_date=max(r['date'] for r in train),max_grade=max(r['graded_at'] for r in train),test_capture=cut,weight=w))
    return scored,folds

def selection(rows,mode='calibration'):
    before=[];after=[];short=[]
    for date in sorted(set(r['date'] for r in rows)):
        daily=[r for r in rows if r['date']==date];n=min(10,len(daily));a=sorted(daily,key=lambda r:(-r['p'],str(unique_key(r))))[:n]
        pool=daily if mode=='calibration' else [r for r in daily if not(.63<=r['p']<.85)] if mode=='band' else [r for r in daily if r['p']>=.70]
        b=sorted(pool,key=lambda r:(-r.get('q',r['p']) if mode=='calibration' else -r['p'],str(unique_key(r))))[:n]
        before+=a;after+=b
        if len(b)!=n:short.append(dict(date=date,required=n,available=len(b)))
    games=sorted(set((r['league'],r['event_id']) for r in before+after));idx={g:i for i,g in enumerate(games)};a=np.zeros((len(games),4))
    for k,rs in enumerate((before,after)):
        for r in rs:a[idx[(r['league'],r['event_id'])],2*k:2*k+2]+=[r['y'],1]
    ci=None;delta=None;valid=0
    if before and after:
        v=a.sum(axis=0);delta=float(v[2]/v[3]-v[0]/v[1]);draws=np.random.default_rng(SEED).integers(0,len(games),(DRAWS,len(games)));s=a[draws].sum(axis=1);ok=(s[:,1]>0)&(s[:,3]>0);valid=int(ok.sum());ci=np.quantile(s[ok,2]/s[ok,3]-s[ok,0]/s[ok,1],[.025,.975]).tolist()
    return dict(before=stats(before),after=stats(after,'q' if mode=='calibration' else 'p'),hit_delta=delta,hit_ci=ci,valid_draws=valid,shortfalls=short,pass_noninferiority=bool(ci and ci[0]>=0 and delta>=0 and not short))

def mover_test(rows):
    flags=json.loads((ROOT/'research/loop_runs/form_audit_2026-10-30/F_MOVER_ROWS.json').read_text());lookup={(r['league'],str(r['event_id']),norm_name(r['player']),r['market'].removeprefix('PROP:'),r['line'],r['selection']):r for r in flags}
    affected=[]
    for r in rows:
        f=lookup.get((r['league'],r['event_id'],r['player'],r['market'],r['line'],r['side']))
        if r['league']=='nhl' and f and f['mover'] and f['current_team_spell_prior_games']<10 and r['m'] is not None:affected.append(r)
    scored=[];folds=[]
    for route in sorted(set(r['route'] for r in affected)):
        rs=[r for r in affected if r['route']==route]
        for date in sorted(set(r['date'] for r in rs)):
            test=[r for r in rs if r['date']==date];cut=min(r['capture'] for r in test);train=earlier(rs,date,cut)
            if len(train)<25 or len(set(r['event_id'] for r in train))<5:continue
            d=np.array([r['m']-r['p'] for r in train]);y=np.array([r['y']-r['p'] for r in train]);w=float(np.clip(np.dot(d,y)/max(1e-12,np.dot(d,d)),0,1))*len(train)/(len(train)+100)
            scored.extend(dict(r,q=(1-w)*r['p']+w*r['m']) for r in test);folds.append(dict(route=route,date=date,n=len(train),weight=w,train_max_date=max(r['date'] for r in train)))
    return dict(available_by_route={route:stats([r for r in affected if r['route']==route]) for route in sorted(set(r['route'] for r in affected))},scored=report(scored),folds=folds,by_side={s:report([r for r in scored if r['side']==s]) for s in ('over','under')},status='NOT PROMOTED; minimum earlier affected sample / current incumbent certification required'),scored

def dependence(rows):
    # Exactly one earliest contract per player/game, no nested lines or repeated captures.
    events=defaultdict(dict)
    for r in sorted(rows,key=lambda r:(stamp(r['capture']),str(unique_key(r)))):
        if r['side']=='under':events[(r['league'],r['event_id'])].setdefault(r['player'],r)
    evs=[list(v.values()) for v in events.values() if len(v)>=2]
    pairs=[];details=[];by_market=defaultdict(list)
    for rs in evs:
        for r in rs:by_market[r['market']].append(r['y'])
    rates={k:np.mean(v) for k,v in by_market.items()}
    for rs in evs:
        ps=[r['p'] for r in rs];dist=np.array([1.])
        for p in ps:dist=np.convolve(dist,[1-p,p])
        vals=[]
        for i,r in enumerate(rs):
            for b in rs[i+1:]:
                pairs.append((r['y'],b['y']));vals.append((r['y']-rates[r['market']])*(b['y']-rates[b['market']]))
        details.append(dict(event_id=rs[0]['event_id'],n=len(rs),hits=sum(r['y'] for r in rs),expected_hits=sum(ps),independent_variance=sum(p*(1-p) for p in ps),squared_hit_residual=(sum(r['y'] for r in rs)-sum(ps))**2,independent_all_hit=float(dist[-1]),all_hit=int(all(r['y'] for r in rs)),mean_centered_pair_covariance=float(np.mean(vals)),independent_count_pmf=dist.tolist()))
    if not details:return dict(games=0,pairs=0)
    by_count={}
    for n in sorted(set(d['n'] for d in details)):
        ds=[d for d in details if d['n']==n];observed=[sum(d['hits']==k for d in ds)/len(ds) for k in range(n+1)]
        independent=np.mean([d['independent_count_pmf'] for d in ds],axis=0).tolist()
        by_count[str(n)]=dict(games=len(ds),observed_hit_pmf=observed,independent_hit_pmf=independent)
    differences=np.array([d['all_hit']-d['independent_all_hit'] for d in details])
    diff_boot=np.random.default_rng(SEED).choice(differences,(DRAWS,len(differences)),replace=True).mean(axis=1)
    a=np.array([d['mean_centered_pair_covariance'] for d in details]);boot=np.random.default_rng(SEED).choice(a,(DRAWS,len(a)),replace=True).mean(axis=1)
    return dict(hit_count_by_leg_count=by_count,all_hit_difference=float(differences.mean()),all_hit_difference_ci=np.quantile(diff_boot,[.025,.975]).tolist(),games=len(details),pairs=len(pairs),legs=sum(d['n'] for d in details),pearson_binary=float(np.corrcoef(np.array(pairs).T)[0,1]) if len(set(x for p in pairs for x in p))>1 else None,mean_centered_pair_covariance=float(a.mean()),covariance_ci=np.quantile(boot,[.025,.975]).tolist(),observed_all_hit=float(np.mean([d['all_hit'] for d in details])),independent_all_hit=float(np.mean([d['independent_all_hit'] for d in details])),observed_mean_squared_hit_residual=float(np.mean([d['squared_hit_residual'] for d in details])),independent_mean_variance=float(np.mean([d['independent_variance'] for d in details])),events=details,note='Diagnostic only; heterogeneous marginal miscalibration confounds residual variance; Pearson pair orientation follows capture order; pairs not independent samples.')

def supplementary_gate():
    panels={}
    for fname,label in [('E_RESOLVED_SAVED.json','E_recovered_raw'),('E_RANKED_LESS_PREDICTIONS.json','E_reconstructed_cal_blend')]:
        records=json.loads((ROOT/'research/loop_runs/form_audit_2026-10-30'/fname).read_text());rs=[]
        for r in records:
            if r['side']!='under' or r['stat']!='points' or r['line']!=.5:continue
            rs.append(dict(route=label,league='nhl',date=r['date'],event_id=str(r['event_id']),player=norm_name(r['player']),market='player_points',side='under',line=.5,p=r['incumbent'],y=int(r['y'])))
        panels[label]=dict(all=stats(rs),retained=stats([r for r in rs if r['p']>=.7]),rejected=stats([r for r in rs if r['p']<.7]),top10=selection(rs,'gate70'),note='Reused prior completed E artifact, not independent or current-incumbent-certified; no new raw outcomes added.')
    return panels

def main():
    rows,excluded,coverage,allrows=collect();scored,folds=calibrate(rows);results={}
    groups=sorted(set((r['route'],r['league'],r['side']) for r in rows))
    for group in groups:
        rs=[r for r in rows if (r['route'],r['league'],r['side'])==group];ss=[r for r in scored if (r['route'],r['league'],r['side'])==group]
        results['|'.join(group)]=dict(all=stats(rs),oos=report(ss),bands={label:report([r for r in ss if lo<=r['p']<hi]) for label,lo,hi in [('63_85',.63,.85),('85_plus',.85,1.000001)]},all_bands={label:stats([r for r in rs if lo<=r['p']<hi]) for label,lo,hi in [('63_85',.63,.85),('85_plus',.85,1.000001)]},top10=selection(ss),exclude_band_top10=selection(rs,'band'))
    gate={}
    for route in sorted(set(r['route'] for r in rows)):
        rs=[r for r in rows if r['route']==route and r['league']=='nhl' and r['side']=='under' and r['market']=='player_points' and r['line']==.5]
        if rs:gate[route]=dict(all=stats(rs),retained=stats([r for r in rs if r['p']>=.7]),rejected=stats([r for r in rs if r['p']<.7]),top10=selection(rs,'gate70'))
    gate.update(supplementary_gate())
    movers,moverrows=mover_test(rows)
    corr={}
    for route in sorted(set(r['route'] for r in rows)):
        if route.startswith('forecast:'):continue
        for lg in ('nba','nhl'):corr[route+'|'+lg]=dependence([r for r in rows if r['route']==route and r['league']==lg])
    result=dict(generated=datetime.now(timezone.utc).isoformat(),terminal_rows=len(rows),excluded=excluded,coverage=coverage,calibration=results,folds=folds,movers=movers,gate70=gate,dependence=corr,promotion=False,promotion_blocker='Historical captured-route estimators are not certified identical to current live incumbent (NHL split repair starts Oct31); no predictive promotion authorized by surrogate wins.')
    for name,obj in [('H_RESULTS.json',result),('H_ROWS.json',rows),('H_OOS_PREDICTIONS.json',scored),('H_MOVER_PREDICTIONS.json',moverrows),('H_COVERAGE.json',allrows)]:
        (OUT/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
    print('Wave H:',len(rows),'terminal saved contracts;',len(scored),'chronological eligible OOS rows; no promotion.')
    for k,v in results.items():
        if not k.startswith('forecast:'):print(k,'all',v['all']['n'],'OOS',v['oos']['before']['n'],'gain',v['oos']['gain'])
if __name__=='__main__':main()
