"""CLA-579 P6: NBA U0 prop contrast split by class (is S579-1 just *PROT under 96c?)."""
from common579 import *
from status_tier_v2 import within_contrast

rows = load(OUT + "shadow_status_v2_hist.jsonl")
L = [r for r in rows if 0.80 <= r["ask"] < 0.99 and r["sport"] == "nba" and r["cls"] != "game_line"]
res = {c: within_contrast([r for r in L if r["cls"] == c]) for c in ("prop_no_ceiling", "prot_floor_yes", "std_prop_yes")}
res["nba_props_ex_prot"] = within_contrast([r for r in L if r["cls"] != "prot_floor_yes"])
res["nba_props_ex_prot_under96"] = within_contrast([r for r in L if not (r["cls"] == "prot_floor_yes" and r["ask"] < 0.96)])
res["nba_props_ex_dec21"] = within_contrast([r for r in L if r["slate_date"] != "2026-12-21"])
dump(res, "res_p6_nba_split.json")
print(json.dumps(res))
