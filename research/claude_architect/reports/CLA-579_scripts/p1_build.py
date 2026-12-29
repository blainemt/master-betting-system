"""CLA-579 P1: parity check of CLA-551 tagger + enriched per-leg rows (rows579.jsonl).

Inputs (JSONL only): CLA-551 rows551.jsonl, CLA-305 ticket_legs_rung.jsonl, CLA-234 pg234.jsonl.
All as-of features use legs/games strictly before the leg's slate date. No Dec 27+ outcome is read
(rows551 ends Dec 26; pg234 rows with sd >= 2026-12-27 are dropped on load).
"""
import importlib.util, statistics, re, datetime
from collections import defaultdict
from common579 import *

rows = load(R + "CLA-551_scripts/rows551.jsonl")
assert max(r["d"] for r in rows) <= "2026-12-26"

# ---------- Parity: execute CLA-551's (previously unexecuted) tagger ----------
spec = importlib.util.spec_from_file_location("st551", R + "CLA-551_scripts/status_tier_shadow.py")
import sys
st = importlib.util.module_from_spec(spec); sys.modules["st551"] = st; spec.loader.exec_module(st)
by_d = defaultdict(list)
for r in rows:
    by_d[r["d"]].append(r)
mism_n, mism_xs, checked = 0, 0, 0
tagged = {}
for d, cands in by_d.items():
    for row in st.tag(cands, rows, d):
        tagged[row.ticker] = row
for r in rows:
    tr = tagged.get(r["t"])
    if tr is None:
        continue
    checked += 1
    mism_n += tr.n_own != r["n_own"]
    mism_xs += tr.n_xs != r["n_xs"]
in_band = [r for r in rows if 0.80 <= r["a"] < 0.995 and r["a"] <= 0.99]
u0 = [r for r in in_band if r["n_own"] == 0]
par = {"checked": checked, "n_own_mismatch": mism_n, "n_xs_mismatch": mism_xs,
       "u0_80_99": len(u0),
       "u0_hit": round(sum(r["y"] for r in u0) / len(u0), 4),
       "u0_ask": round(sum(r["a"] for r in u0) / len(u0), 4)}
for r in in_band:
    r["r"] = r["y"] - r["a"]
par["u0_cell_raw"] = cell([dict(r, e=r["r"]) for r in u0])
print("PARITY", par)

# ---------- Enrichment ----------
for r in rows:
    p = parse_ticker(r["t"])
    r.update(thr=p["thr"], player=p["player"], fam=stat_family(r["ser"]), pbase=player_base(p["player"]))
    r["tier"] = tier(r["n_own"])

# rung position among placed unique legs of the same ladder on the same date
lad = defaultdict(list)
for r in rows:
    if r["player"] and r["thr"] is not None:
        lad[(r["d"], r["ser"], r["game"] if "game" in r else r["t"].split("-")[1], r["player"], r["sd"])].append(r)
for k, v in lad.items():
    ths = sorted({x["thr"] for x in v})
    for x in v:
        # NO ceiling on "X+": safer = higher X ; YES floor: safer = lower X
        order = ths[::-1] if x["sd"] == "no" else ths
        x["rung_rank"] = order.index(x["thr"]) + 1
        x["n_rungs"] = len(ths)

# CLA-305 ticket-level rung rank (rr = rank in wave from safest)
rr = defaultdict(list)
for t in load(R + "CLA-305_scripts/ticket_legs_rung.jsonl"):
    rr[t["m"]].append(t["rr"])
for r in rows:
    v = rr.get(r["t"])
    r["rr305_min"] = min(v) if v else None
    r["tighter305"] = (max(v) > 1) if v else None

# player novelty, strictly earlier dates
hist_pl, hist_thr, hist_pl_any = defaultdict(list), defaultdict(list), defaultdict(list)
for r in rows:
    if r["pbase"]:
        hist_pl[(r["sp"], r["fam"], r["pbase"])].append(r["d"])
        hist_pl_any[(r["sp"], r["pbase"])].append(r["d"])
        hist_thr[(r["sp"], r["fam"], r["pbase"], r["sd"], r["thr"])].append(r["d"])
for r in rows:
    if r["pbase"]:
        r["n_pl"] = sum(1 for d in hist_pl[(r["sp"], r["fam"], r["pbase"])] if d < r["d"])
        r["n_pl_any"] = sum(1 for d in hist_pl_any[(r["sp"], r["pbase"])] if d < r["d"])
        r["n_thr"] = sum(1 for d in hist_thr[(r["sp"], r["fam"], r["pbase"], r["sd"], r["thr"])] if d < r["d"])
    else:
        r["n_pl"] = r["n_pl_any"] = r["n_thr"] = None

# ---------- NBA SD cushion (points and threes only; pg234 has pts and m3) ----------
TEAM = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"}
pg = [x for x in load(R + "CLA-234_scripts/pg234.jsonl") if x["sd"] < "2026-12-27"]
def nkey(team, name):
    parts = re.sub(r"[^A-Za-z ]", "", name).upper().split()
    if len(parts) < 2:
        return None
    last = "".join(parts[1:])
    suf = {"JR", "SR", "II", "III", "IV"}
    if parts[-1] in suf and len(parts) > 2:
        last = "".join(parts[1:-1])
    return team + parts[0][0] + last
games = defaultdict(list)
for x in pg:
    k = nkey(x["ta"], x["nm"])
    if k and x.get("min", 0) and x["min"] > 0:
        games[k].append((x["sd"], x["pts"], x["m3"], x["min"]))
for v in games.values():
    v.sort()
MON = {m: i for i, m in enumerate(["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"], 1)}
matched = tried = 0
for r in rows:
    r["zc"] = None
    if r["sp"] != "nba" or r["fam"] not in ("KXNBAPTS", "KXNBA3PT") or r["thr"] is None or not r["pbase"]:
        continue
    tried += 1
    team = r["pbase"][:3]
    key = TEAM.get(team, team) + r["pbase"][3:]
    v = games.get(key)
    if not v:
        continue
    prior = [g for g in v if g[0] < r["d"]][-20:]
    if len(prior) < 8:
        continue
    idx = 1 if r["fam"] == "KXNBAPTS" else 2
    vals = [g[idx] for g in prior]
    mu, sd = statistics.mean(vals), statistics.pstdev(vals)
    den = max(sd, 0.30 * mu, 0.5)
    if r["sd"] == "no":
        r["zc"] = round((r["thr"] - 0.5 - mu) / den, 3)   # SDs of headroom above the mean
    else:
        r["zc"] = round((mu - r["thr"] + 0.5) / den, 3)   # SDs of cushion below the mean
    r["mu20"], r["sd20"] = round(mu, 2), round(sd, 2)
    matched += 1
print("NBA cushion matched", matched, "of", tried)
par["nba_cushion_tried"], par["nba_cushion_matched"] = tried, matched
dump(par, "res_p1_parity.json")
with open(OUT + "rows579.jsonl", "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")
print("wrote", len(rows))
