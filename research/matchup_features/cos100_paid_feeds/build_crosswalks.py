#!/usr/bin/env python3
"""Build dated, wide, point-in-time paid-feed parquets and canonical ID crosswalks.
Offline only. Raw Data Guardian files are read-only.
"""
import argparse, csv, gc, hashlib, json, math, os, re, shutil, sys, tempfile, unicodedata
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from validate_paid_snapshots import ROOT,SOURCES,validate_partition,dataset_name,sha256
from normalize_paid_snapshots import canonical_season

BASE=Path("/workspace/master-betting")
MF=BASE/"research/matchup_features"
LEAGUE={"cleaning_the_glass":"NBA","bball_index":"NBA","evolving_hockey":"NHL","pff":"NFL","kenpom":"NCAAB"}
MISSING={"","…","...","-","--","—","–","null","none","nan","n/a","na"}

def clean_id(v):
    if v is None: return ""
    try:
        if pd.isna(v): return ""
    except (TypeError,ValueError): pass
    s=str(v).strip()
    if s.lower() in MISSING: return ""
    if re.fullmatch(r"\d+\.0",s): s=s[:-2]
    return s

def ascii_text(v):
    s=str(v or "")
    s=s.translate(str.maketrans({"ø":"o","Ø":"O","ł":"l","Ł":"L","đ":"d","Đ":"D","ı":"i",
                                 "æ":"ae","Æ":"AE","œ":"oe","Œ":"OE","ß":"ss","ð":"d","þ":"th"}))
    return unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().lower()

def strict_name(v):
    s=ascii_text(v)
    s=re.sub(r"['’‘ʼ.]","",s)
    return " ".join(re.sub(r"[^a-z0-9]+"," ",s).split())

def player_name(v):
    t=strict_name(v).split()
    while len(t)>1 and t[-1] in {"jr","sr","ii","iii","iv","v"}: t.pop()
    return " ".join(t)

def compact(v): return player_name(v).replace(" ","")

def is_missing(v):
    return v is None or str(v).strip().lower() in MISSING

def parse_number(v):
    if is_missing(v): return float("nan")
    s=str(v).strip().replace("−","–").replace("–","-").replace(",","")
    if s.endswith("%"): s=s[:-1].strip()
    if not re.fullmatch(r"[+-]?(?:(?:\d+(?:\.\d*)?)|(?:\.\d+))(?:[eE][+-]?\d+)?",s):
        raise ValueError(f"not numeric: {v!r}")
    x=float(s)
    if not math.isfinite(x): raise ValueError(f"non-finite number: {v!r}")
    return x

def column_name(v):
    s=str(v).replace("%","_pct").replace("±","_diff").replace("+","_plus")
    s=re.sub(r"[^a-z0-9]+","_",ascii_text(s)).strip("_")
    return s

NBA=[
("ATL","ATL","Atlanta","Atlanta Hawks"),("BOS","BOS","Boston","Boston Celtics"),
("BKN","BKN","Brooklyn","Brooklyn Nets"),("CHA","CHA","Charlotte","Charlotte Hornets"),
("CHI","CHI","Chicago","Chicago Bulls"),("CLE","CLE","Cleveland","Cleveland Cavaliers"),
("DAL","DAL","Dallas","Dallas Mavericks"),("DEN","DEN","Denver","Denver Nuggets"),
("DET","DET","Detroit","Detroit Pistons"),("GS","GSW","Golden State","Golden State Warriors"),
("HOU","HOU","Houston","Houston Rockets"),("IND","IND","Indiana","Indiana Pacers"),
("LAC","LAC","LA Clippers","Los Angeles Clippers"),("LAL","LAL","LA Lakers","Los Angeles Lakers"),
("MEM","MEM","Memphis","Memphis Grizzlies"),("MIA","MIA","Miami","Miami Heat"),
("MIL","MIL","Milwaukee","Milwaukee Bucks"),("MIN","MIN","Minnesota","Minnesota Timberwolves"),
("NO","NOP","New Orleans","New Orleans Pelicans"),("NY","NYK","New York","New York Knicks"),
("OKC","OKC","Oklahoma City","Oklahoma City Thunder"),("ORL","ORL","Orlando","Orlando Magic"),
("PHI","PHI","Philadelphia","Philadelphia 76ers"),("PHX","PHX","Phoenix","Phoenix Suns"),
("POR","POR","Portland","Portland Trail Blazers"),("SAC","SAC","Sacramento","Sacramento Kings"),
("SA","SAS","San Antonio","San Antonio Spurs"),("TOR","TOR","Toronto","Toronto Raptors"),
("UTAH","UTA","Utah","Utah Jazz"),("WSH","WAS","Washington","Washington Wizards")]
NHL="ANA BOS BUF CAR CBJ CGY CHI COL DAL DET EDM FLA LAK MIN MTL NJD NSH NYI NYR OTT PHI PIT SEA SJS STL TBL TOR UTA VAN VGK WPG WSH".split()
NFL="ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET GB HOU IND JAX KC LA LAC LV MIA MIN NE NO NYG NYJ PHI PIT SEA SF TB TEN WAS".split()

def team_key(v): return re.sub(r"[^a-z0-9]","",ascii_text(v))

def make_teams():
    out={"NBA":{},"NHL":{},"NFL":{}}
    for code,three,city,full in NBA:
        for a in (code,three,city,full): out["NBA"][team_key(a)]=code
    for a,c in {"BRK":"BKN","PHO":"PHX","CHO":"CHA","LA Clippers":"LAC","Los Angeles Lakers":"LAL"}.items():
        out["NBA"][team_key(a)]=c
    for c in NHL: out["NHL"][team_key(c)]=c
    for a,c in {"LA":"LAK","NJ":"NJD","SJ":"SJS","TB":"TBL","MON":"MTL","WAS":"WSH",
                "NAS":"NSH","WIN":"WPG","CLB":"CBJ","UTAH":"UTA"}.items():
        out["NHL"][team_key(a)]=c
    for c in NFL: out["NFL"][team_key(c)]=c
    for a,c in {"ARZ":"ARI","BLT":"BAL","CLV":"CLE","HST":"HOU","LAR":"LA","JAC":"JAX",
                "WSH":"WAS","GNB":"GB","KAN":"KC","NWE":"NE","NOR":"NO","SFO":"SF","TAM":"TB","OAK":"LV"}.items():
        out["NFL"][team_key(a)]=c
    return out

TEAMS=make_teams()
NBA3={c:t for c,t,_,_ in NBA}

def pro_team(league,v):
    return TEAMS[league].get(team_key(v))

CBB_ALIASES={
"Albany":"UAlbany","American":"American University","Appalachian St.":"App State",
"Cal Baptist":"California Baptist","Connecticut":"UConn","CSUN":"Cal State Northridge",
"FIU":"Florida International","Grambling St.":"Grambling","Illinois Chicago":"UIC",
"IU Indy":"IU Indianapolis","LIU":"Long Island University","Louisiana Monroe":"UL Monroe",
"Loyola MD":"Loyola Maryland","Miami FL":"Miami","Mississippi":"Ole Miss",
"Nebraska Omaha":"Omaha","Penn":"Pennsylvania","Queens":"Queens University",
"Sam Houston St.":"Sam Houston","Seattle":"Seattle U","SIUE":"SIU Edwardsville",
"Southeast Missouri":"Southeast Missouri State","Southeastern Louisiana":"SE Louisiana",
"Tennessee Martin":"UT Martin","Texas A&M Corpus Chris":"Texas A&M-Corpus Christi",
"USC Upstate":"South Carolina Upstate"}

def cbb_name(v):
    s=ascii_text(v).replace("&"," and ")
    s=re.sub(r"['’‘ʼ.]","",s)
    t=re.sub(r"[^a-z0-9]+"," ",s).split()
    return "".join("state" if x=="st" else x for x in t)

def daystr(v):
    return "" if v is None or pd.isna(v) else str(v)[:10]

class Players:
    def __init__(self):
        self.p={}
    def add(self,pid,name,team=None,day="",pos="",primary=False,vendor=None):
        pid=clean_id(pid)
        if not pid: return
        r=self.p.setdefault(pid,dict(id=pid,names=set(),teams=set(),latest="",latest_team=None,
                                     positions=set(),primary=False,vendors=set()))
        if name and not is_missing(name): r["names"].add(str(name).strip())
        if team:
            r["teams"].add(team)
            if day>=r["latest"]:
                r["latest"]=day; r["latest_team"]=team
        if pos and not is_missing(pos): r["positions"].add(str(pos).upper())
        if primary: r["primary"]=True
        vid=clean_id(vendor)
        if vid: r["vendors"].add(vid)

    def index(self):
        self.by_name=defaultdict(set); self.by_compact=defaultdict(set); self.by_vendor=defaultdict(set)
        for pid,r in self.p.items():
            for n in r["names"]:
                self.by_name[player_name(n)].add(pid)
                self.by_compact[compact(n)].add(pid)
            for v in r["vendors"]: self.by_vendor[v].add(pid)

def season_start(day):
    d=date.fromisoformat(day)
    return d.year if d.month>=8 else d.year-1

def pos_group(league,p):
    p=str(p or "").upper()
    if league=="NHL":
        if p=="G": return "G"
        if p=="D": return "D"
        if p in {"C","L","R","LW","RW","F","W"}: return "F"
    if league=="NFL":
        groups=[("QB",{"QB"}),("RB",{"RB","HB","FB"}),("WR",{"WR"}),("TE",{"TE"}),
                ("OL",{"T","G","C","OL","OT","OG","IOL"}),("DL",{"DI","DT","DE","DL","ED","NT"}),
                ("LB",{"LB","OLB","ILB","MLB"}),("DB",{"CB","S","FS","SS","DB"}),
                ("K",{"K","P","LS"})]
        for g,vals in groups:
            if p in vals: return g
    return p

PLAYER_ALIASES={
"NBA":{
"Alexandre Sarr":"Alex Sarr","Cameron Thomas":"Cam Thomas","Carlton Carrington":"Bub Carrington",
"Mohamed Bamba":"Mo Bamba","Nah'Shon Hyland":"Bones Hyland","Nicolas Claxton":"Nic Claxton",
"Ron Holland II":"Ronald Holland II","Sviatoslav Mykhailiuk":"Svi Mykhailiuk"},
"NHL":{
"Alex Carrier":"Alexandre Carrier","Alex Kerfoot":"Alexander Kerfoot","Alex Nikishin":"Alexander Nikishin",
"Alex Texier":"Alexandre Texier","Alex Wennberg":"Alexander Wennberg","Alexei Toropchenko":"Alexey Toropchenko",
"Benoit-Olivier Groulx":"Bo Groulx","Emil Martinsen Lilleberg":"Emil Lilleberg",
"Jacob Middleton":"Jake Middleton","Janis Moser":"J.J. Moser","Max Shabanov":"Maxim Shabanov",
"Maxwell Crozier":"Max Crozier","Nicholas Robertson":"Nick Robertson","Thomas Novak":"Tommy Novak",
"William Borgen":"Will Borgen","Yegor Chinakhov":"Egor Chinakhov"}}

def match_player(ref,league,name,teams,pos,vid,day):
    result=_match_player(ref,league,name,teams,pos,vid,day)
    if result[1]!="unmapped": return result
    alias=PLAYER_ALIASES.get(league,{}).get(name)
    tagged=re.fullmatch(r"(.+?)\s+\(([CDGLRF])\)",name) if league=="NHL" else None
    if tagged:
        alias=alias or tagged.group(1)
        pos=tagged.group(2)
    if not alias: return result
    cid,status,method,candidates=_match_player(ref,league,alias,teams,pos,vid,day)
    if cid:
        r=ref.p[cid]
        # Fallback aliases require corroborating team membership.
        if not teams or not (set(teams)&r["teams"]):
            return None,"unmapped","alias_team_mismatch",[cid]
        if tagged:
            ids={i for i in ref.by_name.get(player_name(alias),())
                 if pos_group(league,pos) in {pos_group(league,p) for p in ref.p[i]["positions"]}
                 and set(teams)&ref.p[i]["teams"]}
            if len(ids)!=1:
                return None,"ambiguous" if ids else "unmapped","position_tag",sorted(ids)
            cid=next(iter(ids)); candidates=[cid]
        return cid,"mapped","alias+"+method,candidates
    return cid,status,method,candidates

def _match_player(ref,league,name,teams,pos,vid,day):
    start=season_start(day)
    current=f"{start}-08-01"
    if league=="NFL" and vid:
        ids=set(ref.by_vendor.get(vid,()))
        if len(ids)==1:
            pid=next(iter(ids))
            return pid,"mapped","pff_id",sorted(ids)
        if len(ids)>1:
            return None,"ambiguous","conflicting_pff_id",sorted(ids)

    ids=set(ref.by_name.get(player_name(name),()))
    method="normalized_name"
    if not ids:
        ids=set(ref.by_compact.get(compact(name),()))
        method="compact_name"
    if league=="NHL":
        want="G" if pos=="G" else "S"
        ids={i for i in ids if not ref.p[i]["positions"] or
             (("G" in ref.p[i]["positions"])==(want=="G"))}
    if league=="NFL" and vid:
        # A different recorded PFF ID identifies a different player with the same name.
        ids={i for i in ids if not ref.p[i]["vendors"] or vid in ref.p[i]["vendors"]}
    initial=sorted(ids)
    if not ids: return None,"unmapped","none",[]

    def narrow(candidates,predicate,label):
        nonlocal method
        sub={i for i in candidates if predicate(ref.p[i])}
        if sub and len(sub)<len(candidates):
            method+="+"+label
            return sub
        return candidates

    if len(ids)>1:
        ids=narrow(ids,lambda r:any(strict_name(n)==strict_name(name) for n in r["names"]),"exact_suffix")
    if len(ids)>1:
        ids=narrow(ids,lambda r:bool(r["teams"] & set(teams)),"team")
    if len(ids)>1:
        ids=narrow(ids,lambda r:r["latest"]>=current,"current_season")
    if len(ids)>1 and pos:
        ids=narrow(ids,lambda r:pos_group(league,pos) in {pos_group(league,p) for p in r["positions"]},"position")
    if len(ids)==1:
        pid=next(iter(ids))
        if teams and not (ref.p[pid]["teams"] & set(teams)): method+="+different_team"
        return pid,"mapped",method,[pid]
    return None,"ambiguous","ambiguous",sorted(ids) or initial

def load_nba(day):
    ref=Players()
    files=["research/matchup_features/cos095b_impact/nba_impact_priors.parquet",
           "research/matchup_features/physicality/nba_physicality_2026_27.parquet"]
    used=[]
    for f in files:
        p=BASE/f
        if not p.exists(): continue
        x=pd.read_parquet(p,columns=["pid","player_name","team","slate_date"])
        x["slate_date"]=x.slate_date.astype(str).str[:10]
        # The Dec 26 impact file contains pregame identity rows; use only identity fields.
        x=x[x.slate_date<=day].dropna(subset=["pid"])
        x=x.sort_values("slate_date",kind="stable").drop_duplicates(["pid","player_name","team"],keep="last")
        for r in x.itertuples(index=False):
            ref.add(r.pid,r.player_name,pro_team("NBA",r.team),r.slate_date,primary=True)
        used.append(f)
        del x
    ref.index()
    return ref,used

def load_nhl(day):
    ref=Players(); used=[]
    primary=set()
    history=defaultdict(list)
    for f,dc in [("research/matchup_features/cos065_tail_hazard/nhl_tail_hazard.parquet","slate_date"),
                 ("research/matchup_features/cos061_tactical/nhl_tactical_features.parquet","date")]:
        p=BASE/f
        if not p.exists(): continue
        x=pd.read_parquet(p,columns=["pid","team",dc])
        x[dc]=x[dc].astype(str).str[:10]
        x=x[x[dc]<day].dropna(subset=["pid"])
        x=x.sort_values(dc,kind="stable").drop_duplicates(["pid","team"],keep="last")
        for pid,t,d in x.itertuples(index=False,name=None):
            pid=clean_id(pid); primary.add(pid)
            ref.add(pid,None,pro_team("NHL",t),d,primary=True)
        used.append(f); del x

    # Official NHL roster spots provide full names for both skaters and goalies.
    pbp=BASE/"research/nhl/cos050_cos051_2026-12-22/phys/pbp"
    if pbp.is_dir():
        seen=set()
        for p in sorted(pbp.glob("*.json")):
            with open(p,encoding="utf-8") as f: d=json.load(f)
            gd=str(d.get("gameDate",""))
            if not gd or gd>=day: continue
            teams={d[s]["id"]:pro_team("NHL",d[s]["abbrev"]) for s in ("homeTeam","awayTeam")}
            for r in d.get("rosterSpots",[]):
                name=(r.get("firstName",{}).get("default","")+" "+r.get("lastName",{}).get("default","")).strip()
                key=(clean_id(r.get("playerId")),name,teams.get(r.get("teamId")),r.get("positionCode",""))
                # Keep the latest date by updating the same record below.
                ref.add(key[0],name,key[2],gd,pos=key[3])
        used.append(str(pbp.relative_to(BASE)))

    rosters=BASE/"data/raw/nhl_v2/rosters"
    if rosters.is_dir():
        # Use the latest roster on or before the snapshot date for each team.
        latest={}
        for p in sorted(rosters.glob("*.json")):
            m=re.fullmatch(r"([A-Z]+)_(\d{4})_(\d{4}-\d{2}-\d{2})\.json",p.name)
            if m and m.group(3)<=day:
                t=m.group(1)
                if t not in latest or m.group(3)>latest[t][0]: latest[t]=(m.group(3),p)
        for t,(d,p) in sorted(latest.items()):
            with open(p,encoding="utf-8") as f: data=json.load(f)
            for group in ("forwards","defensemen","goalies"):
                for r in data.get(group,[]):
                    name=(r.get("firstName",{}).get("default","")+" "+r.get("lastName",{}).get("default","")).strip()
                    ref.add(r.get("id"),name,pro_team("NHL",t),d,pos=r.get("positionCode",""))
        used.append("data/raw/nhl_v2/rosters")

    gp=BASE/"research/nhl/goalie_features_cache/team_goalie_flags.pkl"
    if gp.exists():
        g=pd.read_pickle(gp)
        g=g[g.date.astype(str).str[:10]<day]
        for r in g[["starter","starter_name","team","date"]].drop_duplicates(["starter","starter_name","team"],keep="last").itertuples(index=False):
            ref.add(r.starter,r.starter_name,pro_team("NHL",r.team),daystr(r.date),pos="G")
        used.append(str(gp.relative_to(BASE))); del g

    # Historical names are attached only to IDs already present in canonical feature files.
    npth=BASE/"data/raw/nhl_names.json"
    if npth.exists():
        with open(npth,encoding="utf-8") as f: names=json.load(f)
        for pid,name in names.items():
            if clean_id(pid) in primary: ref.add(pid,name)
        used.append(str(npth.relative_to(BASE)))
    cp=BASE/"research/freebuff_runs/fs_nhl_contracts_features.parquet"
    if cp.exists():
        c=pd.read_parquet(cp,columns=["pid","player","date"]).dropna(subset=["pid","player"])
        c=c[c.date.astype(str).str[:10]<day].drop_duplicates(["pid","player"])
        for pid,name,_ in c.itertuples(index=False,name=None):
            if clean_id(pid) in primary: ref.add(pid,name)
        used.append(str(cp.relative_to(BASE))); del c
    ref.index()
    return ref,used

def load_nfl(day):
    ref=Players(); used=[]
    start=season_start(day)
    roster=BASE/f"data/raw/nfl_v4/roster_weekly_{start}.csv"
    if roster.exists():
        cols=["season","team","position","full_name","gsis_id","pff_id","week","football_name","last_name"]
        x=pd.read_csv(roster,dtype=str,usecols=cols,keep_default_na=False)
        x["week_n"]=pd.to_numeric(x.week,errors="coerce").fillna(0).astype(int)
        x=x.sort_values("week_n",kind="stable").drop_duplicates(cols[:6]+["football_name","last_name"],keep="last")
        for r in x.itertuples(index=False):
            # Weekly ordering only; all values are within the current season.
            d=f"{start}-08-01"
            ref.add(r.gsis_id,r.full_name,pro_team("NFL",r.team),d,pos=r.position,vendor=r.pff_id)
            if r.football_name and r.last_name:
                ref.add(r.gsis_id,r.football_name+" "+r.last_name)
        used.append(str(roster.relative_to(BASE))); del x

    players=Path("/workspace/nfl_cos050_051/raw/players.csv")
    if players.exists():
        h=pd.read_csv(players,nrows=0).columns
        cols=[c for c in ["gsis_id","display_name","pff_id","latest_team","position"] if c in h]
        x=pd.read_csv(players,dtype=str,usecols=cols,keep_default_na=False)
        for r in x.to_dict("records"):
            ref.add(r.get("gsis_id"),r.get("display_name"),pro_team("NFL",r.get("latest_team","")),
                    "",pos=r.get("position",""),vendor=r.get("pff_id"))
        used.append(str(players)); del x

    for year in range(start-1,start+1):
        p=BASE/f"data/raw/nfl_week_{year}.csv"
        if not p.exists(): continue
        x=pd.read_csv(p,dtype=str,usecols=["player_id","player_display_name","position","team"],keep_default_na=False)
        x=x.drop_duplicates()
        for pid,name,pos,t in x.itertuples(index=False,name=None):
            if re.fullmatch(r"00-\d{7}",pid):
                ref.add(pid,name,pro_team("NFL",t),f"{year}-08-01",pos=pos)
        used.append(str(p.relative_to(BASE))); del x

    p=MF/"cos065_tail_hazard/nfl_tail_hazard.parquet"
    if p.exists():
        x=pd.read_parquet(p,columns=["pid","slate_date"])
        for pid in set(x.loc[x.slate_date.astype(str).str[:10]<day,"pid"].dropna().astype(str)):
            if pid in ref.p: ref.p[pid]["primary"]=True
        used.append(str(p.relative_to(BASE))); del x
    ref.index()
    return ref,used

def load_cbb(day):
    start=season_start(day)+1
    cols=["game_id","season","game_day"]+[s+k for s in ("home","away") for k in ("_id","_abbr","_name","_display","_conference")]
    g=pd.read_parquet(BASE/"data/cbb/games.parquet",columns=cols)
    # Scheduled games establish team identities; no scores or outcomes are read.
    teams={}
    for side in ("home","away"):
        for r in g[["game_id","season","game_day",side+"_id",side+"_abbr",side+"_name",side+"_display",side+"_conference"]].itertuples(index=False,name=None):
            gid,season,gd,tid,abbr,name,display,conf=r
            tid=clean_id(tid)
            if not tid or pd.isna(name): continue
            if int(season)!=start or pd.isna(conf): continue
            teams[tid]=dict(id=tid,name=str(name),display=str(display),abbr="" if pd.isna(abbr) else str(abbr))
    closing=pd.read_parquet(BASE/"data/cbb/closing_lines.parquet",columns=["game_id"])
    close_ids=set(closing.game_id.astype(str))
    close_teams=set()
    cg=g[g.game_id.astype(str).isin(close_ids)]
    for side in ("home_id","away_id"): close_teams.update(clean_id(v) for v in cg[side])
    phys_teams=set()
    pp=MF/"physicality/ncaab_physicality.parquet"
    if pp.exists():
        p=pd.read_parquet(pp,columns=["home_id","away_id","game_date"])
        p=p[p.game_date.astype(str).str[:10]<day]
        for c in ("home_id","away_id"): phys_teams.update(clean_id(v) for v in p[c])
    idx=defaultdict(set)
    for tid,t in teams.items():
        idx[cbb_name(t["name"])].add(tid)
        t["in_closing"]=tid in close_teams
        t["in_physicality"]=tid in phys_teams
    return teams,idx,["data/cbb/games.parquet","data/cbb/closing_lines.parquet","research/matchup_features/physicality/ncaab_physicality.parquet"]

def rate(a,b):
    return dict(matched=int(a),total=int(b),pct=round(100*int(a)/int(b),4) if b else None)

CATS={"Pos","Position","position","off_archetype","role_line","player_url"}
IDENT={"Player","player","Team","team","TeamName","team_name","player_id","Season","season","franchise_id"}

def build(day,root=ROOT,output=None,dry_run=False):
    date.fromisoformat(day)
    root=Path(root)
    dest=Path(output) if output else HERE/"normalized"/day
    if not dry_run:
        resolved=dest.resolve()
        allowed=(HERE/"normalized").resolve()
        if resolved.parent!=allowed or resolved.name!=day:
            raise ValueError(f"output must be {allowed/day}")
        if dest.exists(): raise FileExistsError(f"refusing to overwrite existing normalized snapshot: {dest}")

    reports={s:validate_partition(root,s,day) for s in SOURCES}
    bad={s:r for s,r in reports.items() if r["status"]!="valid"}
    if bad:
        raise ValueError("snapshot validation failed: "+json.dumps({s:r["errors"] for s,r in bad.items()}))

    nba,nba_used=load_nba(day)
    nhl,nhl_used=load_nhl(day)
    nfl,nfl_used=load_nfl(day)
    cbb,cbb_idx,cbb_used=load_cbb(day)
    refs={"NBA":nba,"NHL":nhl,"NFL":nfl}
    next_day=(date.fromisoformat(day)+timedelta(days=1)).isoformat()
    start=season_start(day)
    frames={}; team_cross={}; player_cross={}; stats={}

    for source in SOURCES:
        league=LEAGUE[source]
        for entry in sorted(reports[source]["files"],key=lambda e:e["path"]):
            if not entry["path"].lower().endswith(".csv"): continue
            path=Path(entry["absolute_path"])
            if sha256(path)!=entry["sha256"]: raise ValueError(f"file changed after validation: {path}")
            with open(path,encoding="utf-8-sig",newline="") as f:
                reader=csv.DictReader(f); header=reader.fieldnames; raw=list(reader)
            ds=dataset_name(source,path.name)
            out=[]
            colmap={}
            for h in header:
                if h in IDENT: continue
                c=column_name(h)
                if c in colmap.values(): raise ValueError(f"{path}: duplicate normalized column {c}")
                colmap[h]=c
            for i,r in enumerate(raw):
                pname=r.get("Player",r.get("player"))
                traw=next((r[k] for k in ("Team","team","TeamName","team_name") if k in r),"")
                traw=str(traw).strip()
                name=str(pname).strip() if pname is not None else traw
                etype="player" if pname is not None else "team"
                if source=="cleaning_the_glass" and name.lower()=="average":
                    etype="league"
                pos=next((r[k] for k in ("Position","position","Pos") if k in r),"")
                vid=clean_id(r.get("player_id"))
                if source=="bball_index":
                    m=re.search(r"/nba/player/([^/?#]+)",r.get("player_url",""))
                    vid=m.group(1) if m else ""
                role=("goalie" if source=="evolving_hockey" and "gar_gl" in ds else
                      "skater" if source=="evolving_hockey" else "player") if etype=="player" else etype
                season_raw=r.get("Season",r.get("season")) or entry.get("season")
                season=canonical_season(source,season_raw) if season_raw else (str(start) if league=="NFL" else f"{start}-{str(start+1)[-2:]}")
                meta=dict(as_of_date=day,captured_at_utc=entry["captured_at_utc"],source=source,
                          qualifies_for_target_date_ge=next_day)
                mapped_teams=[]
                if etype!="league":
                    for part in (traw.split("/") if league!="NCAAB" else [traw]):
                        part=part.strip()
                        cid=None; cname=None; method="none"; status="unmapped"; extra={}
                        if league=="NCAAB":
                            target=CBB_ALIASES.get(part,part)
                            ids=set(cbb_idx.get(cbb_name(target),()))
                            if len(ids)==1:
                                cid=next(iter(ids)); cname=cbb[cid]["name"]; status="mapped"
                                method="alias" if part in CBB_ALIASES else "normalized_name"
                                extra=dict(in_closing_lines=cbb[cid]["in_closing"],in_ncaab_physicality=cbb[cid]["in_physicality"])
                            elif len(ids)>1: status="ambiguous"
                            code=cname
                        else:
                            code=pro_team(league,part)
                            if code:
                                cid=code; cname=code; status="mapped"; method="team_alias"
                        if code: mapped_teams.append(code)
                        tk=(source,part)
                        team_cross[tk]=dict(**meta,dataset_independent=True,league=league,entity_type="team",
                            vendor_entity_id="",vendor_name=part,team=code,canonical_id=cid,canonical_name=cname,
                            team_3=NBA3.get(code) if league=="NBA" else code,
                            mapping_status=status,match_method=method,valid_from=day,valid_to=next_day,**extra)
                teams_complete=etype!="league" and len(mapped_teams)==len(traw.split("/") if league!="NCAAB" else [traw])
                team=mapped_teams[0] if len(mapped_teams)==1 else None
                cid=None; status="unmapped"; method="none"; canonical_name=None; primary=False
                if etype=="league":
                    status="reference"; method="reference"
                elif etype=="team":
                    tc=team_cross[(source,traw)]
                    cid=tc["canonical_id"]; status=tc["mapping_status"]; method=tc["match_method"]; canonical_name=tc["canonical_name"]
                else:
                    ref=refs[league]
                    cid,status,method,candidates=match_player(ref,league,name,mapped_teams,pos,vid,day)
                    if cid:
                        rr=ref.p[cid]
                        canonical_name=sorted(rr["names"],key=lambda n:(strict_name(n)!=strict_name(name),n))[0] if rr["names"] else None
                        primary=bool(rr["primary"])
                        if len(mapped_teams)>1 and rr["latest_team"] in mapped_teams:
                            team=rr["latest_team"]
                    pk=(source,role,vid,name,traw)
                    player_cross[pk]=dict(**meta,league=league,entity_type="player",player_role=role,
                        vendor_entity_id=vid,vendor_name=name,vendor_team=traw,team=team,
                        teams="/".join(mapped_teams) if mapped_teams else None,
                        canonical_id=cid,canonical_name=canonical_name,mapping_status=status,match_method=method,
                        candidate_ids="|".join(candidates),in_primary_features=primary,
                        valid_from=day,valid_to=next_day)

                filters=dict(entry.get("filters") or {})
                if source=="cleaning_the_glass" and day=="2026-12-26":
                    filters.setdefault("garbage_time_filtered",True)
                    filters.setdefault("filter_provenance","Data Guardian handoff; not recorded in manifest")
                if source=="pff" and day=="2026-12-26":
                    filters.setdefault("league","NFL"); filters.setdefault("season_type","REG"); filters.setdefault("weeks","1-16")
                row=dict(**meta,dataset=ds,league=league,season=season,entity_type=etype,player_role=role,
                         vendor_entity_id=vid or None,entity_name=name,vendor_team=traw or None,
                         team=team,team_3=NBA3.get(team) if league=="NBA" else team,
                         teams="/".join(mapped_teams) if mapped_teams else None,
                         team_mapping_status="reference" if etype=="league" else ("mapped" if teams_complete else "unmapped"),
                         canonical_id=cid,canonical_name=canonical_name,mapping_status=status,match_method=method,
                         content_sha256=entry["sha256"],raw_file=entry["path"],raw_row=i,
                         filter_context=json.dumps(filters,sort_keys=True))
                for h,c in colmap.items():
                    target="v_"+c
                    v=r[h]
                    if h in CATS or (source=="bball_index" and is_grade_column(raw,h)):
                        row[target]=None if is_missing(v) else str(v).strip()
                    else:
                        try: row[target]=parse_number(v)
                        except ValueError as ex: raise ValueError(f"{source}/{path.name} row {i+1} column {h}: {ex}") from ex
                out.append(row)
            df=pd.DataFrame(out)
            for h,c in colmap.items():
                target="v_"+c
                if h in CATS or (source=="bball_index" and is_grade_column(raw,h)):
                    df[target]=df[target].astype("string")
                else:
                    df[target]=pd.to_numeric(df[target],errors="raise").astype("float64")
            key=f"{source}__{ds}.parquet"
            if key in frames: raise ValueError(f"multiple captures for {key}; refusing to merge")
            frames[key]=(df,{("v_"+c):h for h,c in colmap.items()})

    tc=pd.DataFrame([team_cross[k] for k in sorted(team_cross)])
    tc=tc.drop(columns=["dataset_independent"])
    pc=pd.DataFrame([player_cross[k] for k in sorted(player_cross)])

    for source in SOURCES:
        t=tc[tc.source==source]
        p=pc[pc.source==source]
        s=dict(teams=rate((t.mapping_status=="mapped").sum(),len(t)),
               distinct_canonical_teams=int(t.canonical_id.dropna().nunique()),
               unmatched_teams=t.loc[t.mapping_status!="mapped","vendor_name"].tolist())
        if len(p):
            s["players"]=player_stats(p)
            if source=="evolving_hockey":
                for role in ("skater","goalie"): s[role+"s"]=player_stats(p[p.player_role==role])
        fs=[df for k,(df,_) in frames.items() if k.startswith(source+"__")]
        allrows=pd.concat([f[["entity_type","mapping_status","team_mapping_status"]] for f in fs],ignore_index=True)
        pr=allrows[allrows.entity_type=="player"]
        er=allrows[allrows.entity_type!="league"]
        s["player_rows"]=rate((pr.mapping_status=="mapped").sum(),len(pr))
        s["team_rows"]=rate((er.team_mapping_status=="mapped").sum(),len(er))
        if source=="kenpom":
            s["in_closing_lines"]=int(t.in_closing_lines.fillna(False).astype(bool).sum())
            s["in_ncaab_physicality"]=int(t.in_ncaab_physicality.fillna(False).astype(bool).sum())
            s["canonical_collisions"]=int(t.canonical_id.dropna().duplicated().sum())
        stats[source]=s

    summary=dict(as_of_date=day,qualifies_for_target_date_ge=next_day,
        validation=dict(files=sum(len(r["files"]) for r in reports.values()),
                        rows=sum(f["actual_rows"] for r in reports.values() for f in r["files"]),
                        sources={s:r["status"] for s,r in reports.items()}),
        references=dict(NBA=nba_used,NHL=nhl_used,NFL=nfl_used,NCAAB=cbb_used),
        stats=stats,outputs={})

    overrides={s:dict(path=r["path"],original_path=r["overrides_path"])
               for s,r in reports.items() if "overrides_path" in r}
    if overrides: summary["validation"]["directory_overrides"]=overrides

    outputs=dict(frames)
    outputs[f"crosswalk_teams_{day}.parquet"]=(tc,{})
    outputs[f"crosswalk_players_{day}.parquet"]=(pc,{})
    for k,(df,_) in outputs.items():
        summary["outputs"][k]=dict(rows=int(len(df)),columns=int(len(df.columns)))
    if dry_run: return summary,outputs

    dest.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix=f".{day}-",dir=dest.parent))
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
        for k,(df,colmap) in outputs.items():
            table=pa.Table.from_pandas(df,preserve_index=False)
            md=dict(table.schema.metadata or {})
            md[b"vendor_columns"]=json.dumps(colmap,ensure_ascii=False,sort_keys=True).encode()
            md[b"percentage_units"]=b"percentage points; 53.9% = 53.9"
            table=table.replace_schema_metadata(md)
            pq.write_table(table,stage/k,compression="zstd")
            summary["outputs"][k]["sha256"]=sha256(stage/k)
        tc.to_csv(stage/f"crosswalk_teams_{day}.csv",index=False)
        pc.to_csv(stage/f"crosswalk_players_{day}.csv",index=False)
        (stage/"validation.json").write_text(json.dumps(dict(partitions=list(reports.values())),indent=2,sort_keys=True)+"\n")
        (stage/"summary.json").write_text(json.dumps(summary,indent=2,sort_keys=True,ensure_ascii=False)+"\n")
        if dest.exists(): raise FileExistsError(str(dest))
        os.rename(stage,dest)
    except Exception:
        shutil.rmtree(stage,ignore_errors=True)
        raise
    return summary,outputs

_GRADE_CACHE={}
def is_grade_column(raw,h):
    key=(id(raw),h)
    if key not in _GRADE_CACHE:
        vals=[str(r[h]).strip() for r in raw if not is_missing(r[h])]
        _GRADE_CACHE[key]=bool(vals) and all(re.fullmatch(r"[A-F][+-]?",v) for v in vals)
    return _GRADE_CACHE[key]

def player_stats(p):
    # Unique vendor players; traded players may have several team rows.
    groups=defaultdict(list)
    for r in p.to_dict("records"):
        k=r["vendor_entity_id"] or player_name(r["vendor_name"])
        groups[k].append(r)
    matched=0; primary=0; unmatched=[]
    for k,rs in sorted(groups.items()):
        ids={r["canonical_id"] for r in rs if r["mapping_status"]=="mapped"}
        if len(ids)==1 and all(r["mapping_status"]=="mapped" for r in rs):
            matched+=1
            if any(r["in_primary_features"] for r in rs): primary+=1
        else:
            unmatched.append(dict(name=rs[0]["vendor_name"],teams="/".join(sorted({r["vendor_team"] for r in rs})),
                                  status=",".join(sorted({r["mapping_status"] for r in rs})),
                                  candidates="|".join(sorted({r["candidate_ids"] for r in rs if r["candidate_ids"]}))))
    return dict(**rate(matched,len(groups)),in_primary_features=primary,unmatched=unmatched,
                methods=dict(sorted(Counter(p.match_method).items())))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--date",required=True)
    ap.add_argument("--root",type=Path,default=ROOT)
    ap.add_argument("--dry-run",action="store_true")
    a=ap.parse_args()
    summary,_=build(a.date,a.root,dry_run=a.dry_run)
    print(json.dumps(summary,indent=2,ensure_ascii=False))
    gc.collect()

if __name__=="__main__":
    main()
