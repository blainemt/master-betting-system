from build import *
from concurrent.futures import ThreadPoolExecutor

start=int(datetime(2026,12,28,tzinfo=PT).timestamp())
fills=pages(f"/portfolio/fills?limit=200&min_ts={start}","fills")
orders=pages(f"/portfolio/orders?limit=200&min_ts={start}","orders")
initial=json.load(open(D/"initial_account.json"))
old={f["fill_id"] for f in initial["fills"]}
new=[f for f in fills if f["fill_id"] not in old]
ledger=[]
for line in open(B/"data/real_kalshi_combos.jsonl"):
 if "D28_EVE_" in line:
  j=json.loads(line)
  if str(j.get("ticket","")).startswith("D28_EVE_"):ledger.append(j)

F=injury_map()
out=[]; issues=[]; seenfills=set(); receipts={}
for st in SETS:
 for t in TIERS:
  label=f"D28_EVE_{st}_{t}X"
  receipts[label]=json.load(open(B/"data/real_bets"/f"2026-12-28_{label}.json"))

with ThreadPoolExecutor(15) as ex:
 markets=dict(zip(receipts,ex.map(lambda r:get("/markets/"+r["ticker"])["market"],receipts.values())))

for label,r in receipts.items():
 st=label.split("_")[2]
 ls=r["legs"]; mt=r["ticker"]
 fs=[f for f in new if (f.get("ticker") or f.get("market_ticker"))==mt]
 for f in fs:seenfills.add(f["fill_id"])
 o=[o for o in orders if o.get("order_id")==r.get("order_id")]
 cost=sum(float(f["count_fp"])*float(f["yes_price_dollars"])+float(f.get("fee_cost") or 0) for f in fs)
 payout=sum(float(f["count_fp"]) for f in fs)
 selected={(x["market_ticker"],x["side"]) for x in markets[label].get("mve_selected_legs",[])}
 local={(l["ticker"],l["side"]) for l in ls}
 if not fs:issues.append(label+" no fill")
 if not o or o[0].get("status")!="executed":issues.append(label+" order not executed")
 if selected!=local:issues.append(label+" leg mismatch")
 if abs(cost-float(r["stake"]))>.002:issues.append(label+" stake mismatch")
 lg=[x for x in ledger if x.get("ticket")==label]
 if len(lg)!=1 or lg[0].get("event")!="combo_fill":issues.append(label+" ledger mismatch")
 for l in ls:
  t=l["ticker"];se=fp.series_of(t)
  if not re.match(r"^KX(NBA|NFL|NHL)",t):issues.append(label+" invalid sport "+t)
  if l["side_ask"]<(.85 if st=="85" else .9)-1e-9:issues.append(label+" low price "+t)
  if st=="85" and l["side_ask"]>.95+1e-9:issues.append(label+" high 85 price "+t)
  if se not in fp.TEAM_BOOSTER_SERIES and se not in fp.MONEYLINE_SERIES:
   if "PROT" not in se or l["side"]!="yes" or fp.PROTECTED_RULE_TEXT not in l.get("rules_secondary",""):
    issues.append(label+" unprotected "+t)
   if (l["sport"],norm(l.get("player"))) in F:issues.append(label+" injury "+t)
 ph=collections.Counter(l["phase"] for l in ls)
 if not ph["live"] or not ph["pregame"]:issues.append(label+" missing phase")
 out.append(dict(label=label,stake=round(cost,4),payout=round(payout,2),multiple=round(payout/cost,2),
  gross_multiple=r.get("fill_multiple"),legs=len(ls),live=ph["live"],pregame=ph["pregame"],
  avg=round(sum(l["side_ask"] for l in ls)/len(ls),4),min=min(l["side_ask"] for l in ls),
  sports=sorted({l["sport"] for l in ls}),ticker=mt))

bal=get("/portfolio/balance")
report=dict(tickets=out,total=round(sum(x["stake"] for x in out),4),balance_before=initial["balance"]["balance_dollars"],
 balance_after=bal["balance_dollars"],balance_breakdown=bal.get("balance_breakdown"),new_fills=len(new),
 unmatched_fills=len(new)-len(seenfills),ledger_rows=len(ledger),issues=issues)
json.dump(report,open(D/"final_report.json","w"),indent=1)
for x in out:
 print(x["label"], "| $%.2f -> $%.2f | %.2fx | %d legs (%d live/%d pregame) | avg %.1f%% | min %.2f" % (
 x["stake"],x["payout"],x["multiple"],x["legs"],x["live"],x["pregame"],x["avg"]*100,x["min"]))
print({k:v for k,v in report.items() if k!="tickets"})
for a,b in (("90A","90B"),("90A","85"),("90B","85")):
 print("overlap",a,b,[len({(l["ticker"],l["side"]) for l in receipts[f"D28_EVE_{a}_{t}X"]["legs"]} & {(l["ticker"],l["side"]) for l in receipts[f"D28_EVE_{b}_{t}X"]["legs"]}) for t in TIERS])
