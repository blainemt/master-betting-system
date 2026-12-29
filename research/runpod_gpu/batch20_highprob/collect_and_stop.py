#!/usr/bin/env python3
import sys,time,json
from pathlib import Path
sys.path.insert(0,"/workspace/master-betting/research/runpod_gpu")
import runpod_orchestrator as o

host="194.68.245.168";port=22187;pod="wr4y8r6ql7l8jd"
dst=Path("/workspace/master-betting/research/runpod_gpu/batch20_highprob_out/transfer")
deadline=time.time()+3.5*3600
while time.time()<deadline:
 try:
  r=o.ssh_run(o.DEFAULT_KEY,host,port,"cat /root/batch20/transfer_exit_code 2>/dev/null || true",timeout=40)
  code=(r.stdout or "").strip()
  if code:
   print("transfer exit",code,flush=True)
   if code=="0":
    o.download(o.DEFAULT_KEY,host,port,"/root/batch20/transfer",str(dst))
    if not (dst/"DONE").exists():raise RuntimeError("download incomplete")
    print("downloaded",flush=True)
   else:
    log=o.ssh_run(o.DEFAULT_KEY,host,port,"tail -n 100 /root/batch20/transfer.log",timeout=40)
    dst.mkdir(parents=True,exist_ok=True)
    (dst/"failure.log").write_text(log.stdout or "")
   # Stop only this new pod; retain its disk.
   s=o.ssh_run(o.DEFAULT_KEY,host,port,f"runpodctl stop pod {pod}",timeout=60)
   print("stop rc",s.returncode,(s.stdout or "")[-500:],(s.stderr or "")[-500:],flush=True)
   break
 except Exception as e:
  print(type(e).__name__,str(e),flush=True)
 time.sleep(20)
