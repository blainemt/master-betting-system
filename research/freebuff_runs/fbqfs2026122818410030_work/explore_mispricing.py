#!/usr/bin/env python3
"""Explore systematic period-vs-full-game-line mispricing:
- realized 1H/1Q team scores in 2026-27 window vs full-game lines
- Kalshi implied 1H team-total median vs full-game-implied model line
- validate Kalshi y vs game_lines.db period scores
"""
import glob, json, sqlite3, sys
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy import stats

ROOT = "/workspace/master-betting"
ET = ZoneInfo("America/New_York")
sys.path.insert(0, f"{ROOT}/research/freebuff_runs/master_audit_work")
import period_loader as PL

cg = pd.read_parquet(f"{ROOT}/research/freebuff_runs/matchup_rating_work/consensus_games.parquet")
cg = cg[cg["sport"] == "NBA"].copy()

# ---- realized 2026-27 window period scores from game_lines.db (read-only) ----
con = sqlite3.connect(f"file:{ROOT}/data/game_lines.db?mode=ro", uri=True)
con.execute("PRAGMA query_only=ON")
cur = con.cursor()
q = """
select ge.game_date, ge.home, ge.away, gr.home_score, gr.away_score,
       gr.h1_home, gr.h1_away, gr.period_scores_json
from game_events ge join game_results gr on gr.event_key = ge.event_key
where ge.sport='NBA' and ge.game_date >= '2026-10-01' and ge.game_date <= '2026-12-26'
  and gr.h1_home is not null
"""
real = pd.DataFrame(cur.execute(q).fetchall(),
                    columns=["game_date", "home_name", "away_name", "home_score", "away_score",
                             "h1_home", "h1_away", "period_scores_json"])
con.close()
print("real NBA games in db (Oct21-Dec26):", len(real), real["game_date"].min(), real["game_date"].max())
# map team name -> code via consensus home_team/away_team names
name2code = {}
for r in cg.itertuples(index=False):
    name2code[r.home_team] = r.home_code
    name2code[r.away_team] = r.away_code
real["home_code"] = real["home_name"].map(name2code)
real["away_code"] = real["away_name"].map(name2code)
print("unmapped names:", real[real["home_code"].isna()]["home_name"].unique()[:5])
print("real h1 period_scores sample:", real[["home_code", "away_code", "h1_home", "h1_away", "period_scores_json"]].head(3).to_dict("records"))
# compute q1 from period json
def parse_per(js, side, idx):
    try:
        d = json.loads(js)
        return float(d[side][idx])
    except Exception:
        return np.nan
real["q1_home"] = [parse_per(x, "home", 0) for x in real["period_scores_json"]]
real["q1_away"] = [parse_per(x, "away", 0) for x in real["period_scores_json"]]
print("real q1 parsed:", real["q1_home"].notna().sum(), "/", len(real))
real["et_date"] = real["game_date"]
real = real.merge(cg[cg["et_date"] >= "2026-10-01"][["et_date", "home_code", "away_code",
                                                     "close_total", "close_home_spread",
                                                     "open_total", "open_home_spread"]],
                  on=["et_date", "home_code", "away_code"], how="left")
print("real merged consensus:", real["close_total"].notna().sum(), "/", len(real))
real["win"] = real["et_date"] >= "2026-11-06"
# long team rows
tr = []
for r in real.itertuples(index=False):
    for side in ["home", "away"]:
        score_h1 = getattr(r, f"h1_{side}")
        score_q1 = getattr(r, f"q1_{side}")
        fg = ((r.close_total - r.close_home_spread) / 2 if side == "home"
              else (r.close_total + r.close_home_spread) / 2)
        tr.append(dict(et_date=r.et_date, win=r.win, side=side,
                       team=getattr(r, f"{side}_code"), h1=score_h1, q1=score_q1,
                       fg_team_total=fg, close_total=r.close_total, spread=r.close_home_spread))
team = pd.DataFrame(tr).dropna(subset=["fg_team_total"])
print("team rows", len(team), "window", team["win"].sum())

# model fits
# 1H model from 2025-26 slim (reuse previous coeffs; quick recompute)
def fit_from_csv_like(x, y):
    b, a = np.polyfit(x, y, 1)
    return a, b, (y - a - b * x).std(ddof=1)

# 1H fit on 2025-26 slim
srows = []
for f in glob.glob(f"{ROOT}/data/nba_factors/summary_slim/*.json"):
    d = json.load(open(f))
    date = d.get("date")
    if not date: continue
    et = pd.to_datetime(date, utc=True).tz_convert(ET).strftime("%Y-%m-%d")
    cs = d.get("competitors", [])
    if len(cs) != 2: continue
    for c in cs:
        vals = []
        for v in (c.get("linescores") or []):
            try: vals.append(float(v.get("displayValue")))
            except Exception: pass
        if len(vals) >= 2:
            srows.append(dict(et_date=et, gid=d.get("id"), abbr=str(c.get("abbr")).upper(),
                              home=1 if c.get("homeAway") == "home" else 0, h1=sum(vals[:2])))
slim = pd.DataFrame(srows)
slim = slim[(slim["et_date"] >= "2025-10-01") & (slim["et_date"] <= "2026-04-30")]
smap = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
slim["code"] = slim["abbr"].map(lambda x: smap.get(x, x))
pairs = []
for gid, g in slim.groupby("gid"):
    if len(g) != 2: continue
    hh = g[g["home"] == 1]; aa = g[g["home"] == 0]
    if len(hh) == 1 and len(aa) == 1:
        pairs.append(dict(gid=gid, et_date=hh.iloc[0]["et_date"], home_code=hh.iloc[0]["code"], away_code=aa.iloc[0]["code"]))
pg = pd.DataFrame(pairs)
m2 = slim.merge(pg.drop(columns=["et_date"]), on="gid", how="inner")
m2 = m2.merge(cg[cg["et_date"] >= "2025-10-01"][["et_date", "home_code", "away_code", "close_total", "close_home_spread"]],
              on=["et_date", "home_code", "away_code"], how="left")
m2 = m2[m2["close_total"].notna()].copy()
m2["fg"] = np.where(m2["code"] == m2["home_code"],
                    (m2["close_total"] - m2["close_home_spread"]) / 2,
                    (m2["close_total"] + m2["close_home_spread"]) / 2)
a_h, b_h, sig_h = fit_from_csv_like(m2["fg"].to_numpy(float), m2["h1"].to_numpy(float))
print(f"1H 2025-26 model a={a_h:.3f} b={b_h:.3f} sig={sig_h:.3f}")
# realized residuals in 2025-26 fit sample and 2026-27 window/prewindow
m2["res"] = m2["h1"] - (a_h + b_h * m2["fg"])
print("2025-26 fit residual mean", m2["res"].mean(), "fixed0.5 bias", (m2["h1"] - 0.5 * m2["fg"]).mean())
for lab, g in [("2026-27 prewindow (<11-06)", team[(~team["win"])]),
               ("2026-27 window (11-06..12-26)", team[team["win"]]),
               ("all 2026-27", team)]:
    if len(g) == 0: continue
    res = g["h1"] - (a_h + b_h * g["fg_team_total"])
    r0 = g["h1"] - 0.5 * g["fg_team_total"]
    se = res.std(ddof=1) / np.sqrt(len(res))
    print(f"{lab}: n={len(g)} mean_res_model={res.mean():+.3f} se={se:.3f} t={res.mean()/se:+.2f} "
          f"fixed0.5_bias={r0.mean():+.3f} sigma={res.std(ddof=1):.2f}")
    # q1
    r1 = g["q1"] - 0.25 * g["fg_team_total"]
    print(f"   q1 fixed0.25 bias={r1.mean():+.3f} sigma={(g['q1']-0.25*g['fg_team_total']).std(ddof=1):.2f}")

# ---- Kalshi implied 1H team-total median vs full-game-implied lines ----
df = PL.load_period_panel()
df = df[(df["sport"] == "NBA") & (df["period"] == "1H") & (df["mtype"] == "TEAMTOTAL") &
        (df["et_date"] <= "2026-12-26") & (~df["et_date"].isin(["2026-11-28", "2026-11-29"]))].copy()
df["slate_date"] = pd.to_datetime(df["tip_ts"], unit="s", utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
df = df[(df["spread"] <= 0.05) & df["strike"].notna()].copy()
ev_teams = (df[df["team"].notna() & (df["team"] != "TIE")].groupby("game_key")["team"]
            .apply(lambda s: tuple(sorted(set(s)))).to_dict())
gm = df[["game_key", "slate_date"]].drop_duplicates("game_key").copy()
gm["pair"] = gm["game_key"].map(ev_teams)
cg["pair"] = [tuple(sorted((h, a))) for h, a in zip(cg["home_code"], cg["away_code"])]
cgw = cg[(cg["et_date"] >= "2026-11-06") & (cg["et_date"] <= "2026-12-26")].copy()
gm = gm.merge(cgw[["et_date", "pair", "home_code", "away_code", "close_total", "close_home_spread",
                    "open_total", "open_home_spread"]], left_on=["slate_date", "pair"],
              right_on=["et_date", "pair"], how="left")
df = df.merge(gm.drop(columns=["et_date", "pair", "slate_date"]), on="game_key", how="left")
df["is_home"] = df["team"] == df["home_code"]
df["fg_team_total"] = np.where(df["is_home"],
                                (df["close_total"] - df["close_home_spread"]) / 2,
                                (df["close_total"] + df["close_home_spread"]) / 2)
df["fg_open_tt"] = np.where(df["is_home"],
                             (df["open_total"] - df["open_home_spread"]) / 2,
                             (df["open_total"] + df["open_home_spread"]) / 2)
df["mid"] = (df["bid"] + df["ask"]) / 2
# implied median per team-game ladder: interpolate strike where mid crosses 0.5
med_rows = []
for (gk, team), g in df.groupby(["game_key", "team"]):
    g = g.sort_values("strike")
    strikes = g["strike"].to_numpy(float)
    mids = g["mid"].to_numpy(float)
    # find crossing between adjacent strikes (mid decreasing)
    med = np.nan
    for i in range(len(g) - 1):
        if (mids[i] - 0.5) * (mids[i + 1] - 0.5) <= 0 and mids[i] != mids[i + 1]:
            med = strikes[i] + (0.5 - mids[i]) * (strikes[i + 1] - strikes[i]) / (mids[i + 1] - mids[i])
            break
    if np.isnan(med):
        # fallback closest mid
        if len(g):
            med = strikes[np.argmin(np.abs(mids - 0.5))]
    med_rows.append(dict(game_key=gk, team=team, slate_date=g["slate_date"].iloc[0],
                         k_median=med, fg_team_total=g["fg_team_total"].iloc[0],
                         fg_open_tt=g["fg_open_tt"].iloc[0], n_ladder=len(g)))
km = pd.DataFrame(med_rows)
km["model_mu"] = a_h + b_h * km["fg_team_total"]
km["half_fg"] = 0.5 * km["fg_team_total"]
for col in ["half_fg", "model_mu"]:
    d = km["k_median"] - km[col]
    se = d.std(ddof=1) / np.sqrt(d.notna().sum())
    print(f"Kalshi median - {col}: n={d.notna().sum()} mean={d.mean():+.3f} median={d.median():+.3f} se={se:.3f} t={d.mean()/se:+.2f}")
# regress k_median on fg
b, a = np.polyfit(km["fg_team_total"], km["k_median"], 1)
print(f"Kalshi median line regression: a={a:.3f} b={b:.3f} (naive 0.5, model {a_h:.2f}+{b_h:.3f})")
# by high/low full-game team total terciles
km["t_q"] = pd.qcut(km["fg_team_total"], 3, labels=["low", "mid", "high"])
print(km.groupby("t_q", observed=True).apply(lambda g: pd.Series(dict(
    n=len(g), k_med=g["k_median"].mean(), half_fg=g["half_fg"].mean(), model_mu=g["model_mu"].mean(),
    k_minus_model=(g["k_median"] - g["model_mu"]).mean()))).to_string())
km.to_csv(f"{ROOT}/research/freebuff_runs/fbqfs2026122818410030_work/km_tmp.csv", index=False)
