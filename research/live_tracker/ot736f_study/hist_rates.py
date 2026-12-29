import json,glob,os,re,unicodedata
from collections import defaultdict
RAW='/workspace/master-betting/data/raw'
BF='/workspace/master-betting/data/_guardian_backfill/2026-12-15/finals'
def norm(s):
    s=unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z]','',s)
# NBA
nba=defaultdict(dict)  # player -> gameid -> (date, pts, min)
for f in glob.glob(RAW+'/nba_v2/box/*.json')+glob.glob(RAW+'/nba_box/*.json')+glob.glob(BF+'/nba_box/*.json'):
    try: d=json.load(open(f))
    except Exception: continue
    gid=os.path.basename(f)[:-5]
    date=d.get('date') or ''
    pls=d.get('players')
    if pls is None and 'boxscore' in d: pls=d['boxscore'].get('players')
    if not pls: continue
    for tm in pls:
        for st in tm.get('statistics',[]):
            labs=st.get('names') or st.get('labels') or []
            for a in st.get('athletes',[]):
                nm=a['athlete'].get('displayName')
                s=dict(zip(labs,a.get('stats',[])))
                if a.get('didNotPlay'): continue
                try: pts=float(s.get('PTS'))
                except Exception: continue
                try: mins=float(str(s.get('MIN')).split(':')[0])
                except Exception: mins=None
                nba[norm(nm)][gid]=(date,pts,mins)
nbh=defaultdict(dict)
for f in glob.glob(RAW+'/nhl_box/*.json')+glob.glob(BF+'/nhl_box/*.json')+glob.glob(RAW+'/nhl_v2/box/*.json'):
    try: d=json.load(open(f))
    except Exception: continue
    gid=os.path.basename(f)[:-5]
    date=d.get('gameDate') or ''
    pb=d.get('playerByGameStats') or {}
    for side in ('awayTeam','homeTeam'):
        t=pb.get(side) or {}
        ab=(d.get(side) or {}).get('abbrev')
        for grp in ('forwards','defense','defensemen'):
            for p in t.get(grp,[]) or []:
                nm=(p.get('name') or {}).get('default','')
                key=(norm(nm),ab)
                nbh[key][gid]=(date,p.get('points'),p.get('toi'))
dates=sorted(v[0] for g in nba.values() for v in g.values() if v[0])
print('nba players',len(nba),'games',len({g for v in nba.values() for g in v}), dates[0] if dates else None, dates[-1] if dates else None)
nd=sorted(v[0] for g in nbh.values() for v in g.values() if v[0])
print('nhl keys',len(nbh),'games',len({g for v in nbh.values() for g in v}), nd[0] if nd else None, nd[-1] if nd else None)
import pickle
pickle.dump((dict(nba),dict(nbh)),open('hist_logs.pkl','wb'))
