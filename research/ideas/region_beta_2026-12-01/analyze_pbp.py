#!/usr/bin/env python3
"""Region-beta / margin-bucket descriptives from nflverse PBP (CC BY 4.0).

Seasons 2021-2025 = historical sample for rates in NOTE.md.
Season 2026 weeks 1-12 (game_date 2026-09-09..2026-11-29) = current-season
check only; not used to fit a decision rule.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIG = Path("/workspace/master-betting/research/ideas/data_dig/clean")
LOCAL = Path("/workspace/master-betting/research/ideas/region_beta_2026-12-01/data")
OUT = Path("/workspace/master-betting/research/ideas/region_beta_2026-12-01")

COLS = [
    "game_id", "season", "season_type", "week", "game_date",
    "home_team", "away_team", "home_score", "away_score",
    "posteam", "defteam", "qtr", "down", "ydstogo", "yardline_100",
    "game_seconds_remaining", "play_type", "desc",
    "posteam_score", "defteam_score", "score_differential",
    "score_differential_post", "posteam_score_post", "defteam_score_post",
    "touchdown", "extra_point_attempt", "two_point_attempt",
    "field_goal_attempt", "punt_attempt", "extra_point_result",
    "two_point_conv_result", "field_goal_result",
    "wp", "vegas_wp", "fixed_drive", "fixed_drive_result",
    "pass_attempt", "rush_attempt", "qb_kneel", "qb_spike",
    "play_type_nfl", "spread_line",
]

LATE_SEC = 480  # 8:00 remaining (Q4/OT filter applied separately)
FG_RANGE_YL = 35  # yardline_100 <= 35 ~ 52-yard FG or closer


def load_year(path: Path) -> pd.DataFrame:
    df = pd.read_parquet(path)
    use = [c for c in COLS if c in df.columns]
    df = df[use].copy()
    # regular season + playoffs (keep both; tag)
    return df


def load_all() -> pd.DataFrame:
    frames = []
    for y in range(2021, 2025):
        frames.append(load_year(LOCAL / f"play_by_play_{y}.parquet"))
    frames.append(load_year(DATA_DIG / "nfl_play_by_play_2025.parquet"))
    frames.append(load_year(DATA_DIG / "nfl_play_by_play_2026.parquet"))
    df = pd.concat(frames, ignore_index=True)
    for c in [
        "down", "ydstogo", "yardline_100", "game_seconds_remaining", "qtr",
        "score_differential", "score_differential_post", "wp", "vegas_wp",
        "touchdown", "extra_point_attempt", "two_point_attempt",
        "field_goal_attempt", "punt_attempt", "qb_kneel", "qb_spike",
        "home_score", "away_score", "week",
    ]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def lead_bucket(diff_for_leader: float) -> str | None:
    """Bucket a positive lead (points the leading team is ahead)."""
    if pd.isna(diff_for_leader):
        return None
    d = int(diff_for_leader)
    if 1 <= d <= 3:
        return "1-3"
    if 4 <= d <= 6:
        return "4-6"
    if 7 <= d <= 8:
        return "7-8"
    return None


def deficit_bucket_rb(deficit: float) -> str | None:
    """Region-beta trailing buckets (positive deficit)."""
    if pd.isna(deficit):
        return None
    d = int(deficit)
    if 1 <= d <= 3:
        return "1-3 (FG can tie)"
    if 4 <= d <= 8:
        return "4-8 (1 score, FG does not tie)"
    if 9 <= d <= 16:
        return "9-16 (2 scores)"
    if 17 <= d <= 24:
        return "17-24 (3 scores)"
    return None


def is_late(row, sec=LATE_SEC) -> bool:
    q = row.get("qtr")
    t = row.get("game_seconds_remaining")
    if pd.isna(q) or pd.isna(t):
        return False
    return (int(q) >= 4) and (t <= sec)


def fourth_decision(row) -> str | None:
    """Classify a 4th-down play as go / fg / punt / other. Exclude no_play, kneel."""
    pt = row.get("play_type")
    if pt in (None, "no_play", "qb_kneel", "qb_spike") or (isinstance(pt, float) and pd.isna(pt)):
        return None
    if pt in ("punt",) or row.get("punt_attempt") == 1:
        return "punt"
    if pt in ("field_goal",) or row.get("field_goal_attempt") == 1:
        return "fg"
    if pt in ("pass", "run") or row.get("pass_attempt") == 1 or row.get("rush_attempt") == 1:
        return "go"
    return "other"


def rate_ci(k, n):
    if n == 0:
        return {"k": 0, "n": 0, "rate": None}
    p = k / n
    se = (p * (1 - p) / n) ** 0.5
    return {"k": int(k), "n": int(n), "rate": round(p, 4), "se": round(se, 4),
            "ci95": [round(max(0, p - 1.96 * se), 4), round(min(1, p + 1.96 * se), 4)]}


def mean_ci(x):
    x = pd.Series(x).dropna()
    n = int(len(x))
    if n == 0:
        return {"n": 0, "mean": None}
    m = float(x.mean())
    se = float(x.std(ddof=1) / n ** 0.5) if n > 1 else None
    out = {"n": n, "mean": round(m, 4)}
    if se is not None:
        out["se"] = round(se, 4)
        out["ci95"] = [round(m - 1.96 * se, 4), round(m + 1.96 * se, 4)]
    return out


def analyze(df: pd.DataFrame, label: str) -> dict:
    out: dict = {"sample": label, "n_plays": int(len(df)),
                 "n_games": int(df["game_id"].nunique())}

    # Final margins (one row per game)
    games = df.drop_duplicates("game_id").copy()
    games["margin"] = (games["home_score"] - games["away_score"]).abs()
    games["winner"] = np.where(games["home_score"] > games["away_score"], "home",
                        np.where(games["away_score"] > games["home_score"], "away", "tie"))
    vc = games["margin"].value_counts().sort_index()
    n_g = len(games)
    out["final_margin"] = {
        "n_games": n_g,
        "ties": int((games["margin"] == 0).sum()),
        "key": {str(k): {"n": int(vc.get(k, 0)), "share": round(vc.get(k, 0) / n_g, 4)}
                for k in [1, 2, 3, 4, 5, 6, 7, 8, 10, 14]},
        "histogram_1_to_14": {str(k): int(vc.get(k, 0)) for k in range(0, 15)},
    }

    late = df[df.apply(lambda r: is_late(r, LATE_SEC), axis=1)].copy()
    late["leader_lead"] = late["score_differential"].abs()  # if not tied
    late["tied"] = late["score_differential"] == 0
    late["trailing"] = late["score_differential"] < 0
    late["leading"] = late["score_differential"] > 0
    late["lead_bucket"] = late["leader_lead"].map(lead_bucket)
    late["def_bucket"] = late["score_differential"].map(lambda d: deficit_bucket_rb(-d) if pd.notna(d) and d < 0 else None)

    # --- 4th down go rates by trailing-team deficit (lead buckets 1-3/4-6/7-8) ---
    fourth = late[late["down"] == 4].copy()
    fourth["decision"] = fourth.apply(fourth_decision, axis=1)
    fourth = fourth[fourth["decision"].isin(["go", "fg", "punt"])]

    def fourth_table(sub, bucket_col, buckets):
        rows = {}
        for b in buckets:
            s = sub[sub[bucket_col] == b]
            n = len(s)
            go = int((s["decision"] == "go").sum())
            fg = int((s["decision"] == "fg").sum())
            punt = int((s["decision"] == "punt").sum())
            # FG-range 4th downs: FG vs go (exclude punts, rare)
            fr = s[s["yardline_100"] <= FG_RANGE_YL]
            fr_n = len(fr)
            fr_fg = int((fr["decision"] == "fg").sum())
            fr_go = int((fr["decision"] == "go").sum())
            rows[b] = {
                "all_4th": {
                    "n": n, "go": rate_ci(go, n), "fg": rate_ci(fg, n), "punt": rate_ci(punt, n)
                },
                "fg_range_yl_le_35": {
                    "n": fr_n,
                    "go": rate_ci(fr_go, fr_n),
                    "fg": rate_ci(fr_fg, fr_n),
                    "fg_share_of_kick_or_go": rate_ci(fr_fg, fr_fg + fr_go) if (fr_fg + fr_go) else rate_ci(0, 0),
                },
            }
        return rows

    # Opponent (trailing team) 4th downs, by the lead they face
    trail_4th = fourth[fourth["trailing"]]
    trail_4th = trail_4th.copy()
    trail_4th["lead_faced"] = trail_4th["score_differential"].abs().map(lead_bucket)
    out["late_8min_trailing_4th_by_lead_faced"] = fourth_table(
        trail_4th, "lead_faced", ["1-3", "4-6", "7-8"]
    )

    # Region-beta trailing buckets on 4th down
    out["late_8min_trailing_4th_by_deficit_rb"] = fourth_table(
        fourth[fourth["trailing"]], "def_bucket",
        ["1-3 (FG can tie)", "4-8 (1 score, FG does not tie)", "9-16 (2 scores)", "17-24 (3 scores)"]
    )

    # Leading team 4th downs (do they kick to extend vs go / punt to protect)
    lead_4th = fourth[fourth["leading"]].copy()
    lead_4th["own_lead"] = lead_4th["score_differential"].map(lead_bucket)
    out["late_8min_leading_4th_by_own_lead"] = fourth_table(
        lead_4th, "own_lead", ["1-3", "4-6", "7-8"]
    )

    # --- WP at late 4th downs / all late plays for trailing team ---
    def wp_by(sub, bucket_col, buckets, wp_col="vegas_wp"):
        rows = {}
        for b in buckets:
            s = sub[sub[bucket_col] == b]
            # vegas_wp is typically P(home win); convert to posteam WP when possible
            # Use 'wp' which is posteam win probability in nflfastR
            rows[b] = {
                "posteam_wp": mean_ci(s["wp"]),
                "n_plays": int(len(s)),
                "n_games": int(s["game_id"].nunique()),
            }
        return rows

    trail_plays = late[late["trailing"]].copy()
    trail_plays["lead_faced"] = trail_plays["score_differential"].abs().map(lead_bucket)
    out["late_8min_trailing_wp_by_lead_faced"] = wp_by(
        trail_plays, "lead_faced", ["1-3", "4-6", "7-8"]
    )
    out["late_8min_trailing_wp_by_deficit_rb"] = wp_by(
        trail_plays, "def_bucket",
        ["1-3 (FG can tie)", "4-8 (1 score, FG does not tie)", "9-16 (2 scores)", "17-24 (3 scores)"]
    )

    # Actual win rate for the trailing team when they have the ball late in each bucket
    # (game-level: unique game_id x bucket — first late snap in bucket)
    def trailing_win_rate(sub, bucket_col, buckets):
        rows = {}
        for b in buckets:
            s = sub[sub[bucket_col] == b]
            first = s.sort_values("game_seconds_remaining", ascending=False).drop_duplicates("game_id")
            wins = 0
            n = 0
            for _, r in first.iterrows():
                # trailing posteam wins if they end with higher score
                # home/away scores are final scores in nflverse PBP
                if pd.isna(r["posteam"]) or pd.isna(r["home_team"]):
                    continue
                n += 1
                if r["posteam"] == r["home_team"]:
                    won = r["home_score"] > r["away_score"]
                else:
                    won = r["away_score"] > r["home_score"]
                wins += int(won)
            rows[b] = {"actual_win_rate": rate_ci(wins, n), "note": "first late (Q4/OT, <=8:00) snap by trailing team in bucket"}
        return rows

    out["late_8min_trailing_actual_win_by_lead_faced"] = trailing_win_rate(
        trail_plays, "lead_faced", ["1-3", "4-6", "7-8"]
    )
    out["late_8min_trailing_actual_win_by_deficit_rb"] = trailing_win_rate(
        trail_plays, "def_bucket",
        ["1-3 (FG can tie)", "4-8 (1 score, FG does not tie)", "9-16 (2 scores)", "17-24 (3 scores)"]
    )

    # --- Pass rate (early downs) and clock use ---
    early = late[late["down"].isin([1, 2]) & late["play_type"].isin(["pass", "run"])].copy()
    early["is_pass"] = early["play_type"] == "pass"

    def pass_table(sub, bucket_col, buckets):
        rows = {}
        for b in buckets:
            s = sub[sub[bucket_col] == b]
            rows[b] = rate_ci(int(s["is_pass"].sum()), int(len(s)))
        return rows

    e_trail = early[early["trailing"]].copy()
    e_trail["lead_faced"] = e_trail["score_differential"].abs().map(lead_bucket)
    out["late_8min_trailing_earlydown_pass_by_lead_faced"] = pass_table(
        e_trail, "lead_faced", ["1-3", "4-6", "7-8"]
    )
    out["late_8min_trailing_earlydown_pass_by_deficit_rb"] = pass_table(
        early[early["trailing"]], "def_bucket",
        ["1-3 (FG can tie)", "4-8 (1 score, FG does not tie)", "9-16 (2 scores)", "17-24 (3 scores)"]
    )

    # --- 2-pt vs XP after TDs late, by post-TD margin if they kick XP (diff+1) or current post-TD diff ---
    # After a TD, score_differential_post is typically +6 for the scoring team (or the TD play's post).
    # PAT / 2pt is a subsequent play. Join: two_point_attempt or extra_point_attempt plays late.
    pats = late[(late["extra_point_attempt"] == 1) | (late["two_point_attempt"] == 1)].copy()
    # score_differential on the PAT play is after the TD, before the try
    pats["pre_try_lead"] = pats["score_differential"]  # from posteam (the team that just scored)
    pats["is_2pt"] = pats["two_point_attempt"] == 1
    # buckets of pre-try lead (positive = just took the lead / extended)
    def pat_bucket(d):
        if pd.isna(d):
            return None
        d = int(d)
        # after TD, common pre-try leads: +1 (were down 5), +2 (down 4), +3 (tied? wait tied +6 = +6),
        # +4 (were down 2), +5 (down 1), +6 (tied), +7 (were up 1), +8 (up 2), -1 (were down 7), etc.
        return str(d)

    pats["pre_try"] = pats["pre_try_lead"].map(lambda d: None if pd.isna(d) else str(int(d)))
    interesting = ["-1", "1", "2", "3", "4", "5", "6", "7", "8", "-2", "-3", "-4", "-5", "-6", "-7", "-8"]
    pat_rows = {}
    for b in interesting:
        s = pats[pats["pre_try"] == b]
        pat_rows[b] = rate_ci(int(s["is_2pt"].sum()), int(len(s)))
    out["late_8min_2pt_rate_by_pre_try_score_diff"] = pat_rows
    out["late_8min_2pt_rate_overall"] = rate_ci(int(pats["is_2pt"].sum()), int(len(pats)))

    # Declined / missing PAT after a TD: TD plays with no following XP or 2pt in the next 2 plays of the same game
    # Simpler: count TDs (offensive) late vs number of PAT/2pt plays late.
    tds = late[(late["touchdown"] == 1) & (late["play_type"].isin(["pass", "run"]))].copy()
    out["late_8min_offensive_tds"] = int(len(tds))
    out["late_8min_pat_or_2pt_plays"] = int(len(pats))

    # Search descriptions for declined / no try
    desc = df["desc"].fillna("")
    declined_pat = df[desc.str.contains(
        r"extra point is.+declin|declines (the )?extra point|no try|TWO-POINT CONVERSION ATTEMPT.+declin|extra point aborted",
        case=False, regex=True
    )]
    out["desc_hits_declined_or_no_try"] = {
        "n": int(len(declined_pat)),
        "examples": [
            {
                "game_id": r.game_id, "season": int(r.season) if pd.notna(r.season) else None,
                "desc": (r.desc or "")[:240],
                "score_differential": None if pd.isna(r.score_differential) else float(r.score_differential),
                "qtr": None if pd.isna(r.qtr) else int(r.qtr),
                "clock": None if pd.isna(r.game_seconds_remaining) else int(r.game_seconds_remaining),
            }
            for _, r in declined_pat.head(15).iterrows()
        ],
    }

    # Drive results late for trailing teams: FG vs TD
    if "fixed_drive_result" in late.columns:
        drives = late[late["trailing"]].sort_values("game_seconds_remaining", ascending=False).drop_duplicates(["game_id", "fixed_drive"])
        # result of the drive (may complete after the late window — that's ok, it's the drive they were on)
        def drive_td_fg(sub, bucket_col, buckets):
            rows = {}
            for b in buckets:
                s = sub[sub[bucket_col] == b]
                res = s["fixed_drive_result"].fillna("")
                td = int(res.str.contains("Touchdown", case=False).sum())
                fg = int(res.str.contains("Field Goal", case=False).sum())
                n = int(len(s))
                rows[b] = {
                    "n_drives": n,
                    "td": rate_ci(td, n),
                    "fg": rate_ci(fg, n),
                    "td_share_of_td_or_fg": rate_ci(td, td + fg) if (td + fg) else rate_ci(0, 0),
                }
            return rows

        d = drives.copy()
        d["lead_faced"] = d["score_differential"].abs().map(lead_bucket)
        out["late_8min_trailing_drive_td_vs_fg_by_lead_faced"] = drive_td_fg(
            d, "lead_faced", ["1-3", "4-6", "7-8"]
        )
        out["late_8min_trailing_drive_td_vs_fg_by_deficit_rb"] = drive_td_fg(
            d, "def_bucket",
            ["1-3 (FG can tie)", "4-8 (1 score, FG does not tie)", "9-16 (2 scores)", "17-24 (3 scores)"]
        )

    # Sensitivity: last 5:00 and last 2:00 trailing 4th go rates
    for sec, name in [(300, "late_5min"), (120, "late_2min")]:
        late_s = df[df.apply(lambda r: is_late(r, sec), axis=1)].copy()
        fourth_s = late_s[(late_s["down"] == 4) & (late_s["score_differential"] < 0)].copy()
        fourth_s["decision"] = fourth_s.apply(fourth_decision, axis=1)
        fourth_s = fourth_s[fourth_s["decision"].isin(["go", "fg", "punt"])]
        fourth_s["lead_faced"] = fourth_s["score_differential"].abs().map(lead_bucket)
        rows = {}
        for b in ["1-3", "4-6", "7-8"]:
            s = fourth_s[fourth_s["lead_faced"] == b]
            rows[b] = {"n": int(len(s)), "go": rate_ci(int((s["decision"] == "go").sum()), int(len(s)))}
        out[f"{name}_trailing_4th_go_by_lead_faced"] = rows

    return out


def cited_games(df2026: pd.DataFrame) -> dict:
    """Verify Lions-Bears and Packers-Lions 2026 examples. Do not assume."""
    games = df2026.drop_duplicates("game_id")
    wanted = []
    for a, b in [("DET", "CHI"), ("GB", "DET")]:
        m = games[(games.home_team.isin([a, b])) & (games.away_team.isin([a, b]))]
        wanted.extend(m["game_id"].tolist())
    recs = []
    for gid in wanted:
        g = df2026[df2026.game_id == gid].copy()
        r0 = g.iloc[0]
        rec = {
            "game_id": gid,
            "date": str(r0.game_date),
            "week": int(r0.week) if pd.notna(r0.week) else None,
            "score": f"{r0.away_team} {int(r0.away_score)} @ {r0.home_team} {int(r0.home_score)}",
            "final_margin": int(abs(r0.home_score - r0.away_score)),
        }
        # PAT / 2pt / FG / TDs in Q4
        q4 = g[g.qtr >= 4]
        events = []
        mask = (
            (g.touchdown == 1)
            | (g.extra_point_attempt == 1)
            | (g.two_point_attempt == 1)
            | (g.field_goal_attempt == 1)
            | ((g.down == 4) & (g.game_seconds_remaining <= 480) & (g.qtr >= 4))
        )
        for _, r in g[mask].iterrows():
            if r.qtr < 4 and not (r.extra_point_attempt == 1 or r.two_point_attempt == 1 or r.touchdown == 1 or r.field_goal_attempt == 1):
                continue
            events.append({
                "qtr": int(r.qtr) if pd.notna(r.qtr) else None,
                "clock": int(r.game_seconds_remaining) if pd.notna(r.game_seconds_remaining) else None,
                "posteam": r.posteam,
                "play_type": r.play_type,
                "down": None if pd.isna(r.down) else int(r.down),
                "ydstogo": None if pd.isna(r.ydstogo) else float(r.ydstogo),
                "yardline_100": None if pd.isna(r.yardline_100) else float(r.yardline_100),
                "diff": None if pd.isna(r.score_differential) else int(r.score_differential),
                "diff_post": None if pd.isna(r.score_differential_post) else int(r.score_differential_post),
                "xp": int(r.extra_point_attempt or 0),
                "two": int(r.two_point_attempt or 0),
                "fg": int(r.field_goal_attempt or 0),
                "td": int(r.touchdown or 0),
                "xp_result": r.extra_point_result if pd.notna(r.extra_point_result) else None,
                "two_result": r.two_point_conv_result if pd.notna(r.two_point_conv_result) else None,
                "fg_result": r.field_goal_result if pd.notna(r.field_goal_result) else None,
                "desc": (r.desc or "")[:240],
            })
        rec["scoring_and_late_4th"] = events
        # flags
        rec["declined_xp"] = bool(g["desc"].fillna("").str.contains("declin.*extra point|extra point.*declin|no try", case=False, regex=True).any())
        rec["any_2pt"] = bool((g["two_point_attempt"] == 1).any())
        recs.append(rec)
    return {"games_found": recs, "n_found": len(recs)}


def main():
    df = load_all()
    # Regular season primary; also report with playoffs in 2021-2025
    hist = df[(df.season >= 2021) & (df.season <= 2025)]
    hist_reg = hist[hist.season_type == "REG"] if "season_type" in hist.columns else hist
    cur = df[df.season == 2026]
    cur_reg = cur[cur.season_type == "REG"] if "season_type" in cur.columns else cur

    results = {
        "source": "nflverse play-by-play (CC BY 4.0), files play_by_play_2021-2024 (downloaded 2026-12-01) and data_dig clean 2025-2026",
        "definitions": {
            "late": "qtr >= 4 and game_seconds_remaining <= 480 (8:00). Sensitivity at 300 and 120 also reported for 4th-down go rates.",
            "lead_buckets": "1-3, 4-6, 7-8: absolute score_differential when the trailing team has the ball (the lead they face).",
            "4th_down_go": "play_type pass or run (or pass/rush attempt flags). FG = field_goal / field_goal_attempt. Punt similar. Excludes no_play, kneel, spike.",
            "fg_range": "yardline_100 <= 35 (approx. 52-yard try or closer).",
            "wp": "nflfastR posteam wp (not vegas_wp) unless noted.",
            "holdout": "2026 is not used to fit a rule. 2026-11-29 games are in the 2026 file and are descriptives only.",
        },
        "hist_2021_2025_REG": analyze(hist_reg, "2021-2025 REG"),
        "hist_2021_2025_all": analyze(hist, "2021-2025 REG+POST"),
        "cur_2026_REG": analyze(cur_reg, "2026 REG weeks 1-12 through 2026-11-29"),
        "cited_2026_DET_CHI_GB": cited_games(cur),
    }
    # season counts
    results["season_counts"] = (
        df.drop_duplicates("game_id").groupby(["season", "season_type"]).size().unstack(fill_value=0).to_dict()
        if "season_type" in df.columns else {}
    )
    outp = OUT / "pbp_results.json"
    outp.write_text(json.dumps(results, indent=2, default=str))
    print("wrote", outp, "bytes", outp.stat().st_size)
    # compact print of key tables
    for key in ["hist_2021_2025_REG", "cur_2026_REG"]:
        r = results[key]
        print("\n====", key, "games", r["n_games"], "plays", r["n_plays"], "====")
        print("final margin key shares", r["final_margin"]["key"])
        print("trailing 4th by lead", json.dumps(r["late_8min_trailing_4th_by_lead_faced"], indent=2))
        print("trailing win", json.dumps(r["late_8min_trailing_actual_win_by_lead_faced"], indent=2))
        print("trailing wp", json.dumps(r["late_8min_trailing_wp_by_lead_faced"], indent=2))
        print("drive td/fg", json.dumps(r["late_8min_trailing_drive_td_vs_fg_by_lead_faced"], indent=2))
        print("rb 4th", json.dumps(r["late_8min_trailing_4th_by_deficit_rb"], indent=2))
        print("2pt overall", r["late_8min_2pt_rate_overall"])
        print("2pt by pre-try", json.dumps(r["late_8min_2pt_rate_by_pre_try_score_diff"], indent=2))
        print("pass", json.dumps(r["late_8min_trailing_earlydown_pass_by_lead_faced"], indent=2))
        print("leading 4th", json.dumps(r["late_8min_leading_4th_by_own_lead"], indent=2))
        print("5min", json.dumps(r["late_5min_trailing_4th_go_by_lead_faced"], indent=2))
        print("2min", json.dumps(r["late_2min_trailing_4th_go_by_lead_faced"], indent=2))
        print("declined n", r["desc_hits_declined_or_no_try"]["n"])
    print("\nCITED", json.dumps(results["cited_2026_DET_CHI_GB"], indent=2)[:4000])


if __name__ == "__main__":
    main()
