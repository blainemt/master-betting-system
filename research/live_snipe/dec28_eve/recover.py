from common import *
import scripts.place_combo as pc

p=D/"execute.py"
s=p.read_text()
if "lock=threading.Lock()" in s:
 p.write_text(s.replace("lock=threading.Lock()","lock=threading.RLock()"))

REASON="standing rule Dec 27 2026: fill at best available RFQ payout when quotes cap below tier"
orig_build=pc.build_combo_fill_row
orig_append=pc.append_combo_row

def mark(row):
 row=dict(row)
 if row.get("under_target") or pc._receipt_under_target_details(row):
  row.update(allow_under_target=True,override_reason=REASON,allow_under_target_reason=REASON)
 return row

pc.build_combo_fill_row=lambda *a,**kw: mark(orig_build(*a,**kw))
pc.append_combo_row=lambda row,*a,**kw: orig_append(mark(row),*a,**kw)

start=int(datetime(2026,12,28,tzinfo=PT).timestamp())
fills=pages(f"/portfolio/fills?limit=200&min_ts={start}","fills")
orders=pages(f"/portfolio/orders?limit=200&min_ts={start}","orders")
rows=[]
for line in open(B/"data/real_kalshi_combos.jsonl"):
 if "D28_EVE_" in line:
  try:rows.append(json.loads(line))
  except Exception:pass

for label_path in sorted(D.glob("attempt_*.json")):
 r=json.load(open(label_path))
 label=r["label"]; mt=r.get("market_ticker")
 fs=[f for f in fills if (f.get("ticker") or f.get("market_ticker"))==mt and f.get("created_time","")>="2026-12-29T01:29:00"]
 os_=[o for o in orders if (o.get("ticker") or o.get("market_ticker"))==mt and o.get("created_time","")>="2026-12-29T01:29:00"]
 receipt=B/"data/real_bets"/f"2026-12-28_{label}.json"
 logged=[x for x in rows if x.get("ticket")==label]
 if not fs:
  print(label,"NO FILL","orders",[(o.get("status"),o.get("fill_count_fp"),o.get("remaining_count_fp")) for o in os_])
  print(" chosen quote status fields",{k:v for k,v in (r.get("chosen_quote") or {}).items() if k in ("id","status","created_ts")})
  try:
   q=get(f"/communications/quotes/{r['chosen_quote']['id']}")
   qq=q.get("quote",q)
   print(" quote", {k:v for k,v in qq.items() if k not in ("creator_id","creator_user_id","rfq_creator_id","rfq_creator_user_id","creator_subaccount")})
  except Exception as e:print("quote lookup",str(e))
  continue
 if receipt.exists() and len(logged)==1:
  print(label,"already logged");continue
 fsids={f["order_id"] for f in fs}
 r["orders"]=[o for o in os_ if o.get("order_id") in fsids]
 r["fills"]=fs
 r["placed"]=True;r["decision"]="PLACED"
 if receipt.exists() and not logged:
  saved=json.load(open(receipt))
  pc.append_combo_row(saved,path=B/"data/real_kalshi_combos.jsonl",ticket_id=label,placer=fp.PLACER_NAME)
  print(label,"appended existing receipt")
 elif not receipt.exists() and not logged:
  print(label,fp.log_fill(r,combos_path=B/"data/real_kalshi_combos.jsonl",real_bets_dir=B/"data/real_bets",slate_date="2026-12-28"),flush=True)
 else:
  print(label,"inconsistent logging",receipt.exists(),len(logged))
