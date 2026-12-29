"""Offline W31; public cached inputs, read-only SQLite, no live code writes."""
import sys,json,re,sqlite3,subprocess,math
from pathlib import Path
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from collections import defaultdict
import numpy as np
from scipy.stats import nbinom
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from models import nba
from models.harness import norm_name
from scripts import fit_cal_blend as fc
OUT=Path(__file__).resolve().parent; RAW=ROOT/'data/raw'; ET=ZoneInfo('America/New_York')
ST=['points','rebounds','assists','threes']; ALLST=['minutes']+ST
FLOORS={'points':[10,15,20],'rebounds':[2,4,6],'assists':[2,4],'threes':[1,2]}
VAR=['top2_delta','samepos_starter_delta']
def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def boxes():
    seen={}; teams=set()
    for folder in ['nba_v2/box','nba_box']:
        for p in sorted((RAW/folder).glob('*.json')):
            d=json.loads(p.read_text()); start=dt(d['date']); day=start.astimezone(ET).date().isoformat()
            for t in d.get('players',[]):
                team=t['team']['displayName'];teams.add(team)
                for s in t.get('statistics',[])[:1]:
                    for a in s.get('athletes',[]):
                        v=dict(zip(s.get('keys',[]),a.get('stats',[])))
                        try:mins=float(v.get('minutes','0'))
                        except (ValueError,TypeError):continue
                        if a.get('didNotPlay') or mins<=0:continue
                        def num(k):return float(v.get(k,0) or 0)
                        def made(k):return float(str(v.get(k,'0-0')).split('-')[0])
                        def attempted(k):return float(str(v.get(k,'0-0')).split('-')[-1])
                        athlete=a['athlete'];pos=athlete.get('position',{}).get('abbreviation','')
                        seen[(str(d['id']),str(athlete['id']))]=dict(gid=str(d['id']),pid=str(athlete['id']),name=athlete['displayName'],team=team,date=day,start=start.isoformat(),minutes=mins,points=num('points'),rebounds=num('rebounds'),assists=num('assists'),threes=made('threePointFieldGoalsMade-threePointFieldGoalsAttempted'),usage=attempted('fieldGoalsMade-fieldGoalsAttempted')+.44*attempted('freeThrowsMade-freeThrowsAttempted')+num('turnovers'),starter=int(a.get('starter',False)),position=next((x for x in 'GFC' if x in pos),None))
    return sorted(seen.values(),key=lambda r:(r['date'],r['gid'],r['pid'])),teams

def reports(teams):
    cache=RAW/'nba_injury_pdf/w31_parsed_v1.json'
    if cache.exists(): archive=json.loads(cache.read_text())
    else:
        archive=[]
        for p in sorted((RAW/'nba_injury_pdf').glob('*.pdf')):
            text=subprocess.run(['pdftotext','-layout',str(p),'-'],capture_output=True,text=True,check=True).stdout
            head=re.search(r'Injury Report:\s*(\d{2}/\d{2}/\d{2,4})\s+(\d{1,2}:\d{2}\s*[AP]M)',text)
            if not head:continue
            stamp=datetime.strptime(' '.join(head.groups()).replace('  ',' '),'%m/%d/%y %I:%M %p').replace(tzinfo=ET).isoformat()
            team=None;day=None
            for line in text.splitlines():
                # Page headers repeat; team carries across pages only, never guessed from player identity.
                date=re.match(r'\s*(\d{2}/\d{2}/\d{4})\s',line)
                if date:day=datetime.strptime(date[1],'%m/%d/%Y').date().isoformat();team=None
                matches=[x for x in teams if x in line]
                if matches:team=max(matches,key=len)
                fields=re.split(r'\s{2,}',line.strip()); ix=next((i for i,x in enumerate(fields) if x in ('Out','Doubtful','Questionable','Probable','Available')),None)
                if ix is None or ix<1 or not team or not day:continue
                name=fields[ix-1]
                if ',' not in name:continue
                last,first=name.split(',',1)
                archive.append(dict(day=day,team=team,name=norm_name(first.strip()+' '+last.strip()),status=fields[ix],detail=' '.join(fields[ix+1:]),available=stamp,source='archive'))
        cache.write_text(json.dumps(archive))
    c=sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
    snaps=[]
    for r in c.execute("SELECT * FROM injury_snapshot WHERE league='nba'"):
        available=max(dt(r['fetched_at']),dt(r['report_time']) if r['report_time'] else dt(r['fetched_at']))
        snaps.append(dict(team=r['team'],name=norm_name(r['player']),status=r['status'],detail=r['detail'] or '',available=available.isoformat(),source='snapshot'))
    c.close();return archive,snaps

class Status:
    def __init__(self,archive,snaps):
        self.arch=defaultdict(list);self.snap=defaultdict(list)
        for r in archive:self.arch[(r['day'],r['team'])].append(r)
        for r in snaps:self.snap[r['team']].append(r)
    def at(self,day,team,decision):
        rows=self.arch[(day,team)]+self.snap[team];out={};latest={};known=False;sources=set()
        for r in rows:
            stamp=dt(r['available'])
            if stamp>decision:continue
            # Do not carry yesterday's status into today's slate.
            if stamp.astimezone(ET).date().isoformat()!=day:continue
            known=True;sources.add(r['source']);name=r['name']
            if name not in latest or stamp>latest[name]:out[name]=r;latest[name]=stamp
        return out,known,sources

def rotation(team,day,history,latest_team):
    by=defaultdict(list)
    for r in history[team]:
        if r['date'][:4] < str(int(day[:4])-(day[5:7]<'08')):continue
        # Same NBA season only.
        if int(r['date'][:4])-(r['date'][5:7]<'08')!=int(day[:4])-(day[5:7]<'08'):continue
        by[r['pid']].append(r)
    out=[]
    for pid,h in by.items():
        h=h[-10:]
        if len(h)<3 or latest_team[pid]!=team or (datetime.fromisoformat(day)-datetime.fromisoformat(h[-1]['date'])).days>30:continue
        mins=sum(r['minutes'] for r in h)/len(h)
        if mins<20:continue
        out.append(dict(pid=pid,name=norm_name(h[-1]['name']),position=h[-1]['position'],starter=sum(r['starter'] for r in h)/len(h)>=.5,usage=sum(r['usage'] for r in h)/sum(r['minutes'] for r in h)))
    return sorted(out,key=lambda p:p['usage'],reverse=True)

def exposure(own,rot,status):
    outs=[p for p in rot if p['pid']!=own['pid'] and status.get(p['name'],{}).get('status','').lower()=='out' and 'g league' not in status.get(p['name'],{}).get('detail','').lower()]
    return [int(any(p in rot[:2] for p in outs)),int(any(p['starter'] and p['position'] and p['position']==own['position'] for p in outs))]

def return_risk(own,rot,status,prior_exposures,prior_out_names=()):
    """Paper display only: require explicit return status, never infer return from omission."""
    if not prior_exposures:return []
    prior=np.mean(prior_exposures,axis=0); flags=[]
    for p in rot:
        if p['pid']==own['pid'] or p['name'] not in prior_out_names:continue
        status_value=status.get(p['name'],{}).get('status','').lower()
        if status_value not in ('available','probable','active'):continue
        top=p in rot[:2] and prior[0]>0
        same=p['starter'] and p['position'] and p['position']==own['position'] and prior[1]>0
        if top or same:flags.append('role may shrink on teammate return: '+p['name'])
    return flags

def build(rows,status):
    by=defaultdict(list);teams=defaultdict(list);latest={};tot=dict.fromkeys(ALLST,0.);out=[];coverage=defaultdict(int)
    daily=defaultdict(list)
    for r in rows:daily[r['date']].append(r)
    for day,batch in sorted(daily.items()):
        league={k:tot[k]/tot['minutes'] if tot['minutes'] else v for k,v in zip(ST,[.46,.18,.11,.05])};team_cache={}
        for r in batch:
            h=by[r['pid']];f=nba.feats(h,league)
            if not f:continue
            if h[-1]['team']!=r['team']:
                coverage['target_team_changed']+=1;continue
            key=(r['gid'],r['team'])
            if key not in team_cache:
                dec=dt(r['start'])-timedelta(minutes=30);ss,known,sources=status.at(day,r['team'],dec)
                rot=rotation(r['team'],day,teams,latest);team_cache[key]=(ss,known,sources,rot)
            ss,known,sources,rot=team_cache[key];coverage['eligible_player_games']+=1
            if not known:coverage['missing_team_report']+=1;continue
            own=dict(pid=r['pid'],position=h[-1]['position']);e=exposure(own,rot,ss)
            old=[q['exposure'] for q in h[-10:] if 'exposure' in q]
            x=np.array(e)-np.mean(old,axis=0) if old else np.array([0.,0.])
            r['exposure']=e
            r['confirmed_out_names']=[p['name'] for p in rot if ss.get(p['name'],{}).get('status','').lower()=='out' and 'g league' not in ss.get(p['name'],{}).get('detail','').lower()]
            out.append(dict(row=r,mu=[f['emin']]+[f[k] for k in ST],line=[math.floor(f[k+'_b'])+.5 for k in ST],x=x.tolist(),exposure=e,has_prior_exposure=bool(old),history=h[-10:].copy(),rotation=rot))
            coverage['known_player_games']+=1
            for s in sources:coverage[s+'_player_games']+=1
        for r in batch:
            by[r['pid']].append(r);teams[r['team']].append(r);latest[r['pid']]=r['team']
            for k in ALLST:tot[k]+=r[k]
    return out,dict(coverage)

def compare(y,a,b,events):
    if not len(y):return dict(n=0,events=0)
    y=np.asarray(y);a=np.clip(a,1e-9,1-1e-9);b=np.clip(b,1e-9,1-1e-9)
    br=(a-y)**2-(b-y)**2;ll=-(y*np.log(a)+(1-y)*np.log(1-a))+(y*np.log(b)+(1-y)*np.log(1-b))
    ev=np.asarray(events);unique=sorted(set(events));sums=np.array([[br[ev==e].sum(),ll[ev==e].sum(),(ev==e).sum()] for e in unique]);rng=np.random.default_rng(31)
    draws=sums[rng.integers(len(unique),size=(3000,len(unique)))].sum(axis=1);ci=np.quantile(draws[:,:2]/draws[:,2,None],[.025,.975],axis=0)
    return dict(n=len(y),events=len(unique),baseline_brier=float(np.mean((a-y)**2)),candidate_brier=float(np.mean((b-y)**2)),brier_gain=float(br.mean()),brier_ci=ci[:,0].tolist(),logloss_gain=float(ll.mean()),logloss_ci=ci[:,1].tolist(),uncertainty='descriptive_only' if len(unique)<10 else 'event_cluster_95pct')
def mae(y,a,b,events):
    y=np.asarray(y);a=np.asarray(a);b=np.asarray(b);gain=np.abs(y-a)-np.abs(y-b);unique=sorted(set(events));ev=np.asarray(events)
    sums=np.array([[gain[ev==e].sum(),(ev==e).sum()] for e in unique]);rng=np.random.default_rng(31);draw=sums[rng.integers(len(unique),size=(3000,len(unique)))].sum(axis=1)
    return dict(n=len(y),events=len(unique),baseline_mae=float(np.mean(np.abs(y-a))),candidate_mae=float(np.mean(np.abs(y-b))),gain=float(gain.mean()),ci=np.quantile(draw[:,0]/draw[:,1],[.025,.975]).tolist())
def fit(tr):
    mu=np.array([r['mu'] for r in tr]);y=np.array([[r['row'][k] for k in ALLST] for r in tr]);xx=np.array([r['x'] for r in tr]);betas=[]
    for v in range(2):
        x=xx[:,v];betas.append(((x[:,None]*(y-mu)).sum(axis=0)/(100+(x*x).sum())).tolist())
    # Both arms share dispersions, learned exclusively before the test month.
    rs=[];fr=[]
    for j,k in enumerate(ST):
        m=np.maximum(.05,mu[:,j+1]);yy=y[:,j+1];lines=np.array([r['line'][j] for r in tr])
        grid=[2,4,8,15,30,60,1000]
        rs.append(min(grid,key=lambda rr:np.mean(-np.where(yy>lines,nbinom.logsf(np.floor(lines),rr,rr/(rr+m)),nbinom.logcdf(np.floor(lines),rr,rr/(rr+m))))))
        grid=[1,2,3,4,6,8,12,20,40,100,1000]
        fr.append(min(grid,key=lambda rr:-nbinom.logpmf(yy,rr,rr/(rr+m)).mean()))
    return dict(beta=betas,r=rs,floor_r=fr,train_n=len(tr),max_train=max(r['row']['date'] for r in tr),nonzero=[int(np.count_nonzero(xx[:,v])) for v in range(2)])
def adjusted(rec,cfg,v):return np.maximum(.05,np.array(rec['mu'])+rec['x'][v]*np.array(cfg['beta'][v]))
def sf(line,mu,r):return nbinom.sf(np.floor(line),r,r/(r+np.maximum(.05,mu)))

def main():
    rows,teams=boxes();archive,snaps=reports(teams);status=Status(archive,snaps);print('inputs',len(rows),len(archive),len(snaps),flush=True)
    recs,cov=build(rows,status);print('features',len(recs),cov,flush=True)
    result=dict(box_player_games=len(rows),coverage=cov,archive_rows=len(archive),snapshot_rows=len(snaps),pseudo=[],floors=[],shifts=[],less=[],configs={},live=False)
    configs={};pooled=defaultdict(list)
    for month in sorted({r['row']['date'][:7] for r in recs}):
        tr=[r for r in recs if r['row']['date'][:7]<month];te=[r for r in recs if r['row']['date'][:7]==month]
        if len(tr)<500 or len(te)<100:continue
        cfg=fit(tr);configs[month]=cfg
        for vi,v in enumerate(VAR):
            if cfg['nonzero'][vi]<30:continue
            for j,k in enumerate(ALLST):
                y=[r['row'][k] for r in te];a=[r['mu'][j] for r in te];b=[adjusted(r,cfg,vi)[j] for r in te];events=[r['row']['gid'] for r in te]
                for subset in ['all','out']:
                    ix=[i for i,r in enumerate(te) if subset=='all' or r['exposure'][vi]]
                    if ix:result['shifts'].append(dict(month=month,variant=v,stat=k,subset=subset,**mae([y[i] for i in ix],[a[i] for i in ix],[b[i] for i in ix],[events[i] for i in ix])))
                if k=='minutes':continue
                jj=j-1;lines=np.array([r['line'][jj] for r in te]);ya=np.array(y)>lines;pa=sf(lines,np.array(a),cfg['r'][jj]);pb=sf(lines,np.array(b),cfg['r'][jj])
                result['pseudo'].append(dict(month=month,variant=v,stat=k,**compare(ya,pa,pb,events)))
                for i in range(len(te)):pooled[('pseudo',v,k)].append((int(ya[i]),float(pa[i]),float(pb[i]),events[i]))
                ix=[i for i,r in enumerate(te) if r['mu'][0]>=28]
                ks=FLOORS[k];fy=[int(y[i]>=kk) for i in ix for kk in ks];fa=[float(sf(kk-.5,a[i],cfg['floor_r'][jj])) for i in ix for kk in ks];fb=[float(sf(kk-.5,b[i],cfg['floor_r'][jj])) for i in ix for kk in ks];ev=[events[i] for i in ix for kk in ks]
                result['floors'].append(dict(month=month,variant=v,stat=k,player_games=len(ix),**compare(fy,fa,fb,ev)))
                pooled[('floors',v,k)].extend(zip(fy,fa,fb,ev))
        print('fold',month,len(tr),len(te),flush=True)
    result['configs']=configs
    # Replay unique actual Less contracts at their saved decision timestamp.
    lookup={(r['row']['gid'],norm_name(r['row']['name'])):r for r in recs}
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row;seen=set();contracts=[];counts=defaultdict(int)
    for row in c.execute("SELECT p.*,e.start_utc est FROM pick_log p JOIN events e USING(event_id) WHERE p.league='nba' AND p.selection='under' AND p.result IN ('win','loss') AND p.model_prob IS NOT NULL AND p.shown_at<e.start_utc AND ifnull(p.flags,'') NOT LIKE '%placed_in_game%' ORDER BY p.shown_at,p.id"):
        r=dict(row);key=(r['event_id'],norm_name(r['player'] or ''),r['market'],r['line'])
        if key in seen:continue
        seen.add(key);k=nba.STATS.get(r['market'].removeprefix('PROP:'));rec=lookup.get((r['event_id'],norm_name(r['player'] or '')))
        if not k or not rec:counts['unsupported_or_no_report_box']+=1;continue
        day=rec['row']['date'];month=day[:7]
        cfg=configs.get(month)
        if not cfg:counts['no_prior_fit']+=1;continue
        if dt(r['shown_at'])>=dt(rec['row']['start']):counts['not_pregame_box_time']+=1;continue
        ss,known,_=status.at(day,rec['row']['team'],dt(r['shown_at']))
        if not known:counts['no_asof_report_unchanged']+=1
        e=exposure(dict(pid=rec['row']['pid'],position=rec['history'][-1]['position']),rec['rotation'],ss)
        old=[q['exposure'] for q in rec['history'] if 'exposure' in q];x=np.array(e)-np.mean(old,axis=0) if known and old else np.zeros(2)
        j=ST.index(k);base_mu=max(.05,rec['mu'][j+1]);raw0=float(1-sf(r['line'],base_mu,cfg['r'][j]));ps=[]
        # Offset saved raw log odds by the injury model's NB log odds change.
        for vi in range(2):
            mu=max(.05,base_mu+x[vi]*cfg['beta'][vi][j+1]);raw1=float(1-sf(r['line'],mu,cfg['r'][j]));ps.append(fc._sg(fc._lg(r['model_prob'])+fc._lg(raw1)-fc._lg(raw0)))
        m=r['market_nv'] if r['market_nv'] is not None else r['fair_prob'];slate=dt(r['est']).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
        risk=return_risk(dict(pid=rec['row']['pid'],position=rec['history'][-1]['position']),rec['rotation'],ss,old,{name for q in rec['history'] for name in q.get('confirmed_out_names',[])})
        contracts.append(dict(paper_return_risk=risk,side='under',league='nba',p=r['model_prob'],m=m if m and 0<m<1 else None,y=int(r['result']=='win'),slate=slate,event=r['event_id'],predictions=ps,known=known,exposure=e,market=k))
    c.close();result['less_coverage']=dict(paper_return_risk_contracts=sum(bool(r['paper_return_risk']) for r in contracts),unique_under_contracts=len(seen),matched=len(contracts),counts=dict(counts),with_report=sum(r['known'] for r in contracts),nonzero_changes=[sum(abs(r['predictions'][vi]-r['p'])>1e-12 for r in contracts) for vi in range(2)])
    all_saved=fc.load()
    for slate in sorted({r['slate'] for r in contracts}):
        tr=[r for r in all_saved if r['slate']<slate];te=[r for r in contracts if r['slate']==slate]
        blend_params=fc.fit(tr) if tr else None
        for vi,v in enumerate(VAR):
            for stage in ['saved_raw','current_blend_wf']:
                if stage=='current_blend_wf' and not tr:continue
                par=blend_params if stage=='current_blend_wf' else None
                a=[fc.apply(par,r) if par else r['p'] for r in te];b=[fc.apply(par,dict(r,p=r['predictions'][vi])) if par else r['predictions'][vi] for r in te]
                yy=[r['y'] for r in te];ev=[r['event'] for r in te]
                result['less'].append(dict(slate=slate,variant=v,stage=stage,**compare(yy,a,b,ev)))
                pooled[('less_'+stage,v,'all')].extend(zip(yy,a,b,ev))
    result['pooled']=[dict(surface=s,variant=v,stat=k,**compare(*zip(*rs))) for (s,v,k),rs in pooled.items() if rs]
    result['gate']={}
    for v in VAR:
        tests=[r for surface in ['pseudo','floors','less'] for r in result[surface] if r['variant']==v and r['n']]
        result['gate'][v]=dict(passed=False,empirical_all_holdouts_win=bool(tests) and all(r['brier_gain']>0 and r['logloss_gain']>0 for r in tests),holdout_cells=len(tests),joint_wins=sum(r['brier_gain']>0 and r['logloss_gain']>0 for r in tests),reason='Requires every holdout on every surface; pooled uncertainty and served floor replay also required. Research comparator refits historical dispersion; no exact historical served-floor artifacts.')
    json.dump(result,open(OUT/'W31_results.json','w'),indent=2);json.dump(contracts,open(OUT/'W31_less_replay.json','w'),indent=2)
    print(json.dumps(result['less_coverage']),result['gate'],flush=True)
if __name__=='__main__':main()
