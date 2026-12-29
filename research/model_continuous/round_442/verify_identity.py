import csv,hashlib,json
from collections import defaultdict
from pathlib import Path
out=Path('research/model_continuous/round_442'); d=json.loads((out/'identity_results.json').read_text());
for item in d['inputs'].values():assert hashlib.sha256(Path(item['path']).read_bytes()).hexdigest()==item['sha256']
f={r['game_id']:r for r in csv.DictReader(Path(d['inputs']['freeze']['path']).open())}; e=json.loads(Path(d['inputs']['evidence']['path']).read_text())['evidence']; es=json.loads(Path(d['inputs']['scoreboard']['path']).read_text())['events']; events={x['id']:x for x in es}; names=defaultdict(set);abbreviations=defaultdict(set)
for ev in es:
 for c in ev['competitions'][0]['competitors']:
  t=c['team']
  for k in ('displayName','shortDisplayName','location'):
   if t.get(k):names[t[k]].add(t['id'])
  if t.get('abbreviation'):abbreviations[t['abbreviation']].add(t['id'])
assert len(d['rows'])==24 and len({(r['game_id'],r['side']) for r in d['rows']})==24
for x in d['rows']:
 gid=x['game_id'];s=x['side']; team=next(c['team'] for c in events[gid]['competitions'][0]['competitors'] if c['homeAway']==s); forecast=e[gid]['forecast']; options=[team.get(k) for k in ('displayName','shortDisplayName','location')]
 assert x['team_id']==team['id'] and x['freeze_name']==f[gid][s] and x['forecast_name']==forecast[s] and x['official_abbr']==team['abbreviation'] and x['forecast_abbr']==forecast[s+'_abbr']
 assert x['freeze_match']==(f[gid][s] in options) and x['forecast_match']==(forecast[s] in options) and x['abbreviation_match']==(forecast[s+'_abbr']==team['abbreviation'])
 assert x['id_backed_candidate']==bool(team['id'] and x['freeze_match'] and x['forecast_match'] and x['abbreviation_match'])
changed=[x for x in d['rows'] if x['freeze_name']!=x['forecast_name']]; ambiguous=[{'game_id':x['game_id'],'side':x['side']} for x in changed if len(names[x['freeze_name']])!=1 or len(names[x['forecast_name']])!=1 or len(abbreviations[x['forecast_abbr']])!=1]; assert len(changed)==d['changed_name_sides']==15 and sum(x['id_backed_candidate'] for x in changed)==d['candidate_changed_name_sides']==15
assert sum(all(x['id_backed_candidate'] for x in d['rows'] if x['game_id']==g) for g in {x['game_id'] for x in d['rows']})==d['full_game_candidate_count']==12
v={'verified':True,'changed_name_sides':len(changed),'candidate_changed_name_sides':sum(x['id_backed_candidate'] for x in changed),'full_game_candidate_count':d['full_game_candidate_count'],'ambiguous_in_scoreboard':ambiguous,'scope':'same-day scoreboard only; source data are not proof of independent forecast team IDs or market identity'}
(out/'identity_verification.json').write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(v,indent=2))
