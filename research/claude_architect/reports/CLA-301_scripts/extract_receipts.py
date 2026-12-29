#!/usr/bin/env python3
"""CLA-301: placement-time extract of real Kalshi combo receipts.

Reads data/real_bets/<slate>_<label>.json (one directory, no recursion) and
writes one JSON line per placed ticket holding ONLY fields that existed at
placement: the legs' quotes, the fill price, stake, contracts and fee.
Fields are whitelisted, so a settlement or grade field added to a receipt
later is never read out. No database, no network.

    python3 -B -I extract_receipts.py <repo_root> <out.jsonl> [slate_prefix ...]
"""
import glob
import json
import os
import sys

LEG_KEYS = ("ticker", "side", "sport", "series", "kind", "leg_type", "protected",
            "side_ask", "side_bid", "yes_ask", "yes_bid", "no_ask", "no_bid",
            "start_utc", "phase", "model_p", "sharp_p", "best_p", "rank_p",
            "player", "game_key", "player_key", "rung", "line", "injury_status")
TOP_KEYS = ("tag", "ts_pt", "slate_date", "live", "placed", "decision", "stake",
            "requested_stake", "contracts", "fee", "posted_mult", "filled_mult",
            "fill_multiple", "all_in", "allin", "fill_to_fair", "fill_over_fair",
            "target_multiple", "market_ticker", "n_legs", "protected_picks",
            "prot_legs", "collection", "prebet_audit_verdict", "placer", "side_ask")


def main(root, out, prefixes):
    rows = []
    for pre in prefixes:
        for path in sorted(glob.glob(os.path.join(root, "data", "real_bets", pre + "*.json"))):
            try:
                with open(path) as fh:
                    d = json.load(fh)
            except (OSError, ValueError):
                continue
            if not isinstance(d, dict) or not isinstance(d.get("legs"), list):
                continue
            legs = [{k: l.get(k) for k in LEG_KEYS} for l in d["legs"] if isinstance(l, dict)]
            if not legs or all(l["side_ask"] is None for l in legs):
                continue
            row = {k: d.get(k) for k in TOP_KEYS}
            row["file"] = os.path.basename(path)
            fills = d.get("fills") or []
            n = sum(float(f.get("count_fp") or 0) for f in fills if isinstance(f, dict))
            row["fill_contracts"] = n
            row["fill_price"] = (sum(float(f["yes_price_dollars"]) * float(f["count_fp"]) for f in fills) / n) if n else None
            row["fill_fee"] = sum(float(f.get("fee_cost") or 0) for f in fills if isinstance(f, dict))
            row["fill_time_utc"] = min((f.get("created_time") for f in fills if f.get("created_time")), default=None)
            cq = d.get("chosen_quote") or {}
            row["quote_price"] = (1 - float(cq["no_bid_dollars"])) if cq.get("no_bid_dollars") else None
            row["legs"] = legs
            rows.append(row)
    with open(out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print(json.dumps({"tickets": len(rows), "out": out}))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:] or ["2026-12-2"])
