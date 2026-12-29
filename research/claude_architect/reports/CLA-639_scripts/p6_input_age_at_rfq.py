"""CLA-639 p6: how old were the inputs when the RFQ was accepted? (Dec 26-28 placer records)

Reads data/real_bets/2026-12-2[678]_*.json (one directory listing, no recursion). Uses placement-time
fields only: leg prices, phase, start_utc, model_generated, sharp_* fields, chosen_quote.created_ts,
fills[].created_time. No outcome or settlement field is read, so the sealed Dec 27+ results stay sealed.
"""
import json, glob, os, statistics, collections
from datetime import datetime, timezone

OUT = "/workspace/master-betting/research/claude_architect/reports/CLA-639_scripts/"
files = sorted(glob.glob("/workspace/master-betting/data/real_bets/2026-12-2[678]_*.json"))


def ts(s):
    if not s:
        return None
    s = str(s).replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.timestamp()

tickets = []
leg_rows = []
for f in files:
    try:
        d = json.load(open(f))
    except Exception:
        continue
    if not isinstance(d, dict) or not d.get("legs"):
        continue
    q = d.get("chosen_quote") or {}
    t_q = ts(q.get("created_ts"))
    fl = d.get("fills") or []
    t_f = min([ts(x.get("created_time")) for x in fl if ts(x.get("created_time"))] or [None]) if fl else None
    t_ref = t_q or t_f
    starts = [ts(l.get("start_utc")) for l in d["legs"] if ts(l.get("start_utc"))]
    tk = {"file": os.path.basename(f), "tag": d.get("tag"), "placer": d.get("placer"), "placed": d.get("placed"),
          "n": len(d["legs"]), "posted": d.get("posted_mult"), "fill_mult": d.get("fill_multiple"),
          "target": d.get("target_multiple"), "stake": d.get("stake"), "quote_to_fill_s": round(t_f - t_q, 1) if (t_q and t_f) else None,
          "min_to_first_start": round((min(starts) - t_ref) / 60, 1) if (starts and t_ref) else None,
          "n_live_at_quote": sum(1 for s in starts if t_ref and s <= t_ref)}
    tickets.append(tk)
    for l in d["legs"]:
        mg = ts(l.get("model_generated"))
        st = ts(l.get("start_utc"))
        leg_rows.append({"tag": d.get("tag"), "t": l.get("ticker"), "side": l.get("side"), "kind": l.get("leg_type") or l.get("kind"),
                         "ask": l.get("side_ask"), "bid": l.get("side_bid"), "spread": l.get("spread"),
                         "model_p": l.get("model_p"), "sharp_p": l.get("sharp_p"), "sharp_age_min": l.get("sharp_age_min"),
                         "sharp_source": l.get("sharp_source"), "prob_source": l.get("prob_source"),
                         "model_age_h": round((t_ref - mg) / 3600, 2) if (mg and t_ref) else None,
                         "min_to_start": round((st - t_ref) / 60, 1) if (st and t_ref) else None,
                         "phase": l.get("phase"), "injury_status": l.get("injury_status")})

with open(OUT + "rfq_input_age_d26_28.jsonl", "w") as fh:
    for r in leg_rows:
        fh.write(json.dumps(r) + "\n")


def q(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(p * len(v)))] if v else None

out = {"n_files": len(files), "n_tickets": len(tickets), "n_ticket_legs": len(leg_rows),
       "tickets_by_date": dict(collections.Counter(t["file"][:10] for t in tickets)),
       "placers": dict(collections.Counter(str(t["placer"]) for t in tickets)),
       "placed_true": sum(1 for t in tickets if t["placed"]),
       "quote_to_fill_s": [q([t["quote_to_fill_s"] for t in tickets if t["quote_to_fill_s"] is not None], p) for p in (0.1, 0.5, 0.9)],
       "min_to_first_start_q": [q([t["min_to_first_start"] for t in tickets if t["min_to_first_start"] is not None], p) for p in (0.1, 0.5, 0.9)],
       "tickets_with_live_leg": sum(1 for t in tickets if t["n_live_at_quote"] > 0)}
L = leg_rows
out["legs_with_sharp_p"] = sum(1 for r in L if r["sharp_p"] is not None)
out["sharp_source"] = dict(collections.Counter(str(r["sharp_source"]).split(":")[0] for r in L if r["sharp_p"] is not None))
sa = [r["sharp_age_min"] for r in L if r["sharp_age_min"] is not None]
out["sharp_age_min_q"] = [q(sa, p) for p in (0.1, 0.5, 0.9, 0.99)]
out["sharp_age_over_20m"] = sum(1 for x in sa if x > 20)
out["sharp_age_over_60m"] = sum(1 for x in sa if x > 60)
ma = [r["model_age_h"] for r in L if r["model_age_h"] is not None]
out["model_age_h_q"] = [q(ma, p) for p in (0.1, 0.5, 0.9, 0.99)]
out["model_age_over_6h"] = sum(1 for x in ma if x > 6)
gap = [r["sharp_p"] - r["ask"] for r in L if r["sharp_p"] is not None and r["ask"] is not None]
out["sharp_minus_ask_pp_q"] = [round(100 * q(gap, p), 2) for p in (0.05, 0.25, 0.5, 0.75, 0.95)] if gap else None
out["sharp_below_ask_by_3pp"] = sum(1 for g in gap if g <= -0.03)
out["legs_after_start"] = sum(1 for r in L if r["min_to_start"] is not None and r["min_to_start"] <= 0)
out["legs_phase_live"] = sum(1 for r in L if str(r["phase"]).lower() == "live")
out["injury_status"] = dict(collections.Counter(str(r["injury_status"]) for r in L))
out["spread_ge_5c"] = sum(1 for r in L if r["spread"] is not None and r["spread"] >= 0.045)
out["tickets"] = tickets
json.dump(out, open(OUT + "p6_out.json", "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "tickets"}, indent=1))
for t in tickets:
    print(t)
