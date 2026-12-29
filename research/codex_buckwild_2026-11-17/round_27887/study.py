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
LOOK = LEDGER / 'SOCCER_R27887_FIRST_HALF_PACE_LOOK.jsonl'
SCORED = LEDGER / 'SOCCER_R27887_FIRST_HALF_PACE_SCORED.jsonl'
ABORT = LEDGER / 'SOCCER_R27887_FIRST_HALF_PACE_ABORT.jsonl'
FAMILY = 'soccer|second_half_goals_2plus|first_half_goal_group_shrink'
SAMPLE = 'PORTUGAL-PRIMEIRA-2023-2025-OPENFOOTBALL'
SEASONS = ('2021-22', '2022-23', '2023-24', '2024-25')
COMMIT = 'd842a0a46'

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
    if sorted(matches) != [27885, 27886]:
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
        second = int(sum(full)-sum(half) >= 2)
        rows.append((day,season,first,second))
    if len(teams) != 18 or any(pairs[h,a] != 1 for h in teams for a in teams if h != a):
        raise ValueError('invalid schedule')
    if len(rows) < 290:
        raise ValueError('coverage')
    return rows, {'season':season,'fixtures':len(matches),'usable':len(rows),'excluded':missing,'inferred_ht_0_0':inferred}

def predict(rows, minimum=400):
    days = defaultdict(list)
    for row in rows: days[row[0]].append(row)
    n = w = 0; group_n = [0,0]; group_w = [0,0]; result=[]; skipped=0
    for day in sorted(days):
        base=(w+20)/(n+40)
        for _,season,group,y in days[day]:
            candidate=(group_w[group]+50*base)/(group_n[group]+50)
            if season in SEASONS[2:]:
                if n < minimum: skipped += 1; continue
                result.append((str(day),season,group,y,base,candidate))
        for _,_,group,y in days[day]:
            n += 1; w += y; group_n[group] += 1; group_w[group] += y
    return result, skipped

def score(rows):
    if len(rows) < 100 or len({r[3] for r in rows}) != 2:
        raise ValueError('insufficient observations/classes')
    group,y,base,candidate=np.asarray([r[2:] for r in rows],dtype=float).T
    n=len(y)
    weights=np.random.default_rng(27887).multinomial(n,np.full(n,1/n),size=5000)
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
    return {'n':n,'events':int(y.sum()),'mean_baseline':float(base.mean()),'mean_candidate':float(candidate.mean()),'band_n':int(band.sum()),'band_hits':int(y[band].sum()),'band_mean':float(candidate[band].mean()) if band.any() else None,'by_season':{season:{'n':sum(r[1]==season for r in rows),'events':sum(r[3] for r in rows if r[1]==season)} for season in SEASONS[2:]},'groups':{str(g):{'n':int((group==g).sum()),'events':int(y[group==g].sum()),'mean_candidate':float(candidate[group==g].mean()) if (group==g).any() else None} for g in (0,1)},'metrics':metrics}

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
        record={'record_type':'scored_look','status':'SCORED_EXPLORATORY','round':27887,'family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'sample_look_index':3,'prior_sample_rounds':[27885,27886],'max_scored_looks':3,'counts_toward_family_cap':True,'n':result['n'],'holm_p':[m['holm_p'] for m in result['metrics']],'results_path':str((HERE/'results.json').relative_to(ROOT)),'note':'Exposed retrospective unpriced historical data; no promotion.'}
        with SCORED.open('x') as f: f.write(json.dumps(record,sort_keys=True)+'\n')
        print(json.dumps(result,indent=2))
    except Exception as error:
        with ABORT.open('x') as f: f.write(json.dumps({'record_type':'aborted_look','status':'ABORTED_UNSCORED','round':27887,'family_id':FAMILY,'sample_id':SAMPLE,'reason':str(error)})+'\n')
        raise

if __name__ == '__main__': main()
