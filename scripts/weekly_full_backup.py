#!/usr/bin/env python3
"""Create and verify the weekly full restore backup; queue it for Google Drive upload."""
import argparse, datetime as dt, fcntl, hashlib, json, os, re, subprocess, sys
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
PT=ZoneInfo("America/Los_Angeles")
DEST={"account":"<redacted-email>","folder_name":"Master Betting Backups",
      "folder_id":"1gy5MF30i0iEpl68AVgW5-tNHodo3r-oO"}

def atomic(p,d):
 p=Path(p);tmp=p.with_name(p.name+".tmp")
 tmp.write_text(json.dumps(d,indent=2)+"\n");os.replace(tmp,p)

def digest(p):
 h=hashlib.sha256()
 with open(p,"rb") as f:
  for b in iter(lambda:f.read(4<<20),b""):h.update(b)
 return h.hexdigest()

def verify(w,tag):
 w=Path(w)
 man=w/(tag+".BACKUP_MANIFEST.txt")
 text=man.read_text()
 if not re.search(r"^mode: full$",text,re.M):raise RuntimeError("backup is not full")
 included=[]
 section=None
 for line in text.splitlines():
  if line and not line.startswith(" "):
   section=line.strip()
  elif section in ("in_tar_dbs:","sidecars:") and line.strip():
   included.append(line.split()[0].removeprefix("./"))
 for db in ("data/master.db","data/snapshots.db"):
  if db not in included:
   raise RuntimeError("mandatory database missing: "+db)
 secret=w/"secret_hits.txt"
 if secret.exists() and secret.read_text().strip():
  raise RuntimeError("secret scan reported hits")
 files=sorted(p for p in w.iterdir() if p.is_file() and (p.name.startswith(tag+".") or p.name.startswith(tag+"-")))
 checks=[p for p in files if p.name.endswith(".sha256")]
 parts=[p for p in files if re.search(r"\.part-[^.]+$",p.name)]
 if not checks or not any(".tar." in p.name for p in parts):
  raise RuntimeError("backup archive or checksums missing")
 verified={}
 for c in checks:
  for line in c.read_text().splitlines():
   if not line.strip():continue
   m=re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$",line)
   if not m:raise RuntimeError("invalid checksum line in "+c.name)
   expected,name=m.groups()
   base=Path(name).name
   p=w/base
   if p.is_file():
    actual=digest(p)
   else:
    group=sorted((q for q in parts if re.fullmatch(re.escape(base)+r"\.part-\d+",q.name)),
                 key=lambda q:int(q.name.rsplit(".part-",1)[1]))
    if not group:raise RuntimeError("missing backup file "+base)
    h=hashlib.sha256()
    for q in group:
     with open(q,"rb") as f:
      for block in iter(lambda:f.read(4<<20),b""):h.update(block)
    actual=h.hexdigest()
   if actual!=expected.lower():raise RuntimeError("checksum mismatch: "+base)
   verified[base]=actual
 for p in parts:
  if p.name not in verified:raise RuntimeError("part without checksum: "+p.name)
 extra=[w/"REBUILD.md"] if (w/"REBUILD.md").exists() else []
 upload=[p for p in files+extra]
 return {"tag":tag,"status":"verified_pending_drive_upload",
         "verified_at_pt":dt.datetime.now(PT).isoformat(timespec="seconds"),
         "destination":DEST,"total_bytes":sum(p.stat().st_size for p in upload),
         "files":[{"path":str(p),"bytes":p.stat().st_size,
                   "sha256":verified.get(p.name) or digest(p)} for p in upload]}

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--dir",default=os.environ.get("W","/var/tmp/master-betting-backups"))
 ap.add_argument("--verify-existing",metavar="TAG")
 ap.add_argument("--mark-uploaded",metavar="TAG",help="record that every file was verified in Google Drive")
 a=ap.parse_args()
 w=Path(a.dir);w.mkdir(parents=True,exist_ok=True)
 with open(w/".weekly.lock","w") as lk:
  try:fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:
   print("weekly backup already running");return 8
  date=dt.datetime.now(PT).date().isoformat()
  tag=a.verify_existing or ("master-betting-"+date+"-full")
  try:
   if a.mark_uploaded:
    q=w/"drive_upload_queue"/(a.mark_uploaded+".json")
    d=json.loads(q.read_text())
    d["status"]="uploaded"
    d["uploaded_at_pt"]=dt.datetime.now(PT).isoformat(timespec="seconds")
    up=w/"uploaded_backups.json"
    old=json.loads(up.read_text()) if up.exists() else []
    old=[x for x in old if x.get("tag")!=a.mark_uploaded]
    old.append({"tag":a.mark_uploaded,"drive_verified":True,
                "files":[{"name":Path(x["path"]).name,"sha256":x["sha256"]} for x in d["files"]
                         if Path(x["path"]).name.startswith(a.mark_uploaded)]})
    atomic(up,old);atomic(q,d)
    latest=w/"pending_drive_upload.json"
    if latest.exists() and json.loads(latest.read_text()).get("tag")==a.mark_uploaded:
     atomic(latest,d)
    print("recorded Drive upload for "+a.mark_uploaded)
    return 0
   if not a.verify_existing:
    # Reuse a verified backup from today rather than overwriting it.
    prev=w/"pending_drive_upload.json"
    if prev.exists():
     try:d=json.loads(prev.read_text())
     except ValueError:d={}
     if d.get("tag")==tag and d.get("status") in ("verified_pending_drive_upload","uploaded"):
      print("today's full backup is already verified");return 0
    # Remove only older local weekly backups whose Drive upload was recorded and verified.
    uploaded=w/"uploaded_backups.json"
    if uploaded.exists():
     old=json.loads(uploaded.read_text())
     for rec in old:
      if rec.get("tag")!=tag and rec.get("drive_verified") is True:
       for item in rec.get("files",[]):
        p=w/Path(item["name"]).name
        if p.name==item["name"] and p.is_file() and p.name.startswith(rec["tag"]) and digest(p)==item["sha256"]:
         p.unlink()
    env=dict(os.environ,MODE="full",W=str(w),D=date,TZ="America/Los_Angeles")
    env.setdefault("ZLEVEL","3")
    r=subprocess.run(["bash",str(ROOT/"scripts/backup.sh")],cwd=ROOT,env=env)
    if r.returncode:raise RuntimeError("backup.sh exited %d"%r.returncode)
   result=verify(w,tag)
   atomic(w/"pending_drive_upload.json",result)
   queue=w/"drive_upload_queue";queue.mkdir(exist_ok=True)
   atomic(queue/(tag+".json"),result)
   print(json.dumps({"tag":tag,"status":result["status"],"files":len(result["files"]),
                     "total_bytes":result["total_bytes"],"queue":str(queue/(tag+".json"))}))
   return 0
  except Exception as e:
   atomic(w/"weekly_last_error.json",{"tag":tag,"at":dt.datetime.now(PT).isoformat(),
                                      "error":str(e),"audience":"internal Backup bot"})
   print("weekly backup failed: "+str(e),file=sys.stderr)
   return 1

if __name__=="__main__":
 raise SystemExit(main())
