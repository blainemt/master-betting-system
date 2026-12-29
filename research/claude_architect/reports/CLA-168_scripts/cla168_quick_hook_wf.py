#!/usr/bin/env python3
"""CLA-168 prototype: manager third-time-through quick-hook index and its walk-forward leg test.

STATUS: NEVER EXECUTED. The CLA-168 session could not run Python or DuckDB, and the per-start
files below are zstd parquet, so this script has not been run or debugged. Treat the first run as a test
of the script as well as of the index.

Read-only on inputs. Writes only into --out. Touches no database, no production module, no order path.

Inputs (already on disk):
  <src>/box_starters_{2023..2026}.parquet   one row per team-game starter: outs, battersFaced,
                                            numberOfPitches, runs, strikeOuts, team_id, pitcher_id
  <src>/games_{2023..2026}.parquet          game_pk, season, official_date, game_type, home_id, away_id
Optional:
  --managers CSV  team_id,manager_id,from_date,to_date   (Stats API /teams/{id}/coaches, job "Manager")
                  Without it the index is keyed on the team and every row is tagged mgr_source=team_proxy.

Usage:
  python3 cla168_quick_hook_wf.py --src research/freebuff_runs/fbq529_work \
          --out research/claude_architect/reports/CLA-168_scripts/run1
"""
import argparse
import json
import os
from collections import defaultdict, deque

import numpy as np
import pandas as pd

SEASONS = [2023, 2024, 2025, 2026]
TEST_SEASONS = [2024, 2025, 2026]
OUT_RUNGS = list(range(10, 22))      # outs >= k
K_RUNGS = list(range(2, 11))         # strikeouts >= k

# ---- index definition (frozen before any test season is scored) -------------------------------------------
W_LO, W_HI = 18, 21      # exit window in batters faced: after the last batter of pass 2 .. third batter of pass 3
LONG_BF = 25             # long leash: faced at least seven batters of pass 3
OPENER_BF, OPENER_PIT = 9, 40   # opener / planned short start: excluded from the index denominator
CLEAN_RUNS = 2           # "pitching well": at most two runs charged
QH_MAX_PIT = 95          # a removal above 95 pitches is a pitch-count removal, not a quick hook
M_PREV, M_CUR = 20.0, 10.0      # shrinkage, in expected events (report section 6.3)
LEASH_EDGES = [80.0, 90.0, 98.0]  # pitcher's own mean pitches over his last 10 starts
MIN_HIST = 3             # starts needed before a pitcher gets a leash bucket
BOOT = 500
RNG = np.random.default_rng(168)


def load(src):
    box = pd.concat([pd.read_parquet(f"{src}/box_starters_{s}.parquet") for s in SEASONS], ignore_index=True)
    gm = pd.concat([pd.read_parquet(f"{src}/games_{s}.parquet") for s in SEASONS], ignore_index=True)
    gm = gm[["game_pk", "season", "official_date", "game_type", "home_id"]].drop_duplicates("game_pk")
    df = box.merge(gm, on="game_pk", how="inner")
    df = df[df.game_type == "R"].copy()
    df["date"] = pd.to_datetime(df.official_date)
    ren = {"battersFaced": "bf", "numberOfPitches": "pit", "strikeOuts": "k"}
    df = df.rename(columns=ren)
    for c in ["outs", "bf", "pit", "runs", "k"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["outs", "bf", "pit", "runs", "k"])
    df["home"] = (df.team_id == df.home_id).astype(int)
    df = df.drop_duplicates(["game_pk", "team_id"]).sort_values(["date", "game_pk", "team_id"]).reset_index(drop=True)
    # start-level labels (all are outcomes of the game itself; used only to update state AFTER the date)
    df["opener"] = ((df.bf <= OPENER_BF) & (df.pit <= OPENER_PIT)).astype(int)
    df["elig"] = ((df.opener == 0) & (df.bf >= W_LO)).astype(int)
    df["exit_w3"] = ((df.elig == 1) & (df.bf <= W_HI)).astype(int)
    df["qh3"] = ((df.exit_w3 == 1) & (df.runs <= CLEAN_RUNS) & (df.pit <= QH_MAX_PIT)).astype(int)
    df["ko3"] = ((df.exit_w3 == 1) & (df.runs > CLEAN_RUNS)).astype(int)
    df["long3"] = ((df.elig == 1) & (df.bf >= LONG_BF)).astype(int)
    df["short10"] = (df.outs < 10).astype(int)
    return df


def manager_lookup(path):
    if not path:
        return None
    m = pd.read_csv(path, parse_dates=["from_date", "to_date"])
    by_team = defaultdict(list)
    for r in m.itertuples():
        by_team[int(r.team_id)].append((r.from_date, r.to_date, str(r.manager_id)))

    def look(team_id, date):
        for lo, hi, mid in by_team.get(int(team_id), []):
            if lo <= date <= hi:
                return mid
        return None
    return look


def leash_bucket(mean_pit, n_hist):
    if n_hist < MIN_HIST or mean_pit is None:
        return "unk"
    for i, e in enumerate(LEASH_EDGES):
        if mean_pit < e:
            return f"b{i}"
    return f"b{len(LEASH_EDGES)}"


def build_features(df, look=None):
    """One pass in date order. Every feature for date d uses rows with date < d only: the state is updated
    after all rows of the date have been written, so doubleheaders cannot leak."""
    pit_hist = defaultdict(lambda: deque(maxlen=10))   # pitcher -> last 10 (outs, bf, pit, k, runs)
    pit_n = defaultdict(int)
    lg = defaultdict(lambda: [0.0, 0.0, 0.0])          # leash bucket -> [eligible, qh3, long3], expanding
    lg_all = [0.0, 0.0, 0.0]
    lg_tot = {"n": 0.0, "outs": 0.0, "bf": 0.0, "pit": 0.0, "k": 0.0, "runs": 0.0}
    ts = defaultdict(lambda: defaultdict(float))        # (key, season) -> sums
    rows = []
    for date, grp in df.groupby("date", sort=True):
        staged = []
        for r in grp.itertuples():
            mgr = look(r.team_id, date) if look else None
            key = (int(r.team_id), mgr) if mgr else (int(r.team_id), "team")
            h = pit_hist[r.pitcher_id]
            n_hist = len(h)
            L = lg_tot
            ln = max(L["n"], 1.0)
            lg_outs, lg_bf, lg_pit = (L["outs"] / ln or 15.6), (L["bf"] / ln or 22.8), (L["pit"] / ln or 86.0)
            lg_k = L["k"] / max(L["bf"], 1.0) or 0.22
            lg_r = L["runs"] / max(L["bf"], 1.0) or 0.12
            s = [sum(x[i] for x in h) for i in range(5)] if n_hist else [0.0] * 5
            f = {
                "p_outs": (s[0] + 3 * lg_outs) / (n_hist + 3),
                "p_bf": (s[1] + 3 * lg_bf) / (n_hist + 3),
                "p_pit": (s[2] + 3 * lg_pit) / (n_hist + 3),
                "p_k_bf": (s[3] + 50 * lg_k) / (s[1] + 50),
                "p_r_bf": (s[4] + 50 * lg_r) / (s[1] + 50),
                "p_nlog": float(np.log1p(pit_n[r.pitcher_id])),
            }
            b = leash_bucket(s[2] / n_hist if n_hist else None, n_hist)
            all_e = max(lg_all[0], 1.0)
            base_qh = lg_all[1] / all_e if lg_all[0] >= 200 else 0.14     # 0.14 / 0.35: placeholders for the first
            base_long = lg_all[2] / all_e if lg_all[0] >= 200 else 0.35   # weeks of 2023 only (flagged in output)
            e_qh = (lg[b][1] + 20 * base_qh) / (lg[b][0] + 20)
            e_long = (lg[b][2] + 20 * base_long) / (lg[b][0] + 20)
            cur, prv = ts[(key, r.season)], ts[(key, r.season - 1)]
            r_prev_qh = (prv["o_qh"] + M_PREV) / (prv["e_qh"] + M_PREV)
            r_prev_long = (prv["o_long"] + M_PREV) / (prv["e_long"] + M_PREV)
            f.update({
                "qh3_idx": (cur["o_qh"] + M_CUR * r_prev_qh) / (cur["e_qh"] + M_CUR),
                "long3_idx": (cur["o_long"] + M_CUR * r_prev_long) / (cur["e_long"] + M_CUR),
                "qh3_num": cur["o_qh"], "qh3_exp": cur["e_qh"], "qh3_elig": cur["n_elig"],
                "qh3_num_prev": prv["o_qh"], "qh3_exp_prev": prv["e_qh"],
                # unconditional arm = the specialist's v3 idea: team outs per start and share reaching batter 19
                "u_outs": (cur["outs"] + 15 * ((prv["outs"] + 30 * lg_outs) / (prv["n"] + 30))) / (cur["n"] + 15),
                "u_tto3": (cur["tto3"] + 15 * ((prv["tto3"] + 30 * 0.86) / (prv["n"] + 30))) / (cur["n"] + 15),
                "u_short10": (cur["short10"] + 15 * ((prv["short10"] + 30 * 0.10) / (prv["n"] + 30))) / (cur["n"] + 15),
                "mgr_source": "manager" if mgr else "team_proxy", "mgr_key": f"{key[0]}|{key[1]}",
                "leash_bucket": b, "e_qh": e_qh, "e_long": e_long,
                "prior_placeholder": int(lg_all[0] < 200),
            })
            rows.append({**{c: getattr(r, c) for c in ["game_pk", "season", "team_id", "pitcher_id", "home",
                                                        "outs", "bf", "pit", "runs", "k", "opener", "elig",
                                                        "qh3", "ko3", "long3", "short10"]},
                         "date": date, **f})
            staged.append((r, key, b, e_qh, e_long))
        for r, key, b, e_qh, e_long in staged:          # update state only after the whole date is featurised
            pit_hist[r.pitcher_id].append((r.outs, r.bf, r.pit, r.k, r.runs))
            pit_n[r.pitcher_id] += 1
            for kk in ["outs", "bf", "pit", "k", "runs"]:
                lg_tot[kk] += getattr(r, kk)
            lg_tot["n"] += 1
            cur = ts[(key, r.season)]
            cur["n"] += 1
            cur["outs"] += r.outs
            cur["tto3"] += float(r.bf >= 19)
            cur["short10"] += r.short10
            if r.elig:
                lg[b][0] += 1; lg[b][1] += r.qh3; lg[b][2] += r.long3
                lg_all[0] += 1; lg_all[1] += r.qh3; lg_all[2] += r.long3
                cur["n_elig"] += 1
                cur["o_qh"] += r.qh3; cur["e_qh"] += e_qh
                cur["o_long"] += r.long3; cur["e_long"] += e_long
    out = pd.DataFrame(rows)
    out["log_qh3"] = np.log(out.qh3_idx.clip(0.2, 5.0))
    out["log_long3"] = np.log(out.long3_idx.clip(0.2, 5.0))
    return out


def fit_logit(X, y, lam=1.0, iters=40):
    X1 = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(X1.shape[1])
    R = lam * np.eye(X1.shape[1]); R[0, 0] = 0.0
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-np.clip(X1 @ w, -30, 30)))
        W = p * (1 - p) + 1e-9
        step = np.linalg.solve((X1 * W[:, None]).T @ X1 + R, X1.T @ (y - p) - R @ w)
        w = w + step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def predict(w, X):
    return 1.0 / (1.0 + np.exp(-np.clip(np.column_stack([np.ones(len(X)), X]) @ w, -30, 30)))


BASE = ["p_outs", "p_bf", "p_pit", "p_k_bf", "p_r_bf", "p_nlog", "home"]
ARMS = {"base": BASE, "uncond": BASE + ["u_outs", "u_tto3", "u_short10"],
        "cond": BASE + ["log_qh3", "log_long3"],
        "both": BASE + ["u_outs", "u_tto3", "u_short10", "log_qh3", "log_long3"]}


def cluster_boot(diff, dates):
    """Mean and date-clustered bootstrap SE of a per-leg difference."""
    g = pd.Series(diff).groupby(pd.Series(dates).values)
    s, n = g.sum().values, g.count().values
    idx = RNG.integers(0, len(s), size=(BOOT, len(s)))
    bs = s[idx].sum(1) / n[idx].sum(1)
    return float(diff.mean()), float(bs.std(ddof=1))


def lock_table(p, y, dates, extra=None):
    """Unfolded: YES legs (p >= 0.90) and NO legs (p <= 0.10) are reported separately."""
    rows = []
    for side, sp, hit in [("yes", p, y), ("no", 1 - p, 1 - y)]:
        for lo, hi in [(0.90, 0.95), (0.95, 1.0001)]:
            m = (sp >= lo) & (sp < hi)
            if m.sum() == 0:
                continue
            mean_gap, se = cluster_boot((hit[m] - sp[m]).astype(float), dates[m])
            rows.append({"side": side, "band": f"{int(lo*100)}-{min(int(hi*100),100)}", "n": int(m.sum()),
                         "dates": int(len(set(dates[m]))), "pred": float(sp[m].mean()), "hit": float(hit[m].mean()),
                         "gap": mean_gap, "gap_se_cluster": se, "brier": float(((sp[m] - hit[m]) ** 2).mean())})
    return rows


def tercile_table(p_base, y, idx, cuts, dates):
    """Within baseline 90%+ legs: hit rate by index tercile (cuts fixed on the training seasons)."""
    out = []
    t = np.digitize(idx, cuts)            # 0 = low index, 2 = high index
    for side, sp, hit in [("yes", p_base, y), ("no", 1 - p_base, 1 - y)]:
        m = sp >= 0.90
        cells = []
        for j in range(3):
            mj = m & (t == j)
            cells.append({"tercile": j, "n": int(mj.sum()), "pred": float(sp[mj].mean()) if mj.sum() else None,
                          "hit": float(hit[mj].mean()) if mj.sum() else None})
        hi, lo = m & (t == 2), m & (t == 0)
        d = None
        if hi.sum() and lo.sum():
            resid = (hit - sp).astype(float)
            a, sa = cluster_boot(resid[hi], dates[hi]); b, sb = cluster_boot(resid[lo], dates[lo])
            d = {"hi_minus_lo_resid": a - b, "se": float(np.hypot(sa, sb))}
        out.append({"side": side, "cells": cells, "contrast": d})
    return out


def walk_forward(F):
    res = []
    for T in TEST_SEASONS:
        tr, te = F[F.season < T], F[F.season == T]
        dates = te.date.values
        for stat, rungs, col in [("outs", OUT_RUNGS, "outs"), ("k", K_RUNGS, "k")]:
            for kk in rungs:
                ytr, yte = (tr[col] >= kk).astype(float).values, (te[col] >= kk).astype(float).values
                preds = {}
                for arm, cols in ARMS.items():
                    mu, sd = tr[cols].mean().values, tr[cols].std().replace(0, 1).values
                    w = fit_logit((tr[cols].values - mu) / sd, ytr)
                    preds[arm] = predict(w, (te[cols].values - mu) / sd)
                row = {"season": T, "stat": stat, "rung": kk, "n": int(len(te)), "base_rate": float(yte.mean())}
                for arm, p in preds.items():
                    pc = np.clip(p, 1e-4, 1 - 1e-4)
                    row[f"brier_{arm}"] = float(((p - yte) ** 2).mean())
                    row[f"logloss_{arm}"] = float(-(yte * np.log(pc) + (1 - yte) * np.log(1 - pc)).mean())
                    row[f"lock_{arm}"] = lock_table(p, yte, dates)
                    if arm != "base":
                        d, se = cluster_boot((p - yte) ** 2 - (preds["base"] - yte) ** 2, dates)
                        row[f"dbrier_{arm}"] = {"mean": d, "se_cluster": se}
                        lock = (np.maximum(preds["base"], 1 - preds["base"]) >= 0.90)
                        if lock.sum():
                            d2, se2 = cluster_boot(((p - yte) ** 2 - (preds["base"] - yte) ** 2)[lock], dates[lock])
                            row[f"dbrier_lock_{arm}"] = {"n": int(lock.sum()), "mean": d2, "se_cluster": se2}
                for name in ["log_qh3", "log_long3"]:
                    cuts = np.quantile(tr[name].values, [1 / 3, 2 / 3])
                    row[f"terciles_{name}"] = tercile_table(preds["base"], yte, te[name].values, cuts, dates)
                res.append(row)
    return res


def shadow_rows(F, season):
    """Shape of the shadow record (report section 7). Probabilities are left null here: the production
    champion model supplies p_base; this prototype only supplies the index block and the flags."""
    te = F[F.season == season]
    q_lo, q_hi = np.quantile(F[F.season < season].log_qh3, [1 / 3, 2 / 3])
    l_lo, l_hi = np.quantile(F[F.season < season].log_long3, [1 / 3, 2 / 3])
    for r in te.itertuples():
        flags = []
        if r.log_long3 > l_hi and r.log_qh3 < q_lo:
            flags.append("long_leash_no_ceiling_caution")
        if r.log_qh3 > q_hi:
            flags.append("quick_hook_mid_floor_caution")
        if r.u_short10 > 0.15:
            flags.append("short_start_team_floor_caution")
        yield {"schema": "cla168.quick_hook.shadow.v1", "slate_date": str(r.date.date()), "game_pk": int(r.game_pk),
               "team_id": int(r.team_id), "pitcher_id": int(r.pitcher_id), "mgr_key": r.mgr_key,
               "mgr_source": r.mgr_source, "asof": "prior_dates_only",
               "qh3": {"idx": round(r.qh3_idx, 4), "num": r.qh3_num, "exp": round(r.qh3_exp, 3),
                       "elig": r.qh3_elig, "num_prev": r.qh3_num_prev, "exp_prev": round(r.qh3_exp_prev, 3)},
               "long3_idx": round(r.long3_idx, 4), "u_tto3": round(r.u_tto3, 4), "u_short10": round(r.u_short10, 4),
               "leash_bucket": r.leash_bucket, "flags": flags, "action": "none_shadow_only",
               "p_base": None, "p_adj": None, "leg_refs": []}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--managers", default=None)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    df = load(a.src)
    F = build_features(df, manager_lookup(a.managers))
    F.to_parquet(f"{a.out}/qh_starts.parquet", index=False)
    desc = {"starts": int(len(F)), "by_season": F.groupby("season").agg(
        n=("outs", "size"), opener=("opener", "mean"), elig=("elig", "mean"), qh3=("qh3", "mean"),
        ko3=("ko3", "mean"), long3=("long3", "mean"), short10=("short10", "mean")).round(4).reset_index().to_dict("records")}
    # stability of the raw team-season rates: needed to set tau and check M_PREV / M_CUR (report section 6.3)
    t = F[F.elig == 1].groupby(["team_id", "season"]).agg(n=("qh3", "size"), qh3=("qh3", "mean"), long3=("long3", "mean")).reset_index()
    a1 = t.merge(t.assign(season=t.season + 1), on=["team_id", "season"], suffixes=("", "_prev"))
    desc["team_season_yoy_corr"] = {"qh3": float(a1.qh3.corr(a1.qh3_prev)), "long3": float(a1.long3.corr(a1.long3_prev)),
                                    "pairs": int(len(a1)), "sd_qh3": float(t.qh3.std()), "mean_n": float(t.n.mean())}
    res = walk_forward(F)
    json.dump({"desc": desc, "walk_forward": res}, open(f"{a.out}/qh_wf_results.json", "w"), indent=1, default=float)
    with open(f"{a.out}/qh_shadow_sample.jsonl", "w") as fh:
        for row in shadow_rows(F, TEST_SEASONS[-1]):
            fh.write(json.dumps(row, default=float) + "\n")
    print(json.dumps(desc, indent=1, default=float))


if __name__ == "__main__":
    main()
