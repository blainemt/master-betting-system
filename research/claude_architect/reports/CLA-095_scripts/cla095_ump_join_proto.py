#!/usr/bin/env python3
"""CLA-095 prototype: BUM-style plate-umpire metrics, as-of shrunk priors, plate-umpire prediction
and shadow rows for MLB totals and pitcher strikeout legs.

STATUS: NEVER EXECUTED. The CLA-095 sessions could not run Python or DuckDB, so this file is a
specification in code. The jq programs in README.md are the ones that actually ran (one day, 15 games).
Run it first on 2025-07-04 and compare with join_20250704.jsonl before trusting any other output.
The jq prototype used a logistic curve with no count term; this file uses a binned curve plus
count-class offsets (report 4.5, 8.2), so expect CALL/SELL/CSAE to differ from the jq rows by a few tenths.
Second pass (same evening, still unexecuted): added fit_count_offsets, base_prob,
recentre_on_trailing_league and the share argument of adjust_starter_k.

Research only. Reads parquet/CSV, writes parquet/JSONL under --out. No SQLite, no network, no orders.

Inputs (all exist as zstd parquet from FBQ-529 unless noted):
  --games    games_<season>.parquet      game_pk, official_date, game_utc, hp_ump_id, hp_ump, venue_id ...
  --pitches  pitch-level Statcast (CSV or parquet) with game_pk, game_date, description, plate_x,
             plate_z, sz_top, sz_bot, stand, p_throws, pitcher, batter, fielder_2, pitch_type, balls,
             strikes, events, at_bat_number, pitch_number.  NOT the sc_agg/ug files: those dropped
             the four location columns (CLA-070 finding A7).
  --officials (2027 only) forward snapshots: game_pk, received_ts, official_type, official_id
"""
import argparse
import json
import math
import os

import numpy as np
import pandas as pd

BALL_R_IN = 1.45                 # ball radius, inches
HALF_PLATE_FT = 8.5 / 12.0       # rule-book half width
TAKES = {"ball", "blocked_ball", "called_strike"}
CLOSE_G = 0.90                   # league accuracy below this = close call
G_CAP = 0.995                    # cap on league accuracy inside the surprisal weight (assumption A3)
BIN_IN = 0.25                    # difficulty-curve bin width, inches
MIN_BIN_N = 200                  # pool neighbouring bins until this many takes

# Shrinkage constants in plate games and decay per plate game (report section 5).
K_GAMES = {"call": 9.5, "sell": 8.0, "csae": 9.0}
DECAY_PER_GAME = {"call": 1.0, "sell": 0.97, "csae": 0.97}     # csae assumed to drift like sell
WINTER_STEP = {"call": 0.90, "sell": 0.81, "csae": 0.81}
ABS_REGIME_START = 2026          # challenge system season (repo note FACTORS_MLB.md:7)
REGIME_BREAK_DATE = "2026-07-15" # mid-July 2026 All-Star break; confirm the exact date before use
RHO_PRE_ABS = 0.5                # weight on history before that break until estimated (report 5.3, 7.4)

# Response coefficients, priors only (CLA-031 section 5.5 item 6; FACTORS_MLB_EFFECTS E12).
K_PER_CS = 0.20                  # strikeouts per extra called strike, whole game (count-leverage check on
                                 # 2025-07-04 gave +0.21 K and -0.20 BB per flipped call, report 4.5)
BB_PER_CS = -0.20
RUNS_PER_CS = -0.135


def signed_edge_distance(df: pd.DataFrame, zone: str = "statcast") -> pd.DataFrame:
    """Signed distance d (inches) from the ball-touch boundary with rounded corners.
    d > 0: some part of the ball touches the zone (true strike). d < 0: true ball.
    zone='statcast' uses sz_top/sz_bot (what ran in the jq prototype).
    zone='abs' needs columns abs_top, abs_bot (53.5% and 27.0% of batter height, feet) and
    plate_x_mid/plate_z_mid projected to mid-plate; build those upstream."""
    x = df["plate_x_mid"] if zone == "abs" else df["plate_x"]
    z = df["plate_z_mid"] if zone == "abs" else df["plate_z"]
    top = df["abs_top"] if zone == "abs" else df["sz_top"]
    bot = df["abs_bot"] if zone == "abs" else df["sz_bot"]
    dx = x.abs() - HALF_PLATE_FT
    dy = np.maximum(bot - z, z - top)
    inside = (dx <= 0) & (dy <= 0)
    dist = np.where(inside, np.maximum(dx, dy), np.hypot(np.clip(dx, 0, None), np.clip(dy, 0, None)))
    out = df.copy()
    out["d"] = BALL_R_IN - 12.0 * dist
    horiz = dx > dy
    inner = (x < 0) == (df["stand"] == "R")        # catcher view: a right-handed batter stands at x < 0
    out["edge"] = np.where(horiz, np.where(inner, "in", "out"), np.where((z - top) > (bot - z), "top", "bot"))
    return out


def take_rows(p: pd.DataFrame) -> pd.DataFrame:
    t = p[p["description"].isin(TAKES)].dropna(subset=["plate_x", "plate_z", "sz_top", "sz_bot"]).copy()
    # 2026+: Statcast holds the call AFTER a challenge. original_call must be rebuilt from the
    # play-by-play challenge log; until then cs_final is all there is and SELL/CALL are biased toward zero.
    t["cs"] = (t["description"] == "called_strike").astype(int)
    if "original_call" in t.columns:
        t["cs_orig"] = (t["original_call"] == "called_strike").astype(int)
    else:
        t["cs_orig"] = t["cs"]
    # Count class for the league curve. Two strikes is tested first so that 3-2 is a two-strike count.
    t["cclass"] = np.where(t["strikes"] == 2, "two_strike", np.where(t["balls"] == 3, "three_ball", "other"))
    return signed_edge_distance(t)


def fit_difficulty(train: pd.DataFrame) -> pd.DataFrame:
    """League called-strike probability by (edge, quarter-inch bin of d). Train rows must come from
    seasons strictly before the scored season (or earlier dates of the same season, expanding)."""
    tr = train[(train["d"] > -6) & (train["d"] < 6)].copy()
    tr["bin"] = np.floor(tr["d"] / BIN_IN) * BIN_IN
    g = tr.groupby(["edge", "bin"]).agg(n=("cs_orig", "size"), s=("cs_orig", "sum")).reset_index()
    out = []
    for edge, ge in g.groupby("edge"):
        ge = ge.sort_values("bin").reset_index(drop=True)
        p = []
        for i in range(len(ge)):                     # widen the window until MIN_BIN_N takes
            lo = hi = i
            n, s = ge.n[i], ge.s[i]
            while n < MIN_BIN_N and (lo > 0 or hi < len(ge) - 1):
                if lo > 0:
                    lo -= 1; n += ge.n[lo]; s += ge.s[lo]
                if hi < len(ge) - 1:
                    hi += 1; n += ge.n[hi]; s += ge.s[hi]
            p.append((s + 0.5) / (n + 1.0))
        ge["p"] = np.maximum.accumulate(np.array(p))  # called-strike rate must not fall as d rises
        ge["edge"] = edge
        out.append(ge[["edge", "bin", "p"]])
    return pd.concat(out, ignore_index=True)


def base_prob(t: pd.DataFrame, curve: pd.DataFrame) -> pd.Series:
    """League called-strike probability from the (edge, bin) curve, before any count offset."""
    key = pd.DataFrame({"edge": t["edge"].to_numpy(),
                        "bin": (np.floor(t["d"].clip(-5.99, 5.99) / BIN_IN) * BIN_IN).to_numpy()})
    p = key.merge(curve, on=["edge", "bin"], how="left")["p"].to_numpy()      # left merge keeps row order
    p = np.where(np.isnan(p), (t["d"] > 0).astype(float).to_numpy(), p)
    return pd.Series(np.clip(p, 0.001, 0.999), index=t.index)


def fit_count_offsets(train: pd.DataFrame, curve: pd.DataFrame) -> dict:
    """One logit offset per count class, chosen so that expected called strikes equal actual called
    strikes within the class on the training rows (report 4.5: the league zone shrinks with two
    strikes and grows with three balls). Train rows follow the same as-of rule as the curve."""
    p0 = base_prob(train, curve).to_numpy()
    lg = np.log(p0 / (1 - p0))
    y = train["cs_orig"].to_numpy(dtype=float)
    cls = train["cclass"].to_numpy()
    out = {}
    for c in np.unique(cls):
        m = cls == c
        lo, hi = -3.0, 3.0
        for _ in range(40):                                     # bisection: expected is increasing in the offset
            mid = 0.5 * (lo + hi)
            if (1.0 / (1.0 + np.exp(-(lg[m] + mid)))).sum() < y[m].sum():
                lo = mid
            else:
                hi = mid
        out[c] = 0.5 * (lo + hi)
    return out


def score_takes(t: pd.DataFrame, curve: pd.DataFrame, offsets: dict = None) -> pd.DataFrame:
    t = t.copy()
    t["p0"] = base_prob(t, curve)
    if offsets:
        lg = np.log(t["p0"] / (1 - t["p0"])) + t["cclass"].map(offsets).fillna(0.0)
        t["p"] = (1.0 / (1.0 + np.exp(-lg))).clip(0.001, 0.999)
    else:
        t["p"] = t["p0"]
    true_strike = t["d"] > 0
    t["g"] = np.where(true_strike, t["p"], 1 - t["p"])          # league accuracy on this pitch
    t["ok"] = ((t["cs_orig"] == 1) == true_strike).astype(int)
    gc = t["g"].clip(upper=G_CAP)
    t["w"] = -np.log(1 - gc)
    t["aw"] = (1 - t["ok"]) * t["w"]                            # actual weighted miss
    t["ew"] = (1 - gc) * t["w"]                                 # expected weighted miss
    t["call"] = t["ok"] - t["g"]
    t["close"] = (t["g"] < CLOSE_G).astype(int)
    t["ctb"] = ((~true_strike) & (t["g"] < CLOSE_G)).astype(int)  # close true ball
    t["sell"] = t["ctb"] * (t["cs_orig"] - t["p"])
    t["csae"] = t["cs_orig"] - t["p"]                           # called strikes above expected, original call
    t["csae_final"] = t["cs"] - t["p"]                          # same on the call that stood
    return t


def ump_game_table(scored: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    agg = scored.groupby("game_pk").agg(
        takes=("cs", "size"), close=("close", "sum"), ctb=("ctb", "sum"), call=("call", "sum"),
        sell=("sell", "sum"), csae=("csae", "sum"), csae_final=("csae_final", "sum"),
        aw=("aw", "sum"), ew=("ew", "sum"),
        csae_in=("csae", lambda s: s[scored.loc[s.index, "edge"] == "in"].sum()),
        csae_out=("csae", lambda s: s[scored.loc[s.index, "edge"] == "out"].sum()),
        csae_top=("csae", lambda s: s[scored.loc[s.index, "edge"] == "top"].sum()),
        csae_bot=("csae", lambda s: s[scored.loc[s.index, "edge"] == "bot"].sum())).reset_index()
    ug = agg.merge(games[["game_pk", "official_date", "season", "hp_ump_id", "hp_ump"]], on="game_pk", how="inner")
    return ug.dropna(subset=["hp_ump_id"]).sort_values(["official_date", "game_pk"])


def recentre_on_trailing_league(ug: pd.DataFrame, days: int = 30, min_games: int = 150) -> pd.DataFrame:
    """Subtract the league mean per game over the `days` strictly before each game date, so that a
    league-wide shift (new season, rule change, stale curve) is not credited to every umpire at once
    (report 6.5, 8.2). The window excludes the game's own date. Until `min_games` league games exist in
    the window nothing is subtracted. Raw values are kept in *_raw and the subtracted level in league_*_trail."""
    ug = ug.copy()
    d = pd.to_datetime(ug["official_date"])
    daily = ug.assign(_d=d.to_numpy()).groupby("_d")[["call", "sell", "csae"]].agg(["sum", "count"])
    for m in ("call", "sell", "csae"):
        s = daily[(m, "sum")].rolling(f"{days}D", closed="left").sum()
        n = daily[(m, "count")].rolling(f"{days}D", closed="left").sum()
        mu = (s / n).where(n >= min_games, 0.0)
        ug[f"league_{m}_trail"] = d.map(mu).fillna(0.0).to_numpy()
        ug[f"{m}_raw"] = ug[m]
        ug[m] = ug[m] - ug[f"league_{m}_trail"]
    return ug


def asof_priors(ug: pd.DataFrame) -> pd.DataFrame:
    """One row per umpire-game with shrunk per-game rates built from STRICTLY EARLIER dates.
    Same-date games (doubleheaders) never feed each other."""
    rows = []
    for ump, g in ug.groupby("hp_ump_id"):
        g = g.sort_values(["official_date", "game_pk"]).reset_index(drop=True)
        hist = []                                               # (date, season, {metric: value})
        for r in g.itertuples(index=False):
            prior = [h for h in hist if h[0] < r.official_date]
            f = {"game_pk": r.game_pk, "hp_ump_id": ump, "ump_games_prior": len(prior)}
            for m in ("call", "sell", "csae"):
                num = den = 0.0
                for age, (d, season, vals) in enumerate(reversed(prior)):
                    w = DECAY_PER_GAME[m] ** age
                    w *= WINTER_STEP[m] ** max(0, r.season - season)
                    if d < REGIME_BREAK_DATE <= r.official_date:   # anything before the mid-2026 break
                        w *= RHO_PRE_ABS
                    num += w * vals[m]; den += w
                f[f"ump_{m}_g_shr"] = num / (den + K_GAMES[m])   # shrunk toward the league mean, 0
                f[f"ump_{m}_neff"] = den
            rows.append(f)
            hist.append((r.official_date, r.season, {"call": r.call, "sell": r.sell, "csae": r.csae}))
    return pd.DataFrame(rows)


def predict_plate_umpire(game_pk, decision_ts, officials: pd.DataFrame, crew_log: pd.DataFrame, hit_rates: dict):
    """Returns [(ump_id, prob)] using only rows with received_ts <= decision_ts.
    Tier A "posted": posted plate umpire. Tier B "rotation": first-base umpire of the same crew's previous
    game (same series or the crew's previous series) with probability q, the other three crew members
    sharing 1 - q. Tier C "unknown": no candidates, feature = league mean (report 7.3).
    hit_rates = measured accuracy of tier B by series game number; fill from the 2027 snapshot log
    and from 2018-2026 final officials before use. Defaults below are placeholders, not estimates."""
    seen = officials[(officials.game_pk == game_pk) & (officials.received_ts <= decision_ts)]
    hp = seen[seen.official_type == "Home Plate"]
    if len(hp):
        return "posted", [(int(hp.sort_values("received_ts").official_id.iloc[-1]), 1.0)]
    prev = crew_log[(crew_log.next_game_pk == game_pk) & (crew_log.final_ts <= decision_ts)]
    if len(prev):
        p = prev.iloc[-1]
        q = hit_rates.get("opener" if p.is_series_opener_next else "in_series", 0.0)
        others = [u for u in (p.hp_id, p.b2_id, p.b3_id) if u is not None]
        cands = [(int(p.b1_id), q)] + [(int(u), (1 - q) / max(1, len(others))) for u in others]
        return "rotation", cands
    return "unknown", []


def expected_feature(cands, prior_by_ump: dict, key: str) -> float:
    """Probability-weighted feature. An unknown umpire contributes the league mean, 0."""
    return float(sum(p * prior_by_ump.get(u, {}).get(key, 0.0) for u, p in cands))


def adjust_starter_k(pmf_k: np.ndarray, mean_k: float, csae_g: float, exposure: float, rho: float,
                     share: float = 0.30) -> np.ndarray:
    """Shift a starter strikeout pmf for the plate umpire. csae_g = expected extra called strikes per
    game (both teams). share = the starter's expected batters faced over the game's expected plate
    appearances (0.30 on 2025-07-04: 23.2 of 77.3); pass the per-starter value. exposure = starter's
    borderline takes per batter relative to league (1.0 = average). Returns a pmf with the mean moved and
    the shape kept (exponential tilt: pmf(k) * exp(theta * k), renormalised)."""
    dk = rho * K_PER_CS * csae_g * share * exposure
    if mean_k <= 0 or abs(dk) < 1e-9:
        return pmf_k
    ks = np.arange(len(pmf_k))
    lo, hi = -0.5, 0.5
    for _ in range(40):                                         # bisection on the tilt
        th = 0.5 * (lo + hi)
        w = pmf_k * np.exp(th * ks); w /= w.sum()
        if (w * ks).sum() < mean_k + dk:
            lo = th
        else:
            hi = th
    return w


def adjust_total_tail(p_no_over: float, dens_per_run: float, csae_g: float, rho: float) -> float:
    """First-order shift of P(final total <= cap). dens_per_run from the table in report section 6.2."""
    d_runs = rho * RUNS_PER_CS * csae_g
    return float(min(0.999, max(0.001, p_no_over - dens_per_run * d_runs)))


def mechanism_gates(df: pd.DataFrame) -> dict:
    """G1-G3 of report section 9. df: one row per game with the as-of prior and realised outcomes.
    Slopes by OLS with date-clustered standard errors."""
    def ols(y, x):
        x = x - x.mean(); y = y - y.mean()
        b = float((x * y).sum() / (x * x).sum())
        e = y - b * x
        cl = (x * e).groupby(df["official_date"]).sum()
        se = float(math.sqrt((cl ** 2).sum()) / (x * x).sum())
        return {"slope": b, "se": se, "t": b / se if se > 0 else float("nan"), "n": int(len(y))}
    return {"G1_csae_on_prior": ols(df["csae"], df["ump_csae_g_shr"]),
            "G2_k_resid_on_prior": ols(df["k_resid"], df["ump_csae_g_shr"]),
            "G2_bb_resid_on_prior": ols(df["bb_resid"], df["ump_csae_g_shr"]),
            "G3_runs_resid_on_prior": ols(df["runs_resid"], df["ump_csae_g_shr"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", nargs="+", required=True)
    ap.add_argument("--pitches", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    games = pd.concat([pd.read_parquet(f) for f in a.games], ignore_index=True)
    games["season"] = games["season"].astype(int)
    scored = []
    for f in sorted(a.pitches):                                 # one file per season, in order
        p = pd.read_parquet(f) if f.endswith(".parquet") else pd.read_csv(f, low_memory=False)
        t = take_rows(p)
        season = int(pd.to_datetime(t["game_date"]).dt.year.mode().iat[0])
        if not scored:                                          # first season: curve from itself, flagged
            train, src = t, "same_season"
        else:                                                   # later seasons: curve from the season before
            train, src = scored[-1], "prior_season"
        curve = fit_difficulty(train)
        offsets = fit_count_offsets(train, curve)               # count-class offsets from the same training rows
        s = score_takes(t, curve, offsets); s["curve_src"] = src; s["season"] = season
        scored.append(s)
    scored = pd.concat(scored, ignore_index=True)
    ug = recentre_on_trailing_league(ump_game_table(scored, games))
    pri = asof_priors(ug)
    ug.to_parquet(os.path.join(a.out, "ump_game.parquet"), index=False)
    pri.to_parquet(os.path.join(a.out, "ump_asof_priors.parquet"), index=False)
    chk = ug[ug.official_date == "2025-07-04"][["game_pk", "hp_ump", "takes", "close", "call", "sell", "csae"]]
    print(chk.to_string(index=False))                           # compare with join_20250704.jsonl
    print(json.dumps({"ump_games": int(len(ug)), "umpires": int(ug.hp_ump_id.nunique()),
                      "first_season_curve_is_in_sample": True}))


if __name__ == "__main__":
    main()
