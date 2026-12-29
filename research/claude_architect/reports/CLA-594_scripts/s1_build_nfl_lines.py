"""CLA-594 stage 1: NFL pregame line timelines from Odds API game snapshots.

Reads only the snapshot parquet copy made in this folder (nfl_snap_all.parquet,
built from data/odds_api_historical/game_snapshots/sport=nfl/*.parquet) and
data/raw/nfl_games.csv. Games on or after 2026-12-27 (sealed holdout) are
dropped before any result column is touched.

Output: nfl_lines.jsonl, one row per game with open/close consensus and sharp
(pinnacle, else lowvig/betonlineag/matchbook median) spread, total and no-vig
home win probability, snapshot timing, the largest single-interval consensus
spread jump and its hours-to-kick, and the nflverse game_id/result.
"""
import json, math, sys
import pandas as pd

D = "/workspace/master-betting/research/claude_architect/reports/CLA-594_scripts/"
SEAL = "2026-12-27"

NAME2AB = {
 "Arizona Cardinals":"ARI","Atlanta Falcons":"ATL","Baltimore Ravens":"BAL","Buffalo Bills":"BUF",
 "Carolina Panthers":"CAR","Chicago Bears":"CHI","Cincinnati Bengals":"CIN","Cleveland Browns":"CLE",
 "Dallas Cowboys":"DAL","Denver Broncos":"DEN","Detroit Lions":"DET","Green Bay Packers":"GB",
 "Houston Texans":"HOU","Indianapolis Colts":"IND","Jacksonville Jaguars":"JAX","Kansas City Chiefs":"KC",
 "Las Vegas Raiders":"LV","Los Angeles Chargers":"LAC","Los Angeles Rams":"LA","Miami Dolphins":"MIA",
 "Minnesota Vikings":"MIN","New England Patriots":"NE","New Orleans Saints":"NO","New York Giants":"NYG",
 "New York Jets":"NYJ","Philadelphia Eagles":"PHI","Pittsburgh Steelers":"PIT","San Francisco 49ers":"SF",
 "Seattle Seahawks":"SEA","Tampa Bay Buccaneers":"TB","Tennessee Titans":"TEN","Washington Commanders":"WAS",
}
SHARP_ALT = {"lowvig", "betonlineag", "matchbook"}


def am2p(a):
    if a is None or (isinstance(a, float) and math.isnan(a)):
        return None
    return 100.0 / (a + 100.0) if a > 0 else (-a) / (-a + 100.0)


def snap_lines(g):
    """g: rows of one snapshot of one event. Returns dict of consensus and sharp numbers."""
    home = g["home_team"].iloc[0]
    out = {}
    sp = g[(g.market == "spreads") & (g.outcome == home)]
    to = g[(g.market == "totals") & (g.outcome == "Over")]
    h2 = g[g.market == "h2h"]
    def med(s):
        s = s.dropna()
        return float(s.median()) if len(s) else None
    out["sp"] = med(sp.point)
    out["tl"] = med(to.point)
    # no-vig home prob per book
    pv = []
    pv_sharp = {}
    for bk, b in h2.groupby("bookmaker"):
        ph = b[b.outcome == home].price
        pa = b[b.outcome != home].price
        if len(ph) and len(pa):
            x, y = am2p(float(ph.iloc[0])), am2p(float(pa.iloc[0]))
            if x and y:
                pv.append(x / (x + y))
                pv_sharp[bk] = x / (x + y)
    out["ph"] = float(pd.Series(pv).median()) if pv else None
    out["nbk"] = int(sp.bookmaker.nunique())
    def sharp(sub, key):
        p = sub[sub.bookmaker == "pinnacle"][key].dropna()
        if len(p):
            return float(p.median()), "pin"
        a = sub[sub.bookmaker.isin(SHARP_ALT)][key].dropna()
        if len(a):
            return float(a.median()), "alt"
        return None, None
    out["sp_sh"], out["sh_src"] = sharp(sp, "point")
    out["tl_sh"], _ = sharp(to, "point")
    if "pinnacle" in pv_sharp:
        out["ph_sh"] = pv_sharp["pinnacle"]
    else:
        a = [v for k, v in pv_sharp.items() if k in SHARP_ALT]
        out["ph_sh"] = float(pd.Series(a).median()) if a else None
    return out


def main():
    df = pd.read_parquet(D + "nfl_snap_all.parquet")
    df = df[df.market.isin(["spreads", "totals", "h2h"])]
    df["ct"] = pd.to_datetime(df.commence_time, utc=True)
    df["ts"] = pd.to_datetime(df.snapshot_ts, utc=True)
    df = df[df.ts < df.ct]
    df["gday"] = df.ct.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df = df[df.gday < SEAL]
    gm = pd.read_csv("/workspace/master-betting/data/raw/nfl_games.csv", low_memory=False)
    gm = gm[gm.gameday < SEAL]
    gkey = {(r.gameday, r.home_team, r.away_team): r for r in gm.itertuples()}
    rows = []
    for ev, e in df.groupby("event_id"):
        home, away = e.home_team.iloc[0], e.away_team.iloc[0]
        hab, aab = NAME2AB.get(home), NAME2AB.get(away)
        gday = e.gday.iloc[0]
        ct = e.ct.iloc[0]
        r = gkey.get((gday, hab, aab))
        if r is None:  # allow a one-day timezone slip
            for dd in (-1, 1):
                alt = (pd.Timestamp(gday) + pd.Timedelta(days=dd)).strftime("%Y-%m-%d")
                r = gkey.get((alt, hab, aab))
                if r is not None:
                    break
        tl = []
        for ts, s in e.groupby("ts"):
            x = snap_lines(s)
            x["h"] = round((ct - ts).total_seconds() / 3600.0, 3)
            x["ts"] = ts.strftime("%Y-%m-%dT%H:%M:%SZ")
            tl.append(x)
        tl.sort(key=lambda z: -z["h"])
        tl = [z for z in tl if z["sp"] is not None and z["tl"] is not None]
        if len(tl) < 2:
            continue
        o, c = tl[0], tl[-1]
        jump, jump_h = 0.0, None
        for a, b in zip(tl, tl[1:]):
            d = abs(b["sp"] - a["sp"])
            if d > jump:
                jump, jump_h = d, b["h"]
        row = {
            "ev": ev, "gday": gday, "kick": ct.strftime("%Y-%m-%dT%H:%M:%SZ"), "home": hab, "away": aab,
            "nsnap": len(tl), "h_open": o["h"], "h_close": c["h"],
            "sp_o": o["sp"], "sp_c": c["sp"], "tl_o": o["tl"], "tl_c": c["tl"], "ph_o": o["ph"], "ph_c": c["ph"],
            "sp_sh_o": o["sp_sh"], "sp_sh_c": c["sp_sh"], "tl_sh_o": o["tl_sh"], "tl_sh_c": c["tl_sh"],
            "ph_sh_o": o.get("ph_sh"), "ph_sh_c": c.get("ph_sh"), "sh_src": c["sh_src"], "nbk_c": c["nbk"],
            "jump": jump, "jump_h": jump_h,
            "tl_path": [[z["h"], z["sp"], z["tl"]] for z in tl],
        }
        if r is not None:
            row.update({
                "g": r.game_id, "s": int(r.season), "w": int(r.week), "gt": r.game_type,
                "hs": None if pd.isna(r.home_score) else int(r.home_score),
                "as": None if pd.isna(r.away_score) else int(r.away_score),
                "nv_sp": None if pd.isna(r.spread_line) else float(r.spread_line),
                "nv_tl": None if pd.isna(r.total_line) else float(r.total_line),
                "hq": r.home_qb_id, "aq": r.away_qb_id,
            })
        rows.append(row)
    with open(D + "nfl_lines.jsonl", "w") as f:
        for x in rows:
            f.write(json.dumps(x) + "\n")
    m = sum(1 for x in rows if "g" in x)
    print(len(rows), "games;", m, "joined to nfl_games.csv")


if __name__ == "__main__":
    main()
