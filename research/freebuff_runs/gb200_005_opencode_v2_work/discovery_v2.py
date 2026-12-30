"""GB200-005 v2 independent recheck - DISCOVERY ONLY (no holdout rows touched).
Stdlib only, streaming. ET slate date from start_utc via America/New_York.
Unit = game-entry (first snapshot per game where rule true). Leader won by final margin.
Freeze criteria are in this file and applied before any holdout script runs.
"""
import json, math, csv, hashlib
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
SRC = "research/gb200_zero_miss/inputs/live_states_preholdout.jsonl"
OUT_LEDGER = "research/freebuff_runs/gb200_005_opencode_v2_work/ledger_discovery.csv"
OUT_FROZEN = "research/freebuff_runs/gb200_005_opencode_v2_work/frozen_rules.json"
OUT_SUMMARY = "research/freebuff_runs/gb200_005_opencode_v2_work/discovery_summary.json"

def et_date(start_utc):
    # formats like 2026-12-09T16:00Z
    s = str(start_utc).replace("Z", "+00:00")
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(ET).date().isoformat()

# --- pass: collect NBA states + finals ---
finals = {}   # event_id -> (fetched_at, margin_home, date_field)
states = defaultdict(list)  # event_id -> list of tuples
event_meta = {}  # event_id -> (et_date, date_field)
date_mismatch = 0
n_lines = n_nba = n_ot = 0
with open(SRC) as f:
    for line in f:
        if not line.strip():
            continue
        n_lines += 1
        o = json.loads(line)
        if o.get("league") != "nba":
            continue
        n_nba += 1
        ev = str(o.get("event_id"))
        try:
            ed = et_date(o.get("start_utc"))
        except Exception:
            continue
        if ev not in event_meta:
            event_meta[ev] = (ed, str(o.get("date")))
            if ed != str(o.get("date")):
                date_mismatch += 1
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
        if period >= 5:
            n_ot += 1
            continue
        if period < 1 or period > 4 or mh == 0:
            continue
        states[ev].append((str(o.get("fetched_at", "")), period, sec, mh))

events = []
dropped_no_final = 0
for ev, lst in states.items():
    if ev not in finals:
        dropped_no_final += 1
        continue
    fm = finals[ev][1]
    if fm is None or float(fm) == 0:
        dropped_no_final += 1
        continue
    ed = event_meta[ev][0]
    if ed >= "2026-12-28":
        continue  # discovery only; preholdout file should have none (counted below in summary check)
    lst.sort(key=lambda x: x[0])
    events.append({"event_id": ev, "date": ed, "final_margin": float(fm), "states": lst})

dates_sorted = sorted(set(e["date"] for e in events))
# folds: contiguous terciles of sorted slate dates
k = len(dates_sorted)
b1, b2 = k // 3, (2 * k) // 3
fold_of_date = {}
for d in dates_sorted:
    i = dates_sorted.index(d)
    fold_of_date[d] = "F1" if i < b1 else ("F2" if i < b2 else "F3")
fold_ranges = {fn: sorted(d for d in dates_sorted if fold_of_date[d] == fn) for fn in ["F1", "F2", "F3"]}

def reg_rem(period, sec):
    return (4 - period) * 720.0 + sec

def entry_hit(rule, evs):
    """rule = (scope, T, margin_min). Return list of (event_id, date, leader_won)."""
    scope, T, mmin = rule
    out = []
    for e in evs:
        for fa, period, sec, mh in e["states"]:
            if abs(mh) < mmin:
                continue
            if scope == "A":  # period==4, clock in period
                if period != 4 or sec > T:
                    continue
            elif scope == "B":  # period>=3, regulation remaining
                if period < 3 or reg_rem(period, sec) > T:
                    continue
            elif scope == "C":  # period>=2, regulation remaining
                if period < 2 or reg_rem(period, sec) > T:
                    continue
            won = 1 if (mh > 0) == (e["final_margin"] > 0) else 0
            out.append((e["event_id"], e["date"], won))
            break
    return out

def binom_p_gt(hits, n, p0):
    if n == 0:
        return 1.0
    return sum(math.comb(n, i) * (p0 ** i) * ((1 - p0) ** (n - i)) for i in range(hits, n + 1))

def wilson_lo(hits, n, z=1.959964):
    if n == 0:
        return 0.0
    ph = hits / n
    den = 1 + z * z / n
    cen = (ph + z * z / (2 * n)) / den
    half = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return max(0.0, cen - half)

def bh(pvals):
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    q = [1.0] * m
    prev = 1.0
    for rank_from_end, idx in enumerate(reversed(order)):
        rank = m - rank_from_end
        val = min(prev, pvals[idx] * m / rank)
        q[idx] = min(1.0, val)
        prev = val
    return q

margins = [1, 3, 5, 8, 10, 12, 15, 20]
grid = []
for T in [60, 120, 180, 300, 420, 600, 720]:
    for m in margins:
        grid.append(("A", T, m))
for T in [300, 600, 900, 1440, 2160]:
    for m in margins:
        grid.append(("B", T, m))
for T in [1440, 2160]:
    for m in [5, 8, 10, 12, 15, 20]:
        grid.append(("C", T, m))

def rule_name(r):
    s, T, m = r
    if s == "A":
        return f"period==4 & sec_in_period<={T} & lead>={m}"
    if s == "B":
        return f"period>=3 & reg_rem<={T} & lead>={m}"
    return f"period>=2 & reg_rem<={T} & lead>={m}"

rows = []
for r in grid:
    ent = entry_hit(r, events)
    n = len(ent); hits = sum(w for _, _, w in ent)
    hit = hits / n if n else 0.0
    fold_stats = {}
    for fn in ["F1", "F2", "F3"]:
        sub = [w for _, d, w in ent if fold_of_date[d] == fn]
        fold_stats[fn] = {"n": len(sub), "hits": sum(sub), "hit": (sum(sub) / len(sub) if sub else None)}
    rows.append({
        "rule_tuple": r, "rule": rule_name(r), "n": n, "hits": hits, "hit": hit,
        "wilson_lo": wilson_lo(hits, n), "n_dates": len(set(d for _, d, _ in ent)),
        "folds": fold_stats,
        "p80": binom_p_gt(hits, n, 0.80), "p90": binom_p_gt(hits, n, 0.90),
        "entry_games": tuple(sorted(ev for ev, _, _ in ent)),
    })

for key, fam in [("p80", "grid_p80"), ("p90", "grid_p90")]:
    qs = bh([r[key] for r in rows])
    for r, q in zip(rows, qs):
        r[fam + "_q"] = q

def fold_ok_nearlock(r):
    fs = [v for v in r["folds"].values() if v["n"] >= 5]
    return len(fs) >= 2 and all(v["hit"] >= 0.90 for v in fs)

def fold_ok_band(r):
    fs = [v for v in r["folds"].values() if v["n"] >= 10]
    return len(fs) >= 2 and sum(1 for v in fs if v["hit"] >= 0.80) >= 2 and all(v["hit"] >= 0.70 for v in fs)

frozen = []
for r in rows:
    tier = None
    if r["n"] >= 25 and r["hit"] >= 0.97 and r["n_dates"] >= 5 and r["grid_p90_q"] <= 0.10 and fold_ok_nearlock(r):
        tier = "nearlock97"
    elif r["n"] >= 40 and 0.80 <= r["hit"] < 0.97 and r["n_dates"] >= 8 and r["grid_p80_q"] <= 0.10 and fold_ok_band(r):
        tier = "band80"
    r["tier"] = tier
    if tier:
        mask_hash = hashlib.sha256(",".join(r["entry_games"]).encode()).hexdigest()[:12]
        frozen.append({"tier": tier, "scope": r["rule_tuple"][0], "T": r["rule_tuple"][1],
                       "margin_min": r["rule_tuple"][2], "rule": r["rule"],
                       "disc_n_games": r["n"], "disc_hits": r["hits"], "disc_hit": round(r["hit"], 4),
                       "disc_n_dates": r["n_dates"], "wilson_lo": round(r["wilson_lo"], 4),
                       "folds": {k: {"n": v["n"], "hit": (round(v["hit"], 4) if v["hit"] is not None else None)} for k, v in r["folds"].items()},
                       "mask_hash": mask_hash})

# cells (descriptive diagnostic family; entry per game per cell)
clock_buckets = [(0, 120), (120, 300), (300, 600), (600, 720), (720, 1440), (1440, 2160), (2160, 2880)]
lead_buckets = [(1, 2), (3, 4), (5, 7), (8, 9), (10, 11), (12, 14), (15, 19), (20, 10**9)]
cell_rows = []
for clo, chi in clock_buckets:
    for llo, lhi in lead_buckets:
        ent = []
        for e in events:
            for fa, period, sec, mh in e["states"]:
                rr = reg_rem(period, sec); lead = abs(mh)
                if clo < rr <= chi or (clo == 0 and rr == 0):
                    if llo <= lead <= lhi:
                        won = 1 if (mh > 0) == (e["final_margin"] > 0) else 0
                        ent.append((e["event_id"], e["date"], won))
                        break
        n = len(ent); hits = sum(w for _, _, w in ent)
        cell_rows.append({"rule": f"cell reg_rem({clo},{chi}] & lead[{llo},{lhi}]", "n": n, "hits": hits,
                          "hit": (hits / n if n else None), "n_dates": len(set(d for _, d, _ in ent))})

# ledger: 108 grid rules x 2 hypotheses + 56 cells = 272 variants
with open(OUT_LEDGER, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["variant_id", "family", "rule", "p0", "n_games", "hits", "hit", "wilson_lo95", "n_dates",
                "p_raw", "q_BH", "bonferroni_pass_a010", "fold_F1", "fold_F2", "fold_F3", "frozen_tier"])
    vid = 0
    for p0, key, fam in [(0.80, "p80", "grid_p80"), (0.90, "p90", "grid_p90")]:
        for r in rows:
            vid += 1
            w.writerow([vid, fam, r["rule"], p0, r["n"], r["hits"],
                        (round(r["hit"], 4) if r["n"] else ""), round(r["wilson_lo"], 4), r["n_dates"],
                        f"{r[key]:.6g}", f"{r[fam+'_q']:.6g}", int(r[key] <= 0.10 / len(rows)),
                        (round(r["folds"]["F1"]["hit"], 4) if r["folds"]["F1"]["hit"] is not None else ""),
                        (round(r["folds"]["F2"]["hit"], 4) if r["folds"]["F2"]["hit"] is not None else ""),
                        (round(r["folds"]["F3"]["hit"], 4) if r["folds"]["F3"]["hit"] is not None else ""),
                        (r["tier"] or "")])
    for c in cell_rows:
        vid += 1
        w.writerow([vid, "cells_desc", c["rule"], "", c["n"], c["hits"],
                    (round(c["hit"], 4) if c["hit"] is not None else ""), "", c["n_dates"], "", "", "", "", "", "", ""])

uniq_masks = len(set(x["mask_hash"] for x in frozen))
summary = {
    "src_lines": n_lines, "nba_rows": n_nba, "ot_snapshots_excluded": n_ot,
    "discovery_games_with_final": len(events), "dropped_no_final_or_tie_final": dropped_no_final,
    "et_vs_datefield_event_mismatches": date_mismatch,
    "discovery_dates": dates_sorted, "n_discovery_dates": len(dates_sorted),
    "folds": fold_ranges,
    "grid_rules": len(grid), "cell_variants": len(cell_rows),
    "total_variants_in_ledger": vid,
    "bh_pass_p80": sum(1 for r in rows if r["grid_p80_q"] <= 0.10),
    "bh_pass_p90": sum(1 for r in rows if r["grid_p90_q"] <= 0.10),
    "bonf_pass_p80": sum(1 for r in rows if r["p80"] <= 0.10 / len(rows)),
    "bonf_pass_p90": sum(1 for r in rows if r["p90"] <= 0.10 / len(rows)),
    "frozen_parameterizations": len(frozen),
    "frozen_unique_entry_masks": uniq_masks,
    "frozen_by_tier": {t: sum(1 for x in frozen if x["tier"] == t) for t in ["nearlock97", "band80"]},
    "baseline_p4_entry": None,
}
# baseline: first period-4 snapshot per game, leader won
base = []
for e in events:
    for fa, period, sec, mh in e["states"]:
        if period == 4:
            base.append(1 if (mh > 0) == (e["final_margin"] > 0) else 0)
            break
summary["baseline_p4_entry"] = {"n_games": len(base), "hits": sum(base),
                                "hit": (round(sum(base) / len(base), 4) if base else None)}
with open(OUT_FROZEN, "w") as f:
    json.dump(frozen, f, indent=1, sort_keys=True)
with open(OUT_SUMMARY, "w") as f:
    json.dump(summary, f, indent=1, sort_keys=True)
print(json.dumps(summary, indent=1))
print("FROZEN", len(frozen), "unique masks", uniq_masks)
for x in sorted(frozen, key=lambda z: (z["tier"], -z["disc_hit"], -z["disc_n_games"]))[:40]:
    print(x["tier"], x["rule"], f'n={x["disc_n_games"]} hit={x["disc_hit"]} dates={x["disc_n_dates"]} folds='
          + "/".join(str(x["folds"][k]["hit"])+f'({x["folds"][k]["n"]})' for k in ["F1","F2","F3"]))
print("CELLS n>=20:", sum(1 for c in cell_rows if c["n"] >= 20))
