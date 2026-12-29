"""One registered, unpriced, historical NBA alt-field-goal-makes coefficient study."""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.stats import norm
import io
import urllib.request
import subprocess

HERE = Path(__file__).resolve().parent
LEDGER = Path('research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl')
SOURCE = HERE / 'player_pra_2005.parquet'
URL = 'https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_player_boxscores/player_box_2005.parquet'
SAMPLE = 'NBA-PRA-2004-05-R144-CORRECTED'
COLS = ['gid','pid','team','opp','date','season','dnp','min','field_made']
TERMS = ('b2b','form','matchup','coaching')


def prepare(data):
    d = data.loc[data.season.eq(2005), COLS].copy()
    d['date'] = pd.to_datetime(d.date, errors='coerce', utc=True).dt.normalize()
    for col in ['dnp','min','field_made']:
        d[col] = pd.to_numeric(d[col], errors='coerce')
    ids = d[['gid','pid','team','opp','date']].notna().all(axis=1) & d.team.ne(d.opp)
    valid = ids & d.dnp.eq(0) & np.isfinite(d['min']) & d['min'].gt(0) & np.isfinite(d.field_made) & d.field_made.ge(0) & d.field_made.eq(np.floor(d.field_made))
    x = d[valid].copy()
    dup = x.duplicated(['pid','gid'],keep=False) | x.duplicated(['pid','date'],keep=False)
    x = x[~dup].copy()
    mapping = x[['gid','team','opp','date']].drop_duplicates()
    bad = set(mapping.loc[mapping.duplicated(['gid','team'],keep=False),'gid'])
    mapping = mapping[~mapping.gid.isin(bad)]
    pairs = mapping.merge(mapping, left_on=['gid','team','opp','date'], right_on=['gid','opp','team','date'], how='inner')
    counts = pairs.groupby('gid').size(); eligible = set(counts[counts.eq(2)].index)
    mapping = mapping[mapping.gid.isin(eligible)]
    bad_dates = set(mapping.loc[mapping.duplicated(['team','date'],keep=False),'gid'])
    eligible -= bad_dates
    x = x[x.gid.isin(eligible)].sort_values(['date','gid','team','pid'],kind='stable')
    return x, {'season_rows':len(d),'valid_appearance_rows':int(valid.sum()),'duplicate_rows_removed':int(dup.sum()),'invalid_mapping_or_collision_games':len(bad|bad_dates),'eligible_games':len(eligible)}


def assemble(data):
    x, counts = prepare(data)
    player_hist, allowed_hist, scheduled = {}, {}, {}
    events=[]
    for (day,gid), game in x.groupby(['date','gid'],sort=True):
        team_scores=game.groupby('team').field_made.sum().to_dict()
        for team, g in game.groupby('team',sort=True):
            opp=g.opp.iloc[0]
            prior_allowed=[v for date,v in allowed_hist.get(opp,[]) if (day-date).days>=2][-5:]
            matchup=float(np.clip((np.mean(prior_allowed)-180)/25,-2,2)) if len(prior_allowed)>=3 else np.nan
            b2b=float(any((day-date).days==1 for date in scheduled.get(team,[])))
            for row in g.itertuples(index=False):
                hist=[v for date,v in player_hist.get(row.pid,[]) if (day-date).days>=2][-10:]
                if len(hist)<7: continue
                a=np.asarray(hist,float);mean=float(a.mean())
                ewm=float(a[0]);alpha=1-2**(-1/3)
                for value in a[1:]:ewm=(1-alpha)*ewm+alpha*value
                form=float(np.clip(np.log((ewm+.5)/(mean+.5)),-1.5,1.5))
                for threshold in (15,30):
                    p=float(np.clip(norm.sf(threshold-.5,loc=mean,scale=max(5.,float(a.std(ddof=1)))),.001,.999))
                    events.append((gid,day,p,int(row.field_made>=threshold),b2b,form,matchup))
        for team,g in game.groupby('team',sort=True):
            opp=g.opp.iloc[0]
            allowed_hist.setdefault(team,[]).append((day,float(team_scores[opp])))
            scheduled.setdefault(team,[]).append(day)
            for row in g.itertuples(index=False):player_hist.setdefault(row.pid,[]).append((day,float(row.field_made)))
    return pd.DataFrame(events,columns=['gid','date','p','y','b2b','form','matchup']),counts


def fit(frame, term, weights=None):
    x=frame[term].to_numpy(float);y=frame.y.to_numpy(float);off=logit(frame.p.to_numpy(float))
    w=np.ones(len(y)) if weights is None else np.asarray(weights,float)
    mask=w>0
    if w.sum()<=0 or np.unique(y[mask]).size<2 or np.ptp(x[mask])<1e-12: raise ValueError('degenerate')
    beta=0.
    for _ in range(100):
        pred=expit(off+beta*x)
        grad=np.dot(w*x,pred-y)/w.sum()+.01*beta
        hess=np.dot(w*x*x,pred*(1-pred))/w.sum()+.01
        step=grad/hess;beta-=step
        if abs(step)<1e-9 and np.isfinite(beta):return float(beta)
    raise ValueError('fit failed')


def holm(ps):
    p=np.asarray(ps,float);idx=np.argsort(p);out=np.empty(len(p));v=0.
    for rank,i in enumerate(idx):
        v=max(v,(len(p)-rank)*p[i]);out[i]=min(v,1.)
    return out


def evaluate(rows,draws=2000,coef_draws=200):
    results={}; allmetrics=[]
    months=sorted(rows.date.dt.tz_localize(None).dt.to_period('M').unique())
    for term in TERMS:
        if term=='coaching':
            results[term]={'status':'unavailable: no dated coaching history'};allmetrics.extend([None,None]);continue
        parts=[];folds=[];last=None
        for month in months:
            first=month.to_timestamp().tz_localize('UTC')
            train=rows[(rows.date<first-pd.Timedelta(days=1)) & rows[term].notna()]
            test=rows[(rows.date>=first)&(rows.date<first+pd.offsets.MonthBegin())&rows[term].notna()].copy()
            info={'month':str(month),'train_events':len(train),'train_games':int(train.gid.nunique()),'test_events':len(test),'test_games':int(test.gid.nunique())}
            if len(train)<100 or train.gid.nunique()<20 or test.empty:
                info['status']='unavailable: insufficient observations';folds.append(info);continue
            try: beta=fit(train,term)
            except ValueError as e:info['status']='unavailable: '+str(e);folds.append(info);continue
            test['candidate']=np.clip(expit(logit(test.p.to_numpy())+beta*test[term].to_numpy()),.001,.999)
            info.update(status='scored',beta=beta);folds.append(info);parts.append(test);last=train
        if not parts:
            results[term]={'status':'unavailable: no eligible fold','folds':folds};allmetrics.extend([None,None]);continue
        ev=pd.concat(parts,ignore_index=True); codes,games=pd.factorize(ev.gid,sort=True);n=len(games)
        counts=np.bincount(codes,minlength=n);rng=np.random.default_rng(13902)
        y=ev.y.to_numpy();p=ev.p.to_numpy();q=ev.candidate.to_numpy(); metrics=[]
        for metric in ('log_loss','brier'):
            if metric=='log_loss':
                base=-y*np.log(p)-(1-y)*np.log1p(-p); cand=-y*np.log(q)-(1-y)*np.log1p(-q)
            else:base=(p-y)**2;cand=(q-y)**2
            diff=cand-base;obs=float(diff.mean());sums=np.bincount(codes,weights=diff,minlength=n);boot=[]
            for start in range(0,draws,50):
                w=rng.multinomial(n,np.full(n,1/n),size=min(50,draws-start));boot.extend((w@sums/(w@counts)).tolist())
            boot=np.asarray(boot);deg=np.ptp(boot)<1e-14
            metrics.append({'metric':metric,'base':float(base.mean()),'candidate':float(cand.mean()),'delta':obs,'ci95':None if deg else np.quantile(boot,[.025,.975]).tolist(),'raw_for_holm':1. if deg else float((1+np.count_nonzero(np.abs(boot-obs)>=abs(obs)))/(draws+1))})
        indices,train_games=pd.factorize(last.gid,sort=True);nt=len(train_games);rng=np.random.default_rng(13901);betas=[]
        for _ in range(coef_draws):
            w=rng.multinomial(nt,np.full(nt,1/nt))[indices]
            try:betas.append(fit(last,term,w))
            except ValueError:pass
        results[term]={'status':'scored','folds':folds,'events':len(ev),'games':n,'metrics':metrics,'last_beta_ci':{'successful':len(betas),'ci95':np.quantile(betas,[.025,.975]).tolist() if len(betas)>=int(coef_draws*.9) else None}}
        allmetrics.extend(metrics)
    for item,adj in zip(allmetrics,holm([m['raw_for_holm'] if m is not None else 1. for m in allmetrics])):
        if item is not None:del item['raw_for_holm'];item['holm_p']=float(adj)
    return results


FAMILIES = tuple("nba|player_points_rebounds_assists_alt|"+s for s in ("b2b_fatigue","ewm3_recent_form","opponent_pra_allowed","coaching_identity"))
OVERLAP = "NBA-FIELD-GOALS-MADE-2004-05-R142"

def check_ledger(ledger):
    own=[r for r in ledger if r.get("lane")=="alt_line_coeffs" and r.get("round")==144 and r.get("sample_id")==SAMPLE]
    if len(own)!=1 or own[0].get("record_type")!="planned_look" or own[0].get("status")!="PLANNED_EXPLORATORY" or own[0].get("sample_id")!=SAMPLE: raise RuntimeError("planned look missing or consumed")
    if own[0].get("family_ids")!=list(FAMILIES) or own[0].get("prereg_sha256")!=hashlib.sha256((HERE/"PREREG_CORRECTED.md").read_bytes()).hexdigest(): raise RuntimeError("prereg mismatch")
    others=[r for r in ledger if r is not own[0] and r.get("sample_id")!="NBA-PRA-2004-05-R144" and ("2004-05" in str(r.get("sample_id", "")) or "2004-2005" in str(r.get("sample_id", "")) or "2004-05" in str(r.get("overlap_sample_id", "")))]
    if sorted(r.get("round") for r in others if r.get("record_type")=="scored_look")!=[142,143] or any(r.get("record_type")=="sample_closure" or r.get("status")=="CLOSED" for r in others): raise RuntimeError("overlapping sample cap changed")
    if any(any(f in r.get("family_ids",[r.get("family_id")]) for f in FAMILIES) for r in ledger if r is not own[0] and r.get("sample_id")!="NBA-PRA-2004-05-R144"): raise RuntimeError("unexpected family registration")
    if not any(r.get("record_type")=="aborted_look" and r.get("sample_id")=="NBA-PRA-2004-05-R144" for r in ledger): raise RuntimeError("original plan not aborted")

def components(data):
    d=data.copy()
    for c in ("points","rebounds","assists"):
        d[c]=pd.to_numeric(d[c],errors="coerce")
    valid=np.ones(len(d),dtype=bool)
    for c in ("points","rebounds","assists"):
        valid &= np.isfinite(d[c]) & d[c].ge(0) & d[c].eq(np.floor(d[c]))
    d=d[valid].copy();d["field_made"]=d.points+d.rebounds+d.assists
    return d

def main():
    if (HERE/"results.json").exists() or SOURCE.exists(): raise RuntimeError("look already run or source already exists")
    prereg=HERE/"PREREG_CORRECTED.md";rel=str(prereg.relative_to(Path.cwd()))
    subprocess.run(["git","cat-file","-e","8ca8e551f:"+rel],check=True)
    subprocess.run(["git","diff","--quiet","8ca8e551f","--",rel],check=True)
    records=[json.loads(x) for x in LEDGER.read_text().splitlines() if x.strip()];check_ledger(records)
    samples=json.loads(Path("research/model_continuous/look_ledger/ledger.json").read_text())["samples"]
    if any("2004-05" in str(r.get("sample_id", "")) or "2004-2005" in str(r.get("sample_id", "")) for r in samples):raise RuntimeError("unexpected overlapping sample")
    cols=["game_id","athlete_id","team_id","opponent_team_id","game_date","season","season_type","did_not_play","minutes","points","rebounds","assists"]
    request=urllib.request.Request(URL,headers={"User-Agent":"paper-research/1.0"})
    with urllib.request.urlopen(request,timeout=90) as response: raw=response.read(150_000_001)
    if len(raw)>150_000_000:raise RuntimeError("archive exceeds limit")
    raw_hash=hashlib.sha256(raw).hexdigest()
    data=pd.read_parquet(io.BytesIO(raw),columns=cols)
    data=data.loc[(data.season==2005)&(data.season_type==2)].copy()
    data.to_parquet(SOURCE,index=False);digest=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    data=components(data).rename(columns={"game_id":"gid","athlete_id":"pid","team_id":"team","opponent_team_id":"opp","game_date":"date","did_not_play":"dnp","minutes":"min"})
    events,counts=assemble(data[COLS]);results=evaluate(events)
    out={"sample":SAMPLE,"source_url":URL,"raw_sha256":raw_hash,"source_selected_rows_sha256":digest,"counts":counts,"assembled_events":len(events),"results":results}
    (HERE/"results.json").write_text(json.dumps(out,indent=2)+"\n");print(json.dumps(out,indent=2))

if __name__=="__main__":main()
