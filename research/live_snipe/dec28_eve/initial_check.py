from common import *

bal = get("/portfolio/balance")
start = int(datetime(2026,28-16,28,tzinfo=PT).timestamp()) if False else int(datetime(2026,12,28,tzinfo=PT).timestamp())
fills = pages(f"/portfolio/fills?limit=200&min_ts={start}", "fills")
orders = pages(f"/portfolio/orders?limit=200&min_ts={start}", "orders")
json.dump({"balance":bal,"fills":fills,"orders":orders,"at":datetime.now(PT).isoformat()},open(D/"initial_account.json","w"))
print("balance",bal)
print("fills",len(fills),"orders",len(orders))
known=set()
for f in glob.glob(str(B/"data/real_bets/2026-12-28*.json")):
 d=json.load(open(f))
 known.add(d.get("order_id"))
for o in orders:
 print("order",o.get("created_time"),o.get("status"),o.get("ticker"),o.get("order_id") in known,o.get("fill_count_fp"),o.get("client_order_id"))
for f in fills:
 if f.get("order_id") not in known:
  print("unknown fill", {k:f.get(k) for k in ("created_time","ticker","order_id","action","side","count_fp","yes_price_dollars")})
print("local eve",glob.glob(str(B/"data/real_bets/*D28_EVE*")))
print("jsonl eve",sum("D28_EVE_" in l for l in open(B/"data/real_kalshi_combos.jsonl")))
d=json.load(open(B/"data/prewarm_pool/placer_compat_pool.json"))
L=d["legs"] if isinstance(d,dict) else d
print("pool",len(L),list(d.keys()) if isinstance(d,dict) else "")
print(json.dumps(L[0],indent=1)[:3500])
cnt=collections.Counter()
prods=collections.defaultdict(lambda:1)
for l in L:
 k=(l.get("sport"),l.get("phase"),l.get("game_key"),l.get("kind"))
 cnt[k]+=1
 if l.get("side_ask",0)>=.9: prods[(l.get("phase"),l.get("game_key"))] /= l["side_ask"]
for k,v in sorted(cnt.items(),key=str): print(k,v)
print("90+ products", {str(k):round(v,2) for k,v in prods.items()})
