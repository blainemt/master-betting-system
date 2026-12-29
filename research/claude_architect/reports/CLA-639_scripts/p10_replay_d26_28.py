"""CLA-639 p10: replay the shadow gate on the Dec 26-28 placer records (placement-time fields only).

No settlement or outcome field is read (Dec 27+ results stay sealed). The placer records hold no
re-read and no sharp-at-quote snapshot, so two variants are run: 'as_recorded' (missing re-read counts
against the ticket, as the gate would in production) and 'reread_assumed' (re-read check waived) to show
the remaining reasons.
"""
import json, glob, os, re, collections, sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cla639_rfq_live_gate as G


def ts(s):
    if not s:
        return None
    d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()

TIER = {"Not listed": "NOT_LISTED", "Active": "NOT_LISTED", "Out": "OUT", "Doubtful": "DOUBTFUL", "Questionable": "Q_FRESH",
        "Probable": "PROBABLE"}
recs = []
for f in sorted(glob.glob("/workspace/master-betting/data/real_bets/2026-12-2[678]_*.json")):
    d = json.load(open(f))
    if not isinstance(d, dict) or not d.get("legs") or not d.get("fill_multiple"):
        continue
    q = d.get("chosen_quote") or {}
    now = ts(q.get("created_ts")) or ts(d.get("ts_pt"))
    if now is None:
        continue
    legs = []
    for l in d["legs"]:
        legs.append({"ticker": l.get("ticker"), "side": l.get("side"), "sport": l.get("sport"),
                     "side_ask": l.get("side_ask"), "side_bid": l.get("side_bid"), "start_s": ts(l.get("start_utc")),
                     "injury_tier": TIER.get(l.get("injury_status")) if l.get("injury_status") else None,
                     "injury_snapshot_age_min": None, "sharp_p_now": None, "sharp_p_at_quote": None,
                     "sharp_age_min": l.get("sharp_age_min"), "sharp_kind": "game" if l.get("sharp_p") is not None else None})
    tag = d.get("tag") or os.path.basename(f)
    m = re.match(r"(.*)_(\d+)X$", tag)
    wave, tgt = (m.group(1), float(m.group(2))) if m else (tag, d.get("target_multiple"))
    recs.append({"file": os.path.basename(f), "tag": tag, "wave": wave, "target": tgt or d.get("target_multiple"),
                 "now": now, "legs": legs, "fill": d["fill_multiple"], "stake": d.get("stake"), "ts_pt": d.get("ts_pt")})
# sibling fills placed earlier in the same wave
by_wave = collections.defaultdict(list)
for r in recs:
    by_wave[r["wave"]].append(r)
out_rows = []
summary = collections.defaultdict(collections.Counter)
reason_counts = collections.defaultdict(collections.Counter)
for variant in ("as_recorded", "reread_assumed"):
    for r in recs:
        sib = [(s["target"], s["fill"]) for s in by_wave[r["wave"]] if s is not r and s["target"] and s["now"] <= r["now"] + 5]
        t = {"ticket_id": r["tag"], "stake": r["stake"], "target_multiple": r["target"], "legs": r["legs"],
             "quote_mult": r["fill"], "sibling_fills": sib,
             "reread": ({"age_s": 0, "asks": {}} if variant == "reread_assumed" else None)}
        tv = G.gate_ticket(t, now_s=r["now"])
        row = G.shadow_row(tv, as_of_utc=datetime.fromtimestamp(r["now"], timezone.utc).isoformat(), slate_date=r["file"][:10], wave=r["wave"])
        row["variant"] = variant
        lvc = collections.Counter(lv["verdict"] for lv in row["leg_verdicts"])
        lrc = collections.Counter(re.sub(r"[0-9.]+", "#", x) for lv in row["leg_verdicts"] for x in lv["reasons"])
        row["leg_verdict_counts"] = dict(lvc)
        row["leg_reason_counts"] = dict(lrc)
        del row["leg_verdicts"]
        out_rows.append(row)
        summary[variant + "|" + r["file"][:10]][tv.verdict] += 1
        for x in tv.reasons:
            reason_counts[variant][re.sub(r"[0-9.,]+", "#", x.split(":")[0])] += 1
with open(os.path.join(HERE, "shadow_replay_d26_28.jsonl"), "w") as f:
    for row in out_rows:
        f.write(json.dumps(row) + "\n")
res = {"tickets": len(recs), "verdicts": {k: dict(v) for k, v in summary.items()},
       "ticket_reasons": {k: dict(v.most_common(20)) for k, v in reason_counts.items()}}
legr = collections.Counter()
for row in out_rows:
    if row["variant"] == "as_recorded":
        for k, v in row["leg_reason_counts"].items():
            legr[k] += v
res["leg_reasons_ticket_legs"] = dict(legr.most_common(15))
json.dump(res, open(os.path.join(HERE, "p10_out.json"), "w"), indent=1)
print(json.dumps(res, indent=1))
for row in out_rows:
    if row["variant"] == "reread_assumed" and row["slate_date"] >= "2026-12-27":
        print(row["ticket_id"], row["verdict"], row["posted_ask"], row["quote_mult"], round(row["hidden_spread_per_leg"] * 100, 2), row["wide_share"], row["ev_per_dollar_anchor"], row["leg_verdict_counts"])
