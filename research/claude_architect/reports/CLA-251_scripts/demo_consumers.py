#!/usr/bin/env python3
"""CLA-251 demo: how the three consumers read the shadow rows (reads JSONL only).

Run:  python3 -B demo_consumers.py   -> demo_audit_output.json
Takes the largest all-NBA placed ticket of the last ledger slate, rebuilds the
as-of rows for its players and prints the pre-bet audit and post-mortem views.
"""
import json
import os
from collections import defaultdict

import bench_minutes_stability as B
from backtest_cla251 import G147, PLACED

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    idx = B.BoxIndex.from_games(B.load_jsonl(G147))
    legs = [l for l in B.load_jsonl(PLACED) if l.get("sport") == "nba" and l.get("player_id")]
    last = max(l["slate_date"] for l in legs)
    tickets = defaultdict(list)
    for l in legs:
        if l["slate_date"] == last:
            tickets[l["combo"]].append(l)
    combo, tl = max(tickets.items(), key=lambda kv: len(kv[1]))
    rows = {}
    for l in tl:
        rows[str(l["player_id"])] = B.player_row(
            idx, {"id": l["player_id"], "nm": l.get("player")}, last, "demo")
    audit_legs = [{"ticker": l["ticker"], "side": l["side"], "ask": l["ask"], "player_id": l["player_id"]} for l in tl]
    audit = B.audit_ticket(audit_legs, rows, "kalshi")
    pm = []
    for l in tl:
        row = rows[str(l["player_id"])]
        pm.append({"ticker": l["ticker"], "side": l["side"], "ask": l["ask"], "result": l["result"],
                   "minutes": l.get("minutes"), "pmm": row["pmm"], "pmsd": row["pmsd"],
                   "tags": B.postmortem_tags({"side": l["side"], "hit": int(l["result"] == "hit")}, row,
                                             l.get("minutes"), l.get("game_margin_abs"))})
    out = {"slate": last, "combo": combo, "pre_bet_audit": audit, "post_mortem": pm}
    with open(os.path.join(HERE, "demo_audit_output.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
