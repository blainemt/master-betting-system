import json, collections, re
rows=[json.loads(l) for l in open("research/ops/redteam/leg_grades_latest.jsonl")]
def date_of(t):
    m=re.search(r"-(\d\d)([A-Z]{3})(\d\d)", t)
    if not m: return "?"
    mon={"JAN":1,"FEB":2,"MAR":3,"APR":4,"MAY":5,"JUN":6,"JUL":7,"AUG":8,"SEP":9,"OCT":10,"NOV":11,"DEC":12}[m.group(2)]
    return f"20{m.group(1)}-{mon:02d}-{int(m.group(3)):02d}"
# per ticket placed recently
for r in rows:
    ds=collections.Counter(date_of(L["market_ticker"]) for L in r["legs"])
    d=ds.most_common(1)[0][0]
    if d < "2026-12-27": continue
    legs=r["legs"]
    nomodel=[L for L in legs if L.get("model_p") is None]
    below=[L for L in legs if L.get("model_p") is not None and L["model_p"]<0.85]
    lt_ask=[L for L in legs if L.get("model_p") is not None and L.get("side_ask") is not None and L["model_p"]<L["side_ask"]]
    asklow=[L for L in legs if L.get("side_ask") is not None and L["side_ask"]<0.85]
    askhi=[L for L in legs if L.get("side_ask") is not None and L["side_ask"]>0.95]
    nonprot_props=[L for L in legs if re.search(r"(PTS|REB|AST|3PM|PRA|SHOTS|SOG|POINTS|THREES|BLK|STL)", L["series"] or "") and "PROT" not in (L["series"] or "")]
    sports=collections.Counter(L.get("sport") or L.get("sport_from_series") for L in legs)
    print(d, r.get("tag"), "res=",r.get("ticket_result"), "n=",len(legs), "miss=",r["n_miss"], "nomodel=",len(nomodel), "mp<.85=",len(below), "mp<ask=",len(lt_ask), "ask<.85=",len(asklow), "ask>.95=",len(askhi), "nonprot_prop=",len(nonprot_props), dict(sports))
