#!/usr/bin/env python3
"""CoS-095B: strictly causal NBA player-impact priors, 2023-24 through 2026-12-26 pre-tip.
Offline research only. Run with nice -n 15 and two-thread limits.
"""
import os, sys, gc, json, glob, math, re, time, argparse, subprocess, unicodedata
from collections import defaultdict, deque, Counter
from datetime import datetime
from zoneinfo import ZoneInfo
import urllib.request
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

pa.set_cpu_count(2)
pa.set_io_thread_count(2)
BASE = "/workspace/master-betting"
OUT = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(OUT, "cache")
ET = ZoneInfo("America/New_York")
TARGET = "2026-12-26"
TEAM_FIX = {"UTA":"UTAH","UTH":"UTAH","NOP":"NO","NOH":"NO","NYK":"NY","GSW":"GS",
            "BRK":"BKN","PHO":"PHX","SAS":"SA","WAS":"WSH","CHO":"CHA"}
def nt(x):
    s=str(x or "").strip().upper()
    return TEAM_FIX.get(s,s)

def norm_name(s):
    s=unicodedata.normalize("NFKD",str(s or "")).encode("ascii","ignore").decode().lower()
    s=re.sub(r"[^a-z0-9 ]+"," ",s)
    s=re.sub(r"\b(jr|sr|ii|iii|iv|v)\b","",s)
    return re.sub(r"\s+"," ",s).strip()

def num(x, default=0.0):
    try:
        v=float(x)
        return v if math.isfinite(v) else default
    except (TypeError,ValueError):
        return default

def et_date(s):
    return datetime.fromisoformat(str(s).replace("Z","+00:00")).astimezone(ET).strftime("%Y-%m-%d")

def split(x):
    try:
        a,b=str(x).split("-")
        return float(a),float(b)
    except Exception:
        return 0.0,0.0

def fetch(url, path):
    if os.path.exists(path): return
    req=urllib.request.Request(url,headers={"User-Agent":"nba-prop-research/2.0"})
    os.makedirs(os.path.dirname(path),exist_ok=True)
    with urllib.request.urlopen(req,timeout=60) as r, open(path+".part","wb") as f:
        while True:
            b=r.read(1024*1024)
            if not b: break
            f.write(b)
    os.replace(path+".part",path)
    time.sleep(1.2)

BOX=["min","pts","reb","ast","oreb","dreb","blk","stl","tov","pf","fgm","fga","tpm","tpa","ftm","fta","pm"]
TS=["sec","pts","fga","fgm","tpa","tpm","fta","ftm","oreb","dreb","tov","rima","rimm"]
TI={k:i for i,k in enumerate(TS)}
PS=["on_sec","pf","pa","rima_f","rimm_f","rima_a","rimm_a","tpa_f","tpm_f","tpa_a","tpm_a"]

def summary_files():
    files={}
    pats=[f"{BASE}/data/raw/nba_v2/summary/*.json",
          f"{BASE}/research/nba_specialist/blowout_mixture/cache/summary/*.json",
          f"{BASE}/research/matchup_features/physicality/cache_espn_2026_27/summary_*.json",
          f"{CACHE}/summary_*.json"]
    for pat in pats:
        for fp in sorted(glob.glob(pat)):
            gid=os.path.basename(fp).replace("summary_","").replace(".json","")
            files.setdefault(gid,fp)
    return files

def parse_odds(items):
    spreads=[]; totals=[]; hp=[]
    def implied(v):
        if isinstance(v,dict):
            v=v.get("moneyLine",v.get("value"))
        v=num(v,np.nan)
        if not np.isfinite(v) or v==0: return np.nan
        return -v/(-v+100) if v<0 else 100/(v+100)
    for o in items or []:
        prov=o.get("provider") or {}
        if "live" in str(prov.get("name",prov.get("displayName",""))).lower(): continue
        sp=num(o.get("spread"),np.nan)
        # Derive home spread from the displayed favorite when possible.
        det=str(o.get("details") or "")
        if np.isfinite(sp): spreads.append(sp)
        to=num(o.get("overUnder"),np.nan)
        if np.isfinite(to) and to>150: totals.append(to)
        h=implied((o.get("homeTeamOdds") or {}).get("moneyLine"))
        a=implied((o.get("awayTeamOdds") or {}).get("moneyLine"))
        if np.isfinite(h) and np.isfinite(a): hp.append(h/(h+a))
    return (float(np.median(spreads)) if spreads else np.nan,
            float(np.median(totals)) if totals else np.nan,
            float(np.median(hp)) if hp else np.nan)

def prepare_boxes():
    """Extract compact box scores and game metadata."""
    os.makedirs(CACHE,exist_ok=True)
    hp=os.path.join(CACHE,"hist_players.parquet")
    if os.path.exists(hp):
        hist=pd.read_parquet(hp)
    else:
        raw=pd.read_pickle(f"{BASE}/data/nba_factors/player_features.pkl")
        hist=raw.loc[raw.season.isin([2023,2024,2025]),
                     ["gid","pid","team","opp","date","season","posg","starter"]+BOX].copy()
        del raw; gc.collect()
        hist["gid"]=hist.gid.astype(str); hist["pid"]=hist.pid.astype(str)
        hist.to_parquet(hp,index=False)
    hist=hist[["gid","pid","team","opp","date","season","posg","starter"]+BOX].copy()
    hist["date"]=pd.to_datetime(hist.date).dt.strftime("%Y-%m-%d")
    hist["player_name"]=""
    hist["is_pretip"]=0

    tg=pd.read_pickle(f"{BASE}/data/nba_factors/team_games.pkl")
    tg=tg[tg.season.isin([2023,2024,2025])][["gid","team","opp","date","season","home","pts","opp_pts"]].copy()
    tg["gid"]=tg.gid.astype(str)
    games={}
    for r in tg.itertuples(index=False):
        if int(r.home)==1:
            games[r.gid]=dict(gid=r.gid,date=pd.Timestamp(r.date).strftime("%Y-%m-%d"),season=int(r.season),
                              home=nt(r.team),away=nt(r.opp),hs=num(r.pts),aws=num(r.opp_pts),
                              spread_home=np.nan,total=np.nan,p_home=np.nan,is_pretip=0)
    # Neutral-site games may have no home flag; recover from ESPN home field below.
    missing=set(tg.gid)-set(games)
    del tg; gc.collect()

    with open(f"{BASE}/research/matchup_features/phase5_player_perf/cache/espn.jsonl") as f:
        for line in f:
            r=json.loads(line); gid=str(r["gid"])
            od=[o for o in r.get("odds",[]) if o.get("prov") and "live" not in o["prov"].lower()
                and str(o.get("pid","0")).isdigit() and int(o["pid"])<1000]
            items=[{"spread":o.get("spread"),"overUnder":o.get("total"),
                    "homeTeamOdds":{"moneyLine":o.get("hml")},"awayTeamOdds":{"moneyLine":o.get("aml")}} for o in od]
            sp,to,ph=parse_odds(items)
            if gid in missing:
                h=hist[hist.gid==gid]
                if len(h):
                    home=nt(r.get("home"))
                    teams=list(dict.fromkeys(nt(t) for t in h.team))
                    if home not in teams: home=teams[0]
                    away=[t for t in teams if t!=home][0]
                    hs=float(h.loc[h.team.map(nt)==home,"pts"].sum())
                    aws=float(h.loc[h.team.map(nt)==away,"pts"].sum())
                    games[gid]=dict(gid=gid,date=h.date.iloc[0],season=int(h.season.iloc[0]),home=home,away=away,
                                    hs=hs,aws=aws,spread_home=np.nan,total=np.nan,p_home=np.nan,is_pretip=0)
            if gid in games:
                games[gid].update(spread_home=sp,total=to,p_home=ph)

    files=summary_files()
    # Ensure every completed current-season scoreboard game is present.
    expected={}
    for fp in sorted(glob.glob(f"{BASE}/data/raw/nba_v2/scoreboard/2026-*.json")):
        ds=os.path.basename(fp)[:10]
        if ds<"2026-10-20" or ds>=TARGET: continue
        with open(fp) as f: sb=json.load(f)
        for e in sb.get("events",[]):
            expected[str(e["id"])]=ds
    for gid,ds in sorted(expected.items()):
        if gid not in files:
            fp=os.path.join(CACHE,f"summary_{gid}.json")
            fetch(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={gid}",fp)
            files[gid]=fp

    cur=[]
    for gid,fp in sorted(files.items()):
        with open(fp) as f: d=json.load(f)
        comps=(d.get("header") or {}).get("competitions") or []
        if not comps: continue
        c=comps[0]
        ds=et_date(c.get("date") or d.get("date"))
        if ds<"2026-10-20" or ds>=TARGET: continue
        if not ((c.get("status") or {}).get("type") or {}).get("completed",False): continue
        sides={x.get("homeAway"):x for x in c.get("competitors",[])}
        if "home" not in sides or "away" not in sides: continue
        home=nt(sides["home"]["team"]["abbreviation"]); away=nt(sides["away"]["team"]["abbreviation"])
        sp,to,ph=parse_odds(d.get("pickcenter") or d.get("odds") or [])
        games[gid]=dict(gid=gid,date=ds,season=2026,home=home,away=away,
                        hs=num(sides["home"].get("score")),aws=num(sides["away"].get("score")),
                        spread_home=sp,total=to,p_home=ph,is_pretip=0)
        for te in (d.get("boxscore") or {}).get("players",[]):
            ab=nt((te.get("team") or {}).get("abbreviation"))
            if ab not in (home,away): continue
            for st in te.get("statistics",[])[:1]:
                names=st.get("names") or []
                idx={n:i for i,n in enumerate(names)}
                for a in st.get("athletes",[]):
                    ath=a.get("athlete") or {}; vals=a.get("stats") or []
                    def gv(k):
                        i=idx.get(k)
                        return vals[i] if i is not None and i<len(vals) else None
                    mn=num(gv("MIN"))
                    if a.get("didNotPlay") or mn<=0 or not ath.get("id"): continue
                    fgm,fga=split(gv("FG")); tpm,tpa=split(gv("3PT")); ftm,fta=split(gv("FT"))
                    pos=(ath.get("position") or {}).get("abbreviation") or "F"
                    row=dict(gid=gid,pid=str(ath["id"]),team=ab,opp=away if ab==home else home,date=ds,season=2026,
                             posg=pos[0] if pos[0] in "GFC" else "F",starter=int(bool(a.get("starter"))),
                             min=mn,pts=num(gv("PTS")),reb=num(gv("REB")),ast=num(gv("AST")),
                             oreb=num(gv("OREB")),dreb=num(gv("DREB")),blk=num(gv("BLK")),stl=num(gv("STL")),
                             tov=num(gv("TO")),pf=num(gv("PF")),fgm=fgm,fga=fga,tpm=tpm,tpa=tpa,ftm=ftm,fta=fta,
                             pm=num(gv("+/-")),player_name=str(ath.get("displayName") or ""),is_pretip=0)
                    cur.append(row)
        del d
    gc.collect()

    pf=pd.concat([hist,pd.DataFrame(cur)],ignore_index=True)
    del hist,cur
    pf["team"]=pf.team.map(nt); pf["opp"]=pf.opp.map(nt)
    pf=pf[pf.gid.isin(games)].drop_duplicates(["gid","pid"],keep="last")
    for c in BOX: pf[c]=pd.to_numeric(pf[c],errors="coerce").fillna(0).astype(float)
    pf["starter"]=pd.to_numeric(pf.starter,errors="coerce").fillna(0).astype(int)

    # Pre-tip slate: roster inferred only from players' latest prior appearances.
    with open(f"{BASE}/data/raw/nba_v2/scoreboard/{TARGET}.json") as f: sb=json.load(f)
    latest=pf[pf.season==2026].sort_values(["date","gid"]).drop_duplicates("pid",keep="last")
    pre=[]
    for e in sb.get("events",[]):
        gid=str(e["id"]); c=e["competitions"][0]
        sides={x["homeAway"]:x for x in c["competitors"]}
        home=nt(sides["home"]["team"]["abbreviation"]); away=nt(sides["away"]["team"]["abbreviation"])
        sp,to,ph=parse_odds(c.get("odds") or [])
        games[gid]=dict(gid=gid,date=TARGET,season=2026,home=home,away=away,hs=0.,aws=0.,
                        spread_home=sp,total=to,p_home=ph,is_pretip=1)
        for ab,op in ((home,away),(away,home)):
            for r in latest[latest.team==ab].to_dict("records"):
                r.update(gid=gid,date=TARGET,season=2026,team=ab,opp=op,starter=0,is_pretip=1)
                for k in BOX: r[k]=0.0
                pre.append(r)
    pf=pd.concat([pf,pd.DataFrame(pre)],ignore_index=True)

    # Stable identifiers/names for downstream joins; names are metadata only.
    phys=pd.read_parquet(f"{BASE}/research/matchup_features/physicality/nba_physicality.parquet",
                         columns=["pid","player_name"])
    names=dict(zip(phys.pid.astype(str),phys.player_name.astype(str)))
    del phys
    known=pf.loc[pf.player_name!="",["pid","player_name"]].drop_duplicates("pid",keep="last")
    names.update(dict(zip(known.pid,known.player_name)))
    pf["player_name"]=[names.get(p,"") for p in pf.pid]
    pf=pf.sort_values(["date","gid","team","pid"]).reset_index(drop=True)
    gd=pd.DataFrame(games.values()).sort_values(["date","gid"]).reset_index(drop=True)
    pf.to_parquet(os.path.join(CACHE,"players.parquet"),index=False)
    gd.to_parquet(os.path.join(CACHE,"games.parquet"),index=False)
    gc.collect()
    return pf,gd

FT_RE=re.compile(r"(\d+)-foot")
def pstart(p): return (p-1)*720.0 if p<=4 else 2880.0+(p-5)*300.0
def plen(p): return 720.0 if p<=4 else 300.0

def clock(s):
    try:
        a=str(s).split(":")
        return float(a[0])*60+float(a[1]) if len(a)>1 else float(a[0])
    except Exception:
        return 0.0

def is_garbage(period,t,margin):
    if period<4: return False
    m=abs(margin)
    return m>=20 or (pstart(period)+plen(period)-t<=300 and m>=15)

def zone(typ,txt,pa_,x,y):
    t=typ.lower(); s=txt.lower()
    if "free throw" in t or pa_==1: return None
    if pa_==3 or "three point" in s or "3-pt" in s or "3pt" in s: return "3"
    if any(w in t for w in ("dunk","layup","tip","alley oop","finger roll","putback")): return "rim"
    m=FT_RE.search(s)
    d=float(m.group(1)) if m else None
    if d is None and x is not None and y is not None:
        try:
            x=float(x); y=float(y)
            if -5<=x<=55 and -5<=y<=60: d=math.hypot(x-25,y)
        except (TypeError,ValueError): pass
    if d is not None and d<=4: return "rim"
    return "2"

def reconstruct(players, teams, tidmap, plays):
    """players: pid -> (team, starter). teams: [home, away]. Returns compact game aggregates."""
    side={teams[0]:0,teams[1]:1}
    pside={p:side[t] for p,(t,st) in players.items() if t in side}
    on=[{p for p,(t,st) in players.items() if t==teams[k] and st} for k in (0,1)]
    valid=all(len(s)==5 for s in on)
    team=np.zeros((2,len(TS)),dtype=np.float64)
    pp={p:np.zeros(len(PS),dtype=np.float64) for p in pside}
    all_sec=defaultdict(float)
    garbage_sec=0.0
    score=[0.0,0.0]
    curp=1; curt=0.0

    def advance(period,end):
        nonlocal curt,garbage_sec
        start=curt
        if end<=start: return
        cuts=[start,end]
        boundary=pstart(period)+plen(period)-300
        if period>=4 and start<boundary<end: cuts=[start,boundary,end]
        for a,b in zip(cuts[:-1],cuts[1:]):
            dt=b-a
            for k in (0,1):
                for p in on[k]: all_sec[p]+=dt
            if is_garbage(period,(a+b)/2,score[0]-score[1]):
                garbage_sec+=dt
            else:
                team[0,0]+=dt; team[1,0]+=dt
                for k in (0,1):
                    for p in on[k]:
                        if p in pp: pp[p][0]+=dt
        curt=end

    def add(k,j,v):
        team[k,j]+=v
        # Map team statistic to player on-court vector.
        mp={1:(1,2),11:(3,5),12:(4,6),4:(7,9),5:(8,10)}
        if j in mp:
            fi,ai=mp[j]
            for p in on[k]:
                if p in pp: pp[p][fi]+=v
            for p in on[1-k]:
                if p in pp: pp[p][ai]+=v

    seen_sub=set()
    for pl in plays:
        period,cl,typ,txt,h,a,tid,ath,shooting,made,pat,x,y=pl
        if not period: continue
        period=int(period)
        while curp<period:
            advance(curp,pstart(curp)+plen(curp))
            curp+=1; curt=pstart(curp)
        if period<curp: continue
        t=pstart(period)+plen(period)-clock(cl)
        t=max(curt,min(t,pstart(period)+plen(period)))
        advance(period,t)
        typ=str(typ or "").replace("\n"," ")
        txt=str(txt or "")
        tl=typ.lower(); xl=txt.lower()
        ath=[str(z) for z in ath if z is not None and str(z)!=""]
        k=tidmap.get(str(tid)) if tid is not None else None
        if k is None and ath and ath[0] in pside: k=pside[ath[0]]

        if typ=="Substitution":
            if len(ath)<2 or k is None:
                valid=False
            else:
                pin,pout=ath[0],ath[1]
                key=(period,cl,pin,pout)
                if key in seen_sub: continue
                seen_sub.add(key)
                if pout not in on[k] or pin in on[k] or pside.get(pin)!=k:
                    valid=False
                on[k].discard(pout)
                on[k].add(pin)
                if len(on[k])!=5: valid=False
            continue

        nh=num(h,score[0]); na=num(a,score[1])
        delta=[nh-score[0],na-score[1]]
        garb=is_garbage(period,t,score[0]-score[1])
        score=[nh,na]
        if garb: continue
        for j in (0,1):
            if delta[j]!=0: add(j,TI["pts"],delta[j])
        if k is None: continue

        ft="free throw" in tl
        is_fg=False
        if not ft:
            if shooting is not None:
                is_fg=bool(shooting)
            else:
                is_fg=(" makes " in xl or " misses " in xl) and "free throw" not in xl
        if ft:
            add(k,TI["fta"],1)
            if made if made is not None else (" makes " in xl):
                add(k,TI["ftm"],1)
        elif is_fg:
            z=zone(typ,txt,pat,x,y)
            mk=bool(made) if made is not None else (" makes " in xl)
            add(k,TI["fga"],1)
            if mk: add(k,TI["fgm"],1)
            if z=="3":
                add(k,TI["tpa"],1)
                if mk: add(k,TI["tpm"],1)
            elif z=="rim":
                add(k,TI["rima"],1)
                if mk: add(k,TI["rimm"],1)
        elif "offensive rebound" in tl:
            add(k,TI["oreb"],1)
        elif "defensive rebound" in tl:
            add(k,TI["dreb"],1)
        elif "turnover" in tl or "lost ball" in tl or "bad pass" in tl:
            add(k,TI["tov"],1)
    advance(curp,pstart(curp)+plen(curp))

    # Reject unreliable lineups using within-game box minutes; this affects only later dates.
    if valid:
        bad=0; n=0
        for p in pside:
            pass
    return team,pp,valid,garbage_sec,all_sec,score

def full_game(d):
    c=d["header"]["competitions"][0]
    sides={x["homeAway"]:x for x in c["competitors"]}
    teams=[nt(sides[s]["team"]["abbreviation"]) for s in ("home","away")]
    tidmap={str(sides[s]["team"]["id"]):i for i,s in enumerate(("home","away"))}
    players={}
    for te in d.get("boxscore",{}).get("players",[]):
        ab=nt(te["team"]["abbreviation"])
        for st in te.get("statistics",[])[:1]:
            for a in st.get("athletes",[]):
                pid=str((a.get("athlete") or {}).get("id") or "")
                if pid: players[pid]=(ab,bool(a.get("starter")))
    plays=[]
    for p in d.get("plays") or []:
        co=p.get("coordinate") or {}
        plays.append(((p.get("period") or {}).get("number"),(p.get("clock") or {}).get("displayValue"),
                      (p.get("type") or {}).get("text"),p.get("text"),p.get("homeScore"),p.get("awayScore"),
                      (p.get("team") or {}).get("id"),
                      [str((q.get("athlete") or {}).get("id")) for q in (p.get("participants") or []) if (q.get("athlete") or {}).get("id")],
                      bool(p.get("shootingPlay")),bool(p.get("scoringPlay")),p.get("pointsAttempted"),co.get("x"),co.get("y")))
    return teams,tidmap,players,plays

def extract_pbp(pf,gd,force=False):
    pp_path=os.path.join(CACHE,"pbp_players.parquet")
    tp_path=os.path.join(CACHE,"pbp_teams.parquet")
    if not force and os.path.exists(pp_path) and os.path.exists(tp_path):
        return pd.read_parquet(pp_path),pd.read_parquet(tp_path)

    gmeta={r["gid"]:r for r in gd.to_dict("records") if not r["is_pretip"]}
    box={}
    for r in pf.loc[pf.is_pretip==0,["gid","pid","team","starter","min"]].itertuples(index=False):
        box.setdefault(r.gid,{})[r.pid]=(r.team,bool(r.starter),float(r.min))

    prows=[]; trows=[]; done=set()
    audit=defaultdict(Counter)

    def process(gid,teams,tidmap,players,plays,source):
        if gid in done or gid not in gmeta or not plays: return
        g=gmeta[gid]
        if teams!=[g["home"],g["away"]]:
            # Keep the same orientation as game metadata.
            if teams==[g["away"],g["home"]]:
                teams=teams[::-1]
                tidmap={k:1-v for k,v in tidmap.items()}
                plays=[(p[0],p[1],p[2],p[3],p[5],p[4],*p[6:]) for p in plays]
            else:
                audit[str(g["season"])]["team_mismatch"]+=1
                return
        b=box.get(gid,{})
        for p,(tm,st,mn) in b.items():
            if p not in players: players[p]=(tm,st)
        team,pp,valid,gs,allsec,score=reconstruct(players,teams,tidmap,plays)
        within=sum(abs(allsec.get(p,0)/60-v[2])<=1.5 for p,v in b.items())
        frac=within/max(len(b),1)
        if frac<0.90: valid=False
        done.add(gid)
        a=audit[str(g["season"])]
        a["games"]+=1; a[source]+=1; a["valid_lineups"]+=int(valid)
        a["player_games"]+=len(b); a["minutes_within_1_5"]+=int(within)
        a["garbage_seconds"]+=int(gs)
        a["final_score_match"]+=int(score==[g["hs"],g["aws"]])
        for k in (0,1):
            row={"gid":gid,"team":teams[k],"pbp_valid":int(valid),"garbage_sec":float(gs)}
            row.update({c:float(team[k,j]) for j,c in enumerate(TS)})
            trows.append(row)
        if valid:
            for p in b:
                v=pp.get(p)
                if v is not None:
                    row={"gid":gid,"pid":p}
                    row.update({c:float(v[j]) for j,c in enumerate(PS)})
                    prows.append(row)

    files=summary_files()
    for gid,fp in sorted(files.items()):
        if gid not in gmeta or gmeta[gid]["season"]!=2026: continue
        with open(fp) as f: d=json.load(f)
        teams,tidmap,players,plays=full_game(d)
        process(gid,teams,tidmap,players,plays,"full_espn")
        del d,plays
    gc.collect()

    for fp in sorted(glob.glob(f"{BASE}/data/nba_factors/summary_slim/*.json")):
        gid=os.path.basename(fp)[:-5]
        if gid in done or gid not in gmeta: continue
        with open(fp) as f: d=json.load(f)
        cs={c["homeAway"]:c for c in d.get("competitors",[])}
        if "home" not in cs or "away" not in cs: continue
        teams=[nt(cs[s].get("abbr")) for s in ("home","away")]
        tidmap={str(cs[s]["id"]):i for i,s in enumerate(("home","away"))}
        players={p:(v[0],v[1]) for p,v in box.get(gid,{}).items()}
        plays=[(p.get("p"),p.get("c"),p.get("t"),p.get("x"),p.get("h"),p.get("a"),p.get("tm"),
                p.get("ath") or [],None,None,None,None,None) for p in d.get("plays",[])]
        process(gid,teams,tidmap,players,plays,"slim_espn")
        del d,plays
    gc.collect()

    cols=["game_id","game_play_number","period_number","clock_display_value","type_text","text",
          "home_score","away_score","team_id","athlete_id_1","athlete_id_2","shooting_play","scoring_play",
          "points_attempted","coordinate_x_raw","coordinate_y_raw","home_team_id","away_team_id",
          "home_team_abbrev","away_team_abbrev"]

    def sid(v):
        if v is None: return None
        return str(int(v))

    for year in (2024,2025):
        fp=os.path.join(CACHE,f"play_by_play_{year}.parquet")
        fetch(f"https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_nba_pbp/play_by_play_{year}.parquet",fp)
        f=pq.ParquetFile(fp)
        # The public archive is not necessarily ordered by game; store only compact needed columns
        # grouped through a disk-backed approach: read game ids first, then process by row group if grouped.
        ids=f.read(columns=["game_id"]).column(0).to_numpy()
        # Determine whether each game occurs in one contiguous block.
        changes=np.flatnonzero(ids[1:]!=ids[:-1])+1
        starts=np.r_[0,changes]
        blocks=ids[starts]
        contiguous=len(blocks)==len(np.unique(blocks))
        del ids
        if not contiguous:
            # Group game ids by sorting; use filters per chunk to bound memory.
            order=sorted(set(int(x) for x in blocks))
        else:
            order=None

        def bulk_process(gid,rows):
            if not rows: return
            rows.sort(key=lambda r:r[0] if r[0] is not None else 0)
            r0=rows[0][1]
            teams=[nt(r0[0]),nt(r0[1])]
            tidmap={r0[2]:0,r0[3]:1}
            players={p:(v[0],v[1]) for p,v in box.get(gid,{}).items()}
            process(gid,teams,tidmap,players,[r[2] for r in rows],"sportsdataverse_espn")

        def consume(batches):
            current=None; rows=[]
            for batch in batches:
                dd=batch.to_pydict()
                n=batch.num_rows
                for i in range(n):
                    gid=str(dd["game_id"][i])
                    if gid not in gmeta or gid in done: continue
                    if gid!=current:
                        if current is not None: bulk_process(current,rows)
                        current=gid; rows=[]
                    ath=[sid(dd[c][i]) for c in ("athlete_id_1","athlete_id_2") if dd[c][i] is not None]
                    pl=(dd["period_number"][i],dd["clock_display_value"][i],dd["type_text"][i],dd["text"][i],
                        dd["home_score"][i],dd["away_score"][i],sid(dd["team_id"][i]),ath,
                        dd["shooting_play"][i],dd["scoring_play"][i],dd["points_attempted"][i],
                        dd["coordinate_x_raw"][i],dd["coordinate_y_raw"][i])
                    meta=(dd["home_team_abbrev"][i],dd["away_team_abbrev"][i],sid(dd["home_team_id"][i]),sid(dd["away_team_id"][i]))
                    rows.append((dd["game_play_number"][i],meta,pl))
            if current is not None: bulk_process(current,rows)

        if contiguous:
            consume(f.iter_batches(batch_size=5000,columns=cols,use_threads=False))
        else:
            # Read one row group at a time and accumulate? Could be large.
            # Use pandas categorical storage grouped by game across the whole file is too heavy.
            # Instead, scan and write compact per-game temporary files.
            import pickle
            tmp=os.path.join(CACHE,f"tmp_{year}")
            os.makedirs(tmp,exist_ok=True)
            # Append serialized chunks per game.
            for batch in f.iter_batches(batch_size=5000,columns=cols,use_threads=False):
                df=batch.to_pandas()
                for gid,sub in df.groupby("game_id",sort=False):
                    gs=str(int(gid))
                    if gs not in gmeta or gs in done: continue
                    with open(os.path.join(tmp,gs+".pkl"),"ab") as out:
                        pickle.dump(sub.to_dict("list"),out,protocol=4)
                del df
            for name in sorted(os.listdir(tmp)):
                path=os.path.join(tmp,name); parts=[]
                with open(path,"rb") as inp:
                    while True:
                        try: parts.append(pd.DataFrame(pickle.load(inp)))
                        except EOFError: break
                df=pd.concat(parts,ignore_index=True)
                df=df.astype(object).where(pd.notna(df),None)
                consume([pa.RecordBatch.from_pandas(df,preserve_index=False)])
                os.remove(path)
            os.rmdir(tmp)
        del f; gc.collect()
        print("PBP extracted",year,"games so far",len(done),flush=True)

    P=pd.DataFrame(prows); T=pd.DataFrame(trows)
    for c in PS:
        if c in P: P[c]=P[c].astype("float32")
    P.to_parquet(pp_path,index=False); T.to_parquet(tp_path,index=False)
    for season,g in gd[gd.is_pretip==0].groupby("season"):
        audit[str(int(season))]["expected_games"]=int(len(g))
        audit[str(int(season))]["missing_pbp"]=int((~g.gid.isin(done)).sum())
    with open(os.path.join(OUT,"pbp_audit.json"),"w") as f:
        json.dump({k:dict(v) for k,v in sorted(audit.items())},f,indent=2)
    return P,T

# Fixed domain priors; no statistic below is fitted on future games.
PRIOR_O=-1.0
PRIOR_D=-0.5

def box_components(r):
    """Additive offensive and defensive box value, approximately points above replacement-adjusted average."""
    o=(0.70*r["pts"] - 0.72*r["fga"] - 0.28*r["fta"] + 0.55*r["ast"]
       + 0.40*r["oreb"] - 0.80*r["tov"] + 0.10*r["tpm"])
    d=0.85*r["stl"] + 0.75*r["blk"] + 0.20*r["dreb"] - 0.22*r["pf"]
    return o,d

# Center per-48-minute contributions around typical NBA production.
CENTER_O=4.0
CENTER_D=2.5

def rates(v):
    # v = [minutes, offensive contribution, defensive contribution]
    den=v[0]+120.0
    o=(48.0*(v[1]-CENTER_O*v[0]/48.0)+120.0*PRIOR_O)/den
    d=(48.0*(v[2]-CENTER_D*v[0]/48.0)+120.0*PRIOR_D)/den
    return o,d

def new_player():
    return dict(long=np.zeros(3),season_v=np.zeros(3),season=None,season_prior=np.array([PRIOR_O,PRIOR_D]),
                recent=deque(maxlen=30),minutes=15.0,n=0,last_date="",team="",
                ng=np.zeros(11),team_ng=np.zeros(3),ng_games=0.0,ng_prod=np.zeros(2))

def player_view(s):
    if s is None:
        s=new_player()
    o,d=rates(s["long"])
    sv=s["season_v"]
    den=sv[0]+300.0
    so=(48.0*(sv[1]-CENTER_O*sv[0]/48.0)+300.0*s["season_prior"][0])/den
    sd=(48.0*(sv[2]-CENTER_D*sv[0]/48.0)+300.0*s["season_prior"][1])/den

    def window(n):
        v=np.zeros(3)
        for z in list(s["recent"])[-n:]: v+=z
        a,b=rates(v)
        return a+b
    trend=window(10)-window(30)

    ng=s["ng"]; tn=s["team_ng"]
    on=ng[0]; total=tn[0]
    off=max(total-on,0.0)
    # Approximate 100 possessions per 48 minutes = 2880 seconds.
    on_rate=(ng[1]-ng[2])*2880.0/(on+3600.0)
    off_rate=((tn[1]-tn[2])-(ng[1]-ng[2]))*2880.0/(off+3600.0)
    raw_onoff=on_rate-off_rate
    reliability=min(on,off)/(min(on,off)+18000.0)
    onoff=raw_onoff*reliability

    rim=(2.0*(ng[4]-0.64*ng[3])/(ng[3]+40.0)
         -2.0*(ng[6]-0.64*ng[5])/(ng[5]+40.0))
    three=(3.0*(ng[8]-0.36*ng[7])/(ng[7]+40.0)
           -3.0*(ng[10]-0.36*ng[9])/(ng[9]+40.0))
    prod=s["ng_prod"]
    ng_pts=(36.0*prod[1]+120.0*12.0)/(prod[0]+120.0)
    return dict(
        imp_nba_obpm_ewm=o,imp_nba_dbpm_ewm=d,imp_nba_bpm_ewm=o+d,
        imp_nba_bpm_season_shrunk=so+sd,imp_nba_bpm_trend=trend,
        imp_nba_min_ewm=s["minutes"],
        imp_nba_ng_net_rtg_prior=on_rate,imp_nba_ng_on_off_shrunk=onoff,
        imp_nba_ng_rim_diff_prior=rim,imp_nba_ng_3pt_diff_prior=three,
        imp_nba_ng_min_share_prior=(on/total if total>0 else 0.0),
        imp_nba_ng_pts36_prior=ng_pts,
        imp_nba_ng_games_prior=s["ng_games"],
    )

def composite(v):
    return 0.8*v["imp_nba_bpm_ewm"]+0.2*float(np.clip(v["imp_nba_ng_on_off_shrunk"],-15,15))

def team_four(own,opp):
    # own/opp are TS vectors.
    def one(a,b):
        fga=max(a[TI["fga"]],1.0)
        efg=(a[TI["fgm"]]+0.5*a[TI["tpm"]])/fga
        poss=max(a[TI["fga"]]+0.44*a[TI["fta"]]-a[TI["oreb"]]+a[TI["tov"]],1.0)
        tov=a[TI["tov"]]/poss
        orb=a[TI["oreb"]]/max(a[TI["oreb"]]+b[TI["dreb"]],1.0)
        ftr=a[TI["ftm"]]/fga
        return np.array([efg,tov,orb,ftr])
    a=one(own,opp); b=one(opp,own)
    sec=max(own[0],1.0)
    net=(own[TI["pts"]]-opp[TI["pts"]])*2880.0/sec
    rim=2*(own[TI["rimm"]]-0.64*own[TI["rima"]]-opp[TI["rimm"]]+0.64*opp[TI["rima"]])*2880.0/sec
    three=3*(own[TI["tpm"]]-0.36*own[TI["tpa"]]-opp[TI["tpm"]]+0.36*opp[TI["tpa"]])*2880.0/sec
    return np.array([net,a[0]-b[0],b[1]-a[1],a[2]-b[2],a[3]-b[3],rim,three])

TEAM_NG=["imp_nba_team_ng_net_rtg","imp_nba_team_ng_efg_diff","imp_nba_team_ng_tov_diff",
         "imp_nba_team_ng_orb_diff","imp_nba_team_ng_ft_diff","imp_nba_team_ng_rim_diff","imp_nba_team_ng_3pt_diff"]

def build_features(pf,gd,P,T):
    pf=pf.sort_values(["date","gid","team","pid"]).reset_index(drop=True)
    pmap={(r[0],r[1]):np.asarray(r[2:],dtype=float) for r in P[["gid","pid"]+PS].itertuples(index=False,name=None)}
    tmap={(r[0],r[1]):(np.asarray(r[2:2+len(TS)],dtype=float),int(r[-1]))
          for r in T[["gid","team"]+TS+["pbp_valid"]].itertuples(index=False,name=None)}

    players={}
    rosters=defaultdict(set)
    team_hist=defaultdict(lambda:deque(maxlen=10))
    team_ng=defaultdict(lambda:np.zeros(7))
    team_ng_w=defaultdict(float)
    vacated=defaultdict(float)
    vacated_opp=defaultdict(float)
    player_last_game={}
    out_rows=[]; team_rows=[]

    by_game={gid:g for gid,g in pf.groupby("gid",sort=False)}
    # Iterate dates; emit every game on a date before updating any state.
    for ds,day in gd.sort_values(["date","gid"]).groupby("date",sort=True):
        day_games=day.to_dict("records")
        # Season transition occurs before emitting the player's first game of a new season.
        for g in day_games:
            season=int(g["season"])
            for tm in (g["home"],g["away"]):
                for p in rosters[tm]:
                    s=players[p]
                    if s["season"]!=season:
                        prev=np.array(rates(s["long"]))
                        s["season_prior"]=0.75*prev+0.25*np.array([PRIOR_O,PRIOR_D])
                        s["long"]*=0.5
                        s["ng"]*=0.5
                        s["team_ng"]*=0.5
                        s["ng_prod"]*=0.5
                        s["season_v"]=np.zeros(3)
                        s["season"]=season

        cache_views={}
        def view(p):
            if p not in cache_views: cache_views[p]=player_view(players.get(p))
            return cache_views[p]

        def rotation(tm):
            recent=set()
            for played in team_hist[tm]: recent.update(played)
            cand=[p for p in rosters[tm] if p in recent and players[p]["team"]==tm]
            cand.sort(key=lambda p:(-players[p]["minutes"],p))
            return cand

        team_state={}
        for g in day_games:
            for tm in (g["home"],g["away"]):
                top=rotation(tm)[:8]
                if top:
                    w=np.array([max(view(p)["imp_nba_min_ewm"],1.0) for p in top])
                    vals=np.array([composite(view(p)) for p in top])
                    impact=float(np.dot(w,vals)/w.sum())
                    denom=float(np.sum(w*np.maximum(vals+3.0,0.1)))
                else:
                    impact=PRIOR_O+PRIOR_D; denom=1.0
                tw=team_ng_w[tm]
                ngv=team_ng[tm]/(tw+3.0)
                team_state[(g["gid"],tm)]=(impact,denom,ngv,top)

        for g in day_games:
            gid=g["gid"]
            for tm,op in ((g["home"],g["away"]),(g["away"],g["home"])):
                ti,den,tn,top=team_state[(gid,tm)]
                oi,_,on,_=team_state[(gid,op)]
                tr=dict(gid=gid,slate_date=ds,season=int(g["season"]),team=tm,opp=op,
                        is_home=int(tm==g["home"]),is_pretip=int(g["is_pretip"]),
                        imp_nba_team_top8_impact_prior=ti,imp_nba_opp_top8_impact_prior=oi,
                        imp_nba_net_impact_diff=ti-oi,
                        imp_nba_vacated_impact_prevg=float(vacated[tm]),
                        imp_nba_opp_vacated_impact_prevg=float(vacated[op]))
                for j,c in enumerate(TEAM_NG):
                    tr[c]=float(tn[j])
                    tr[c.replace("imp_nba_team_","imp_nba_diff_")]=float(tn[j]-on[j])
                team_rows.append(tr)

            frame=by_game.get(gid)
            if frame is None: continue
            for r in frame.to_dict("records"):
                p=r["pid"]; tm=r["team"]; op=r["opp"]
                v=dict(view(p))
                # If this player has not yet appeared on this date's roster transition, handle cold season change.
                s=players.get(p)
                if s is not None and s["season"]!=int(g["season"]):
                    prev=np.array(rates(s["long"]))
                    s["season_prior"]=0.75*prev+0.25*np.array([PRIOR_O,PRIOR_D])
                    s["long"]*=0.5; s["ng"]*=0.5; s["team_ng"]*=0.5; s["ng_prod"]*=0.5
                    s["season_v"]=np.zeros(3); s["season"]=int(g["season"])
                    cache_views.pop(p,None); v=dict(view(p))
                ti,den,_,_=team_state[(gid,tm)]
                oi=team_state[(gid,op)][0]
                share=max(v["imp_nba_min_ewm"],1.0)*max(composite(v)+3.0,0.1)/den if den>0 else 0.0
                row=dict(gid=gid,pid=p,slate_date=ds,season=int(g["season"]),team=tm,opp=op,
                         player_name=r["player_name"],player_norm=norm_name(r["player_name"]),
                         is_pretip=int(g["is_pretip"]),n_prior_p=int(s["n"]) if s else 0,
                         last_prior_date=s["last_date"] if s else "")
                row.update(v)
                row.update(imp_nba_team_top8_impact_prior=ti,imp_nba_opp_top8_impact_prior=oi,
                           imp_nba_net_impact_diff=ti-oi,
                           imp_nba_player_share_of_team_impact=float(min(share,1.0)),
                           imp_nba_vacated_impact_prevg=float(vacated[tm]),
                           imp_nba_opp_vacated_impact_prevg=float(vacated[op]))
                out_rows.append(row)

        # Update state only after all pregame rows for this date have been emitted.
        for g in day_games:
            if g["is_pretip"]: continue
            gid=g["gid"]; frame=by_game.get(gid)
            if frame is None: continue
            records=frame.to_dict("records")
            for tm,op in ((g["home"],g["away"]),(g["away"],g["home"])):
                trs=[r for r in records if r["team"]==tm and r["min"]>0]
                played={r["pid"] for r in trs}
                prior_rot=rotation(tm)
                lost=0.0
                for p in prior_rot:
                    if p not in played and players[p]["minutes"]>=18.0:
                        lost+=max(composite(view(p))+2.0,0.0)*players[p]["minutes"]/48.0
                vacated[tm]=lost

                own=tmap.get((gid,tm)); other=tmap.get((gid,op))
                has=own is not None and other is not None and own[0][0]>0
                if has:
                    a=0.5**(1/15)
                    fv=team_four(own[0],other[0])
                    # Downweight games with very little non-garbage time.
                    wt=min(own[0][0]/1800.0,1.0)
                    team_ng[tm]=a*team_ng[tm]+wt*np.clip(fv,-60,60)
                    team_ng_w[tm]=a*team_ng_w[tm]+wt

                for r in trs:
                    p=r["pid"]
                    if p not in players: players[p]=new_player()
                    s=players[p]
                    if s["season"] is None: s["season"]=int(g["season"])
                    old=s["team"]
                    if old and old!=tm: rosters[old].discard(p)
                    rosters[tm].add(p); s["team"]=tm
                    o,d=box_components(r)
                    v=np.array([r["min"],o,d],dtype=float)
                    alpha=0.5**(1/20)
                    s["long"]=alpha*s["long"]+v
                    s["season_v"]+=v
                    s["recent"].append(v)
                    if s["n"]==0: s["minutes"]=float(r["min"])
                    else: s["minutes"]=0.8*s["minutes"]+0.2*float(r["min"])
                    s["n"]+=1; s["last_date"]=ds
                    pv=pmap.get((gid,p))
                    if has and own[1] and pv is not None:
                        s["ng"]=alpha*s["ng"]+pv
                        tv=np.array([own[0][0],own[0][1],other[0][1]])
                        s["team_ng"]=alpha*s["team_ng"]+tv
                        s["ng_games"]+=1
                        # Non-garbage scoring proxy: box points scaled by the share of minutes outside garbage time.
                        frac=min(pv[0]/max(r["min"]*60.0,1.0),1.0)
                        s["ng_prod"]=alpha*s["ng_prod"]+np.array([pv[0]/60.0,r["pts"]*frac])
                team_hist[tm].append(played)

    out=pd.DataFrame(out_rows)
    teams=pd.DataFrame(team_rows)
    for df in (out,teams):
        for c in df.columns:
            if c.startswith("imp_nba_"):
                df[c]=df[c].astype("float64")
    return out,teams

def feature_cols(df):
    return [c for c in df.columns if c.startswith("imp_nba_")]

def mutation_test(pf,gd,P,T,base,base_t,target):
    """Corrupt target-date and future outcomes, rebuild, and compare all features through target date."""
    p2=pf.copy(); g2=gd.copy(); P2=P.copy(); T2=T.copy()
    bad=set(g2.loc[g2.date>=target,"gid"])
    m=p2.date>=target
    for c in BOX:
        p2.loc[m,c]=0.0 if c=="min" else 999.0
    # Keep some mutated players active so that corrupted production also enters the state.
    active=m & (p2.is_pretip==0) & (p2.pid.str[-1].isin(list("02468")))
    p2.loc[active,"min"]=48.0
    g2.loc[g2.gid.isin(bad),["hs","aws"]]=999.0
    for df,cols in ((P2,PS),(T2,TS)):
        mm=df.gid.isin(bad)
        df.loc[mm,cols]=df.loc[mm,cols]*0+777.0
    mut,mt=build_features(p2,g2,P2,T2)

    def compare(a,b,keys):
        a=a.sort_values(keys).reset_index(drop=True); b=b.sort_values(keys).reset_index(drop=True)
        if not a[keys].equals(b[keys]): raise AssertionError("Mutation changed output keys")
        cols=[c for c in feature_cols(a) if c in b.columns]
        diff=np.abs(a[cols].to_numpy(float)-b[cols].to_numpy(float))
        mask=(a.slate_date<=target).to_numpy()
        future=(a.slate_date>target).to_numpy()
        return dict(rows=int(mask.sum()),max_diff=float(diff[mask].max()) if mask.any() else 0.0,
                    future_max_diff=float(diff[future].max()) if future.any() else None)
    a=compare(base,mut,["gid","pid"]); b=compare(base_t,mt,["gid","team"])
    res=dict(target_date=target,mutated_games=len(bad),player=a,team=b,
             mutation_test_max_diff=max(a["max_diff"],b["max_diff"]))
    del p2,g2,P2,T2,mut,mt; gc.collect()
    if res["mutation_test_max_diff"]!=0.0: raise AssertionError(res)
    return res

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--refresh",action="store_true")
    ap.add_argument("--skip-mutation",action="store_true")
    args=ap.parse_args()
    os.makedirs(CACHE,exist_ok=True)
    if not args.refresh and os.path.exists(f"{CACHE}/players.parquet") and os.path.exists(f"{CACHE}/games.parquet"):
        pf=pd.read_parquet(f"{CACHE}/players.parquet"); gd=pd.read_parquet(f"{CACHE}/games.parquet")
    else:
        pf,gd=prepare_boxes()
    P,T=extract_pbp(pf,gd,force=args.refresh)
    out,teams=build_features(pf,gd,P,T)
    gc.collect()

    # Add strictly prior physicality from the existing CoS-050/071 artifact.
    phys_cols=["nba_phys_size_vs_opp_fc","nba_phys_rim_x_soft_rim","nba_phys_oreb_x_opp_weak_dreb",
               "nba_phys_contact_x_soft_interior","nba_p_rim_share_prior","nba_p_fta36_prior"]
    ph=pd.read_parquet(f"{BASE}/research/matchup_features/physicality/nba_physicality.parquet",
                       columns=["gid","pid"]+phys_cols)
    ph["gid"]=ph.gid.astype(str); ph["pid"]=ph.pid.astype(str)
    # Extend physicality to pre-tip rows absent from the older artifact, using its own builder.
    missing_pre=out[(out.is_pretip==1) & ~out.set_index(["gid","pid"]).index.isin(ph.set_index(["gid","pid"]).index)]
    if len(missing_pre):
        sys.dont_write_bytecode=True
        sys.path.insert(0,f"{BASE}/research/matchup_features/physicality")
        import build_nba_physicality as bp
        cur=pf[pf.season==2026].copy()
        bios=bp.load_athlete_bios()
        cur["height"]=[bios.get(p,(np.nan,np.nan,"",""))[0] for p in cur.pid]
        cur["weight"]=[bios.get(p,(np.nan,np.nan,"",""))[1] for p in cur.pid]
        tg=cur.groupby(["gid","team","opp","date","season"],as_index=False)[["fga","tpa","fta","oreb","dreb","blk","pf"]].sum()
        tz=[]; pz=[]
        wanted=set(cur.loc[cur.is_pretip==0,"gid"])
        for gid,fp in sorted(summary_files().items()):
            if gid not in wanted: continue
            with open(fp) as f: d=json.load(f)
            c=d["header"]["competitions"][0]
            tm={str(x["team"]["id"]):nt(x["team"]["abbreviation"]) for x in c["competitors"]}
            tt={}; ppz={}
            for pl in d.get("plays") or []:
                if not pl.get("shootingPlay"): continue
                ab=tm.get(str((pl.get("team") or {}).get("id") or ""))
                z=bp.classify_shot_zone(pl)
                if not ab or z is None: continue
                made=int(bool(pl.get("scoringPlay")))
                a=tt.setdefault(ab,{}); a[z+"_a"]=a.get(z+"_a",0)+1; a[z+"_m"]=a.get(z+"_m",0)+made
                parts=pl.get("participants") or []
                if parts:
                    pid=str((parts[0].get("athlete") or {}).get("id") or "")
                    if pid:
                        a=ppz.setdefault(pid,{}); a[z+"_a"]=a.get(z+"_a",0)+1; a[z+"_m"]=a.get(z+"_m",0)+made
            tz.extend(dict(gid=gid,team=k,**v) for k,v in tt.items())
            pz.extend(dict(gid=gid,pid=k,**v) for k,v in ppz.items())
            del d
        TZ=pd.DataFrame(tz).fillna(0); PZ=pd.DataFrame(pz).fillna(0)
        ext,_=bp.build_features(cur,tg,TZ,PZ,bios)
        ext=ext[ext.gid.isin(set(missing_pre.gid))][["gid","pid"]+phys_cols].copy()
        ext["gid"]=ext.gid.astype(str); ext["pid"]=ext.pid.astype(str)
        ph=pd.concat([ph,ext],ignore_index=True).drop_duplicates(["gid","pid"],keep="first")
        del cur,tg,TZ,PZ,ext,bios; gc.collect()
    out=out.merge(ph,on=["gid","pid"],how="left",validate="one_to_one")
    del ph
    available=out[phys_cols].notna().all(axis=1)
    out["imp_nba_phys_available"]=available.astype(float)
    # Fixed neutral fills only where the older physicality artifact has no row.
    fixed={"nba_phys_size_vs_opp_fc":0.0,"nba_phys_rim_x_soft_rim":0.0,"nba_phys_oreb_x_opp_weak_dreb":0.0,
           "nba_phys_contact_x_soft_interior":0.0,"nba_p_rim_share_prior":0.30,"nba_p_fta36_prior":3.0}
    for c in phys_cols:
        nc="imp_nba_"+c[4:]
        out[nc]=out[c].fillna(fixed[c]).astype(float)
    out=out.drop(columns=phys_cols)

    cols=feature_cols(out)
    assert not out.duplicated(["gid","pid"]).any()
    assert not out.duplicated(["slate_date","pid"]).any()
    assert not teams.duplicated(["gid","team"]).any()
    assert np.isfinite(out[cols].to_numpy()).all()
    assert np.isfinite(teams[feature_cols(teams)].to_numpy()).all()
    prior=out.last_prior_date!=""
    assert (out.loc[prior,"last_prior_date"]<out.loc[prior,"slate_date"]).all()

    tests=[]
    if not args.skip_mutation:
        for target in ("2026-04-12","2026-12-23","2026-12-25"):
            tests.append(mutation_test(pf,gd,P,T,out,teams,target))
            print(json.dumps(tests[-1]),flush=True)

    out.to_parquet(f"{OUT}/nba_impact_priors.parquet",index=False)
    teams.to_parquet(f"{OUT}/nba_team_impact_priors.parquet",index=False)
    out[out.slate_date==TARGET].to_parquet(f"{OUT}/nba_impact_priors_2026-12-26.parquet",index=False)
    audit=dict(built_at=subprocess.check_output(["date","+%Y-%m-%d %H:%M:%S %Z"],text=True).strip(),
               rows=len(out),columns=len(out.columns),features=cols,
               team_rows=len(teams),team_features=feature_cols(teams),
               date_min=out.slate_date.min(),date_max=out.slate_date.max(),
               seasons={str(k):int(v) for k,v in out.season.value_counts().sort_index().items()},
               pretip_rows=int(out.is_pretip.sum()),pretip_games=int(out.loc[out.is_pretip==1,"gid"].nunique()),
               null_cells=int(out[cols].isna().sum().sum()),
               physicality_missing_rows=int((~available).sum()),
               mutation_tests=tests)
    with open(f"{OUT}/build_audit.json","w") as f: json.dump(audit,f,indent=2)
    print(json.dumps({k:v for k,v in audit.items() if k not in ("features","team_features")}),flush=True)

if __name__=="__main__":
    main()
