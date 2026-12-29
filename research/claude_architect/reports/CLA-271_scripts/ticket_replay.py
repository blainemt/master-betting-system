#!/usr/bin/env python3
"""Run the CLA-271 leg and ticket functions over real placed Kalshi tickets.

Usage (from research/claude_architect/reports/):
  python3 -I CLA-271_scripts/ticket_replay.py CLA-175_scripts/tl.jsonl CLA-185_scripts/panel.jsonl CLA-271_scripts

tl.jsonl carries the placed ask and the leg result but no bid, so audit_est equals the placed ask here.
The model probability is the tracker's last pre-game cal_p where the leg was tracked (NBA, NCAAB, NHL)."""
import json
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla271_gap_context as g  # noqa: E402

FROM, SPLIT = "2026-12-03", "2026-12-16"


def cell(rows):
    n = len(rows)
    if n == 0:
        return {"n": 0}
    gap, se = g.cluster_mean_se(rows, lambda r: r["y"] - r["ask"])
    hit = sum(r["y"] for r in rows) / n
    binom = (hit * (1 - hit) / n) ** 0.5
    return {"n": n, "dates": len({r["d"] for r in rows}), "hit": hit, "mean_ask": sum(r["ask"] for r in rows) / n,
            "gap": gap, "se": max(se or 0.0, binom), "brier_ask": sum((r["y"] - r["ask"]) ** 2 for r in rows) / n}


def main(tl_path, panel_path, out_dir):
    cp = {}
    for r in g.read_jsonl(panel_path):
        q = r.get("L")
        if q and q.get("cp") is not None:
            cp[r["l"]] = q["cp"]
    tickets = defaultdict(list)
    for r in g.read_jsonl(tl_path):
        if r["d"] < FROM or r.get("y") is None:
            continue
        tickets[r["tk"]].append(r)
    legs_seen, leg_rows, trows = set(), [], []
    xtab = defaultdict(int)
    for tk, rows in tickets.items():
        for r in rows:                      # every placed leg with a usable ask, whatever the ticket
            key = (r["m"] + ":" + r["s"], r["d"])
            if key in legs_seen or not g.usable_ask(r.get("a")):
                continue
            legs_seen.add(key)
            f = g.leg_features(r["sp"], cp.get(key[0]), r["a"], None, series=r["ser"], side=r["s"], ticker=key[0])
            f.update({"d": r["d"], "y": r["y"], "cls_ledger": r.get("cls")})
            leg_rows.append(f)
            xtab["%s -> %s" % (r.get("cls"), f["leg_class"])] += 1
        if any(r.get("a") is None for r in rows):
            continue
        feats = []
        for r in rows:
            f = g.leg_features(r["sp"], cp.get(r["m"] + ":" + r["s"]), r["a"], None, series=r["ser"], side=r["s"],
                               ticker=r["m"] + ":" + r["s"])
            f.update({"d": r["d"], "y": r["y"], "cls_ledger": r.get("cls")})
            feats.append(f)
        if not all(g.usable_ask(f["ask"]) for f in feats):
            continue
        t = g.ticket_audit(tk, feats, rows[0]["stake"], protected_picks=None)
        t.update({"d": max(r["d"] for r in rows), "misses": sum(1 - f["y"] for f in feats),
                  "won": int(all(f["y"] == 1 for f in feats)),
                  "n_prot_under_96": sum("prot_yes_under_96c" in f["flags"] for f in feats),
                  "n_model_above": sum("model_above_price_5pp" in f["flags"] for f in feats),
                  "n_swap": len(t["swap_legs"])})
        trows.append(t)
    g.write_jsonl(os.path.join(out_dir, "shadow_tickets_replay.jsonl"), trows)

    def tcell(rows):
        if not rows:
            return {"tickets": 0}
        return {"tickets": len(rows), "dates": len({r["d"] for r in rows}),
                "stake_usd": round(sum(r["stake_usd"] for r in rows), 2),
                "legs": sum(r["n_legs"] for r in rows),
                "expected_misses": round(sum(r["expected_misses_audit"] for r in rows), 2),
                "misses": sum(r["misses"] for r in rows),
                "expected_wins": round(sum(r["joint_p_audit"] for r in rows), 3), "wins": sum(r["won"] for r in rows)}

    res = {"tickets_priced": len(trows), "unique_legs": len(leg_rows),
           "ncaab_legs_with_cal_p": sum(1 for l in leg_rows if l["sport"] == "ncaab" and l["cal_p"] is not None),
           "class_crosstab_ledger_to_prototype": dict(sorted(xtab.items())), "ticket": {}, "leg": {}}
    for win, sel in (("claim", [t for t in trows if t["d"] <= SPLIT]), ("fwd", [t for t in trows if t["d"] > SPLIT])):
        res["ticket"][win] = {"all": tcell(sel),
                              "has_prot_under_96": tcell([t for t in sel if t["n_prot_under_96"] > 0]),
                              "no_prot_under_96": tcell([t for t in sel if t["n_prot_under_96"] == 0]),
                              "has_model_above": tcell([t for t in sel if t["n_model_above"] > 0]),
                              "has_swap": tcell([t for t in sel if t["n_swap"] > 0]),
                              "three_sport": tcell([t for t in sel if "THREE_SPORT_TICKET_SPLIT_RULE" in t["ticket_flags"]])}
    for win, sel in (("claim", [l for l in leg_rows if l["d"] <= SPLIT]), ("fwd", [l for l in leg_rows if l["d"] > SPLIT])):
        prot = [l for l in sel if l["leg_class"] == "PROT_YES"]
        res["leg"][win] = {
            "prot_yes_under_96c": cell([l for l in prot if "prot_yes_under_96c" in l["flags"]]),
            "prot_yes_90_to_96c": cell([l for l in prot if 0.90 <= l["ask"] < 0.96]),
            "prot_yes_96c_plus": cell([l for l in prot if l["ask"] >= 0.96]),
            "yes_prop_prot_missing": cell([l for l in sel if "prot_missing" in l["flags"]]),
            "no_ceil_90_plus": cell([l for l in sel if l["leg_class"] == "NO_CEIL" and l["ask"] >= 0.90]),
            "tail_90_plus": cell([l for l in sel if l["leg_class"] == "TAIL" and l["ask"] >= 0.90]),
            "ncaab_model_above_price_5pp": cell([l for l in sel if "model_above_price_5pp" in l["flags"]]),
            "ncaab_swap": cell([l for l in sel if l["kalshi_action"] == "SWAP_DIFFERENT_PLAYER_OR_GAME"]),
            "ncaab_raw90_kept": cell([l for l in sel if l["sport"] == "ncaab" and l["counts_as_90_capped"]]),
        }
    with open(os.path.join(out_dir, "res_ticket_replay.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
