"""Single registered French-league dependence look; never reads live sources."""
from pathlib import Path
from collections import Counter
from datetime import date
import hashlib
import importlib.util
import json
import subprocess
import urllib.request

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
FAMILY = 'soccer|both_teams_score_2plus|fitted_fgm_dependence'
SAMPLE = 'FRANCE-LIGUE1-2023-2025-OPENFOOTBALL'
LOOK = LEDGER / 'SOCCER_R27860_FGM_LOOK.jsonl'
SCORED = LEDGER / 'SOCCER_R27860_FGM_SCORED.jsonl'
ABORT = LEDGER / 'SOCCER_R27860_FGM_ABORT.jsonl'
SEASONS = {'2021-22': 380, '2022-23': 380, '2023-24': 306, '2024-25': 306}

# The earlier source-failed study's equation was already fixed and reviewed.
SPEC = importlib.util.spec_from_file_location('prior_study', HERE.parent / 'round_27856/study.py')
prior = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prior)


def parse(raw, season, expected):
    data = json.loads(raw)
    matches = data['matches']
    if not isinstance(matches, list) or len(matches) != expected:
        raise ValueError(f'{season}: expected {expected} matches')
    pairs = Counter()
    teams = set()
    rows = []
    year = int(season[:4])
    code = str(year % 100).zfill(2) + str((year + 1) % 100).zfill(2)
    for match in matches:
        home, away = match['team1'], match['team2']
        if not isinstance(home, str) or not isinstance(away, str) or not home.strip() or not away.strip() or home == away:
            raise ValueError('invalid teams')
        day = date.fromisoformat(match['date'])
        if not date(year, 7, 1) <= day < date(year + 1, 7, 1):
            raise ValueError('date outside season')
        goals = match['score']['ft']
        if not isinstance(goals, list) or len(goals) != 2 or any(type(v) is not int or v < 0 for v in goals):
            raise ValueError('invalid final scores')
        teams.update((home, away))
        pairs[(home, away)] += 1
        rows.append((day, code, home, away, *goals))
    if len(teams) * (len(teams) - 1) != expected or any(pairs[(h, a)] != 1 for h in teams for a in teams if h != a):
        raise ValueError('incomplete or duplicated double round robin')
    return rows


def verify_committed(path):
    recorded = subprocess.check_output(['git', 'show', 'HEAD:' + str(path.relative_to(ROOT))], cwd=ROOT)
    if recorded != path.read_bytes():
        raise RuntimeError(f'uncommitted or modified: {path}')


def main():
    if any(p.exists() for p in (SCORED, ABORT, HERE / 'results.json')):
        raise RuntimeError('already scored or aborted')
    for p in (HERE/'PREREG.md', LOOK, HERE/'study.py', HERE/'test_study.py', HERE.parent/'round_27856/study.py'):
        verify_committed(p)
    prior_scored = set()
    for path in LEDGER.glob('*SCORED.jsonl'):
        for line in path.read_text().splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get('family_id') == FAMILY or rec.get('sample_id') == SAMPLE:
                raise RuntimeError('conflicting scored family/sample')
            if path.name in ('EPL_R27846_SCORED.jsonl', 'EPL_R27852_JOINT_SCORED.jsonl') and rec.get('status', '').upper() in ('SCORED', 'SCORED_EXPLORATORY'):
                prior_scored.add(path.name)
    if len(prior_scored) != 2:
        raise RuntimeError('expected two previous broad family scores')
    hashes, rows = {}, []
    try:
        for season, expected in SEASONS.items():
            url = f'https://raw.githubusercontent.com/openfootball/football.json/master/{season}/fr.1.json'
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'paper-research/1.0'}), timeout=30) as response:
                raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ValueError('source too large')
            path = HERE / f'france_{season}.json'
            with path.open('xb') as f:
                f.write(raw)
            hashes[path.name] = hashlib.sha256(raw).hexdigest()
            rows.extend(parse(raw, season, expected))
        if any(hashlib.sha256((HERE/name).read_bytes()).hexdigest() != digest for name, digest in hashes.items()):
            raise ValueError('source changed')
        # Keep the registered seed local to this one scoring call.
        original_rng = prior.np.random.default_rng
        prior.np.random.default_rng = lambda unused: original_rng(27860)
        try:
            result = prior.score(prior.build_observations(rows))
        finally:
            prior.np.random.default_rng = original_rng
        result['source_sha256'] = hashes
        (HERE/'results.json').write_text(json.dumps(result, indent=2)+'\n')
        SCORED.write_text(json.dumps({'record_type':'scored_look','status':'SCORED_EXPLORATORY','round':27860,'family_id':FAMILY,'sample_id':SAMPLE,'broad_family':'soccer opposing-score dependence','broad_family_look_index':3,'broad_family_status':'CLOSED','n_games':result['n_games'],'holm_p':[x['holm_p'] for x in result['comparisons']],'results_path':str((HERE/'results.json').relative_to(ROOT))})+'\n')
        print(json.dumps(result, indent=2))
    except Exception as exc:
        ABORT.write_text(json.dumps({'status':'ABORTED','round':27860,'family_id':FAMILY,'sample_id':SAMPLE,'reason':str(exc),'scored_looks':0,'source_sha256':hashes})+'\n')
        raise


if __name__ == '__main__':
    main()
