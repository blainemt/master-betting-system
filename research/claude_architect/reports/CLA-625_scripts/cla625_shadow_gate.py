#!/usr/bin/env python3
"""CLA-625 shadow gate: bench-depth / minutes stability x live news, steam and in-game state.

SHADOW ONLY. Every output row carries p_leg = mid, p_shift = 0, stake_delta_usd = 0, action = "NONE"
for the S*/L* research flags. Hard gates (G*, I1) restate existing standing rules; wiring them into the
placer is a production change that needs Blaine's approval. Never places orders, never calls Kalshi.

Usage:
  python3 cla625_shadow_gate.py --selftest
  python3 cla625_shadow_gate.py --replay j625.jsonl --slate 2026-12-25 --out shadow_cla625_2026-12-25.jsonl

Leg dict fields used (see report section 8.1 for definitions):
  mk, side, ask, bid, ml (mid), me (first mid inside T-6h), tq (last quote epoch), t_eval (epoch),
  psr (start share, last 10), pmsd (minutes SD, last 10), pmm (minutes mean, last 10), series_prot (bool),
  own_status, vm (vacated rotation minutes of teammates ruled Out), out_stamps (list of epoch stamps),
  injury_snapshot_ts, tsp (team closing spread, negative = favoured), b_n10m (team mean 10+ minute players)
  live (optional): h1min, h1pts, h1mar, thr, l10_pts_mean, l10_pts_sd
"""
import argparse, json, math, sys

SCHEMA = "cla625.bench_minutes.live.v1"
TH = {
    "VS_PSR": 0.5, "VS_PMSD": 6.0, "VS_ASK": 0.80,          # volatile-minutes starter (CLA-161/346, unchanged)
    "BENCH_PSR": 0.5, "BENCH_VM": 20.0, "BENCH_MID": 0.80,  # next-man-up bench YES floor
    "MOVE": 0.02,                                            # Kalshi mid move T-6h -> last quote
    "WIDE": 0.05, "QUOTE_AGE_S": 600, "NEWS_WAIT_S": 1200, "SNAP_AGE_S": 1200,
    "BLOWOUT_SPREAD": 10.0, "DEEP_N10M": 9.6,
    "LIVE_NO_HAIRCUT_P": 0.90, "LIVE_NO_HAIRCUT": 0.02,      # halftime NO re-price top bucket ran ~2 pp hot
}
PLAYER_MARKETS = {"player_points", "player_rebounds", "player_assists", "player_threes"}


def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def halftime_simple(leg):
    """CLA-609 tier-neutral halftime re-price, no minutes-budget term (CLA-625 P5/P8b)."""
    lv = leg.get("live") or {}
    if lv.get("h1pts") is None or lv.get("l10_pts_mean") is None:
        return None
    mu, sd = lv["l10_pts_mean"], (lv.get("l10_pts_sd") or 0.0)
    need = leg["thr"] - lv["h1pts"]
    if need <= 0:
        return 1.0 if leg["side"] == "yes" else 0.0
    s = max(sd, 0.3 * mu, 2.0) / math.sqrt(2)
    p_yes = phi((0.5 * mu - need + 0.5) / s)
    p = p_yes if leg["side"] == "yes" else 1 - p_yes
    if leg["side"] == "no" and p >= TH["LIVE_NO_HAIRCUT_P"]:
        p -= TH["LIVE_NO_HAIRCUT"]
    return round(p, 4)


def evaluate(leg):
    flags, gates = [], []
    mid = leg.get("ml")
    ask, bid = leg.get("ask"), leg.get("bid")
    player = leg.get("mk") in PLAYER_MARKETS
    starter = (leg.get("psr") or 0) >= TH["VS_PSR"]
    vs = starter and leg.get("pmsd") is not None and leg["pmsd"] >= TH["VS_PMSD"]
    vm = leg.get("vm") or 0.0
    t_eval = leg.get("t_eval")
    mv = (mid - leg["me"]) if (mid is not None and leg.get("me") is not None) else None

    # hard gates (restatements of standing rules)
    if player and leg["side"] == "yes" and not leg.get("series_prot"):
        gates.append("I1_PROT_REQUIRED")
    st = (leg.get("own_status") or "Not listed")
    if st.startswith("Out") or st.startswith("Doubtful"):
        gates.append("G1_OWN_OUT_BLOCK")
    elif st != "Not listed" and leg["side"] == "yes":
        gates.append("G1_OWN_LISTED_BLOCK_YES")
    if ask is None or bid is None or (ask - bid) > TH["WIDE"] + 1e-9:
        gates.append("G0_WIDE_OR_ONE_SIDED_QUOTE")
    if t_eval is not None and leg.get("tq") is not None and t_eval - leg["tq"] > TH["QUOTE_AGE_S"]:
        gates.append("G0_STALE_QUOTE_REQUOTE")
    stamps = leg.get("out_stamps") or []
    if leg.get("tq") is not None and any(s > leg["tq"] for s in stamps):
        gates.append("G2_NEWS_AFTER_QUOTE_REQUOTE")
    if t_eval is not None and any(0 <= t_eval - s < TH["NEWS_WAIT_S"] for s in stamps):
        gates.append("G2_NEWS_UNDER_20MIN_WAIT")
    if t_eval is not None and leg.get("injury_snapshot_ts") is not None and t_eval - leg["injury_snapshot_ts"] > TH["SNAP_AGE_S"]:
        gates.append("G3_INJURY_SNAPSHOT_STALE")

    # shadow research flags (no effect on p, stake or selection until promoted)
    if player and vs and leg["side"] == "no" and (ask or 0) >= TH["VS_ASK"]:
        flags.append("S1_VS_NO_CEILING_VETO")
        if mv is not None and abs(mv) >= TH["MOVE"]:
            flags.append("S1b_VS_BOOK_MOVED")       # flag is weak when the book already moved
        elif vm == 0:
            flags.append("S1c_VS_QUIET_BOOK")       # strongest cell: no news, flat mid
    if player and not starter and leg["side"] == "yes" and vm >= TH["BENCH_VM"] and (mid or 0) >= TH["BENCH_MID"]:
        flags.append("S2_BENCH_NEXT_MAN_YES_DOWNRANK")
    if player and starter and leg.get("tsp") is not None and abs(leg["tsp"]) >= TH["BLOWOUT_SPREAD"]:
        flags.append("B0_BLOWOUT_SPREAD_MINUTES_INFO")
    if leg.get("b_n10m") is not None and leg["b_n10m"] >= TH["DEEP_N10M"] and player and leg["side"] == "yes" and (ask or 0) >= 0.90:
        flags.append("S3_DEEP_ROTATION_YES90_WATCH")
    p_live = halftime_simple(leg) if leg.get("live") else None
    if p_live is not None and vs and leg["side"] == "no":
        flags.append("L1_VS_NO_LIVE_WATCH")

    blocked = bool(gates)
    return {"schema": SCHEMA, "slate": leg.get("sd"), "g": leg.get("g"), "tm": leg.get("tm"), "player": leg.get("nm"),
            "mk": leg.get("mk"), "thr": leg.get("thr"), "side": leg.get("side"), "ask": ask, "bid": bid,
            "mid": None if mid is None else round(mid, 4), "mid_move_6h": None if mv is None else round(mv, 4),
            "psr": leg.get("psr"), "pmsd": None if leg.get("pmsd") is None else round(leg["pmsd"], 2), "pmm": leg.get("pmm"),
            "vs": vs, "starter": starter, "vm": vm, "n_out": len(stamps), "tsp": leg.get("tsp"), "b_n10m": leg.get("b_n10m"),
            "gates": gates, "flags": flags, "blocked_by_gate": blocked, "p_leg": None if mid is None else round(mid, 4),
            "p_live_halftime": p_live, "p_shift": 0.0, "stake_delta_usd": 0.0, "action": "NONE"}


def from_j625(r):
    """adapt a j625.jsonl replay row (historical) to the evaluate() input"""
    leg = dict(r)
    leg["t_eval"] = r.get("tq")
    leg["series_prot"] = r.get("src") == "prot"
    leg["own_status"] = r.get("inj")
    leg["b_n10m"] = (r.get("b") or {}).get("n10m")
    leg["out_stamps"] = []  # replay rows carry counts, not stamps; reconstruct from counts
    if r.get("nout"):
        lag = r.get("out_lag_min")
        base = (r["tq"] - 60 * lag) if (lag is not None and r.get("tq")) else None
        leg["out_stamps"] = [base] * (r["nout"] - (r.get("out_after_q") or 0)) + [r["tq"] + 60] * (r.get("out_after_q") or 0) if base else []
    leg["injury_snapshot_ts"] = None
    return leg


def selftest():
    base = {"sd": "2026-12-25", "g": "x", "tm": "AAA", "nm": "P", "mk": "player_points", "thr": 20, "side": "no",
            "ask": 0.90, "bid": 0.88, "ml": 0.89, "me": 0.89, "tq": 1000, "t_eval": 1000, "psr": 0.8, "pmsd": 6.0, "pmm": 30,
            "series_prot": True, "own_status": "Not listed", "vm": 0, "out_stamps": [], "tsp": -3, "b_n10m": 9.0}
    a = evaluate(base)
    assert "S1_VS_NO_CEILING_VETO" in a["flags"] and "S1c_VS_QUIET_BOOK" in a["flags"] and not a["gates"], a
    b = evaluate(dict(base, pmsd=5.99))
    assert "S1_VS_NO_CEILING_VETO" not in b["flags"]
    c = evaluate(dict(base, me=0.86))
    assert "S1b_VS_BOOK_MOVED" in c["flags"] and "S1c_VS_QUIET_BOOK" not in c["flags"]
    d = evaluate(dict(base, side="yes", psr=0.2, vm=24.0, ml=0.86, series_prot=False))
    assert "S2_BENCH_NEXT_MAN_YES_DOWNRANK" in d["flags"] and "I1_PROT_REQUIRED" in d["gates"]
    e = evaluate(dict(base, out_stamps=[1100], t_eval=1150))
    assert "G2_NEWS_AFTER_QUOTE_REQUOTE" in e["gates"] and "G2_NEWS_UNDER_20MIN_WAIT" in e["gates"]
    f = evaluate(dict(base, ask=0.92, bid=0.86))
    assert "G0_WIDE_OR_ONE_SIDED_QUOTE" in f["gates"]
    g = evaluate(dict(base, bid=None))
    assert "G0_WIDE_OR_ONE_SIDED_QUOTE" in g["gates"]
    h = evaluate(dict(base, side="yes", own_status="Questionable"))
    assert "G1_OWN_LISTED_BLOCK_YES" in h["gates"]
    i = evaluate(dict(base, live={"h1pts": 12, "l10_pts_mean": 20, "l10_pts_sd": 5}))
    assert i["p_live_halftime"] is not None and 0 <= i["p_live_halftime"] <= 1 and "L1_VS_NO_LIVE_WATCH" in i["flags"]
    j = evaluate(dict(base, live={"h1pts": 25, "l10_pts_mean": 20, "l10_pts_sd": 5}))
    assert j["p_live_halftime"] == 0.0
    k = evaluate(dict(base, psr=None, pmsd=None))
    assert not k["vs"] and not k["starter"]
    for row in (a, b, c, d, e, f, g, h, i, j, k):
        assert row["p_shift"] == 0.0 and row["stake_delta_usd"] == 0.0 and row["action"] == "NONE"
    print("selftest ok: 11 cases")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--replay")
    ap.add_argument("--slate")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if a.replay:
        n = 0
        with open(a.replay) as f, open(a.out, "w") as o:
            for line in f:
                r = json.loads(line)
                if r.get("sd") != a.slate or r.get("tip") is None or r.get("src") != "panel":
                    continue
                o.write(json.dumps(evaluate(from_j625(r))) + "\n")
                n += 1
        print("rows", n, file=sys.stderr)


if __name__ == "__main__":
    main()
