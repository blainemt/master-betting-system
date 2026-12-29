"""CLA-026 ticket T2: team-game weather/surface contrasts vs a closing-line baseline.

STATUS: DRAFTED, NEVER EXECUTED (the authoring session had no code-execution permission).
Read-only on CSVs. No SQLite. Writes only to ./out next to this file.

Caveats that must travel with any output:
  * temp/wind in nfl_games.csv are OBSERVED game values, not pre-bet forecasts. Physics only, never edge.
  * The baseline conditions on closing total and spread, which already price weather in part.
    Contrasts are therefore "beyond what the game line implies", not total physical effects.
  * No precipitation here (not in nfl_games.csv).
"""
import os

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting/data/raw"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
SEASONS = range(2020, 2027)
TEST_SEASONS = range(2021, 2027)
STATS = ["completions", "attempts", "passing_yards", "carries", "rushing_yards"]
B = 4000
SEED = 26


def load_team_games():
    games = pd.read_csv(f"{ROOT}/nfl_games.csv", low_memory=False)
    games = games[games.season.isin(SEASONS) & games.home_score.notna()
                  & games.total_line.notna() & games.spread_line.notna()]
    weeks = pd.concat(
        [pd.read_csv(f"{ROOT}/nfl_week_{y}.csv", low_memory=False,
                     usecols=["game_id", "team"] + STATS) for y in SEASONS],
        ignore_index=True,
    )
    agg = weeks.groupby(["game_id", "team"], as_index=False)[STATS].sum()

    rows = []
    for side, sign in (("home", 1.0), ("away", -1.0)):
        part = games[["game_id", "season", "week", "roof", "surface", "temp", "wind",
                      "total_line", "spread_line", "total", f"{side}_team"]].copy()
        part = part.rename(columns={f"{side}_team": "team"})
        part["team_spread"] = sign * part.spread_line
        part["implied_tt"] = (part.total_line + part.team_spread) / 2.0
        rows.append(part)
    tg = pd.concat(rows, ignore_index=True).merge(agg, on=["game_id", "team"], how="inner")
    tg = tg.sort_values(["team", "season", "week"]).reset_index(drop=True)
    for s in STATS:
        tg[f"prior_{s}"] = tg.groupby("team")[s].transform(
            lambda x: x.shift(1).ewm(halflife=6, min_periods=2).mean())
    return tg.dropna(subset=[f"prior_{s}" for s in STATS])


def add_residuals(tg):
    """Expanding walk-forward OLS: stat ~ 1 + implied_tt + team_spread + prior_stat."""
    out = []
    for season in TEST_SEASONS:
        train, test = tg[tg.season < season], tg[tg.season == season].copy()
        if train.empty or test.empty:
            continue
        for s in STATS:
            cols = ["implied_tt", "team_spread", f"prior_{s}"]
            x_train = np.column_stack([np.ones(len(train)), train[cols].to_numpy(float)])
            x_test = np.column_stack([np.ones(len(test)), test[cols].to_numpy(float)])
            beta = np.linalg.lstsq(x_train, train[s].to_numpy(float), rcond=None)[0]
            test[f"r_{s}"] = test[s] - x_test @ beta
        out.append(test)
    return pd.concat(out, ignore_index=True)


def add_regimes(df):
    roof = df.roof.fillna("").str.strip().str.lower()
    surface = df.surface.fillna("").str.strip().str.lower()
    outdoor = roof.isin(["outdoors", "open"])
    have = df.wind.notna() & df.temp.notna()
    calm = outdoor & have & (df.wind < 10) & (df.temp > 32)
    masks = {
        "indoor": roof.isin(["dome", "closed"]),
        "wind_10_14": outdoor & have & df.wind.between(10, 14.999),
        "wind_15_19": outdoor & have & df.wind.between(15, 19.999),
        "wind_20p": outdoor & have & (df.wind >= 20),
        "cold_le32": outdoor & have & (df.temp <= 32),
        "roof_unknown": roof == "",
        "weather_missing": outdoor & ~have,
    }
    turf = outdoor & surface.str.contains("turf|astro|matrix|sportturf")
    grass = outdoor & surface.str.contains("grass")
    return masks, calm, turf, grass


def contrast(df, column, mask, ref, rng):
    """mean(mask) - mean(ref) with a (season, week) cluster bootstrap."""
    cluster = df.season.astype(str) + "-" + df.week.astype(str)
    frame = pd.DataFrame({
        "c": cluster,
        "a": df[column].where(mask, 0.0), "na": mask.astype(float),
        "b": df[column].where(ref, 0.0), "nb": ref.astype(float),
    }).groupby("c").sum()
    v = frame.to_numpy(float)
    if frame.na.sum() == 0 or frame.nb.sum() == 0:
        return None
    point = frame.a.sum() / frame.na.sum() - frame.b.sum() / frame.nb.sum()
    idx = rng.integers(0, len(v), size=(B, len(v)))
    s = v[idx].sum(axis=1)
    ok = (s[:, 1] > 0) & (s[:, 3] > 0)
    boot = s[ok, 0] / s[ok, 1] - s[ok, 2] / s[ok, 3]
    lo, hi = np.quantile(boot, [0.025, 0.975])
    p = min(1.0, 2.0 * min((boot <= 0).mean(), (boot >= 0).mean()) + 1.0 / len(boot))
    return point, lo, hi, p


def main():
    os.makedirs(OUT, exist_ok=True)
    df = add_residuals(add_regimes_input(load_team_games()))
    masks, calm, turf, grass = add_regimes(df)
    comparisons = [(name, m, calm) for name, m in masks.items()]
    comparisons.append(("outdoor_turf_vs_grass", turf, grass))
    rng = np.random.default_rng(SEED)
    rows = []
    for name, mask, ref in comparisons:
        for s in STATS:
            res = contrast(df, f"r_{s}", mask, ref, rng)
            if res is None:
                continue
            rows.append(dict(regime=name, stat=s, n_team_games=int(mask.sum()),
                             n_ref=int(ref.sum()), diff=res[0], ci_lo=res[1],
                             ci_hi=res[2], p=res[3]))
    table = pd.DataFrame(rows).sort_values("p").reset_index(drop=True)
    m = len(table)
    q = (table.p * m / (np.arange(m) + 1))[::-1].cummin()[::-1].clip(upper=1.0)
    table["q_bh"] = q
    table.sort_values(["regime", "stat"]).to_csv(os.path.join(OUT, "team_contrasts.csv"), index=False)

    cov = df.assign(missing=df.wind.isna() | df.temp.isna(),
                    outdoor=df.roof.isin(["outdoors", "open"]))
    cov[cov.outdoor].groupby("season").missing.agg(["size", "sum"]).to_csv(
        os.path.join(OUT, "weather_coverage.csv"))
    print(table.sort_values(["regime", "stat"]).to_string(index=False))


def add_regimes_input(tg):
    """Coerce weather columns once so masks are numeric."""
    tg = tg.copy()
    tg["wind"] = pd.to_numeric(tg.wind, errors="coerce")
    tg["temp"] = pd.to_numeric(tg.temp, errors="coerce")
    return tg


if __name__ == "__main__":
    main()
