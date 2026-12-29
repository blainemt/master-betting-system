from pathlib import Path
p=Path("/workspace/master-betting/research/live_snipe/dec28_eve/execute.py")
s=p.read_text()
add=r'''
import scripts.place_combo as pc
REASON="standing rule Dec 27 2026: fill at best available RFQ payout when quotes cap below tier"
orig_build=pc.build_combo_fill_row
orig_append=pc.append_combo_row

def mark_under(row):
 row=dict(row)
 under=bool(row.get("under_target"))
 try:
  if pc._receipt_under_target_details(row):under=True
 except Exception:pass
 if under:
  row["allow_under_target"]=True
  row["override_reason"]=REASON
  row["allow_under_target_reason"]=REASON
 return row

def build_logged(*a,**kw):
 with lock:
  return mark_under(orig_build(*a,**kw))

def append_logged(row,*a,**kw):
 return orig_append(mark_under(row),*a,**kw)

pc.build_combo_fill_row=build_logged
pc.append_combo_row=append_logged

# Persist placement results immediately and prevent two tickets from buying the same combo.
orig_place=fp.place_rung_live
orig_create=fp.create_collection_resolving
used_markets={}

def unique_create(transport,legs,*a,**kw):
 result=orig_create(transport,legs,*a,**kw)
 status,body,_,_=result
 if status==200:
  mt=body.get("market_ticker")
  with lock:
   duplicate=mt in used_markets
   if not duplicate:used_markets[mt]=True
  if duplicate:
   return 409,{"error":{"code":"local_duplicate_combo","message":"same combo already used in this run"}},result[2],result[3]
 return result

def persisted_place(transport,res,*a,**kw):
 # Never accept a ticket that lost either of its two required phases.
 phases={l.get("phase") for l in res["legs"]}
 if phases!={"live","pregame"}:
  res["decision"]="refused_missing_live_or_pregame"
  return res
 try:
  return orig_place(transport,res,*a,**kw)
 finally:
  (D/("attempt_"+res["label"]+".json")).write_text(json.dumps(res,default=str))

fp.create_collection_resolving=unique_create
fp.place_rung_live=persisted_place
'''
s=s.replace('if __name__=="__main__":',add + chr(10) + 'if __name__=="__main__":')
p.write_text(s)
