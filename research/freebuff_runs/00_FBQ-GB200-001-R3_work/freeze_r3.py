#!/usr/bin/env python3
"""GB200-001 refill pass 3 -- freeze discovery-selected rules (real legs) + red-team robustness.

Reads only discovery ledger and discovery rows. Writes frozen_rules.json + sha256.
No holdout outcome is read here.
"""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

import r3_defs as R
from base_defs import add_folds, cluster_stats_both, fold_info, logo_worst, lodo_worst

WORK = Path("/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-001-R3_work")
pd.set_option("display.width", 260)
L = pd.read_csv(WORK / "discovery_ledger_real.csv")
disc = R.load_band_rows(include_holdout=False)
disc, fold_map = add_folds(disc, disc.placed_date.unique())

# artifact / capture-context flags
CAPTURE_DIMS = {"f_slate_legs", "f_ngame_mkt", "f_ngame", "f_ntix", "f_nprior",
                "f_pglevels", "f_pprior"}


def rule_flags(rec):
    spec = json.loads(rec["spec"]) if isinstance(rec["spec"], str) else rec["spec"]
    dims = set()
    if spec.get("type") == "cell":
        dims = {c[0] for c in spec["clauses"]}
    rule = str(rec["rule"])
    missing = ("mp missing" in rule) or ("no_model" in rule)
    capture = bool(dims & CAPTURE_DIMS)
    return {"artifact_missing_model": bool(missing), "capture_context": bool(capture)}


def robust(rec):
    spec = json.loads(rec["spec"]) if isinstance(rec["spec"], str) else rec["spec"]
    m = R.spec_mask(disc, spec)
    g = disc[m]
    if len(g) == 0:
        return {}
    st = cluster_stats_both(g)
    pos = st["edge"] > 0
    nov = g[g.placed_date < "2026-12-01"]
    dec = g[g.placed_date >= "2026-12-01"]
    out = {
        "n": st["n"], "games": st["games"], "dates": st["dates"],
        "hit": round(st["hit"], 4), "price": round(st["price"], 4),
        "edge": round(st["edge"], 4),
        "p2_cons": round(st["p2_cons"], 4) if np.isfinite(st["p2_cons"]) else None,
        "logo_worst": round(logo_worst(g, positive=pos), 4),
        "lodo_worst": round(lodo_worst(g, positive=pos), 4),
        "top_date_share": round(float(g.placed_date.value_counts().iloc[0] / len(g)), 3),
        "top_game_share": round(float(g.game_key.value_counts().iloc[0] / len(g)), 3),
        "nov_n": int(len(nov)), "nov_edge": round(float(nov.y.mean()), 4) if len(nov) else None,
        "dec_n": int(len(dec)), "dec_edge": round(float(dec.y.mean()), 4) if len(dec) else None,
    }
    return out


# ---------------- selection ----------------
selected = []
seen_ids = set()


def take(rec, reason):
    vid = rec["variant_id"]
    if vid in seen_ids:
        return
    seen_ids.add(vid)
    spec = json.loads(rec["spec"]) if isinstance(rec["spec"], str) else rec["spec"]
    flags = rule_flags(rec)
    d = {k: (None if (isinstance(v, float) and not np.isfinite(v)) else v)
         for k, v in rec.to_dict().items() if k != "spec"}
    d["spec"] = spec
    d["select_reason"] = reason
    d.update(flags)
    d["deployable"] = not (flags["capture_context"] or flags["artifact_missing_model"])
    d["robustness"] = robust(rec)
    selected.append(d)


# 1) all BH passing rows (incl. artifacts), all candidate_pass
for _, rec in L[L.bh_pass].sort_values("p2_cons").iterrows():
    take(rec, "bh_pass")
for _, rec in L[L.candidate_pass].sort_values("p2_cons").iterrows():
    take(rec, "candidate_pass")

# 2) all pre-specified composites and triples (pre-specified tests)
for _, rec in L[L.family.isin(["composite", "triple"])].sort_values("p2_cons").iterrows():
    take(rec, "prespecified_composite_or_triple")

# 3) top fold-stable by edge (keep and avoid) with n>=40, games>=10, dates>=4
q = L[(L.fold_stable) & (L.n >= 40) & (L.games >= 10) & (L.dates >= 4)].copy()
q["abs_edge"] = q["edge"].abs()
for _, rec in q[q.edge > 0].sort_values("edge", ascending=False).head(12).iterrows():
    take(rec, "top_keep_foldstable")
for _, rec in q[q.edge < 0].sort_values("edge", ascending=True).head(12).iterrows():
    take(rec, "top_avoid_foldstable")

# 4) top fold-stable by p (not already selected)
for _, rec in q.sort_values("p2_cons").head(15).iterrows():
    take(rec, "top_p_foldstable")

F = pd.DataFrame(selected)
F = F.sort_values(["bh_pass", "p2_cons"], ascending=[False, True]).reset_index(drop=True)
print("frozen new real rules:", len(F), "BH:", int(F.bh_pass.sum()),
      "candidate:", int(F.candidate_pass.sum()), "deployable:",
      int(F.deployable.sum()), "capture:", int(F.capture_context.sum()),
      "missing-model artifact:", int(F.artifact_missing_model.sum()))

frozen = {
    "study": "GB200-001-R3", "sport": "nba",
    "band": [0.80, 0.95],
    "discovery_rows": int(len(disc)),
    "discovery_games": int(disc.game_key.nunique()),
    "discovery_dates": int(disc.placed_date.nunique()),
    "fold_map": fold_map,
    "selection_note": ("All BH q=0.10 passing / candidate_pass rows; all pre-specified new "
                       "composites and triples; top fold-stable keep/avoid by edge and by p. "
                       "Artifacts (missing-model, capture-context) are frozen but flagged "
                       "non-deployable and cannot be CONFIRMED."),
    "rules": F.to_dict("records"),
}
fpath = WORK / "frozen_rules.json"
fpath.write_text(json.dumps(frozen, indent=1, default=str))
sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
(WORK / "frozen_rules.sha256").write_text(sha + "\n")
print("FROZEN SHA256:", sha)

cols = ["variant_id", "rule", "n", "hit", "price", "edge", "p2_cons", "games", "dates",
        "folds_same_sign", "folds_valid", "fold_stable", "bh_pass", "candidate_pass",
        "select_reason", "deployable"]
print(F[cols].to_string(index=False))

# ---------------- red-team robust values for frozen rules ----------------
rob_rows = []
for _, r in F.iterrows():
    rob = r["robustness"]
    rob_rows.append({"variant_id": r["variant_id"], "rule": r["rule"],
                     "n": rob.get("n"), "edge": rob.get("edge"),
                     "p2_cons": rob.get("p2_cons"), "fold_stable": r["fold_stable"],
                     "bh_pass": r["bh_pass"], "logo_worst": rob.get("logo_worst"),
                     "lodo_worst": rob.get("lodo_worst"),
                     "top_date_share": rob.get("top_date_share"),
                     "top_game_share": rob.get("top_game_share"),
                     "nov_n": rob.get("nov_n"), "nov_edge": rob.get("nov_edge"),
                     "dec_n": rob.get("dec_n"), "dec_edge": rob.get("dec_edge"),
                     "deployable": r["deployable"],
                     "capture_context": r["capture_context"],
                     "artifact_missing_model": r["artifact_missing_model"]})
pd.DataFrame(rob_rows).to_csv(WORK / "frozen_robustness.csv", index=False)

# ---------------- composite drop-one-flag red-team (discovery only) ----------------
p = disc["price"]
mt = disc["mtype"].astype(str)
mp = disc["mp"]
sr = disc["base_start_rate_l10"]
prot = disc["prot"].fillna(False).astype(bool).values
live = disc["live"].fillna(False).astype(bool).values
props = mt.str.startswith("prop_").values
flags = {
    "prot": prot,
    "sr_sometimes": ((sr > 0.001) & (sr < 0.5)).values,
    "live": live,
    "mp_lt80": (mp < 0.80).values,
    "prop_pts_ast": mt.isin(["prop_pts", "prop_ast"]).values,
    "band80_85": (p < 0.85).values,
    "mp90_95": ((mp >= 0.90) & (mp < 0.95)).values,
    "spread": (mt == "spread").values,
}
base7 = ["prot", "sr_sometimes", "live", "mp_lt80", "prop_pts_ast", "band80_85", "spread"]
comp = np.zeros(len(disc), dtype=bool)
for f in base7:
    comp |= flags[f]
comp_kept = ~comp
rows = []


def add_comp(name, mask, note):
    g = disc[mask]
    if len(g) < 30 or g.game_key.nunique() < 5:
        rows.append({"name": name, "note": note, "n": len(g)})
        return
    st = cluster_stats_both(g)
    pos = st["edge"] > 0
    rows.append({
        "name": name, "note": note, "n": st["n"], "games": st["games"],
        "hit": round(st["hit"], 4), "price": round(st["price"], 4),
        "edge": round(st["edge"], 4),
        "p2_cons": round(st["p2_cons"], 4) if np.isfinite(st["p2_cons"]) else None,
        "logo_worst": round(logo_worst(g, positive=pos), 4),
        "lodo_worst": round(lodo_worst(g, positive=pos), 4),
        "top_date_share": round(float(g.placed_date.value_counts().iloc[0] / len(g)), 3),
    })


add_comp("composite_7flag_kept", comp_kept, "R3D2675 kept")
# drop one included flag from exclusion (i.e., do NOT avoid that flag)
for f in base7:
    m = np.ones(len(disc), dtype=bool)
    for other in base7:
        if other != f:
            m &= ~flags[other]
    add_comp(f"drop_flag_{f}", m, f"composite kept after removing avoid flag {f}")
# add missing mp90_95 to exclusions
add_comp("composite_plus_mp90_95", ~(comp | flags["mp90_95"]), "composite 7 + mp90_95 (8 flags)")
# single flag exclude kept
for f in base7 + ["mp90_95"]:
    add_comp(f"only_avoid_{f}", ~flags[f], f"drop only {f}")
# exclusions themselves (avoid subset)
for f in base7 + ["mp90_95"]:
    add_comp(f"flagged_{f}", flags[f], f"legs flagged by {f}")

pd.DataFrame(rows).to_csv(WORK / "redteam_composites_r3.csv", index=False)
print("\nCOMPOSITE DROP-ONE (key rows):")
CR = pd.DataFrame(rows)
print(CR[CR.name.isin(["composite_7flag_kept", "composite_plus_mp90_95",
                       "drop_flag_prot", "drop_flag_prop_pts_ast", "drop_flag_spread",
                       "drop_flag_live", "drop_flag_sr_sometimes", "drop_flag_band80_85",
                       "drop_flag_mp_lt80"])][["name", "n", "hit", "price", "edge", "p2_cons",
                                                "logo_worst", "lodo_worst"]].to_string(index=False))

# prior R2 composite 8-flag kept reference
add_comp("composite_8flag_kept", ~(comp | flags["mp90_95"]), "R2 prior all-8 composite kept")
pd.DataFrame(rows).to_csv(WORK / "redteam_composites_r3.csv", index=False)
print("WROTE frozen_rules.json, frozen_robustness.csv, redteam_composites_r3.csv")
