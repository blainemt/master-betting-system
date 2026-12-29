#!/usr/bin/env python3
"""CLA-308: evaluator for the forward gate CLA-258 froze for the short-start lead (its section 9, F1-F4),
plus two inference checks added in CLA-308 before any 2027 data existed (F1b team-clustered z, F1c team-label
permutation). Reads graded leg annotations (JSONL), prints / returns a verdict. It decides nothing live.

Frozen by CLA-258 (unchanged here):
  legs    Kalshi YES strikeout floors, ask >= 85c, width under 5c, last quote before first pitch
  F1      offset-logit slope of hit on z(u_short10) with logit(mid) as offset: slope <= -0.06 per SD and
          date-clustered z <= -2.0 on the evaluation season alone; pooled with 2026 z <= -3.5
  F2      top-six flag: flagged minus unflagged (hit - ask) <= -1.5 points on >= 400 flagged legs over
          >= 60 dates, same sign in each half-season
  F3      placebo: the same slope on NO ceilings has |z| < 2
  F4      hygiene: prior dates only, rank flag, quote before first pitch, graded from the box
Added by CLA-308 (stricter, dated 2026-12-27):
  F1b     the F1 slope with errors clustered by TEAM: z <= -2.0   (the regressor is a team-level series)
  F1c     team-label permutation p <= 0.05 (one-sided), when a team table is supplied
  half-season split: slate_date < YYYY-07-01 against the rest
"""
import json
import math

import numpy as np

F1_SLOPE_MAX = -0.06
F1_Z_MAX = -2.0
F1_POOLED_Z_MAX = -3.5
F2_DIFF_MAX_PP = -1.5
F2_MIN_FLAGGED = 400
F2_MIN_DATES = 60
F3_ABS_Z_MAX = 2.0
F1B_Z_MAX = -2.0
F1C_P_MAX = 0.05
F5_T_MAX = -3.0              # standing order: forward t-stat >= 3.0 (here: team-clustered z <= -3.0, forward legs only)
DISCOVERY_SEASON = 2026     # the season the lead was found on; never a forward result
BOOT = 400
SEED = 308


def logit(p):
    p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return np.log(p / (1 - p))


def codes_of(keys):
    """Integer codes for cluster keys (strings or numbers)."""
    lut, out = {}, []
    for k in keys:
        k = str(k)
        if k not in lut:
            lut[k] = len(lut)
        out.append(lut[k])
    return np.asarray(out, int), len(lut)


def offset_logit(y, off, X, clusters):
    """logit P(y) = off + a + X b; Newton fit; cluster-robust sandwich SE. Returns (coef, se), intercept first.
    Same estimator as CLA-258 run_qh3_walkforward.offset_logit."""
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    X1 = np.column_stack([np.ones(len(y)), X])
    b = np.zeros(X1.shape[1])
    for _ in range(60):
        p = 1.0 / (1.0 + np.exp(-np.clip(off + X1 @ b, -30, 30)))
        H = (X1 * (p * (1 - p))[:, None]).T @ X1 + 1e-9 * np.eye(len(b))
        step = np.linalg.solve(H, X1.T @ (y - p))
        b = b + step
        if np.max(np.abs(step)) < 1e-10:
            break
    p = 1.0 / (1.0 + np.exp(-np.clip(off + X1 @ b, -30, 30)))
    H = (X1 * (p * (1 - p))[:, None]).T @ X1
    c, k = codes_of(clusters)
    S = np.zeros((k, len(b)))
    np.add.at(S, c, X1 * (y - p)[:, None])
    Hi = np.linalg.inv(H)
    V = Hi @ (S.T @ S * (k / max(k - 1.0, 1.0))) @ Hi
    return b, np.sqrt(np.diag(V))


def slope_only(y, off, x):
    """Fast two-parameter fit (intercept + slope) for permutation loops; returns the slope."""
    a = b = 0.0
    for _ in range(40):
        p = 1.0 / (1.0 + np.exp(-np.clip(off + a + b * x, -30, 30)))
        w = p * (1 - p)
        g0, g1 = np.sum(y - p), np.sum((y - p) * x)
        h00, h01, h11 = np.sum(w), np.sum(w * x), np.sum(w * x * x)
        det = h00 * h11 - h01 * h01
        if det <= 1e-12:
            break
        da, db = (h11 * g0 - h01 * g1) / det, (h00 * g1 - h01 * g0) / det
        a, b = a + da, b + db
        if max(abs(da), abs(db)) < 1e-9:
            break
    return b


def cboot_diff(x, a, b, clusters, boot=BOOT, seed=SEED):
    """mean(x[a]) - mean(x[b]) with a cluster bootstrap SE (clusters resampled jointly)."""
    x = np.asarray(x, float)
    a = np.asarray(a, bool)
    b = np.asarray(b, bool)
    if a.sum() == 0 or b.sum() == 0:
        return None, None
    c, k = codes_of(clusters)
    sa = np.bincount(c[a], weights=x[a], minlength=k)
    na = np.bincount(c[a], minlength=k).astype(float)
    sb = np.bincount(c[b], weights=x[b], minlength=k)
    nb = np.bincount(c[b], minlength=k).astype(float)
    idx = np.random.default_rng(seed).integers(0, k, size=(boot, k))
    bs = sa[idx].sum(1) / np.maximum(na[idx].sum(1), 1.0) - sb[idx].sum(1) / np.maximum(nb[idx].sum(1), 1.0)
    return float(sa.sum() / na.sum() - sb.sum() / nb.sum()), float(bs.std(ddof=1))


def permutation_p(y, off, date_idx, team_idx, U, n_perm=2000, seed=SEED, zmu=0.0, zsd=1.0):
    """Team-label permutation for a team-level regressor. U[date, team] is the as-of feature of every team on
    every date. Each draw gives every team another team's whole feature path and refits the slope.
    Returns (observed slope, one-sided p for 'slope <= observed', two-sided p, sd of permuted slopes)."""
    y = np.asarray(y, float)
    obs = slope_only(y, off, (U[date_idx, team_idx] - zmu) / zsd)
    rng = np.random.default_rng(seed)
    nt = U.shape[1]
    draws = np.empty(n_perm)
    for i in range(n_perm):
        perm = rng.permutation(nt)
        draws[i] = slope_only(y, off, (U[date_idx, perm[team_idx]] - zmu) / zsd)
    p_lo = float((1 + np.sum(draws <= obs)) / (n_perm + 1))
    p_two = float((1 + np.sum(np.abs(draws) >= abs(obs))) / (n_perm + 1))
    return float(obs), p_lo, p_two, float(draws.std(ddof=1))


def _f(x, n=4):
    return None if x is None else round(float(x), n)


def _slope_block(y, mid, z, dates, teams):
    b, se = offset_logit(y, logit(mid), z, dates)
    bt, set_ = offset_logit(y, logit(mid), z, teams)
    return {"n": int(len(y)), "dates": int(len(set(map(str, dates)))), "teams": int(len(set(map(str, teams)))),
            "slope_per_sd": _f(b[1]), "se_date": _f(se[1]), "z_date": _f(b[1] / se[1]),
            "se_team": _f(set_[1]), "z_team": _f(bt[1] / set_[1]), "intercept": _f(b[0])}


def hygiene(legs):
    """F4. Returns a list of problems over all rows (empty = clean)."""
    bad = {}

    def add(k):
        bad[k] = bad.get(k, 0) + 1
    for a in legs:
        if a.get("asof") != "prior_dates_only":
            add("asof_not_prior_dates_only")
        st = a.get("state_through")
        if st is not None and not (str(st) < str(a["slate_date"])):
            add("state_through_not_before_slate")
        if a.get("lead_min") is not None and not (float(a["lead_min"]) > 0):
            add("quote_not_before_first_pitch")
        if a.get("hit") not in (0, 1):
            add("ungraded_or_bad_hit")
        if a.get("graded_from") not in (None, "box"):
            add("not_graded_from_box")
        if a.get("action") != "none_shadow_only":
            add("action_not_shadow_only")
    return ["%s:%d" % kv for kv in sorted(bad.items())]


def evaluate(legs, season, pooled_prior=None, team_table=None, zconst=None, n_perm=2000):
    """legs: graded annotations (floor_exit_risk.annotate_floor_leg rows + hit, u_short10_z, short_flag, team_id).
    season: evaluation season (int). pooled_prior: optional list of earlier-season gate legs for the pooled z.
    team_table: optional {"dates": [...], "teams": [...], "U": [[...]]} raw u_short10 for the permutation,
    with zconst = {"mu","sd"}. Returns a verdict dict."""
    seasons = sorted({int(season)} if isinstance(season, (int, str)) else {int(s) for s in season})
    ev = [a for a in legs if int(str(a["slate_date"])[:4]) in seasons]
    gate = [a for a in ev if a.get("gate_leg")]
    plac = [a for a in ev if a.get("placebo_leg")]
    out = {"schema": "cla308.mlb04b.forward_gate.v1", "season": seasons[0] if len(seasons) == 1 else seasons,
           "n_gate_legs": len(gate), "n_placebo_legs": len(plac), "action": "none_shadow_only"}
    hy = hygiene(gate + plac)
    out["F4_hygiene"] = {"problems": hy, "pass": not hy}
    if len(gate) < 50:
        out["verdict"] = "insufficient_data"
        return out

    def arr(rows, k, typ=float):
        return np.asarray([typ(a[k]) for a in rows])
    y, mid, ask = arr(gate, "hit"), arr(gate, "side_mid"), arr(gate, "side_ask")
    z = arr(gate, "u_short10_z")
    dates = [str(a["slate_date"]) for a in gate]
    teams = [str(a["team_id"]) for a in gate]
    f1 = _slope_block(y, mid, z, dates, teams)
    f1["pass_season"] = bool(f1["slope_per_sd"] <= F1_SLOPE_MAX and f1["z_date"] <= F1_Z_MAX)
    if pooled_prior:
        pg = [a for a in pooled_prior if a.get("gate_leg")] + gate
        pb = _slope_block(arr(pg, "hit"), arr(pg, "side_mid"), arr(pg, "u_short10_z"),
                          [str(a["slate_date"]) for a in pg], [str(a["team_id"]) for a in pg])
        f1["pooled"] = pb
        f1["pass_pooled"] = bool(pb["z_date"] <= F1_POOLED_Z_MAX)
    else:
        f1["pooled"], f1["pass_pooled"] = None, None
    # the frozen rule needs BOTH the season alone and the pooled z; a missing pooled file is not a pass
    f1["pass"] = bool(f1["pass_season"] and f1["pass_pooled"] is True)
    out["F1_slope"] = f1
    out["F1b_team_cluster"] = {"z_team": f1["z_team"], "pass": bool(f1["z_team"] <= F1B_Z_MAX)}
    if team_table and zconst:
        di = {d: i for i, d in enumerate(team_table["dates"])}
        ti = {str(t): i for i, t in enumerate(team_table["teams"])}
        U = np.asarray(team_table["U"], float)
        ok = [i for i, a in enumerate(gate) if str(a["slate_date"]) in di and str(a["team_id"]) in ti]
        d_idx = np.asarray([di[str(gate[i]["slate_date"])] for i in ok])
        t_idx = np.asarray([ti[str(gate[i]["team_id"])] for i in ok])
        obs, p_lo, p_two, sd = permutation_p(y[ok], logit(mid[ok]), d_idx, t_idx, U, n_perm, SEED,
                                             zconst["mu"], zconst["sd"])
        out["F1c_permutation"] = {"n": len(ok), "slope": _f(obs), "p_one_sided": _f(p_lo), "p_two_sided": _f(p_two),
                                  "perm_sd": _f(sd), "n_perm": n_perm, "pass": bool(p_lo <= F1C_P_MAX)}
    else:
        out["F1c_permutation"] = None
    fl = np.asarray([bool(a["short_flag"]) for a in gate])
    res = y - ask
    dd, se = cboot_diff(res, fl, ~fl, dates)
    h1 = np.asarray([d[5:] < "07-01" for d in dates])
    halves = []
    for m in (h1, ~h1):
        if (fl & m).sum() and (~fl & m).sum():
            halves.append(float(res[fl & m].mean() - res[~fl & m].mean()))
        else:
            halves.append(None)
    f2 = {"flagged": int(fl.sum()), "flagged_dates": int(len(set(d for d, f_ in zip(dates, fl) if f_))),
          "hit_flagged": _f(y[fl].mean()) if fl.sum() else None, "hit_unflagged": _f(y[~fl].mean()) if (~fl).sum() else None,
          "ask_flagged": _f(ask[fl].mean()) if fl.sum() else None, "ask_unflagged": _f(ask[~fl].mean()) if (~fl).sum() else None,
          "diff_pp": None if dd is None else _f(dd * 100), "se_pp": None if se is None else _f(se * 100),
          "half_season_diff_pp": [None if h is None else _f(h * 100) for h in halves]}
    same_sign = all(h is not None and h < 0 for h in halves)
    enough = bool(f2["flagged"] >= F2_MIN_FLAGGED and f2["flagged_dates"] >= F2_MIN_DATES)
    f2["enough_sample"] = enough
    f2["pass"] = bool(enough and dd is not None and dd * 100 <= F2_DIFF_MAX_PP and same_sign)
    out["F2_flag"] = f2
    if len(plac) >= 50:
        pb = _slope_block(arr(plac, "hit"), arr(plac, "side_mid"), arr(plac, "u_short10_z"),
                          [str(a["slate_date"]) for a in plac], [str(a["team_id"]) for a in plac])
        pb["pass"] = bool(abs(pb["z_date"]) < F3_ABS_Z_MAX)
        out["F3_placebo"] = pb
    else:
        out["F3_placebo"] = {"n": len(plac), "pass": None}
    frozen = [out["F1_slope"]["pass"], out["F2_flag"]["pass"], out["F3_placebo"]["pass"], out["F4_hygiene"]["pass"]]
    added = [out["F1b_team_cluster"]["pass"]] + ([out["F1c_permutation"]["pass"]] if out["F1c_permutation"] else [])
    out["pass_frozen_F1_F4"] = bool(all(x is True for x in frozen))
    out["pass_with_cla308_additions"] = bool(out["pass_frozen_F1_F4"] and all(added))
    # standing order: promotion needs a FORWARD t-stat of 3.0 or better. Forward legs only, team-clustered.
    out["F5_standing_order_forward_t3"] = {"z_team_forward_only": f1["z_team"], "pass": bool(f1["z_team"] <= F5_T_MAX)}
    out["promotable_under_standing_orders"] = bool(out["pass_with_cla308_additions"] and out["F5_standing_order_forward_t3"]["pass"])
    out["verdict"] = ("eligible_for_blaine_review" if out["promotable_under_standing_orders"] else
                      "gate_passed_forward_t_under_3_keep_shadow" if out["pass_with_cla308_additions"] else
                      "frozen_gate_passed_but_team_inference_failed" if out["pass_frozen_F1_F4"] else "not_promoted")
    if min(seasons) <= DISCOVERY_SEASON:
        # the lead was found on these legs: a replay can check the code, it can never promote anything
        out["verdict"] = "in_sample_replay_not_a_forward_result"
        out["pass_frozen_F1_F4"] = out["pass_with_cla308_additions"] = out["promotable_under_standing_orders"] = False
    return out


def false_pass_and_power(perm_sd, se_date, se_team, true_slopes=(0.0, -0.0667, -0.1335)):
    """Chance that F1 (season alone) and F1b both pass when the season slope is N(true, perm_sd): the
    team-label permutation gives the honest sampling spread of a team-level slope. Normal approximation."""
    def phi(x):
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))
    thr_f1 = min(F1_SLOPE_MAX, F1_Z_MAX * se_date)
    thr_both = min(thr_f1, F1B_Z_MAX * se_team)
    r2 = math.sqrt(2.0)
    thr_f5_1, thr_f5_2 = F5_T_MAX * se_team, F5_T_MAX * se_team / r2      # one forward season, two pooled
    return {"slope_needed_F1": _f(thr_f1), "slope_needed_F1_and_F1b": _f(thr_both),
            "slope_needed_F5_one_season": _f(thr_f5_1), "slope_needed_F5_two_seasons": _f(thr_f5_2),
            "by_true_slope": [{"true_slope": t, "p_pass_F1": _f(phi((thr_f1 - t) / perm_sd)),
                               "p_pass_F1_and_F1b": _f(phi((thr_both - t) / perm_sd)),
                               "p_reach_F5_one_season": _f(phi((thr_f5_1 - t) / perm_sd)),
                               "p_reach_F5_two_seasons": _f(phi((thr_f5_2 - t) / (perm_sd / r2)))} for t in true_slopes]}


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Evaluate the frozen MLB-04b forward gate on graded leg annotations")
    ap.add_argument("--legs", required=True, help="JSONL of graded annotations (gate and placebo legs)")
    ap.add_argument("--season", required=True, type=int, nargs="+", help="forward season(s) to evaluate, pooled")
    ap.add_argument("--pooled-prior", help="JSONL of earlier-season gate legs for the pooled z")
    ap.add_argument("--team-table", help="JSON {dates, teams, U} of as-of u_short10 for the permutation")
    ap.add_argument("--constants", help="JSON with u_short10_z {mu, sd}")
    ap.add_argument("--n-perm", type=int, default=2000)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    tt = zc = None
    if a.team_table and a.constants:
        with open(a.team_table) as fh:
            tt = json.load(fh)
        with open(a.constants) as fh:
            zc = json.load(fh)["u_short10_z"]
    res = evaluate(read_jsonl(a.legs), a.season, read_jsonl(a.pooled_prior) if a.pooled_prior else None, tt, zc, a.n_perm)
    txt = json.dumps(res, indent=1, sort_keys=True)
    if a.out:
        with open(a.out, "w") as fh:
            fh.write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
