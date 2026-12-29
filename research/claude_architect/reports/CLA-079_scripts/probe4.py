"""CLA-079 probe 4: print top-level (non-leg) fields of representative rows, compactly."""
import json, sys
path = sys.argv[1]
rows = [json.loads(l) for l in open(path) if l.strip()]
BIG = ("legs", "receipt_legs", "missed_legs_detail", "protected_picks_legs", "missed_legs", "hit_legs_final", "voided_legs", "missed_legs_final", "leg_hits", "reused_legs", "pregame_legs", "live_legs", "protected_legs", "unfinalized_legs", "note", "strategy", "protection_note", "preflight", "recheck", "snap", "pool_built", "base", "approval", "gate", "post_placement_verification", "per_ticker_spend_checks", "calibration", "build_env", "place_env", "EV_note", "stake_note", "newly_missed_legs", "hit_legs", "games", "fill_row", "order", "fills")
def slim(r):
    out = {}
    for k, v in r.items():
        if k in BIG:
            if isinstance(v, (list, dict)):
                out[k] = "<%s len %d>" % (type(v).__name__, len(v))
            else:
                out[k] = str(v)[:60]
        else:
            s = json.dumps(v)
            out[k] = v if len(s) < 700 else s[:700] + "..."
    return out
def show(label, pred, k=1, legs=1):
    c = 0
    for i in range(len(rows) - 1, -1, -1):
        r = rows[i]
        if pred(r):
            print("====", label, "row", i)
            print(json.dumps(slim(r)))
            L = r.get("legs")
            if isinstance(L, list) and L and legs:
                print("  leg0:", json.dumps(L[0])[:900])
            for kk in ("fills", "order"):
                if kk in r:
                    print("  %s:" % kk, json.dumps(r[kk])[:500])
            c += 1
            if c >= k:
                break
    if c == 0:
        print("====", label, "NONE")
which = sys.argv[2]
if which == "a":
    show("chosen_quote+legs latest", lambda r: "chosen_quote" in r and isinstance(r.get("legs"), list), 2)
    show("all_quotes", lambda r: "all_quotes" in r, 1)
    show("quotes", lambda r: "quotes" in r, 1)
    show("quotes_seen", lambda r: "quotes_seen" in r, 1)
elif which == "b":
    show("leg_grades", lambda r: r.get("row_type") == "leg_grades", 1)
    show("quoted_mult", lambda r: "quoted_mult" in r, 1)
    show("rfq_attempts", lambda r: "rfq_attempts" in r, 1)
    show("skipped_quotes", lambda r: "skipped_quotes" in r, 1)
elif which == "c":
    show("api_backfill combo", lambda r: r.get("source") == "api_backfill_20261201" and r.get("mode") == "combo", 1)
    show("api_backfill none", lambda r: r.get("source") == "api_backfill_20261201" and r.get("mode") is None, 1)
    show("results_grading_morning", lambda r: r.get("source") == "results_grading_morning_20261223", 1)
    show("dec03_hp", lambda r: r.get("source") == "dec03_hp" and isinstance(r.get("legs"), list), 1)
    show("mve_rfq nov", lambda r: r.get("mode") == "mve_rfq" and not isinstance(r.get("legs"), list), 1)
    show("rfq field", lambda r: isinstance(r.get("rfq"), dict), 1)
