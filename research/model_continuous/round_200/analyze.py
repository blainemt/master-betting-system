#!/usr/bin/env python3
import collections, csv, hashlib, json, math
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression

outdir = Path('research/model_continuous/round_200')
paths = {'rows': Path('research/model_continuous/round_199/rows.jsonl'),
         'games': Path('data/_guardian_backfill/2026-11-30_allsports/nfl/games.csv'),
         'prereg': outdir / 'PREREG.md'}
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
games = collections.defaultdict(list)
with paths['games'].open() as f:
    for g in csv.DictReader(f):
        if g['season'] == '2026' and g['game_type'] == 'REG': games[g['game_id']].append(g)
rows, exclusions = [], collections.Counter()
for line in paths['rows'].open():
    r = json.loads(line)
    for stale in ('interaction', 'additive', 'candidate'): r.pop(stale, None)
    prior = r.get('prior_games', [])
    if not prior or len(games[prior[-1]]) != 1:
        exclusions['missing_or_nonunique_prior'] += 1; continue
    g = games[prior[-1]][0]
    if (g['overtime'] not in ('0','1') or not g['home_score'] or not g['away_score']
        or g['gameday'] >= r['game_date'] or r['team'] not in (g['home_team'], g['away_team'])):
        exclusions['invalid_prior'] += 1; continue
    r['previous_ot'] = int(g['overtime'])
    r['interaction'] = (r['share'] - .2) * r['previous_ot']
    rows.append(r)
def features(r):
    p = np.clip(r['p'], .001, .999)
    return [math.log(p/(1-p)), r['share']-.2, r['previous_ot'], r['current_short']]
scored, skipped = [], collections.Counter()
for event in sorted({r['event'] for r in rows}):
    train = [r for r in rows if r['event'] != event]
    test = [r for r in rows if r['event'] == event]
    reason = None
    if len({r['event'] for r in train}) < 5 or len(train) < 20: reason = 'insufficient_training'
    elif len({r['hit'] for r in train}) < 2: reason = 'one_training_class'
    elif len({round(r['interaction'],12) for r in train}) < 2: reason = 'constant_interaction'
    if reason:
        skipped[reason] += len(test); continue
    x, xt = np.array([features(r) for r in train]), np.array([features(r) for r in test])
    for key, interaction in [('additive',False),('candidate',True)]:
        m = LogisticRegression(C=.1, solver='lbfgs', max_iter=2000)
        xx = np.column_stack((x,[r['interaction'] for r in train])) if interaction else x
        z = np.column_stack((xt,[r['interaction'] for r in test])) if interaction else xt
        m.fit(xx,[r['hit'] for r in train])
        for row, value in zip(test,m.predict_proba(z)[:,1]): row[key] = float(value)
    scored.extend(test)
def loss(prob, hit):
    p, y = np.asarray(prob), np.asarray(hit)
    q = np.clip(p,.001,.999)
    return (p-y)**2, -y*np.log(q)-(1-y)*np.log1p(-q)
result = {'hashes':{k:sha(v) for k,v in paths.items()}, 'input_sides':len(rows)+sum(exclusions.values()),
          'exclusions':dict(exclusions), 'included_sides':len(rows),
          'previous_ot_sides':sum(r['previous_ot'] for r in rows),
          'previous_ot_games':len({r['event'] for r in rows if r['previous_ot']}),
          'skipped_folds':dict(skipped), 'scored_sides':len(scored),
          'scored_games':len({r['event'] for r in scored}),
          'scored_dates':len({r['game_date'] for r in scored})}
if scored:
    y = [r['hit'] for r in scored]
    losses = {k:loss([r[k] for r in scored],y) for k in ('p','ask','additive','candidate')}
    result['hits']=sum(y)
    result['means']={k:float(np.mean([r[k] for r in scored])) for k in ('p','ask')}
    result['scores']={k:{'brier':float(v[0].mean()),'log_loss':float(v[1].mean())} for k,v in losses.items()}
    result['max_probability_change']=max(abs(r['candidate']-r['additive']) for r in scored)
    events=sorted({r['event'] for r in scored})
    if len(events)>=10:
        groups=[np.array([i for i,r in enumerate(scored) if r['event']==e]) for e in events]
        samples=np.random.default_rng(200).integers(0,len(events),size=(5000,len(events)))
        intervals={}
        for baseline in ('additive','ask'):
            intervals[baseline]={}
            for j,metric in enumerate(('brier','log_loss')):
                d=losses['candidate'][j]-losses[baseline][j]
                vals=[np.mean(d[np.concatenate([groups[i] for i in sample])]) for sample in samples]
                intervals[baseline][metric]=[float(x) for x in np.quantile(vals,[.025,.975])]
        result['candidate_minus_baseline_game_bootstrap_95']=intervals
outdir.joinpath('rows.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
outdir.joinpath('results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,indent=2,sort_keys=True))
