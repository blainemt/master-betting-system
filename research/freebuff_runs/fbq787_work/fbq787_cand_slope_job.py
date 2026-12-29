"""FBQ-787 derived metrics job (Agent37).

Reads the canonical OOS prediction panel from AGENT37_INPUT_DIR and writes
cand_slope.json to AGENT37_OUTPUT_DIR with:
  1. within-ladder slope / monotonicity audit per fold,family,model
  2. paired candidate-variable tests (M_CROSSBOOK, M_BOXSHOCK) vs base M_GBDT
     with game- and date-clustered bootstrap and BH/Holm correction.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 787
B = 500
CANDS = ["M_CROSSBOOK", "M_BOXSHOCK"]
BASE = "M_GBDT"


def cluster_boot(diff, cluster, seed):
    d = np.asarray(diff, dtype=float)
    c = pd.Series(cluster).fillna("NA").astype(str).to_numpy()
    names, codes = np.unique(c, return_inverse=True)
    sums = np.bincount(codes, weights=d, minlength=len(names))
    sizes = np.bincount(codes, minlength=len(names)).astype(float)
    rng = np.random.default_rng(seed)
    values = np.empty(B, dtype=float)
    for b in range(B):
        draw = rng.integers(0, len(names), size=len(names))
        counts = np.bincount(draw, minlength=len(names))
        den = np.dot(counts, sizes)
        values[b] = np.dot(counts, sums) / den if den else 0.0
    lo, hi = np.quantile(values, [0.025, 0.975])
    p_two = min(1.0, 2 * min((np.sum(values <= 0) + 1) / (B + 1),
                             (np.sum(values >= 0) + 1) / (B + 1)))
    return float(lo), float(hi), float(p_two)


def bh_holm(rows, pkey, qkey, hkey):
    valid = [i for i, r in enumerate(rows) if r.get(pkey) is not None and np.isfinite(r[pkey])]
    if not valid:
        return
    ps = np.asarray([rows[i][pkey] for i in valid], dtype=float)
    order = np.argsort(ps)
    q = np.empty(len(ps), dtype=float)
    q[order] = np.minimum.accumulate((ps[order] * len(ps) / (np.arange(len(ps)) + 1))[::-1])[::-1]
    h_sorted = np.maximum.accumulate((len(ps) - np.arange(len(ps))) * ps[order])
    h = np.empty(len(ps), dtype=float)
    h[order] = np.minimum(h_sorted, 1.0)
    for j, i in enumerate(valid):
        rows[i][qkey] = float(min(1.0, q[j]))
        rows[i][hkey] = float(h[j])


def ladder_slope(x, y):
    dx = x - x.mean()
    dy = y - y.mean()
    den = float((dx * dx).sum())
    return float((dx * dy).sum() / den) if den > 1e-12 else np.nan


def slope_audit(df):
    out = []
    keys = ["fold", "family", "model"]
    for (fold, family, model), g in df.groupby(keys, sort=False):
        g = g[g["line"].notna()].copy()
        g["line"] = g["line"].astype(float)
        num_p = den_p = num_m = den_m = 0.0
        n_lad = n_break_any = n_break_mat = n_flat = n_flat_ratio = 0
        slopes_p, slopes_m = [], []
        for lid, lg in g.groupby("ladder_id", sort=False):
            if len(lg) < 2 or lg["line"].nunique() < 2:
                continue
            lg = lg.sort_values("line")
            x = lg["line"].to_numpy(float)
            p = lg["p_model"].to_numpy(float)
            m = lg["p_market"].to_numpy(float)
            s_p = ladder_slope(x, p)
            s_m = ladder_slope(x, m)
            if not np.isfinite(s_p) or not np.isfinite(s_m):
                continue
            n_lad += 1
            slopes_p.append(s_p)
            slopes_m.append(s_m)
            dx = x - x.mean()
            num_p += float((dx * (p - p.mean())).sum())
            den_p += float((dx * dx).sum())
            num_m += float((dx * (m - m.mean())).sum())
            den_m += float((dx * dx).sum())
            # Monotonicity break for an over/YES-side ladder: probability must not
            # rise as the line rises (same convention as the served slope audit).
            d = np.diff(p)
            if np.any(d > 1e-9):
                n_break_any += 1
            if np.any(d > 0.005):
                n_break_mat += 1
            if (p.max() - p.min()) < 0.05:
                n_flat += 1
            if abs(s_m) > 1e-9 and abs(s_p) < 0.25 * abs(s_m):
                n_flat_ratio += 1
        if n_lad == 0:
            continue
        pooled_p = num_p / den_p if den_p > 1e-12 else np.nan
        pooled_m = num_m / den_m if den_m > 1e-12 else np.nan
        out.append({
            "fold": fold, "family": family, "model": model,
            "n_rows": int(len(g)), "n_ladders": int(n_lad),
            "pooled_model_slope": round(float(pooled_p), 5) if np.isfinite(pooled_p) else None,
            "pooled_market_slope": round(float(pooled_m), 5) if np.isfinite(pooled_m) else None,
            "slope_ratio": round(float(pooled_p / pooled_m), 4)
            if np.isfinite(pooled_p) and np.isfinite(pooled_m) and abs(pooled_m) > 1e-9 else None,
            "mean_ladder_model_slope": round(float(np.mean(slopes_p)), 5),
            "mean_ladder_market_slope": round(float(np.mean(slopes_m)), 5),
            "break_rate_any": round(n_break_any / n_lad, 4),
            "break_rate_material_0p005": round(n_break_mat / n_lad, 4),
            "flat_span_rate": round(n_flat / n_lad, 4),
            "flat_slope_ratio_rate": round(n_flat_ratio / n_lad, 4),
        })
    return out


def losses(p, y, metric):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, dtype=float)
    if metric == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def candidate_tests(df):
    rows = []
    for fold in ["F1", "F2"]:
        sub = df[df["fold"] == fold]
        for family in sorted(sub["family"].dropna().unique()):
            fam = sub[sub["family"] == family]
            base = fam[fam["model"] == BASE]
            if base.empty:
                continue
            idx = ["date", "gid", "ladder_id", "line"]
            for cand in CANDS:
                c = fam[fam["model"] == cand]
                if c.empty:
                    continue
                b = base.reset_index(drop=True)
                t = c.reset_index(drop=True)
                if len(b) != len(t) or not b[idx].equals(t[idx]):
                    raise RuntimeError(f"row alignment failed {fold}/{family}/{cand}")
                y = b["outcome"].to_numpy(dtype=float)
                if not np.array_equal(y, t["outcome"].to_numpy(dtype=float)):
                    raise RuntimeError(f"outcome mismatch {fold}/{family}/{cand}")
                for metric in ["brier", "logloss"]:
                    lb = losses(b["p_model"], y, metric)
                    lc = losses(t["p_model"], y, metric)
                    diff = lb - lc  # positive => candidate better than base
                    imp = float(diff.mean())
                    ci_g = cluster_boot(diff, b["gid"], SEED + len(rows))
                    ci_d = cluster_boot(diff, b["date"], SEED + 5000 + len(rows))
                    rows.append({
                        "fold": fold, "family": family, "candidate": cand,
                        "base_model": BASE, "metric": metric,
                        "n": int(len(b)),
                        "n_gids": int(b["gid"].nunique()),
                        "n_dates_et": int(b["date"].nunique()),
                        "base_loss": float(lb.mean()), "cand_loss": float(lc.mean()),
                        "improvement": imp,
                        "ci_game_low": ci_g[0], "ci_game_high": ci_g[1], "p_game": ci_g[2],
                        "ci_date_low": ci_d[0], "ci_date_high": ci_d[1], "p_date": ci_d[2],
                        "p_formal": max(ci_g[2], ci_d[2]),
                    })
    bh_holm(rows, "p_formal", "bh_q", "holm_p")
    for r in rows:
        r["passes_ci_both"] = bool(r["ci_game_low"] > 0 and r["ci_date_low"] > 0)
        r["passes_multiplicity"] = bool(r.get("bh_q", 1) <= 0.05 and r.get("holm_p", 1) <= 0.05)
        r["passes_candidate_gate"] = r["passes_ci_both"] and r["passes_multiplicity"]
    return rows


def main():
    src = Path(os.environ["AGENT37_INPUT_DIR"])
    out = Path(os.environ["AGENT37_OUTPUT_DIR"])
    out.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(src / "fbq787_ml_line_consistent_monotone_alt_ladder_preds.csv",
                     low_memory=False)
    slopes = slope_audit(df)
    cands = candidate_tests(df)
    payload = {
        "study": "FBQ-787 derived slope audit + candidate paired tests",
        "seed": SEED, "bootstrap_replicates": B,
        "slope_rows": slopes,
        "candidate_tests": cands,
        "candidate_tests_total": len(cands),
        "candidate_passes": sum(bool(r.get("passes_candidate_gate")) for r in cands),
        "candidate_bh_q_le_0p05": sum(1 for r in cands if r.get("bh_q", 1) <= 0.05),
        "note": "Paired improvement = loss(M_GBDT) - loss(candidate) on identical OOS rows; "
                "positive means the candidate variable adds value beyond the base monotone model.",
    }
    (out / "cand_slope.json").write_text(json.dumps(payload, indent=2, allow_nan=False))
    print(json.dumps({"slope_rows": len(slopes), "candidate_tests": len(cands),
                      "candidate_passes": payload["candidate_passes"],
                      "bh_q_le_005": payload["candidate_bh_q_le_0p05"]},
                     separators=(",", ":")))


if __name__ == "__main__":
    main()
