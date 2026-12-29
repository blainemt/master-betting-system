import pandas as pd, numpy as np, json, glob, os, re
ROOT="/workspace/master-betting"
def parse_clock(s):
    if s is None: return None
    s=str(s).strip()
    if not s: return None
    if ':' in s:
        p=s.split(':')
        if len(p)!=2: return None
        try: return int(p[0])*60+float(p[1])
        except: return None
    try: return float(s)
    except: return None
def period_len(p): return 720.0 if p<=4 else 300.0
def period_start(p): return 720.0*(p-1) if p<=4 else 2880.0+300.0*(p-5)

def stats_from_rich(d, box):
    # d filtered season gids
    out=[]
    # assign offense/team stats
    for gid, g in d.sort_values(['game_id','game_play_number']).groupby('game_id', sort=False):
        rec={'gid':str(gid),'pts':{},'reb':{},'ast':{},'tpm':{}}
        for r in g.itertuples(index=False):
            # points
            if bool(r.scoring_play) and pd.notna(r.score_value) and float(r.score_value)>0:
                pid = r.shooter_player_id if pd.notna(r.shooter_player_id) else r.athlete_id_1
                if pd.notna(pid):
                    pid=str(int(pid))
                    pts=int(r.score_value)
                    rec['pts'][pid]=rec['pts'].get(pid,0)+pts
                    if pts==3 and not bool(r.is_free_throw):
                        rec['tpm'][pid]=rec['tpm'].get(pid,0)+1
            if pd.notna(r.rebound_player_id):
                pid=str(int(r.rebound_player_id)); rec['reb'][pid]=rec['reb'].get(pid,0)+1
            if pd.notna(r.assist_player_id):
                pid=str(int(r.assist_player_id)); rec['ast'][pid]=rec['ast'].get(pid,0)+1
        out.append(rec)
    return out

def stats_from_slim(o):
    rec={'gid':str(o.get('id')),'pts':{},'reb':{},'ast':{},'tpm':{}}
    for pl in o.get('plays',[]):
        t=str(pl.get('t') or ''); x=str(pl.get('x') or ''); ath=pl.get('ath') or []
        tl=t.lower(); xl=x.lower()
        if 'makes' in xl and ('free throw' in tl or 'free throw' in xl):
            pid=str(ath[0]) if ath and ath[0] is not None else None
            if pid: rec['pts'][pid]=rec['pts'].get(pid,0)+1
        elif 'makes' in xl and any(k in tl for k in ['shot','layup','dunk','tip','jump','hook','fade','runner','bank','alley']):
            pid=str(ath[0]) if ath and ath[0] is not None else None
            if pid:
                pts=3 if 'three point' in xl else 2
                rec['pts'][pid]=rec['pts'].get(pid,0)+pts
                if pts==3: rec['tpm'][pid]=rec['tpm'].get(pid,0)+1
        if 'rebound' in tl and 'rebound' in xl and 'team rebound' not in xl:
            pid=str(ath[0]) if ath and ath[0] is not None else None
            if pid: rec['reb'][pid]=rec['reb'].get(pid,0)+1
        if '(assists)' in xl or ' assists)' in xl or 'assists)' in xl:
            if 'makes' in xl and len(ath)>=2 and ath[1] is not None:
                pid=str(ath[1]); rec['ast'][pid]=rec['ast'].get(pid,0)+1
    return rec

def stats_from_raw(o):
    rec={'gid':str((o.get('header') or {}).get('id')),'pts':{},'reb':{},'ast':{},'tpm':{}}
    for pl in o.get('plays',[]):
        typ=str((pl.get('type') or {}).get('text') or '')
        x=str(pl.get('text') or ''); tl=typ.lower(); xl=x.lower()
        parts=pl.get('participants') or []
        def pid(i):
            if len(parts)>i and isinstance(parts[i],dict):
                return str((parts[i].get('athlete') or {}).get('id')) if (parts[i].get('athlete') or {}).get('id') is not None else None
            return None
        if bool(pl.get('scoringPlay')) and pl.get('scoreValue'):
            p0=pid(0)
            if p0:
                pts=int(pl['scoreValue'])
                if 'free throw' not in tl and 'free throw' not in xl:
                    rec['pts'][p0]=rec['pts'].get(p0,0)+pts
                    if pts==3: rec['tpm'][p0]=rec['tpm'].get(p0,0)+1
                else:
                    rec['pts'][p0]=rec['pts'].get(p0,0)+pts
        if 'rebound' in tl and 'rebound' in xl and 'team rebound' not in xl:
            p0=pid(0)
            if p0: rec['reb'][p0]=rec['reb'].get(p0,0)+1
        if 'assists)' in xl and len(parts)>=2:
            p1=pid(1)
            if p1 and bool(pl.get('scoringPlay')): rec['ast'][p1]=rec['ast'].get(p1,0)+1
    return rec

if __name__=="__main__":
    import sys
    b=pd.read_pickle("research/freebuff_runs/fbq491_work/box_all.pkl")
    b['gid']=b.gid.astype(str); b['pid']=b.pid.astype(str)
    bmap=b.set_index(['gid','pid'])[['pts','reb','ast','tpm']].to_dict('index')
    f=pd.read_parquet("research/freebuff_runs/fs_nba_base.parquet", columns=['gid','season','pid'])
    # test rich 2023-24 all games
    d=pd.read_parquet("research/matchup_features/cos095b_impact/cache/play_by_play_2024.parquet")
    g23=set(f[f.season=='2023-24'].gid.astype(str))
    d=d[d.game_id.astype(str).isin(g23)]
    recs=stats_from_rich(d,box=None)
    ok={k:[0,0] for k in ['pts','reb','ast','tpm']}
    for rec in recs[:100]:
        gid=rec['gid']
        for pid in set(list(rec['pts'])+list(rec['reb'])+list(rec['ast'])):
            key=(gid,pid)
            if key in bmap:
                for k in ok:
                    ok[k][1]+=1
                    if rec[k].get(pid,0)==bmap[key][k]: ok[k][0]+=1
    print("rich 2023-24 first100 games match", {k: round(v[0]/max(v[1],1),3) for k,v in ok.items()})
    # full all games sample? do all games quickly maybe
    recs=stats_from_rich(d,box=None)
    ok={k:[0,0] for k in ['pts','reb','ast','tpm']}
    for rec in recs:
        gid=rec['gid']
        for pid in set(list(rec['pts'])+list(rec['reb'])+list(rec['ast'])):
            key=(gid,pid)
            if key in bmap:
                for k in ok:
                    ok[k][1]+=1
                    if rec[k].get(pid,0)==bmap[key][k]: ok[k][0]+=1
    print("rich 2023-24 all match", {k: round(v[0]/max(v[1],1),3) for k,v in ok.items()})
    # slim one game vs box
    for fn in ["data/nba_factors/summary_slim/401809234.json"]:
        o=json.load(open(fn)); rec=stats_from_slim(o)
        diffs=0; n=0
        for pid in set(list(rec['pts'])+list(rec['reb'])+list(rec['ast'])):
            key=(rec['gid'],pid)
            if key in bmap:
                n+=1
                diff=[(k,rec[k].get(pid,0),bmap[key][k]) for k in ['pts','reb','ast','tpm'] if rec[k].get(pid,0)!=bmap[key][k]]
                if diff:
                    diffs+=1
                    if diffs<5: print("slim mismatch",key,diff)
        print("slim", fn, n, "players, mismatches", diffs)
    # raw one game vs box
    o=json.load(open("data/raw/nba_v2/summary/401910089.json")); rec=stats_from_raw(o)
    # get box stats from summary
    bs={}
    for t in o['boxscore']['players']:
        names=t['statistics'][0].get('names') or []
        for a in t['statistics'][0]['athletes']:
            stats=a.get('stats') or []
            ddict=dict(zip(names,stats))
            pid=str(a['athlete']['id'])
            def num(x):
                try: return int(str(x).split('-')[0]) if '/' not in str(x) else 0
                except: return 0
            bs[pid]=(int(float(ddict.get('PTS',0) or 0)) if str(ddict.get('PTS','0')).isdigit() else 0,
                     int(float(ddict.get('REB',0) or 0)) if str(ddict.get('REB','0')).isdigit() else 0,
                     int(float(ddict.get('AST',0) or 0)) if str(ddict.get('AST','0')).isdigit() else 0,
                     int(str(ddict.get('3PT','0-0')).split('-')[0]) if ddict.get('3PT') else 0)
    diffs=0; n=0
    for pid in set(list(rec['pts'])+list(rec['reb'])+list(rec['ast'])):
        if pid in bs:
            n+=1
            got=(rec['pts'].get(pid,0),rec['reb'].get(pid,0),rec['ast'].get(pid,0),rec['tpm'].get(pid,0))
            if got!=bs[pid]:
                diffs+=1
                if diffs<8: print("raw mismatch",pid,got,bs[pid])
    print("raw", n, "players mismatches", diffs)
