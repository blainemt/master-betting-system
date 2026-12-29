"""Write a sample shadow file (all three schemas) and replay the maker-flight check on December fills.

Outputs: shadow_demo.jsonl, r10_maker_flight_replay.json. Research only; nothing is placed or quoted.
"""
import json
import math
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla706_analysis as AN  # noqa: E402
import cla706_marginal_add as M  # noqa: E402

T = AN.load_tickets()
G670_FLIGHT = 0.15   # CLA-670 G670 absolute maker-flight rule, replayed here

# 1) maker-flight replay: walk-forward curve, all-in P (the curve is fitted on all-in P)
rows = []
for D in sorted({t["d"] for t in T}):
    tr = [t for t in T if t["d"] < D]
    if len(tr) < 30:
        continue
    cur = M.PriceCurve.fit([(t["A"], t["P"]) for t in tr])
    for t in (x for x in T if x["d"] == D):
        c_obs = t["A"] / t["P"]
        c_cur = cur.credit(t["A"])
        rows.append({"d": D, "post": 1 / t["A"], "c_obs": c_obs, "c_curve": c_cur, "flight": c_obs < c_cur - G670_FLIGHT,
                     "win": all(x["y"] == 1 for x in t["legs"]) and t["n"] == t["n_decl"], "stake": t["stake"]})
out = {"n": len(rows), "flight_share": round(sum(r["flight"] for r in rows) / len(rows), 3), "by_band": {}}
for rel in (0.80, 0.70, 0.60, 0.50):
    out[f"flight_share_relative_{rel}"] = {nm: round(sum(1 for r in rows if lo <= r["post"] < hi and r["c_obs"] < rel * r["c_curve"]) / max(1, sum(1 for r in rows if lo <= r["post"] < hi)), 3)
                                           for nm, lo, hi in (("<30x", 0, 30), ("30-300x", 30, 300), (">=300x", 300, 1e12))}
lnerr = sorted(abs(math.log(r["c_curve"] / r["c_obs"])) for r in rows)
out["abs_ln_credit_err_q90"] = round(lnerr[int(0.9 * len(lnerr))], 3)
for nm, lo, hi in (("<30x", 0, 30), ("30-300x", 30, 300), (">=300x", 300, 1e12)):
    sub = [r for r in rows if lo <= r["post"] < hi]
    if sub:
        out["by_band"][nm] = {"n": len(sub), "flight": sum(r["flight"] for r in sub),
                              "median_c_obs": round(st.median(r["c_obs"] for r in sub), 3),
                              "median_c_curve": round(st.median(r["c_curve"] for r in sub), 3),
                              "flight_stake_$": round(sum(r["stake"] for r in sub if r["flight"]), 2)}
AN.dump("r10_maker_flight_replay.json", out)
print(json.dumps(out, indent=1))

# 2) shadow demo rows
cur = M.PriceCurve.fit([(t["A"], t["P"]) for t in T])
T0 = 1_800_000_000
demo_legs = [
    M.Leg("KXNHLTOTAL-26DEC30AAABBB-10", "no", 0.95, 0.94, 40, T0 + 4 * 3600, book_p_open=0.95, book_p_now=0.95, book_age_s=90, kalshi_mid_open=0.945, game="26DEC30AAABBB"),
    M.Leg("KXNBAPTSPROT-26DEC30CCCDDD-CCPLAYER1-10", "yes", 0.97, 0.96, 25, T0 + 80 * 60, injury_edition_age_s=400, game="26DEC30CCCDDD"),
    M.Leg("KXNBAPTSPROT-26DEC30CCCDDD-CCPLAYER2-15", "yes", 0.93, 0.92, 25, T0 + 80 * 60, injury_edition_age_s=400, game="26DEC30CCCDDD"),
    M.Leg("KXNBATOTAL-26DEC30EEEFFF-250", "no", 0.92, 0.90, 30, T0 + 3 * 3600, book_p_open=0.90, book_p_now=0.87, book_age_s=60, kalshi_mid_open=0.91, game="26DEC30EEEFFF"),
    M.Leg("KXNBASPREAD-26DEC30EEEFFF-EEE12", "no", 0.83, 0.81, 30, T0 + 3 * 3600, game="26DEC30EEEFFF"),
    M.Leg("KXNCAAMBTOTAL-26DEC30GGGHHH-160", "no", 0.94, 0.93, 30, T0 + 3 * 3600, game="26DEC30GGGHHH"),
]
ctx = M.Ctx(A_base=1 / 40, stake=2.50, curve=cur, ticket_label="DEMO_40X", base_games=frozenset({"26DEC30CCCDDD"}))
lines = []
for L in demo_legs:
    r = M.decide(L, ctx, T0)
    assert M.validate_row(r) == [], (r, M.validate_row(r))
    lines.append(r)
# three real December tickets as ticket rows (legs at p_hat = ask - 1c), curve from earlier days only
for t in [x for x in T if x["n"] == x["n_decl"] and x["n"] >= 12][::40][:3]:
    cur_t = M.PriceCurve.fit([(x["A"], x["P"]) for x in T if x["d"] < t["d"]]) if t["d"] > "2026-12-03" else M.PriceCurve.cla670()
    legs = [M.LegQ(x["k"], x["a"] - 0.01, x["a"], x["g"] or x["k"]) for x in t["legs"]]
    lines.append(M.ticket_row(t["tk"][-12:], legs, round(t["stake"], 2), cur_t))
cands = [{"ticker": f"DEMO-{i:02d}", "p_hat": 0.93 + i / 400, "action": "ADD"} for i in range(18)]
lines.append(M.dabble_row("DEMO_DABBLE", cands))
with open(os.path.join(HERE, "shadow_demo.jsonl"), "w") as f:
    for r in lines:
        f.write(json.dumps(r, default=float) + "\n")
for r in lines[:6]:
    print(r["ticker"][:40], r["action"], r["tags"], None if r["need_curve"] is None else round(r["need_curve"], 4))
for r in lines[6:9]:
    print(r["ticket_label"], r["n_legs"], round(r["posted"], 1), round(r["ev_per_dollar"], 3),
          [(a["K"], a["mode"], a["ev_per_dollar"], a["p_any_win"]) for a in r["alternatives"]][:4])
print(lines[-1]["action"], len(lines[-1]["legs"]))
