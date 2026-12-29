import json, glob, re, unicodedata, os, time
import pandas as pd, numpy as np
from collections import Counter

T0=time.time()
ROOT="/workspace/master-betting"
HERE=os.path.join(ROOT,"research/freebuff_runs")
WORK=os.path.join(HERE,"_fbq788_work")
BOX=os.path.join(HERE,"fbq491_work/box_all.pkl")
NBA_BASE=os.path.join(HERE,"fs_nba_base.parquet")

def nn(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z0-9 ]',' ',s).strip()

box=pd.read_pickle(BOX); box['gid']=box['gid'].astype(str); box['pid']=box['pid'].astype(str)
for c in ['min','pf','starter','dnp']:
    box[c]=pd.to_numeric(box[c], errors='coerce').fillna(0.0)
fb=pd.read_parquet(NBA_BASE, columns=['pid','player'])
fb['pid']=fb['pid'].astype(str)
name_map=dict(zip(fb.drop_duplicates('pid')['pid'], fb.drop_duplicates('pid')['player'].astype(str)))
b26=box[box['season_label']=='2026-27']
for pid,nm in zip(b26['pid'].astype(str), b26['name'].astype(str)):
    if nm and nm!='nan': name_map[pid]=nm

gmeta=box.drop_duplicates('gid')[['gid','season_label','date_et']]
g2s=dict(zip(gmeta['gid'],gmeta['season_label']))
g2d=dict(zip(gmeta['gid'],gmeta['date_et'].astype(str)))
# per game roster info
grp_box=box.groupby('gid')
g2roster={g: dict(zip(grp['pid'].astype(str), zip(grp['team'].astype(str), grp['min'], grp['starter'], grp['pf']))) for g,grp in grp_box}
g2names={}
for g,grp in grp_box:
    lst=[]
    for pid in grp['pid'].astype(str):
        nm=name_map.get(pid)
        if nm: lst.append((nn(nm),pid))
    g2names[g]=sorted(lst,key=lambda x:-len(x[0]))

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
    roster=g2roster.get(gid,{})
    pid_set=set(roster)
    names=g2names.get(gid,[])
    fouls=[]; subs={}
    nplays=len(plays); nsub_parsed=0; nsub_all=0; nfoul=0; nfoul_matched=0
    for idx,p in enumerate(plays):
        if fmt=='slim':
            typ=p.get('t') or ''
            txt=p.get('x') or ''
            period=p.get('p')
            clock=parse_clock(p.get('c'))
            ath=[str(a) for a in (p.get('ath') or [])]
        else:
            typ=(p.get('type') or {}).get('text','') or ''
            txt=p.get('text') or ''
            period=(p.get('period') or {}).get('number')
            clock=parse_clock((p.get('clock') or {}).get('displayValue'))
            ath=[]
        if period is None or not np.isfinite(clock): continue
        t=elapsed(int(period), clock)
        tl=str(typ).lower(); txl=nn(txt)
        if 'foul' in tl and 'turnover' not in tl and 'technical' not in tl:
            nfoul+=1
            pid=None
            if ath and ath[0] in pid_set: pid=ath[0]
            if pid is None:
                for nm,pp in names:
                    if txl.startswith(nm): pid=pp; break
            if pid is not None:
                nfoul_matched+=1
                fouls.append((idx,pid,typ,int(period),t,clock))
        elif 'substitution' in tl:
            nsub_all+=1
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
                nsub_parsed+=1
                subs.setdefault(out,[]).append(t)
    return fouls, subs, dict(nplays=nplays, nfoul=nfoul, nfoul_matched=nfoul_matched,
                             nsub_all=nsub_all, nsub_parsed=nsub_parsed)

files=[]
for path in sorted(glob.glob(os.path.join(ROOT,"data/nba_factors/summary_slim/*.json"))):
    files.append((path,'slim'))
for path in sorted(glob.glob(os.path.join(ROOT,"data/raw/nba_v2/summary/*.json"))):
    files.append((path,'v2'))

seen=set(); rows=[]; meta=[]; subs_rows=[]; ftype=Counter()
for path,fmt in files:
    gid=os.path.basename(path)[:-5]
    if gid not in g2s: continue
    if gid in seen: continue
    if gid in g2s and g2s[gid] not in ('2025-26','2026-27'): continue
    if gid in seen: continue
    seen.add(gid)
    roster = g2roster.get(gid,{})
    fouls, subs, m = parse_game(path, gid, fmt)
    meta.append(dict(gid=gid, season=g2s[gid], date_et=g2d[gid], fmt=fmt, **m))
    # cumulative fouls per player in order
    cnt=Counter()
    for (idx,pid,typ,period,t,clock) in fouls:
        cnt[pid]+=1
        fc=cnt[pid]
        ftype[typ]+=1
        bucket=None
        if period<=2 and fc==2: bucket='A_2F_1H'
        elif period==3 and fc in (3,4): bucket='B_34F_Q3'
        if bucket is not None:
            # next sub-out strictly after t
            ts=[x for x in subs.get(pid,[]) if x>t]
            nxt=min(ts) if ts else np.nan
            dt=(nxt-t) if np.isfinite(nxt) else np.nan
            team,minact,starter,pfact=roster.get(pid,(np.nan,np.nan,np.nan,np.nan))
            rows.append(dict(gid=gid, season=g2s[gid], date_et=g2d[gid], team=team, pid=pid,
                             period=period, foul_count=fc, bucket=bucket, foul_elapsed=t,
                             next_sub_elapsed=nxt, dt_sub=dt,
                             pulled120=float(np.isfinite(dt) and dt<=120.0),
                             min_actual=minact, starter=starter, pf_actual=pfact))
    for pid,ts in subs.items():
        team,minact,starter,pfact=roster.get(pid,(np.nan,np.nan,np.nan,np.nan))
        for t in ts:
            subs_rows.append(dict(gid=gid, season=g2s[gid], date_et=g2d[gid], team=team, pid=pid,
                                  sub_elapsed=t, min_actual=minact, starter=starter))
    if len(meta)%200==0:
        print(f"parsed {len(meta)} games elapsed {time.time()-T0:.1f}s", flush=True)

tr=pd.DataFrame(rows)
mt=pd.DataFrame(meta)
sb=pd.DataFrame(subs_rows)
tr.to_parquet(os.path.join(WORK,"pbp_triggers.parquet"), index=False)
mt.to_parquet(os.path.join(WORK,"pbp_games_meta.parquet"), index=False)
sb.to_parquet(os.path.join(WORK,"pbp_subs.parquet"), index=False)
summary=dict(games=len(mt), by_fmt=mt['fmt'].value_counts().to_dict(),
             by_season=mt['season'].value_counts().to_dict(),
             plays=int(mt['nplays'].sum()), fouls=int(mt['nfoul'].sum()),
             fouls_matched=int(mt['nfoul_matched'].sum()),
             foul_match_rate=float(mt['nfoul_matched'].sum()/max(mt['nfoul'].sum(),1)),
             subs=int(mt['nsub_all'].sum()), subs_matched=int(mt['nsub_parsed'].sum()),
             sub_match_rate=float(mt['nsub_parsed'].sum()/max(mt['nsub_all'].sum(),1)),
             trigger_rows=int(len(tr)),
             triggers_by_season=tr.groupby('season').size().to_dict() if len(tr) else {},
             triggers_by_bucket=tr.groupby(['season','bucket']).agg(n=('pulled120','size'), pull120=('pulled120','mean')).reset_index().to_dict('records') if len(tr) else [],
             foul_types_top=dict(Counter(ftype).most_common(20)),
             elapsed_s=round(time.time()-T0,1))
json.dump(summary, open(os.path.join(WORK,"pbp_extract_summary.json"),"w"), indent=1)
print(json.dumps(summary, indent=1))
