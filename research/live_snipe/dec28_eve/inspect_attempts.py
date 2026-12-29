from common import *
initial=json.load(open(D/"initial_account.json"))
known={f["fill_id"] for f in initial["fills"]}
start=int(datetime(2026,12,28,tzinfo=PT).timestamp())
fills=pages(f"/portfolio/fills?limit=200&min_ts={start}","fills")
orders=pages(f"/portfolio/orders?limit=200&min_ts={start}","orders")
new=[f for f in fills if f["fill_id"] not in known]
print("balance",get("/portfolio/balance").get("balance_dollars"),"new fills",len(new),"orders",len(orders))
json.dump({"new_fills":new,"orders":orders},open(D/"reconcile.json","w"))
for p in sorted(D.glob("attempt_*.json")):
 r=json.load(open(p))
 mt=r.get("market_ticker")
 print(r["label"],r.get("decision"),"accept",r.get("accept_status"),r.get("accept_body"),"quote",r.get("quote_multiple"),"local fills",len(r.get("fills") or []),"new",sum(f.get("ticker")==mt or f.get("market_ticker")==mt for f in new),"errors",{k:r[k] for k in ("collection_error","rfq_error") if k in r})
