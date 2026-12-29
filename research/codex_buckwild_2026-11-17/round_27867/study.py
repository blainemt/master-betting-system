"""Registered Bundesliga half/full event comparison; research only."""
from collections import defaultdict, deque
from datetime import datetime, date
from pathlib import Path
import csv
import gzip
import hashlib
import io
import json
import math
import subprocess
import urllib.request

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'SOCCER_R27867_HALF_FULL_LOOK.jsonl'
SCORED = LEDGER / 'SOCCER_R27867_HALF_FULL_SCORED.jsonl'
ABORT = LEDGER / 'SOCCER_R27867_HALF_FULL_ABORT.jsonl'
SEASONS = ('2122', '2223', '2324', '2425')


def q3(x):
    return 1 - math.exp(-x) * (1 + x + x*x/2)


def probabilities(x, z):
    if x <= 0 or z <= 0:
        raise ValueError('invalid means')
    a = 1-math.exp(-x)
    b = q3(x+z)
    base = a*b
    candidate = b-math.exp(-x)*q3(z)
    if not max(0,a+b-1)-1e-12 <= candidate <= min(a,b)+1e-12:
        raise ValueError('invalid joint')
    return a,b,base,candidate


def integer(s):
    v = int(s)
    if v < 0 or str(v) != s.strip():
        raise ValueError('nonnegative integer required')
    return v


def parse_season(body, season):
    raw = body.decode('utf-8-sig')
    rows = list(csv.DictReader(io.StringIO(raw)))
    start = 2000+int(season[:2])
    out, pairs, teams = [], set(), set()
    for row in rows:
        day = datetime.strptime(row['Date'], '%d/%m/%Y').date()
        if not date(start,7,1) <= day < date(start+1,7,1):
            raise ValueError('date outside season')
        home, away = row['HomeTeam'].strip(), row['AwayTeam'].strip()
        if not home or not away or home == away or (home,away) in pairs:
            raise ValueError('invalid team or duplicate pair')
        h, a, fh, fa = (integer(row[k]) for k in ('FTHG','FTAG','HTHG','HTAG'))
        if fh > h or fa > a or row['FTR'] != ('H' if h>a else 'A' if h<a else 'D'):
            raise ValueError('inconsistent final or half score')
        pairs.add((home,away)); teams.update((home,away))
        out.append({'season':season,'day':day,'home':home,'away':away,
                    'first':fh+fa,'second':h+a-fh-fa})
    if len(out) != 306 or len(teams) != 18 or len(pairs) != 18*17:
        raise ValueError('season incomplete')
    return out


def forecast(rows):
    """All features are from prior dates; targets enter history after each day."""
    history = defaultdict(lambda: deque(maxlen=10))
    dates = defaultdict(list)
    for r in rows:
        dates[r['day']].append(r)
    result = []
    for day in sorted(dates):
        for r in dates[day]:
            h, a = history[r['home']], history[r['away']]
            if r['season'] in ('2324','2425') and len(h)>=5 and len(a)>=5:
                x = max(.05, (sum(v[0] for v in h)/len(h)+sum(v[0] for v in a)/len(a))/2)
                z = max(.05, (sum(v[1] for v in h)/len(h)+sum(v[1] for v in a)/len(a))/2)
                p1,p3,base,candidate = probabilities(x,z)
                result.append({'season':r['season'],'p1':p1,'p3':p3,'base':base,'candidate':candidate,
                               'y1':int(r['first']>=1),'y3':int(r['first']+r['second']>=3),
                               'y':int(r['first']>=1 and r['first']+r['second']>=3)})
        for r in dates[day]:
            for team in (r['home'],r['away']):
                history[team].append((r['first'],r['second']))
    return result


def calculate(rows, draws=5000):
    if len(rows) < 2:
        raise ValueError('insufficient matches')
    y=np.array([r['y'] for r in rows]); p=np.array([r['base'] for r in rows]); q=np.array([r['candidate'] for r in rows])
    if len(set(y)) != 2:
        raise ValueError('outcome missing class')
    rng=np.random.default_rng(27867)
    weights=rng.multinomial(len(rows),np.full(len(rows),1/len(rows)),size=draws)
    metrics=[]; ps=[]
    for kind in ('brier','log_loss'):
        if kind=='brier':
            l0=(p-y)**2; l1=(q-y)**2
        else:
            pp=np.clip(p,.001,.999); qq=np.clip(q,.001,.999)
            l0=-(y*np.log(pp)+(1-y)*np.log1p(-pp)); l1=-(y*np.log(qq)+(1-y)*np.log1p(-qq))
        diff=l1-l0; mean=float(diff.mean()); boot=weights @ diff / len(rows)
        ps.append((1+np.count_nonzero(np.abs(boot-mean)>=abs(mean)))/(draws+1))
        metrics.append({'metric':kind,'baseline':float(l0.mean()),'candidate':float(l1.mean()),
                        'difference':mean,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    order=np.argsort(ps); adjusted=[0.0,0.0]; previous=0.0
    for rank,i in enumerate(order):
        previous=max(previous,min(1.0,float(ps[i])*(2-rank))); adjusted[i]=previous
    for metric, adj in zip(metrics,adjusted): metric['holm_p']=adj
    band=(q>=.70)&(q<=.90)
    mean=lambda key: float(np.mean([r[key] for r in rows]))
    return {'n':len(rows),'by_season':{s:sum(r['season']==s for r in rows) for s in ('2324','2425')},
            'metrics':metrics,'joint_hits':int(y.sum()),'joint_rate':float(y.mean()),
            'baseline_mean':float(p.mean()),'candidate_mean':float(q.mean()),
            'first_half_mean':mean('p1'),'first_half_rate':mean('y1'),
            'full_match_mean':mean('p3'),'full_match_rate':mean('y3'),
            'band_70_90':{'n':int(band.sum()),'forecast':float(q[band].mean()) if band.any() else None,
                          'hit_rate':float(y[band].mean()) if band.any() else None}}


def main():
    if (OUT/'results.json').exists() or SCORED.exists() or ABORT.exists():
        raise RuntimeError('look already resolved')
    look=json.loads(LOOK.read_text())
    if look['status'] != 'PLANNED': raise RuntimeError('look not planned')
    for path in (OUT/'PREREG.md',LOOK):
        subprocess.run(['git','diff','--quiet','947dd9015','--',str(path.relative_to(ROOT))],cwd=ROOT,check=True)
    rows=[]; hashes={}
    for season in SEASONS:
        req=urllib.request.Request('https://www.football-data.co.uk/mmz4281/'+season+'/D1.csv',headers={'User-Agent':'Mozilla/5.0 research contact'})
        with urllib.request.urlopen(req,timeout=30) as response:
            body=response.read(2_000_000)
        hashes[season]=hashlib.sha256(body).hexdigest()
        (OUT/('source_'+season+'.csv.gz')).write_bytes(gzip.compress(body,mtime=0))
        rows.extend(parse_season(body,season))
    result={'prereg_commit':'947dd9015','source_sha256':hashes, **calculate(forecast(rows))}
    (OUT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
