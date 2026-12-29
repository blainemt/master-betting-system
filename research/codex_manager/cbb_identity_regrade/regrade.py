#!/usr/bin/env python3
"""Regrade original identity rejections from free ESPN summaries; outputs new files only."""
import csv, gzip, hashlib, importlib.util, json, math, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('grader', ROOT/'research/model_continuous/cbb_identity_grader.py')
g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
oldpath = ROOT/'research/model_continuous/round_260/grade.json.gz'
freezepath = ROOT/'research/model_continuous/freeze_2026-12-01/freeze.csv'
cumpath = ROOT/'research/model_continuous/freeze_cumulative/score.json'
with gzip.open(oldpath, 'rt') as f: old = json.load(f)
with freezepath.open(newline='') as f: frozen = {r['game_id']:r for r in csv.DictReader(f)}
base = json.loads(cumpath.read_text())['priced_rows']
ids = [d['game_id'] for d in old['decisions'] if 'identity' in d['reason']]
assert len(ids) == len(set(ids)) == 16
assert not set(ids) & {r['game_id'] for r in base}
def fetch(game_id):
    url = 'https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event='+game_id
    with urllib.request.urlopen(url, timeout=25) as f: return json.load(f)
with ThreadPoolExecutor(max_workers=4) as pool: summaries = list(pool.map(fetch, ids))
rows=[]; decisions=[]
for game_id, s in zip(ids, summaries):
    row=frozen[game_id]; reason=g.identity_reason(row,s)
    comp=s['header']['competitions'][0]
    teams={c['homeAway']:c for c in comp['competitors']}
    d={'game_id':game_id,'freeze_home':row['home'],'freeze_away':row['away'], 'espn_home':teams['home']['team']['displayName'], 'espn_away':teams['away']['team']['displayName'], 'identity_reason':reason,'ticker':row['ticker']}
    if reason: d['reason']=reason; decisions.append(d); continue
    status=comp['status']['type']
    if not (status.get('completed') and status.get('state')=='post' and status.get('name')=='STATUS_FINAL'):
        d['reason']='not_final'; decisions.append(d); continue
    hs, aw = int(teams['home']['score']), int(teams['away']['score'])
    if hs == aw: d['reason']='tied'; decisions.append(d); continue
    p=float(row['model_p']); assert math.isfinite(p) and 0 <= p <= 1
    r={'game_id':game_id,'ticker':row['ticker'],'home':row['home'],'away':row['away'],'espn_home':d['espn_home'],'espn_away':d['espn_away'],'home_score':hs,'away_score':aw,'y':int(hs>aw),'model_p':p,'bucket':row['bucket']}
    if row['ask']:
        r['ask']=float(row['ask']); assert 0 < r['ask'] < 1
    rows.append(r); d['reason']='scored'; decisions.append(d)
priced=[r for r in rows if 'ask' in r]
obj={'method':'ESPN final scores; no Kalshi settlement verification for recovered games','sources':{'original_grade_sha256':hashlib.sha256(oldpath.read_bytes()).hexdigest(),'freeze_sha256':hashlib.sha256(freezepath.read_bytes()).hexdigest(),'baseline_sha256':hashlib.sha256(cumpath.read_bytes()).hexdigest()}, 'decisions':decisions,'recovered':rows,'metrics':{'baseline':g.metrics(base),'recovered_priced':g.metrics(priced),'combined':g.metrics(base+priced)}}
with (OUT/'score.json').open('x') as f: json.dump(obj,f,indent=2,allow_nan=False); f.write('\n')
print(json.dumps({'decisions':decisions,'metrics':obj['metrics']},indent=2))
