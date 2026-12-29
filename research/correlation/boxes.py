import json,glob,os,csv,re
B='/workspace/master-betting/data/raw/'
out=[]
def nk(s): return re.sub(r'[^A-Z]','',s.upper())
for fn in sorted(os.listdir(B+'nba_box')):
    d=json.load(open(B+'nba_box/'+fn))
    if not d.get('date','')>='2026-12-01': continue
    for t in d['players']:
        tm=t['team']['abbreviation']
        for blk in t['statistics']:
            keys=blk['keys']
            for a in blk['athletes']:
                st=dict(zip(keys,a.get('stats',[])))
                thr=st.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted','0-0').split('-')[0] if st else ''
                out.append(dict(sport='nba',date=d['date'][:10],event=d['id'],team=tm,jersey=a['athlete'].get('jersey',''),name=a['athlete']['shortName'],namekey=nk(a['athlete']['shortName']),
                  mins=st.get('minutes',''),pts=st.get('points',''),reb=st.get('rebounds',''),ast=st.get('assists',''),threes=thr,starter=a.get('starter'),dnp=a.get('didNotPlay'),reason=a.get('reason','')))
for fn in sorted(os.listdir(B+'nhl_box')):
    d=json.load(open(B+'nhl_box/'+fn))
    if not d.get('gameDate','')>='2026-12-01': continue
    for side in ('awayTeam','homeTeam'):
        tm=d[side]['abbrev']
        for pos in ('forwards','defense'):
            for a in d['playerByGameStats'][side][pos]:
                out.append(dict(sport='nhl',date=d['gameDate'],event=d['id'],team=tm,jersey=a['sweaterNumber'],name=a['name']['default'],namekey=nk(a['name']['default']),
                   mins=a.get('toi',''),pts=a.get('points',''),reb='',ast=a.get('assists',''),threes='',starter='',dnp='',reason='',goals=a.get('goals'),sog=a.get('sog'),pos=a.get('position')))
cols=['sport','date','event','team','jersey','name','namekey','mins','pts','reb','ast','threes','starter','dnp','reason','goals','sog','pos']
with open('box_lines.csv','w',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=cols); w.writeheader(); [w.writerow({c:r.get(c,'') for c in cols}) for r in out]
print(len(out))
