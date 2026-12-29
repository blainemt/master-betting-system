import csv,hashlib,json
from pathlib import Path
R=Path('research/model_continuous'); O=R/'round_442'
files={'freeze':R/'freeze_2026-12-02/freeze.csv','evidence':R/'freeze_2026-12-02/evidence.json','scoreboard':Path('data/cbb/scoreboard_20261202.json'),'prior':R/'round_441/verification.json'}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
before={k:digest(v) for k,v in files.items()}
prior=json.loads(files['prior'].read_text()); ids=prior['name_mismatch_ids']; assert len(ids)==len(set(ids))==12
freeze={r['game_id']:r for r in csv.DictReader(files['freeze'].open())}; evidence=json.loads(files['evidence'].read_text())['evidence']; events={e['id']:e for e in json.loads(files['scoreboard'].read_text())['events']}
rows=[]
for gid in ids:
 f=freeze[gid]; v=evidence[gid]['forecast']; assert str(v['game_id'])==gid
 ev=events.get(gid); teams={} if ev is None else {c['homeAway']:c['team'] for c in ev['competitions'][0]['competitors']}
 for side in ('home','away'):
  t=teams.get(side,{}); aliases={t.get(k) for k in ('displayName','shortDisplayName','location')} - {None,''}
  freeze_match=f[side] in aliases; forecast_match=v[side] in aliases; abbr_match=bool(v.get(side+'_abbr') and v[side+'_abbr']==t.get('abbreviation'))
  rows.append(dict(game_id=gid,side=side,team_id=t.get('id'),freeze_name=f[side],forecast_name=v[side],forecast_abbr=v.get(side+'_abbr'),official_abbr=t.get('abbreviation'),official_names=sorted(aliases),freeze_match=freeze_match,forecast_match=forecast_match,abbreviation_match=abbr_match,id_backed_candidate=bool(t.get('id') and freeze_match and forecast_match and abbr_match)))
assert before=={k:digest(v) for k,v in files.items()}
changed=[r for r in rows if r['freeze_name']!=r['forecast_name']]; candidates=[r for r in changed if r['id_backed_candidate']]
res={'inputs':{k:{'path':str(files[k]),'sha256':before[k]} for k in files},'n_games':len(ids),'n_sides':len(rows),'changed_name_sides':len(changed),'candidate_changed_name_sides':len(candidates),'full_game_candidate_count':sum(all(r['id_backed_candidate'] for r in rows if r['game_id']==gid) for gid in ids),'rows':rows}
(O/'identity_results.json').write_text(json.dumps(res,indent=2)+'\n'); print(json.dumps({k:v for k,v in res.items() if k!='rows'},indent=2));print(json.dumps(changed,indent=2))
