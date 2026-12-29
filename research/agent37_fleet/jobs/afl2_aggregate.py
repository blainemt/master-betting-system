#!/usr/bin/env python3
"""Aggregate AFL-2 shard results. Lightweight local summary only."""
import json, math
from pathlib import Path

OUT = Path("/workspace/master-betting/research/agent37_fleet/outputs/afl2_right_tail_calibration")

def bh(pvals, q=0.05):
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    thresh_idx = -1
    for rank, i in enumerate(order, start=1):
        if pvals[i] <= q * rank / m:
            thresh_idx = rank
    passed = set()
    if thresh_idx >= 0:
        for rank, i in enumerate(order, start=1):
            if rank <= thresh_idx:
                passed.add(i)
    # adjusted p
    adj = [None] * m
    prev = 1.0
    for rank_from_end, i in enumerate(reversed(order)):
        rank = m - rank_from_end
        val = min(prev, pvals[i] * m / rank)
        adj[i] = val
        prev = val
    return passed, adj

def bonf(p, m, alpha=0.05):
    return p is not None and p * m <= alpha

rows = []
shard_meta = []
for i in range(44):
    r = json.loads((OUT / f"{i:03d}" / "output" / "result.json").read_text())
    shard_meta.append({
        "shard": i,
        "status": r.get("status"),
        "track": r.get("track"),
        "sport": r.get("sport"),
        "segment": r.get("segment") or r.get("family") or r.get("mode") or r.get("kind"),
        "shadow_only": bool(r.get("shadow_only")),
        "n_candidates": len(r.get("candidates") or []),
        "n_segment": r.get("n_segment") or r.get("n") or r.get("n_games") or r.get("n_base"),
        "n_hist": r.get("n_hist"),
        "n_forward": r.get("n_forward"),
        "holdout_label": r.get("holdout_label") or r.get("forward_fold"),
        "gid_overlap_total": r.get("gid_overlap_total"),
        "gid_overlap_train_forward": r.get("gid_overlap_train_forward"),
        "elapsed_sec": r.get("elapsed_sec"),
        "caveats": r.get("caveats") or [],
        "missing_columns": r.get("missing_columns") or [],
        "walk_forward_folds": r.get("walk_forward_folds"),
        "band_gaps": r.get("band_gaps"),
        "same_night_dispersion": r.get("same_night_dispersion"),
        "segment_definition": r.get("segment_definition"),
    })
    for c in r.get("candidates") or []:
        fwd = c.get("forward") or {}
        oos = c.get("oos") or {}
        hold = fwd.get("holdout")
        p = fwd.get("p_conservative")
        t = fwd.get("t_min")
        metric = fwd.get("metric")
        effect = fwd.get("brier_improvement")
        if effect is None:
            effect = fwd.get("pnl_gross")
        if effect is None:
            effect = fwd.get("mean_hit_minus_model")
        if effect is None:
            effect = fwd.get("veto_ask_minus_hit")
        if effect is None:
            effect = fwd.get("veto_model_minus_hit")
        if effect is None:
            effect = fwd.get("mean_hit_minus_0_90")
        n = fwd.get("n")
        if n is None:
            n = fwd.get("n_veto")
        rows.append({
            "shard": i,
            "track": r.get("track"),
            "sport": c.get("sport") or r.get("sport"),
            "segment": r.get("segment") or r.get("family") or r.get("mode") or r.get("kind"),
            "candidate": c.get("candidate"),
            "kind": c.get("kind"),
            "shadow_only": bool(c.get("shadow_only") or r.get("shadow_only") or (c.get("sport") or r.get("sport")) == "NCAAB"),
            "holdout": hold,
            "forward_n": n,
            "forward_n_games": fwd.get("n_games"),
            "forward_hit": fwd.get("hit") if fwd.get("hit") is not None else fwd.get("veto_hit"),
            "effect": effect,
            "metric": metric or ("brier_improvement" if fwd.get("brier_improvement") is not None else None),
            "t_game": fwd.get("t_game"),
            "t_date": fwd.get("t_date"),
            "t_min": t,
            "p": p,
            "oos_n": oos.get("n"),
            "oos_t_min": oos.get("t_min"),
            "oos_effect": oos.get("brier_improvement", oos.get("pnl_gross", oos.get("mean_hit_minus_model"))),
            "gid_overlap_oos_forward": c.get("gid_overlap_oos_forward"),
            "note": fwd.get("note"),
        })

eligible_idx = [i for i, row in enumerate(rows) if row["p"] is not None and isinstance(row["p"], (int, float)) and math.isfinite(row["p"])]
pvals = [rows[i]["p"] for i in eligible_idx]
m = len(pvals)
passed, adj = bh(pvals) if m else (set(), [])
for j, i in enumerate(eligible_idx):
    rows[i]["bh_q"] = adj[j]
    rows[i]["bh_pass_q05"] = j in passed
    rows[i]["bonferroni_pass_05"] = bonf(rows[i]["p"], m)
    rows[i]["bonferroni_p"] = min(1.0, rows[i]["p"] * m)

def is_forward_2026(h):
    if not h:
        return False
    h = str(h)
    if "not_2026" in h:
        return False
    return ("2026" in h) or h.startswith("forward")

promoted = []
cleared_t = []
for row in rows:
    t = row.get("t_min")
    effect = row.get("effect")
    fwd_ok = is_forward_2026(row.get("holdout"))
    t_ok = t is not None and t >= 3.0
    effect_ok = effect is not None and effect > 0
    mt_ok = bool(row.get("bh_pass_q05")) and bool(row.get("bonferroni_pass_05"))
    # also record BH-only
    row["forward_is_2026_27"] = fwd_ok
    row["clears_t3"] = bool(t_ok and effect_ok and fwd_ok)
    row["promoted"] = bool(row["clears_t3"] and mt_ok and not row["shadow_only"])
    row["shadow_clears_but_not_promoted"] = bool(row["clears_t3"] and mt_ok and row["shadow_only"])
    if row["clears_t3"]:
        cleared_t.append(row)
    if row["promoted"] or row["shadow_clears_but_not_promoted"]:
        promoted.append(row)

# overlap summary
overlaps = []
for s in shard_meta:
    if s.get("gid_overlap_total") not in (None, 0):
        overlaps.append({"shard": s["shard"], "gid_overlap_total": s["gid_overlap_total"]})
    if s.get("gid_overlap_train_forward") not in (None, 0):
        overlaps.append({"shard": s["shard"], "gid_overlap_train_forward": s["gid_overlap_train_forward"]})
for row in rows:
    if row.get("gid_overlap_oos_forward") not in (None, 0):
        overlaps.append({"shard": row["shard"], "candidate": row["candidate"], "gid_overlap_oos_forward": row["gid_overlap_oos_forward"]})

def top(track_prefix, n=8):
    cand = [r for r in rows if str(r.get("track") or "").startswith(track_prefix) and r.get("t_min") is not None and r.get("forward_is_2026_27")]
    cand.sort(key=lambda r: (r.get("t_min") is None, -(r.get("t_min") or -999)))
    return cand[:n]

summary = {
    "batch_note": "AFL-2 right-tail and calibration sweep",
    "shards": 44,
    "shards_ok": sum(1 for s in shard_meta if s["status"] == "ok"),
    "candidates_total": len(rows),
    "candidates_with_forward_p": m,
    "multiple_testing_family_size": m,
    "cleared_forward_t3_positive_effect": len(cleared_t),
    "promoted_non_shadow": sum(1 for r in rows if r["promoted"]),
    "shadow_clears": sum(1 for r in rows if r["shadow_clears_but_not_promoted"]),
    "gid_overlap_flags": overlaps,
    "shard_meta": shard_meta,
    "promoted": promoted,
    "cleared_t3": sorted(cleared_t, key=lambda r: -(r.get("t_min") or 0)),
    "top_track_a": top("A_"),
    "top_track_b": top("B_"),
    "top_track_c": top("C_"),
}
(OUT / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
(OUT / "candidates.json").write_text(json.dumps(rows, default=str))
print("candidates", len(rows), "with p", m)
print("cleared t3", len(cleared_t), "promoted", summary["promoted_non_shadow"], "shadow", summary["shadow_clears"])
print("overlaps", len(overlaps))
print("--- cleared ---")
for r in sorted(cleared_t, key=lambda r: -(r.get("t_min") or 0))[:40]:
    print(f"sh{r['shard']} {r['sport']} {r['candidate']} hold={r['holdout']} n={r['forward_n']} effect={r['effect']} t={r['t_min']} p={r['p']} bh={r.get('bh_pass_q05')} bonf={r.get('bonferroni_pass_05')} shadow={r['shadow_only']} metric={r['metric']} promoted={r['promoted']}")
print("--- top A ---")
for r in summary["top_track_a"]:
    print(f"sh{r['shard']} {r['sport']} {r['segment']} {r['candidate']} n={r['forward_n']} effect={r['effect']} t={r['t_min']} bh={r.get('bh_pass_q05')} bonf={r.get('bonferroni_pass_05')} hold={r['holdout']}")
print("--- top B ---")
for r in summary["top_track_b"]:
    print(f"sh{r['shard']} {r['sport']} {r['candidate']} n={r['forward_n']} effect={r['effect']} t={r['t_min']} bh={r.get('bh_pass_q05')} bonf={r.get('bonferroni_pass_05')} hold={r['holdout']} metric={r['metric']} shadow={r['shadow_only']}")
print("--- top C ---")
for r in summary["top_track_c"]:
    print(f"sh{r['shard']} {r['sport']} {r['candidate']} n={r['forward_n']} effect={r['effect']} t={r['t_min']} bh={r.get('bh_pass_q05')} bonf={r.get('bonferroni_pass_05')} hold={r['holdout']} metric={r['metric']} shadow={r['shadow_only']}")
