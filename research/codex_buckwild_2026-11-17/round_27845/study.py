"""Single preregistered historical look; no live inputs."""
import collections
import datetime as dt
import gzip
import hashlib
import json
import math
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
SCORED=ROOT/'research/codex_manager/look_ledger/EPL_R27845_SCORED.jsonl'
ABORT=ROOT/'research/codex_manager/look_ledger/EPL_R27845_ABORT.jsonl'

def parse_event(e):
    s=e.get('season',{}); year=s.get('year')
    if year not in (2018,2019,2020): return None
    expected = {2018:'20182019-english-premier-league',2019:'2019-20-english-premier-league',2020:'2020-21-english-premier-league'}
    if s.get('slug') != expected[year]: raise ValueError('invalid season slug')
    comps=e.get('competitions',[])
    if len(comps)!=1: raise ValueError('competition count')
    c=comps[0]
    if not c.get('status',{}).get('type',{}).get('completed'): raise ValueError('nonfinal match')
    teams=c.get('competitors',[])
    if len(teams)!=2 or {t.get('homeAway') for t in teams}!={'home','away'}: raise ValueError('competitors')
    teams={t['homeAway']:t for t in teams}
    ident=str(e.get('id') or ''); home=str(teams['home'].get('id') or ''); away=str(teams['away'].get('id') or '')
    if not ident or not home or not away or home==away: raise ValueError('identities')
    def score(t):
        x=t.get('score')
        if not isinstance(x,(str,int)) or not str(x).isdigit(): raise ValueError('invalid score')
        return int(x)
    date=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00'))
    if date.utcoffset()!=dt.timedelta(0): raise ValueError('not UTC')
    return dict(id=ident,season=year,date=date.date().isoformat(),home=home,away=away,hg=score(teams['home']),ag=score(teams['away']))

def validate(rows):
    if len({r['id'] for r in rows})!=len(rows): raise ValueError('duplicate id')
    for year in (2018,2019,2020):
        games=[r for r in rows if r['season']==year]
        home=collections.Counter(r['home'] for r in games); away=collections.Counter(r['away'] for r in games)
        if len(games)!=380 or len(home)!=20 or home.keys()!=away.keys(): raise ValueError(f'incomplete {year}: games={len(games)} teams={len(home)}')
        if any(home[t]!=19 or away[t]!=19 for t in home): raise ValueError(f'unbalanced season {year}')
        if len({(r['home'],r['away']) for r in games})!=380: raise ValueError(f'duplicate pairing {year}')

def prob(mu): return 1-math.exp(-mu)*(1+mu)
def means(history):
    vals=list(history); w=[2**(-i/2) for i in range(len(vals))]
    return sum(vals)/len(vals),sum(x*y for x,y in zip(reversed(vals),w))/sum(w)

def predict(rows):
    history=collections.defaultdict(lambda:collections.deque(maxlen=10)); dates=collections.defaultdict(list); out=[]
    for r in rows: dates[r['date']].append(r)
    for day in sorted(dates):
        for r in dates[day]:
            h=history[r['home']]
            if r['season'] in (2019,2020) and len(h)>=5:
                a,b=means(h); out.append((r['id'],r['season'],prob(a),prob(b),int(r['hg']>=2)))
        for r in dates[day]:
            history[r['home']].append(r['hg']); history[r['away']].append(r['ag'])
    return out

def score(rows):
    y=np.array([r[4] for r in rows],float); p=np.array([r[2] for r in rows]); q=np.array([r[3] for r in rows]); n=len(y)
    if n<100 or set(y)!={0.,1.}: raise ValueError('insufficient outcomes')
    pa=np.clip(p,.001,.999); qa=np.clip(q,.001,.999)
    pairs=[((p-y)**2,(q-y)**2),(-(y*np.log(pa)+(1-y)*np.log1p(-pa)),-(y*np.log(qa)+(1-y)*np.log1p(-qa)))]
    rng=np.random.default_rng(27845); idx=rng.integers(0,n,size=(5000,n)); res={}; ps=[]
    for name,(base,cand) in zip(('brier','log_loss'),pairs):
        d=cand-base; est=float(d.mean()); boot=d[idx].mean(axis=1)
        pv=float((1+np.count_nonzero(np.abs(boot-est)>=abs(est)))/5001)
        res[name]=dict(baseline=float(base.mean()),candidate=float(cand.mean()),difference=est,ci95=np.quantile(boot,[.025,.975]).tolist()); ps.append(pv)
    order=np.argsort(ps); adjusted=np.empty(2); running=0.
    for rank,i in enumerate(order):
        running=max(running,min(1.,(2-rank)*ps[i])); adjusted[i]=running
    for i,k in enumerate(('brier','log_loss')): res[k]['holm_p']=float(adjusted[i])
    band=(q>=.7)&(q<=.9)
    return dict(n=n,by_season=dict(collections.Counter(str(r[1]) for r in rows)),baseline_mean=float(p.mean()),candidate_mean=float(q.mean()),hit_rate=float(y.mean()),candidate_70_90=dict(n=int(band.sum()),mean=float(q[band].mean()) if band.any() else None,hit_rate=float(y[band].mean()) if band.any() else None),metrics=res)

def main():
    if SCORED.exists() or ABORT.exists() or (HERE/'results.json').exists(): raise SystemExit('look already closed')
    hashes=(ROOT/'research/codex_buckwild_2026-11-17/round_27843/SHA256SUMS').read_text().splitlines()
    if len(hashes)!=4: raise ValueError('missing archive hashes')
    rows=[]; excluded=0
    for item in hashes:
        digest,path=item.split(maxsplit=1); data=(ROOT/path.strip()).read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest: raise ValueError('hash mismatch')
        obj=json.loads(gzip.decompress(data))
        if not isinstance(obj.get('events'),list) or len(obj['events'])>=1000: raise ValueError('invalid or capped archive')
        for event in obj['events']:
            r=parse_event(event)
            if r is None: excluded+=1
            else: rows.append(r)
    validate(rows)
    result=score(predict(rows)); result.update(source_eligible_matches=len(rows),excluded_other_seasons=excluded,source_sha256=hashes)
    with (HERE/'results.json').open('x') as f: f.write(json.dumps(result,indent=2,sort_keys=True)+'\n')
    record={'record_type':'scored_look','status':'SCORED','round':27845,'family_id':'soccer_epl|home_team_goals_ge2|ewm2_vs_equal10','sample_id':'EPL-HOME-GOALS-2019-2021-ESPN','family_look_index':1,'sample_look_index':1,'planned_look_path':'research/codex_manager/look_ledger/EPL_R27845_LOOK.jsonl','results_path':'research/codex_buckwild_2026-11-17/round_27845/results.json'}
    with SCORED.open('x') as f: f.write(json.dumps(record)+'\n')
    print(json.dumps(result,indent=2,sort_keys=True))
if __name__=='__main__':
    try: main()
    except (ValueError, OSError, KeyError) as exc:
        if not SCORED.exists() and not (HERE/'results.json').exists():
            record={'record_type':'aborted_look','status':'ABORTED_UNSCORED','round':27845,'family_id':'soccer_epl|home_team_goals_ge2|ewm2_vs_equal10','sample_id':'EPL-HOME-GOALS-2019-2021-ESPN','reason':str(exc),'scored_look_count_increment':0}
            with ABORT.open('x') as f: f.write(json.dumps(record)+'\n')
        raise

