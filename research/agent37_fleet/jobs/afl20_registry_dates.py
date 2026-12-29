import json,csv,re
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
D=F/'jobs/afl20_registry_stage'
p=D/'registry_pack.json';d=json.load(open(p))
for b in d['batches']:
 n=b['batch'];ev={}
 if b['source']:
  led=F/b['source']/'multiple_testing_ledger.csv'
  if led.exists():
   with open(led,newline='') as f:
    rd=csv.DictReader(f)
    cols=[c for c in (rd.fieldnames or []) if c in ['max_game_date','max_date','game_date','date_max']]
    vals=[]
    for r in rd:
     for c in cols:
      v=r.get(c,'')
      if re.fullmatch(r'\d{4}-\d{2}-\d{2}',v[:10] if v else ''):vals.append(v[:10])
    if cols:ev['ledger']=dict(columns=cols,rows_with_dates=len(vals),max=max(vals) if vals else None,future=sum(v>='2026-12-27' for v in vals))
 lines=[]
 for q in sorted(D.glob(f'afl{n}_*.md')):
  for i,l in enumerate(q.read_text().splitlines(),1):
   if re.search(r'(max(imum)?[ _-]*(game[ _-]*)?date|date cutoff|cutoff|cut-off)',l,re.I) and re.search(r'202[5-7]-\d\d-\d\d|Dec(ember)? 2[67]',l,re.I):
    lines.append(dict(file=q.name,line=i,text=l[:400]))
 ev['report_lines']=lines[:8]
 d['batches'][n-1]['date_evidence']=ev
 print(n,json.dumps(ev)[:1100])
json.dump(d,open(p,'w'),indent=2)
