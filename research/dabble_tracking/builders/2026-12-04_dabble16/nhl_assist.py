"""NHL assists-Less-0.5 cross-check with assist_model.py (box scores thru Nov 28)."""
import json,sys,collections
sys.path.insert(0,'.')
import assist_model as am
rows=am.load(); by,pri=am.fit(rows)
print(len(rows),max(r['date'] for r in rows))
pred=json.load(open('/workspace/master-betting/data/predictions/nhl_2026-12-04.json'))['players']
pid={am.norm(p['display']):int(p['athlete_id']) for p in pred.values()}
# fallback: name map from box scores (first-initial + last name, team)
import glob
bx={}
for fp in glob.glob('/workspace/master-betting/data/raw/nhl_box/2026*.json')+glob.glob('nhl_box_new/*.json'):
    d=json.load(open(fp))
    for side in('awayTeam','homeTeam'):
        for grp in('forwards','defense'):
            for p in (d.get('playerByGameStats') or {}).get(side,{}).get(grp,[]):
                bx[(d[side]['abbrev'],am.norm(p['name']['default']))]=p['playerId']
pos={r['pid']:r['pos'] for r in rows}
lastgame={}
for r in rows: lastgame.setdefault(r['team'],set())
teamdates=collections.defaultdict(set); played=collections.defaultdict(set)
for r in rows: teamdates[r['team']].add(r['date']); played[r['pid']].add(r['date'])
TM={'SJ':'SJS','LA':'LAK','NJ':'NJD','TB':'TBL','UTAH':'UTA'}  # Dec 1 fix: ESPN->NHL abbrevs
out=[]
for x in json.load(open('cands.json')):
    if x['league']!='nhl' or x['raw_type']!='assists' or x['side']!='under' or x['line']!=0.5: continue
    n=am.norm(x['player']); i=pid.get(n)
    if not i:
        f,l=n.split(' ',1); i=bx.get((TM.get(x['team'],x['team']),am.norm(f[0]+' '+l)))
    if not i or i not in pos: print('nomap',x['player'],x['team']); continue
    p,lam,z,ng=am.p0(by,pri,i,pos[i])
    tn=TM.get(x['team'],x['team']); last=max(teamdates[tn]) if teamdates[tn] else None
    out.append(dict(player=x['player'],team=x['team'],nhl_id=i,assist_model_p=round(p,4),lam=round(lam,3),n_games=ng,novig=x['novig'],
        team_last_game=last,played_last=last in played[i]))
for o in sorted(out,key=lambda o:-(o['assist_model_p']+o['novig'])): print(o)
json.dump(out,open('nhl_assist_model.json','w'),indent=1)
