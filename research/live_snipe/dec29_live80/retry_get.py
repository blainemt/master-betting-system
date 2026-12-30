from pathlib import Path
base=Path('/workspace/master-betting/research/live_snipe')
old="""def getj(u):
 r=requests.get(u,headers={'User-Agent':'Mozilla/5.0'},timeout=20)
 r.raise_for_status()
 return r.json()
"""
new="""def getj(u):
 for attempt in range(3):
  try:
   r=requests.get(u,headers={'User-Agent':'Mozilla/5.0'},timeout=20)
   r.raise_for_status()
   return r.json()
  except requests.RequestException:
   if attempt==2:raise
   time.sleep(.3*(attempt+1))
"""
for name in ('dec29_live','dec29_live80'):
 p=base/name/'data.py'
 s=p.read_text()
 assert old in s
 s=s.replace(old,new)
 compile(s,str(p),'exec')
 p.write_text(s)
 print('updated',p)
