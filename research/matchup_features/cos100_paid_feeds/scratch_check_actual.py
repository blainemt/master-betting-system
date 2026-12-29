
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from validate_paid_snapshots import ROOT,SOURCES,sha256,load_table
from normalize_paid_snapshots import normalize_file

for s in SOURCES:
 d=ROOT/s/"2026-12-26"
 for f in sorted(d.glob("*.csv")):
  e=dict(absolute_path=str(f),path=f.name,dataset=f.stem,filters={},season="2026-27",
         captured_at_utc="test-only",vendor_asof=None,sha256=sha256(f),model_version=None)
  try:
   rows=normalize_file(s,"2026-12-26",e,[])
   keys=set(); dup=0
   for r in rows:
    k=(r["entity_type"],r["vendor_entity_id"] or r["entity_name"],r["team"],r["metric"],r["filter_context"])
    if k in keys: dup+=1
    keys.add(k)
   print(s,f.name,"raw",len(load_table(f)),"normalized",len(rows),"duplicates",dup)
  except Exception as ex:
   print(s,f.name,"ERROR",repr(ex))
