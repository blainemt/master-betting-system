import json,sys,time
sys.path.insert(0,'/tmp'); from kal import call
mk=json.load(open("raw/combo_markets.json"))
legs={}
try: legs=json.load(open("raw/leg_markets.json"))
except Exception: pass
for t,m in mk.items():
    for l in (m.get("market",{}).get("mve_selected_legs") or []):
        lt=l["market_ticker"]
        if lt in legs: continue
        s,d=call("GET",f"/trade-api/v2/markets/{lt}")
        if s==200:
            mm=d["market"]; legs[lt]={k:mm.get(k) for k in ["status","result","title","yes_sub_title","last_price_dollars","previous_price_dollars","expiration_value","close_time","event_ticker","floor_strike","custom_strike"]}
        else: legs[lt]={"err":s}
        time.sleep(0.06)
json.dump(legs,open("raw/leg_markets.json","w"),indent=1)
print(len(legs))
