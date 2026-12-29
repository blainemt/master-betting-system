"""CLA-787 W6: placed Kalshi ticket legs (data/real_kalshi_combos.jsonl leg_grades rows), games before 2026-12-27.

W6a  unique-leg calibration vs the side ask by family (team totals, spreads, game totals, PROT YES props,
     player NO ceilings), ask bands, game-clustered z.
W6b  first real-quote test of S750-1 / R9' on Kalshi NBA team totals: join each KXNBATEAMTOTAL leg to the
     DraftKings close in CLA-077 nba_games.jsonl and score Normal (N) and NFL-map (X) probabilities vs ask.
W6c  ticket-level construction audit: R14 pace pairs and R4 negative pairs on placed tickets, joint misses.
Leg hit = (market result == side). Sealed legs (ticker date token >= 26DEC27) are dropped before any count.
"""
import json, math, bisect, collections, re
from datetime import datetime, timedelta
import numpy as np
from scipy.stats import norm
R = "/workspace/master-betting/research/claude_architect/reports"
OUT = R + "/CLA-787_scripts"
MON = {m: i + 1 for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
def tdate(tk):
    m = re.match(r"^[A-Z0-9]+-(\d\d)([A-Z]{3})(\d\d)", tk)
    if not m or m.group(2) not in MON: return None
    return "20%s-%02d-%s" % (m.group(1), MON[m.group(2)], m.group(3))

tickets = {}
with open("/workspace/master-betting/data/real_kalshi_combos.jsonl") as f:
    for l in f:
        try: r = json.loads(l)
        except Exception: continue
        if r.get("row_type") != "leg_grades" or r.get("is_correction"): continue
        k = r.get("ticker")
        if k not in tickets or (r.get("graded_at") or "") > (tickets[k].get("graded_at") or ""):
            tickets[k] = r
legs = {}; tk_legs = {}
sealed_tickets = 0
for k, r in tickets.items():
    L = []
    for g in r.get("legs") or []:
        mt = g.get("market_ticker"); sd = g.get("side"); res = g.get("result")
        if not mt or sd not in ("yes", "no"): continue
        d = tdate(mt)
        if d is None or d >= "2026-12-27":
            L = None; break
        if res not in ("yes", "no"): continue
        ask = g.get("side_ask")
        rec = {"mt": mt, "sd": sd, "d": d, "y": 1 if res == sd else 0, "ask": ask, "series": g.get("series") or mt.split("-")[0], "bid": g.get("side_bid")}
        L.append(rec)
        key = (mt, sd)
        legs.setdefault(key, {"recs": [], **rec})["recs"].append(ask)
    if L is None:
        sealed_tickets += 1; continue
    tk_legs[k] = L
print("tickets", len(tickets), "kept", len(tk_legs), "dropped (any sealed leg)", sealed_tickets, "unique legs", len(legs))
# drop any leg dates that belong to dropped sealed tickets only? legs dict built before the break may include
# legs of a sealed ticket that appeared earlier in that ticket; they are pre-Dec-27 legs, keep them.
U = []
for (mt, sd), v in legs.items():
    asks = [a for a in v["recs"] if isinstance(a, (int, float))]
    v["ask_med"] = float(np.median(asks)) if asks else None
    v["game"] = "-".join(mt.split("-")[:2])
    U.append(v)

def family(v):
    s = v["series"]; sd = v["sd"]
    if s.endswith("PROT"): return "PROT_" + sd
    for t in ("TEAMTOTAL", "SPREAD", "TOTAL", "GAME"):
        if s.endswith(t) and not re.search(r"1H|1Q|2H", s):
            return t + "_" + sd
    if re.search(r"1H|1Q", s): return "PERIOD_" + sd
    return "PROP_" + sd
def sport(s):
    for sp in ("NCAAMB", "NCAAF", "NBA", "NFL", "NHL", "MLB"):
        if s.startswith("KX" + sp): return sp.lower().replace("ncaamb", "ncaab")
    return "other"
def cz(vals, cl):
    v = np.array(vals, float); n = len(v)
    if n < 2: return (float(v.mean()) if n else None), None
    m = v.mean(); by = collections.defaultdict(float)
    for x, c in zip(v - m, cl): by[c] += x
    se = math.sqrt(sum(s * s for s in by.values())) / n
    return float(m), (float(m / se) if se > 1e-12 else None)
BANDS = [(0, 0.85), (0.85, 0.90), (0.90, 0.93), (0.93, 0.96), (0.96, 1.01)]
cells = collections.defaultdict(list)
for v in U:
    if v["ask_med"] is None: continue
    cells[(sport(v["series"]), family(v))].append(v)
w6a = []
for key, vs in sorted(cells.items()):
    if len(vs) < 40: continue
    g, z = cz([v["y"] - v["ask_med"] for v in vs], [v["game"] for v in vs])
    row = {"sp": key[0], "fam": key[1], "n": len(vs), "games": len(set(v["game"] for v in vs)), "hit": round(float(np.mean([v["y"] for v in vs])), 4), "ask": round(float(np.mean([v["ask_med"] for v in vs])), 4), "gap_pp": round(g * 100, 2), "z": None if z is None else round(z, 2), "brier_ask": round(float(np.mean([(v["ask_med"] - v["y"]) ** 2 for v in vs])), 5), "bands": []}
    for lo_, hi in BANDS:
        s = [v for v in vs if lo_ <= v["ask_med"] < hi]
        if len(s) >= 10:
            g2, z2 = cz([v["y"] - v["ask_med"] for v in s], [v["game"] for v in s])
            row["bands"].append({"b": "%.2f-%.2f" % (lo_, min(hi, 1)), "n": len(s), "hit": round(float(np.mean([v["y"] for v in s])), 4), "ask": round(float(np.mean([v["ask_med"] for v in s])), 4), "gap_pp": round(g2 * 100, 2), "z": None if z2 is None else round(z2, 2)})
    w6a.append(row)

# ---------- W6b: NBA team totals vs DK close ----------
K2E = {"GSW": "GS", "NYK": "NY", "SAS": "SA", "NOP": "NO", "UTA": "UTAH", "WAS": "WSH", "PHO": "PHX"}
games = {}
with open(R + "/CLA-077_scripts/nba_games.jsonl") as f:
    for l in f:
        g = json.loads(l)
        if g.get("tot") is None or g.get("hsp") is None: continue
        dt = datetime.strptime(g["date"][:16], "%Y-%m-%dT%H:%M") - timedelta(hours=5)
        g["d_et"] = dt.strftime("%Y-%m-%d")
        games[(g["d_et"], g["h"])] = g; games[(g["d_et"], g["a"])] = g
rows_nba = sorted((json.loads(l) for l in open(R + "/CLA-750_scripts/rows_nba.jsonl")), key=lambda r: r["d"])
# NFL standardized team map (pre-2024), as in wf_arms.py
nfl = [json.loads(l) for l in open(R + "/CLA-750_scripts/rows_nfl.jsonl")]
tr = []
for r in nfl:
    if r["d"] < "2024-08-01":
        tr += [r["hs"] - (r["T"] + r["mh"]) / 2, r["as"] - (r["T"] - r["mh"]) / 2]
tr = np.array(tr); zt = np.sort(tr / math.sqrt((tr ** 2).mean()))
def sigma_before(d):
    res = []
    for r in rows_nba:
        if r["d"] >= d: break
        res += [r["hs"] - (r["T"] + r["mh"]) / 2, r["as"] - (r["T"] - r["mh"]) / 2]
    return math.sqrt(np.mean(np.square(res))) if len(res) >= 200 else 11.5
sig_cache = {}
w6b_rows = []; nomatch = 0; conv_ok = conv_n = 0
for v in U:
    if not v["series"] == "KXNBATEAMTOTAL" or v["ask_med"] is None: continue
    m = re.match(r"^KXNBATEAMTOTAL-\d\d[A-Z]{3}\d\d[A-Z]+-([A-Z]+?)(\d+)$", v["mt"])
    if not m: nomatch += 1; continue
    tm, L = m.group(1), int(m.group(2)); te = K2E.get(tm, tm)
    g = games.get((v["d"], te))
    if g is None: nomatch += 1; continue
    home = (g["h"] == te)
    mh = -g["hsp"]; imp = (g["tot"] + mh) / 2 if home else (g["tot"] - mh) / 2
    sc = g["hs"] if home else g["as"]
    # ticker convention check: market YES iff team scores >= L  (v["y"] is side-hit)
    mkt_yes = v["y"] if v["sd"] == "yes" else 1 - v["y"]
    conv_n += 1; conv_ok += int(mkt_yes == int(sc >= L))
    if v["d"] not in sig_cache: sig_cache[v["d"]] = sigma_before(v["d"])
    s = sig_cache[v["d"]]
    x = (L - 0.5 - imp) / s
    pN_yes = 1 - norm.cdf(x)
    n = len(zt); pX_yes = (n - bisect.bisect_right(zt, x + 1e-9) + 0.5) / (n + 1)
    pN = pN_yes if v["sd"] == "yes" else 1 - pN_yes
    pX = pX_yes if v["sd"] == "yes" else 1 - pX_yes
    bid = v.get("bid"); mid = (v["ask_med"] + bid) / 2 if isinstance(bid, (int, float)) and bid > 0 else None
    w6b_rows.append({"mt": v["mt"], "sd": v["sd"], "d": v["d"], "y": v["y"], "ask": v["ask_med"], "mid": mid, "N": pN, "X": pX, "imp": imp, "L": L, "sigma": s, "game": v["game"], "dist_sd": (L - 0.5 - imp) / s})
print("W6b NBA team-total legs joined", len(w6b_rows), "unmatched", nomatch, "ticker convention match", conv_ok, "/", conv_n)
w6b = []
for sd in ("yes", "no"):
    s = [r for r in w6b_rows if r["sd"] == sd]
    for lab, ss in (("all", s), ("ask>=0.90", [r for r in s if r["ask"] >= 0.90]), ("ask<0.90", [r for r in s if r["ask"] < 0.90])):
        if len(ss) < 10: continue
        cl = [r["game"] for r in ss]
        o = {"side": sd, "cut": lab, "n": len(ss), "games": len(set(cl)), "hit": round(float(np.mean([r["y"] for r in ss])), 4)}
        for a in ("ask", "N", "X"):
            g, z = cz([r["y"] - r[a] for r in ss], cl)
            o[a] = round(float(np.mean([r[a] for r in ss])), 4); o["gap_" + a] = round(g * 100, 2); o["z_" + a] = None if z is None else round(z, 2)
            o["brier_" + a] = round(float(np.mean([(r[a] - r["y"]) ** 2 for r in ss])), 5)
        for a in ("N", "X"):
            d_, z_ = cz([(r[a] - r["y"]) ** 2 - (r["ask"] - r["y"]) ** 2 for r in ss], cl)
            o["dB_" + a + "_vs_ask"] = round(d_, 5); o["dB_" + a + "_z"] = None if z_ is None else round(z_, 2)
        fl = [r for r in ss if r["X"] - r["ask"] >= 0.02]
        if fl:
            g, z = cz([r["y"] - r["ask"] for r in fl], [r["game"] for r in fl])
            o["flag_X_minus_ask_ge_2pp"] = {"n": len(fl), "hit": round(float(np.mean([r["y"] for r in fl])), 4), "ask": round(float(np.mean([r["ask"] for r in fl])), 4), "gap_pp": round(g * 100, 2), "z": None if z is None else round(z, 2)}
        uf = [r for r in ss if r["X"] - r["ask"] < 0.02]
        if uf:
            g, z = cz([r["y"] - r["ask"] for r in uf], [r["game"] for r in uf])
            o["unflagged"] = {"n": len(uf), "hit": round(float(np.mean([r["y"] for r in uf])), 4), "ask": round(float(np.mean([r["ask"] for r in uf])), 4), "gap_pp": round(g * 100, 2), "z": None if z is None else round(z, 2)}
        w6b.append(o)
with open(OUT + "/w6b_nba_teamtotal_legs.jsonl", "w") as f:
    for r in w6b_rows: f.write(json.dumps(r) + "\n")

# ---------- W6c: ticket construction pairs ----------
def parse(mt):
    p = mt.split("-")
    if len(p) < 3: return None
    s = p[0]; gm = p[1]; suf = p[2]
    m = re.match(r"^([A-Z]+?)(\d*)$", suf)
    if not m: return None
    return s, gm, m.group(1), m.group(2)
pace = {"obs_jm": 0, "pairs": 0, "exp_jm_ask": 0.0, "by_sport": collections.Counter()}
neg = {"pairs": 0, "obs_jm": 0, "exp_jm_ask": 0.0, "kinds": collections.Counter(), "tickets": set()}
pace_pairs_seen = set(); neg_seen = set(); pace_tickets = set()
for tk, L in tk_legs.items():
    P = []
    for x in L:
        q = parse(x["mt"])
        if q: P.append((x, q))
    for i in range(len(P)):
        for j in range(i + 1, len(P)):
            (a, qa), (b, qb) = P[i], P[j]
            if qa[1] != qb[1] or sport(qa[0]) != sport(qb[0]): continue
            sa, sb = qa[0], qb[0]
            ka = None
            if sa.endswith("TEAMTOTAL") and sb.endswith("TEAMTOTAL") and qa[2] != qb[2] and a["sd"] == b["sd"] and sport(sa) in ("nba", "ncaab", "nfl"):
                key = tuple(sorted([(a["mt"], a["sd"]), (b["mt"], b["sd"])]))
                pace_tickets.add(tk)
                if key not in pace_pairs_seen:
                    pace_pairs_seen.add(key); pace["pairs"] += 1; pace["by_sport"][sport(sa)] += 1
                    pace["obs_jm"] += int(a["y"] == 0 and b["y"] == 0)
                    if a["ask"] and b["ask"]: pace["exp_jm_ask"] += (1 - a["ask"]) * (1 - b["ask"])
            # R4 negative same-team pairs
            def isneg(x, qx, y_, qy):
                if qx[2] != qy[2]: return None
                if qx[0].endswith("GAME") and x["sd"] == "yes" and qy[0].endswith("SPREAD") and y_["sd"] == "no": return "ML_YES x SPREAD_NO"
                if qx[0].endswith("SPREAD") and x["sd"] == "no" and qy[0].endswith("TEAMTOTAL") and y_["sd"] == "yes": return "SPREAD_NO x TT_YES"
                return None
            kind = isneg(a, qa, b, qb) or isneg(b, qb, a, qa)
            if kind:
                key = tuple(sorted([(a["mt"], a["sd"]), (b["mt"], b["sd"])]))
                neg["tickets"].add(tk)
                if key not in neg_seen:
                    neg_seen.add(key); neg["pairs"] += 1; neg["kinds"][kind] += 1
                    neg["obs_jm"] += int(a["y"] == 0 and b["y"] == 0)
                    if a["ask"] and b["ask"]: neg["exp_jm_ask"] += (1 - a["ask"]) * (1 - b["ask"])
w6c = {"tickets_scanned": len(tk_legs), "pace": {**{k: v for k, v in pace.items() if k != "by_sport"}, "by_sport": dict(pace["by_sport"]), "tickets_with_pace_pair": len(pace_tickets)},
       "neg": {"pairs": neg["pairs"], "obs_jm": neg["obs_jm"], "exp_jm_ask": round(neg["exp_jm_ask"], 3), "kinds": dict(neg["kinds"]), "tickets_with_neg_pair": len(neg["tickets"])}}
# leg-level hit of pace-pair legs vs ask
pl = [legs[k] for pr in pace_pairs_seen for k in pr]
if pl:
    w6c["pace"]["leg_hit"] = round(float(np.mean([v["y"] for v in pl])), 4)
    w6c["pace"]["leg_ask"] = round(float(np.mean([v["ask_med"] for v in pl if v["ask_med"]])), 4)
json.dump({"w6a": w6a, "w6b": w6b, "w6c": w6c}, open(OUT + "/res_w6_placed.json", "w"), indent=1)
for r in w6a:
    print(r["sp"], r["fam"], r["n"], r["games"], "hit", r["hit"], "ask", r["ask"], "gap", r["gap_pp"], r["z"])
    for b in r["bands"]: print("     ", b)
for o in w6b: print("W6b", o)
print("W6c", w6c)
