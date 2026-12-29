#!/usr/bin/env python3
"""CLA-092: walk-forward check of the flag definitions on free-data analogs.

PFF has one snapshot, so the PFF columns themselves cannot be backtested. This script tests the
subset of flags whose inputs have a free nflverse analog (depth of target, catch rate, snap trend,
quarterback pairing, absence from the previous team game), against the CLA-081 walk-forward
detector probabilities (model M2), on test seasons 2022-2026.

Point-in-time rules:
  * every season-to-date feature for week w uses weeks < w of the same season only (shifted cumsum);
  * flag cut-points for test season S come from seasons < S only;
  * the baseline probability p2 for season S was fitted on seasons < S (CLA-081 P5);
  * the walk-forward adjustment for season S uses residuals from test seasons < S only.
Standard errors are clustered by season-week.

Reads CSV/JSONL only. Writes one JSON file beside itself. No database, no network.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(".")
OUT = ROOT / "research/claude_architect/reports/CLA-092_scripts/out/backtest_flag_analogs.json"
WEEKLY = [ROOT / f"data/raw/nfl_week_{y}.csv" for y in range(2020, 2026)] + [
    ROOT / "data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv"]
PREDS = ROOT / "research/claude_architect/reports/CLA-081_scripts/preds.jsonl"
COLS = ["player_id", "position", "season", "week", "team", "attempts", "targets", "receptions",
        "receiving_yards", "receiving_air_yards", "receiving_yards_after_catch"]


def cl_mean(v: np.ndarray, cl: np.ndarray):
    """Mean and cluster-robust SE (clusters = season-week)."""
    n = len(v)
    if n == 0:
        return float("nan"), float("nan")
    m = v.mean()
    df = pd.DataFrame({"v": v - m, "c": cl}).groupby("c")["v"].sum()
    C = len(df)
    se = math.sqrt(C / max(C - 1, 1) * float((df ** 2).sum())) / n
    return float(m), float(se)


def cl_diff(v: np.ndarray, flag: np.ndarray, cl: np.ndarray):
    """Difference in means (flagged - rest) with cluster-robust SE via a two-group linearisation."""
    f, r = v[flag], v[~flag]
    if len(f) == 0 or len(r) == 0:
        return float("nan"), float("nan")
    d = f.mean() - r.mean()
    infl = np.where(flag, (v - f.mean()) / len(f), -(v - r.mean()) / len(r))
    s = pd.DataFrame({"i": infl, "c": cl}).groupby("c")["i"].sum()
    C = len(s)
    return float(d), float(math.sqrt(C / max(C - 1, 1) * float((s ** 2).sum())))


def main() -> None:
    wk = pd.concat([pd.read_csv(p, usecols=COLS, low_memory=False) for p in WEEKLY], ignore_index=True)
    wk = wk.fillna({c: 0 for c in COLS[5:]})
    wk["t"] = wk["season"] * 100 + wk["week"]

    # ---- season-to-date analogs, strictly prior weeks
    r = wk[wk["position"].isin(["WR", "TE"])].sort_values(["player_id", "season", "week"]).copy()
    grp = r.groupby(["player_id", "season"])
    for src, dst in (("targets", "s_tgt"), ("receptions", "s_rec"), ("receiving_yards", "s_yds"),
                     ("receiving_air_yards", "s_air")):
        r[dst] = grp[src].cumsum() - r[src]
    r["s_games"] = grp.cumcount()
    r["prev_week"] = grp["week"].shift(1)
    r["adot"] = r["s_air"] / r["s_tgt"].where(r["s_tgt"] > 0)
    r["catch"] = r["s_rec"] / r["s_tgt"].where(r["s_tgt"] > 0)
    r["tgt_pg"] = r["s_tgt"] / r["s_games"].where(r["s_games"] > 0)

    # ---- team state: previous game week and the quarterback pairing proxy
    tq = wk[wk["attempts"] > 0].groupby(["season", "team", "week", "player_id"], as_index=False)["attempts"].sum()
    team_rows = []
    for (s, t), g in tq.groupby(["season", "team"]):
        weeks = sorted(g["week"].unique())
        for i, w in enumerate(weeks):
            prior = g[g["week"] < w]
            if prior.empty:
                team_rows.append((s, t, w, np.nan, np.nan, 0))
                continue
            lw = prior["week"].max()
            lp = prior[prior["week"] == lw].sort_values("attempts", ascending=False)["player_id"].iloc[0]
            share = prior[prior["player_id"] == lp]["attempts"].sum() / prior["attempts"].sum()
            team_rows.append((s, t, w, lw, share, prior["week"].nunique()))
    ts = pd.DataFrame(team_rows, columns=["season", "team", "week", "team_prev_week", "qb_last_share", "team_prior_games"])
    r = r.merge(ts, on=["season", "team", "week"], how="left")
    r["new_pairing"] = (r["qb_last_share"] < 0.30) & (r["team_prior_games"] >= 3)
    r["absent_last"] = r["prev_week"].notna() & r["team_prev_week"].notna() & (r["prev_week"] < r["team_prev_week"])

    # ---- baseline legs from CLA-081 predictions
    P = []
    with open(PREDS) as fh:
        for line in fh:
            d = json.loads(line)
            if d.get("kind") != "p" or d["mk"] not in ("recy", "rec") or d.get("stub"):
                continue
            P.append({"mk": d["mk"], "season": d["s"], "week": d["w"], "player_id": d["pid"], "x": d["x"],
                      "ks": d["ks"], "y": d["y"], "p2": d["p2"], "p0": d["p0"], "snt": d["f"].get("snt"), "sn1": d["f"].get("sn1")})
    P = pd.DataFrame(P).merge(
        r[["player_id", "season", "week", "position", "s_tgt", "s_games", "adot", "catch", "tgt_pg", "new_pairing", "absent_last"]],
        on=["player_id", "season", "week"], how="left")
    P["cl"] = P["season"] * 100 + P["week"]

    # ---- flags with cut-points from earlier seasons only
    for c in ("hot_catch", "cold_catch", "deep_role", "deep_volume"):
        P[c] = False
    cuts = {}
    for S in sorted(P["season"].unique()):
        tr = r[r["season"] < S]
        for pos in ("WR", "TE"):
            a = tr[(tr["position"] == pos) & (tr["s_tgt"] >= 30)]
            b = tr[(tr["position"] == pos) & (tr["s_tgt"] >= 20)]
            c_hi, c_lo = a["catch"].quantile(0.90), a["catch"].quantile(0.10)
            d80, d70, v60 = b["adot"].quantile(0.80), b["adot"].quantile(0.70), b["tgt_pg"].quantile(0.60)
            cuts[f"{S}|{pos}"] = {"catch_p90": float(c_hi), "catch_p10": float(c_lo), "adot_p80": float(d80), "adot_p70": float(d70), "tgt_pg_p60": float(v60)}
            m = (P["season"] == S) & (P["position"] == pos)
            P.loc[m, "hot_catch"] = (P.loc[m, "s_tgt"] >= 30) & (P.loc[m, "catch"] >= c_hi)
            P.loc[m, "cold_catch"] = (P.loc[m, "s_tgt"] >= 30) & (P.loc[m, "catch"] <= c_lo)
            P.loc[m, "deep_role"] = (P.loc[m, "s_tgt"] >= 20) & (P.loc[m, "adot"] >= d80)
            P.loc[m, "deep_volume"] = (P.loc[m, "s_tgt"] >= 20) & (P.loc[m, "adot"] >= d70) & (P.loc[m, "tgt_pg"] >= v60) & (P.loc[m, "s_games"] >= 4)
    P["snap_down"] = P["snt"].notna() & (P["snt"] <= -0.15)
    P["snap_up"] = P["snt"].notna() & (P["snt"] >= 0.15)
    P["new_pairing"] = P["new_pairing"].fillna(False).astype(bool)
    P["absent_last"] = P["absent_last"].fillna(False).astype(bool)
    risk = ["hot_catch", "deep_role", "snap_down", "new_pairing", "absent_last"]
    P["n_risk"] = P[risk].sum(axis=1)
    P["tier"] = np.where(P["n_risk"] == 0, "A", np.where(P["n_risk"] == 1, "B", "C"))

    # ---- leg sets
    def floor_leg(row):
        best = None
        for i in (0, 1, 2):                       # rungs 15/25/40 yards or 2/3/4 receptions
            if row["p2"][i] >= 0.87:
                best = i                          # tightest rung still rated 0.87 or better
        return best
    P["fi"] = P.apply(floor_leg, axis=1)
    F = P[P["fi"].notna()].copy()
    F["p"] = [p[int(i)] for p, i in zip(F["p2"], F["fi"])]
    F["hit"] = [y[int(i)] for y, i in zip(F["y"], F["fi"])]
    F["rung"] = [k[int(i)] for k, i in zip(F["ks"], F["fi"])]

    def walk_forward_adjust(L: pd.DataFrame, flag: str, pseudo: float = 50.0):
        """Shift flagged legs by the shrunk mean residual of flagged legs in earlier test seasons."""
        adj = L["p"].to_numpy(dtype=float).copy()
        used = np.zeros(len(L), dtype=bool)
        for S in sorted(L["season"].unique()):
            prev = L[(L["season"] < S) & L[flag]]
            if len(prev) == 0:
                continue
            delta = float((prev["hit"] - prev["p"]).sum() / (len(prev) + pseudo))
            m = ((L["season"] == S) & L[flag]).to_numpy()
            adj[m] = np.clip(adj[m] + delta, 0.01, 0.99)
            used |= m
        return adj, used

    def flag_table(L: pd.DataFrame, flags):
        out = []
        y, p, cl = L["hit"].to_numpy(dtype=float), L["p"].to_numpy(dtype=float), L["cl"].to_numpy()
        for fl in flags:
            f = L[fl].to_numpy(dtype=bool)
            d, se = cl_diff(y - p, f, cl)
            dh, seh = cl_diff(y, f, cl)
            adj, used = walk_forward_adjust(L, fl)
            db, sdb = cl_mean(((adj - y) ** 2 - (p - y) ** 2)[used], cl[used]) if used.any() else (float("nan"), float("nan"))
            out.append({"flag": fl, "n_flag": int(f.sum()), "hit_flag": float(y[f].mean()) if f.any() else None,
                        "p_flag": float(p[f].mean()) if f.any() else None, "brier_flag": float(((p - y) ** 2)[f].mean()) if f.any() else None,
                        "n_rest": int((~f).sum()), "hit_rest": float(y[~f].mean()), "p_rest": float(p[~f].mean()),
                        "brier_rest": float(((p - y) ** 2)[~f].mean()),
                        "hit_diff": dh, "hit_diff_se": seh, "resid_diff": d, "resid_diff_se": se,
                        "wf_n": int(used.sum()), "wf_dbrier": db, "wf_dbrier_se": sdb})
        return out

    res = {"cuts": cuts, "n_pred_rows": int(len(P)), "seasons": sorted(int(s) for s in P["season"].unique()),
           "feature_coverage": {c: float(P[c].notna().mean()) for c in ("adot", "catch", "snt", "s_tgt")},
           "floor": {}, "breakout": {}, "tier": {}, "calibration": {}}
    for mk in ("recy", "rec"):
        L = F[F["mk"] == mk]
        res["floor"][mk] = {"n": int(len(L)), "weeks": int(L["cl"].nunique()), "hit": float(L["hit"].mean()), "p": float(L["p"].mean()),
                            "brier": float(((L["p"] - L["hit"]) ** 2).mean()),
                            "rung_counts": {str(k): int(v) for k, v in L["rung"].value_counts().items()},
                            "flags": flag_table(L, risk + ["cold_catch", "deep_volume", "snap_up"])}
        res["tier"][mk] = []
        for tname, g in L.groupby("tier"):
            m, se = cl_mean((g["hit"] - g["p"]).to_numpy(dtype=float), g["cl"].to_numpy())
            res["tier"][mk].append({"tier": tname, "n": int(len(g)), "hit": float(g["hit"].mean()), "p": float(g["p"].mean()),
                                    "resid": m, "resid_se": se, "brier": float(((g["p"] - g["hit"]) ** 2).mean())})
        bins = [(0.87, 0.90), (0.90, 0.95), (0.95, 1.01)]
        res["calibration"][mk] = [{"lo": lo, "hi": hi, "n": int(((L["p"] >= lo) & (L["p"] < hi)).sum()),
                                   "p": float(L[(L["p"] >= lo) & (L["p"] < hi)]["p"].mean()),
                                   "hit": float(L[(L["p"] >= lo) & (L["p"] < hi)]["hit"].mean())} for lo, hi in bins]
        # tier by season, to see whether ordering is stable
        res["tier"][mk + "_by_season"] = [{"season": int(s), "tier": t_, "n": int(len(g)), "hit": float(g["hit"].mean()), "p": float(g["p"].mean())}
                                          for (s, t_), g in L.groupby(["season", "tier"])]
        # breakout rungs
        Bk = P[P["mk"] == mk].copy()
        res["breakout"][mk] = {}
        for label, idx in ((("100+", 5), ("75+", 4), ("1.5x median + 10", 7)) if mk == "recy" else (("8+", 5), ("6+", 4), ("1.5x median + 2", 7))):
            Lb = Bk.copy()
            Lb["p"] = [p[idx] for p in Lb["p2"]]
            Lb["hit"] = [y[idx] for y in Lb["y"]]
            res["breakout"][mk][label] = {"n": int(len(Lb)), "hit": float(Lb["hit"].mean()), "p": float(Lb["p"].mean()),
                                          "brier": float(((Lb["p"] - Lb["hit"]) ** 2).mean()),
                                          "flags": flag_table(Lb, ["deep_volume", "deep_role", "cold_catch", "hot_catch", "snap_up", "snap_down", "new_pairing"])}
    OUT.write_text(json.dumps(res, indent=1))

    def show(rows):
        for x in rows:
            print(f"  {x['flag']:<12} n={x['n_flag']:>5} hit={x['hit_flag']:.3f} p={x['p_flag']:.3f} | rest n={x['n_rest']:>5} hit={x['hit_rest']:.3f} p={x['p_rest']:.3f}"
                  f" | hit_diff={x['hit_diff']:+.3f}({x['hit_diff_se']:.3f}) resid_diff={x['resid_diff']:+.3f}({x['resid_diff_se']:.3f})"
                  f" | wf n={x['wf_n']} dBrier={x['wf_dbrier']:+.5f}({x['wf_dbrier_se']:.5f})")
    print("rows", len(P), "coverage", res["feature_coverage"])
    for mk in ("recy", "rec"):
        f = res["floor"][mk]
        print(f"FLOOR {mk}: n={f['n']} weeks={f['weeks']} hit={f['hit']:.4f} p={f['p']:.4f} brier={f['brier']:.4f} rungs={f['rung_counts']}")
        show(f["flags"])
        print("  tiers", [(t["tier"], t["n"], round(t["hit"], 4), round(t["p"], 4), round(t["resid"], 4), round(t["resid_se"], 4)) for t in res["tier"][mk]])
        print("  calib", [(c["lo"], c["n"], round(c["p"], 4), round(c["hit"], 4)) for c in res["calibration"][mk]])
        for label, b in res["breakout"][mk].items():
            print(f"BREAKOUT {mk} {label}: n={b['n']} hit={b['hit']:.4f} p={b['p']:.4f} brier={b['brier']:.4f}")
            show(b["flags"])


if __name__ == "__main__":
    main()
