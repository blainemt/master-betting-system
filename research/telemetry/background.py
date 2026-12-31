"""Durable background queue for pregame telemetry enrichment.

The caller only freezes decision-time data and starts a detached worker. Workers are
serialized per event directory and survive the exit of short-lived placer processes.
"""
from __future__ import annotations

import fcntl
import json
import os
import subprocess
import sys
import time
import traceback
import uuid
from pathlib import Path

from .emit import REPO_ROOT, _events_dir
from .schema import now_pt_iso

def queue_dir(events_dir=None):
    return Path(_events_dir(events_dir)).resolve()/".queue"

def pending(q):
    return sorted(Path(q).glob("*.job.json"))

def _spawn(q):
    # Don't start another process while an existing worker is draining this queue.
    lock_path=q/".worker.lock"
    with open(lock_path,"a") as f:
        try:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return None
        finally:
            try:
                fcntl.flock(f,fcntl.LOCK_UN)
            except OSError:
                pass
    log=open(q/"worker.log","ab")
    try:
        env=dict(os.environ)
        env["TELEMETRY_EVENTS_DIR"]=str(q.parent)
        p=subprocess.Popen(
            [sys.executable,"-m","research.telemetry.background",str(q)],
            cwd=str(REPO_ROOT),env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=log,
            start_new_session=True,close_fds=True,shell=False,
        )
        return p
    finally:
        log.close()

def enqueue(kind,data,*,start=True):
    try:
        q=queue_dir()
        q.mkdir(parents=True,exist_ok=True)
        name=f"{time.time_ns():020d}-{os.getpid()}-{uuid.uuid4().hex[:8]}"
        doc={"kind":kind,"queued_at":now_pt_iso(),"data":data,"telemetry_agent":os.environ.get("TELEMETRY_AGENT")}
        tmp=q/(name+".tmp")
        dst=q/(name+".job.json")
        with open(tmp,"w",encoding="utf-8") as f:
            json.dump(doc,f,separators=(",",":"),default=str)
        os.replace(tmp,dst)
        if start:
            try:
                _spawn(q)
            except Exception:
                # The durable job remains available to the hourly recovery pass.
                traceback.print_exc()
        return 1
    except Exception:
        return 0

def queue_prewarm_pool(latest,markets_by_series=None,cands=(),rejected=(),drop_collapse=(),
                       inj_drop=(),include_ncaab=True):
    try:
        if not isinstance(latest,dict):
            return 0
        data=dict(latest)
        data.setdefault("generated_pt",now_pt_iso())
        if markets_by_series is not None:
            from .pool_capture import capture
            data=capture(data,markets_by_series,cands,rejected,drop_collapse,inj_drop,include_ncaab)
        return enqueue("prewarm_pool",{"latest":data})
    except Exception:
        # Preserve at least the published pool if capturing the full inputs fails.
        try:
            data=dict(latest)
            data.setdefault("generated_pt",now_pt_iso())
            return enqueue("prewarm_pool",{"latest":data})
        except Exception:
            return 0

def queue_placer_fill(full_row,legs,slate_date=None):
    try:
        if not isinstance(full_row,dict) or legs is None:
            return 0
        from .pool_capture import compact
        full={k:v for k,v in full_row.items() if k not in ("rfq_responses","all_quotes","quotes","raw")}
        if not full.get("ts_pt"):
            full["ts_pt"]=now_pt_iso()
        frozen=[]
        for l in legs:
            if isinstance(l,dict):
                c=compact(l)
                # Keep nested side information needed by the existing event builder.
                if isinstance(l.get("side_first"),dict):
                    c["side_first"]=l["side_first"]
                frozen.append(c)
        return enqueue("placer_fill",{"full_row":full,"legs":frozen,"slate_date":slate_date})
    except Exception:
        return 0

def _error(q,message):
    try:
        with open(q/"worker.log","a",encoding="utf-8") as f:
            f.write(now_pt_iso()+" "+message+"\n")
    except OSError:
        pass

def drain(q):
    q=Path(q)
    q.mkdir(parents=True,exist_ok=True)
    total=0
    while True:
        with open(q/".worker.lock","a") as lock:
            try:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                return total
            try:
                while True:
                    jobs=pending(q)
                    if not jobs:
                        break
                    p=jobs[0]
                    try:
                        doc=json.loads(p.read_text())
                        from . import hooks
                        old=os.environ.get("TELEMETRY_EVENTS_DIR")
                        old_agent=os.environ.get("TELEMETRY_AGENT")
                        os.environ["TELEMETRY_EVENTS_DIR"]=str(q.parent)
                        if "telemetry_agent" in doc:
                            if doc["telemetry_agent"]:
                                os.environ["TELEMETRY_AGENT"]=doc["telemetry_agent"]
                            else:
                                os.environ.pop("TELEMETRY_AGENT",None)
                        try:
                            if doc["kind"]=="prewarm_pool":
                                n=hooks.emit_prewarm_pool(doc["data"]["latest"])
                            elif doc["kind"]=="placer_fill":
                                d=doc["data"]
                                n=hooks.emit_placer_fill(d["full_row"],d["legs"],d.get("slate_date"))
                            else:
                                raise ValueError("unknown telemetry job: "+str(doc.get("kind")))
                        finally:
                            if old is None:
                                os.environ.pop("TELEMETRY_EVENTS_DIR",None)
                            else:
                                os.environ["TELEMETRY_EVENTS_DIR"]=old
                            if old_agent is None:
                                os.environ.pop("TELEMETRY_AGENT",None)
                            else:
                                os.environ["TELEMETRY_AGENT"]=old_agent
                        if not n:
                            raise RuntimeError("telemetry hook wrote no events")
                        total+=n
                        p.unlink()
                    except Exception:
                        _error(q,f"failed job {p.name}\n{traceback.format_exc()}")
                        try:
                            os.replace(p,p.with_name(p.name.replace(".job.json",".failed.json")))
                        except OSError:
                            pass
            finally:
                fcntl.flock(lock,fcntl.LOCK_UN)
        if not pending(q):
            return total

def recover():
    q=queue_dir()
    if q.is_dir() and pending(q):
        _spawn(q)
        return len(pending(q))
    return 0

def main():
    try:
        os.nice(10)
    except OSError:
        pass
    q=Path(sys.argv[1])
    # Bound diagnostic log growth.
    try:
        lp=q/"worker.log"
        if lp.exists() and lp.stat().st_size>2_000_000:
            with open(lp,"rb") as f:
                f.seek(-200_000,os.SEEK_END)
                tail=f.read()
            lp.write_bytes(tail)
    except OSError:
        pass
    drain(q)

if __name__=="__main__":
    main()
