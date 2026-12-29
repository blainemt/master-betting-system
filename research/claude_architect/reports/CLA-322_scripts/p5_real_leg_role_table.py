"""CLA-322 p5: score the role-tier table on real graded Kalshi receiver YES legs (games before 2026-12-27 only).
The table used for each leg is built from player-games strictly before that leg's game week."""
import json, math, sys, collections
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-322_scripts")
import cla322_receiver_leg_rules as E
R = "/workspace/master-betting/research/claude_architect/reports/"
S = R + "CLA-322_scripts/"
hist = [r for r in E.load_jsonl(R + "CLA-227_scripts/stage_b_asof.jsonl") if r.get("kind") == "hist"]
real = json.load(open(S + "real_rc_legs_roles.json"))
tabs = {}
def table_before(t):
    if t not in tabs:
        tabs[t] = E.build_role_table([h for h in hist if h["t"] < t])
    return tabs[t]
rows = []
for r in real:
    s, w = r["g"].split("_")[:2]
    t = int(s) * 100 + int(w)
    tier = E.tier_of(r["sn"], r["tpg"])
    mk = "recy" if "RECYDS" in r["ser"] else "rec"
    p, n = E.p_role(table_before(t), tier, mk, r["rung"])
    if p is None:
        continue
    rows.append(dict(r, tier=tier, mk=mk, p_role=p, wk=t))
def cz(x, pk):
    n = len(x)
    if not n:
        return None
    hit = sum(r["y"] for r in x) / n
    mp = sum(r[pk] for r in x) / n
    g = collections.defaultdict(float)
    for r in x:
        g[r["g"]] += r["y"] - r[pk]
    den = math.sqrt(sum(v * v for v in g.values()))
    return {"n": n, "games": len(g), "hits": sum(r["y"] for r in x), "hit": round(hit, 4), "p": round(mp, 4), "gap_pp": round(100 * (hit - mp), 2),
            "z": round(sum(g.values()) / den, 2) if den else None, "brier": round(sum((r["y"] - r[pk]) ** 2 for r in x) / n, 4)}
out = {}
yes = [r for r in rows if r["side"] == "yes"]
ya = [r for r in yes if r["ask"] is not None]
out["YES_all_p_role"] = cz(yes, "p_role")
out["YES_with_ask__p_role"] = cz(ya, "p_role")
out["YES_with_ask__ask"] = cz(ya, "ask")
out["YES_with_ask__min"] = cz([dict(r, m=min(r["p_role"], r["ask"])) for r in ya], "m")
for nm, f in (("prot", lambda r: r["prot"]), ("nonprot", lambda r: not r["prot"]), ("ask>=.85", lambda r: r["ask"] is not None and r["ask"] >= 0.85),
              ("prot_ask>=.85", lambda r: r["prot"] and r["ask"] is not None and r["ask"] >= 0.85)):
    x = [r for r in yes if f(r)]
    out["YES_%s__p_role" % nm] = cz(x, "p_role")
    xa = [r for r in x if r["ask"] is not None]
    out["YES_%s__ask" % nm] = cz(xa, "ask")
for tier in ("ELITE", "CORE", "FRINGE", "PART"):
    x = [r for r in yes if r["tier"] == tier]
    out["YES_tier_%s__p_role" % tier] = cz(x, "p_role")
    xa = [r for r in x if r["ask"] is not None]
    out["YES_tier_%s__ask" % tier] = cz(xa, "ask")
# the rule itself on real YES legs with an ask >= 0.85: INCLUDE iff tier in ELITE/CORE and min(p_role, ask) >= floor
for fl in (0.85, 0.90):
    x = [r for r in ya if r["ask"] >= 0.85]
    inc = [r for r in x if r["tier"] in ("ELITE", "CORE") and r["p_role"] >= fl]
    exc = [r for r in x if not (r["tier"] in ("ELITE", "CORE") and r["p_role"] >= fl)]
    out["rule_floor_%.2f_on_real_ask>=.85" % fl] = {"include": cz(inc, "ask"), "exclude": cz(exc, "ask"), "exclude_p_role": cz(exc, "p_role")}
for b_lo, b_hi in ((0.0, 0.70), (0.70, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 1.01)):
    x = [r for r in yes if b_lo <= r["p_role"] < b_hi]
    out["YES_p_role_band_%.2f_%.2f" % (b_lo, b_hi)] = cz(x, "p_role")
out["timing"] = dict(collections.Counter(r["timing"] for r in yes))
out["weeks"] = dict(collections.Counter(r["wk"] for r in yes))
json.dump(out, open(S + "p5_out.json", "w"), indent=1)
for k, v in out.items():
    print("%-36s %s" % (k, json.dumps(v)))
