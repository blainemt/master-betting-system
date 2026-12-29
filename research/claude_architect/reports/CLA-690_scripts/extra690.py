#!/usr/bin/env python3
"""CLA-690 extra passes: clustered re-quote DiD, held-set game list, own-name match audit,
channel capture shares from CLA-661 posts, real placed NBA legs x Out events, price-band verdict."""
import json, math, collections, sys, datetime
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-690_scripts")
import replay690 as rp

R = rp.R
OUT = rp.OUT
res = {}
legs, ev = rp.load()
rp.attach_events(legs, ev)

# 1. clustered paired DiD of Brier(m1) - Brier(m0)
rows = [r for r in legs if r["s"] == "nba" and r["covered"] and r["clean0"] and r["clean1"] and r["m0"] >= 0.90]
def between(r):
    return any(e["rel"] in ("own", "teammate") and e["kind"] == "out" and e["age0"] < 0 <= e["age1"] for e in r["rel"])
for r in rows:
    r["dB"] = (r["m1"] - r["y"]) ** 2 - (r["m0"] - r["y"]) ** 2
nb = [r for r in rows if between(r)]; nn = [r for r in rows if not between(r)]
mu_b, se_b = rp.cse([r["dB"] for r in nb], [r["g"] for r in nb])
mu_n, se_n = rp.cse([r["dB"] for r in nn], [r["g"] for r in nn])
res["did"] = {"news_between": {"n": len(nb), "dBrier": round(mu_b, 6), "se": round(se_b, 6)},
              "no_news": {"n": len(nn), "dBrier": round(mu_n, 6), "se": round(se_n, 6)},
              "did": round(mu_b - mu_n, 6), "did_se": round(math.sqrt(se_b ** 2 + se_n ** 2), 6),
              "did_t": round((mu_b - mu_n) / math.sqrt(se_b ** 2 + se_n ** 2), 2)}
for h, f in (("H1", lambda d: d <= "2026-12-13"), ("H2", lambda d: d > "2026-12-13")):
    b = [r for r in nb if f(r["d"])]
    m, s = rp.cse([r["dB"] for r in b], [r["g"] for r in b])
    res["did"]["news_between_" + h] = {"n": len(b), "dBrier": None if m is None else round(m, 6), "se": None if s is None else round(s, 6)}

# 2. held-set game list at L=0 (90%+ and 85%+)
for lo, tag in ((0.90, "held90"), (0.85, "held85")):
    P = rp.panel(legs, lo=lo)
    held = [r for r in P if rp.gate(r, 0) == "HOLD"]
    g = collections.defaultdict(lambda: [0, 0, 0.0])
    for r in held:
        g[(r["d"], r["g"])][0] += 1; g[(r["d"], r["g"])][1] += r["y"]; g[(r["d"], r["g"])][2] += r["m1"]
    res[tag] = [{"d": k[0], "g": k[1], "n": v[0], "hits": v[1], "exp": round(v[2], 2)} for k, v in sorted(g.items())]
    res[tag + "_cell"] = rp.cell(held)
    # leave-one-game-out of the biggest game
    if g:
        big = max(g.items(), key=lambda kv: kv[1][0])[0][1]
        res[tag + "_drop_biggest_game"] = {"game": big, "cell": rp.cell([r for r in held if r["g"] != big])}

# 3. own-name match audit: sample matched pairs
samp = []
byg = collections.defaultdict(list)
for e in ev:
    byg[e["g"]].append(e)
seen = set()
for r in legs:
    if r["s"] != "nba":
        continue
    for e in byg.get(r["g"], []):
        if r["pkey"] in e["keys"] and (r["pkey"], e["nm"]) not in seen:
            seen.add((r["pkey"], e["nm"]))
            samp.append({"seg": r["l"].split("-")[2], "nm": e["nm"], "team_leg": r["team"], "team_ev": e["tk"]})
res["own_match_pairs"] = len(samp)
res["own_match_team_mismatch"] = [s for s in samp if s["team_leg"] != s["team_ev"]][:20]
res["own_match_sample"] = samp[:12]

# 4. channel capture shares within 15 / 20 min (CLA-661 posts) and live-list lags
ch = collections.defaultdict(list)
for l in open(R + "CLA-661_scripts/posts661.jsonl"):
    p = json.loads(l)
    ch[p.get("src") or "?"].append(p["lag_h"] * 60)
    ch["ALL"].append(p["lag_h"] * 60)
res["capture"] = {k: {"n": len(v), "le15": sum(1 for x in v if x <= 15), "le20": sum(1 for x in v if x <= 20),
                      "share_le20": round(sum(1 for x in v if x <= 20) / len(v), 4)} for k, v in ch.items()}

# 5. real placed NBA legs (legs_all.jsonl, Dec 1-26) x own/teammate Out events
TM = rp.TM
pl = []
for l in open("/workspace/master-betting/research/loss_autopsy/legs_all.jsonl"):
    r = json.loads(l)
    if r.get("sport") != "nba" or (r.get("date") or "") > "2026-12-26" or (r.get("slate_date") or "") > "2026-12-26":
        continue
    tk = r.get("ticker") or ""
    if "26DEC27" in tk or "26DEC28" in tk:
        continue
    pls = r.get("placed") or ""
    if len(pls) < 19:
        continue
    try:
        t = datetime.datetime.fromisoformat(pls).timestamp()
    except Exception:
        continue
    try:
        team, pkey = rp.seg_key(tk)
    except Exception:
        continue
    r["_t"], r["_team"], r["_pkey"] = t, team, pkey
    r["y"] = 1 if r.get("result") == "hit" else (0 if r.get("result") == "miss" else None)
    if r["y"] is None or r.get("ask") is None:
        continue
    pl.append(r)
covered = set(byg)
pc = [r for r in pl if r.get("event_id") is not None and r.get("event_id") in covered]
out = []
for r in pc:
    best = None
    for e in byg.get(r.get("event_id"), []):
        if not e["out"]:
            continue
        own = (r.get("player") and e.get("nm") == r.get("player")) or (r["_pkey"] in e["keys"])
        if own:
            rel = "own"
        elif e["tk"] == r["_team"] and (e.get("b10") or 0) >= 20:
            rel = "teammate"
        else:
            continue
        a = (r["_t"] - e["d"]) / 60.0
        if best is None or (a >= 0 and (best[1] < 0 or a < best[1])):
            best = (rel, a, e["tip"] >= e["d"])
    b = "none"
    if best:
        a = best[1]
        b = "after_place" if a < 0 else ("0-20" if a < 20 else ("20-60" if a < 60 else ("60-360" if a < 360 else "360+")))
    out.append({"tag": r.get("tag"), "combo": r.get("combo"), "d": r.get("date"), "g": r.get("event_id"), "ticker": r.get("ticker"),
                "side": r.get("side"), "ask": r.get("ask"), "y": r["y"], "bucket": b, "rel": best[0] if best else None,
                "age": None if not best else round(best[1], 1)})
json.dump(out, open(OUT + "placed690.json", "w"))
def pcell(rs):
    if not rs:
        return {"n": 0}
    m, s = rp.cse([x["y"] - x["ask"] for x in rs], [x["g"] for x in rs])
    return {"n": len(rs), "games": len(set(x["g"] for x in rs)), "tickets": len(set(x["combo"] for x in rs)),
            "hit": round(100 * sum(x["y"] for x in rs) / len(rs), 2), "ask": round(100 * sum(x["ask"] for x in rs) / len(rs), 2),
            "res_pp": round(100 * m, 2), "se_pp": None if s is None else round(100 * s, 2)}
res["placed_total_nba"] = len(pl)
res["placed_covered"] = len(pc)
res["placed_by_bucket"] = {b: pcell([x for x in out if x["bucket"] == b]) for b in ("none", "after_place", "0-20", "20-60", "60-360", "360+")}
res["placed_by_bucket_90"] = {b: pcell([x for x in out if x["bucket"] == b and x["ask"] >= 0.90]) for b in ("none", "after_place", "0-20", "20-60", "60-360", "360+")}
# ticket-level: tickets containing a 0-20 leg
tix = collections.defaultdict(list)
for x in out:
    tix[x["combo"]].append(x)
res["placed_tickets_with_0_20_leg"] = [{"combo": k[-12:], "n_legs_cov": len(v), "leg_0_20": [ (x["ticker"], x["y"], x["ask"], x["age"]) for x in v if x["bucket"] == "0-20"]} for k, v in tix.items() if any(x["bucket"] == "0-20" for x in v)][:30]

# 6. price-band verdict fields
pb = json.load(open("/workspace/master-betting/research/freebuff_runs/xres_live_2137144555770396715_work/a37_out/000/output/price_band_ladder_results.json"))
res["price_band"] = {"generated_utc": pb.get("generated_utc"), "edge_gate": pb.get("edge_gate"),
                     "multiplicity": json.dumps(pb.get("multiplicity"))[:1500], "forward_tstat": json.dumps(pb.get("forward_tstat"))[:1500]}
json.dump(res, open(OUT + "extra690_out.json", "w"), indent=1)
for k, v in res.items():
    print(k, json.dumps(v)[:1800])
