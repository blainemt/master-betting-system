#!/usr/bin/env python3
"""FBQ-AC1229-1 prep: build compact read-only input panels for the blowout-regime
mixture study. Reads shared derived files + read-only SQLite (game_lines.db) only.
Writes only inside research/freebuff_runs/fbq_ac1229_1_work/inputs/.
"""
import glob
import json
import math
import os
import pickle
import re
import sqlite3
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import ndtr

BASE = Path("/workspace/master-betting")
RUNS = BASE / "research/freebuff_runs"
WORK = RUNS / "fbq_ac1229_1_work"
INP = WORK / "inputs"
INP.mkdir(parents=True, exist_ok=True)

TOL_STRIP = {"jr", "sr", "ii", "iii", "iv", "v"}


def norm_key(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    toks = [t for t in s.split() if t not in TOL_STRIP]
    return "".join(toks)


def nhl_key(full):
    """First initial + remaining name tokens joined (matches raw box initials)."""
    s = unicodedata.normalize("NFKD", str(full)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z ]", " ", s)
    toks = [t for t in s.split() if t not in TOL_STRIP]
    if not toks:
        return ""
    return toks[0][0] + "".join(toks[1:])


def parse_toi(x):
    try:
        s = str(x)
        if ":" in s:
            mm, ss = s.split(":")[:2]
            return float(mm) + float(ss) / 60.0
        return float(s)
    except Exception:
        return 0.0


audit = {}

# =====================================================================
# 1) NBA box scores (multi-season, causal prior source)
# =====================================================================
bc = pd.read_parquet(
    RUNS / "fbq795_work/box_compact.parquet",
    columns=["season_label", "date_et", "gid", "pid", "team", "starter", "dnp",
             "min", "pts", "reb", "ast", "tpm", "nn"],
)
bc["key"] = bc["nn"].map(norm_key)
bc["date_et"] = bc["date_et"].astype(str)
bx = pd.read_parquet(
    RUNS / "fbq938_work/box.parquet",
    columns=["gid", "pid", "player_name", "team", "date_et", "season_label",
             "starter", "box_min", "pts", "reb", "ast", "t3p"],
)
bx["key"] = bx["player_name"].map(norm_key)
bx["date_et"] = bx["date_et"].astype(str)
bx = bx[bx["season_label"] != "2026-27"]
bx27 = pd.read_parquet(
    RUNS / "fbq938_work/box.parquet",
    columns=["gid", "pid", "player_name", "team", "date_et", "season_label",
             "starter", "box_min", "pts", "reb", "ast", "t3p"],
)
bx27["key"] = bx27["player_name"].map(norm_key)
bx27["date_et"] = bx27["date_et"].astype(str)
bx27 = bx27[bx27["season_label"] == "2026-27"]
have = set(zip(bc["gid"].astype(str), bc["key"]))
add = bx27[~pd.Series(list(zip(bx27["gid"].astype(str), bx27["key"])), index=bx27.index).isin(have)].copy()
add = add.rename(columns={"box_min": "min", "t3p": "tpm"})
add["dnp"] = 0
add["source"] = "box938"
base = bc.copy()
base["source"] = "compact"
common = ["season_label", "date_et", "gid", "pid", "team", "starter", "dnp", "min", "pts", "reb", "ast", "tpm", "key", "source"]
nba_box = pd.concat([base[common], add[common]], ignore_index=True)
nba_box["gid"] = nba_box["gid"].astype(str)
nba_box["pid"] = nba_box["pid"].astype(str)
nba_box = nba_box.sort_values(["key", "date_et", "gid"]).reset_index(drop=True)
nba_box.to_parquet(INP / "nba_box.parquet", index=False)
audit["nba_box"] = {
    "rows": int(len(nba_box)), "games": int(nba_box.gid.nunique()),
    "seasons": {str(k): int(v) for k, v in nba_box.season_label.value_counts().sort_index().items()},
    "date_min": str(nba_box.date_et.min()), "date_max": str(nba_box.date_et.max()),
    "extra_box938_rows": int(len(add)),
}

# =====================================================================
# 2) NBA game lines (margin distribution fitting + F3 spread/total)
# =====================================================================
espn = pd.read_parquet(RUNS / "fbq_ac1228_3_work/inputs/espn_game_lines.parquet")
espn["gid"] = espn["gid"].astype(str)
espn["slate_date"] = espn["slate_date"].astype(str)
nba_gl = espn[["season", "gid", "slate_date", "home_team", "away_team",
               "home_score", "away_score", "home_spread", "total"]].copy()
nba_gl.to_parquet(INP / "nba_game_lines.parquet", index=False)
audit["nba_game_lines"] = {"rows": int(len(nba_gl)), "seasons": {str(k): int(v) for k, v in nba_gl.season.value_counts().sort_index().items()}}

# F3 2026 NBA game lines: _fg_lines_2026 (derived) + game_lines.db Dec-27 read-only
fl = pickle.load(open(RUNS / "fbq_fs_20261228_0809_0006_work/_fg_lines_2026.pkl", "rb"))
fl["et_date"] = fl["et_date"].astype(str)
code_map = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
name_to_code = {}
for r in fl.itertuples():
    ha = code_map.get(str(r.home_abbr), str(r.home_abbr))
    aa = code_map.get(str(r.away_abbr), str(r.away_abbr))
    name_to_code[str(r.home_team)] = ha
    name_to_code[str(r.away_team)] = aa
fl["hcode"] = fl["home_abbr"].map(lambda x: code_map.get(str(x), str(x)))
fl["acode"] = fl["away_abbr"].map(lambda x: code_map.get(str(x), str(x)))
fl["pair"] = [tuple(sorted([h, a])) for h, a in zip(fl["hcode"], fl["acode"])]
fl2 = fl.groupby(["et_date", "pair"], as_index=False).agg(
    home_spread=("spread_home", "median"), total=("total_med", "median"))
fl2["line_src"] = "fg_lines_2026"

# Dec 27 from game_lines.db read-only (NBA 2026)
con = sqlite3.connect("file:/workspace/master-betting/data/game_lines.db?mode=ro", uri=True)
q = """SELECT game_date, event_key, home, away, market, AVG(line) AS line
FROM game_lines WHERE sport='NBA' AND season=2026 AND market IN ('spread','total')
AND game_date='2026-12-27'
GROUP BY game_date, event_key, home, away, market"""
d27 = pd.read_sql(q, con)
con.close()
d27["hcode"] = d27["home"].map(name_to_code)
d27["acode"] = d27["away"].map(name_to_code)
d27["pair"] = [tuple(sorted([h, a])) if pd.notna(h) and pd.notna(a) else None
               for h, a in zip(d27["hcode"], d27["acode"])]
piv = d27.pivot_table(index=["game_date", "pair"], columns="market", values="line", aggfunc="median").reset_index()
piv = piv.rename(columns={"game_date": "et_date", "spread": "home_spread", "total": "total"})
if "total" not in piv.columns:
    piv["total"] = np.nan
piv["line_src"] = "game_lines_db_dec27"
f3_lines_nba = pd.concat([fl2[["et_date", "pair", "home_spread", "total", "line_src"]],
                          piv[["et_date", "pair", "home_spread", "total", "line_src"]]], ignore_index=True)
f3_lines_nba = f3_lines_nba.drop_duplicates(["et_date", "pair"], keep="last")
f3_lines_nba.to_parquet(INP / "nba_f3_game_lines.parquet", index=False)
audit["nba_f3_game_lines"] = {
    "rows": int(len(f3_lines_nba)), "date_min": str(f3_lines_nba.et_date.min()),
    "date_max": str(f3_lines_nba.et_date.max()),
    "dec27_rows": int((f3_lines_nba.et_date == "2026-12-27").sum()),
}

# =====================================================================
# 3) NBA historical consensus_main legs (real-vig, no synthetic fair)
# =====================================================================
import duckdb
con = duckdb.connect()
con.execute("SET memory_limit='350MB'; SET threads=1;")
con.execute(f"""
COPY (
  SELECT sport, season, date, gid, player_key, market, side, line, ask, fair, hit,
         f_z, f_min_mean, f_min_sd, f_pct_min24, f_n_prior, f_blowout, f_blowout_rate
  FROM read_parquet('{BASE}/research/compute_lanes_gb175/inputs/fs_parlay_legs.parquet')
  WHERE sport='NBA' AND price_source='consensus_main'
) TO '{INP}/nba_hist_raw.parquet' (FORMAT PARQUET)
""")
con.close()
h = pd.read_parquet(INP / "nba_hist_raw.parquet")
os.remove(INP / "nba_hist_raw.parquet")
h["gid"] = h["gid"].astype(str)
h["date"] = h["date"].astype(str)
h["key"] = h["player_key"].map(norm_key)
h["side"] = h["side"].astype(str).str.lower()
# raw model_p = existing raw z-model (side-aware)
z = pd.to_numeric(h["f_z"], errors="coerce")
p_yes = ndtr(z)
h["raw_model_p"] = np.where(h["side"] == "yes", p_yes, 1.0 - p_yes)
h = h.merge(nba_gl[["gid", "home_spread", "total"]], on="gid", how="left")
audit["nba_hist"] = {
    "rows": int(len(h)), "f_z_nonnull": int(h.raw_model_p.notna().sum()),
    "line_match": float(h.home_spread.notna().mean()),
    "dates": int(h.date.nunique()), "games": int(h.gid.nunique()),
    "seasons": {str(k): int(v) for k, v in h.season.value_counts().sort_index().items()},
    "translated_main_fair_rows": 0,
}
h.to_parquet(INP / "nba_hist_legs.parquet", index=False)

# =====================================================================
# 4) F3 NBA legs (real Kalshi asks, ET slate_date)
# =====================================================================
f3 = pd.read_parquet(RUNS / "fbq880_work/f3_panel.parquet")
n3 = f3[f3.sport == "NBA"].copy()
n3["key"] = n3["entity"].map(norm_key)
n3["date"] = n3["slate_date"].astype(str)
n3["side"] = n3["side"].astype(str).str.lower()
mmap = {"prop_points": "pts", "prop_rebounds": "reb", "prop_assists": "ast", "prop_threes": "tpm"}
n3["market"] = n3["market_type"].map(mmap)
n3["pair"] = [tuple(sorted([str(k).split("|")[1][7:10], str(k).split("|")[1][10:13]])) for k in n3["game_key"]]
n3 = n3.merge(f3_lines_nba, left_on=["date", "pair"], right_on=["et_date", "pair"], how="left")
n3 = n3.rename(columns={"home_spread": "home_spread", "total": "total"})
audit["nba_f3"] = {
    "rows": int(len(n3)), "dates": int(n3.date.nunique()), "games": int(n3.game_key.nunique()),
    "date_min": str(n3.date.min()), "date_max": str(n3.date.max()),
    "line_match": float(n3.home_spread.notna().mean()),
    "ask_band_35_95": int(((n3.ask >= 0.35) & (n3.ask <= 0.95)).sum()),
    "series": {str(k): int(v) for k, v in n3.series.value_counts().items()},
    "coverage_gate_15_dates_23k_legs": bool(n3.date.nunique() >= 15 and len(n3) >= 23000),
}
keep = ["date", "game_id", "game_key", "ticker", "entity", "key", "team", "series",
        "market", "market_type", "line", "side", "ask", "bid", "mid", "model_p",
        "model_p_raw", "hit", "minutes_to_tip", "result", "home_spread", "total", "line_src", "pair"]
n3[keep].to_parquet(INP / "nba_f3_legs.parquet", index=False)

# =====================================================================
# 5) NHL multi-season box / panel (causal prior source + training rows)
# =====================================================================
pn = pd.read_parquet(
    RUNS / "fs_nhl_work/panel.parquet",
    columns=["gid", "pid", "date_et", "season", "team", "opp", "home",
             "cur_toi", "y_points", "y_goals", "y_assists"],
)
pn["gid"] = pn["gid"].astype(str)
pn["pid"] = pn["pid"].astype(str)
pn["date_et"] = pn["date_et"].astype(str)
pn["season"] = pn["season"].astype(str)

# Parse raw NHL boxes (2026-27) with UTC -> America/New_York ET date conversion
raw_rows = []
raw_games = []
for f in sorted(glob.glob(str(BASE / "data/raw/nhl_box/*.json"))):
    try:
        dj = json.load(open(f))
    except Exception:
        continue
    gid = str(dj.get("id"))
    st = dj.get("startTimeUTC")
    if not st:
        continue
    et_date = str(pd.to_datetime(st, utc=True).tz_convert("America/New_York").date())
    if et_date < "2026-10-01":
        continue
    away = dj.get("awayTeam") or {}
    home = dj.get("homeTeam") or {}
    raw_games.append({
        "gid": gid, "date_et": et_date,
        "away": str(away.get("abbrev")), "home": str(home.get("abbrev")),
        "away_score": away.get("score"), "home_score": home.get("score"),
    })
    pbg = dj.get("playerByGameStats") or {}
    for side in ["awayTeam", "homeTeam"]:
        tm = str((dj.get(side) or {}).get("abbrev"))
        grp = pbg.get(side) or {}
        for pos in ["forwards", "defense", "goalies"]:
            for p in grp.get(pos, []) or []:
                nm = p.get("name") or {}
                disp = nm.get("default") if isinstance(nm, dict) else str(nm)
                raw_rows.append({
                    "gid": gid, "date_et": et_date, "team": tm,
                    "pid": str(p.get("playerId")), "disp": disp,
                    "key": nhl_key(disp),
                    "cur_toi": parse_toi(p.get("toi")),
                    "y_points": float(p.get("points") or 0),
                    "y_goals": float(p.get("goals") or 0),
                    "y_assists": float(p.get("assists") or 0),
                })
raw_box = pd.DataFrame(raw_rows)
raw_games = pd.DataFrame(raw_games).drop_duplicates("gid")
raw_box.to_parquet(INP / "nhl_raw_2026_box.parquet", index=False)
raw_games.to_parquet(INP / "nhl_raw_2026_games.parquet", index=False)

# extend panel 2026-27 with raw rows through Dec 28 where missing
raw_box["season"] = "2026-27"
raw_box["opp"] = None
raw_box["home"] = np.nan
key_pn = set(zip(pn["gid"], pn["pid"]))
mask = ~pd.Series(list(zip(raw_box["gid"], raw_box["pid"])), index=raw_box.index).isin(key_pn)
add_nhl = raw_box.loc[mask, ["gid", "pid", "date_et", "season", "team", "opp", "home",
                             "cur_toi", "y_points", "y_goals", "y_assists"]].copy()
# keep only regular season 2026-27 dates (Oct 15+) from panel as well
pn27 = pn[pn.season == "2026-27"]
pn_keep = pn[(pn.season != "2026-27") | (pn.date_et >= "2026-10-15")].copy()
nhl_box = pd.concat([pn_keep, add_nhl], ignore_index=True)
nhl_box = nhl_box.drop_duplicates(["gid", "pid"], keep="first")
nhl_box = nhl_box.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
nhl_box.to_parquet(INP / "nhl_box.parquet", index=False)

# NHL realized game scores/margins for training seasons
ng = pd.read_parquet(BASE / "research/runpod_gpu/batch19_build/data/nhl_games.parquet",
                     columns=["gid", "date", "away_score", "home_score"])
ng["gid"] = ng["gid"].astype(str)
ng["date"] = ng["date"].astype(str)
ng["abs_margin"] = (ng["home_score"] - ng["away_score"]).abs()
ng = ng.drop_duplicates("gid")
audit["nhl_box"] = {
    "rows": int(len(nhl_box)), "pids": int(nhl_box.pid.nunique()),
    "seasons": {str(k): int(v) for k, v in nhl_box.season.value_counts().sort_index().items()},
    "date_min": str(nhl_box.date_et.min()), "date_max": str(nhl_box.date_et.max()),
    "raw_box_rows": int(len(raw_box)), "raw_box_dates": int(raw_box.date_et.nunique()),
}
# historical game lines for NHL margin-distribution fit
hg = pd.read_parquet(
    RUNS / "fbq_gfat_alt_totals_work/hist_games.parquet",
    columns=["gid", "date", "season", "margin", "close_p_ml", "close_tot"],
)
hg["gid"] = hg["gid"].astype(str)
hg["date"] = hg["date"].astype(str)
hg = hg.drop_duplicates("gid")
hg_s = hg[hg.season.isin(["2023-24", "2024-25", "2025-26"])].copy()
hg_s = hg_s.merge(ng[["gid", "abs_margin"]], on="gid", how="left")
hg_s.to_parquet(INP / "nhl_game_lines_hist.parquet", index=False)
audit["nhl_game_lines_hist"] = {
    "rows": int(len(hg_s)), "seasons": {str(k): int(v) for k, v in hg_s.season.value_counts().sort_index().items()},
    "close_p_ml_nonnull": float(hg_s.close_p_ml.notna().mean()),
}

# =====================================================================
# 6) NHL historical props (fs_nhl_work contracts, real-vig book asks)
# =====================================================================
cl = pd.read_parquet(
    RUNS / "fs_nhl_work/contracts_lines.parquet",
    columns=["event_id", "market", "player", "line", "gid", "pid", "date",
             "slate_date_et", "season", "actual", "y_over", "y_no", "books",
             "fair_yes", "fair_no", "ask_yes", "ask_no"],
)
cl = cl[(cl.market == "player_points") & (cl.season.isin(["2023-24", "2024-25", "2025-26"]))].copy()
cl["gid"] = cl["gid"].astype(str)
cl["pid"] = cl["pid"].astype(str)
cl["date"] = cl["slate_date_et"].astype(str)
rows_yes = cl[["season", "date", "gid", "pid", "player", "market", "line", "y_over", "y_no",
               "ask_yes", "ask_no", "fair_yes", "fair_no", "books"]].copy()
rows_yes["side"] = "yes"
rows_yes["ask"] = rows_yes["ask_yes"]
rows_yes["fair"] = rows_yes["fair_yes"]
rows_yes["hit"] = rows_yes["y_over"]
rows_no = rows_yes.copy()
rows_no["side"] = "no"
rows_no["ask"] = rows_yes["ask_no"]
rows_no["fair"] = rows_yes["fair_no"]
rows_no["hit"] = rows_yes["y_no"]
nh = pd.concat([rows_yes, rows_no], ignore_index=True)
nh["pid"] = nh["pid"].astype(str)
nh = nh.merge(hg_s[["gid", "close_p_ml", "close_tot", "abs_margin"]], on="gid", how="left")
audit["nhl_hist"] = {
    "rows": int(len(nh)), "lines": int(len(cl)), "dates": int(nh.date.nunique()),
    "games": int(nh.gid.nunique()),
    "seasons": {str(k): int(v) for k, v in nh.season.value_counts().sort_index().items()},
    "line_match": float(nh.close_p_ml.notna().mean()),
    "ask_nonnull": float(nh.ask.notna().mean()),
    "price_source": "fs_nhl_work/contracts_lines real-vig book asks (separate from F3 Kalshi asks)",
}
nh[["season", "date", "gid", "pid", "player", "market", "line", "side", "ask", "fair",
    "hit", "books", "close_p_ml", "close_tot"]].to_parquet(INP / "nhl_hist_legs.parquet", index=False)

# =====================================================================
# 7) F3 NHL legs: pid/gid match + real Kalshi asks + moneyline/total lines
# =====================================================================
nh3 = f3[f3.sport == "NHL"].copy()
nh3["date"] = nh3["slate_date"].astype(str)
nh3["side"] = nh3["side"].astype(str).str.lower()
nh3["market"] = "points"
nh3["key"] = nh3["player"].map(nhl_key)
# raw box match
raw_map = raw_box[["gid", "date_et", "team", "pid", "key"]].drop_duplicates(["date_et", "team", "key"])
mm = nh3.merge(raw_map,
               left_on=["date", "team", "key"], right_on=["date_et", "team", "key"], how="left")
# f3_matched fallback
fm = pd.read_parquet(RUNS / "fs_nhl_work/f3_matched.parquet", columns=["ticker", "side", "gid", "pid"])
fm2 = fm.drop_duplicates(["ticker", "side"])
nh3 = nh3.merge(fm2.rename(columns={"gid": "gid_fm", "pid": "pid_fm"}), on=["ticker", "side"], how="left")
nh3["gid_raw"] = mm["gid"].values
nh3["pid_raw"] = mm["pid"].values
nh3["gid"] = nh3["gid_fm"].where(nh3["gid_fm"].notna(), nh3["gid_raw"])
nh3["pid"] = nh3["pid_fm"].where(nh3["pid_fm"].notna(), nh3["pid_raw"])

# NHL 2026 lines from game_lines.db read-only
con = sqlite3.connect("file:/workspace/master-betting/data/game_lines.db?mode=ro", uri=True)
q = """SELECT game_date, event_key, home, away, market, line, home_price, away_price
FROM game_lines WHERE sport='NHL' AND season=2026
AND market IN ('moneyline','total') AND game_date >= '2026-12-03' AND game_date <= '2026-12-27'"""
ln = pd.read_sql(q, con)
con.close()
ln["h"] = ln["home"].astype(str).str.upper()
ln["a"] = ln["away"].astype(str).str.upper()
ln["pair"] = [tuple(sorted([a, h])) for a, h in zip(ln["a"], ln["h"])]
ln["date"] = ln["game_date"].astype(str)


def am_to_prob(x):
    x = pd.to_numeric(x, errors="coerce")
    out = np.where(x >= 0, 100.0 / (x + 100.0), (-x) / ((-x) + 100.0))
    return out


ml = ln[ln.market == "moneyline"].copy()
ml["p_home_raw"] = am_to_prob(ml["home_price"])
ml["p_away_raw"] = am_to_prob(ml["away_price"])
ml["p_home"] = ml["p_home_raw"] / (ml["p_home_raw"] + ml["p_away_raw"])
ml_agg = ml.groupby(["date", "pair"], as_index=False)["p_home"].median()
tot = ln[ln.market == "total"].copy()
tot_agg = tot.groupby(["date", "pair"], as_index=False)["line"].median().rename(columns={"line": "total"})
f3_lines_nhl = ml_agg.merge(tot_agg, on=["date", "pair"], how="outer")
f3_lines_nhl.to_parquet(INP / "nhl_f3_game_lines.parquet", index=False)

# F3 NHL gid -> raw box game (date, pair)
rg = raw_games.copy()
rg["pair"] = [tuple(sorted([str(a), str(h)])) for a, h in zip(rg["away"], rg["home"])]
nh3 = nh3.merge(rg[["gid", "date_et", "pair"]].rename(columns={"date_et": "gdate"}),
                on="gid", how="left")
# line lookup by gid's date+pair (raw gid gives exact game)
nh3 = nh3.merge(f3_lines_nhl, left_on=["gdate", "pair"], right_on=["date", "pair"],
                how="left", suffixes=("", "_line"))
# if gid missing, try game_key-derived pair? keep as NaN for audit
audit["nhl_f3"] = {
    "rows": int(len(nh3)), "dates": int(nh3.date.nunique()), "games": int(nh3.game_key.nunique()),
    "date_min": str(nh3.date.min()), "date_max": str(nh3.date.max()),
    "pid_match": float(nh3.pid.notna().mean()), "gid_match": float(nh3.gid.notna().mean()),
    "line_match": float(nh3.p_home.notna().mean()),
    "ask_band_35_95": int(((nh3.ask >= 0.35) & (nh3.ask <= 0.95)).sum()),
    "model_p_nonnull": int(nh3.model_p.notna().sum()),
    "coverage_gate_15_dates_23k_legs": bool(nh3.date.nunique() >= 15 and len(nh3) >= 23000),
    "line_src": "game_lines.db 2026 NHL moneyline devig median + total median (read-only)",
}
keep = ["date", "game_id", "game_key", "ticker", "player", "key", "team", "series",
        "market", "market_type", "line", "side", "ask", "bid", "mid", "model_p",
        "model_p_raw", "hit", "minutes_to_tip", "result", "pid", "gid", "gdate",
        "p_home", "total", "pair"]
nh3[keep].to_parquet(INP / "nhl_f3_legs.parquet", index=False)

# =====================================================================
# 8) F3 coverage audit metadata
# =====================================================================
audit["f3_coverage"] = {
    "nba_rows": int(len(n3)), "nba_dates": int(n3.date.nunique()),
    "nba_games": int(n3.game_key.nunique()),
    "nba_range": [str(n3.date.min()), str(n3.date.max())],
    "nhl_rows": int(len(nh3)), "nhl_dates": int(nh3.date.nunique()),
    "nhl_games": int(nh3.game_key.nunique()),
    "nhl_range": [str(nh3.date.min()), str(nh3.date.max())],
    "quote_time_log_parquet_files": int(len(list((BASE / "research/model_continuous/quote_time_log/log").glob("*.parquet")))),
    "results_jsonl": str(BASE / "research/forward_tracker/results.jsonl"),
}
(WORK / "prep_audit.json").write_text(json.dumps(audit, indent=2))
print(json.dumps(audit, indent=2))
