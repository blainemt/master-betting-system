#!/usr/bin/env python3
"""CLA-092 prototype: PFF season-to-date snapshot -> per-player shadow features.

Research prototype only. Reads CSV files, writes only under --out-dir.
It never opens a database, never calls a network or trading API, and nothing
in production imports it.

Usage (from the repo root):
    python3 research/claude_architect/reports/CLA-092_scripts/pff_features.py

Outputs (under --out-dir):
    inventory.json            file/column inventory, blank rates, positions, team codes
    through_week.json         per-team through-week audit (CLA-050 rule A2) and stat audit
    receiver_features.csv     one row per PFF WR/TE/HB row: rates, posteriors, flags
    qb_features.csv           one row per PFF QB row
    team_units.csv            pass-rush, pass-block, run-block and coverage unit features
    shadow_rows.jsonl         one row per (upcoming game, player) with eligibility + flags
    summary.json              coverage, concordance with nflverse, flag counts, shrink constants
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

FORBIDDEN_SUFFIX = (".db", ".sqlite", "-wal", "-shm")
PFF_FILES = ["receiving_summary", "passing_summary", "offense_blocking",
             "pass_rush_summary", "defense_coverage_summary"]
TEAM_MAP = {"ARZ": "ARI", "BLT": "BAL", "CLV": "CLE", "HST": "HOU"}
RECV_POS = ("WR", "TE", "HB")
# CLA-050 section 5.1 pseudo-counts: fallback when the in-snapshot estimate is undefined.
K_FALLBACK = {("tprr", "WR"): 52, ("tprr", "TE"): 98, ("tprr", "HB"): 116,
              ("catch", "WR"): 47, ("catch", "TE"): 195, ("catch", "HB"): 183,
              ("contested", "WR"): 50, ("contested", "TE"): 50, ("contested", "HB"): 50,
              ("qb_press", "QB"): 162, ("qb_p2s", "QB"): 91, ("qb_scr", "QB"): 67,
              ("qb_twp", "QB"): 350, ("prwr", "ED"): 93, ("prwr", "DI"): 92, ("prwr", "LB"): 93,
              ("pr_allowed", "T"): 240, ("pr_allowed", "G"): 335, ("pr_allowed", "C"): 502,
              ("cov_tgt", "CB"): 361, ("cov_tgt", "S"): 90, ("cov_tgt", "LB"): 565}
K_YPR_REC = 30      # receptions, CLA-050 R3 [assumed]
K_ADOT_TGT = 25     # targets, CLA-050 R4 [assumed]
K_YPRR_ROUTES = 100  # routes [assumed]
STALE_FULL_DAYS, STALE_ZERO_DAYS = 8.0, 24.0   # CLA-050 rule A8


def guard(path: Path) -> Path:
    s = str(path).lower()
    if s.endswith(FORBIDDEN_SUFFIX) or ".box-store-snap-" in s:
        raise RuntimeError(f"refusing forbidden path: {path}")
    return path


def nk(name: str) -> str:
    s = re.sub(r"[^a-z]", "", str(name).lower())
    return re.sub(r"(jr|sr|iii|ii|iv)$", "", s)


def post(x, n, pi, k):
    """Beta-binomial posterior mean of a rate; n == 0 returns the prior."""
    return (x + k * pi) / (n + k)


def mom_k(x: pd.Series, n: pd.Series, n_min: float):
    """Method-of-moments prior mean, between-player SD and pseudo-count (CLA-050 q02)."""
    m = (n >= n_min) & x.notna() & n.notna()
    x, n = x[m].astype(float), n[m].astype(float)
    if len(x) < 8 or n.sum() <= 0:
        return None, None, None, int(len(x))
    N, p = n.sum(), x.sum() / n.sum()
    ss = (n * (x / n - p) ** 2).sum()
    tau2 = (ss - (len(x) - 1) * p * (1 - p)) / (N - (n ** 2).sum() / N)
    if tau2 <= 0:
        return float(p), 0.0, math.inf, int(len(x))
    return float(p), float(tau2 ** 0.5), float(p * (1 - p) / tau2 - 1), int(len(x))


def pct_rank(s: pd.Series, mask: pd.Series) -> pd.Series:
    """Percentile of each value within the masked reference population (0..1)."""
    ref = np.sort(s[mask].dropna().to_numpy(dtype=float))
    out = pd.Series(np.nan, index=s.index)
    if len(ref) == 0:
        return out
    ok = s.notna()
    out[ok] = np.searchsorted(ref, s[ok].to_numpy(dtype=float), side="right") / len(ref)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pff-dir", default="data/_guardian_paid_feeds/pff/2026-12-26")
    ap.add_argument("--crosswalk", default="research/matchup_features/cos100_paid_feeds/normalized/"
                                           "2026-12-26/crosswalk_players_2026-12-26.csv")
    ap.add_argument("--weekly", default="data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv")
    ap.add_argument("--games", default="data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv")
    ap.add_argument("--snaps", default="data/_guardian_backfill/2026-12-26/nfl/snap_counts_2026.csv")
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--out-dir", default="research/claude_architect/reports/CLA-092_scripts/out")
    a = ap.parse_args()
    pff_dir, out = guard(Path(a.pff_dir)), guard(Path(a.out_dir))
    out.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------------- 1. load + integrity
    man = json.loads((pff_dir / "manifest.json").read_text())
    captured = datetime.fromisoformat(man["captured_at_utc"])
    T, inv = {}, {"snapshot_date": man["snapshot_date"], "captured_at_utc": man["captured_at_utc"], "files": {}}
    for f in PFF_FILES:
        p = guard(pff_dir / f"{f}.csv")
        sha = hashlib.sha256(p.read_bytes()).hexdigest()
        want = next(x for x in man["files"] if x["file"] == p.name)
        df = pd.read_csv(p, dtype={"player_id": str})
        T[f] = df
        blank = (df.isna().mean() * 100).round(2)
        inv["files"][f] = {
            "rows": int(len(df)), "manifest_rows": want["data_rows"], "sha256_ok": sha == want["sha256"],
            "n_columns": int(df.shape[1]), "columns": list(df.columns),
            "positions": df["position"].value_counts().to_dict(),
            "team_codes": int(df["team_name"].nunique()),
            "has_season_week_or_date_column": bool(set(df.columns) & {"season", "week", "date", "game_id"}),
            "blank_pct_nonzero": {c: float(v) for c, v in blank.items() if v > 0},
            "duplicate_player_ids": int(df["player_id"].duplicated().sum()),
            "min_games": int(df["player_game_count"].min()), "max_games": int(df["player_game_count"].max()),
        }
    inv["leagues_present"] = "NFL only (32 NFL team codes; no college team in any file)"
    (out / "inventory.json").write_text(json.dumps(inv, indent=1))

    xw = pd.read_csv(guard(Path(a.crosswalk)), dtype=str)
    xw = xw[(xw["source"] == "pff") & (xw["entity_type"] == "player")]
    xmap = dict(zip(xw["vendor_entity_id"], xw["canonical_id"]))
    xmeth = dict(zip(xw["vendor_entity_id"], xw["match_method"]))

    wk = pd.read_csv(guard(Path(a.weekly)), low_memory=False)
    wk = wk[(wk["season"] == a.season) & (wk["season_type"] == "REG")].copy()
    gm = pd.read_csv(guard(Path(a.games)), low_memory=False)
    gm = gm[(gm["season"] == a.season) & (gm["game_type"] == "REG")].copy()
    gm["played"] = gm["home_score"].notna()
    # nflverse gametime is US Eastern; December/January is EST (UTC-5).
    gm["kickoff_utc"] = [datetime.strptime(f"{d} {t}", "%Y-%m-%d %H:%M").replace(tzinfo=timezone(timedelta(hours=-5)))
                         .astimezone(timezone.utc) for d, t in zip(gm["gameday"], gm["gametime"])]

    # ---------------------------------------------------------------- 2. through-week audit (A2, X3)
    team_weeks = {}
    for _, g in gm[gm["played"]].iterrows():
        for t in (g["home_team"], g["away_team"]):
            team_weeks.setdefault(t, []).append(int(g["week"]))
    cum = (wk.groupby(["player_id", "week"])[["receptions", "receiving_yards", "targets"]].sum()
             .sort_index().groupby(level=0).cumsum())
    last_team = wk.sort_values("week").groupby("player_id")["team"].last().to_dict()
    n_teams = wk.groupby("player_id")["team"].nunique().to_dict()

    def cum_at(pid, w):
        if pid not in cum.index.get_level_values(0):
            return None
        s = cum.loc[pid]
        s = s[s.index <= w]
        return None if s.empty else s.iloc[-1]

    rec = T["receiving_summary"].copy()
    rec["gsis"] = rec["player_id"].map(xmap)
    rec["xw_method"] = rec["player_id"].map(xmeth)
    rec["team_pff"] = rec["team_name"].replace(TEAM_MAP)
    rec["team"] = rec["gsis"].map(last_team).fillna(rec["team_pff"])
    rec["multi_team"] = (rec["gsis"].map(n_teams).fillna(1) > 1) | (rec["team"] != rec["team_pff"])
    skill = rec[rec["position"].isin(RECV_POS)]

    through, audit_rows = {}, []
    for t, weeks in sorted(team_weeks.items()):
        weeks = sorted(weeks)
        res = {}
        for w in weeks[-3:]:
            ok = tot = 0
            for _, r in skill[skill["team"] == t].iterrows():
                c = cum_at(r["gsis"], w)
                if c is None:
                    continue
                tot += 1
                ok += int(c["receptions"] == r["receptions"] and c["receiving_yards"] == r["yards"])
            res[w] = (ok, tot)
        best = max([w for w, (ok, tot) in res.items() if tot and ok / tot >= 0.9], default=None)
        through[t] = best
        audit_rows.append({"team": t, "last_played_week": weeks[-1], "through_week": best,
                           "games_through": sum(1 for w in weeks if best and w <= best),
                           "match_by_week": {str(w): f"{ok}/{tot}" for w, (ok, tot) in res.items()}})
    games_through = {r["team"]: r["games_through"] for r in audit_rows}

    def audit_player(r):
        w = through.get(r["team"])
        c = cum_at(r["gsis"], w) if w else None
        if c is None:
            return pd.Series({"stat_audit": "no_weekly_row", "off_tgt": np.nan})
        ok = c["receptions"] == r["receptions"] and c["receiving_yards"] == r["yards"]
        return pd.Series({"stat_audit": "pass" if ok else "fail", "off_tgt": float(c["targets"])})

    rec = pd.concat([rec, rec.apply(audit_player, axis=1)], axis=1)
    rec["through_week"] = rec["team"].map(through)
    rec["team_games"] = rec["team"].map(games_through)
    (out / "through_week.json").write_text(json.dumps(
        {"teams": audit_rows,
         "skill_rows": int(len(skill)), "skill_mapped": int(skill["gsis"].notna().sum()),
         "stat_audit": rec[rec["position"].isin(RECV_POS)]["stat_audit"].value_counts().to_dict()}, indent=1))

    # ---------------------------------------------------------------- 3. team dropback denominators
    tw = wk.groupby(["team", "week"])[["attempts", "sacks_suffered"]].sum()
    tw["db0"] = tw["attempts"] + tw["sacks_suffered"]          # no scrambles in the weekly file
    qb = T["passing_summary"].copy()
    qb["gsis"] = qb["player_id"].map(xmap)
    lg_db0 = sum(tw.loc[(t, w), "db0"] for (t, w) in tw.index if through.get(t) and w <= through[t])
    scr_factor = qb["dropbacks"].sum() / lg_db0                # PFF dropbacks per (attempt + sack)
    tw["db"] = tw["db0"] * scr_factor
    team_db_pg = {t: float(np.mean([tw.loc[(t, w), "db"] for w in sorted(set(team_weeks[t]))
                                    if through.get(t) and w <= through[t] and (t, w) in tw.index]))
                  for t in team_weeks if through.get(t)}
    pw = wk[["player_id", "week", "team"]].drop_duplicates()
    pw = pw[[through.get(t) is not None and w <= through[t] for t, w in zip(pw["team"], pw["week"])]]
    pw["db"] = [tw.loc[(t, w), "db"] if (t, w) in tw.index else np.nan for t, w in zip(pw["team"], pw["week"])]
    appear = pw.groupby("player_id")["db"].agg(["sum", "count"])

    def denom(r):
        g = r["player_game_count"]
        if r["gsis"] in appear.index and appear.loc[r["gsis"], "count"] > 0:
            s, c = appear.loc[r["gsis"], "sum"], appear.loc[r["gsis"], "count"]
            return s / c * g, "pbp_appearance"       # mean team dropbacks in games with a stat row x PFF games
        if r["team"] in team_db_pg:
            return team_db_pg[r["team"]] * g, "team_mean"
        return np.nan, "none"

    d = rec.apply(lambda r: pd.Series(denom(r), index=["db_denom", "db_src"]), axis=1)
    rec = pd.concat([rec, d], axis=1)

    # ---------------------------------------------------------------- 4. receiver rates and posteriors
    R = rec[rec["position"].isin(RECV_POS)].copy()
    g = R["player_game_count"].clip(lower=1)
    R["routes_pg"], R["tgt_pg"], R["rec_pg"], R["yds_pg"] = R["routes"] / g, R["targets"] / g, R["receptions"] / g, R["yards"] / g
    R["rp"] = (R["routes"] / R["db_denom"]).clip(upper=1.05)
    R["tprr_raw"] = R["targets"] / R["routes"].replace(0, np.nan)
    R["catch_raw"] = R["receptions"] / R["targets"].replace(0, np.nan)
    R["yac_per_rec"] = R["yards_after_catch"] / R["receptions"].replace(0, np.nan)
    R["yac_share"] = R["yards_after_catch"] / R["yards"].where(R["yards"] > 0)
    R["align_slot"] = R["slot_snaps"] / R["pass_plays"].replace(0, np.nan)
    R["align_wide"] = R["wide_snaps"] / R["pass_plays"].replace(0, np.nan)
    R["align_inline"] = R["inline_snaps"] / R["pass_plays"].replace(0, np.nan)
    R["blk_share"] = R["pass_blocks"] / R["pass_plays"].replace(0, np.nan)
    R["off_tgt_ratio"] = R["off_tgt"] / R["targets"].replace(0, np.nan)   # official / PFF targets

    shrink = {}
    for pos in RECV_POS:
        m = R["position"] == pos
        for key, xcol, ncol, nmin in (("tprr", "targets", "routes", 20), ("catch", "receptions", "targets", 5),
                                      ("contested", "contested_targets", "targets", 5)):
            pi, tau, k, npl = mom_k(R.loc[m, xcol], R.loc[m, ncol], nmin)
            if k is None or not math.isfinite(k):
                k_use = K_FALLBACK.get((key, pos), 100)
            else:
                k_use = k
            if pi is None:
                pi = float(R.loc[m, xcol].sum() / max(R.loc[m, ncol].sum(), 1))
            shrink[f"{key}|{pos}"] = {"pi": pi, "tau": tau, "k_mom": (None if k is None else (k if math.isfinite(k) else "inf")),
                                      "k_used": k_use, "k_cla050": K_FALLBACK.get((key, pos)), "players": npl}
            R.loc[m, f"{key}_post"] = post(R.loc[m, xcol], R.loc[m, ncol], pi, k_use)
            R.loc[m, f"w_{key}"] = R.loc[m, ncol] / (R.loc[m, ncol] + k_use)
        ypr_pi = R.loc[m, "yards"].sum() / max(R.loc[m, "receptions"].sum(), 1)
        adot_pi = (R.loc[m, "avg_depth_of_target"] * R.loc[m, "targets"]).sum() / max(R.loc[m, "targets"].sum(), 1)
        yprr_pi = R.loc[m, "yards"].sum() / max(R.loc[m, "routes"].sum(), 1)
        R.loc[m, "ypr_post"] = (R.loc[m, "yards"] + K_YPR_REC * ypr_pi) / (R.loc[m, "receptions"] + K_YPR_REC)
        R.loc[m, "adot_post"] = ((R.loc[m, "avg_depth_of_target"].fillna(adot_pi) * R.loc[m, "targets"] + K_ADOT_TGT * adot_pi)
                                 / (R.loc[m, "targets"] + K_ADOT_TGT))
        R.loc[m, "yprr_post"] = (R.loc[m, "yards"] + K_YPRR_ROUTES * yprr_pi) / (R.loc[m, "routes"] + K_YPRR_ROUTES)
        R.loc[m, "catch_rel"] = R.loc[m, "catch_raw"] - shrink[f"catch|{pos}"]["pi"]
        q = m & (R["routes"] >= 100)
        for col in ("adot_post", "tprr_post", "catch_rel", "yac_per_rec", "rp", "contested_post", "grades_pass_route"):
            R.loc[m, f"pct_{col}"] = pct_rank(R.loc[m, col], q[m] if col != "catch_rel" else (q & (R["targets"] >= 30))[m])
    R["exp_tgt_pg_pff"] = R["routes_pg"] * R["tprr_post"]                   # PFF-charted targets per game
    R["exp_rec_pg"] = R["exp_tgt_pg_pff"] * R["catch_post"]
    R["exp_yds_pg"] = R["exp_rec_pg"] * R["ypr_post"]

    # ---------------------------------------------------------------- 5. free-data latest-game role (snap counts)
    sn = pd.read_csv(guard(Path(a.snaps)), low_memory=False)
    sn = sn[(sn["season"] == a.season) & (sn["game_type"] == "REG") & (sn["offense_snaps"] > 0)].copy()
    sn["nk"] = sn["player"].map(nk)
    sn = sn[[through.get(t) is not None and w <= through[t] for t, w in zip(sn["team"], sn["week"])]]
    snl = {}
    for (k_, t_), grp in sn.sort_values("week").groupby(["nk", "team"]):
        v = grp["offense_pct"].to_numpy(dtype=float)
        snl[(k_, t_)] = (v[-1], float(np.mean(v[-4:-1])) if len(v) >= 3 else np.nan, float(np.mean(v)), int(grp["week"].iloc[-1]), len(v))
    R["nk"] = R["player"].map(nk)
    S = R.apply(lambda r: pd.Series(snl.get((r["nk"], r["team"]), (np.nan, np.nan, np.nan, np.nan, 0)),
                                    index=["sn_last", "sn_prev3", "sn_season", "sn_last_week", "sn_games"]), axis=1)
    R = pd.concat([R, S], axis=1)
    R["sn_trend"] = R["sn_last"] - R["sn_prev3"]
    R["played_last_team_game"] = R["sn_last_week"] == R["through_week"]

    # team quarterback state from the weekly file (who threw, through the team's through-week)
    qbw = wk[wk["attempts"] > 0][["player_id", "player_display_name", "team", "week", "attempts"]]
    qbw = qbw[[through.get(t) is not None and w <= through[t] for t, w in zip(qbw["team"], qbw["week"])]]
    qb_state = {}
    for t_, grp in qbw.groupby("team"):
        tot = grp.groupby("player_id")["attempts"].sum().sort_values(ascending=False)
        lastw = grp[grp["week"] == grp["week"].max()].sort_values("attempts", ascending=False)
        primary_last = lastw["player_id"].iloc[0]
        starts = (grp.sort_values("attempts", ascending=False).groupby("week")["player_id"].first() == primary_last).sum()
        qb_state[t_] = {"qbs_30att": int((tot >= 30).sum()), "season_primary": tot.index[0], "last_primary": primary_last,
                        "last_primary_name": lastw["player_display_name"].iloc[0],
                        "last_primary_games_as_primary": int(starts),
                        "last_primary_att_share": float(tot.get(primary_last, 0) / tot.sum())}
    R["qb_mix"] = R["team"].map(lambda t: qb_state.get(t, {}).get("qbs_30att", 0) >= 2)
    R["qb_last_primary"] = R["team"].map(lambda t: qb_state.get(t, {}).get("last_primary_name"))
    R["qb_last_primary_att_share"] = R["team"].map(lambda t: qb_state.get(t, {}).get("last_primary_att_share"))
    # proxy for CLA-066 new_pairing: the last game's primary passer threw under 30% of the team's season attempts
    R["qb_new_pairing_proxy"] = R["qb_last_primary_att_share"] < 0.30

    # ---------------------------------------------------------------- 6. flags
    wrte = R["position"].isin(("WR", "TE"))
    R["thin"] = (R["player_game_count"] < 4) | (R["routes"] < 100)
    R["reconciled"] = (R["stat_audit"] == "pass") & R["through_week"].notna()
    # floor safety (for *PROT YES floors on receptions / receiving yards)
    R["floor_role_ok"] = wrte & (R["rp"] >= 0.60) & ~R["thin"] & R["reconciled"]
    R["risk_hot_catch"] = (R["targets"] >= 30) & (R["pct_catch_rel"] >= 0.90)          # CLA-066 5.4
    R["risk_deep_role"] = (R["targets"] >= 20) & (R["pct_adot_post"] >= 0.80)          # CLA-066 5.4 (yard floors)
    R["risk_blocker"] = R["position"].isin(("TE", "HB")) & (R["blk_share"] >= 0.15)     # CLA-050 S4
    R["risk_new_pairing"] = R["qb_new_pairing_proxy"].fillna(False)                    # CLA-066 5.5
    R["risk_multi_team"] = R["multi_team"]
    R["risk_snap_down"] = R["sn_trend"] <= -0.15
    R["risk_absent_last"] = ~R["played_last_team_game"].fillna(False)
    risk_cols = ["risk_hot_catch", "risk_deep_role", "risk_blocker", "risk_new_pairing", "risk_multi_team",
                 "risk_snap_down", "risk_absent_last"]
    R["n_floor_risks"] = R[risk_cols].sum(axis=1)

    def tier(r):
        if not r["reconciled"] or r["thin"]:
            return "X"
        if not r["floor_role_ok"]:
            return "C"
        return "A" if r["n_floor_risks"] == 0 else ("B" if r["n_floor_risks"] == 1 else "C")
    R["floor_tier"] = R.apply(tier, axis=1)
    # breakout (right-tail) candidates
    min_routes = R["position"].map({"WR": 25, "TE": 20, "HB": 15})
    R["brk_deep_volume"] = (R["pct_adot_post"] >= 0.70) & (R["pct_tprr_post"] >= 0.60) & (R["routes_pg"] >= min_routes) & ~R["thin"]
    drop_med = R[R["targets"] >= 30].groupby("position")["drop_rate"].median()      # median among qualified players only
    R["brk_cold_catch"] = (R["targets"] >= 30) & (R["pct_catch_rel"] <= 0.10) & (R["drop_rate"] <= R["position"].map(drop_med))
    # role shift. One snapshot gives no PFF deltas, so the latest-game signal is the free snap share,
    # rescaled by the player's own PFF routes-per-snap ratio: rp_now_est = sn_last * (rp / sn_season).
    R["rs_snap_jump"] = np.where(R["sn_trend"] >= 0.15, "up", np.where(R["sn_trend"] <= -0.15, "down", "none"))
    R["rp_now_est"] = (R["sn_last"] * R["rp"] / R["sn_season"].where(R["sn_season"] > 0)).clip(upper=1.0)
    R["rs_role_gap"] = R["rp_now_est"] - R["rp"]          # estimated current route participation minus season value
    R["rs_role_gap_flag"] = np.where(R["rs_role_gap"] >= 0.15, "emerging", np.where(R["rs_role_gap"] <= -0.15, "fading", "none"))
    R["brk_role_up"] = (R["sn_trend"] >= 0.15) | (R["rs_role_gap"] >= 0.15)
    R["breakout_n"] = R[["brk_deep_volume", "brk_cold_catch", "brk_role_up"]].sum(axis=1)
    R["rs_delta_available"] = False                      # needs two reconciled snapshots (CLA-050 rule A4)

    keep = ["player", "player_id", "gsis", "xw_method", "position", "team_pff", "team", "multi_team", "player_game_count",
            "team_games", "through_week", "stat_audit", "db_src", "routes", "targets", "off_tgt", "off_tgt_ratio", "receptions", "yards",
            "routes_pg", "tgt_pg", "rec_pg", "yds_pg", "rp", "route_rate", "tprr_raw", "tprr_post", "w_tprr", "catch_raw", "catch_post",
            "w_catch", "catch_rel", "ypr_post", "avg_depth_of_target", "adot_post", "yprr", "yprr_post", "yac_per_rec", "yac_share",
            "contested_post", "drop_rate", "align_slot", "align_wide", "align_inline", "blk_share", "grades_pass_route",
            "pct_adot_post", "pct_tprr_post", "pct_catch_rel", "pct_rp", "exp_tgt_pg_pff", "exp_rec_pg", "exp_yds_pg",
            "sn_last", "sn_prev3", "sn_season", "sn_trend", "sn_games", "played_last_team_game", "qb_mix", "qb_last_primary",
            "qb_last_primary_att_share", "thin", "reconciled", "floor_role_ok"] + risk_cols + [
            "n_floor_risks", "floor_tier", "brk_deep_volume", "brk_cold_catch", "brk_role_up", "breakout_n",
            "rs_snap_jump", "rp_now_est", "rs_role_gap", "rs_role_gap_flag", "rs_delta_available"]
    R[keep].round(4).to_csv(out / "receiver_features.csv", index=False)

    # ---------------------------------------------------------------- 7. quarterbacks
    Q = qb[qb["position"] == "QB"].copy()
    Q["team_pff"] = Q["team_name"].replace(TEAM_MAP)
    Q["team"] = Q["gsis"].map(last_team).fillna(Q["team_pff"])
    for key, xcol, ncol, nmin in (("qb_press", "def_gen_pressures", "dropbacks", 30), ("qb_p2s", "sacks", "def_gen_pressures", 15),
                                  ("qb_scr", "scrambles", "dropbacks", 30), ("qb_twp", "turnover_worthy_plays", "passing_snaps", 30)):
        pi, tau, k, npl = mom_k(Q[xcol], Q[ncol], nmin)
        k_use = k if (k is not None and math.isfinite(k)) else K_FALLBACK[(key, "QB")]
        shrink[f"{key}|QB"] = {"pi": pi, "tau": tau, "k_mom": k if (k is None or math.isfinite(k)) else "inf", "k_used": k_use,
                               "k_cla050": K_FALLBACK[(key, "QB")], "players": npl}
        Q[f"{key}_post"] = post(Q[xcol], Q[ncol], pi, k_use)
    Q["adj_incompletion"] = 1 - Q["accuracy_percent"] / 100       # CLA-066 section 3: not ball-placement charting
    Q["aimed_identity_ok"] = (Q["attempts"] - Q["thrown_aways"] - Q["spikes"] - Q["bats"] - Q["hit_as_threw"]) == Q["aimed_passes"]
    Q["db_pg"] = Q["dropbacks"] / Q["player_game_count"].clip(lower=1)
    qq = Q["dropbacks"] >= 100
    for col in ("qb_press_post", "qb_p2s_post", "qb_scr_post", "qb_twp_post", "adj_incompletion", "avg_time_to_throw", "avg_depth_of_target"):
        Q[f"pct_{col}"] = pct_rank(Q[col], qq)
    Q["is_last_primary"] = [qb_state.get(t, {}).get("last_primary") == gid for t, gid in zip(Q["team"], Q["gsis"])]
    Q["risk_sack_prone"] = qq & (Q["pct_qb_p2s_post"] >= 0.80)       # pass-yard / completion floors (CLA-066 press lead)
    Q["risk_pressure_faced"] = qq & (Q["pct_qb_press_post"] >= 0.80)
    Q["brk_scrambler"] = qq & (Q["pct_qb_scr_post"] >= 0.80)         # QB rushing right tail; most stable QB trait (k=67)
    Q["thin"] = Q["dropbacks"] < 100
    qkeep = ["player", "player_id", "gsis", "team_pff", "team", "player_game_count", "dropbacks", "db_pg", "attempts", "qb_press_post",
             "qb_p2s_post", "qb_scr_post", "qb_twp_post", "adj_incompletion", "aimed_identity_ok", "avg_time_to_throw",
             "avg_depth_of_target", "btt_rate", "grades_pass", "pct_qb_press_post", "pct_qb_p2s_post", "pct_qb_scr_post",
             "is_last_primary", "risk_sack_prone", "risk_pressure_faced", "brk_scrambler", "thin"]
    Q[qkeep].round(4).to_csv(out / "qb_features.csv", index=False)

    # ---------------------------------------------------------------- 8. team units (vendor team label; see hazards)
    units = {}
    pr = T["pass_rush_summary"].copy()
    pr["team"] = pr["team_name"].replace(TEAM_MAP)
    pr = pr[pr["position"].isin(("ED", "DI")) | ((pr["position"] == "LB") & (pr["pass_rush_opp"] >= 50))]
    for pos in ("ED", "DI", "LB"):
        m = pr["position"] == pos
        pi, tau, k, npl = mom_k(pr.loc[m, "pass_rush_wins"], pr.loc[m, "pass_rush_opp"], 20)
        k_use = k if (k is not None and math.isfinite(k)) else K_FALLBACK[("prwr", pos)]
        shrink[f"prwr|{pos}"] = {"pi": pi, "tau": tau, "k_mom": k if (k is None or math.isfinite(k)) else "inf", "k_used": k_use,
                                 "k_cla050": K_FALLBACK[("prwr", pos)], "players": npl}
        pr.loc[m, "prwr_post"] = post(pr.loc[m, "pass_rush_wins"], pr.loc[m, "pass_rush_opp"], pi, k_use)
    pr["wt"] = pr["pass_rush_opp"] / pr["player_game_count"].clip(lower=1)
    ob = T["offense_blocking"].copy()
    ob["team"] = ob["team_name"].replace(TEAM_MAP)
    ol = ob[ob["position"].isin(("T", "G", "C"))].copy()
    for pos in ("T", "G", "C"):
        m = ol["position"] == pos
        pi, tau, k, npl = mom_k(ol.loc[m, "pressures_allowed"], ol.loc[m, "snap_counts_pass_block"], 30)
        k_use = k if (k is not None and math.isfinite(k)) else K_FALLBACK[("pr_allowed", pos)]
        shrink[f"pr_allowed|{pos}"] = {"pi": pi, "tau": tau, "k_mom": k if (k is None or math.isfinite(k)) else "inf", "k_used": k_use,
                                       "k_cla050": K_FALLBACK[("pr_allowed", pos)], "players": npl}
        ol.loc[m, "pra_post"] = post(ol.loc[m, "pressures_allowed"], ol.loc[m, "snap_counts_pass_block"], pi, k_use)
    cv = T["defense_coverage_summary"].copy()
    cv["team"] = cv["team_name"].replace(TEAM_MAP)
    cv = cv[cv["position"].isin(("CB", "S", "LB")) & (cv["snap_counts_coverage"] >= 30)]
    for t in sorted(team_weeks):
        u = {"team": t, "through_week": through.get(t), "team_games": games_through.get(t)}
        x = pr[pr["team"] == t]
        u["prwr_unit"] = float((x["prwr_post"] * x["wt"]).sum() / x["wt"].sum()) if x["wt"].sum() > 0 else np.nan
        x = ol[ol["team"] == t].sort_values("snap_counts_pass_block", ascending=False).head(5)
        u["pra_unit_sum5"] = float(x["pra_post"].sum()) if len(x) == 5 else np.nan
        u["ol_top5_pass_block_snap_share"] = float(x["snap_counts_pass_block"].sum() / (5 * x["snap_counts_pass_block"].max())) if len(x) else np.nan
        x = ol[ol["team"] == t].sort_values("snap_counts_run_block", ascending=False).head(5)
        w_ = x["snap_counts_run_block"].where(x["grades_run_block"].notna(), 0)
        u["runblk_unit_grade"] = float((x["grades_run_block"].fillna(0) * w_).sum() / w_.sum()) if w_.sum() > 0 else np.nan
        for grp_ in ("CB", "S", "LB"):
            x = cv[(cv["team"] == t) & (cv["position"] == grp_)]
            sc = x["snap_counts_coverage"].sum()
            u[f"cov_ypcs_{grp_}"] = float(x["yards"].sum() / sc) if sc > 0 else np.nan
            u[f"cov_tgt_per_snap_{grp_}"] = float(x["targets"].sum() / sc) if sc > 0 else np.nan
        qd = Q[Q["team_pff"] == t]["dropbacks"].sum()
        olmax = ob[ob["team"] == t]["snap_counts_pass_play"].max()
        u["denom_ratio_qb_over_ol"] = float(qd / olmax) if olmax else np.nan      # CLA-050 hazard H2 band check
        u["denom_band_ok"] = bool(0.88 <= u["denom_ratio_qb_over_ol"] <= 1.02)
        u["team_db_pg_nflverse"] = team_db_pg.get(t)
        u.update({f"qb_{k_}": v for k_, v in qb_state.get(t, {}).items() if k_ in ("qbs_30att", "last_primary_name", "last_primary_att_share")})
        units[t] = u
    U = pd.DataFrame(units.values())
    for col in ("prwr_unit", "pra_unit_sum5", "runblk_unit_grade", "cov_ypcs_CB", "cov_ypcs_S", "cov_ypcs_LB"):
        U[f"z_{col}"] = (U[col] - U[col].mean()) / U[col].std(ddof=0)
    U.round(4).to_csv(out / "team_units.csv", index=False)
    Uz = U.set_index("team")

    # ---------------------------------------------------------------- 9. shadow rows for upcoming games (A1, A3, A8)
    rows = []
    written = datetime.now(timezone.utc)      # a row is a forward record only if written before decision_ts
    for _, gme in gm[~gm["played"]].sort_values("kickoff_utc").iterrows():
        if int(gme["week"]) > 17:
            continue
        decision = gme["kickoff_utc"] - timedelta(minutes=60)
        age = (gme["kickoff_utc"] - captured).total_seconds() / 86400
        stale_w = 1.0 if age <= STALE_FULL_DAYS else (0.0 if age > STALE_ZERO_DAYS else math.exp(-(age - 1) / 8))
        for team, opp in ((gme["home_team"], gme["away_team"]), (gme["away_team"], gme["home_team"])):
            tw_ok = through.get(team) is not None and through.get(opp) is not None
            elig = bool(captured <= decision and tw_ok and through[team] < gme["week"] and through[opp] < gme["week"])
            missed = int(gme["week"]) - 1 - (through.get(team) or 0)
            reason = ("ok" if elig and missed == 0 else "ok_but_missing_latest_game" if elig else
                      "captured_after_decision" if captured > decision else "through_week_not_before_game")
            press_idx = (Uz.loc[opp, "z_prwr_unit"] + Uz.loc[team, "z_pra_unit_sum5"]) if opp in Uz.index and team in Uz.index else np.nan
            for _, r in R[(R["team"] == team) & ~R["thin"]].iterrows():
                tilt = np.nan
                if opp in Uz.index and pd.notna(r["align_wide"]):
                    cb, s_, lb = Uz.loc[opp, "z_cov_ypcs_CB"], Uz.loc[opp, "z_cov_ypcs_S"], Uz.loc[opp, "z_cov_ypcs_LB"]
                    tilt = r["align_wide"] * cb + r["align_slot"] * (cb + s_) / 2 + r["align_inline"] * (lb + s_) / 2
                action = "none"
                if r["floor_tier"] in ("C", "X") or not elig:
                    action = "would_veto_floor_switch_player"
                elif r["floor_tier"] == "B":
                    action = "would_require_deeper_rung_or_switch_player"
                rows.append({
                    "shadow": True, "league": "NFL", "season": a.season, "week": int(gme["week"]), "game_id": gme["game_id"],
                    "kickoff_utc": gme["kickoff_utc"].isoformat(), "decision_ts_utc": decision.isoformat(),
                    "snapshot_date": man["snapshot_date"], "captured_at_utc": man["captured_at_utc"],
                    "snapshot_age_days": round(age, 2), "stale_weight": round(stale_w, 3),
                    "written_at_utc": written.isoformat(timespec="seconds"), "written_before_decision": bool(written < decision),
                    "through_week_team": through.get(team), "through_week_opp": through.get(opp),
                    "asof_eligible": elig, "asof_reason": reason, "games_missing_from_snapshot": missed,
                    "team": team, "opp": opp, "gsis": r["gsis"], "pff_player_id": r["player_id"], "player": r["player"],
                    "position": r["position"], "xw_method": r["xw_method"], "stat_audit": r["stat_audit"],
                    "rp": r["rp"], "tprr_post": r["tprr_post"], "w_tprr": r["w_tprr"], "catch_post": r["catch_post"],
                    "adot_post": r["adot_post"], "yprr_post": r["yprr_post"], "blk_share": r["blk_share"],
                    "exp_tgt_pg_pff": r["exp_tgt_pg_pff"], "exp_rec_pg": r["exp_rec_pg"], "exp_yds_pg": r["exp_yds_pg"],
                    "sn_last": r["sn_last"], "sn_trend": r["sn_trend"], "rs_snap_jump": r["rs_snap_jump"], "rs_role_gap_flag": r["rs_role_gap_flag"],
                    "qb_last_primary": r["qb_last_primary"], "opp_cov_tilt_z": tilt, "press_idx_z": press_idx,
                    "floor_tier": r["floor_tier"], "floor_risks": [c for c in risk_cols if bool(r[c])],
                    "brk_flags": [c for c in ("brk_deep_volume", "brk_cold_catch", "brk_role_up") if bool(r[c])],
                    "shadow_action": action, "p_base": None, "p_shadow": None, "outcome": None,
                    "lineage_sha": hashlib.sha256("".join(sorted(x["sha256"] for x in man["files"])).encode()).hexdigest()[:16],
                })
    with open(out / "shadow_rows.jsonl", "w") as fh:
        for r in rows:
            fh.write(json.dumps({k: (None if isinstance(v, float) and not math.isfinite(v) else (round(v, 4) if isinstance(v, float) else v))
                                 for k, v in r.items()}, default=str) + "\n")

    # ---------------------------------------------------------------- 10. summary: coverage, concordance, flag counts
    # free-data usage universe: players with >= 3 official targets per game over their last 4 games (through the through-week)
    w2 = wk[[through.get(t) is not None and w <= through[t] for t, w in zip(wk["team"], wk["week"])]].sort_values("week")
    last4 = w2.groupby("player_id").tail(4).groupby("player_id").agg(tg=("targets", "mean"), car=("carries", "mean"), att=("attempts", "mean"),
                                                                    pos=("position", "last"), n=("week", "count"))
    uni_rec = last4[(last4["tg"] >= 3) & (last4["n"] >= 3) & last4["pos"].isin(("WR", "TE", "RB"))]
    uni_rb = last4[(last4["car"] >= 8) & (last4["n"] >= 3) & (last4["pos"] == "RB")]
    uni_qb = last4[(last4["att"] >= 15) & (last4["n"] >= 2) & (last4["pos"] == "QB")]
    have, have_q = set(R["gsis"].dropna()), set(Q["gsis"].dropna())
    stw = w2.groupby("player_id").agg(tgt=("targets", "sum"), rec=("receptions", "sum"), yds=("receiving_yards", "sum"),
                                      air=("receiving_air_yards", "sum"), yac=("receiving_yards_after_catch", "sum"))
    C = R.merge(stw, left_on="gsis", right_index=True, how="left")
    C = C[(C["routes"] >= 100) & (C["tgt"] >= 20)]
    conc = {"n": int(len(C)),
            "adot_pff_vs_nflverse_air_per_target": float(np.corrcoef(C["avg_depth_of_target"], C["air"] / C["tgt"])[0, 1]),
            "yac_per_rec_pff_vs_nflverse": float(np.corrcoef(C["yac_per_rec"], C["yac"] / C["rec"].replace(0, np.nan))[0, 1]),
            "catch_rate_pff_vs_official": float(np.corrcoef(C["catch_raw"], C["rec"] / C["tgt"])[0, 1]),
            "pff_targets_over_official_total": float(C["targets"].sum() / C["tgt"].sum())}
    for pos in RECV_POS:
        cc = C[(C["position"] == pos) & C["sn_season"].notna()]
        if len(cc) > 10:
            conc[f"rp_vs_season_snap_share_{pos}"] = {"n": int(len(cc)), "r": float(np.corrcoef(cc["rp"], cc["sn_season"])[0, 1]),
                                                      "mean_abs_gap": float((cc["rp"] - cc["sn_season"]).abs().mean())}
            conc[f"route_rate_blk_{pos}"] = {"mean_blk_share": float(cc["blk_share"].mean()), "share_blk_ge_15pct": float((cc["blk_share"] >= 0.15).mean())}
    S_ = pd.DataFrame(rows)
    summ = {
        "scr_factor_pff_dropbacks_per_att_plus_sack": float(scr_factor),
        "receiver_rows": int(len(R)), "receiver_rows_by_pos": R["position"].value_counts().to_dict(),
        "mapped_gsis": int(R["gsis"].notna().sum()), "xw_method": R["xw_method"].value_counts().to_dict(),
        "stat_audit": R["stat_audit"].value_counts().to_dict(), "db_src": R["db_src"].value_counts().to_dict(),
        "multi_team_rows": int(R["multi_team"].sum()), "thin_rows": int(R["thin"].sum()),
        "snap_join_matched": int(R["sn_games"].gt(0).sum()), "snap_join_matched_non_thin": int((R["sn_games"].gt(0) & ~R["thin"]).sum()),
        "non_thin_rows": int((~R["thin"]).sum()),
        "rp_null": int(R["rp"].isna().sum()), "rp_gt_1": int((R["rp"] > 1.0).sum()),
        "coverage_free_universe": {
            "receivers_ge3_targets_last4": {"n": int(len(uni_rec)), "with_pff_row": int(sum(i in have for i in uni_rec.index)),
                                             "with_non_thin_pff_row": int(sum(i in set(R[~R["thin"]]["gsis"]) for i in uni_rec.index))},
            "rb_ge8_carries_last4": {"n": int(len(uni_rb)), "with_pff_receiving_row": int(sum(i in have for i in uni_rb.index)),
                                      "with_pff_rushing_row": 0},
            "qb_ge15_att_last4": {"n": int(len(uni_qb)), "with_pff_row": int(sum(i in have_q for i in uni_qb.index))}},
        "concordance_with_nflverse": conc,
        "floor_tier_counts_wr_te": R[wrte]["floor_tier"].value_counts().to_dict(),
        "floor_role_ok": int(R["floor_role_ok"].sum()),
        "risk_flag_counts_among_role_ok": {c: int(R[R["floor_role_ok"]][c].sum()) for c in risk_cols},
        "breakout_flag_counts": {c: int(R[c].sum()) for c in ("brk_deep_volume", "brk_cold_catch", "brk_role_up")},
        "role_shift_counts": {"snap_jump": R["rs_snap_jump"].value_counts().to_dict(), "role_gap": R["rs_role_gap_flag"].value_counts().to_dict()},
        "qb": {"rows": int(len(Q)), "qualified_100_dropbacks": int(qq.sum()), "risk_sack_prone": int(Q["risk_sack_prone"].sum()),
               "brk_scrambler": int(Q["brk_scrambler"].sum()), "aimed_identity_ok": int(Q["aimed_identity_ok"].sum()),
               "teams_with_2plus_qbs_30att": int(sum(1 for v in qb_state.values() if v["qbs_30att"] >= 2)),
               "teams_new_pairing_proxy": sorted(t for t, v in qb_state.items() if v["last_primary_att_share"] < 0.30)},
        "team_units": {"denom_band_fail": sorted(U[~U["denom_band_ok"]]["team"]), "pra_unit_null": int(U["pra_unit_sum5"].isna().sum())},
        "shadow_rows": {"n": int(len(S_)), "by_week_eligible": S_.groupby(["week", "asof_eligible"]).size().reset_index(name="n").to_dict("records"),
                        "by_reason": S_["asof_reason"].value_counts().to_dict(),
                        "games": int(S_["game_id"].nunique()), "action": S_["shadow_action"].value_counts().to_dict()},
        "shrink": shrink,
    }
    (out / "summary.json").write_text(json.dumps(summ, indent=1, default=str))
    print(json.dumps({k: summ[k] for k in ("receiver_rows", "stat_audit", "db_src", "coverage_free_universe", "floor_tier_counts_wr_te",
                                           "breakout_flag_counts", "role_shift_counts")}, indent=1, default=str))


if __name__ == "__main__":
    main()
