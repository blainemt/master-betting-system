"""One registered, unpriced historical period-dependence study."""
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'SOCCER_R27886_HALVES_JOINT_LOOK.jsonl'
SCORED = LEDGER / 'SOCCER_R27886_HALVES_JOINT_SCORED.jsonl'
ABORT = LEDGER / 'SOCCER_R27886_HALVES_JOINT_ABORT.jsonl'
FAMILY = 'soccer|first_and_second_half_goal_joint|empirical_joint_shrink_vs_independence'
SAMPLE = 'PORTUGAL-PRIMEIRA-2023-2025-OPENFOOTBALL'
SEASONS = ('2021-22', '2022-23', '2023-24', '2024-25')
COMMIT = '92ecf989b'

def custody():
    if SCORED.exists() or ABORT.exists() or (HERE/'results.json').exists():
        raise ValueError('look already disposed')
    for path in (HERE/'PREREG.md', HERE/'inputs.sha256', LOOK):
        original = subprocess.check_output(['git', 'show', f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if original != path.read_bytes():
            raise ValueError('uncommitted or modified registration')
    planned = json.loads(LOOK.read_text())
    if planned['family_id'] != FAMILY or planned['sample_id'] != SAMPLE:
        raise ValueError('registration mismatch')
    matches = []
    for path in LEDGER.glob('*SCORED*.jsonl'):
        for line in path.read_text().splitlines():
            try:
                obj = json.loads(line)
            except (ValueError, TypeError):
                continue
            if obj.get('family_id') == FAMILY:
                raise ValueError('family unexpectedly already scored')
            if obj.get('sample_id') == SAMPLE:
                matches.append(obj.get('round'))
    if sorted(matches) != [27885]:
        raise ValueError(f'changed sample custody: {matches}')

def input_files():
    result = []
    for line in (HERE/'inputs.sha256').read_text().splitlines():
        digest, relative = line.split('  ', 1)
        path = ROOT / relative
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'hash mismatch: {relative}')
        result.append((path, digest))
    if len(result) != 4:
        raise ValueError('incorrect file count')
    return result

def validate(payload, season):
    matches = payload['matches']
    if len(matches) != 306:
        raise ValueError('fixture count')
    year = int(season[:4]); teams = set(); pairs = Counter(); rows = []
    missing = inferred = 0
    def valid(value):
        return isinstance(value, list) and len(value) == 2 and all(type(v) is int and v >= 0 for v in value)
    for match in matches:
        h, a = match['team1'], match['team2']
        day = date.fromisoformat(match['date'])
        if not isinstance(h, str) or not h or not isinstance(a, str) or not a or h == a or not date(year,7,1) <= day < date(year+1,7,1):
            raise ValueError('invalid teams/date')
        teams.update((h,a)); pairs[h,a] += 1
        scores = match.get('score', {})
        if not isinstance(scores, dict):
            raise ValueError('bad score object')
        full, half = scores.get('ft'), scores.get('ht')
        if full is None:
            missing += 1; continue
        if not valid(full):
            raise ValueError('invalid final')
        if half is None and full == [0,0]:
            half = [0,0]; inferred += 1
        if half is None:
            missing += 1; continue
        if not valid(half) or any(x > y for x,y in zip(half,full)):
            raise ValueError('invalid halftime')
        first = int(sum(half) >= 1)
        second = int(sum(full)-sum(half) >= 1)
        rows.append((day,season,first,second))
    if len(teams) != 18 or any(pairs[h,a] != 1 for h in teams for a in teams if h != a):
        raise ValueError('invalid schedule')
    if len(rows) < 290:
        raise ValueError('coverage')
    return rows, {'season':season,'fixtures':len(matches),'usable':len(rows),'excluded':missing,'inferred_ht_0_0':inferred}

def predict(rows, minimum=400):
    days = defaultdict(list)
    for row in rows: days[row[0]].append(row)
    n = a = b = joint = 0; result=[]; skipped=0
    for day in sorted(days):
        pa=(a+10)/(n+20); pb=(b+10)/(n+20); base=pa*pb
        candidate=(joint+40*base)/(n+40)
        for _,season,x,z in days[day]:
            if season in SEASONS[2:]:
                if n < minimum: skipped += 1; continue
                result.append((str(day),season,x,z,x*z,pa,pb,base,candidate))
        for _,_,x,z in days[day]:
            n += 1; a += x; b += z; joint += x*z
    return result, skipped

def score(rows):
    if len(rows) < 100 or len({r[4] for r in rows}) != 2:
        raise ValueError('insufficient observations/classes')
    array=np.asarray([r[2:] for r in rows], dtype=float)
    x,z,y,pa,pb,base,candidate=array.T
    n=len(y)
    weights=np.random.default_rng(27886).multinomial(n,np.full(n,1/n),size=5000)
    metrics=[]; raw=[]
    for name in ('brier','log_loss'):
        if name=='brier':
            l0=(base-y)**2; l1=(candidate-y)**2
        else:
            p0=np.clip(base,.001,.999); p1=np.clip(candidate,.001,.999)
            l0=-y*np.log(p0)-(1-y)*np.log1p(-p0)
            l1=-y*np.log(p1)-(1-y)*np.log1p(-p1)
        diff=l1-l0; mean=float(np.mean(diff)); boot=weights@diff/n
        raw.append((1+np.count_nonzero(np.abs(boot-mean)>=abs(mean)))/5001)
        metrics.append({'metric':name,'baseline':float(l0.mean()),'candidate':float(l1.mean()),'difference':mean,'ci95':np.quantile(boot,[.025,.975]).tolist()})
    prev=0.
    for rank,i in enumerate(np.argsort(raw)):
        prev=max(prev,min(1.,float(raw[i])*(2-rank))); metrics[i]['holm_p']=prev
    band=(candidate>=.7)&(candidate<=.9)
    return {'n':n,'events':int(y.sum()),'first_hits':int(x.sum()),'second_hits':int(z.sum()),'mean_first_probability':float(pa.mean()),'mean_second_probability':float(pb.mean()),'mean_baseline':float(base.mean()),'mean_candidate':float(candidate.mean()),'band_n':int(band.sum()),'band_hits':int(y[band].sum()),'band_mean':float(candidate[band].mean()) if band.any() else None,'by_season':{season:{'n':sum(r[1]==season for r in rows),'events':sum(r[4] for r in rows if r[1]==season)} for season in SEASONS[2:]},'metrics':metrics}

def main():
    custody()
    try:
        files=input_files(); all_rows=[]; coverage=[]
        for season,(path,digest) in zip(SEASONS,files):
            if path.name != f'portugal_{season}.json': raise ValueError('source order mismatch')
            rows,info=validate(json.loads(path.read_bytes()),season)
            all_rows.extend(rows); coverage.append(info)
        forecasts, skipped=predict(all_rows)
        result=score(forecasts)
        input_files()
        result.update({'coverage':coverage,'warmup_skipped':skipped,'prereg_commit':COMMIT,'source_sha256':{str(p.relative_to(ROOT)):h for p,h in files}})
        with (HERE/'results.json').open('x') as f: json.dump(result,f,indent=2,allow_nan=False); f.write('\n')
        record={'record_type':'scored_look','status':'SCORED_EXPLORATORY','round':27886,'family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'sample_look_index':2,'prior_sample_rounds':[27885],'max_scored_looks':3,'counts_toward_family_cap':True,'n':result['n'],'holm_p':[m['holm_p'] for m in result['metrics']],'results_path':str((HERE/'results.json').relative_to(ROOT)),'note':'Exposed retrospective unpriced historical data; no promotion.'}
        with SCORED.open('x') as f: f.write(json.dumps(record,sort_keys=True)+'\n')
        print(json.dumps(result,indent=2))
    except Exception as error:
        with ABORT.open('x') as f: f.write(json.dumps({'record_type':'aborted_look','status':'ABORTED_UNSCORED','round':27886,'family_id':FAMILY,'sample_id':SAMPLE,'reason':str(error)})+'\n')
        raise

if __name__ == '__main__': main()
