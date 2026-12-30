import os, sys, time, json, glob, subprocess
BASE='/workspace/master-betting/research/live_snipe/'
A=BASE+'dec29_live'
B=BASE+'dec29_live80'

def alive(pid):
 try:
  s=open(f'/proc/{pid}/cmdline','rb').read().decode(errors='replace')
  return 'runlive.py' in s
 except FileNotFoundError:
  return False

def pending():
 bad=[]
 for d in (A,B):
  for p in glob.glob(d+'/pending_*.json'):
   x=json.load(open(p))
   if x.get('state') in ('accepting','accepted_unverified'):
    bad.append(p)
 return bad

def missing(prefix):
 out=[]
 for t in (50,100,250,500,1000):
  p=f'/workspace/master-betting/data/real_bets/2026-12-29_{prefix}_{t}X.json'
  if not os.path.exists(p) or not json.load(open(p)).get('placed'):
   out.append(str(t))
 return out

def run(d,args,log):
 with open(d+'/'+log,'a') as f:
  p=subprocess.run([sys.executable,'-u']+args,cwd=d,stdout=f,stderr=subprocess.STDOUT)
 print('completed',d,args,'exit',p.returncode,flush=True)
 return p.returncode

pid=701407
while alive(pid):
 time.sleep(2)

for round_ in range(2):
 if pending():
  raise SystemExit('Unresolved pending acceptance: '+str(pending()))
 m=missing('D29_LIVE')
 if not m:break
 if round_==0:
  run(A,['runlive.py']+m,'run_live_retry.log')

if pending():
 raise SystemExit('Unresolved pending acceptance: '+str(pending()))

run(B,['fetch.py'],'fetch_start80.log')
for round_ in range(2):
 if pending():
  raise SystemExit('Unresolved pending acceptance: '+str(pending()))
 m=missing('D29_LIVE80')
 if not m:break
 run(B,['runlive.py']+m,'run_live80.log')
print('DONE missing',missing('D29_LIVE'),missing('D29_LIVE80'),'pending',pending(),flush=True)
