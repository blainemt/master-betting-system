"""Single registered retrospective half/full match equation, paper research."""
from collections import Counter
from datetime import date
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
PRIOR_DIR = HERE.parent / 'round_27867'
ARCHIVE = HERE.parent / 'round_27860'
SCORED = LEDGER / 'SOCCER_R27868_HALF_FULL_SCORED.jsonl'
ABORT = LEDGER / 'SOCCER_R27868_HALF_FULL_ABORT.jsonl'
FAMILY = 'soccer|first_half_goal_and_full_match_3plus|poisson_increment_overlap'
SAMPLE = 'FRANCE-LIGUE1-2023-2025-OPENFOOTBALL'
SEASONS = {'2021-22': 380, '2022-23': 380, '2023-24': 306, '2024-25': 306}
spec = importlib.util.spec_from_file_location('prior', PRIOR_DIR/'study.py')
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def score_pair(value):
    if not isinstance(value, list) or len(value) != 2 or any(type(v) is not int or v < 0 for v in value):
        raise ValueError('invalid score pair')
    return value


def parse(raw, season, expected):
    data = json.loads(raw)
    matches = data['matches']
    if not isinstance(matches, list) or len(matches) != expected:
        raise ValueError(f'{season}: incomplete match count')
    year = int(season[:4]); code = str(year % 100).zfill(2) + str((year+1) % 100).zfill(2)
    pairs = Counter(); teams = set(); rows = []; missing = 0; inferred = 0
    for match in matches:
        h, a = match['team1'], match['team2']
        if not isinstance(h,str) or not h.strip() or not isinstance(a,str) or not a.strip() or h == a:
            raise ValueError('invalid team')
        day = date.fromisoformat(match['date'])
        if not date(year,7,1) <= day < date(year+1,7,1): raise ValueError('invalid date')
        full = score_pair(match['score']['ft'])
        half = match['score'].get('ht')
        if half is None and full == [0,0]: half = [0,0]; inferred += 1
        pairs[(h,a)] += 1; teams.update((h,a))
        if half is None:
            missing += 1
            continue
        half = score_pair(half)
        if any(x > y for x,y in zip(half,full)): raise ValueError('half exceeds final')
        first = sum(half); second = sum(full)-first
        rows.append({'season':code,'day':day,'home':h,'away':a,'first':first,'second':second})
    if len(teams)*(len(teams)-1) != expected or any(pairs[(h,a)] != 1 for h in teams for a in teams if h != a):
        raise ValueError('invalid round robin')
    info = {'season':season,'games':expected,'complete_or_inferred':len(rows),'inferred_zero_zero':inferred,'missing_excluded':missing}
    if len(rows) / expected < .95:
        raise ValueError(f'coverage gate failed: {json.dumps(info,sort_keys=True)}')
    return rows,info


def committed(path):
    expected = subprocess.check_output(['git','show','HEAD:'+str(path.relative_to(ROOT))],cwd=ROOT)
    if expected != path.read_bytes(): raise ValueError(f'uncommitted or changed: {path}')


def main():
    if any(p.exists() for p in (SCORED,ABORT,HERE/'results.json')): raise RuntimeError('look already resolved')
    for p in (HERE/'PREREG.md',HERE/'inputs.sha256',HERE/'study.py',HERE/'test_study.py',
              LEDGER/'SOCCER_R27868_HALF_FULL_LOOK.jsonl',PRIOR_DIR/'study.py'):
        committed(p)
    sample_looks = []
    family_looks = []
    for path in LEDGER.glob('*SCORED.jsonl'):
        for line in path.read_text().splitlines():
            try: rec = json.loads(line)
            except json.JSONDecodeError: continue
            if rec.get('sample_id') == SAMPLE: sample_looks.append(path.name)
            if rec.get('family_id') == FAMILY: family_looks.append(path.name)
    if set(sample_looks) != {'SOCCER_R27860_FGM_SCORED.jsonl','SOCCER_R27862_OPP_DEFENCE_SCORED.jsonl'} or family_looks:
        raise RuntimeError('look ledger eligibility changed')
    expected_hashes = {}
    for line in (HERE/'inputs.sha256').read_text().splitlines():
        digest,name=line.split(maxsplit=1); expected_hashes[Path(name).name]=digest
    rows=[]; coverage=[]
    try:
        for season,expected in SEASONS.items():
            path=ARCHIVE/f'france_{season}.json'; raw=path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != expected_hashes[path.name]: raise ValueError('source hash mismatch')
            these, info = parse(raw,season,expected); rows.extend(these); coverage.append(info)
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        ABORT.write_text(json.dumps({'record_type':'aborted_look','status':'ABORTED_UNSCORED','round':27868,'family_id':FAMILY,'sample_id':SAMPLE,'reason':str(exc),'previous_coverage':coverage,'counts_as_scored_look':False})+'\n')
        print('ABORT:',exc)
        return
    rng=prior.np.random.default_rng
    prior.np.random.default_rng=lambda unused: rng(27868)
    result=prior.calculate(prior.forecast(rows))
    result['coverage']=coverage
    result['source_sha256']=expected_hashes
    (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    SCORED.write_text(json.dumps({'record_type':'scored_look','status':'SCORED_EXPLORATORY','round':27868,'family_id':FAMILY,'sample_id':SAMPLE,'family_look_index':1,'sample_look_index':3,'sample_status':'CLOSED','n_matches':result['n'],'holm_p':[x['holm_p'] for x in result['metrics']],'results_path':str((HERE/'results.json').relative_to(ROOT))})+'\n')
    print(json.dumps(result,indent=2))


if __name__ == '__main__': main()
