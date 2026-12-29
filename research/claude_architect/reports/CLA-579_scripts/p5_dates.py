"""CLA-579 P5: date-cluster SEs and drop-one-date robustness for the band-FE U0 contrasts."""
from collections import Counter
from common579 import *

rows = load(OUT + "rows579.jsonl")
L = [r for r in rows if 0.80 <= r["a"] < 0.99]
for r in L:
    r["r"] = r["y"] - r["a"]
PR = [x for x in L if x["cls"] != "game_line"]

def reg(v, fe, cl):
    X = [[x["tier"] == "U0", x["tier"] == "T1_29"] for x in v]
    Xd, yd = fe_demean_matrix(X, [x["r"] for x in v], [fe(x) for x in v])
    return ols_cluster(Xd, yd, [cl(x) for x in v], ["U0", "T1_29"])["U0"]
fe = lambda x: x["d"] + x["sp"] + x["cls"] + x["bd"]
res = {}
for name, v in (("props_all", PR), ("props_nba", [x for x in PR if x["sp"] == "nba"]),
                ("nc_all", [x for x in PR if x["cls"] == "prop_no_ceiling"])):
    u0d = Counter(x["d"] for x in v if x["tier"] == "U0")
    res[name] = {"game_cluster": reg(v, fe, lambda x: x["gk"]), "date_cluster": reg(v, fe, lambda x: x["d"]),
                 "u0_dates": len(u0d), "top_u0_date": u0d.most_common(1)[0], "drop_one_date": {}}
    for d, _ in u0d.most_common(4):
        res[name]["drop_one_date"][d] = reg([x for x in v if x["d"] != d], fe, lambda x: x["gk"])
dump(res, "res_p5_dates.json")
print(json.dumps(res, indent=0))
