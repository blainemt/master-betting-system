"""One registered, unpriced historical first-half scoring study."""
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from urllib.request import urlopen
import hashlib
import json
import subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
STEM = 'SOCCER_R27902_FIRST_HALF_FORM'
FAMILY = 'soccer|first_half_goal_ge1|recent_team_environment_form'
SAMPLE = 'AUSTRIA-BUNDESLIGA-2023-2025-OPENFOOTBALL'
SEASONS = ('2021-22', '2022-23', '2023-24', '2024-25')


def custody():
    paths = [HERE/'PREREG.md', HERE/'study.py', HERE/'test_study.py', LEDGER/(STEM+'_LOOK.jsonl')]
    for path in paths:
        actual = subprocess.check_output(['git', 'show', 'HEAD:'+str(path.relative_to(ROOT))], cwd=ROOT)
        if actual != path.read_bytes():
            raise ValueError('uncommitted dependency: '+str(path))
    registration = json.loads(paths[-1].read_text())
    if (registration['family_id'], registration['sample_id']) != (FAMILY, SAMPLE):
        raise ValueError('registration mismatch')
    if any((LEDGER/(STEM+suffix)).exists() for suffix in ('_SCORED.jsonl', '_ABORT.jsonl')):
        raise ValueError('already disposed')
    for p in LEDGER.glob('*SCORED*.jsonl'):
        for line in p.read_text().splitlines():
            try:
                record = json.loads(line)
            except (TypeError, ValueError):
                continue
            if record.get('family_id') == FAMILY or record.get('sample_id') == SAMPLE:
                raise ValueError('already scored family or sample: '+str(p))


def parse(raw, season):
    all_fixtures = json.loads(raw)['matches']
    counts = Counter(); excluded = Counter(); fixtures = []
    for m in all_fixtures:
        label = m.get('round')
        if not isinstance(label, str): raise ValueError('missing round label')
        if label.startswith('Matchday '):
            number = label.removeprefix('Matchday ')
            if not number.isascii() or not number.isdigit() or str(int(number)) != number or not 1 <= int(number) <= 32:
                raise ValueError('invalid matchday label: '+label)
            counts[int(number)] += 1; fixtures.append(m)
        else:
            excluded[label] += 1
    if counts != Counter({i: 6 for i in range(1,33)}):
        raise ValueError(f'{season}: incomplete numbered matchdays: {dict(counts)}')
    teams = set(); keys = set(); rows = []; missing = 0; inferred = 0
    year = int(season[:4])
    for m in fixtures:
        h, a = m['team1'], m['team2']; day = date.fromisoformat(m['date'])
        if not all(isinstance(t,str) and t.strip() for t in (h,a)) or h == a:
            raise ValueError('invalid team')
        if not date(year,7,1) <= day < date(year+1,7,1):
            raise ValueError('date outside season')
        key = (day,h,a)
        if key in keys: raise ValueError('duplicate fixture')
        keys.add(key); teams.update((h,a))
        score = m.get('score') or {}; ft = score.get('ft'); ht = score.get('ht')
        if ft is None:
            missing += 1; continue
        valid = lambda x: isinstance(x,list) and len(x)==2 and all(type(v) is int and v>=0 for v in x)
        if not valid(ft): raise ValueError('invalid final')
        if ht is None and ft == [0,0]: ht = [0,0]; inferred += 1
        if ht is None: continue
        if not valid(ht) or any(ht[i] > ft[i] for i in (0,1)):
            raise ValueError('invalid halftime')
        rows.append((day, season, h, a, int(sum(ht)>0)))
    if len(teams) != 12 or len(rows) < 180:
        raise ValueError(f'{season}: teams={len(teams)} usable={len(rows)}')
    return rows, {'fixtures':len(fixtures), 'teams':len(teams), 'usable':len(rows), 'missing_finals':missing, 'inferred_0_0':inferred, 'excluded_round_labels':dict(excluded)}


def forecast(rows):
    byday=defaultdict(list)
    for row in rows: byday[row[0]].append(row)
    history=defaultdict(list); n=w=0; result=[]
    for day, games in sorted(byday.items()):
        for _, season, home, away, y in games:
            if season not in SEASONS[2:] or n<100 or min(len(history[home]),len(history[away]))<4:
                continue
            b=(w+10)/(n+20)
            def form(team):
                last=history[team][-8:][::-1]
                weights=[2**(-j/4) for j in range(len(last))]
                return (sum(v*t for v,t in zip(last,weights))+8*b)/(sum(weights)+8)
            result.append((season,day.isoformat(),y,b,(form(home)+form(away))/2))
        for _, _, home, away, y in games:
            n+=1; w+=y; history[home].append(y); history[away].append(y)
    return result


def score(rows):
    if len(rows)<200: raise ValueError('insufficient evaluation matches')
    y=np.array([r[2] for r in rows],dtype=float)
    if len(set(y))!=2: raise ValueError('both outcomes required')
    a=np.array([r[3] for r in rows]); b=np.array([r[4] for r in rows])
    draws=np.random.default_rng(27902).integers(0,len(rows),size=(5000,len(rows)))
    metrics=[]
    for name in ('brier','log_loss'):
        if name == 'brier': la=(a-y)**2; lb=(b-y)**2
        else:
            aa=np.clip(a,.001,.999); bb=np.clip(b,.001,.999)
            la=-(y*np.log(aa)+(1-y)*np.log1p(-aa)); lb=-(y*np.log(bb)+(1-y)*np.log1p(-bb))
        d=lb-la; mean=float(d.mean()); boot=d[draws].mean(axis=1)
        raw=(1+int(np.count_nonzero(np.abs(boot-mean)>=abs(mean))))/5001
        metrics.append({'metric':name,'baseline':float(la.mean()),'candidate':float(lb.mean()),'difference':mean,'ci95':np.quantile(boot,[.025,.975]).tolist(),'raw_p':raw})
    previous=0
    for rank,i in enumerate(sorted(range(2),key=lambda i:metrics[i]['raw_p'])):
        previous=max(previous,min(1.,(2-rank)*metrics[i].pop('raw_p'))); metrics[i]['holm_p']=previous
    band=(b>=.70)&(b<=.90)
    return {'n':len(rows),'n_dates':len({r[1] for r in rows}),'season_counts':dict(Counter(r[0] for r in rows)), 'hits':int(y.sum()),'mean_baseline':float(a.mean()),'mean_candidate':float(b.mean()),'band_70_90':{'n':int(band.sum()),'hits':int(y[band].sum()),'mean_p':float(b[band].mean()) if band.any() else None},'metrics':metrics}


def main():
    custody()
    if (HERE/'results.json').exists() or any((HERE/f'at_{s}.json').exists() for s in SEASONS[1:]):
        raise RuntimeError('attempt already exists')
    rows=[]; stats={}; hashes={}
    for s in SEASONS:
        if s == SEASONS[0]:
            raw=(HERE.parent/'round_27901/at_2021-22.json').read_bytes()
            if hashlib.sha256(raw).hexdigest() != 'a54cdb3978789df2bf9e3e24d75c2dbfc3ef33c11169935f09f708ced501e0bb':
                raise ValueError('initial source hash changed')
        else:
            with urlopen(f'https://raw.githubusercontent.com/openfootball/football.json/master/{s}/at.1.json',timeout=30) as response:
                raw=response.read()
            with (HERE/f'at_{s}.json').open('xb') as f: f.write(raw)
        hashes[s]=hashlib.sha256(raw).hexdigest()
        parsed,stats[s]=parse(raw,s); rows.extend(parsed)
    output={'source_sha256':hashes,'source_coverage':stats,**score(forecast(rows))}
    with (HERE/'results.json').open('x') as f: json.dump(output,f,indent=2); f.write('\n')
    print(json.dumps(output,indent=2))

if __name__=='__main__': main()
