#!/usr/bin/env python3
"""FBQ-AC1228-4 Stage 1: multi-season NHL PBP goalie-pull extraction + causal per-coach priors.

Reads ONLY exported research files inside AGENT37_INPUT_DIR. No DBs, no network, no writes outside
AGENT37_OUTPUT_DIR. All priors use strictly prior ET game dates (causal expanding walk-forward).
"""
from __future__ import annotations

import glob
import gzip
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

INP = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
OUT.mkdir(parents=True, exist_ok=True)
if (INP / "inputs").is_dir():
    INP = INP / "inputs"


def parse_clock(t):
    try:
        s = str(t)
        if ":" in s:
            m, sec = s.split(":")
            return int(m) * 60 + int(float(sec))
        return int(float(s))
    except Exception:
        return None


def et_date(ts):
    try:
        return pd.to_datetime(ts, utc=True).tz_convert("America/New_York").date().isoformat()
    except Exception:
        return None


coach_doc = json.load(open(INP / "coach_timeline.json"))
COACH = {}
for e in coach_doc["entries"]:
    COACH.setdefault(e["team"], []).append((e["start"], e["end"], e["coach"]))


def coach_for(team, date):
    for s, e, c in COACH.get(team, []):
        if s <= date <= e:
            return c
    return None


# ---------------------------------------------------------------------------
# 1. Parse multi-season PBP cache
# ---------------------------------------------------------------------------
recs = []
files = sorted(glob.glob(str(INP / "pbp/*.json.gz")))
print("PBP files:", len(files), flush=True)
for f in files:
    d = json.load(gzip.open(f, "rt"))
    gid = str(d["id"])
    season = int(d["season"])
    start_utc = d.get("startTimeUTC")
    date = et_date(start_utc) or str(d.get("gameDate") or "")[:10]
    home = d["homeTeam"]["abbrev"]
    away = d["awayTeam"]["abbrev"]
    plays = sorted(d.get("plays") or [], key=lambda p: int(p.get("sortOrder") or 0))

    hs = 0
    as_ = 0
    pulled = {home: False, away: False}
    first_pull = {home: None, away: None}
    first_pull_margin = {home: None, away: None}
    pull_events = {home: 0, away: 0}
    pull_down2 = {home: False, away: False}
    pull_down2_rem = {home: None, away: None}
    last_pull_rem = {home: None, away: None}
    en_for = {home: 0, away: 0}
    en_against = {home: 0, away: 0}
    trail_p3 = {home: False, away: False}
    trail2_p3 = {home: False, away: False}
    close_t3 = False
    was_p3 = False

    for p in plays:
        per = int(p.get("period") or 0)
        typ = str(p.get("type") or "")
        tsec = parse_clock(p.get("time"))
        sc = str(p.get("situationCode") or "")
        pre_h, pre_a = hs, as_
        if typ == "goal" and p.get("homeScore") is not None and p.get("awayScore") is not None:
            post_h, post_a = int(p["homeScore"]), int(p["awayScore"])
            if post_h + post_a >= pre_h + pre_a:
                hs, as_ = post_h, post_a

        if len(sc) == 4 and tsec is not None and per == 3 and tsec < 1200:
            rem = 1200.0 - tsec
            away_g = sc[0] == "0"
            home_g = sc[3] == "0"
            diff = pre_h - pre_a  # >0 home leads
            was_p3 = True
            if rem >= 600:  # last 10 minutes of regulation
                if diff < 0:
                    trail_p3[away] = True
                    if diff <= -2:
                        trail2_p3[away] = True
                elif diff > 0:
                    trail_p3[home] = True
                    if diff >= 2:
                        trail2_p3[home] = True
            if 180 <= rem <= 240 and abs(diff) == 1:
                close_t3 = True

            for team, gpulled in ((home, home_g), (away, away_g)):
                if gpulled and not pulled[team]:
                    pull_events[team] += 1
                    pulled[team] = True
                    if first_pull[team] is None:
                        first_pull[team] = rem
                        margin = (pre_a - pre_h) if team == home else (pre_h - pre_a)
                        first_pull_margin[team] = margin
                        if margin >= 2:
                            pull_down2[team] = True
                            pull_down2_rem[team] = rem
                    last_pull_rem[team] = rem
                elif not gpulled and pulled[team]:
                    pulled[team] = False
                if gpulled:
                    last_pull_rem[team] = rem

            if typ == "goal" and hs + as_ > pre_h + pre_a:
                scored_home = (hs > pre_h)
                if scored_home and away_g:
                    en_for[home] += 1
                    en_against[away] += 1
                elif (not scored_home) and home_g:
                    en_for[away] += 1
                    en_against[home] += 1

    for team, opp, is_home in ((home, away, 1), (away, home, 0)):
        recs.append({
            "gid": gid, "season": season, "date": date, "team": team, "opp": opp, "home": is_home,
            "home_final": hs, "away_final": as_,
            "gf": hs if is_home else as_, "ga": as_ if is_home else hs,
            "coach": coach_for(team, date),
            "trail_p3": int(trail_p3[team]), "trail2_p3": int(trail2_p3[team]),
            "pulled_p3": int(first_pull[team] is not None),
            "first_pull_rem_s": first_pull[team],
            "first_pull_margin": first_pull_margin[team],
            "n_pulls": pull_events[team],
            "pull_down2": int(pull_down2[team]),
            "pull_down2_rem_s": pull_down2_rem[team],
            "last_pull_rem_s": last_pull_rem[team],
            "en_for": en_for[team], "en_against": en_against[team],
            "close_t3": int(close_t3),
        })

pbp = pd.DataFrame(recs)
pbp.to_parquet(OUT / "pbp_team_games.parquet", index=False)
print("PBP team-games:", pbp.shape, "coach coverage:", pbp.coach.notna().mean(), flush=True)
print("pull rate:", pbp.pulled_p3.mean(), "EN goals:", pbp.en_for.sum(), flush=True)

# ---------------------------------------------------------------------------
# 2. Combine with team_games.pkl for full universe & expand causal priors
# ---------------------------------------------------------------------------
tg = pd.read_pickle(INP / "team_games.pkl")
tg["date"] = pd.to_datetime(tg["date"]).dt.date.astype(str)
tg["team"] = tg["team"].astype(str)
tg["coach_tl"] = [coach_for(t, d) for t, d in zip(tg["team"], tg["date"])]
assert (tg["coach"].isna() | (tg["coach"] == tg["coach_tl"])).all(), "coach timeline mismatch"

# Use PBP-derived pull fields where available; for games outside PBP coverage (after Dec 3),
# fall back to team_games.pkl pull_secs/en_gf/en_ga only for descriptive logs, NOT for priors.
base = tg[["gid", "date", "season", "team", "opp", "home", "gf", "ga", "goalie",
           "pull_secs", "en_gf", "en_ga", "coach_tl"]].rename(columns={"coach_tl": "coach"}).copy()
base["source"] = "tg"
pbp_sub = pbp[["gid", "date", "season", "team", "opp", "home", "gf", "ga", "coach",
               "trail_p3", "trail2_p3", "pulled_p3", "first_pull_rem_s", "first_pull_margin",
               "pull_down2", "pull_down2_rem_s", "last_pull_rem_s", "en_for", "en_against",
               "close_t3"]].copy()
pbp_sub["source"] = "pbp"
# merge additional PBP fields onto base by (gid, team)
merged = base.merge(pbp_sub.drop(columns=["season", "team", "opp", "home", "gf", "ga", "coach", "date"]),
                    on="gid", how="left", suffixes=("", "_pbp"))
# For PBP-covered rows, prefer PBP-derived labels
pbp_keys = pbp_sub[["gid", "team"]].assign(in_pbp=1)
merged = merged.merge(pbp_keys, on=["gid", "team"], how="left")
merged["in_pbp"] = merged["in_pbp"].fillna(0).astype(int)
for c in ["trail_p3", "trail2_p3", "pulled_p3", "first_pull_rem_s", "first_pull_margin",
          "pull_down2", "pull_down2_rem_s", "last_pull_rem_s", "en_for", "en_against", "close_t3"]:
    source = c + "_pbp" if c + "_pbp" in merged.columns else c
    merged.loc[merged.in_pbp == 1, c] = merged.loc[merged.in_pbp == 1, source]
    if source != c:
        merged.drop(columns=[source], inplace=True)
merged["coach"] = np.where(merged.in_pbp == 1, merged["coach"], merged["coach"])
merged = merged.sort_values(["date", "gid", "team"]).reset_index(drop=True)
print("merged universe:", merged.shape, "in_pbp:", merged.in_pbp.sum(), flush=True)

# Expanding causal priors by ET date (strictly date < current slate date)
# Only games with PBP-derived labels are used in the prior history (consistent definitions).
hist = merged[merged.in_pbp == 1].copy()
elig = hist[hist.trail_p3 == 1].copy()
elig2 = hist[hist.trail2_p3 == 1].copy()
pulled = hist[hist.pulled_p3 == 1].copy()

K_RATE, K_TIME, K_D2, K_EN = 15.0, 10.0, 12.0, 12.0


def expanding_stats(df, elig_df, elig2_df, pulled_df, group_col):
    """Build causal prior table for every (gid, team, date) row in df."""
    rows = []
    dates = np.sort(df["date"].unique())
    # Pre-index histories by date for fast expanding joins
    e_by = {k: v for k, v in elig_df.groupby(group_col)}
    e2_by = {k: v for k, v in elig2_df.groupby(group_col)}
    p_by = {k: v for k, v in pulled_df.groupby(group_col)}
    all_by = {k: v for k, v in df.groupby(group_col)}
    # Cumulative counters keyed by group
    g_e = {k: [0, 0] for k in all_by}      # [n_elig, n_pull]
    g_e2 = {k: [0, 0] for k in all_by}     # [n_elig2, n_down2_pull]
    g_t = {k: [0.0, 0.0] for k in all_by}  # [sum rem, n_pull]
    g_en = {k: [0.0, 0.0] for k in all_by} # [sum en_against, n_pull]
    L_e = [0, 0]; L_e2 = [0, 0]; L_t = [0.0, 0.0]; L_en = [0.0, 0.0]
    date_e = {}; date_e2 = {}; date_t = {}; date_en = {}
    for d in dates:
        # finalize prior-day league stats
        if d in date_e: L_e = date_e.pop(d)
        if d in date_e2: L_e2 = date_e2.pop(d)
        if d in date_t: L_t = date_t.pop(d)
        if d in date_en: L_en = date_en.pop(d)
        cur = df[df.date == d]
        for r in cur.itertuples(index=False):
            g = getattr(r, group_col)
            if pd.isna(g):
                continue
            m_rate = (L_e[1] + K_RATE * 0.75) / (L_e[0] + K_RATE)
            m_d2 = (L_e2[1] + K_D2 * 0.7) / (L_e2[0] + K_D2)
            m_time = (L_t[0] + K_TIME * 150.0) / (L_t[1] + K_TIME)
            m_en = (L_en[0] + K_EN * 0.35) / (L_en[1] + K_EN)
            a, b = g_e[g]
            a2, b2 = g_e2[g]
            ta, tb = g_t[g]
            ea, eb = g_en[g]
            rate = (b + K_RATE * m_rate) / (a + K_RATE)
            d2 = (b2 + K_D2 * m_d2) / (a2 + K_D2)
            ptime = (ta + K_TIME * m_time) / (tb + K_TIME)
            enr = (ea + K_EN * m_en) / (eb + K_EN)
            rows.append({
                "gid": r.gid, "team": r.team, "date": d, "group": g,
                "n_prior_elig": a, "n_prior_pull": b, "n_prior_elig2": a2,
                "rate": rate, "down2_rate": d2, "pull_time": ptime, "en_against": enr,
                "league_rate": m_rate, "league_down2": m_d2, "league_time": m_time,
                "league_en": m_en,
            })
        # update counters with today's completed games (available for strictly later dates)
        for r in elig_df[elig_df.date == d].itertuples(index=False):
            g = getattr(r, group_col)
            if pd.isna(g): continue
            g_e[g][0] += 1; L_e[0] += 1
            if r.pulled_p3 == 1:
                g_e[g][1] += 1; L_e[1] += 1
        for r in elig2_df[elig2_df.date == d].itertuples(index=False):
            g = getattr(r, group_col)
            if pd.isna(g): continue
            g_e2[g][0] += 1; L_e2[0] += 1
            if r.pull_down2 == 1:
                g_e2[g][1] += 1; L_e2[1] += 1
        for r in pulled_df[pulled_df.date == d].itertuples(index=False):
            g = getattr(r, group_col)
            if pd.isna(g) or r.first_pull_rem_s is None: continue
            g_t[g][0] += float(r.first_pull_rem_s); g_t[g][1] += 1
            L_t[0] += float(r.first_pull_rem_s); L_t[1] += 1
            g_en[g][0] += float(r.en_against); g_en[g][1] += 1
            L_en[0] += float(r.en_against); L_en[1] += 1
    return pd.DataFrame(rows)


cp = expanding_stats(hist, elig, elig2, pulled, "coach")
tp = expanding_stats(hist, elig, elig2, pulled, "team")
cp = cp.rename(columns={c: "coach_" + c for c in cp.columns if c not in ("gid", "team", "date")})
tp = tp.rename(columns={c: "team_" + c for c in tp.columns if c not in ("gid", "team", "date")})
priors = cp.merge(tp.drop(columns=["date"]), on=["gid", "team"], how="left")
priors.to_parquet(OUT / "coach_priors.parquet", index=False)
print("causal priors:", priors.shape, flush=True)

# ---------------------------------------------------------------------------
# 3. Coach prior OOS validation (by season walk-forward) + leaderboard
# ---------------------------------------------------------------------------
val = merged[merged.in_pbp == 1].merge(priors, on=["gid", "team", "date"], how="left")
val = val[val.coach_rate.notna() & (val.trail_p3 == 1)].copy()


def cluster_ci(x, clusters, B=600, seed=7):
    x = np.asarray(x, float)
    cl = np.asarray(clusters)
    rng = np.random.default_rng(seed)
    if len(x) < 10:
        return [None, None]
    uniq = np.unique(cl)
    idx = [np.flatnonzero(cl == u) for u in uniq]
    draws = np.empty(B)
    for b in range(B):
        pick = rng.integers(0, len(idx), len(idx))
        s = np.concatenate([idx[i] for i in pick])
        draws[b] = np.mean(x[s])
    return [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(np.asarray(y, float) * np.log(p) + (1 - np.asarray(y, float)) * np.log(1 - p)))


val_rows = []
for name, col in [("coach", "coach_rate"), ("team", "team_rate"), ("league", "coach_league_rate")]:
    p = np.clip(val[col].to_numpy(float), 0.02, 0.98)
    y = val["pulled_p3"].to_numpy(float)
    d = p - y
    val_rows.append({
        "target": "pulled_p3", "model": name, "n": int(len(y)), "n_games": int(val.gid.nunique()),
        "brier": brier(p, y), "logloss": logloss(p, y),
        "dBrier_vs_league": float(np.mean(d ** 2) - np.mean(np.clip(val.coach_league_rate, .02, .98) - y) ** 2),
        "ci_gid": cluster_ci(d ** 2, val.gid.to_numpy()),
        "ci_date": cluster_ci(d ** 2, val.date.to_numpy()),
    })
vp = val[val.pulled_p3 == 1].copy()
for name, col in [("coach", "coach_pull_time"), ("team", "team_pull_time"), ("league", "coach_league_time")]:
    err = vp[col].to_numpy(float) - vp["first_pull_rem_s"].to_numpy(float)
    val_rows.append({
        "target": "first_pull_rem_s", "model": name, "n": int(len(err)),
        "n_games": int(vp.gid.nunique()), "rmse": float(np.sqrt(np.mean(err ** 2))),
        "mae": float(np.mean(np.abs(err))),
        "dMSE_vs_league": float(np.mean(err ** 2) - np.mean(np.clip(vp.coach_league_time, 1, 1199) - vp.first_pull_rem_s) ** 2),
        "ci_gid": cluster_ci(err ** 2, vp.gid.to_numpy()),
        "ci_date": cluster_ci(err ** 2, vp.date.to_numpy()),
    })

# Coach leaderboard from final causal prior (season 2026, dates before Dec 4)
latest = val.sort_values("date").drop_duplicates(subset=["coach"])[
    ["coach", "coach_rate", "coach_pull_time", "coach_down2_rate", "coach_n_prior_elig",
     "coach_league_rate", "coach_league_time"]
].copy()
latest["aggr_index"] = (
    (latest.coach_rate - latest.coach_league_rate) / 0.08
    + (latest.coach_league_time - latest.coach_pull_time) / 60.0
    + (latest.coach_down2_rate - 0.7) / 0.15
)
latest = latest.sort_values("aggr_index", ascending=False)
latest.to_csv(OUT / "coach_leaderboard.csv", index=False)

summary = {
    "pbp_games": int(pbp.gid.nunique()), "pbp_team_games": int(len(pbp)),
    "pbp_date_range": [str(pbp.date.min()), str(pbp.date.max())],
    "coach_coverage": float(pbp.coach.notna().mean()),
    "pull_rate_trail1": float(pbp.loc[pbp.trail_p3 == 1, "pulled_p3"].mean()),
    "pull_rate_trail2": float(pbp.loc[pbp.trail2_p3 == 1, "pull_down2"].mean()),
    "mean_first_pull_rem_s": float(pbp.loc[pbp.pulled_p3 == 1, "first_pull_rem_s"].mean()),
    "en_goals_total": int(pbp.en_for.sum()),
    "validation": val_rows,
    "top_coaches": latest.head(10)[["coach", "aggr_index", "coach_rate", "coach_pull_time", "coach_n_prior_elig"]].to_dict("records"),
    "bottom_coaches": latest.tail(10)[["coach", "aggr_index", "coach_rate", "coach_pull_time", "coach_n_prior_elig"]].to_dict("records"),
}
with open(OUT / "stage1_summary.json", "w") as fh:
    json.dump(summary, fh, indent=2)
print(json.dumps({k: v for k, v in summary.items() if k not in ("validation", "top_coaches", "bottom_coaches")}, indent=2), flush=True)
print("VALIDATION:", json.dumps(val_rows, indent=2), flush=True)
