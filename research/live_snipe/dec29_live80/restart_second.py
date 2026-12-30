import os,signal,json,glob,subprocess,time
parent,child=710123,719612

def builders():
 out=subprocess.run(['ps','-o','pid=,args=','--ppid',str(child)],capture_output=True,text=True).stdout
 return [int(l.split()[0]) for l in out.splitlines() if 'build_full.py' in l]

for i in range(400):
 if not os.path.exists(f'/proc/{child}'):raise SystemExit('ended')
 if not builders():
  time.sleep(.2);continue
 os.kill(parent,signal.SIGSTOP);os.kill(child,signal.SIGSTOP)
 try:
  bs=builders()
  pending=[p for p in glob.glob('/workspace/master-betting/research/live_snipe/dec29_live80/pending_*.json')
           if json.load(open(p)).get('state') in ('accepting','accepted_unverified')]
  if bs and not pending:
   os.kill(child,signal.SIGKILL)
   for b in bs:
    try:os.kill(b,signal.SIGTERM)
    except ProcessLookupError:pass
   print('stopped safely during rebuild')
   break
 finally:
  try:os.kill(child,signal.SIGCONT)
  except ProcessLookupError:pass
  os.kill(parent,signal.SIGCONT)
