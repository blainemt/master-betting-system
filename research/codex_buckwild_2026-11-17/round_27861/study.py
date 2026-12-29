"""One registered, historical-only CFB team-score distribution comparison."""
from pathlib import Path
import gzip, hashlib, json, subprocess, urllib.request
from collections import defaultdict, deque
from datetime import datetime, timezone
import numpy as np
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT/'research/codex_manager/look_ledger'
FAMILY = 'cfb|team_points_alt|negative_binomial_vs_poisson_fixed_dispersion'
SAMPLE = 'CFB-ESPN-TEAM-POINTS-2024-2025-GROUP80'
COMMIT = 'd285d6e8d'
URL = 'https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard?dates={}&limit=1000&groups=80'


def parse_year(payload, year, min_events=400):
    events = payload['events']
    if not isinstance(events, list) or not min_events <= len(events) < 1000:
        raise ValueError(f'{year}: endpoint returned {len(events)} events; coverage gate failed')
    seen = set(); rows=[]; excluded=defaultdict(int)
    for event in events:
        eid = str(event.get('id', ''))
        if not eid or eid in seen:
            raise ValueError(f'{year}: missing or duplicate event ID {eid}')
        seen.add(eid)
        try:
            if int(event['season']['year']) != year:
                raise ValueError('season year mismatch')
            if int(event['season']['type']) != 2:
                excluded['non_regular'] += 1; continue
            dt = datetime.fromisoformat(event['date'].replace('Z','+00:00'))
            if dt.tzinfo is None or dt.year != year:
                raise ValueError('invalid event timestamp')
            dt=dt.astimezone(timezone.utc)
            comps=event['competitions']
            if len(comps) != 1: raise ValueError('competition count')
            c=comps[0]
            if not c['status']['type']['completed']:
                excluded['not_final'] += 1; continue
            sides=c['competitors']
            if len(sides)!=2: raise ValueError('competitor count')
            h=next(a for a in sides if a['homeAway']=='home')
            a=next(a for a in sides if a['homeAway']=='away')
            hi,ai=str(h['team']['id']),str(a['team']['id'])
            hs,ass=int(h['score']),int(a['score'])
            if not hi or not ai or hi==ai or hs<0 or ass<0 or hs==ass:
                raise ValueError('invalid teams or scores')
            rows.append((dt.date(),eid,year,hi,ai,hs,ass))
        except (KeyError, TypeError, StopIteration, ValueError) as exc:
            excluded['malformed'] += 1
    if len(rows)<min_events:
        raise ValueError(f'{year}: only {len(rows)} valid regular final games; coverage gate failed; exclusions={dict(excluded)}')
    return rows, dict(excluded)


def make_predictions(games):
    hist=defaultdict(lambda: deque(maxlen=8)); output=[]
    bydate=defaultdict(list)
    for row in games: bydate[row[0]].append(row)
    for date in sorted(bydate):
        for _,eid,season,home,away,hs,ass in bydate[date]:
            if season not in (2024,2025): continue
            for team,opp,score in ((home,away,hs),(away,home,ass)):
                if len(hist[team])>=5 and len(hist[opp])>=5:
                    own=np.mean([x[0] for x in hist[team]])
                    defense=np.mean([x[1] for x in hist[opp]])
                    output.append((eid,season,team,score,(own+defense)/2))
        for _,eid,season,home,away,hs,ass in bydate[date]:
            hist[home].append((hs,ass)); hist[away].append((ass,hs))
    return output


def calculate(rows, draws=5000):
    if not rows: raise ValueError('no eligible team games')
    ids, inverse=np.unique([r[0] for r in rows],return_inverse=True)
    n=len(ids)
    if n<2: raise ValueError('too few games')
    weights=np.random.default_rng(27861).multinomial(n,np.full(n,1/n),size=draws)
    denom=weights @ np.bincount(inverse,minlength=n)
    mu=np.array([r[4] for r in rows]); scores=np.array([r[3] for r in rows])
    if not np.isfinite(mu).all() or (mu<0).any(): raise ValueError('invalid mean')
    comparisons=[]; description=[]; rawp=[]
    for threshold in (28,42):
        y=(scores>=threshold).astype(float)
        if len(np.unique(y))!=2: raise ValueError('only one outcome class')
        p=poisson.sf(threshold-1,mu)
        q=nbinom.sf(threshold-1,10,10/(10+mu))
        band=(q>=.7)&(q<=.9)
        description.append(dict(threshold=threshold,observed=float(y.mean()),baseline_mean=float(p.mean()),candidate_mean=float(q.mean()),band_n=int(band.sum()),band_mean=float(q[band].mean()) if band.any() else None,band_hit=float(y[band].mean()) if band.any() else None))
        for metric in ('brier','log_loss'):
            if metric=='brier': s0=(p-y)**2; s1=(q-y)**2
            else:
                p0=np.clip(p,.001,.999); p1=np.clip(q,.001,.999)
                s0=-y*np.log(p0)-(1-y)*np.log1p(-p0); s1=-y*np.log(p1)-(1-y)*np.log1p(-p1)
            delta=float(np.mean(s1-s0))
            boot=(weights @ np.bincount(inverse,weights=s1-s0,minlength=n))/denom
            pv=(1+np.count_nonzero(np.abs(boot-delta)>=abs(delta)))/(draws+1)
            rawp.append(pv)
            comparisons.append(dict(threshold=threshold,metric=metric,baseline=float(s0.mean()),candidate=float(s1.mean()),difference=delta,ci95=np.quantile(boot,[.025,.975]).tolist()))
    order=np.argsort(rawp); prev=0.; adj=[0.]*len(rawp)
    for rank,i in enumerate(order):
        prev=max(prev,min(1.,rawp[i]*(len(rawp)-rank))); adj[i]=prev
    for i,comp in enumerate(comparisons): comp['holm_p']=adj[i]
    return dict(n_team_games=len(rows),n_games=n,seasons={str(y):sum(r[1]==y for r in rows) for y in (2024,2025)},description=description,comparisons=comparisons)


def main():
    look=LEDGER/'CFB_R27861_TEAM_POINTS_LOOK.jsonl'
    if (HERE/'results.json').exists() or (LEDGER/'CFB_R27861_TEAM_POINTS_SCORED.jsonl').exists(): raise RuntimeError('already scored')
    for p in (HERE/'PREREG.md',look):
        if subprocess.check_output(['git','show',COMMIT+':'+str(p.relative_to(ROOT))],cwd=ROOT)!=p.read_bytes(): raise RuntimeError('uncommitted or changed prereg')
    for p in LEDGER.glob('*.jsonl'):
        for line in p.read_text().splitlines():
            try: rec=json.loads(line)
            except json.JSONDecodeError: continue
            if str(rec.get('status','')).upper().startswith('SCORED') and (rec.get('sample_id')==SAMPLE or rec.get('family_id')==FAMILY): raise RuntimeError('conflicting prior look')
    allrows=[]; hashes={}; counts={}
    for year in range(2022,2026):
        with urllib.request.urlopen(URL.format(year),timeout=40) as resp: data=resp.read()
        path=HERE/f'cfb_{year}.json.gz'
        with path.open('xb') as f:
            with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z: z.write(data)
        hashes[str(year)]=hashlib.sha256(data).hexdigest()
        rows, exclusions=parse_year(json.loads(data),year)
        counts[str(year)]={'games':len(rows),'exclusions':exclusions}
        allrows.extend(rows)
    if len({r[1] for r in allrows})!=len(allrows): raise ValueError('duplicate cross-year event')
    result=calculate(make_predictions(allrows)); result['input_sha256']=hashes; result['coverage']=counts
    with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2); f.write('\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
