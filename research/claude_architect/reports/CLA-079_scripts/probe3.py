"""CLA-079 probe 3: sample rows with chosen_quote / all_quotes / leg_grades; legs truncated."""
import json, sys
path = sys.argv[1]
rows = [json.loads(l) for l in open(path) if l.strip()]
def trunc(r, n=2, cap=5000):
    r = dict(r)
    for k in ("legs", "all_quotes", "quotes", "receipt_legs", "missed_legs_detail", "fills", "protected_picks_legs", "missed_legs", "hit_legs_final", "voided_legs", "missed_legs_final", "leg_hits", "games", "reused_legs", "pregame_legs", "live_legs", "protected_legs", "unfinalized_legs"):
        if isinstance(r.get(k), list) and len(r[k]) > n:
            r[k] = r[k][:n] + ["...%d more" % (len(r[k]) - n)]
        if isinstance(r.get(k), dict) and len(r[k]) > 4:
            r[k] = {kk: r[k][kk] for kk in list(r[k])[:4]}
    return json.dumps(r)[:cap]
def show(label, pred, k=1):
    c = 0
    for i in range(len(rows) - 1, -1, -1):
        r = rows[i]
        if pred(r):
            print("====", label, "row", i)
            print(trunc(r))
            c += 1
            if c >= k:
                break
    if c == 0:
        print("====", label, "NONE")
show("chosen_quote+legs latest", lambda r: "chosen_quote" in r and isinstance(r.get("legs"), list))
show("all_quotes", lambda r: "all_quotes" in r)
show("quotes", lambda r: "quotes" in r)
show("quotes_seen", lambda r: "quotes_seen" in r)
show("leg_grades", lambda r: r.get("row_type") == "leg_grades")
show("quoted_mult", lambda r: "quoted_mult" in r)
show("pct_of_posted_quote", lambda r: "pct_of_posted_quote" in r)
show("rfq_attempts", lambda r: "rfq_attempts" in r)
show("skipped_quotes", lambda r: "skipped_quotes" in r)
show("api_backfill combo", lambda r: r.get("source") == "api_backfill_20261201" and r.get("mode") == "combo")
show("results_grading_morning", lambda r: r.get("source") == "results_grading_morning_20261223")
