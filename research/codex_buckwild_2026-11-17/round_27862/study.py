"""One registered historical scoring look; no database, network, or trading access."""
from pathlib import Path
from collections import Counter, defaultdict
from datetime import date, timedelta
import hashlib, json, math, subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'SOCCER_R27862_OPP_DEFENCE_LOOK.jsonl'
SCORED = LEDGER / 'SOCCER_R27862_OPP_DEFENCE_SCORED.jsonl'
ABORT = LEDGER / 'SOCCER_R27862_OPP_DEFENCE_ABORT.jsonl'
FAMILY = 'soccer|home_goals_ge2|opponent_concession_adjustment'
SAMPLE = 'FRANCE-LIGUE1-2023-2025-OPENFOOTBALL'
SEASONS = {'2021-22': 380, '2022-23': 380, '2023-24': 306, '2024-25': 306}


def parse(raw, season, expected):
    matches = json.loads(raw)['matches']
    if not isinstance(matches, list) or len(matches) != expected:
        raise ValueError('wrong season match count')
    teams, pairs, rows = set(), Counter(), []
    year = int(season[:4])
    for m in matches:
        h, a = m['team1'], m['team2']
        if not isinstance(h, str) or not isinstance(a, str) or not h.strip() or not a.strip() or h == a:
            raise ValueError('invalid team names')
        day = date.fromisoformat(m['date'])
        if not date(year, 7, 1) <= day < date(year+1, 7, 1):
            raise ValueError('invalid date')
        goals = m['score']['ft']
        if not isinstance(goals, list) or len(goals) != 2 or any(type(x) is not int or x < 0 for x in goals):
            raise ValueError('invalid score')
        teams.update((h, a)); pairs[(h, a)] += 1
        rows.append((day, season, h, a, *goals))
    if len(teams)*(len(teams)-1) != expected or any(pairs[(h,a)] != 1 for h in teams for a in teams if h != a):
        raise ValueError('incomplete ordered league schedule')
    return rows


def probability(lam):
    return min(.999, max(.001, 1-math.exp(-lam)*(1+lam)))


def build(rows):
    rows = sorted(rows)
    history = defaultdict(list)
    earlier, j, league_goals = 0, 0, 0
    out = []
    for day, season, h, a, hg, ag in rows:
        while j < len(rows) and rows[j][0] <= day-timedelta(days=2):
            d, s, home, away, gh, ga = rows[j]
            history[home].append((gh, ga)); history[away].append((ga, gh))
            league_goals += gh+ga; earlier += 1; j += 1
        if season not in ('2023-24', '2024-25'):
            continue
        hs, av = history[h][-10:], history[a][-10:]
        if len(hs) < 5 or len(av) < 5 or earlier < 100:
            continue
        league = league_goals/(2*earlier)
        if league <= 0:
            raise ValueError('invalid league scoring rate')
        attack = (sum(x[0] for x in hs)+5*league)/(len(hs)+5)
        defense = (sum(x[1] for x in av)+5*league)/(len(av)+5)
        out.append((season, day.isoformat(), int(hg >= 2), probability(attack), probability(attack*(.5+.5*defense/league))))
    return out


def calc(obs):
    if not obs:
        raise ValueError('no eligible matches')
    y = np.array([r[2] for r in obs], dtype=float)
    a = np.array([r[3] for r in obs]); b = np.array([r[4] for r in obs])
    if len(set(y)) != 2:
        raise ValueError('missing outcome class')
    metrics=[]
    rng=np.random.default_rng(27862)
    idx=rng.integers(0,len(y),(5000,len(y)))
    for name, base, cand in [('brier',(a-y)**2,(b-y)**2), ('log_loss',-(y*np.log(a)+(1-y)*np.log1p(-a)),-(y*np.log(b)+(1-y)*np.log1p(-b)) )]:
        diff=cand-base; mean=float(diff.mean()); draws=diff[idx].mean(axis=1)
        p=(1+int(np.count_nonzero(np.abs(draws-mean)>=abs(mean))))/5001
        metrics.append({'metric':name,'baseline':float(base.mean()),'candidate':float(cand.mean()),'difference':mean,'ci95':np.quantile(draws,[.025,.975]).tolist(),'p_raw':p})
    order=sorted(range(2),key=lambda i:metrics[i]['p_raw']); last=0
    for rank,i in enumerate(order):
        last=max(last,min(1.,(2-rank)*metrics[i]['p_raw'])); metrics[i]['holm_p']=last
    mask=(b>=.7)&(b<=.9)
    return {'n_matches':len(obs),'n_dates':len({r[1] for r in obs}),'seasons':dict(Counter(r[0] for r in obs)), 'mean_baseline':float(a.mean()),'mean_candidate':float(b.mean()),'hit_rate':float(y.mean()),'band_70_90':{'n':int(mask.sum()),'mean_p':float(b[mask].mean()) if mask.any() else None,'hit_rate':float(y[mask].mean()) if mask.any() else None},'comparisons':metrics}


def committed(p):
    actual=subprocess.check_output(['git','show','HEAD:'+str(p.relative_to(ROOT))], cwd=ROOT)
    if actual != p.read_bytes():
        raise RuntimeError('uncommitted or modified: '+str(p))


def main():
    if any(p.exists() for p in [SCORED,ABORT,HERE/'results.json']):
        raise RuntimeError('already scored or aborted')
    for p in [HERE/'PREREG.md',HERE/'inputs.sha256',HERE/'study.py',HERE/'test_study.py',LOOK]:
        committed(p)
    prior=[]
    for p in LEDGER.glob('*SCORED.jsonl'):
        for line in p.read_text().splitlines():
            try: rec=json.loads(line)
            except json.JSONDecodeError: continue
            if rec.get('family_id') == FAMILY:
                raise RuntimeError('family already scored')
            if rec.get('sample_id') == SAMPLE:
                prior.append(p.name)
    if prior != ['SOCCER_R27860_FGM_SCORED.jsonl']:
        raise RuntimeError('unexpected scored sample looks: '+repr(prior))
    try:
        manifest={line.split(maxsplit=1)[1]:line.split(maxsplit=1)[0] for line in (HERE/'inputs.sha256').read_text().splitlines()}
        rows=[]
        for season,n in SEASONS.items():
            path=ROOT / f'research/codex_buckwild_2026-11-17/round_27860/france_{season}.json'
            raw=path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != manifest[str(path.relative_to(ROOT))]:
                raise ValueError('input hash mismatch')
            rows.extend(parse(raw,season,n))
        result=calc(build(rows))
        result['input_sha256']=manifest
        (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
        SCORED.write_text(json.dumps({'record_type':'scored_look','status':'SCORED_EXPLORATORY','round':27862,'family_id':FAMILY,'sample_id':SAMPLE,'broad_home_goals_family_look_index':3,'broad_home_goals_family_status':'CLOSED','overlapping_sample_look_index':2,'n_matches':result['n_matches'],'holm_p':[m['holm_p'] for m in result['comparisons']],'results':'research/codex_buckwild_2026-11-17/round_27862/results.json'})+'\n')
        print(json.dumps(result,indent=2))
    except Exception as exc:
        ABORT.write_text(json.dumps({'status':'ABORTED','round':27862,'family_id':FAMILY,'sample_id':SAMPLE,'scored_looks':0,'reason':str(exc)})+'\n')
        raise

if __name__ == '__main__':
    main()
