"""CLA-379 shadow replay of the price rules on graded tracker legs (Dec 3-26 only; Dec 27+ stays sealed).

1. Walk-forward score of the price-rule admission (P1, P2, P6, P7, floor) by window: admitted vs vetoed.
2. Dec 26 (holdout) ticket builds at posted 100/250/500/1000 with copy caps, descriptive only.
3. Worked-example rung table from representative quotes.
Writes shadow_legs_dec26.jsonl, shadow_tickets_dec26.json, run_shadow_summary.json beside this file.
"""
import json, math, re, sys, collections
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-379_scripts")
import cla379_leg_rules as R

BASE = "/workspace/master-betting/research/claude_architect/reports/"
OUT = BASE + "CLA-379_scripts/"


def window(d):
    return "train" if d <= "2026-12-16" else "test" if d <= "2026-12-25" else "hold" if d == "2026-12-26" else "sealed"


def parse(row):
    t = row["ticker"]
    parts = t.split("-")
    game = parts[1] if len(parts) > 1 else None
    player = None
    if row["kind"] == "prop" and len(parts) > 2:
        player = re.sub(r"\d+$", "", parts[2])
    kind = "prop" if row["kind"] == "prop" else "game"
    return {"leg_id": row["leg"], "sport": row["sport"], "series": row["series"], "side": row["side"],
            "kind": kind, "player": player, "game": game, "ask": row["ask"], "bid": row["bid"],
            "is_prot": row["is_prot"]}


rows = []
with open(BASE + "CLA-281_scripts/out/stage_a_panel.jsonl") as fh:
    for line in fh:
        if line.strip():
            rows.append(json.loads(line))

PRICE_VETOES = {"V_NO_BID", "V_BAD_QUOTE", "V_WIDTH_GT5", "V_98C", "V_BELOW_FLOOR", "V_KAPPA"}
agg = collections.defaultdict(lambda: {"n": 0, "y": 0, "a": 0.0, "m": 0.0, "bm": 0.0, "dates": set()})
shadow26 = []
for r in rows:
    w = window(r["slate"])
    if w == "sealed" or r.get("result") is None or r.get("ask") is None:
        continue
    leg = parse(r)
    s = R.admit_leg(leg, p_floor=0.85, live=False)
    pv = [v for v in s["vetoes"] if v in PRICE_VETOES]
    status = "admit_price" if not pv else "veto_price"
    keys = [(w, status)] + [(w, "veto:" + v) for v in pv]
    if not pv:
        band = "85-90" if s["p_leg"] < 0.90 else "90-95" if s["p_leg"] < 0.95 else "95+"
        keys.append((w, "admit_band:" + band))
    for k in keys:
        a = agg[k]
        a["n"] += 1
        a["y"] += r["result"]
        a["a"] += r["ask"]
        mid = (r["ask"] + r["bid"]) / 2 if r.get("bid") is not None else r["ask"]
        a["m"] += mid
        a["bm"] += (mid - r["result"]) ** 2
        a["dates"].add(r["slate"])
    if w == "hold":
        s["result"] = r["result"]
        s["slate"] = r["slate"]
        shadow26.append(s)

summary = {"walk_forward": {}}
for (w, k), a in sorted(agg.items()):
    if a["n"] < 20:
        continue
    summary["walk_forward"][w + "|" + k] = {
        "n": a["n"], "dates": len(a["dates"]), "hit": round(100 * a["y"] / a["n"], 2),
        "ask": round(100 * a["a"] / a["n"], 2), "mid": round(100 * a["m"] / a["n"], 2),
        "gap_ask": round(100 * (a["y"] - a["a"]) / a["n"], 2), "gap_mid": round(100 * (a["y"] - a["m"]) / a["n"], 2),
        "brier_mid": round(a["bm"] / a["n"], 5)}

with open(OUT + "shadow_legs_dec26.jsonl", "w") as fh:
    for s in shadow26:
        fh.write(json.dumps(s) + "\n")

# ---- Dec 26 ticket builds (live=True semantics: NCAAB excluded; standard YES props excluded,
#      except 96c+ YES floors used as PROT-anchor proxies because the tracker has no *PROT books)
pool = []
for s in shadow26:
    if s["sport"] == "ncaab":
        continue
    s2 = dict(s)
    v = [x for x in s2["vetoes"] if x != "V_STD_YES_PROP"]
    if "V_STD_YES_PROP" in s2["vetoes"]:
        if s2["ask"] is not None and s2["ask"] >= 0.96 and s2["width_c"] is not None and s2["width_c"] <= 3:
            s2["role"] = "anchor"
            s2["flags"] = s2["flags"] + ["PROT_ANCHOR_PROXY"]
            v = [x for x in v if x not in ("V_98C", "V_KAPPA")]
        else:
            v.append("V_STD_YES_PROP")
    s2["vetoes"] = v
    s2["admit"] = not v
    pool.append(s2)

used = collections.Counter()
tickets = []
for target in [100, 250, 500, 1000]:
    wave = collections.Counter()
    for copy in range(2):
        chosen, m, notes = R.build_ticket(pool, target, used_copies=used, wave_used=wave)
        for c in chosen:
            used[c["leg_id"]] += 1
            wave[c["leg_id"]] += 1
        won = all(c["result"] == 1 for c in chosen) if chosen else None
        tickets.append({"target_posted": target, "copy": copy, "legs": [c["leg_id"] for c in chosen],
                        "math": m, "notes": notes, "misses": sum(1 - c["result"] for c in chosen),
                        "won": won, "fair_needed": R.fair_needed_for_posted(target)[0]})
with open(OUT + "shadow_tickets_dec26.json", "w") as fh:
    json.dump(tickets, fh, indent=1)
summary["dec26_pool"] = {"legs": len(pool), "admitted": sum(1 for p in pool if p["admit"]),
                         "admitted_hit": round(100 * sum(p["result"] for p in pool if p["admit"]) / max(1, sum(1 for p in pool if p["admit"])), 2),
                         "admitted_mean_p": round(100 * sum(p["p_leg"] for p in pool if p["admit"]) / max(1, sum(1 for p in pool if p["admit"])), 2),
                         "anchors": sum(1 for p in pool if p["admit"] and p["role"] == "anchor"),
                         "games": len({p["game"] for p in pool if p["admit"]})}
summary["dec26_tickets"] = [{k: t[k] for k in ("target_posted", "copy", "math", "notes", "misses", "won")} for t in tickets]

# ---- worked-example rung table: tight quotes (1c wide) at a fixed ask
ex = []
for ask in [0.87, 0.90, 0.92, 0.95, 0.97]:
    leg = {"ask": ask, "p_leg": ask - 0.005}
    for target in [100, 250, 500, 1000]:
        fneed, reach = R.fair_needed_for_posted(target)
        if fneed is None:
            ex.append({"ask": ask, "target": target, "reachable": False})
            continue
        n = math.ceil(math.log(fneed) / -math.log(ask))
        pw = (ask - 0.005) ** n
        posted = (1 / ask) ** n * R.rfq_ratio((1 / ask) ** n)
        ex.append({"ask": ask, "target": target, "fair_needed": round(fneed), "n_legs": n,
                   "p_win": round(pw, 5), "posted_est": round(posted), "ev_per_dollar": round(posted * pw, 3),
                   "kappa": round(R.kappa_est(ask, ask - 0.005), 3), "reachable": reach})
summary["worked_rungs"] = ex

with open(OUT + "run_shadow_summary.json", "w") as fh:
    json.dump(summary, fh, indent=1)
print(json.dumps(summary["dec26_pool"]))
for t in summary["dec26_tickets"]:
    print(json.dumps(t))
for e in ex:
    print(json.dumps(e))
for k, v in summary["walk_forward"].items():
    print(k, json.dumps(v))
