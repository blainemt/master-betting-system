"""
Memory-lean, strictly causal NBA data preparation for CoS-061 Track C.
Loads:
  - F1/F2 multi-season NBA prop panel: research/freebuff_runs/fs_nba_base.parquet
  - F3 Dec 3-22, 2026 real Kalshi NBA asks: research/forward_tracker/log.jsonl + results.jsonl
  - 2026-27 ESPN boxscores: data/raw/nba_v2/box/*.json
  - Pre-tip game lines: data/game_lines.db (?mode=ro)
"""
import os, re, json, glob, sqlite3, unicodedata
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

STAT_MAP = {
    "player_points": "pts",
    "player_rebounds": "reb",
    "player_assists": "ast",
    "player_threes": "tpm",
}
BOX_LABEL_MAP = {"pts": "PTS", "reb": "REB", "ast": "AST", "tpm": "3PT"}

BASE_COLS = [
    "event_id", "gid", "pid", "date_et", "season", "market", "stat",
    "player", "team", "opp", "h", "a", "line", "nv_over", "over",
    "actual", "min_actual", "pf_actual", "margin_actual",
    "n_prior", "mean_stat", "sd_stat", "z_mean", "min_mean", "min_sd",
    "home", "rest_days", "b2b", "three_in_four", "four_in_six",
    "starter_pf", "posg_pf", "p_pf36", "blowout_sens", "dvp_stat",
    "t_pace", "ot_pace", "pace_game", "t_net_rtg", "ot_net_rtg",
    "spread_proxy_home", "blowout_proxy", "blowout_rate_prior",
]


def norm_name(s: str) -> str:
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9 ]+", "", s)
    # Strip common suffixes
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def load_historical_panel() -> pd.DataFrame:
    df = pq.read_table("research/freebuff_runs/fs_nba_base.parquet", columns=BASE_COLS).to_pandas()
    # Strict causal sort
    df = df.sort_values(["date_et", "gid", "pid", "market"]).reset_index(drop=True)
    # Signed spread from player's team perspective (+ = player's team favored)
    # In fs_nba_base, spread_proxy_home > 0 means home team is favored (check sign below)
    df["team_spread_proxy"] = np.where(df["home"] == 1, df["spread_proxy_home"], -df["spread_proxy_home"])
    # Margin from player's team perspective (margin_actual is home - away or abs? we verify!)
    df["abs_margin_actual"] = df["margin_actual"].abs()
    df["threshold_int"] = np.ceil(df["line"]).astype(np.int32)
    df["player_norm"] = df["player"].map(norm_name)
    # Verify zero event_id overlap across seasons
    seasons = df["season"].unique()
    for i in range(len(seasons)):
        for j in range(i + 1, len(seasons)):
            s1 = set(df.loc[df["season"] == seasons[i], "event_id"])
            s2 = set(df.loc[df["season"] == seasons[j], "event_id"])
            assert len(s1 & s2) == 0, f"Leakage: event_id overlap between {seasons[i]} and {seasons[j]}"
    return df


def load_2026_boxscores() -> pd.DataFrame:
    """Parse all 2026-27 ESPN boxscores in data/raw/nba_v2/box/*.json into a player-game table."""
    rows = []
    for fn in sorted(glob.glob("data/raw/nba_v2/box/*.json")):
        try:
            with open(fn, "r", encoding="utf-8") as f:
                b = json.load(f)
        except Exception:
            continue
        gid = str(b.get("id") or os.path.splitext(os.path.basename(fn))[0])
        comp = b.get("header", {}).get("competitions", [{}])[0]
        raw_dt = str(b.get("date") or comp.get("date") or "")
        # Convert UTC ISO to ET date (approximate -5h for Nov/Dec EST)
        dt = raw_dt[:10]
        if len(raw_dt) >= 16 and "T" in raw_dt:
            try:
                ts = pd.Timestamp(raw_dt)
                if ts.tzinfo is None:
                    ts = ts.tz_localize("UTC")
                dt = ts.tz_convert("America/New_York").strftime("%Y-%m-%d")
            except Exception:
                dt = raw_dt[:10]

        # Extract team scores and home/away from header
        competitors = comp.get("competitors", [])
        team_scores = {}
        team_home = {}
        team_opp = {}
        abbrs = []
        for c in competitors:
            ab = c.get("team", {}).get("abbreviation", "")
            sc = c.get("score")
            ha = c.get("homeAway", "")
            if ab:
                abbrs.append(ab)
                team_home[ab] = 1 if ha == "home" else 0
                try:
                    team_scores[ab] = float(sc)
                except Exception:
                    team_scores[ab] = np.nan
        if len(abbrs) == 2:
            team_opp[abbrs[0]] = abbrs[1]
            team_opp[abbrs[1]] = abbrs[0]

        for grp in b.get("players", []):
            tm = grp.get("team", {}).get("abbreviation", "")
            opp = team_opp.get(tm, "")
            hm = team_home.get(tm, 0)
            t_sc = team_scores.get(tm, np.nan)
            o_sc = team_scores.get(opp, np.nan)
            margin = (t_sc - o_sc) if (np.isfinite(t_sc) and np.isfinite(o_sc)) else np.nan
            for st in grp.get("statistics", []):
                labels = st.get("labels", [])
                for ath in st.get("athletes", []):
                    if ath.get("didNotPlay", False):
                        continue
                    vals = ath.get("stats", [])
                    if len(vals) != len(labels):
                        continue
                    dmap = dict(zip(labels, vals))
                    try:
                        mins = float(str(dmap.get("MIN", "0")).split(":")[0])
                    except Exception:
                        mins = 0.0
                    if mins <= 0:
                        continue
                    def _parse_int(k):
                        v = str(dmap.get(k, "0"))
                        if "-" in v:
                            v = v.split("-")[0]
                        try:
                            return float(v)
                        except Exception:
                            return 0.0
                    a_info = ath.get("athlete", {})
                    pos = a_info.get("position", {}).get("abbreviation", "F")
                    if pos in ("PG", "SG", "G"):
                        posg = "G"
                    elif pos in ("C",):
                        posg = "C"
                    else:
                        posg = "F"
                    rows.append({
                        "gid": gid,
                        "date_et": dt,
                        "pid": str(a_info.get("id", "")),
                        "player": a_info.get("displayName", ""),
                        "player_norm": norm_name(a_info.get("displayName", "")),
                        "team": tm,
                        "opp": opp,
                        "home": hm,
                        "starter_pf": 1 if ath.get("starter", False) else 0,
                        "posg_pf": posg,
                        "min_actual": mins,
                        "pts": _parse_int("PTS"),
                        "reb": _parse_int("REB"),
                        "ast": _parse_int("AST"),
                        "tpm": _parse_int("3PT"),
                        "pf_actual": _parse_int("PF"),
                        "margin_actual": margin,
                        "team_pts": t_sc,
                        "opp_pts": o_sc,
                    })
    df = pd.DataFrame(rows)
    if len(df):
        df = df.sort_values(["date_et", "gid", "pid"]).drop_duplicates(["gid", "pid"], keep="last").reset_index(drop=True)
    return df


def load_2026_game_lines() -> pd.DataFrame:
    """Load pre-tip NBA spreads & totals from data/game_lines.db (?mode=ro) keyed by source_event_id."""
    conn = sqlite3.connect("file:data/game_lines.db?mode=ro", uri=True)
    ev = pd.read_sql_query(
        "SELECT event_key, game_date, home, away, source_event_id FROM game_events WHERE sport='NBA' AND game_date >= '2026-10-01'",
        conn,
    )
    gl = pd.read_sql_query(
        "SELECT event_key, market, line FROM game_lines WHERE sport='NBA' AND game_date >= '2026-10-01' AND market IN ('spread', 'total')",
        conn,
    )
    conn.close()
    if len(gl) == 0:
        return pd.DataFrame(columns=["gid", "spread_home", "total_line"])
    piv = gl.groupby(["event_key", "market"])["line"].median().unstack("market").reset_index()
    m = ev.merge(piv, on="event_key", how="left")
    m["gid"] = m["source_event_id"].astype(str)
    # In DraftKings/ESPN spread, negative spread means home favored; convert to spread_proxy_home (+ = home favored)
    m["spread_home"] = -m["spread"] if "spread" in m.columns else np.nan
    m["total_line"] = m["total"] if "total" in m.columns else np.nan
    return m[["gid", "game_date", "home", "away", "spread_home", "total_line"]].drop_duplicates("gid")


def load_f3_forward_tracker() -> pd.DataFrame:
    """Load Dec 3-22, 2026 settled NBA prop quotes from forward_tracker (latest pre-tip snapshot per ticker+side)."""
    res_map = {}
    with open("research/forward_tracker/results.jsonl", "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                d = json.loads(line)
                if d.get("ticker") and d.get("result") in ("yes", "no"):
                    res_map[d["ticker"]] = d["result"]
            except Exception:
                continue

    rows = []
    with open("research/forward_tracker/log.jsonl", "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                d = json.loads(line)
            except Exception:
                continue
            if str(d.get("sport", "")).lower() != "nba":
                continue
            tk = d.get("ticker")
            if tk not in res_map:
                continue
            mk = d.get("market")
            if mk not in STAT_MAP:
                continue
            ask = d.get("ask")
            bid = d.get("bid")
            if ask is None or bid is None:
                continue
            ask = float(ask)
            bid = float(bid)
            if not (0.01 <= ask <= 0.99 and 0.0 <= bid <= 0.99):
                continue
            tip_str = str(d.get("tip") or "")
            logged_str = str(d.get("logged_at") or "")
            # Strict pre-tip guard: only keep snapshots logged strictly before tip
            if tip_str and logged_str and logged_str >= tip_str:
                continue
            rows.append({
                "ticker": tk,
                "event_id": str(d.get("game_id") or ""),
                "gid": str(d.get("game_id") or ""),
                "date_et": tip_str[:10],
                "tip": tip_str,
                "logged_at": logged_str,
                "market": mk,
                "stat": STAT_MAP[mk],
                "side": str(d.get("side") or "").lower(),
                "player": str(d.get("player") or ""),
                "player_norm": norm_name(str(d.get("player") or "")),
                "team": str(d.get("team") or ""),
                "teams": str(d.get("teams") or ""),
                "threshold": int(d.get("threshold")),
                "ask": ask,
                "bid": bid,
                "mid": float(np.clip(0.5 * (ask + bid), 0.01, 0.99)),
                "model_p": float(d.get("model_p")) if d.get("model_p") is not None else np.nan,
                "cal_p": float(d.get("cal_p")) if d.get("cal_p") is not None else np.nan,
                "proj_min": float(d.get("proj_min")) if d.get("proj_min") is not None else np.nan,
                "result": res_map[tk],
            })
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return df
    # Latest pre-tip snapshot per (ticker, side)
    df = df.sort_values("logged_at").drop_duplicates(["ticker", "side"], keep="last").reset_index(drop=True)
    df["y"] = (((df["side"] == "yes") & (df["result"] == "yes")) | ((df["side"] == "no") & (df["result"] == "no"))).astype(np.int32)
    # Determine home flag from teams "AWAY@HOME"
    def _is_home(row):
        parts = row["teams"].split("@")
        if len(parts) == 2:
            return 1 if row["team"] == parts[1] else 0
        return 0
    df["home"] = df.apply(_is_home, axis=1).astype(np.int32)
    df = df.sort_values(["date_et", "gid", "ticker", "side"]).reset_index(drop=True)
    return df


if __name__ == "__main__":
    hist = load_historical_panel()
    print(f"Historical panel: {hist.shape}, seasons={hist['season'].value_counts().to_dict()}")
    box26 = load_2026_boxscores()
    print(f"2026-27 boxscores: {box26.shape}, dates={box26['date_et'].min()}..{box26['date_et'].max()}, players={box26['player_norm'].nunique()}")
    gl26 = load_2026_game_lines()
    print(f"2026-27 game_lines: {gl26.shape}, spread_nonnull={gl26['spread_home'].notna().mean():.3f}")
    f3 = load_f3_forward_tracker()
    print(f"F3 forward_tracker (strict pre-tip): {f3.shape}, games={f3['gid'].nunique()}, dates={f3['date_et'].nunique()}")
    matched_p = f3["player_norm"].isin(set(box26["player_norm"])).mean()
    matched_g = f3["gid"].isin(set(gl26["gid"])).mean()
    print(f"F3 player match in 2026 boxscores: {matched_p:.4f} | game_lines match: {matched_g:.4f}")
