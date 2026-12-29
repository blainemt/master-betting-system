"""One-shot, preregistered EPL goal-count comparison. Static archives only."""
import collections
import datetime as dt
import gzip
import hashlib
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger/EPL_R27842_SCORED.jsonl'


def parse_event(e):
    s = e.get('season', {})
    year = s.get('year')
    if year not in (2022, 2023, 2024):
        return None
    slug = f'{year}-{str(year+1)[-2:]}-english-premier-league'
    if s.get('slug') != slug:
        raise ValueError('unexpected league season slug')
    comps = e.get('competitions', [])
    if len(comps) != 1:
        raise ValueError('unexpected competition count')
    c = comps[0]
    if not c.get('status', {}).get('type', {}).get('completed'):
        raise ValueError('nonfinal match in eligible season')
    people = c.get('competitors', [])
    if len(people) != 2 or {x.get('homeAway') for x in people} != {'home', 'away'}:
        raise ValueError('invalid competitors')
    teams = {x['homeAway']: x for x in people}
    ident = str(e.get('id') or '')
    home = str(teams['home'].get('id') or '')
    away = str(teams['away'].get('id') or '')
    if not ident or not home or not away or home == away:
        raise ValueError('invalid identities')
    scores = []
    for side in ('home','away'):
        val = teams[side].get('score')
        if not isinstance(val, (str, int)) or not str(val).isdigit():
            raise ValueError('invalid goal count')
        scores.append(int(val))
    date = dt.datetime.fromisoformat(e['date'].replace('Z', '+00:00'))
    if date.utcoffset() != dt.timedelta(0):
        raise ValueError('expected UTC timestamp')
    return {'id': ident, 'season': year, 'date': date.date().isoformat(),
            'home': home, 'away': away, 'goals': sum(scores)}


def validate_schedule(rows):
    if len({r['id'] for r in rows}) != len(rows):
        raise ValueError('duplicate event id')
    for year in (2023, 2024):
        games = [r for r in rows if r['season'] == year]
        home = collections.Counter(r['home'] for r in games)
        away = collections.Counter(r['away'] for r in games)
        if len(games) != 380 or len(home) != 20 or home.keys() != away.keys():
            raise ValueError(f'incomplete season {year}: {len(games)} matches, {len(home)} teams')
        if any(home[t] != 19 or away[t] != 19 for t in home):
            raise ValueError(f'incomplete home/away schedule {year}')
        if len({(r['home'],r['away']) for r in games}) != 380:
            raise ValueError(f'duplicate/missing ordered match {year}')


def tails(mu):
    pois = 1 - math.exp(-mu)*(1+mu+mu*mu/2)
    r = 1/0.15
    p0 = (r/(r+mu))**r
    z = mu/(r+mu)
    nb = 1 - p0*(1+r*z+r*(r+1)*z*z/2)
    return max(0.,pois), max(0.,nb)


def predict(rows):
    history = collections.defaultdict(lambda: collections.deque(maxlen=10))
    out = []
    dates = collections.defaultdict(list)
    for row in rows: dates[row['date']].append(row)
    for day in sorted(dates):
        for row in dates[day]:
            h, a = history[row['home']], history[row['away']]
            if row['season'] in (2023, 2024) and len(h)>=5 and len(a)>=5:
                mu = (sum(h)/len(h)+sum(a)/len(a))/2
                p, q = tails(mu)
                out.append((row['id'],row['season'],p,q,int(row['goals']>=3)))
        for row in dates[day]:
            history[row['home']].append(row['goals'])
            history[row['away']].append(row['goals'])
    return out


def scores(rows):
    y=np.array([r[4] for r in rows],float)
    p=np.array([r[2] for r in rows],float); q=np.array([r[3] for r in rows],float)
    if len(y)<100 or set(y)!={0.,1.}: raise ValueError('insufficient scoring classes')
    pa=np.clip(p,.001,.999); qa=np.clip(q,.001,.999)
    losses = [((p-y)**2,(q-y)**2),
              (-(y*np.log(pa)+(1-y)*np.log1p(-pa)), -(y*np.log(qa)+(1-y)*np.log1p(-qa)))]
    rng=np.random.default_rng(27842); n=len(y)
    indices=rng.integers(0,n,size=(5000,n))
    result={}; pvals=[]
    for name,(base,cand) in zip(('brier','log_loss'),losses):
        diff=cand-base; est=float(diff.mean()); boots=diff[indices].mean(axis=1)
        raw=float((1+np.count_nonzero(np.abs(boots-est)>=abs(est)))/5001)
        result[name]={'baseline':float(base.mean()),'candidate':float(cand.mean()),'difference':est,
                      'ci95':np.quantile(boots,[.025,.975]).tolist(),'raw_p':raw}
        pvals.append(raw)
    order=np.argsort(pvals); adjusted=np.empty(2); running=0.
    for rank,idx in enumerate(order):
        running=max(running,min(1.,(2-rank)*pvals[idx])); adjusted[idx]=running
    for i,name in enumerate(('brier','log_loss')): result[name]['holm_p']=float(adjusted[i])
    band=(q>=.7)&(q<=.9)
    return {'n':n,'by_season':dict(collections.Counter(str(r[1]) for r in rows)),
            'baseline_mean':float(p.mean()),'candidate_mean':float(q.mean()),'hit_rate':float(y.mean()),
            'candidate_70_90':{'n':int(band.sum()),'mean':float(q[band].mean()) if band.any() else None,
                               'hit_rate':float(y[band].mean()) if band.any() else None},'metrics':result}


def main():
    if LEDGER.exists() or (HERE/'results.json').exists(): raise SystemExit('already scored; refusing another look')
    for entry in (HERE/'SHA256SUMS').read_text().splitlines():
        digest,path=entry.split(maxsplit=1); content=(ROOT/path.strip()).read_bytes()
        if hashlib.sha256(content).hexdigest()!=digest: raise ValueError('archive hash mismatch')
    rows=[]; excluded=0
    for path in [HERE/'development_2022.json.gz'] + [HERE/f'archive_{y}.json.gz' for y in (2023,2024,2025)]:
        data=json.load(gzip.open(path,'rt'))
        if not isinstance(data.get('events'),list) or len(data['events'])>=1000: raise ValueError('invalid or capped source response')
        for e in data['events']:
            row=parse_event(e)
            if row is None: excluded+=1
            else: rows.append(row)
    validate_schedule(rows)
    pred=predict(rows)
    result=scores(pred); result['source_eligible_matches']=len(rows);result['excluded_other_seasons']=excluded
    result['source_sha256']=(HERE/'SHA256SUMS').read_text().splitlines()
    (HERE/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2,sort_keys=True))

if __name__=='__main__': main()
