#!/usr/bin/env python3
"""Offline normalizer scaffold for validated paid-feed snapshots.
Reads Data Guardian raw files; writes only new files under cos100_paid_feeds/normalized/.
No network access, database access, or live wiring.
"""
import argparse, json, math, os, re, sys, unicodedata
from datetime import datetime, date
from pathlib import Path
from zoneinfo import ZoneInfo

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from validate_paid_snapshots import ROOT,SOURCES,ET,validate_partition,load_table,parse_ts

LEAGUES={
 "cleaning_the_glass":("NBA",),
 "bball_index":("NBA",),
 "kenpom":("NCAAB",),
 "evolving_hockey":("NHL",),
 "pff":("NFL","NCAAF"),
}
ALIASES={
 "NBA":{"UTA":"UTAH","NOP":"NO","NYK":"NY","GSW":"GS","BRK":"BKN","PHO":"PHX","SAS":"SA","WAS":"WSH","CHO":"CHA"},
 "NFL":{"LAR":"LA","JAC":"JAX","WSH":"WAS","OAK":"LV"},
 "NHL":{"LAK":"LA","NJD":"NJ","SJS":"SJ","TBL":"TB","ARI":"ARI"},
}
# Canonical long-form output. Vendor-specific numeric columns become metric/value pairs.
REQUIRED=["source","dataset","league","season","entity_type","vendor_entity_id","entity_name",
          "canonical_id","team","metric","value","sample_n","as_of_date","captured_at_utc",
          "vendor_asof","content_sha256","model_version","filter_context","mapping_status"]

def norm(s):
    s=unicodedata.normalize("NFKD",str(s or "")).encode("ascii","ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+"," ",s).strip()

def snake(s):
    return norm(str(s or "").replace("±","_diff_")).replace(" ","_")

def pick(row,*keys):
    lookup={snake(k):v for k,v in row.items()}
    for k in keys:
        v=lookup.get(snake(k))
        if v is not None and str(v).strip()!="": return v
    return None

def numeric(v):
    if v is None or isinstance(v,bool): return None
    if isinstance(v,(int,float)):
        return float(v) if math.isfinite(float(v)) else None
    s=str(v).strip().replace(",","")
    if s.endswith("%"): s=s[:-1]
    try:
        x=float(s)
        return float(x) if math.isfinite(x) else None
    except ValueError:
        return None

def load_crosswalk(path):
    """CSV: source,league,entity_type,vendor_entity_id,vendor_name,team,canonical_id,valid_from,valid_to.
    valid_to is exclusive; blank means open-ended. Only exact, unique mappings are accepted.
    """
    import csv
    if not path: return []
    with open(path,newline="",encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def map_entity(crosswalk,source,league,etype,vid,name,team,day):
    candidates=[]
    for c in crosswalk:
        if c.get("source")!=source or c.get("league")!=league or c.get("entity_type")!=etype: continue
        if c.get("valid_from") and day<c["valid_from"]: continue
        if c.get("valid_to") and day>=c["valid_to"]: continue
        if vid and c.get("vendor_entity_id"):
            match=str(vid)==str(c["vendor_entity_id"])
        else:
            match=bool(name) and norm(name)==norm(c.get("vendor_name"))
            if match and c.get("team") and team:
                match=str(team)==str(c["team"])
        if match and c.get("canonical_id"): candidates.append(str(c["canonical_id"]))
    ids=sorted(set(candidates))
    if len(ids)==1: return ids[0],"mapped"
    return None,"ambiguous" if ids else "unmapped"

def canonical_season(source,value):
    """Harmonize winter-sport seasons: KenPom 2027 and Evolving-Hockey 26-27 -> 2026-27."""
    s=str(value).strip()
    if source=="kenpom" and re.fullmatch(r"20\d{2}",s):
        end=int(s); return f"{end-1}-{str(end)[-2:]}"
    m=re.fullmatch(r"(\d{2})-(\d{2})",s)
    if m: return f"20{m.group(1)}-{m.group(2)}"
    return s

def normalize_file(source,day,entry,crosswalk):
    table=load_table(entry["absolute_path"])
    if table is None:
        raise ValueError(f"{entry['path']}: raw format needs a vendor-specific parser; export CSV/JSON or add an adapter")
    league=str((entry.get("filters") or {}).get("league") or LEAGUES[source][0]).upper() if isinstance(entry.get("filters") or {},dict) else LEAGUES[source][0]
    if league not in LEAGUES[source]: raise ValueError(f"unsupported league {league} for {source}")
    dataset=str(entry["dataset"])
    # Give dated vendor filenames a stable identity across daily snapshots.
    dataset=re.sub(r"__\d{8}T\d{6}Z$","",dataset)
    dataset=re.sub(r"_(?:\d{4}-\d{2}-\d{2}|\d{2}_\d{2}_\d{4})$","",dataset)
    if source=="kenpom":
        dataset=re.sub(r"^(defense|height|misc|offense|pointdist|summary)\d{2}$",r"\1",dataset)
    out=[]
    identity={"id","player id","player_id","team id","team_id","pfr id","pfr_id","gsis id","gsis_id",
              "rank","rk","season","year","week","game id","game_id","jersey","number"}
    for idx,row in enumerate(table):
        if not isinstance(row,dict): raise ValueError(f"{entry['path']}: row {idx} is not an object")
        player=pick(row,"player","player_name","PlayerName","skater","goalie","name")
        team_raw=pick(row,"team","team_abbrev","TeamName","team_name","school","Tm","Team")
        team=str(team_raw).strip() if team_raw is not None else ""
        if league in ALIASES and team:
            team=ALIASES[league].get(team.upper(),team.upper())
        lineup=pick(row,"lineup","lineup_id","line","pair")
        if lineup is not None and ("lineup" in dataset.lower() or "line" in dataset.lower() or "pair" in dataset.lower()):
            etype="lineup"; name=str(lineup)
            vid=pick(row,"lineup_id") or name
        elif player is not None:
            etype="player"; name=str(player)
            vid=pick(row,"player_id","pfr_id","gsis_id","athlete_id","id")
            if vid is None and source=="bball_index":
                url=pick(row,"player_url")
                m=re.search(r"/nba/player/([^/?#]+)",str(url or ""))
                if m: vid=m.group(1)
        else:
            etype="team"; name=team
            vid=pick(row,"team_id","id")
        if not name: raise ValueError(f"{entry['path']}: row {idx} has no player, lineup, or team")
        # Cleaning the Glass league exports include a league-average reference row.
        if source=="cleaning_the_glass" and etype=="team" and norm(team_raw)=="average":
            etype="league"; name="Average"; team=""; vid=""
        vid=str(vid) if vid is not None else ""
        cid,status=map_entity(crosswalk,source,league,etype,vid,name,team,day)
        if etype=="league": cid,status=None,"reference"
        season=pick(row,"season","year") or entry.get("season")
        if season is None: raise ValueError(f"{entry['path']}: season missing; record it in the manifest")
        season=canonical_season(source,season)
        sample=numeric(pick(row,"sample_n","possessions","poss","minutes","min","mp","toi","snaps","games","g","gp"))
        context=dict(entry.get("filters") or {}) if isinstance(entry.get("filters") or {},dict) else {"filters":entry.get("filters")}
        for k in ("week","situation","strength","split","position","pos","garbage_time","off_archetype","role_line"):
            v=pick(row,k)
            if v is not None: context[k]=v
        # Preserve duplicate vendor headers? CSV cannot; manifest should specify unique headers.
        long_metric=pick(row,"metric")
        if long_metric is not None and "value" in {snake(k) for k in row}:
            metrics=[(snake(long_metric),numeric(pick(row,"value")))]
        else:
            metrics=[]
            for k,v in row.items():
                if k is None: continue
                sk=snake(k)
                if sk.replace("_"," ") in identity or sk in ("player_id","team_id","pfr_id","gsis_id","game_id","lineup_id"): continue
                val=numeric(v)
                if val is not None: metrics.append((sk,val))
        for metric,val in metrics:
            if val is None: continue
            out.append(dict(source=source,dataset=dataset,league=league,season=str(season),
                entity_type=etype,vendor_entity_id=vid,entity_name=name,canonical_id=cid,team=team,
                metric=metric,value=val,sample_n=sample,as_of_date=day,
                captured_at_utc=entry["captured_at_utc"],
                vendor_asof=None if entry.get("vendor_asof") is None else str(entry["vendor_asof"]),
                content_sha256=entry["sha256"],
                model_version=None if entry.get("model_version") is None else str(entry["model_version"]),
                filter_context=json.dumps(context,sort_keys=True,default=str),mapping_status=status))
    return out

def asof_join(rows,targets,decision_ts=None):
    """Select latest eligible snapshot per target and metric.
    targets: target_date, league, entity_type, canonical_id, start_utc, optional decision_ts.
    Strictly requires as_of_date < target_date and capture before both decision and start.
    """
    from collections import defaultdict
    index=defaultdict(list)
    for r in rows:
        if r.get("mapping_status")=="mapped" and r.get("canonical_id") is not None:
            index[(r["league"],r["entity_type"],str(r["canonical_id"]))].append(r)
    result=[]
    for t in targets:
        target=str(t["target_date"]); date.fromisoformat(target)
        start=parse_ts(t["start_utc"])
        decision=parse_ts(t.get("decision_ts") or decision_ts) if (t.get("decision_ts") or decision_ts) else start
        chosen={}
        for r in index.get((t["league"],t["entity_type"],str(t["canonical_id"])),[]):
            cap=parse_ts(r["captured_at_utc"])
            if not (r["as_of_date"]<target and cap<start and cap<=decision): continue
            key=(r["source"],r["dataset"],r["metric"],r["filter_context"])
            prev=chosen.get(key)
            if prev is None or cap>parse_ts(prev["captured_at_utc"]):
                chosen[key]=r
        for r in chosen.values():
            result.append(dict(r,target_date=target,target_event_id=t.get("event_id")))
    return result

def companion_csv(source,day,entry,entries):
    """Skip Basketball Index's positional raw JSON only if its validated CSV companion matches.
    Both raw files remain preserved and are checked by the validator.
    """
    if source!="bball_index": return None
    path=Path(entry["path"])
    if not path.name.endswith("_raw.json"): return None
    prefix=path.name[:-len("_raw.json")]
    expected=(path.parent/f"{prefix}_{day}.csv").as_posix()
    match=next((e for e in entries if e["path"]==expected),None)
    if match is None: return None
    raw=load_table(entry["absolute_path"])
    table=load_table(match["absolute_path"])
    if not isinstance(raw,list) or not isinstance(table,list) or len(raw)!=len(table):
        raise ValueError(f"{entry['path']}: raw companion does not match {expected}")
    for a,b in zip(raw,table):
        if not isinstance(a,list) or len(a)<3 or [str(a[0]),str(a[1]),str(a[2])] != [str(b.get("rank")),str(b.get("team")),str(b.get("player"))]:
            raise ValueError(f"{entry['path']}: raw companion identity mismatch with {expected}")
    return expected

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root",type=Path,default=ROOT)
    ap.add_argument("--date",required=True)
    ap.add_argument("--source",choices=SOURCES,action="append")
    ap.add_argument("--crosswalk",type=Path)
    ap.add_argument("--dry-run",action="store_true")
    args=ap.parse_args()
    crosswalk=load_crosswalk(args.crosswalk)
    failed=False
    for source in args.source or SOURCES:
        report=validate_partition(args.root,source,args.date)
        if report["status"]!="valid":
            print(json.dumps(dict(source=source,status=report["status"],errors=report["errors"])))
            failed=True; continue
        rows=[]
        skipped=[]
        for entry in report["files"]:
            companion=companion_csv(source,args.date,entry,report["files"])
            if companion:
                skipped.append(dict(path=entry["path"],normalized_from=companion))
                continue
            rows.extend(normalize_file(source,args.date,entry,crosswalk))
        keys=set()
        for r in rows:
            k=(r["source"],r["dataset"],r["league"],r["season"],r["entity_type"],
               r["vendor_entity_id"] or r["entity_name"],r["team"],r["metric"],r["filter_context"],r["captured_at_utc"])
            if k in keys: raise ValueError(f"duplicate normalized key: {k}")
            keys.add(k)
        summary=dict(source=source,date=args.date,rows=len(rows),
                     unmapped=sum(r["mapping_status"]!="mapped" for r in rows),
                     skipped_raw_companions=skipped)
        if not args.dry_run:
            import pandas as pd
            dest=HERE/"normalized"/source/args.date
            dest.mkdir(parents=True,exist_ok=True)
            stamp=datetime.now(ZoneInfo("UTC")).strftime("%Y%m%dT%H%M%S%fZ")
            path=dest/f"normalized_{stamp}.parquet"
            # Exclusive creation prevents replacement of an earlier normalized artifact.
            with open(path,"xb") as f:
                pd.DataFrame(rows,columns=REQUIRED).to_parquet(f,index=False)
            summary["output"]=str(path)
        print(json.dumps(summary))
    return 2 if failed else 0

if __name__=="__main__":
    sys.exit(main())
