"""Robustness: Jacksonville is JAC in game codes but JAX in the team column, and Tennessee has no player leg.

Re-run the flags with game codes patched (JAC -> JAX) and TEN added to the code table; count changed flags
and re-compute the primary cell. Prints only.
"""
import copy

import cla367_lib as L

rows = L.load()
base, _ = L.add_flags(rows)
patched = copy.deepcopy(rows)
n_patch = 0
for r in patched:
    if r["sport"] == "NFL" and "JAC" in r["game"].split(":", 1)[1][7:]:
        head, code = r["game"].split(":", 1)
        r["game"] = head + ":" + code[:7] + code[7:].replace("JAC", "JAX")
        n_patch += 1
codes = L.team_codes(patched)
codes["NFL"].add("TEN")
alt, stats = L.add_flags(patched, codes)
print("rows with patched game code:", n_patch, "parse stats:", sorted(stats.items()))
keys = ["D1", "D2", "D3", "D4", "D5", "D6", "D8", "cnt_team_any", "n_team_prev"]
bm = dict((r["kalshi_ticker"], r) for r in base)
for k in keys:
    ch = [r for r in alt if bm[r["kalshi_ticker"]][k] != r[k]]
    print("changed", k, len(ch), "of", len(alt),
          "| player_yes:", sum(1 for r in ch if r["leg_type"] == "player_yes"))
for name, data in (("base", base), ("alias-fixed", alt)):
    sel = [r for r in data if r["leg_type"] == "player_yes" and r["D1"] == 1 and r["split"] != "train"]
    m = L.mean_t([r["profit"] for r in sel], [r["game"] for r in sel], [r["date"] for r in sel])
    allr = [r for r in data if r["leg_type"] == "player_yes" and r["split"] != "train"]
    d = L.diff_t([r["profit"] for r in allr], [r["D1"] for r in allr], [r["game"] for r in allr],
                 [r["date"] for r in allr])
    print("%-12s D1 yes locked n=%d profit=%+.4f t=%+.2f | diff=%+.4f t=%+.2f" % (
        name, m["n"], m["mean"], m["t"], d["mean"], d["t"]))
