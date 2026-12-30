import json,os,sys,time,concurrent.futures as cf,subprocess
base='/workspace/master-betting/research/live_snipe/'
sys.path.insert(0,base+'dec29_live80')
from fetch import markets
import requests

def running(pid,name):
 try:return name in open(f'/proc/{pid}/cmdline','rb').read().decode(errors='replace')
 except FileNotFoundError:return False

while running(720183,'finish_missing.py'):
 start=time.time()
 try:
  pools={}
  for folder in ('dec29_live','dec29_live80'):
   try:pools[folder]=json.load(open(base+folder+'/pool_markets.json'))
   except Exception:pools[folder]={}
  series=sorted(set().union(*[set(p) for p in pools.values()]))
  with cf.ThreadPoolExecutor(12) as ex:
   result=dict(ex.map(markets,series))
  for folder,old in pools.items():
   new=dict(old)
   for s,ms in result.items():
    # Preserve prior entries on empty responses; selected legs are always rechecked individually.
    if ms:new[s]=ms
   path=base+folder+'/pool_markets.json'
   tmp=path+f'.{os.getpid()}.tmp'
   with open(tmp,'w') as f:json.dump(new,f)
   os.replace(tmp,path)
  print('refreshed',round(time.time()-start,1),sum(len(v) for v in result.values()),flush=True)
 except Exception as e:
  print('refresh error',repr(e),flush=True)
 time.sleep(8)
