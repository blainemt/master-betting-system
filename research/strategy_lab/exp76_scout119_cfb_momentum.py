"""Exp 76 — Scout #119: CFB negative momentum vs closing spreads (paper/historical only).

FROZEN SPEC (written 2026-12-01 ~08:14 PT, BEFORE any outcome was computed; only data shape/coverage was inspected):

Data: research/historical_trends/data/games_cfb.parquet (sbr 2021-2022, espn 2023-2026). `spread` = HOME closing
spread (negative = home favoured; checked against moneylines on rows 0 and 2). Seasons 2021-2026 only.
Known data limits (seen before outcomes): 2022 rows stop 2022-11-15 (no Nov 16+ / no bowls); 2026 rows stop
2026-11-21 (file built 11-24); post flag only exists 2023+ (season_type 3).
Bowl flag: espn seasons post==1; 2021 (sbr) date >= 2021-12-15 (excludes Army-Navy 12-11); 2022 none.

Team state: for each team, its previous game IN THE FILE within the same season (first in-file game -> no state, dropped).
  prev_su_loss = lost previous game SU (ties impossible in CFB); prev_ats_loss = failed to cover previous game (push -> NaN);
  l3_losses = SU losses in the previous 3 in-file games (needs 3 prior games).
Outcome: ATS margin of team = team points - opp points + team closing spread; cover = margin > 0; push (margin == 0) excluded.
Games without closing spread or scores excluded (coverage reported).

Hypotheses (cells), each on "discordant" games where exactly one team is in the treatment state and the other is not,
so each game counts once (no mirror double-counting). Outcome = treated (off-loss) team covers.
  H1 (PRIMARY): prev SU loss vs prev SU win.
  H2: prev ATS loss vs prev ATS cover.
  H3: l3_losses >= 2 vs <= 1.
  H4: H1 restricted to bowl games (interaction; TOO SHORT label if n < 100).
Metrics per cell: cover rate (pushes excluded) and mean ATS margin; train = seasons 2021-2024, OOS = 2025 + 2026-to-date.
CIs: 95% percentile bootstrap, 5,000 reps, resampling games (game-clustered: one row per game). Season-clustered
bootstrap also reported (resample seasons; only 4 train / 2 OOS clusters -> descriptive only).
Controls: team-row OLS (both teams per game, H1 state) ATS margin ~ prev_su_loss + home + neutral + abs_spread + is_fav
+ prev_su_loss:bowl, game-clustered bootstrap CI on coefficients (train and OOS separately).
Cells looked at: 4 hypotheses x 2 metrics x 2 periods = 16 (+ regression). Break-even vs -110 = 52.38%.

Verdict rule (frozen): LEAD (needs prereg) iff H1 train cover CI lower > 50% AND H1 OOS cover point > 52.38%.
NO-DATA iff H1 OOS n < 200. Otherwise KILL. H2-H4 are secondary and cannot create a LEAD alone (multiplicity).
"""
import json, numpy as np, pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).with_name("exp76_scout119_results.json")
rng = np.random.default_rng(76)
B = 5000
BE = 0.5238

g = pd.read_parquet(ROOT / "research/historical_trends/data/games_cfb.parquet")
g = g[g.season >= 2021].copy()
n_all = len(g)
g["has_line"] = g.spread.notna() & g.hs.notna() & g.as_.notna()
cov = g.groupby("season").agg(n=("gid", "size"), with_close=("has_line", "sum"), dmax=("date", "max"))
cov["dmax"] = cov.dmax.astype(str)
g["bowl"] = 0
g.loc[(g.src == "espn") & (g.post == 1), "bowl"] = 1
g.loc[(g.season == 2021) & (g.date >= "2021-12-15"), "bowl"] = 1

# team rows
h = pd.DataFrame(dict(gid=g.gid, season=g.season, date=g.date, team=g.home, opp=g.away, pts=g.hs, opts=g.as_,
                      spr=g.spread, home=1 - g.neutral, neutral=g.neutral, bowl=g.bowl, has_line=g.has_line))
a = pd.DataFrame(dict(gid=g.gid, season=g.season, date=g.date, team=g.away, opp=g.home, pts=g.as_, opts=g.hs,
                      spr=-g.spread, home=0, neutral=g.neutral, bowl=g.bowl, has_line=g.has_line))
t = pd.concat([h, a], ignore_index=True).sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
t["su_loss"] = (t.pts < t.opts).astype(float)
t["atsm"] = t.pts - t.opts + t.spr
t["ats_loss"] = np.where(t.atsm.isna() | (t.atsm == 0), np.nan, (t.atsm < 0).astype(float))
grp = t.groupby(["season", "team"])
t["prev_su_loss"] = grp.su_loss.shift(1)
t["prev_ats_loss"] = grp.ats_loss.shift(1)
t["l3"] = grp.su_loss.transform(lambda s: s.shift(1).rolling(3, min_periods=3).sum())
t["abs_spread"] = t.spr.abs()
t["is_fav"] = (t.spr < 0).astype(int)
t["oos"] = (t.season >= 2025).astype(int)
t = t[t.has_line & (t.atsm != 0)].copy()  # pushes + missing excluded

def discordant(state_col, treat_fn):
    s = t[["gid", "team", state_col, "atsm", "season", "bowl", "oos", "home", "abs_spread"]].dropna(subset=[state_col])
    s = s.assign(tr=treat_fn(s[state_col]).astype(int))
    c = s.groupby("gid").tr.agg(["sum", "size"])
    keep = c[(c["size"] == 2) & (c["sum"] == 1)].index
    d = s[s.gid.isin(keep) & (s.tr == 1)].copy()
    d["cover"] = (d.atsm > 0).astype(float)
    return d

def boot(x, B=B):
    x = np.asarray(x, float)
    if len(x) < 2:
        return [None, None]
    idx = rng.integers(0, len(x), (B, len(x)))
    m = x[idx].mean(1)
    return [round(float(np.percentile(m, 2.5)), 4), round(float(np.percentile(m, 97.5)), 4)]

def season_boot(d, col):
    seasons = d.season.unique()
    if len(seasons) < 2:
        return [None, None]
    by = {s: d[d.season == s][col].values for s in seasons}
    ms = []
    for _ in range(2000):
        pick = rng.choice(seasons, len(seasons))
        v = np.concatenate([by[s] for s in pick]); ms.append(v.mean())
    return [round(float(np.percentile(ms, 2.5)), 4), round(float(np.percentile(ms, 97.5)), 4)]

def summ(d):
    if len(d) == 0:
        return dict(n=0)
    return dict(n=int(len(d)), cover=round(float(d.cover.mean()), 4), cover_ci_game=boot(d.cover),
                cover_ci_season=season_boot(d, "cover"), ats_margin=round(float(d.atsm.mean()), 3),
                ats_ci_game=boot(d.atsm), ats_ci_season=season_boot(d, "atsm"),
                treated_home_share=round(float(d.home.mean()), 3), mean_abs_spread=round(float(d.abs_spread.mean()), 2),
                by_season={int(k): dict(n=int(len(v)), cover=round(float(v.cover.mean()), 4)) for k, v in d.groupby("season")})

cells = {
    "H1_prev_SU_loss": discordant("prev_su_loss", lambda x: x == 1),
    "H2_prev_ATS_loss": discordant("prev_ats_loss", lambda x: x == 1),
    "H3_last3_SU_losses_ge2": discordant("l3", lambda x: x >= 2),
}
cells["H4_bowl_prev_SU_loss"] = cells["H1_prev_SU_loss"][cells["H1_prev_SU_loss"].bowl == 1]
res = {}
for k, d in cells.items():
    res[k] = dict(train=summ(d[d.oos == 0]), oos=summ(d[d.oos == 1]), all=summ(d))
n_bowl = res["H4_bowl_prev_SU_loss"]["all"].get("n", 0)
res["H4_bowl_prev_SU_loss"]["label"] = "TOO SHORT" if n_bowl < 100 else "ok"

# regression with controls, team rows, game-clustered bootstrap
r = t.dropna(subset=["prev_su_loss"]).copy()
r["loss_x_bowl"] = r.prev_su_loss * r.bowl
X_cols = ["prev_su_loss", "home", "neutral", "abs_spread", "is_fav", "loss_x_bowl"]
def ols(df):
    X = np.column_stack([np.ones(len(df))] + [df[c].values.astype(float) for c in X_cols]); y = df.atsm.values
    return np.linalg.lstsq(X, y, rcond=None)[0]
reg = {}
for name, df in [("train", r[r.oos == 0]), ("oos", r[r.oos == 1])]:
    beta = ols(df)
    gids = df.gid.unique(); rows = {gg: ix for gg, ix in df.groupby("gid").indices.items()}
    arr = df.reset_index(drop=True)
    rows = arr.groupby("gid").indices
    bs = []
    for _ in range(1000):
        pick = rng.choice(gids, len(gids))
        ix = np.concatenate([rows[p] for p in pick]); bs.append(ols(arr.iloc[ix]))
    bs = np.array(bs)
    reg[name] = dict(n_team_rows=int(len(df)), n_games=int(len(gids)),
                     coef={c: dict(b=round(float(beta[i + 1]), 3), ci=[round(float(np.percentile(bs[:, i + 1], 2.5)), 3),
                                                                     round(float(np.percentile(bs[:, i + 1], 97.5)), 3)])
                           for i, c in enumerate(X_cols)})

h1 = res["H1_prev_SU_loss"]
if h1["oos"].get("n", 0) < 200:
    verdict = "NO-DATA"
elif h1["train"]["cover_ci_game"][0] > 0.5 and h1["oos"]["cover"] > BE:
    verdict = "LEAD (needs prereg)"
else:
    verdict = "KILL"
out = dict(exp=76, scout="scout-2026-12-01-119", rows_2021plus=n_all, coverage=cov.reset_index().to_dict("records"),
           break_even=BE, cells_looked_at=16, results=res, regression=reg, verdict=verdict,
           notes="2022 file stops 2022-11-15; 2026 stops 2026-11-21; bowls only 2021,2023-2025.")
OUT.write_text(json.dumps(out, indent=1, default=str))
print(json.dumps(out, indent=1, default=str))
