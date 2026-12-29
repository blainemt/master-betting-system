import json,glob,pandas as pd,numpy as np
def tm(s):
    try: m,ss=s.split(':'); return int(m)+int(ss)/60
    except: return np.nan
R=[]
for f in glob.glob('cache/sum/*.json'):
    j=json.load(open(f)); lg=f.split('/')[-1].split('_')[0]
    try: comp=j['header']['competitions'][0]
    except: continue
    gid=j['header']['id']; date=j['_date']
    teams={c['team']['abbreviation']:c for c in comp['competitors']}
    ab=list(teams)
    sc={a:float(teams[a].get('score',0) or 0) for a in ab}
    pc=(j.get('pickcenter') or [{}])[0]; spread=pc.get('spread'); total=pc.get('overUnder')
    homeab=[a for a in ab if teams[a]['homeAway']=='home'][0]
    for bp in (j.get('boxscore') or {}).get('players',[]):
        t=bp['team']['abbreviation']; opp=[a for a in ab if a!=t][0]; home=int(t==homeab)
        tsp=None if spread is None else (spread if home else -spread)  # team spread (neg = favorite)
        for grp in bp['statistics']:
            keys=grp.get('keys',[]); gname=grp.get('name')
            if lg=='nhl' and gname=='skaters' : continue
            for a in grp.get('athletes',[]):
                r=dict(lg=lg,gid=gid,date=date,team=t,opp=opp,home=home,pid=a['athlete']['id'],name=a['athlete']['displayName'],
                       starter=a.get('starter'),dnp=a.get('didNotPlay',False) or not a.get('stats'),reason=a.get('reason'),
                       team_spread=tsp,total=total,margin=sc[t]-sc[opp],grp=gname)
                st=dict(zip(keys,a.get('stats') or []))
                if lg=='nba' and st:
                    r['min']=float(st.get('minutes') or 0) if (st.get('minutes') or '').replace('.','').isdigit() else 0.0
                    for k,n in [('points','pts'),('rebounds','reb'),('assists','ast'),('fouls','pf')]:
                        try: r[n]=float(st.get(k))
                        except: r[n]=np.nan
                    try: m,at=st['threePointFieldGoalsMade-threePointFieldGoalsAttempted'].split('-'); r['tpm'],r['tpa']=float(m),float(at)
                    except: r['tpm']=r['tpa']=np.nan
                    try: m,at=st['fieldGoalsMade-fieldGoalsAttempted'].split('-'); r['fga']=float(at)
                    except: r['fga']=np.nan
                if lg=='nhl' and st and gname!='goalies':
                    r['g']=float(st.get('goals',0) or 0); r['a']=float(st.get('assists',0) or 0); r['p']=r['g']+r['a']
                    r['toi']=tm(st.get('timeOnIce','')); r['pptoi']=tm(st.get('powerPlayTimeOnIce','')); r['sog']=float(st.get('shotsTotal',0) or 0)
                if lg=='nhl' and gname=='goalies' and st:
                    r['ga']=float(st.get('goalsAgainst',0) or 0); r['sa']=float(st.get('shotsAgainst',0) or 0); r['gtoi']=tm(st.get('timeOnIce',''))
                R.append(r)
D=pd.DataFrame(R); D['date']=pd.to_datetime(D.date); D=D.sort_values(['lg','pid','date'])
D.to_pickle('cache/logs.pkl'); print(D.groupby('lg').size(), D.date.max())
