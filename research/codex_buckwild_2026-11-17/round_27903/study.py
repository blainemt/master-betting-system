"""Single registered NFL prior-overtime prediction comparison."""
from collections import Counter, defaultdict
from datetime import date
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
STEM = 'NFL_R27903_Q4_PREVIOUS_OT'
FAMILY = 'nfl|team_fourth_quarter_drives_ge2|previous_overtime'
SAMPLE = 'NFL-2024-2025-TEAM-Q4-DRIVES'
COLUMNS = ['game_id', 'game_date', 'season', 'season_type', 'week', 'home_team',
           'away_team', 'posteam', 'qtr', 'down', 'drive']


def custody():
    for p in (HERE/'PREREG.md', HERE/'study.py', HERE/'test_study.py', LEDGER/(STEM+'_LOOK.jsonl')):
        saved = subprocess.check_output(['git', 'show', 'HEAD:'+str(p.relative_to(ROOT))], cwd=ROOT)
        if saved != p.read_bytes():
            raise ValueError('uncommitted dependency: '+str(p))
    reg = json.loads((LEDGER/(STEM+'_LOOK.jsonl')).read_text())
    if (reg['family_id'], reg['sample_id']) != (FAMILY, SAMPLE):
        raise ValueError('registration mismatch')
    if (HERE/'results.json').exists() or (HERE/'abort.json').exists():
        raise ValueError('attempt already disposed')
    for path in LEDGER.glob('*SCORED*.jsonl'):
        for line in path.read_text().splitlines():
            try: entry = json.loads(line)
            except (ValueError, TypeError): continue
            if entry.get('family_id') == FAMILY or entry.get('sample_id') == SAMPLE:
                raise ValueError('prior scored family or sample: '+str(path))


def parse(frame, year):
    if not set(COLUMNS).issubset(frame.columns): raise ValueError('missing columns')
    frame = frame.loc[(frame.season == year) & (frame.season_type == 'REG')].copy()
    if frame.game_id.isna().any(): raise ValueError('missing game id')
    groups = frame.groupby('game_id', sort=True)
    if len(groups) < 240: raise ValueError(f'{year}: only {len(groups)} games')
    games = []
    excluded = Counter()
    for gid, g in groups:
        vals = {}
        for col in ('game_date', 'week', 'home_team', 'away_team'):
            v = g[col].dropna().unique()
            if len(v) != 1: raise ValueError(f'{gid} inconsistent {col}')
            vals[col] = v[0]
        day = date.fromisoformat(str(vals['game_date']))
        h, a, week = vals['home_team'], vals['away_team'], int(vals['week'])
        if not isinstance(h,str) or not isinstance(a,str) or h == a or not 1 <= week <= 18:
            raise ValueError(f'{gid}: invalid game identity')
        q4 = g[(g.qtr == 4) & g.down.notna() & g.drive.notna()]
        counts = {t: q4.loc[q4.posteam == t, 'drive'].nunique() for t in (h, a)}
        if min(counts.values()) == 0:
            excluded['no_q4_down_either_team'] += 1
            continue
        games.append({'id':str(gid), 'day':day, 'season':year, 'week':week,
                      'home':h, 'away':a, 'ot':bool((g.qtr > 4).any()),
                      'y':{t:int(counts[t] >= 2) for t in (h,a)}})
    return games, dict(excluded)


def features(games):
    history = defaultdict(list)
    rows = []
    blocks = defaultdict(list)
    for g in games: blocks[(g['season'],g['week'])].append(g)
    for (season, week), block in sorted(blocks.items()):
        seen = set()
        for g in block:
            for team in (g['home'], g['away']):
                if team in seen: raise ValueError('team appears twice in week')
                seen.add(team)
                old = history[(season,team)]
                if not old: continue
                prev = old[-1]
                if prev['day'] >= g['day'] or prev['week'] >= week:
                    raise ValueError('history chronology')
                prior = old[-5:]
                smooth = (sum(item['y'] for item in prior)+2.5)/(len(prior)+5)
                rows.append({'id':g['id'], 'season':season, 'week':week,
                             'x':[int(team == g['home']), (g['day']-prev['day']).days/14, smooth],
                             'ot':int(prev['ot']), 'y':g['y'][team]})
        for g in block:
            for team in (g['home'],g['away']):
                history[(season,team)].append({'day':g['day'], 'week':week, 'ot':g['ot'], 'y':g['y'][team]})
    return rows


def predict(rows):
    forecasts = []
    for s,w in sorted({(r['season'],r['week']) for r in rows if r['season'] >= 2024}):
        train=[r for r in rows if (r['season'],r['week']) < (s,w)]
        test=[r for r in rows if (r['season'],r['week']) == (s,w)]
        if len(train)<100 or len({r['y'] for r in train})<2: continue
        x=np.asarray([r['x'] for r in train],dtype=float); y=[r['y'] for r in train]
        xt=np.asarray([r['x'] for r in test],dtype=float)
        models=[]
        for extra in (False,True):
            xx=np.column_stack((x,[r['ot'] for r in train])) if extra else x
            tt=np.column_stack((xt,[r['ot'] for r in test])) if extra else xt
            model=LogisticRegression(C=1,solver='lbfgs',max_iter=2000).fit(xx,y)
            models.append(model.predict_proba(tt)[:,1])
        for i,r in enumerate(test): forecasts.append({**r,'base':float(models[0][i]),'candidate':float(models[1][i])})
    return forecasts


def holm(p):
    order=np.argsort(p); adjusted=np.empty(len(p)); maximum=0.
    for rank,i in enumerate(order):
        maximum=max(maximum,min(1.,(len(p)-rank)*p[i])); adjusted[i]=maximum
    return adjusted.tolist()


def score(rows, draws=5000, seed=27903):
    if len(rows)<300 or sum(r['ot'] for r in rows)<20: raise ValueError('evaluation coverage gate')
    y=np.array([r['y'] for r in rows]); b=np.clip([r['base'] for r in rows],1e-12,1-1e-12)
    c=np.clip([r['candidate'] for r in rows],1e-12,1-1e-12)
    lb=-(y*np.log(b)+(1-y)*np.log(1-b)); lc=-(y*np.log(c)+(1-y)*np.log(1-c))
    metrics=[((b-y)**2,(c-y)**2),(lb,lc)]
    ids=np.array([r['id'] for r in rows]); unique, inverse=np.unique(ids,return_inverse=True)
    sizes=np.bincount(inverse); rng=np.random.default_rng(seed)
    inds=rng.integers(0,len(unique),size=(draws,len(unique)))
    results=[]; pvals=[]
    for base,cand in metrics:
        sums=np.bincount(inverse,weights=cand-base)
        delta=float(np.mean(cand-base)); boot=sums[inds].sum(axis=1)/sizes[inds].sum(axis=1)
        p=(1+int(np.sum(np.abs(boot-delta)>=abs(delta))))/(draws+1)
        results.append({'base':float(np.mean(base)),'candidate':float(np.mean(cand)),
                        'difference':delta,'ci95':np.quantile(boot,[.025,.975]).tolist()})
        pvals.append(p)
    for record,p in zip(results,holm(pvals)): record['holm_p']=p
    return dict(zip(('brier','log_loss'),results)),len(unique)


def main():
    custody(); games=[]; sources={}; exclusions={}
    for year in range(2022,2026):
        if year == 2025:
            raw=(ROOT/'research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet').read_bytes()
        else:
            url=f'https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{year}.parquet'
            with urlopen(url,timeout=120) as response: raw=response.read()
        digest=hashlib.sha256(raw).hexdigest()
        if year == 2025 and digest != '79e2e57c5fab184a45b4040287a0b624b02b058be3a829550ff76d48f7c5d633':
            raise ValueError('2025 hash mismatch')
        frame=pd.read_parquet(BytesIO(raw),columns=COLUMNS)
        parsed,exc=parse(frame,year); games.extend(parsed)
        sources[str(year)]={'sha256':digest,'bytes':len(raw),'games':len(parsed)}; exclusions[str(year)]=exc
    rows=predict(features(games)); metrics,n_games=score(rows)
    byseason={}
    for season in (2024,2025):
        r=[x for x in rows if x['season']==season]
        byseason[str(season)]={'team_games':len(r),'previous_ot':sum(x['ot'] for x in r),
                               'mean_base':float(np.mean([x['base'] for x in r])),
                               'mean_candidate':float(np.mean([x['candidate'] for x in r])),
                               'hit_rate':float(np.mean([x['y'] for x in r]))}
    out={'family_id':FAMILY,'sample_id':SAMPLE,'sources':sources,'exclusions':exclusions,
         'n_team_games':len(rows),'n_games':n_games,'previous_ot_team_games':sum(x['ot'] for x in rows),
         'seasons':byseason,'metrics':metrics,'market':'unavailable'}
    (HERE/'results.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))


if __name__ == '__main__': main()
