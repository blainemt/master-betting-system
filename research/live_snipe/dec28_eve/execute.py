from common import *
import fcntl, threading
from concurrent.futures import ThreadPoolExecutor

SETS=("90A","90B","85")
TIERS=(50,100,250,500,1000)

mode=sys.argv[1] if len(sys.argv)>1 else "dry"
sets=sys.argv[2].split(",") if len(sys.argv)>2 else list(SETS)
tiers=[int(x) for x in sys.argv[3].split(",")] if len(sys.argv)>3 else list(TIERS)
if mode not in ("dry","live"):raise SystemExit("bad mode")

lock=threading.RLock()
original_log=fp.log_fill
def serial_log(*a,**kw):
 with lock:return original_log(*a,**kw)
fp.log_fill=serial_log

def validate():
 for st in sets:
  for t in tiers:
   ls=json.load(open(D/f"{st}_{t}.json"))
   assert len(ls)>=2
   phases={l["phase"] for l in ls}
   assert phases=={"live","pregame"},(st,t,phases)
   assert len({l["ticker"] for l in ls})==len(ls)
   for l in ls:
    assert re.match(r"^KX(NBA|NFL|NHL)",l["ticker"]),(l["ticker"])
    assert l["sport"] in ("NBA","NFL","NHL")
    a=l["side_ask"]
    assert a>=(.85 if st=="85" else .90)-1e-9
    if st=="85":assert a<=.95+1e-9
    se=fp.series_of(l["ticker"])
    if se not in fp.TEAM_BOOSTER_SERIES and se not in fp.MONEYLINE_SERIES:
     assert "PROT" in se and l["side"]=="yes" and fp.PROTECTED_RULE_TEXT in l.get("rules_secondary",""),l["ticker"]

def duplicate_check(labels):
 existing=[]
 for label in labels:
  if (B/"data/real_bets"/f"2026-12-28_{label}.json").exists():
   existing.append(label)
 with open(B/"data/real_kalshi_combos.jsonl") as f:
  for line in f:
   if "D28_EVE_" in line:
    try:j=json.loads(line)
    except Exception:continue
    if j.get("ticket") in labels:existing.append(j.get("ticket"))
 if existing:raise RuntimeError("Existing tickets: "+str(sorted(set(existing))))

def run_set(st):
 args=[ "--rungs",*[f"{t}={D/f'{st}_{t}.json'}" for t in tiers],
  "--ladder",",".join(map(str,tiers)),"--label",f"D28_EVE_{st}",
  "--stake","5","--min-price",".85" if st=="85" else ".90",
  "--max-price",".95" if st=="85" else ".99","--max-spread",".05",
  "--late-slate","off","--shared-leg-cap","0","--min-fill-ratio","0",
  "--budget-s","180","--workers","24","--slate-date","2026-12-28",
  "--out",str(D/f"{mode}_{st}_{int(time.time())}.json")]
 if mode=="live":
  args += ["--live","--confirm-live","PLACE"]
 else:
  args += ["--receipt-dir",str(D/"dry_receipts")]
 summary=fp.run(fp.build_parser().parse_args(args))
 print("SET",st,summary["mode"],summary["timing"],"fetch_errors",len(summary["fetch_errors"]),flush=True)
 for r in summary["rungs"]:
  pa=r.get("prebet_audit") or {}
  print(r["label"],"legs",r["n_legs"],"dropped",len(r["dropped"]),
   "collection_dropped",len(r.get("collection_dropped") or []),
   "posted",r.get("posted_mult"),"quote",r.get("quote_multiple"),
   "audit",pa.get("verdict"),pa.get("standing_rules"),pa.get("receipt_ok"),
   "->",r.get("decision"),"logging",r.get("logging"),r.get("logging_error",""),
   "errors",{k:r[k] for k in ("collection_error","rfq_error","accept_status") if k in r and k!="accept_status"},flush=True)
  for x in r["dropped"][:8]:print(" dropped:",x,flush=True)
 return summary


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

if __name__=="__main__":
 validate()
 with open(D/"execution.lock","w") as lf:
  fcntl.flock(lf,fcntl.LOCK_EX|fcntl.LOCK_NB)
  if mode=="live":
   labels=[f"D28_EVE_{st}_{t}X" for st in sets for t in tiers]
   duplicate_check(labels)
   bal=get("/portfolio/balance")
   print("balance before",bal.get("balance_dollars"),flush=True)
   cash=float(bal["balance_dollars"])
   if cash<5.2*len(labels):raise RuntimeError("Insufficient balance")
   # Detect any fills created by another process since the last verification point.
   baseline=json.load(open(D/"initial_account.json"))["fills"]
   known={f["fill_id"] for f in baseline}
   for p in (B/"data/real_bets").glob("2026-12-28_*.json"):
    for f in json.load(open(p)).get("fills",[]):known.add(f.get("fill_id"))
   start=int(datetime(2026,12,28,tzinfo=PT).timestamp())
   fills=pages(f"/portfolio/fills?limit=200&min_ts={start}","fills")
   unknown=[f for f in fills if f.get("fill_id") not in known]
   if unknown:raise RuntimeError("Unknown new Kalshi fills; stopping duplicate check: "+str([(f.get("ticker"),f.get("order_id")) for f in unknown]))
   json.dump({"at":datetime.now(PT).isoformat(),"balance":bal,"labels":labels},open(D/f"before_{int(time.time())}.json","w"))
  # Import logging dependencies before parallel placement.
  import scripts.place_combo
  with ThreadPoolExecutor(max_workers=len(sets)) as ex:
   list(ex.map(run_set,sets))
