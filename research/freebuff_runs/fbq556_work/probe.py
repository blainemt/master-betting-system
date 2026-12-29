import glob, gzip, json, os, pickle, time, collections
import numpy as np, pandas as pd
from zoneinfo import ZoneInfo
T0=time.time()
ROOT='/workspace/master-betting'
ET=ZoneInfo('America/New_York')
ALIAS={"WIN":"WPG","WAS":"WSH","TB":"TBL","LA":"LAK","SJ":"SJS","NJ":"NJD","ARI":"UTA","TAM":"TBL"}
def norm_team(s):
    if s is None: return ''
    s=str(s).strip().upper(); return ALIAS.get(s,s)
def sec(s):
    try:
        a,b=str(s).split(':'); return 60*int(a)+int(b)
    except Exception: return None
def etdate(ts):
    t=pd.to_datetime(ts,utc=True,errors='coerce')
    return None if pd.isna(t) else t.tz_convert(ET).strftime('%Y-%m-%d')

# ---------- slim PBP (historical + 2026 early) team post-faceoff 10s SOG ----------
def parse_slim(path):
    with gzip.open(path,'rt') as f: d=json.load(f)
    if d.get('gameType')!=2 or d.get('gameState') not in ('OFF','FINAL'): return None
    h,a=d['homeTeam'],d['awayTeam']
    hid,aid=h['id'],a['id']
    hab, aab = norm_team(h['abbrev']), norm_team(a['abbrev'])
    gid=str(d['id']); ed=etdate(d.get('startTimeUTC'))
    T={hid:dict(fo_won=0.,fo_total=0.,postfo_for=0.,postfo_ag=0.,postfo_win_for=0.,postfo_lose_for=0.,postfo_win_ag=0.,postfo_lose_ag=0.,postfo_oz_for=0.), aid:dict(fo_won=0.,fo_total=0.,postfo_for=0.,postfo_ag=0.,postfo_win_for=0.,postfo_lose_for=0.,postfo_win_ag=0.,postfo_lose_ag=0.,postfo_oz_for=0.)}
    plays=[]
    for p in d.get('plays',[]):
        per=p.get('period')
        if per not in (1,2,3): continue
        t=sec(p.get('time'))
        if t is None or t<0 or t>1200: continue
        plays.append((per,t,p.get('sortOrder') or 0,p))
    plays.sort(key=lambda x:(x[0],x[1],x[2]))
    # build per period list, faceoff windows
    byper=collections.defaultdict(list)
    for x in plays: byper[x[0]].append(x)
    for per, evs in byper.items():
        evs_sorted=sorted(evs, key=lambda x:(x[1],x[2]))
        for i,(per_,t,so,p) in enumerate(evs_sorted):
            typ=p.get('type'); own=p.get('owner')
            if typ=='faceoff':
                if own in T:
                    T[own]['fo_won']+=1; T[hid]['fo_total']+=1; T[aid]['fo_total']+=1
                end=t+10.0
                j=i+1
                while j<len(evs_sorted):
                    tj=evs_sorted[j][1]; pj=evs_sorted[j][3]; typj=pj.get('type')
                    if tj>end: break
                    if typj=='faceoff': break
                    if typj in ('shot-on-goal','goal'):
                        shoot=pj.get('owner')
                        if shoot in T:
                            opp=aid if shoot==hid else hid
                            T[shoot]['postfo_for']+=1
                            T[opp]['postfo_ag']+=1
                            if shoot==own:
                                T[shoot]['postfo_win_for']+=1
                                if opp in T: T[opp]['postfo_win_ag']+=1
                            else:
                                T[shoot]['postfo_lose_for']+=1
                                if own in T: T[own]['postfo_lose_ag']+=1
                    j+=1
    rows=[]
    for tid,ab,opp,home in [(hid,hab,aab,1),(aid,aab,hab,0)]:
        r={'gid':gid,'slate_date':ed,'team':ab,'opp':opp,'home':home,'season':gid[:4]}
        r.update(T[tid]); rows.append(r)
    return rows

def run_slim():
    fs=sorted(glob.glob(f'{ROOT}/research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz'))
    out=[]
    for p in fs:
        try:
            r=parse_slim(p)
            if r: out.extend(r)
        except Exception as e: pass
    df=pd.DataFrame(out)
    df['gid']=df.gid.astype(str)
    print('SLIM games',df.gid.nunique(),'rows',len(df),'date',df.slate_date.min(),df.slate_date.max(),'secs',round(time.time()-T0,1))
    print(df.groupby('season').agg(g=('gid','nunique'),postfo=('postfo_for','mean'),fo=('fo_total','mean'),fo_pct=('fo_won',lambda s: np.nan)))
    return df

# ---------- full 2026-27 PBP: player faceoffs + post-faceoff SOG + team zone postfo ----------
def parse_full(path):
    with open(path) as f: d=json.load(f)
    if d.get('gameType')!=2 or d.get('gameState') not in ('OFF','FINAL'): return None
    h,a=d['homeTeam'],d['awayTeam']; hid,aid=h['id'],a['id']
    hab,aab=norm_team(h['abbrev']),norm_team(a['abbrev'])
    gid=str(d['id']); ed=etdate(d.get('startTimeUTC'))
    # roster map
    rost={}
    for sp in d.get('rosterSpots',[]) or []:
        pid=str(sp.get('playerId')); tn=sp.get('teamId')
        nm=((sp.get('firstName') or {}).get('default','')+' '+((sp.get('lastName') or {}).get('default',''))).strip()
        rost[pid]={'team':hab if tn==hid else (aab if tn==aid else ''),'pos':sp.get('positionCode'),'name':nm}
    T={hab:collections.defaultdict(float), aab:collections.defaultdict(float)}
    P=collections.defaultdict(lambda: collections.defaultdict(float))
    Pmeta={}
    def pteam(pid):
        if pid in rost: return hab if rost[pid]['team']==hab else (aab if rost[pid]['team']==aab else None)
        return None
    plays=[]
    for p in d.get('plays',[]):
        per=(p.get('periodDescriptor') or {}).get('number')
        if per not in (1,2,3): continue
        t=sec(p.get('timeInPeriod'))
        if t is None or t<0 or t>1200: continue
        plays.append((per,t,p.get('sortOrder') or 0,p))
    plays.sort(key=lambda x:(x[0],x[1],x[2]))
    byper=collections.defaultdict(list)
    for x in plays: byper[x[0]].append(x)
    for per, evs in byper.items():
        evs=sorted(evs,key=lambda x:(x[1],x[2]))
        for i,(per_,t,so,p) in enumerate(evs):
            typ=p.get('typeDescKey'); det=p.get('details') or {}
            if typ=='faceoff':
                zc=det.get('zoneCode'); w=str(det.get('winningPlayerId') or ''); l=str(det.get('losingPlayerId') or '')
                wt=pteam(w); lt=pteam(l)
                if wt in T:
                    T[wt]['fo_won']+=1; T[wt]['fo_total']+=1
                    if lt in T: T[lt]['fo_total']+=1
                    if zc=='O': T[wt]['oz_fo_won']+=1
                    elif zc=='D': T[wt]['dz_fo_won']+=1
                if w:
                    P[w]['fo_taken']+=1; P[w]['fo_won']+=1
                    if zc=='O': P[w]['oz_fo_taken']+=1; P[w]['oz_fo_won']+=1
                    elif zc=='D': P[w]['dz_fo_taken']+=1
                    Pmeta[w]=rost.get(w,{})
                if l:
                    P[l]['fo_taken']+=1
                    lz={'O':'D','D':'O'}.get(zc,zc)
                    if lz=='O': P[l]['oz_fo_taken']+=1
                    elif lz=='D': P[l]['dz_fo_taken']+=1
                    Pmeta[l]=rost.get(l,{})
                # window until next faceoff or 10s
                end=t+10.0; j=i+1
                while j<len(evs):
                    tj=evs[j][1]; pj=evs[j][3]; typj=pj.get('typeDescKey'); detj=pj.get('details') or {}
                    if tj>end: break
                    if typj=='faceoff': break
                    if typj in ('shot-on-goal','goal'):
                        sh=str((detj.get('scoringPlayerId') if typj=='goal' else detj.get('shootingPlayerId')) or '')
                        st=pteam(sh) or (hab if detj.get('eventOwnerTeamId')==hid else (aab if detj.get('eventOwnerTeamId')==aid else None))
                        if st in T:
                            opp=aab if st==hab else hab
                            T[st]['postfo_for']+=1; T[opp]['postfo_ag']+=1
                            if st==wt:
                                T[st]['postfo_win_for']+=1
                            if zc=='O':
                                T[st]['postoz_for']+=1
                                if st!=wt: T[st]['postoz_counter_for']+=1
                            if sh:
                                P[sh]['postfo_sog10']+=1; Pmeta[sh]=rost.get(sh,{})
                                if zc=='O' and st==wt: P[sh]['postoz_sog10']+=1
                    j+=1
            elif typ in ('shot-on-goal','goal'):
                sh=str((det.get('scoringPlayerId') if typ=='goal' else det.get('shootingPlayerId')) or '')
                et=det.get('eventOwnerTeamId'); st=hab if et==hid else (aab if et==aid else pteam(sh))
                if st in T:
                    T[st]['sog'+ ('_goal' if typ=='goal' else '')]+=1
                if sh:
                    P[sh]['sog_obs']+=1
                    if typ=='goal': P[sh]['goals_obs']+=1
                    Pmeta[sh]=rost.get(sh,{})
                if typ=='goal':
                    for ak in ('assist1PlayerId','assist2PlayerId'):
                        ap=str(det.get(ak) or '')
                        if ap:
                            P[ap]['assists_obs']+=1; Pmeta[ap]=rost.get(ap,{})
    trows=[]
    for ab,opp,home in [(hab,aab,1),(aab,hab,0)]:
        r={'gid':gid,'slate_date':ed,'team':ab,'opp':opp,'home':home,'season':'2026-27'}
        r.update(T[ab]); trows.append(r)
    prows=[]
    for pid,vals in P.items():
        meta=Pmeta.get(pid,{})
        r={'gid':gid,'pid':pid,'slate_date':ed,'team':meta.get('team',''),'pos_code':meta.get('pos',''),'name':meta.get('name','')}
        r.update(vals); prows.append(r)
    return trows, prows

def run_full():
    fs=sorted(glob.glob(f'{ROOT}/research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json'))
    trows=[]; prows=[]
    for p in fs:
        try:
            r=parse_full(p)
            if r: trows+=r[0]; prows+=r[1]
        except Exception as e: pass
    td=pd.DataFrame(trows); pd_=pd.DataFrame(prows)
    for c in ['fo_won','fo_total','oz_fo_won','dz_fo_won','postfo_for','postfo_ag','postfo_win_for','postoz_for','postoz_counter_for','sog','sog_goal']:
        if c not in td.columns: td[c]=0.0
    for c in ['fo_taken','fo_won','oz_fo_taken','oz_fo_won','dz_fo_taken','postfo_sog10','postoz_sog10','sog_obs','goals_obs','assists_obs']:
        if c not in pd_.columns: pd_[c]=0.0
    print('FULL pbp games',td.gid.nunique(),'team rows',len(td),'player rows',len(pd_),'date',td.slate_date.min(),td.slate_date.max(),'secs',round(time.time()-T0,1))
    print('team postfo mean', td.postfo_for.mean(), 'postoz mean', td.postoz_for.mean(), 'fo mean', td.fo_total.mean(),'oz_fo_won mean', td.oz_fo_won.mean())
    print('player fo rows', (pd_.fo_taken>0).sum(), 'centers', pd_.pos_code.value_counts().to_dict())
    c=pd_[pd_.fo_taken>=5]
    print('top FO', c.sort_values('fo_taken',ascending=False)[['name','team','pos_code','fo_taken','fo_won','oz_fo_taken','oz_fo_won','postfo_sog10','sog_obs']].head(8).to_string())
    print('postfo shots total', pd_.postfo_sog10.sum() if 'postfo_sog10' in pd_ else 0, 'postoz', pd_.postoz_sog10.sum() if 'postoz_sog10' in pd_ else 0)
    return td,pd_

if __name__=='__main__':
    td_slim=run_slim()
    td_full, pd_full=run_full()
    td_slim.to_pickle(f'{ROOT}/research/freebuff_runs/fbq556_work/slim_team.pkl')
    td_full.to_pickle(f'{ROOT}/research/freebuff_runs/fbq556_work/full_team.pkl')
    pd_full.to_pickle(f'{ROOT}/research/freebuff_runs/fbq556_work/full_player.pkl')
    print('total secs',round(time.time()-T0,1))
