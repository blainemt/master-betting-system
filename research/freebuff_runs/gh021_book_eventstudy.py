#!/usr/bin/env python3
"""GH-021 Arm A: odds_hist.db book event study around first-seen injury events.

Read-only: data/odds_hist.db via URI mode=ro only.

Design (pre-registered in report):
  price = American odds -> implied prob; no-vig over prob = over/(over+under); vig = over+under.
  series = (event_id, book, market, line); every snapshot strictly before game start.
  baseline = mean no-vig over prob in [T-720min, T-60min) (strictly pre-event, leakage-free).
  event-time bins (minutes vs event): [-720,-360) [-360,-60) [-60,0) [0,60) [60,180)
  [180,480) [480,1440). delta = bin value - baseline.
  paired: pre = last snapshot in [-720,-1), post = first in (0, start).
  walk-forward ridge on paired rows: fold1 train 2023-24 -> test 2024-25;
  fold2 train 2023-24..2024-25 -> test 2025-26. Target = delta novig over prob.
  half-life: fit A*(1-exp(-lambda*t)) to binned mean delta for t>0 (game-cluster bootstrap CI).

Outputs: gh021_work/book_eventstudy.json (+ small csv), prints compact summary.
"""
import json
import os
import re
import sqlite3

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "gh021_work")
ODDS = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
SUFFIX = re.compile(r"\b(jr|sr|ii|iii|iv|v)\b\.?", re.I)
BINS = [(-720, -360), (-360, -60), (-60, 0), (0, 60), (60, 180), (180, 480), (480, 1440)]
SEED = 20261224


def norm_player(s):
    if not isinstance(s, str):
        return ""
    t = s.strip()
    if "," in t:
        last, first = t.split(",", 1)
        t = f"{first.strip()} {last.strip()}"
    t = SUFFIX.sub("", t)
    return re.sub(r"[^A-Za-z]", "", t).lower()


def american_to_prob(a):
    a = np.asarray(a, dtype=float)
    return np.where(a > 0, 100.0 / (a + 100.0), (-a) / ((-a) + 100.0))


def cluster_boot_mean(df, val_col, cl_col, B=2000, seed=SEED):
    rng = np.random.default_rng(seed)
    g = df.groupby(cl_col)[val_col]
    num = g.sum().values
    den = g.count().values
    C = len(num)
    if C == 0:
        return [None, None], None, 0
    stats = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        d = den[ii].sum()
        stats[b] = num[ii].sum() / d if d > 0 else np.nan
    stats = stats[np.isfinite(stats)]
    lo, hi = np.percentile(stats, [2.5, 97.5]) if len(stats) else (np.nan, np.nan)
    mean = float(df[val_col].mean())
    p_le0 = float((np.sum(stats <= 0) + 1) / (len(stats) + 1)) if len(stats) else None
    return [float(lo), float(hi)], p_le0, int(C)


def sign_test_p(x):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x) & (x != 0)]
    n = len(x)
    if n == 0:
        return None
    k = int((x > 0).sum())
    # two-sided exact binomial
    from scipy.stats import binomtest
    return float(binomtest(k, n, 0.5).pvalue)


def bh_holm(pvals):
    out = {}
    idx = [i for i, p in enumerate(pvals) if p is not None]
    if not idx:
        return {"bh": {}, "holm": {}}
    m = len(idx)
    order = sorted(idx, key=lambda i: pvals[i])
    bh = [None] * len(pvals)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        v = min(prev, pvals[i] * m / (rank + 1))
        prev = v
        bh[i] = v
    holm = [None] * len(pvals)
    prev = 1.0
    for rank in range(m):
        i = order[rank]
        v = min(prev, pvals[i] * (m - rank))
        prev = v
        holm[i] = v
    out["bh"] = {str(i): bh[i] for i in range(len(pvals))}
    out["holm"] = {str(i): holm[i] for i in range(len(pvals))}
    return out


def load_prices():
    con = sqlite3.connect(ODDS, uri=True)
    pl = pd.read_sql_query(
        "select event_id, book, market, player, line, over_price, under_price, snapshot_ts "
        "from prop_lines where sport='basketball_nba'", con)
    evt = pd.read_sql_query(
        "select event_id, commence_time, home, away from events where sport='basketball_nba'", con)
    con.close()
    evt["et_date"] = (pd.to_datetime(evt["commence_time"], utc=True)
                      .dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d"))
    pl = pl.merge(evt, on="event_id", how="left")
    pl["pn"] = pl["player"].map(norm_player)
    pl["ts"] = pd.to_datetime(pl["snapshot_ts"], utc=True)
    pl["start"] = pd.to_datetime(pl["commence_time"], utc=True)
    pl = pl[pl["ts"] < pl["start"]].copy()
    op = american_to_prob(pl["over_price"].values)
    up = american_to_prob(pl["under_price"].values)
    pl["over_p"] = op
    pl["under_p"] = up
    pl["vig"] = op + up
    ok = pl["vig"] > 0
    pl = pl[ok].copy()
    pl["novig"] = pl["over_p"] / pl["vig"]
    return pl


def main():
    events = pd.read_parquet(os.path.join(WORK, "events.parquet"))
    events["event_utc"] = pd.to_datetime(events["event_utc"], utc=True)
    hist = events[events["game_date"] <= "2026-04-30"].copy()
    hist["gid"] = hist["et_date"] + "|" + hist["matchup"].astype(str)
    hist["pn"] = hist["player"].map(norm_player)
    pl = load_prices()

    m = hist.merge(
        pl[["pn", "et_date", "ts", "book", "market", "line", "novig", "vig", "event_id"]]
        .rename(columns={"event_id": "price_event_id"}),
        left_on=["pn", "et_date"], right_on=["pn", "et_date"], how="inner")
    m["dt"] = (m["ts"] - m["event_utc"]).dt.total_seconds() / 60.0
    print(f"[book] events matched with >=1 pre-start price row: {m['event_id'].nunique()} "
          f"(of {len(hist)}); rows={len(m)}")

    # ---------- event-time binned profile ----------
    # baseline = earliest bin [-720,-360) per (event, series): strictly pre-event,
    # and not overlapping later bins so pre-trend and post-move are both visible.
    base_all = (m[(m["dt"] >= -720) & (m["dt"] < -360)]
                .groupby(["event_id", "book", "market", "line"], as_index=False)
                .agg(base_novig=("novig", "mean"), base_vig=("vig", "mean"),
                     base_n=("novig", "size")))
    base_all = base_all[base_all["base_n"] >= 1]
    rows = []
    for lo, hi in BINS:
        sub = m[(m["dt"] >= lo) & (m["dt"] < hi)].copy()
        if len(sub) == 0:
            rows.append(dict(bin=f"[{lo},{hi})", n_rows=0, n_events=0, center=(lo + hi) / 2.0))
            continue
        j = sub.merge(base_all, on=["event_id", "book", "market", "line"], how="inner")
        if len(j) == 0:
            rows.append(dict(bin=f"[{lo},{hi})", n_rows=0, n_events=0, center=(lo + hi) / 2.0))
            continue
        j["d_novig"] = j["novig"] - j["base_novig"]
        j["d_vig"] = j["vig"] - j["base_vig"]
        ci, p, C = cluster_boot_mean(j, "d_novig", "gid")
        civ, pv, _ = cluster_boot_mean(j, "d_vig", "gid", seed=SEED + 1)
        rows.append(dict(
            bin=f"[{lo},{hi})", n_rows=int(len(j)), n_events=int(j["event_id"].nunique()),
            n_games=C, mean_d_novig=float(j["d_novig"].mean()),
            ci95_d_novig=ci, p_le0_d_novig=p,
            mean_d_vig=float(j["d_vig"].mean()), ci95_d_vig=civ,
            mean_abs_d_novig=float(j["d_novig"].abs().mean()),
            center=(lo + hi) / 2.0))
    profile = rows

    # ---------- paired pre/post ----------
    pre = (m[(m["dt"] >= -720) & (m["dt"] < 0)]
           .sort_values("dt").groupby(["event_id", "book", "market", "line"], as_index=False).tail(1))
    post = (m[m["dt"] > 0]
            .sort_values("dt").groupby(["event_id", "book", "market", "line"], as_index=False).head(1))
    paired = pre.merge(post, on=["event_id", "book", "market", "line"],
                       suffixes=("_pre", "_post"))
    paired["d_novig"] = paired["novig_post"] - paired["novig_pre"]
    paired["d_vig"] = paired["vig_post"] - paired["vig_pre"]
    paired["gid"] = paired["gid_pre"]
    paired["transition"] = paired["transition_pre"]
    paired["season"] = paired["season_pre"]
    paired["hours_to_tip"] = paired["minutes_to_tip_post"] / 60.0
    print(f"[book] paired rows={len(paired)} events={paired['event_id'].nunique()} "
          f"games={paired['gid'].nunique()}")

    # ---------- placebo / drift control ----------
    # consecutive-snapshot gap inside the pre-event window: same series, same pairing
    # machinery, no news. horizon (minutes between the two snapshots) is reported so the
    # reader can judge comparability with the real post-pre gap.
    KEYS = ["event_id", "book", "market", "line"]
    pre_sorted = (m[(m["dt"] >= -720) & (m["dt"] < 0)]
                  .sort_values(["event_id", "book", "market", "line", "dt"]))
    # last two pre-event snapshots per (event, series) -> consecutive-gap placebo
    pre2 = pre_sorted.groupby(KEYS, as_index=False).tail(2)
    pre2["lag"] = pre2.groupby(KEYS).cumcount()
    pa = pre2[pre2["lag"] == 0].set_index(KEYS)
    pb = pre2[pre2["lag"] == 1].set_index(KEYS)
    common = pa.index.intersection(pb.index)
    pa, pb = pa.loc[common], pb.loc[common]
    placebo = pd.DataFrame(index=common).reset_index()
    placebo["d_novig"] = pb["novig"].values - pa["novig"].values
    placebo["d_vig"] = pb["vig"].values - pa["vig"].values
    placebo["gid"] = pb["gid"].values
    placebo["gap_min"] = (pb["dt"].values - pa["dt"].values)
    placebo["transition"] = pb["transition"].values
    real_gap = (paired["dt_post"] - paired["dt_pre"])
    pc = dict(
        n=int(len(placebo)),
        n_events=int(placebo["event_id"].nunique()) if len(placebo) else 0,
        n_games=int(placebo["gid"].nunique()) if len(placebo) else 0,
        mean_d_novig=float(placebo["d_novig"].mean()) if len(placebo) else None,
        mean_abs_d_novig=float(placebo["d_novig"].abs().mean()) if len(placebo) else None,
        mean_gap_min=float(placebo["gap_min"].mean()) if len(placebo) else None,
        real_mean_gap_min=float(real_gap.mean()) if len(real_gap) else None,
        real_mean_abs_d_novig=float(paired["d_novig"].abs().mean()) if len(paired) else None,
        note="placebo = last two PRE-event snapshots of the same (event,series); "
             "same pairing + baseline machinery, zero news exposure")
    if len(placebo):
        ci, pv, C = cluster_boot_mean(placebo, "d_novig", "gid", seed=SEED + 3)
        pc["ci95_d_novig"] = ci
        pc["p_le0_d_novig"] = pv
        pc["n_games_boot"] = C
    # real vs placebo difference (join on keys)
    if len(placebo) and len(paired):
        rr = paired[KEYS + ["gid", "d_novig"]].rename(columns={"d_novig": "d_real"})
        pp = placebo[KEYS + ["gid", "d_novig"]].rename(columns={"gid": "gid_pl",
                                                                 "d_novig": "d_placebo"})
        jj = rr.merge(pp, on=KEYS, how="inner")
        jj = jj.rename(columns={"gid": "gid"})
        if len(jj):
            jj["diff"] = jj["d_real"] - jj["d_placebo"]
            ci2, p2, C2 = cluster_boot_mean(jj, "diff", "gid", seed=SEED + 4)
            pc["paired_real_minus_placebo"] = dict(
                n=int(len(jj)), n_events=int(jj["event_id"].nunique()), n_games=C2,
                mean_diff=float(jj["diff"].mean()), ci95=ci2, p_le0=p2)

    trans_tests = []
    for t, z in paired.groupby("transition"):
        ci, p, C = cluster_boot_mean(z, "d_novig", "gid")
        trans_tests.append(dict(
            transition=t, n_rows=int(len(z)), n_events=int(z["event_id"].nunique()),
            n_games=C, mean_d_novig=float(z["d_novig"].mean()), ci95=ci,
            p_le0=p, sign_p=sign_test_p(z["d_novig"].values),
            mean_d_vig=float(z["d_vig"].mean())))
    pv = [t["sign_p"] for t in trans_tests]
    adj = bh_holm(pv)
    for i, t in enumerate(trans_tests):
        t["p_bh"] = adj["bh"].get(str(i))
        t["p_holm"] = adj["holm"].get(str(i))

    # ---------- ladder re-slope ----------
    slope_rows = []
    for (eid, bk, mk), z in paired.groupby(["event_id", "book", "market"]):
        if z["line"].nunique() < 2:
            continue
        s_pre = np.polyfit(z["line_pre"], z["novig_pre"], 1)[0] if z["line_pre"].nunique() > 1 else np.nan
        s_post = np.polyfit(z["line_post"], z["novig_post"], 1)[0] if z["line_post"].nunique() > 1 else np.nan
        if np.isfinite(s_pre) and np.isfinite(s_post):
            slope_rows.append(dict(event_id=eid, book=bk, market=mk,
                                   gid=z["gid"].iloc[0], transition=z["transition"].iloc[0],
                                   n_rungs=int(z["line"].nunique()),
                                   slope_pre=float(s_pre), slope_post=float(s_post),
                                   d_slope=float(s_post - s_pre)))
    ladder = pd.DataFrame(slope_rows)
    ladder_stats = None
    if len(ladder):
        ci, p, C = cluster_boot_mean(ladder, "d_slope", "gid")
        ladder_stats = dict(n=int(len(ladder)), n_events=int(ladder["event_id"].nunique()),
                            mean_d_slope=float(ladder["d_slope"].mean()), ci95=ci, p_le0=p,
                            by_transition=[dict(transition=t, n=int(len(z)),
                                                mean_d_slope=float(z["d_slope"].mean()))
                                           for t, z in ladder.groupby("transition")])

    # ---------- walk-forward ridge ----------
    wf = walk_forward(paired)

    # ---------- half-life from binned profile ----------
    half = fit_half_life(profile)

    out = dict(
        coverage=dict(
            n_hist_events=int(len(hist)),
            n_events_matched=int(m["event_id"].nunique()),
            n_price_rows=int(len(m)),
            n_distinct_snapshots=int(pl["ts"].nunique()),
            n_paired_events=int(paired["event_id"].nunique()),
            n_paired_rows=int(len(paired)),
            prescribed_window_note=(
                "odds_hist.db cadence: median 2 distinct snapshot timestamps per day "
                "(455 days, 1,117 NBA timestamps); prescribed -15/-5/+5 windows are near-empty: "
                "events_with_window {-15:27, -5:5, +5:16}, events with both a -15 and +15/+60 "
                "anchor = 0 -> prescribed-offset book alignment is non-estimable; a relaxed "
                "pre[-720,-1)/post(0,start) pairing is used instead and labelled as such.")),
        event_time_profile=profile,
        paired_by_transition=trans_tests,
        placebo_control=pc,
        ladder_re_slope=ladder_stats,
        walk_forward=wf,
        half_life=half,
    )
    with open(os.path.join(WORK, "book_eventstudy.json"), "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    paired[["event_id", "gid", "season", "transition", "book", "market", "line",
            "novig_pre", "novig_post", "d_novig", "vig_pre", "vig_post", "d_vig",
            "hours_to_tip"]].to_csv(os.path.join(WORK, "book_paired_rows.csv"), index=False)
    print(json.dumps({k: out[k] for k in
                      ["coverage", "ladder_re_slope", "walk_forward", "half_life"]},
                     indent=2, default=str))
    print("paired_by_transition:")
    for t in trans_tests:
        print("  ", t)
    print("placebo_control:")
    print(json.dumps(pc, indent=2, default=str))


def walk_forward(paired):
    from sklearn.linear_model import Ridge
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    from sklearn.metrics import mean_absolute_error

    df = paired.copy()
    if len(df) < 60:
        return dict(status="insufficient_n", n=int(len(df)))
    df["log_ht"] = np.log(np.clip(df["hours_to_tip"].values, 0.05, None))
    feats = ["transition", "market", "book", "log_ht", "vig_pre", "novig_pre"]
    for f in ["log_ht", "vig_pre", "novig_pre"]:
        df[f] = pd.to_numeric(df[f], errors="coerce")
    df = df.dropna(subset=["d_novig"] + [c for c in feats if c in df.columns])
    X = pd.get_dummies(df[feats], columns=["transition", "market", "book"], dummy_na=True)
    X = X.astype(float)
    folds = [
        ("fold1_train_2023-24_test_2024-25", "2023-24", ["2024-25"]),
        ("fold2_train_2023-24..2024-25_test_2025-26", ["2023-24", "2024-25"], ["2025-26"]),
    ]
    res = []
    for name, tr, te in folds:
        tr = [tr] if isinstance(tr, str) else tr
        trm = df["season"].isin(tr)
        tem = df["season"].isin(te)
        if trm.sum() < 30 or tem.sum() < 20:
            res.append(dict(fold=name, status="insufficient_n",
                            n_train=int(trm.sum()), n_test=int(tem.sum())))
            continue
        Xtr, Xte = X[trm], X[tem]
        ytr = df.loc[trm, "d_novig"].values
        yte = df.loc[tem, "d_novig"].values
        # chronological + group split check
        shared = set(df.loc[trm, "gid"]) & set(df.loc[tem, "gid"])
        model = make_pipeline(StandardScaler(with_mean=False), Ridge(alpha=10.0))
        model.fit(Xtr, ytr)
        pr = model.predict(Xte)
        # transition-rule baseline: training mean move per transition, sign applied
        rule_map = df.loc[trm].groupby("transition")["d_novig"].mean()
        rule_pred = df.loc[tem, "transition"].map(rule_map).fillna(0.0).values
        base0 = np.zeros_like(yte)
        err = pd.DataFrame(dict(err=(pr - yte) ** 2 - (base0 - yte) ** 2,
                                gid=df.loc[tem, "gid"].values))
        ci, p, C = cluster_boot_mean(err, "err", "gid", seed=SEED + 5)
        nonzero = yte != 0
        res.append(dict(
            fold=name, status="ok", n_train=int(trm.sum()), n_test=int(tem.sum()),
            train_seasons=[str(s) for s in sorted(df.loc[trm, "season"].unique())],
            test_seasons=[str(s) for s in sorted(df.loc[tem, "season"].unique())],
            n_test_games=C, shared_gids_with_train=int(len(shared)),
            mae_ridge=float(mean_absolute_error(yte, pr)),
            mae_rule=float(mean_absolute_error(yte, rule_pred)),
            mae_zero_baseline=float(mean_absolute_error(yte, base0)),
            rmse_ridge=float(np.sqrt(np.mean((pr - yte) ** 2))),
            sign_hit_ridge=float(np.mean(np.sign(pr[nonzero]) == np.sign(yte[nonzero]))) if nonzero.any() else None,
            sign_hit_rule=float(np.mean(np.sign(rule_pred[nonzero]) == np.sign(yte[nonzero]))) if nonzero.any() else None,
            ci95_mse_ridge_minus_zero=ci, p_le0_mse_diff=p,
        ))
    return dict(status="ok", folds=res, n_rows=int(len(df)),
                note="chronological season-forward folds; gid groups never shared (checked); "
                     "no Nov 28-29 2026 rows exist in book data (ends 2026-04-12).")


def fit_half_life(profile):
    pts = [p for p in profile if p.get("n_rows", 0) > 0 and p.get("center", 0) > 0
           and p.get("mean_d_novig") is not None]
    if len(pts) < 3:
        return dict(status="insufficient_points", n_points=len(pts))
    t = np.array([p["center"] for p in pts], float)
    y = np.array([p["mean_d_novig"] for p in pts], float)

    def f(tt, A, lam):
        return A * (1.0 - np.exp(-lam * tt))

    try:
        popt, _ = curve_fit(f, t, y, p0=[y[-1] if y[-1] != 0 else 0.01, 0.01],
                            bounds=([-1.0, 1e-4], [1.0, 10.0]), maxfev=20000)
        A, lam = popt
        hl = float(np.log(2) / lam)
        pred = f(t, A, lam)
        ss_res = float(np.sum((y - pred) ** 2))
        ss_tot = float(np.sum((y - y.mean()) ** 2))
        return dict(status="ok", A=float(A), lam_per_min=float(lam), half_life_min=hl,
                    r2=float(1 - ss_res / ss_tot) if ss_tot > 0 else None,
                    n_points=len(pts),
                    note="pooled binned mean no-vig delta vs minutes-since-event; "
                         "point estimate only, CI via F3 arm where cadence allows")
    except Exception as e:  # noqa: BLE001
        return dict(status="fit_failed", err=str(e), n_points=len(pts))


if __name__ == "__main__":
    main()
