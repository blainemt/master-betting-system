import os,sys,time,json,glob,subprocess
base='/workspace/master-betting/research/live_snipe/'
sys.path.insert(0,base+'dec29_live80')

def alive(pid):
 try:
  cmd=open(f'/proc/{pid}/cmdline','rb').read().decode(errors='replace')
  return 'sequence.py' in cmd
 except FileNotFoundError:
  return False

while alive(710123):
 time.sleep(2)

def missing(prefix):
 out=[]
 for t in (50,100,250,500,1000):
  p=f'/workspace/master-betting/data/real_bets/2026-12-29_{prefix}_{t}X.json'
  if not os.path.exists(p) or not json.load(open(p)).get('placed'):
   out.append(str(t))
 return out

def pending():
 return [p for p in glob.glob(base+'dec29_live*/pending_*.json')
         if json.load(open(p)).get('state') in ('accepting','accepted_unverified')]

for prefix,folder in [('D29_LIVE','dec29_live'),('D29_LIVE80','dec29_live80')]:
 m=missing(prefix)
 if not m:continue
 if pending():raise SystemExit('Unresolved pending acceptance '+str(pending()))
 d=base+folder
 with open(d+'/finish_missing.log','a') as f:
  subprocess.run([sys.executable,'-u','fetch.py'],cwd=d,stdout=f,stderr=subprocess.STDOUT)
  if pending():raise SystemExit('Unresolved pending acceptance '+str(pending()))
  subprocess.run([sys.executable,'-u','runlive.py']+m,cwd=d,stdout=f,stderr=subprocess.STDOUT)
print('DONE',missing('D29_LIVE'),missing('D29_LIVE80'),pending(),flush=True)
