#!/usr/bin/env python3
"""Strict point-in-time joins for normalized paid-feed snapshots (CLA-006 section 4)."""
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd

ET=ZoneInfo("America/New_York")
HERE=Path(__file__).resolve().parent

def _missing(v):
    if v is None: return True
    try: return bool(pd.isna(v))
    except (TypeError,ValueError): return False

def _id(v):
    if _missing(v): return None
    return str(v).strip() or None

def _day(v):
    if _missing(v): raise ValueError("missing date")
    if isinstance(v,datetime): return v.date().isoformat()
    if isinstance(v,date): return v.isoformat()
    s=str(v)
    if len(s)!=10: raise ValueError(f"expected YYYY-MM-DD date, got {v!r}")
    return date.fromisoformat(s).isoformat()

def _ts(v):
    if _missing(v): raise ValueError("missing timestamp")
    t=pd.Timestamp(v)
    if t.tzinfo is None: raise ValueError(f"timestamp must include timezone: {v!r}")
    return t.tz_convert("UTC")

def slate_date_et(start_utc):
    """CLA-006: games from 00:00 to 05:59 ET belong to the previous slate."""
    return (_ts(start_utc).tz_convert(ET)-pd.Timedelta(hours=6)).date().isoformat()

def load_normalized(dataset_file,before=None,root=None):
    """Load one wide dataset across dated partitions, optionally only before a target date."""
    root=Path(root) if root else HERE/"normalized"
    if Path(dataset_file).name!=dataset_file or not dataset_file.endswith(".parquet"):
        raise ValueError("dataset_file must be a parquet filename")
    cutoff=_day(before) if before is not None else None
    frames=[]
    if root.is_dir():
        for d in sorted(root.iterdir()):
            if not d.is_dir(): continue
            try: day=_day(d.name)
            except ValueError: continue
            if cutoff is not None and not day<cutoff: continue
            p=d/dataset_file
            if p.is_file(): frames.append(pd.read_parquet(p))
    return pd.concat(frames,ignore_index=True) if frames else pd.DataFrame()

def asof_join(features,targets,decision_ts=None):
    """Left-join the latest eligible snapshot to each target event and canonical entity.

    Required target columns: event_id, league, entity_type, canonical_id, start_utc.
    Optional slate_date, slate_date_et, or target_date must equal the ET slate derived
    from start_utc. Optional decision_ts and season are honored.

    Eligible snapshots require as_of_date < target slate, capture < event start,
    and capture <= decision time. Select the latest eligible snapshot per source/dataset.
    An entity absent from that snapshot is not carried forward from an older one.
    Preserve all target rows. Separate stints of the same entity in the selected
    snapshot are all returned.
    """
    f=features.copy() if isinstance(features,pd.DataFrame) else pd.DataFrame(features)
    t=targets.copy() if isinstance(targets,pd.DataFrame) else pd.DataFrame(targets)
    treq={"event_id","league","entity_type","canonical_id","start_utc"}
    if not treq.issubset(t.columns):
        raise ValueError(f"targets missing columns: {sorted(treq-set(t.columns))}")
    if f.empty and len(f.columns)==0:
        out=t.reset_index(drop=True).copy()
        out["paid_joined"]=False
        return out
    freq={"as_of_date","captured_at_utc","source","dataset","league","entity_type",
          "canonical_id","mapping_status","qualifies_for_target_date_ge"}
    if not freq.issubset(f.columns):
        raise ValueError(f"features missing columns: {sorted(freq-set(f.columns))}")

    snapshots={}
    index=defaultdict(list)
    records=f.to_dict("records")
    for i,r in enumerate(records):
        day=_day(r["as_of_date"]); cap=_ts(r["captured_at_utc"])
        eligible_from=_day(r["qualifies_for_target_date_ge"])
        cap_day=cap.tz_convert(ET).date().isoformat()
        if cap_day!=day:
            raise ValueError(f"capture date {cap_day} does not match as_of_date {day}")
        sk=(str(r["source"]),str(r["dataset"]),day,cap)
        snapshots[sk]=dict(day=day,cap=cap,eligible_from=eligible_from,
                           group=(str(r["source"]),str(r["dataset"])))
        cid=_id(r["canonical_id"])
        if r["mapping_status"]=="mapped" and cid is not None:
            index[(sk,str(r["league"]),str(r["entity_type"]),cid)].append(i)

    feature_cols=list(f.columns)
    out=[]
    for tr in t.reset_index(drop=True).to_dict("records"):
        if _id(tr["event_id"]) is None: raise ValueError("target event_id is missing")
        start=_ts(tr["start_utc"])
        target=slate_date_et(start)
        for c in ("slate_date","slate_date_et","target_date"):
            if c in tr and not _missing(tr[c]) and _day(tr[c])!=target:
                raise ValueError(f"target {c}={tr[c]!r} disagrees with ET slate {target}")
        dv=tr.get("decision_ts")
        decision=_ts(dv) if not _missing(dv) else (_ts(decision_ts) if decision_ts is not None else start)

        latest={}
        for sk,sn in snapshots.items():
            if not (sn["day"]<target and sn["eligible_from"]<=target): continue
            if not (sn["cap"]<start and sn["cap"]<=decision): continue
            g=sn["group"]
            prev=latest.get(g)
            if prev is None or (sn["day"],sn["cap"])>(snapshots[prev]["day"],snapshots[prev]["cap"]):
                latest[g]=sk

        matches=[]
        cid=_id(tr["canonical_id"])
        if cid is not None:
            for g in sorted(latest):
                for i in index.get((latest[g],str(tr["league"]),str(tr["entity_type"]),cid),[]):
                    r=records[i]
                    if "season" in tr and not _missing(tr["season"]) and "season" in r:
                        if str(tr["season"])!=str(r["season"]): continue
                    matches.append(r)
        for r in matches or [None]:
            row=dict(tr)
            row.update({"paid_"+c:(r[c] if r is not None else None) for c in feature_cols})
            row["paid_joined"]=r is not None
            out.append(row)

    cols=list(t.columns)+["paid_"+c for c in feature_cols]+["paid_joined"]
    result=pd.DataFrame(out,columns=cols)
    for c in feature_cols:
        if pd.api.types.is_numeric_dtype(f[c]) and not pd.api.types.is_bool_dtype(f[c]):
            result["paid_"+c]=pd.to_numeric(result["paid_"+c],errors="raise")
    return result

join_as_of=asof_join
