#!/usr/bin/env python3
"""Print the placement-time facts quoted in the CLA-301 report so each can be checked by eye.

    python3 -B -I verify_report_facts.py

Reads only files in this folder (extracts written earlier today). No results for Dec 27 games are read.
"""
import collections
import json
import math
import os
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))


def rows(name):
    with open(os.path.join(HERE, name)) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main():
    rec = rows("receipts_placement.jsonl")
    print("receipt keys:", sorted(rec[-1].keys()))
    print("receipt leg keys:", sorted(rec[-1]["legs"][0].keys()))
    time_keys = [k for k in rec[-1] if any(s in k.lower() for s in ("time", "placed", "ts", "at"))]
    print("time-like keys:", time_keys)
    print()
    for t in rec:
        f = t["file"]
        legs = t["legs"]
        A = math.prod(l["side_ask"] for l in legs)
        ny = sum(1 for l in legs if (l.get("side") or "yes") == "yes")
        fp = t.get("fill_price")
        if not f.startswith("2026-12-27"):
            print(f[:40].ljust(42), "legs", len(legs), "yes", ny, "posted %.1f" % (1 / A), "fill", fp,
                  "gap", None if not fp else round(fp - A, 5),
                  "bids", sum(1 for l in legs if l.get("side_bid")),
                  "starts", sum(1 for l in legs if l.get("start_utc")),
                  "t", [t.get(k) for k in time_keys][:3])
    print()
    print("collection by file date", sorted(collections.Counter((t["file"][:10], t.get("collection")) for t in rec).items(), key=str))
    print("market ticker series by file date", sorted(collections.Counter(
        (t["file"][:10], (t.get("market_ticker") or "none").split("-")[0]) for t in rec).items(), key=str))
    d27 = [t for t in rec if t["file"].startswith("2026-12-27")]
    print("d27 audit verdicts", collections.Counter(t.get("prebet_audit_verdict") for t in d27),
          "protected_picks", collections.Counter(t.get("protected_picks") for t in d27))
    print("d27 fill prices", sorted({t.get("fill_price") for t in d27 if t.get("fill_price")}))
    print()
    T = rows("shadow_rfq_tickets_2026-12-27_placed.jsonl")
    print("actual block", T[0].get("actual"))
    print("ticket keys", len(T[0]), sorted(T[0].keys()))
    for t in T:
        print(t["ticket_id"].ljust(22), "as_of", t["as_of"], "mins_first", t["mins_to_first_start"],
              "yes_share", t["yes_share"], "n_prot_yes", t["n_prot_yes"], "max_per_game", t["max_per_game"],
              "games", t.get("n_games"), t["audit_verdict"], t["flags"])
    L = rows("shadow_rfq_legs_2026-12-27_placed.jsonl")
    print()
    print("leg keys", len(L[0]), list(L[0].keys()))
    print("sport x class", sorted(collections.Counter((l["sport"], l["leg_class"]) for l in L).items()))
    print("games by sport", {s: len({l["game_id"] for l in L if l["sport"] == s}) for s in sorted({l["sport"] for l in L})})
    print("p_hit_src", collections.Counter(l["p_hit_src"] for l in L))
    for side in ("no", "yes"):
        a = sorted(l["ask"] for l in L if l["side"] == side)
        print(side, "legs", len(a), "ask p10/p50/p90", a[len(a) // 10], st.median(a), a[9 * len(a) // 10], "min", a[0], "max", a[-1])
    w = collections.defaultdict(list)
    for l in L:
        w[l["leg_class"]].append(l["width"])
    print("median width by class", {k: round(st.median(v), 4) for k, v in w.items()})
    P = rows("pool_2026-12-27_1200.jsonl")
    print()
    print("pool rows", len(P), "keys", sorted(P[0].keys()))
    print("pool logged", min(p["logged_at"] for p in P), max(p["logged_at"] for p in P))
    print("pool tips", min(p["tip"] for p in P), max(p["tip"] for p in P))
    print("pool sport", collections.Counter(p["sport"] for p in P), "side", collections.Counter(p["side"] for p in P))
    a = sorted(p["ask"] for p in P)
    print("pool ask p10/p50/p90", a[len(a) // 10], st.median(a), a[9 * len(a) // 10])
    S = json.load(open(os.path.join(HERE, "sealed_forecast_2026-12-27.json")))
    print()
    print("sealed keys", sorted(S.keys()) if isinstance(S, dict) else type(S))
    for k in ("written_at", "as_of", "note", "sources"):
        if isinstance(S, dict) and k in S:
            print(k, S[k])


if __name__ == "__main__":
    main()
