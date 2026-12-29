"""CLA-322 p3: role-tier walk-forward backtest + shadow run on the Dec 27 pre-kickoff pool and placed-ticket receipts.
No outcomes for games on or after 2026-12-27 are read (receipts and pools hold none)."""
import json, glob, math, sys, collections
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-322_scripts")
import cla322_receiver_leg_rules as E
R = "/workspace/master-betting/research/claude_architect/reports/"
S = R + "CLA-322_scripts/"
hist = [r for r in E.load_jsonl(R + "CLA-227_scripts/stage_b_asof.jsonl") if r.get("kind") == "hist"]
feed = E.load_jsonl(R + "CLA-227_scripts/shadow_nfl11_2026w16.jsonl")
out = {}

# ---- 1. walk-forward backtest of the tier table (train seasons < S, test season S) ----
RUNGS = [("rec", 2), ("rec", 3), ("rec", 4), ("recy", 10), ("recy", 15), ("recy", 20), ("recy", 25), ("recy", 30), ("recy", 40)]
ev = []
for Sx in (2023, 2024, 2025, 2026):
    tab = E.build_role_table([h for h in hist if h["s"] < Sx])
    for h in hist:
        tw = h["tw"]
        if h["s"] != Sx or h["pos"] not in ("WR", "TE") or not tw.get("ok") or tw.get("snsh") is None or not tw.get("n"):
            continue
        if tw["n"] < E.MIN_WINDOW_GAMES or tw["T"] < E.MIN_WINDOW_TARGETS:
            continue
        tier = E.tier_of(tw["snsh"], tw["T"] / tw["n"])
        for mk, rg in RUNGS:
            p, n = E.p_role(tab, tier, mk, rg)
            ev.append({"s": Sx, "g": h["g"], "tier": tier, "mk": mk, "rg": rg, "p": p, "y": 1 if h["act"].get(mk, 0) >= rg else 0, "pos": h["pos"]})

def cz(rows):
    n = len(rows)
    if not n:
        return None
    hit = sum(r["y"] for r in rows) / n
    mp = sum(r["p"] for r in rows) / n
    g = collections.defaultdict(float)
    for r in rows:
        g[r["g"]] += r["y"] - r["p"]
    den = math.sqrt(sum(v * v for v in g.values()))
    return {"n": n, "games": len(g), "hit": round(hit, 4), "p": round(mp, 4), "gap_pp": round(100 * (hit - mp), 2),
            "z": round(sum(g.values()) / den, 2) if den else None, "brier": round(sum((r["y"] - r["p"]) ** 2 for r in rows) / n, 4),
            "brier_const": round(hit * (1 - hit), 4)}
bt = {}
for lo, hi, nm in ((0.90, 1.01, "p>=0.90"), (0.85, 0.90, "0.85<=p<0.90"), (0.85, 1.01, "p>=0.85"), (0.80, 0.85, "0.80<=p<0.85")):
    sel = [r for r in ev if lo <= r["p"] < hi]
    d = cz(sel)
    if d:
        d["by_season"] = {s: (lambda x: [len(x), round(sum(q["y"] for q in x) / len(x), 4), round(sum(q["p"] for q in x) / len(x), 4)] if x else None)([r for r in sel if r["s"] == s]) for s in (2023, 2024, 2025, 2026)}
        d["cells"] = sorted({"%s|%s>=%d" % (r["tier"], r["mk"], r["rg"]) for r in sel})
    bt[nm] = d
out["tier_table_walk_forward"] = bt
cell = {}
for tier in ("ELITE", "CORE", "FRINGE", "PART"):
    for mk, rg in RUNGS:
        x = [r for r in ev if r["tier"] == tier and r["mk"] == mk and r["rg"] == rg]
        if x:
            cell["%s|%s>=%d" % (tier, mk, rg)] = {"n": len(x), "hit": round(sum(r["y"] for r in x) / len(x), 4), "p_wf": round(sum(r["p"] for r in x) / len(x), 4),
                                                 "by_season": [round(sum(q["y"] for q in x if q["s"] == s) / max(1, sum(1 for q in x if q["s"] == s)), 3) for s in (2023, 2024, 2025, 2026)],
                                                 "WR": [sum(1 for q in x if q["pos"] == "WR"), round(sum(q["y"] for q in x if q["pos"] == "WR") / max(1, sum(1 for q in x if q["pos"] == "WR")), 3)],
                                                 "TE": [sum(1 for q in x if q["pos"] == "TE"), round(sum(q["y"] for q in x if q["pos"] == "TE") / max(1, sum(1 for q in x if q["pos"] == "TE")), 3)]}
out["tier_cells_test_2023_2026"] = cell

# ---- 2. zero-target bias check on the CLA-227 walk-forward legs (panel built from the CLA-081 table, which keeps zero-target games) ----
zt = collections.Counter()
for l in open(R + "CLA-227_scripts/wf_legs.jsonl"):
    r = json.loads(l)
    if r["c"].startswith("YES_"):
        zt["yes_legs"] += 1
        if (r.get("act") or {}).get("tgt", 0) == 0:
            zt["yes_legs_zero_target"] += 1
            zt["yes_legs_zero_target_hit"] += r["y"]
out["zero_target_check"] = dict(zt)

# ---- 3. live table (all seasons through games played before 2026-12-27) ----
table = E.build_role_table(hist)
live = {}
for tier in ("ELITE", "CORE", "FRINGE", "PART"):
    live[tier] = {"n": table[tier]["n"]}
    for mk, rg in RUNGS + [("recy", 50), ("rec", 5)]:
        live[tier]["%s>=%d" % (mk, rg)] = round(E.p_role(table, tier, mk, rg)[0], 4)
out["live_role_table"] = live
json.dump(live, open(S + "role_floor_table_live.json", "w"), indent=1)

# ---- 4. Dec 27 08:05 pool (pre-kickoff) ----
pool = json.load(open("/workspace/master-betting/data/prewarm_pool/pool_20261227T0805.json"))
plegs = pool["legs"] if isinstance(pool, dict) and "legs" in pool else pool
rows90 = E.tag_legs(plegs, feed, table, floor=0.90)
rows85 = E.tag_legs(plegs, feed, table, floor=0.85)
rc90 = [r for r in rows90 if r["fam"] == "rc"]
rc85 = [r for r in rows85 if r["fam"] == "rc"]
def summ(rc):
    c = collections.Counter(r["decision"] for r in rc)
    t = collections.Counter(r["tier"] for r in rc)
    tg = collections.Counter(x for r in rc for x in r["tags"])
    rs = collections.Counter(x.split("=")[0] for r in rc for x in r["reasons"])
    return {"legs": len(rc), "decision": dict(c), "tier": dict(t), "tags": dict(tg), "reasons": dict(rs)}
out["pool0805"] = {"generated_pt": pool.get("generated_pt") if isinstance(pool, dict) else None, "floor90": summ(rc90), "floor85": summ(rc85),
                   "by_tier_decision_90": {"%s|%s" % k: v for k, v in collections.Counter((r["tier"], r["decision"]) for r in rc90).items()}}
with open(S + "shadow_legs_2026-12-27_pool0805.jsonl", "w") as f:
    for a, b in zip(rc90, rc85):
        a = dict(a)
        a["decision_floor85"] = b["decision"]
        a["schema_version"] = E.RULESET
        a["mode"] = "shadow"
        a["source"] = "pool_20261227T0805"
        f.write(json.dumps(a) + "\n")
ex = sorted(rc90, key=lambda r: (r["game_key"], r["player"], r["market"], r["rung"] or 0))
out["pool_examples"] = [{k: r.get(k) for k in ("player", "team", "position", "market", "rung", "bid", "ask", "tier", "snsh8", "tpg8", "depth_role", "p_role", "p_used", "decision", "tags", "reasons")} for r in ex]
picks = E.pick_receivers(rc90, max_legs=6)
out["pick_90"] = [{k: r.get(k) for k in ("player", "team", "market", "rung", "ask", "tier", "p_role", "p_used", "order_p", "tags")} for r in picks]
picks85 = E.pick_receivers(rc85, max_legs=8)
out["pick_85"] = [{k: r.get(k) for k in ("player", "team", "market", "rung", "ask", "tier", "p_role", "p_used", "order_p", "tags")} for r in picks85]

# ---- 5. Dec 27 placed tickets (receipts; no outcomes) ----
tix = []
for fp in sorted(glob.glob("/workspace/master-betting/data/real_bets/2026-12-27_*.json")):
    d = json.load(open(fp))
    rows = E.tag_legs(d.get("legs") or [], feed, table, floor=0.90)
    tix.append({"id": d.get("ticket_id") or d.get("tag"), "stake": float(d.get("stake") or 0), "placed": d.get("placed"), "n_legs": d.get("n_legs"),
                "target": d.get("target_multiple"), "rows": rows})
tsum = []
for t in tix:
    rc = [r for r in t["rows"] if r["fam"] == "rc"]
    qb = [r for r in t["rows"] if r["fam"] == "qb"]
    v = E.validate_ticket(t["rows"])
    tsum.append({"id": t["id"], "stake": round(t["stake"], 2), "n_legs": t["n_legs"], "rc_legs": len(rc), "qb_legs": len(qb),
                 "tiers": dict(collections.Counter(r["tier"] for r in rc)), "decisions": dict(collections.Counter(r["decision"] for r in rc)),
                 "violations": collections.Counter(x.split(":")[0] for x in v), "n_viol": len(v)})
out["d27_tickets"] = tsum
exp = E.wave_exposure([t for t in tix if t["placed"]])
out["d27_exposure"] = {"wave_dollars": exp["wave_dollars"], "tickets": exp["tickets"], "receivers_top": exp["receivers"][:12], "offences_top": exp["offences"][:8],
                       "receivers_over_cap": sum(1 for r in exp["receivers"] if r["over_cap"]), "n_receivers": len(exp["receivers"])}
uniq = {}
for t in tix:
    for r in t["rows"]:
        if r["fam"] == "rc":
            uniq.setdefault(r["ticker"], r)
out["d27_unique_rc_legs"] = {"n": len(uniq), "tier": dict(collections.Counter(r["tier"] for r in uniq.values())),
                             "decision": dict(collections.Counter(r["decision"] for r in uniq.values())),
                             "tags": dict(collections.Counter(x for r in uniq.values() for x in r["tags"])),
                             "legs": sorted(({k: r.get(k) for k in ("player", "team", "position", "market", "rung", "ask", "tier", "snsh8", "tpg8", "depth_role", "p_role", "p_used", "decision", "tags", "reasons")} for r in uniq.values()), key=lambda x: (str(x["team"]), x["player"], x["market"]))}
with open(S + "shadow_tickets_2026-12-27.jsonl", "w") as f:
    for t, s in zip(tix, tsum):
        s = dict(s)
        s["violations"] = dict(s["violations"])
        s["schema_version"] = E.RULESET + ".ticket"
        s["mode"] = "shadow"
        f.write(json.dumps(s) + "\n")
for t in tsum:
    t["violations"] = dict(t["violations"])
json.dump(out, open(S + "p3_out.json", "w"), indent=1)
print(json.dumps(out["tier_table_walk_forward"], indent=0)[:3000])
print(json.dumps(out["zero_target_check"]))
print(json.dumps(out["live_role_table"]))
print(json.dumps(out["pool0805"]))
print(json.dumps(out["d27_exposure"]))
print(json.dumps(out["d27_unique_rc_legs"]["tier"]), json.dumps(out["d27_unique_rc_legs"]["decision"]), json.dumps(out["d27_unique_rc_legs"]["tags"]), out["d27_unique_rc_legs"]["n"])
