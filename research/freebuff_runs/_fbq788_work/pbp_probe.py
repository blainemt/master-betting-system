import json, glob, re, unicodedata, os
import pandas as pd, numpy as np
from collections import Counter

ROOT="/workspace/master-betting"
BOX=os.path.join(ROOT,"research/freebuff_runs/fbq491_work/box_all.pkl")
NBA_BASE=os.path.join(ROOT,"research/freebuff_runs/fs_nba_base.parquet")

def nn(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z0-9 ]',' ',s).strip()

box=pd.read_pickle(BOX); box['gid']=box['gid'].astype(str); box['pid']=box['pid'].astype(str)
# pid->name map from fs_nba_base for 2023-24..2025-26
fb=pd.read_parquet(NBA_BASE, columns=['pid','player'])
fb['pid']=fb['pid'].astype(str)
pn=fb.drop_duplicates('pid')
name_map=dict(zip(pn['pid'], pn['player'].astype(str)))
# box 2026-27 names
b26=box[box['season_label']=='2026-27']
for pid,nm in zip(b26['pid'].astype(str), b26['name'].astype(str)):
    if nm and nm!='nan': name_map[pid]=nm
print("name_map size", len(name_map))

gmeta=box.drop_duplicates('gid')[['gid','season_label','date_et']]
g2s=dict(zip(gmeta['gid'],gmeta['season_label']))
g2d=dict(zip(gmeta['gid'],gmeta['date_et'].astype(str)))
g2m=dict(zip(gmeta['gid'], {g: list(zip(grp['pid'].astype(str), grp['team'].astype(str), grp['starter'])) for g,grp in box.groupby('gid')}))
# build normalized name -> pid per gid (use global map names by pid; per gid roster)
g2names={}
for g,grp in box.groupby('gid'):
    lst=[]
    for pid in grp['pid'].astype(str):
        nm=name_map.get(pid)
        if nm:
            lst.append((nn(nm),pid))
    lst=sorted(lst,key=lambda x:-len(x[0]))
    g2names[g]=lst

def parse_clock(c):
    c=str(c).strip()
    if ':' in c:
        m,s=c.split(':'); return int(m)*60+float(s)
    try: return float(c)
    except: return np.nan

def elapsed(period, clock):
    if period<=4: return (period-1)*720+(720-clock)
    return 2880+(period-5)*300+(300-clock)

def parse_game(path, gid, fmt):
    d=json.load(open(path))
    plays=d.get('plays',[])
    roster=box[box['gid']==gid]
    pid_team=dict(zip(roster['pid'].astype(str), roster['team'].astype(str)))
    pid_set=set(pid_team)
    p2n=dict(zip(roster['pid'].astype(str), [name_map.get(p,'') for p in roster['pid'].astype(str)]))
    names=sorted([(nn(v),k) for k,v in p2n.items() if v], key=lambda x:-len(x[0]))
    fouls=[]; subs={}
    for idx,p in enumerate(plays):
        if fmt=='slim':
            typ=p.get('t') or ''
            txt=p.get('x') or ''
            period=p.get('p')
            clock=parse_clock(p.get('c'))
            ath=p.get('ath') or []
            ath=[str(a) for a in ath]
        else:
            typ=(p.get('type') or {}).get('text','') or ''
            txt=p.get('text') or ''
            period=(p.get('period') or {}).get('number')
            clock=parse_clock((p.get('clock') or {}).get('displayValue'))
            ath=[]
        if period is None or not np.isfinite(clock): continue
        t=elapsed(int(period), clock)
        tl=typ.lower()
        txl=nn(txt)
        if 'foul' in tl and 'turnover' not in tl and 'technical' not in tl:
            pid=None
            if ath and ath[0] in pid_set: pid=ath[0]
            if pid is None:
                for nm,pp in names:
                    if txl.startswith(nm): pid=pp; break
            if pid is not None:
                fouls.append((idx,pid,typ,int(period),t,clock))
        elif 'substitution' in tl:
            out=None; inn=None
            if len(ath)>=2 and ath[0] in pid_set and ath[1] in pid_set:
                inn,out=ath[0],ath[1]
            elif len(ath)==1 and ath[0] in pid_set:
                out=ath[0]
            if out is None:
                m=re.match(r'^(.*?) enters the game for (.*)$', txt)
                if m:
                    a=nn(m.group(1)); b=nn(m.group(2))
                    for nm,pp in names:
                        if a==nm and inn is None: inn=pp
                        if b==nm and out is None: out=pp
            if out is not None:
                subs.setdefault(out,[]).append(t)
    return fouls, subs

# probe one slim game and one v2 game
for gid,path,fmt in [('401809234','data/nba_factors/summary_slim/401809234.json','slim'),
                     ('401909088','data/raw/nba_v2/summary/401909088.json','v2')]:
    f,s=parse_game(os.path.join(ROOT,path), gid, fmt)
    print(gid, fmt, 'fouls',len(f),'subs players',len(s),'sub events',sum(len(v) for v in s.values()))
    print(' sample fouls', f[:3])
    print(' sample subs', list(s.items())[:2])
