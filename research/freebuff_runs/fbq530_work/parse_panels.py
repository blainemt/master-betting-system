#!/usr/bin/env python3
"""Parse FBQ-530 raw schedules + SBR closing odds into compact panels."""
import json, os, re
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
ET = ZoneInfo("America/New_York")

# ---------- teams ----------
teams = {t["id"]: t for t in json.load(open(os.path.join(RAW, "teams.json")))["teams"]}
# SBR shortName -> statsapi abbreviation
SBR2ABBR = {"CHW": "CWS", "ARI": "AZ", "OAK": "ATH", "WAS": "WSH"}
for k in ["ATL","BAL","BOS","CHC","CIN","CLE","COL","DET","HOU","KC","LAA","LAD","MIA","MIL","MIN","NYM","NYY","PHI","PIT","SD","SEA","SF","STL","TB","TEX","TOR","ATH","AZ"]:
    SBR2ABBR.setdefault(k, k)

def parse_wind(w):
    if not isinstance(w, str) or not w.strip():
        return np.nan, ""
    m = re.match(r"\s*(\d+)\s*mph,?\s*(.*)", w)
    if not m:
        return np.nan, w.strip()
    spd = float(m.group(1)); d = m.group(2).strip()
    return spd, d

def wind_out(d):
    dl = (d or "").lower()
    if "out" in dl: return 1.0
    if "in from" in dl or dl.startswith("in"): return -1.0
    if "l to r" in dl or "r to l" in dl: return 0.0
    if "none" in dl or "calm" in dl or dl == "": return 0.0
    if "varies" in dl: return 0.0
    return 0.0

# ---------- schedules ----------
rows = []
for y in (2023, 2024, 2025):
    d = json.load(open(os.path.join(RAW, f"sched_{y}.json")))
    for dt in d["dates"]:
        for g in dt["games"]:
            ht = g["teams"]["home"]; at = g["teams"]["away"]
            hid = ht["team"]["id"]; aid = at["team"]["id"]
            utc = g.get("gameDate")
            try:
                gdt = pd.Timestamp(utc).tz_convert(ET)
                slate = gdt.strftime("%Y-%m-%d")
            except Exception:
                gdt = pd.NaT; slate = g.get("officialDate")
            w = g.get("weather") or {}
            ws, wd = parse_wind(w.get("wind"))
            cond = str(w.get("condition") or "")
            dome = 1 if cond.lower() in ("dome", "roof closed") else 0
            try: temp = float(w.get("temp"))
            except Exception: temp = np.nan
            st = g.get("status", {}).get("detailedState", "")
            hscore = ht.get("score"); ascore = at.get("score")
            rows.append(dict(
                game_pk=int(g["gamePk"]), season=int(g.get("season", y)),
                official_date=g.get("officialDate"), slate_date=slate,
                game_utc=utc, game_number=int(g.get("gameNumber", 1) or 1),
                double_header=g.get("doubleHeader", "N"),
                status=st, settled=int(st in ("Final", "Completed Early") and hscore is not None and ascore is not None),
                home_id=int(hid), away_id=int(aid),
                home_abbr=teams[hid].get("abbreviation"), away_abbr=teams[aid].get("abbreviation"),
                home_name=ht["team"]["name"], away_name=at["team"]["name"],
                venue_id=(g.get("venue") or {}).get("id"), venue_name=(g.get("venue") or {}).get("name"),
                home_score=pd.to_numeric(hscore, errors="coerce"), away_score=pd.to_numeric(ascore, errors="coerce"),
                temp_f=temp, wind_mph=ws, wind_dir=wd, wind_out=wind_out(wd), dome=dome, condition=cond,
                home_sp_id=(ht.get("probablePitcher") or {}).get("id"),
                away_sp_id=(at.get("probablePitcher") or {}).get("id"),
                home_sp_name=(ht.get("probablePitcher") or {}).get("fullName"),
                away_sp_name=(at.get("probablePitcher") or {}).get("fullName"),
            ))
G = pd.DataFrame(rows)
G = G[G["season"].between(2023, 2025)].copy()
G["total_runs"] = G["home_score"] + G["away_score"]
G.to_parquet(os.path.join(HERE, "games_sched.parquet"), index=False)
print("schedule games", len(G), "settled", int(G.settled.sum()), "by season", G.groupby("season").settled.sum().to_dict())
print("dome", G.dome.mean().round(3), "temp_missing", G.temp_f.isna().mean().round(3), "wind_missing", G.wind_mph.isna().mean().round(3))

# ---------- SBR odds ----------
def am2dec(x):
    try:
        x = float(x)
    except Exception:
        return np.nan
    if not np.isfinite(x) or abs(x) < 100: return np.nan
    return 1.0 + x / 100.0 if x > 0 else 1.0 + 100.0 / abs(x)

od = json.load(open(os.path.join(RAW, "sbr_odds.json")))
orows = []
for dt, games in od.items():
    if dt < "2023-01-01" or dt > "2025-12-31":
        continue
    for g in games:
        gv = g.get("gameView") or {}
        if gv.get("gameType") not in ("R", None, ""):
            continue
        away = SBR2ABBR.get(gv.get("awayTeam", {}).get("shortName"))
        home = SBR2ABBR.get(gv.get("homeTeam", {}).get("shortName"))
        if not away or not home:
            continue
        tot = g.get("odds", {}).get("totals") or []
        books = {}
        for b in tot:
            bk = b.get("sportsbook")
            ln = b.get("currentLine") or b.get("openingLine") or {}
            t = ln.get("total"); oo = am2dec(ln.get("overOdds")); uu = am2dec(ln.get("underOdds"))
            if t is None or not np.isfinite(oo) or not np.isfinite(uu):
                continue
            t = float(t)
            if not (4.0 <= t <= 20.0): continue
            p_over = (1.0 / oo) / (1.0 / oo + 1.0 / uu)
            books[bk] = (t, oo, uu, p_over)
        if not books:
            continue
        row = dict(sbr_date=dt, away_abbr=away, home_abbr=home,
                   away_score=pd.to_numeric(gv.get("awayTeamScore"), errors="coerce"),
                   home_score=pd.to_numeric(gv.get("homeTeamScore"), errors="coerce"),
                   venue_name=gv.get("venueName"), n_books=len(books))
        for bk, (t, oo, uu, p) in books.items():
            row[f"{bk}_total"] = t; row[f"{bk}_over"] = oo; row[f"{bk}_under"] = uu; row[f"{bk}_p"] = p
        totals = np.array([v[0] for v in books.values()], float)
        med_total = float(np.median(totals))
        row["consensus_total"] = med_total
        same = [v[3] for v in books.values() if abs(v[0] - med_total) < 1e-6]
        row["consensus_p_over"] = float(np.mean(same)) if same else float(np.mean([v[3] for v in books.values()]))
        row["consensus_spread"] = float(np.max(totals) - np.min(totals))
        orows.append(row)
O = pd.DataFrame(orows)
print("sbr odds rows", len(O), "dates", O.sbr_date.min(), O.sbr_date.max(), "by year", O.sbr_date.str[:4].value_counts().sort_index().to_dict())
O.to_parquet(os.path.join(HERE, "odds_sbr.parquet"), index=False)

# ---------- join odds to games ----------
# match on date + home/away abbr + final scores; then fallback date+teams unique
gd = G[G.settled == 1].copy()
gd["official_date"] = gd["official_date"].astype(str)
O["sbr_date"] = O["sbr_date"].astype(str)
key = ["sbr_date", "home_abbr", "away_abbr", "home_score", "away_score"]
m = gd.merge(O.drop(columns=["venue_name"]), left_on=["official_date", "home_abbr", "away_abbr", "home_score", "away_score"],
             right_on=key, how="left")
dup = m[m.game_pk.duplicated(keep=False)].sort_values(["game_pk"])
print("join exact rows", len(m), "matched", int(m.consensus_total.notna().sum()), "dup game rows", len(dup))
# collapse duplicates by game_pk (keep best n_books)
m["_nb"] = m["n_books"].fillna(0)
m = m.sort_values(["game_pk", "_nb"], ascending=[True, False]).drop_duplicates("game_pk").drop(columns=["_nb"])
print("unique matched game_pk", int(m.consensus_total.notna().sum()), "of", len(gd))
m.to_parquet(os.path.join(HERE, "games_panel.parquet"), index=False)
print("panel by season:", m.groupby("season").agg(games=("game_pk", "size"), odds=("consensus_total", "count"), dome=("dome", "mean"), temp=("temp_f", "mean")).round(3).to_dict("index"))
