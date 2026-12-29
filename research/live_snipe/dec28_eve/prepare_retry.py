from build import *
import gather, shutil

gather.sports()
gather.kalshi()
L,drops=prepare()
eligible={key(l):l for l in L}
json.dump(L,open(D/"retry_candidates.json","w"))

start=int(datetime(2026,12,28,tzinfo=PT).timestamp())
fills=pages(f"/portfolio/fills?limit=200&min_ts={start}","fills")
orders=pages(f"/portfolio/orders?limit=200&min_ts={start}","orders")

for t in (250,500,1000):
 label=f"D28_EVE_85_{t}X"
 p=D/f"attempt_{label}.json"
 r=json.load(open(p))
 mt=r["market_ticker"]
 if any((x.get("ticker") or x.get("market_ticker"))==mt for x in fills+orders):
  raise RuntimeError("Existing order or fill for "+label)
 q=get(f"/communications/quotes/{r['chosen_quote']['id']}")
 q=q.get("quote",q)
 if q.get("status")!="cancelled":raise RuntimeError("Previous quote not cancelled: "+label)
 shutil.copy2(p,D/f"cancelled_{label}.json")

 # Prefer a smaller set of lower-priced eligible legs, which makers tend to quote better.
 cand=[l for l in L if .85-1e-9<=l["side_ask"]<=.95+1e-9 and l["side_bid"]>=.84-1e-9]
 chosen=[]; logs={"live":0.0,"pregame":0.0}
 exhausted=set()
 target=t*1.35
 while fp.posted_multiplier(chosen)<target:
  phs=sorted(("live","pregame"),key=lambda ph:sum(c["phase"]==ph for c in chosen))
  picked=None
  for ph in phs:
   if ph in exhausted:continue
   def sc(l):
    ng=sum((c["sport"],c["game_key"])==(l["sport"],l["game_key"]) for c in chosen)
    yes=.25 if l["side"]=="yes" else 0
    return (l["side_ask"] + l["spread"]*2 + .008*ng - yes*.02 + .015*h(str(t)+l["ticker"]))
   for l in sorted((x for x in cand if x["phase"]==ph),key=sc):
    if compatible(l,chosen,3):
     picked=l;break
   if picked:break
   exhausted.add(ph)
  if not picked:break
  x=dict(picked);x.pop("_quality",None);chosen.append(x)
 # Ensure none of the retry tickets is identical to an earlier one.
 json.dump(chosen,open(D/f"85_{t}.json","w"))
 prev=json.load(open(D/f"cancelled_{label}.json"))
 print(label,"previous",len(prev["legs"]),"legs posted",prev["posted_mult"],"quotes",len(prev.get("quotes",[])),
       "=> retry",len(chosen),"live",sum(l["phase"]=="live" for l in chosen),
       "pre",sum(l["phase"]=="pregame" for l in chosen),"posted",round(fp.posted_multiplier(chosen),1))
