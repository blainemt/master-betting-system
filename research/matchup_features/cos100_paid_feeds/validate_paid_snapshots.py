#!/usr/bin/env python3
"""Read-only validator for Data Guardian's append-only paid-feed snapshots.
Never writes to the raw capture directory. Exit 0 = all requested sources valid,
1 = invalid snapshot, 2 = one or more requested snapshots missing.
"""
import argparse, csv, gzip, hashlib, io, json, os, re, sys
from datetime import datetime, date
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path("/workspace/master-betting/data/_guardian_paid_feeds")
SOURCES=("cleaning_the_glass","bball_index","kenpom","evolving_hockey","pff")
ET=ZoneInfo("America/New_York")
PT=ZoneInfo("America/Los_Angeles")
UTC=ZoneInfo("UTC")
SECRET_RE=re.compile(r"(?i)([?&](?:api[_-]?key|key|token|access_token|auth|password|session|sid)=)")

def first(d,*keys,default=None):
    for k in keys:
        if isinstance(d,dict) and k in d and d[k] is not None:
            return d[k]
    return default

def parse_ts(v):
    if not isinstance(v,str) or not v.strip():
        raise ValueError("missing timestamp")
    dt=datetime.fromisoformat(v.strip().replace("Z","+00:00"))
    if dt.tzinfo is None:
        raise ValueError(f"timestamp has no timezone: {v}")
    return dt

def sha256(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):
            h.update(b)
    return h.hexdigest()

def read_bytes(path):
    with open(path,"rb") as f: b=f.read()
    if str(path).endswith(".gz"): b=gzip.decompress(b)
    return b

def load_table(path):
    """Return tabular rows for CSV/TSV/JSON/JSONL/Parquet; None for raw HTML or other opaque files."""
    name=str(path).lower()
    if name.endswith(".gz"): name=name[:-3]
    if name.endswith(".parquet"):
        import pyarrow.parquet as pq
        return pq.read_table(path).to_pylist()
    if name.endswith((".csv",".tsv")):
        text=read_bytes(path).decode("utf-8-sig")
        return list(csv.DictReader(io.StringIO(text),delimiter="\t" if name.endswith(".tsv") else ","))
    if name.endswith((".jsonl",".ndjson")):
        rows=[]
        opener=gzip.open if str(path).endswith(".gz") else open
        with opener(path,"rt",encoding="utf-8-sig") as f:
            for line in f:
                if line.strip(): rows.append(json.loads(line))
        return rows
    if name.endswith(".json"):
        d=json.loads(read_bytes(path))
        if isinstance(d,list): return d
        if isinstance(d,dict):
            for k in ("rows","data","records","results"):
                if isinstance(d.get(k),list): return d[k]
    return None

def manifest_entries(m):
    """Normalize supported manifest layouts into (entry, inherited metadata)."""
    if isinstance(m,list):
        return [(e,{}) for e in m]
    if not isinstance(m,dict):
        raise ValueError("manifest must be an object or a list")
    entries=first(m,"files","captures","snapshots","entries","artifacts")
    if entries is None:
        if first(m,"path","file","filename","local_path"):
            return [(m,m)]
        raise ValueError("manifest has no files/captures/snapshots/entries list")
    if isinstance(entries,dict):
        out=[]
        for k,v in entries.items():
            if isinstance(v,dict):
                e=dict(v); e.setdefault("path",k); out.append((e,m))
            else:
                raise ValueError("manifest file mapping values must be objects")
        return out
    if not isinstance(entries,list):
        raise ValueError("manifest entries must be a list")
    out=[]
    for e in entries:
        if isinstance(e,dict) and isinstance(e.get("files"),list):
            parent=dict(m); parent.update({k:v for k,v in e.items() if k!="files"})
            for child in e["files"]:
                out.append((child,parent))
        else:
            out.append((e,m))
    return out

def normalize_entry(e,parent):
    if not isinstance(e,dict): raise ValueError("manifest entry must be an object")
    def get(*keys,default=None):
        v=first(e,*keys)
        return v if v is not None else first(parent,*keys,default=default)
    path=first(e,"path","file","filename","local_path","relative_path","raw_path")
    url=first(e,"url","source_url")
    if url is None:
        urls=first(e,"urls")
        if urls is None: urls=first(parent,"urls","url","source_url")
        if isinstance(urls,dict): url=urls.get(path)
        elif isinstance(urls,list): url=urls[0] if len(urls)==1 else urls
        else: url=urls
    rows=first(e,"row_count","data_rows","rows","n_rows","rowcount")
    if rows is None:
        rc=first(parent,"row_counts","row_count","rows")
        rows=rc.get(path) if isinstance(rc,dict) else rc
    sha=first(e,"sha256","content_sha256","hash")
    if sha is None:
        hashes=first(parent,"sha256","sha256s","hashes")
        if isinstance(hashes,dict): sha=hashes.get(path)
    return dict(path=path,url=url,row_count=rows,sha256=sha,
                captured_at_utc=get("captured_at_utc"),captured_at_pt=get("captured_at_pt"),
                dataset=first(e,"dataset","table","name",default=Path(str(path or "")).name.split(".")[0]),
                season=get("season"),vendor_asof=get("vendor_asof","provider_ts","as_of"),
                model_version=get("model_version"),filters=get("filters",default={}),
                status=first(e,"status",default="ok"),http_status=first(e,"http_status"))

SCHEMA_PATH=Path(__file__).resolve().parent/"csv_schema.json"

def dataset_name(source,filename):
    d=Path(str(filename)).name
    d=re.sub(r"\.(csv|tsv)(\.gz)?$","",d,flags=re.I)
    d=re.sub(r"__\d{8}T\d{6}Z$","",d)
    d=re.sub(r"_(?:\d{4}-\d{2}-\d{2}|\d{2}_\d{2}_\d{4})$","",d)
    if source=="kenpom": d=re.sub(r"^(defense|height|misc|offense|pointdist|summary)\d{2}$",r"\1",d)
    return d

def check_csv_schema(source,filename,path):
    """Check known vendor CSV headers and every record's width."""
    schemas=json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    ds=dataset_name(source,filename)
    expected=schemas.get(source,{}).get(ds)
    errors=[]
    text=read_bytes(path).decode("utf-8-sig")
    rows=list(csv.reader(io.StringIO(text,newline="")))
    if not rows: return ds,["empty CSV"]
    header=rows[0]
    if len(header)!=len(set(header)): errors.append("duplicate CSV headers")
    if any(not h.strip() for h in header): errors.append("blank CSV header")
    if expected is not None:
        missing=[h for h in expected if h not in header]
        if missing: errors.append("missing required columns: "+", ".join(missing))
    bad=[i for i,r in enumerate(rows[1:],start=2) if r and len(r)!=len(header)]
    if bad: errors.append(f"{len(bad)} malformed CSV records; first at record {bad[0]}")
    if expected is not None:
        identity=next((h for h in ("Player","player","TeamName","Team") if h in header),None)
        if identity:
            j=header.index(identity)
            if any(len(r)>j and not r[j].strip() for r in rows[1:] if r):
                errors.append(f"blank identity in {identity}")
    return ds,errors

# Explicit append-only corrections. Never auto-select or fall back to the original capture.
DIRECTORY_OVERRIDES={("bball_index","2026-12-30"):"2026-12-30_recapture"}

def validate_partition(root,source,day):
    root=Path(root)
    override=DIRECTORY_OVERRIDES.get((source,day))
    d=root/source/(override if override is not None else day)
    res=dict(source=source,date=day,path=str(d),status="missing",errors=[],warnings=[],files=[])
    try:
        date.fromisoformat(day)
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",day): raise ValueError()
    except ValueError:
        res["status"]="invalid"; res["errors"].append("invalid date partition"); return res
    if not d.is_dir():
        res["errors"].append("date partition does not exist"); return res
    if override is not None and (d.is_symlink() or d.parent.is_symlink()):
        res["status"]="invalid"; res["errors"].append("recapture directory must not be a symlink"); return res
    mp=d/"manifest.json"
    if not mp.exists():
        res["errors"].append("manifest.json missing")
        if any(d.iterdir()): res["status"]="invalid"
        return res
    try:
        with open(mp,encoding="utf-8") as f: m=json.load(f)
        entries=manifest_entries(m)
    except Exception as ex:
        res["status"]="invalid"; res["errors"].append(f"cannot read manifest: {ex}"); return res

    if isinstance(m,dict):
        ms=first(m,"source","vendor")
        if ms is not None and ms!=source: res["errors"].append(f"manifest source {ms!r} != {source!r}")
        md=first(m,"date","snapshot_date","capture_date_et","as_of_date")
        if md is not None and md!=day: res["errors"].append(f"manifest date {md!r} != {day!r}")
    if not entries: res["errors"].append("manifest contains no files")

    aggregate_expected=m
    if override is not None:
        res["overrides_path"]=str(root/source/day)
        if not isinstance(m,dict) or m.get("recapture_of")!=f"{source}/{day}":
            res["errors"].append(f"recapture manifest must identify recapture_of as {source}/{day}")
        if not isinstance(m,dict) or m.get("snapshot_date")!=day or m.get("source")!=source:
            res["errors"].append("recapture manifest source or snapshot_date mismatch")
        if isinstance(m,dict):
            try:
                et=parse_ts(m.get("captured_at_et"))
                utc=parse_ts(m.get("captured_at_utc"))
                if et!=utc: res["errors"].append("captured_at_et and captured_at_utc differ")
                if et.utcoffset()!=utc.astimezone(ET).utcoffset(): res["errors"].append("captured_at_et has wrong Eastern offset")
                if utc.astimezone(ET).date().isoformat()!=day:
                    res["errors"].append("capture time does not fall on the ET date partition")
            except Exception as ex:
                res["errors"].append(f"invalid recapture timestamps: {ex}")
        # The original aggregate remains append-only and still describes the original capture.
        try:
            with open(root/source/day/"manifest.json",encoding="utf-8") as f:
                aggregate_expected=json.load(f)
        except Exception as ex:
            aggregate_expected=None
            res["errors"].append(f"cannot read original manifest for recapture: {ex}")
        res["warnings"].append(f"using corrected recapture {source}/{override}; aggregate manifest refers to the original capture")

    guardian=isinstance(m,dict) and "snapshot_date" in m and "total_data_rows" in m
    aggregate=root/f"manifest_{day}.json"
    if aggregate.exists():
        try:
            with open(aggregate,encoding="utf-8") as f: a=json.load(f)
            if not isinstance(a,dict) or not isinstance(a.get("sources"),dict):
                raise ValueError("aggregate manifest has no sources object")
            if a.get("snapshot_date")!=day: res["errors"].append("aggregate manifest date mismatch")
            other=a["sources"].get(source)
            if other is None: res["errors"].append(f"aggregate manifest missing source {source}")
            elif other!=aggregate_expected: res["errors"].append("aggregate and per-source manifests differ")
        except Exception as ex:
            res["errors"].append(f"cannot validate aggregate manifest: {ex}")
    elif guardian and day=="2026-12-26":
        res["errors"].append("aggregate manifest missing for 2026-12-26")

    listed=set()
    for i,(e,parent) in enumerate(entries):
        err=lambda msg:res["errors"].append(f"entry {i}: {msg}")
        try: n=normalize_entry(e,parent)
        except Exception as ex:
            err(str(ex)); continue
        if not n["path"]:
            err("missing file path"); continue
        rel=str(n["path"])
        p=Path(rel)
        if p.is_absolute():
            try: p=p.resolve().relative_to(d.resolve())
            except ValueError:
                err(f"absolute path outside partition: {rel}"); continue
        fp=(d/p).resolve()
        try: fp.relative_to(d.resolve())
        except ValueError:
            err(f"path escapes partition: {rel}"); continue
        key=str(fp.relative_to(d.resolve()))
        if key in listed: err(f"duplicate manifest path: {key}")
        listed.add(key)
        if not fp.is_file():
            err(f"file missing: {key}"); continue
        if (d/p).is_symlink(): err(f"symlink not allowed: {key}")

        try:
            utc=parse_ts(n["captured_at_utc"]); pt=parse_ts(n["captured_at_pt"])
            if utc.utcoffset().total_seconds()!=0: err("captured_at_utc is not UTC")
            if utc!=pt: err("captured_at_utc and captured_at_pt differ")
            if pt.utcoffset()!=utc.astimezone(PT).utcoffset(): err("captured_at_pt has wrong Pacific offset")
            if utc.astimezone(ET).date().isoformat()!=day:
                err("capture time does not fall on the ET date partition")
        except Exception as ex:
            err(f"invalid capture timestamps: {ex}")

        urls=n["url"] if isinstance(n["url"],list) else [n["url"]]
        if guardian and n["url"] is None:
            # Data Guardian's published manifests omit URLs. Do not invent provenance.
            msg="manifest does not record source URLs; URL provenance unavailable"
            if msg not in res["warnings"]: res["warnings"].append(msg)
        elif not urls or any(not isinstance(u,str) or not u.startswith(("https://","http://")) for u in urls):
            err("missing or invalid source URL")
        elif any(SECRET_RE.search(u) for u in urls):
            err("source URL appears to contain credentials")

        expected=str(n["sha256"] or "").lower()
        actual=sha256(fp)
        if not re.fullmatch(r"[0-9a-f]{64}",expected): err("missing or invalid SHA256")
        elif actual!=expected: err(f"SHA256 mismatch: {key}")

        rc=n["row_count"]
        if not isinstance(rc,int) or isinstance(rc,bool) or rc<0:
            err("row_count must be a nonnegative integer")
        elif rc==0:
            err(f"zero-row capture: {key}")
        if fp.stat().st_size==0: err(f"empty file: {key}")
        if "bytes" in e and e["bytes"]!=fp.stat().st_size:
            err(f"byte count mismatch for {key}: manifest {e['bytes']}, actual {fp.stat().st_size}")
        if "row_count" in e and "data_rows" in e and e["row_count"]!=e["data_rows"]:
            err(f"conflicting row counts for {key}")
        if n["http_status"] is not None and n["http_status"]!=200:
            err(f"unsuccessful HTTP status: {n['http_status']}")
        if str(n["status"]).lower() not in ("ok","success","captured","complete","completed","200"):
            err(f"capture status is {n['status']!r}")

        actual_rows=None
        try:
            if fp.suffix.lower()==".parquet":
                import pyarrow.parquet as pq
                actual_rows=pq.ParquetFile(fp).metadata.num_rows
            elif fp.stat().st_size<=30*1024*1024:
                table=load_table(fp)
                if table is not None: actual_rows=len(table)
            else:
                res["warnings"].append(f"{key}: row-count verification skipped for large file")
            if actual_rows is not None and isinstance(rc,int) and actual_rows!=rc:
                err(f"row count mismatch for {key}: manifest {rc}, actual {actual_rows}")
            if fp.name.lower().endswith((".csv",".csv.gz")):
                ds,schema_errors=check_csv_schema(source,key,fp)
                for se in schema_errors: err(f"schema error for {key}: {se}")
                known=json.loads(SCHEMA_PATH.read_text(encoding="utf-8")).get(source,{})
                n["schema_status"]=("invalid" if schema_errors else "valid" if ds in known else "unknown_dataset")
                if ds not in known:
                    res["warnings"].append(f"{key}: no registered dataset schema")
            if fp.name.lower().endswith((".html",".htm",".html.gz",".htm.gz")):
                sample=read_bytes(fp)[:200000].decode("utf-8","ignore").lower()
                title=re.search(r"<title[^>]*>(.*?)</title>",sample,re.S)
                if title and re.search(r"log\s*in|sign\s*in|access denied|just a moment|captcha",title.group(1)):
                    err(f"HTML appears to be a login or challenge page: {key}")
        except Exception as ex:
            err(f"cannot parse {key}: {ex}")
        n["path"]=key; n["absolute_path"]=str(fp); n["actual_rows"]=actual_rows; n["actual_sha256"]=actual
        res["files"].append(n)

    actual_files=set()
    for base,dirs,files in os.walk(d,followlinks=False):
        for fn in files:
            fp=Path(base)/fn
            rel=str(fp.relative_to(d))
            if rel!="manifest.json": actual_files.add(rel)
    for extra in sorted(actual_files-listed):
        res["warnings"].append(f"unmanifested file (not usable): {extra}")
    if guardian:
        if m.get("file_count")!=len(entries): res["errors"].append("manifest file_count mismatch")
        counts=[first(e,"data_rows","row_count") for e,_ in entries if isinstance(e,dict)]
        if any(not isinstance(c,int) or isinstance(c,bool) for c in counts) or m.get("total_data_rows")!=sum(c for c in counts if isinstance(c,int)):
            res["errors"].append("manifest total_data_rows mismatch")
        for extra in sorted(actual_files-listed):
            if extra.lower().endswith(".csv"):
                res["errors"].append(f"unmanifested CSV: {extra}")
        if day=="2026-12-26":
            known=set(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")).get(source,{}))
            present={dataset_name(source,f["path"]) for f in res["files"] if f["path"].lower().endswith(".csv")}
            if known-present:
                res["errors"].append("missing required datasets: "+", ".join(sorted(known-present)))
    res["status"]="invalid" if res["errors"] else "valid"
    return res

def compare_baseline(report,baseline):
    """Detect removal or alteration of previously observed files."""
    old={}
    for r in baseline.get("partitions",[]):
        for f in r.get("files",[]):
            old[(r["source"],r["date"],f["path"])]=f.get("actual_sha256",f.get("sha256"))
    new={}
    for r in report.get("partitions",[]):
        for f in r.get("files",[]):
            new[(r["source"],r["date"],f["path"])]=f.get("actual_sha256",f.get("sha256"))
    problems=[]
    checked={(r["source"],r["date"]) for r in report.get("partitions",[])}
    for k,h in old.items():
        if (k[0],k[1]) not in checked: continue
        if k not in new: problems.append(f"previously captured file removed: {'/'.join(k)}")
        elif new[k]!=h: problems.append(f"previously captured file changed: {'/'.join(k)}")
    return problems

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root",type=Path,default=ROOT)
    ap.add_argument("--date",help="ET date YYYY-MM-DD; default: all existing partitions")
    ap.add_argument("--source",choices=SOURCES,action="append")
    ap.add_argument("--baseline",type=Path,help="previous JSON output saved elsewhere; checks append-only history")
    args=ap.parse_args()
    sources=args.source or SOURCES
    parts=[]
    for s in sources:
        sd=args.root/s
        if args.date:
            days=[args.date]
        else:
            days=sorted(p.name for p in sd.iterdir() if p.is_dir()) if sd.is_dir() else []
        if not days:
            parts.append(dict(source=s,date=None,path=str(sd),status="missing",errors=["no date partitions"],warnings=[],files=[]))
        for day in days:
            parts.append(validate_partition(args.root,s,day))
    report=dict(checked_at=datetime.now(PT).isoformat(),root=str(args.root),partitions=parts)
    if args.baseline:
        with open(args.baseline) as f: baseline=json.load(f)
        report["append_only_errors"]=compare_baseline(report,baseline)
    json.dump(report,sys.stdout,indent=2,default=str)
    sys.stdout.write("\n")
    if any(p["status"]=="invalid" for p in parts) or report.get("append_only_errors"): return 1
    if any(p["status"]=="missing" for p in parts): return 2
    return 0

if __name__=="__main__":
    sys.exit(main())
