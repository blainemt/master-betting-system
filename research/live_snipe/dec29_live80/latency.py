from pathlib import Path
base=Path('/workspace/master-betting/research/live_snipe')
for name in ('dec29_live','dec29_live80'):
 d=base/name
 p=d/'execlive.py';s=p.read_text()
 a=" props.INJURY_DATA={'NBA':getj('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries')}\n props.CTX=None\n"
 # Work line by line to avoid text escaping problems.
 lines=s.splitlines()
 out=[]
 for line in lines:
  if line.startswith(" props.INJURY_DATA={'NBA':getj"):
   continue
  elif line==" props.CTX=None":
   continue
  elif line==" good=[];bad=[]" and not any("__inj__" in z for z in out):
   out.append(line)
  else:
   out.append(line)
 s=chr(10).join(out)+chr(10)
 old=" with ThreadPoolExecutor(2) as ex:"
 assert old in s
 s=s.replace(old,""" inj_pool=ThreadPoolExecutor(1)
 inj_future=inj_pool.submit(getj,'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries')
 with ThreadPoolExecutor(2) as ex:""")
 old=" good=[];bad=[]"
 assert old in s
 s=s.replace(old,""" props.INJURY_DATA={'NBA':inj_future.result()}
 props.CTX=None
 inj_pool.shutdown(wait=False)
 good=[];bad=[]""")
 compile(s,str(p),'exec');p.write_text(s)

 p=d/'data.py';s=p.read_text()
 old=" r=requests.get(u,headers={'User-Agent':'Mozilla/5.0'},timeout=20)"
 lines=s.splitlines()
 found=False
 for i,line in enumerate(lines):
  if "r=requests.get(u," in line:
   lines[i]=line.replace("requests.get","SESSION.get");found=True
  if line.startswith("def getj(u):"):
   lines[i]="SESSION=requests.Session()"+chr(10)+"SESSION.mount('https://',requests.adapters.HTTPAdapter(pool_connections=8,pool_maxsize=32,max_retries=0))"+chr(10)+line
 assert found
 s=chr(10).join(lines)+chr(10)
 compile(s,str(p),'exec');p.write_text(s)
