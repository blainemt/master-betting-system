#!/usr/bin/env python3
"""EXPLORATORY, IN-SAMPLE historical fit of an NCAAB rest/fatigue coefficient.

Paper only. Reads data/cbb/games.parquet and data/cbb/closing_lines.parquet
read-only (never writes them). Uses only games that tipped before
2026-12-11 00:00 PT. Writes frozen_candidate.json and fit_rows.csv.gz in this
folder.

Rest features (schedule only, known before tip):
  days_rest  = PT calendar days since the team's previous scheduled game
               (any state, same season, earlier start); NaN for a season opener.
  rest_c     = clip(days_rest, 1, 4)
  short      = 1 if days_rest <= 1 (back-to-back) else 0
  g7         = team games with PT date in [D-7, D-1]
Targets vs the closing line (fixed-priority provider in closing_lines.parquet):
  margin_resid = (home - away) + home_spread     (positive = home beat the close)
  total_resid  = (home + away) - close_total
Primary models (prespecified in this file before the fit was run):
  M1 margin_resid = a + beta_m * rest_diff,  rest_diff = rest_c_home - rest_c_away
  M2 total_resid  = a + beta_t * short_count, short_count = short_home + short_away
Secondary (descriptive): M3 margin_resid on b2b_diff = short_home - short_away;
  M4 total_resid on g7_sum.
CI: percentile bootstrap, 2000 draws, resampling whole PT dates, seed 20261211.
"""
import gzip, hashlib, io, json, sys
from pathlib import Path
import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
GAMES = REPO / "data/cbb/games.parquet"
CLOSE = REPO / "data/cbb/closing_lines.parquet"
CUTOFF = pd.Timestamp("2026-12-11 00:00", tz="America/Los_Angeles")
SEED, B = 20261211, 2000


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rest_features(g):
    """Per team-game rest features from the schedule (no scores used)."""
    g = g.copy()
    g["pt_date"] = g.start_utc.dt.tz_convert("America/Los_Angeles").dt.normalize().dt.tz_localize(None)
    rows = []
    for side in ("home", "away"):
        rows.append(pd.DataFrame({"game_id": g.game_id, "season": g.season, "start_utc": g.start_utc,
                                  "pt_date": g.pt_date, "team_id": g[f"{side}_id"], "side": side}))
    t = pd.concat(rows).sort_values(["season", "team_id", "start_utc", "game_id"]).reset_index(drop=True)
    prev = t.groupby(["season", "team_id"]).pt_date.shift(1)
    t["days_rest"] = (t.pt_date - prev).dt.days.astype("float")
    # games in prior 7 PT days
    g7 = []
    for (_, _), grp in t.groupby(["season", "team_id"], sort=False):
        d = grp.pt_date.values.astype("datetime64[D]").astype(np.int64)
        lo = np.searchsorted(d, d - 7, side="left")
        hi = np.searchsorted(d, d, side="left")
        g7.append(pd.Series(hi - lo, index=grp.index))
    t["g7"] = pd.concat(g7)
    t["rest_c"] = t.days_rest.clip(1, 4)
    t["short"] = (t.days_rest <= 1).astype(float).where(t.days_rest.notna())
    return t


def ols(y, x):
    X = np.column_stack([np.ones(len(x)), x])
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    return b


def boot(df, ycol, xcol, rng):
    dates = df.pt_date.unique()
    idx = {d: np.flatnonzero(df.pt_date.values == d) for d in dates}
    y, x = df[ycol].values, df[xcol].values
    est = ols(y, x)[1]
    draws = np.empty(B)
    for i in range(B):
        pick = rng.choice(dates, size=len(dates), replace=True)
        ii = np.concatenate([idx[d] for d in pick])
        draws[i] = ols(y[ii], x[ii])[1]
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = min(1.0, 2 * min((draws <= 0).mean(), (draws >= 0).mean()))
    return {"estimate": round(float(est), 4), "ci95": [round(float(lo), 4), round(float(hi), 4)],
            "boot_se": round(float(draws.std(ddof=1)), 4), "boot_p_two_sided": round(float(p), 4),
            "n_games": int(len(df)), "n_dates": int(len(dates))}


def main():
    shas = {"data/cbb/games.parquet": sha(GAMES), "data/cbb/closing_lines.parquet": sha(CLOSE)}
    g = pd.read_parquet(GAMES)
    c = pd.read_parquet(CLOSE)
    g = g[g.start_utc < CUTOFF.tz_convert("UTC")]          # nothing on/after Dec 11 PT is read
    t = rest_features(g)
    h = t[t.side == "home"].set_index("game_id")[["days_rest", "rest_c", "short", "g7"]].add_suffix("_home")
    a = t[t.side == "away"].set_index("game_id")[["days_rest", "rest_c", "short", "g7"]].add_suffix("_away")
    fin = g[(g.final) & (g.state == "post") & g.home_score.notna() & g.away_score.notna()]
    df = fin.set_index("game_id").join(h).join(a)
    df = df.join(c.set_index("game_id")[["home_spread", "total"]], how="inner").reset_index()
    df["pt_date"] = df.start_utc.dt.tz_convert("America/Los_Angeles").dt.date
    df = df[df.days_rest_home.notna() & df.days_rest_away.notna()]
    df["margin_resid"] = (df.home_score - df.away_score) + df.home_spread
    df["total_resid"] = (df.home_score + df.away_score) - df.total
    df["rest_diff"] = df.rest_c_home - df.rest_c_away
    df["short_count"] = df.short_home + df.short_away
    df["b2b_diff"] = df.short_home - df.short_away
    df["g7_sum"] = df.g7_home + df.g7_away
    dm = df[df.home_spread.notna()]
    dt = df[df.total.notna()]
    rng = np.random.default_rng(SEED)
    res = {
        "M1_margin_resid~rest_diff": boot(dm, "margin_resid", "rest_diff", rng),
        "M2_total_resid~short_count": boot(dt, "total_resid", "short_count", rng),
        "M3_margin_resid~b2b_diff": boot(dm, "margin_resid", "b2b_diff", rng),
        "M4_total_resid~g7_sum": boot(dt, "total_resid", "g7_sum", rng),
    }
    desc = {
        "margin_resid_sd": round(float(dm.margin_resid.std()), 3),
        "total_resid_sd": round(float(dt.total_resid.std()), 3),
        "rest_diff_counts": {str(k): int(v) for k, v in dm.rest_diff.value_counts().sort_index().items()},
        "short_count_counts": {str(int(k)): int(v) for k, v in dt.short_count.value_counts().sort_index().items()},
        "mean_total_resid_by_short_count": {str(int(k)): round(float(v), 3) for k, v in dt.groupby("short_count").total_resid.mean().items()},
        "mean_margin_resid_by_rest_diff": {str(k): round(float(v), 3) for k, v in dm.groupby("rest_diff").margin_resid.mean().items()},
        "seasons": {str(k): int(v) for k, v in df.season.value_counts().sort_index().items()},
        "max_tip_used_pt": str(df.start_utc.max().tz_convert("America/Los_Angeles")),
    }
    keep = ["game_id", "season", "start_utc", "pt_date", "neutral", "home_id", "away_id", "home_score", "away_score",
            "home_spread", "total", "days_rest_home", "days_rest_away", "g7_home", "g7_away",
            "rest_diff", "short_count", "b2b_diff", "g7_sum", "margin_resid", "total_resid"]
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as z:
        z.write(df[keep].sort_values("game_id").to_csv(index=False).encode())
    (OUT / "fit_rows.csv.gz").write_bytes(buf.getvalue())
    out = {"results": res, "descriptive": desc, "input_sha256": shas,
           "fit_rows_sha256": hashlib.sha256(buf.getvalue()).hexdigest()}
    json.dump(out, sys.stdout, indent=1)
    return out


if __name__ == "__main__":
    out = main()
    (OUT / "fit_output.json").write_text(json.dumps(out, indent=1) + "\n")
