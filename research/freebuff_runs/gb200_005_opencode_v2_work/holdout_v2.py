"""GB200-005 v2 - score FROZEN discovery rules ONCE on holdout (ET date >= 2026-12-28).
No selection/tuning here. Verdicts pre-defined:
 nearlock97: CONFIRMED iff hold_n>=10 & hit>=0.97; NOT CONFIRMED iff hold_n>=10 & hit<0.97; else INCONCLUSIVE
 band80:     CONFIRMED iff hold_n>=10 & hit>=0.80; NOT CONFIRMED iff hold_n>=10 & hit<0.80; else INCONCLUSIVE
"""
import json, csv, hashlib
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
FILES = ["research/live_game/capture/2026-12-28.jsonl", "research/live_game/capture/2026-12-29.jsonl"]
FROZEN = "research/freebuff_runs/gb200_005_opencode_v2_work/frozen_rules.json"
OUT = "research/freebuff_runs/gb200_005_opencode_v2_work/holdout_scored.csv"
OUTJ = "research/freebuff_runs/gb200_005_opencode_v2_work/holdout_summary.json"

def et_date(s):
    dt = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(ET).date().isoformat()

finals, states, meta = {}, defaultdict(list), {}
n_pre28 = n_lines = 0
first_keys = None
for path in FILES:
    with open(path) as f:
        for line in f:
            if not line.strip():
                continue
            n_lines += 1
            o = json.loads(line)
            if first_keys is None:
                first_keys = sorted(o.keys())
            if o.get("league") != "nba":
                continue
            ev = str(o.get("event_id"))
            try:
                ed = et_date(o.get("start_utc"))
            except Exception:
                continue
            if ed < "2026-12-28":
                n_pre28 += 1
                continue
            meta.setdefault(ev, ed)
            if o.get("is_final"):
                fa = str(o.get("fetched_at", ""))
                if ev not in finals or fa > finals[ev][0]:
                    finals[ev] = (fa, o.get("margin_home"))
                continue
            if o.get("status") != "in":
                continue
            try:
                period = int(o.get("period")); sec = float(o.get("sec_remaining")); mh = float(o.get("margin_home"))
            except Exception:
                continue
            if period < 1 or period > 4 or mh == 0:
                continue
            states[ev].append((str(o.get("fetched_at", "")), period, sec, mh))

events = []
dropped = 0
for ev, lst in states.items():
    if ev not in finals or finals[ev][1] is None or float(finals[ev][1]) == 0:
        dropped += 1
        continue
    lst.sort(key=lambda x: x[0])
    events.append({"event_id": ev, "date": meta[ev], "final_margin": float(finals[ev][1]), "states": lst})

def reg_rem(p, s):
    return (4 - p) * 720.0 + s

def score(rule, evs):
    scope, T, mmin = rule["scope"], rule["T"], rule["margin_min"]
    ent = []
    for e in evs:
        for fa, period, sec, mh in e["states"]:
            if abs(mh) < mmin:
                continue
            if scope == "A" and (period != 4 or sec > T):
                continue
            if scope == "B" and (period < 3 or reg_rem(period, sec) > T):
                continue
            if scope == "C" and (period < 2 or reg_rem(period, sec) > T):
                continue
            ent.append((e["event_id"], e["date"], 1 if (mh > 0) == (e["final_margin"] > 0) else 0))
            break
    return ent

frozen = json.load(open(FROZEN))
rows = []
for r in frozen:
    ent = score(r, events)
    n = len(ent); hits = sum(w for _, _, w in ent); hit = hits / n if n else None
    if r["tier"] == "nearlock97":
        verdict = "CONFIRMED" if (n >= 10 and hit is not None and hit >= 0.97) else ("NOT CONFIRMED" if n >= 10 else "INCONCLUSIVE")
    else:
        verdict = "CONFIRMED" if (n >= 10 and hit is not None and hit >= 0.80) else ("NOT CONFIRMED" if n >= 10 else "INCONCLUSIVE")
    hmask = hashlib.sha256(",".join(sorted(ev for ev, _, _ in ent)).encode()).hexdigest()[:12] if n else ""
    rows.append({**r, "hold_n": n, "hold_hits": hits, "hold_hit": (round(hit, 4) if hit is not None else None),
                 "hold_dates": sorted(set(d for _, d, _ in ent)), "hold_mask_hash": hmask, "verdict": verdict})

with open(OUT, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["tier", "rule", "mask_hash_disc", "disc_n", "disc_hit", "hold_n", "hold_hits", "hold_hit", "hold_dates", "verdict"])
    for r in rows:
        w.writerow([r["tier"], r["rule"], r["mask_hash"], r["disc_n_games"], r["disc_hit"], r["hold_n"],
                    r["hold_hits"], r["hold_hit"] if r["hold_hit"] is not None else "", ";".join(r["hold_dates"]), r["verdict"]])

def count(rs, key):
    out = {}
    for r in rs:
        out[r[key]] = out.get(r[key], 0) + 1
    return out

# collapse by discovery mask (representative = alphabetically first rule per mask+tier)
reps = {}
for r in sorted(rows, key=lambda z: z["rule"]):
    reps.setdefault((r["tier"], r["mask_hash"]), r)
rep_rows = list(reps.values())
summary = {
    "capture_lines": n_lines, "pre28_nba_rows_excluded": n_pre28, "first_row_keys": first_keys,
    "holdout_games_with_final": len(events), "dropped_no_final": dropped,
    "holdout_dates": sorted(set(e["date"] for e in events)),
    "parameterizations_scored": len(rows),
    "param_verdicts": count(rows, "verdict"),
    "param_verdicts_by_tier": {t: count([r for r in rows if r["tier"] == t], "verdict") for t in ["nearlock97", "band80"]},
    "unique_disc_masks": len(rep_rows),
    "unique_verdicts": count(rep_rows, "verdict"),
    "unique_verdicts_by_tier": {t: count([r for r in rep_rows if r["tier"] == t], "verdict") for t in ["nearlock97", "band80"]},
    "unique_holdout_masks_with_n_ge10": len(set(r["hold_mask_hash"] for r in rep_rows if r["hold_n"] >= 10)),
}
with open(OUTJ, "w") as f:
    json.dump({"summary": summary, "representatives": [{k: r[k] for k in ["tier","rule","mask_hash","hold_mask_hash","disc_n_games","disc_hits","disc_hit","disc_n_dates","wilson_lo","hold_n","hold_hits","hold_hit","hold_dates","verdict"]} | {"folds": r["folds"]} for r in sorted(rep_rows, key=lambda z: (z["tier"], z["rule"]))]}, f, indent=1, sort_keys=True)
print(json.dumps(summary, indent=1))
for r in sorted(rep_rows, key=lambda z: (z["tier"], -(z["hold_hit"] or 0), z["rule"])):
    print(r["tier"], r["verdict"], r["rule"], f"disc {r['disc_hits']}/{r['disc_n_games']}={r['disc_hit']} hold {r['hold_hits']}/{r['hold_n']}={r['hold_hit']}")
