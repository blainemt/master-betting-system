"""GB-210: live pregame features for the NBA_PROP_3PM_HYBRID parliament.

Builds the society feature vector (research/bettor_society/data/NBA_PROP_3PM.parquet columns)
for tonight's NBA players from read-only sources:
  - ESPN player boxes in data/lake/sport=nba/table=player_box (games strictly before the slate)
  - gold NBA team features (latest completed game before the slate, point-in-time l10 values)
  - sportsbook player_threes lines in data/snapshots.db line_snapshot (latest pregame quote per book)
Features that cannot be rebuilt live (opening/movement microstructure, injuries vacated minutes,
officials, travel, DvP, shot locations) are left NaN and imputed with the training medians saved
in the parliament artifact. Databases are opened read-only.
"""
from __future__ import annotations

import glob
import math
import sqlite3
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
BOX_GLOB = str(ROOT / "data/lake/sport=nba/table=player_box/season=*/part.parquet")
TEAM_FEAT = ROOT / "data/lake/layer=gold/sport=nba/table=team_features/part.parquet"
SNAP_DB = ROOT / "data/snapshots.db"


def norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    for suf in (" jr", " sr", " ii", " iii", " iv"):
        if s.endswith(suf):
            s = s[: -len(suf)]
    return " ".join(s.split())


def american_to_prob(o) -> Optional[float]:
    try:
        o = float(o)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(o) or o == 0:
        return None
    if 0 < o < 1:  # already a probability
        return o
    if 1 <= o <= 1.0:
        return None
    return 100.0 / (o + 100.0) if o > 0 else (-o) / (-o + 100.0)


_BOX_CACHE: dict = {}


def load_box(before_date: str) -> pd.DataFrame:
    key = before_date
    if key in _BOX_CACHE:
        return _BOX_CACHE[key]
    cols = ["game_id", "game_date", "athlete_id", "athlete_display_name", "team_abbreviation", "home_away",
            "minutes", "points", "rebounds", "assists", "three_point_field_goals_made", "field_goals_attempted",
            "three_point_field_goals_attempted", "free_throws_attempted", "offensive_rebounds", "defensive_rebounds",
            "turnovers", "fouls", "plus_minus", "starter", "did_not_play", "season"]
    frames = []
    for f in sorted(glob.glob(BOX_GLOB)):
        if not any(("season=%d" % s) in f for s in (2025, 2026, 2027)):
            continue
        d = pd.read_parquet(f)
        frames.append(d[[c for c in cols if c in d.columns]])
    b = pd.concat(frames, ignore_index=True)
    b["game_date"] = pd.to_datetime(b["game_date"])
    b = b[b["game_date"] < pd.Timestamp(before_date)]
    b["athlete_id"] = b["athlete_id"].astype(str).str.replace(r".0$", "", regex=True)
    b["minutes"] = pd.to_numeric(b["minutes"], errors="coerce")
    b = b[(b["minutes"].fillna(0) > 0)]
    if "did_not_play" in b.columns:
        b = b[b["did_not_play"].fillna(False) != True]  # noqa: E712
    b["pname"] = b["athlete_display_name"].map(norm)
    b = b.sort_values(["athlete_id", "game_date", "game_id"]).reset_index(drop=True)
    _BOX_CACHE[key] = b
    return b


def _mean(x):
    x = pd.to_numeric(pd.Series(x), errors="coerce")
    return float(x.mean()) if x.notna().any() else np.nan


def player_features(hist: pd.DataFrame, slate: pd.Timestamp) -> dict:
    f: dict = {}
    if hist.empty:
        return f
    h = hist.tail(20)
    l10, l5, l3 = h.tail(10), h.tail(5), h.tail(3)
    mins = pd.to_numeric(h["minutes"], errors="coerce")
    f["f_min10"] = _mean(l10["minutes"])
    f["f_min3"] = _mean(l3["minutes"])
    f["f_stat10"] = _mean(l10["three_point_field_goals_made"])
    sd = pd.to_numeric(l10["three_point_field_goals_made"], errors="coerce").std()
    f["f_stat_sd"] = float(sd) if pd.notna(sd) else np.nan
    f["f_r_min5"], f["f_r_min20"] = _mean(l5["minutes"]), _mean(h["minutes"])
    m10 = pd.to_numeric(l10["minutes"], errors="coerce")
    f["f_r_min_sd10"] = float(m10.std()) if m10.notna().sum() > 1 else np.nan
    m5 = pd.to_numeric(l5["minutes"], errors="coerce")
    f["f_r_min_floor5"] = float(m5.min()) if m5.notna().any() else np.nan
    f["f_r_min_ceil5"] = float(m5.max()) if m5.notna().any() else np.nan
    st = h["starter"].astype(float) if "starter" in h.columns else pd.Series(dtype=float)
    f["f_r_start5"] = float(st.tail(5).mean()) if len(st) else np.nan
    f["f_r_start20"] = float(st.mean()) if len(st) else np.nan
    for stat, col in (("pts", "points"), ("reb", "rebounds"), ("ast", "assists"), ("thr", "three_point_field_goals_made")):
        f["f_r_%s5" % stat] = _mean(l5[col])
        f["f_r_%s20" % stat] = _mean(h[col])
    mm = pd.to_numeric(l10["minutes"], errors="coerce").replace(0, np.nan)
    for stat, col in (("pts", "points"), ("reb", "rebounds"), ("ast", "assists"), ("thr", "three_point_field_goals_made"), ("fouls", "fouls")):
        v = pd.to_numeric(l10[col], errors="coerce")
        f["f_r_%s_pm10" % stat] = float((v / mm).mean()) if mm.notna().any() else np.nan
    for col, name in (("field_goals_attempted", "fga"), ("three_point_field_goals_attempted", "fg3a"),
                      ("free_throws_attempted", "fta"), ("offensive_rebounds", "oreb"), ("defensive_rebounds", "dreb"),
                      ("turnovers", "tov"), ("fouls", "fouls")):
        f["f_r_%s10" % name] = _mean(l10[col]) if col in l10.columns else np.nan
    pts = pd.to_numeric(l10["points"], errors="coerce").sum()
    fga = pd.to_numeric(l10["field_goals_attempted"], errors="coerce").sum()
    fta = pd.to_numeric(l10["free_throws_attempted"], errors="coerce").sum()
    f["f_r_ts10"] = float(pts / (2 * (fga + 0.44 * fta))) if (fga + 0.44 * fta) > 0 else np.nan
    fg3a = pd.to_numeric(l10["three_point_field_goals_attempted"], errors="coerce").sum()
    fg3m = pd.to_numeric(l10["three_point_field_goals_made"], errors="coerce").sum()
    f["f_r_fg3pct10"] = float(fg3m / fg3a) if fg3a > 0 else np.nan
    # usage proxy: share of own shot attempts is not team totals here; approximate with per-minute attempts
    att = (pd.to_numeric(l10["field_goals_attempted"], errors="coerce") + 0.44 * pd.to_numeric(l10["free_throws_attempted"], errors="coerce")
           + pd.to_numeric(l10["turnovers"], errors="coerce"))
    f["f_r_usg_pm10"] = float((att / mm).mean()) if mm.notna().any() else np.nan
    l5m = pd.to_numeric(l5["minutes"], errors="coerce").replace(0, np.nan)
    att5 = (pd.to_numeric(l5["field_goals_attempted"], errors="coerce") + 0.44 * pd.to_numeric(l5["free_throws_attempted"], errors="coerce")
            + pd.to_numeric(l5["turnovers"], errors="coerce"))
    f["f_r_usg_pm5"] = float((att5 / l5m).mean()) if l5m.notna().any() else np.nan
    # minutes ewm10
    f["f_min_ewm10"] = float(mins.ewm(span=10, adjust=False).mean().iloc[-1]) if mins.notna().any() else np.nan
    f["f_prev_min"] = float(mins.iloc[-1]) if len(mins) else np.nan
    f["f_prev1_min"] = f["f_prev_min"]
    f["f_prev2_min"] = float(mins.iloc[-2]) if len(mins) >= 2 else np.nan
    f["f_prev1_starter"] = float(st.iloc[-1]) if len(st) else np.nan
    last_date = h["game_date"].iloc[-1]
    f["f_days_since_prev"] = float((slate - last_date).days)
    f["f_n_prior"] = float(len(hist))
    f["f_starter_now"] = f["f_prev1_starter"]
    f["f_min_trend"] = f["f_r_min5"] - f["f_r_min20"] if pd.notna(f["f_r_min5"]) and pd.notna(f["f_r_min20"]) else np.nan
    f["f_min_cv"] = f["f_r_min_sd10"] / max(f["f_r_min20"], 5.0) if pd.notna(f["f_r_min_sd10"]) and pd.notna(f["f_r_min20"]) else np.nan
    f["_team"] = str(h["team_abbreviation"].iloc[-1]) if "team_abbreviation" in h.columns else None
    f["_last_game_id"] = str(h["game_id"].iloc[-1])
    return f


def team_context(slate: pd.Timestamp) -> pd.DataFrame:
    t = pd.read_parquet(TEAM_FEAT)
    t["game_date"] = pd.to_datetime(t["game_date"])
    t = t[t["game_date"] < slate]
    return t.sort_values("game_date").groupby("team_abbr").tail(1).set_index("team_abbr")


def book_lines(slate_date: str, now_utc: Optional[datetime] = None) -> dict:
    """Latest pregame player_threes quote per (book, player, selection) for the slate."""
    if not SNAP_DB.exists():
        return {}
    con = sqlite3.connect("file:%s?mode=ro" % SNAP_DB, uri=True, timeout=5)
    try:
        start = (pd.Timestamp(slate_date) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        rows = con.execute(
            "select source, event_id, player, selection, line, price, fetched_at from line_snapshot "
            "where league='nba' and market='PROP:player_threes' and fetched_at >= ?", (start,)).fetchall()
        ev = con.execute(
            "select event_id, home, away, start_utc from event_snapshot where league='nba' and fetched_at >= ?", (start,)).fetchall()
    finally:
        con.close()
    starts = {}
    for eid, home, away, st in ev:
        try:
            starts[str(eid)] = pd.Timestamp(st)
        except Exception:
            pass
    slate_events = set()
    for eid, ts in starts.items():
        et = ts.tz_convert("America/New_York").date() if ts.tzinfo else ts.date()
        if str(et) == slate_date:
            slate_events.add(eid)
    latest: dict = {}
    for src, eid, player, sel, line, price, fa in rows:
        if slate_events and str(eid) not in slate_events:
            continue
        ts = pd.Timestamp(fa)
        st = starts.get(str(eid))
        if st is not None and ts.tzinfo is not None and ts > st:
            continue
        k = (src, norm(player), str(sel).lower())
        if k not in latest or ts > latest[k][0]:
            latest[k] = (ts, line, price, str(eid))
    by_player: dict = {}
    for (src, pn, sel), (ts, line, price, eid) in latest.items():
        by_player.setdefault(pn, {}).setdefault(src, {})[sel] = (line, price, eid)
    out = {}
    for pn, books in by_player.items():
        per_book = []
        for src, sides in books.items():
            if "over" not in sides or "under" not in sides:
                continue
            lo, po, eid = sides["over"]
            lu, pu, _ = sides["under"]
            if lo is None or lu is None or float(lo) != float(lu):
                continue
            a, b = american_to_prob(po), american_to_prob(pu)
            if a is None or b is None or a + b <= 0:
                continue
            per_book.append({"book": src, "line": float(lo), "p_over": a / (a + b), "vig": a + b - 1.0, "event_id": eid})
        if not per_book:
            continue
        lines = [x["line"] for x in per_book]
        main_line = float(pd.Series(lines).median())
        use = [x for x in per_book if x["line"] == main_line] or per_book
        ps = np.array([x["p_over"] for x in use])
        sharp = [x["p_over"] for x in use if x["book"] == "Pinnacle"]
        soft = [x["p_over"] for x in use if x["book"] != "Pinnacle"]
        fd = [x["p_over"] for x in use if x["book"] == "FanDuel"]
        dk = [x["p_over"] for x in use if x["book"] == "DraftKings"]
        out[pn] = {
            "f_line": main_line,
            "f_p_over": float(ps.mean()),
            "f_nbooks": float(len(use)),
            "f_p_over_std": float(ps.std(ddof=1)) if len(ps) > 1 else np.nan,
            "f_p_over_range": float(ps.max() - ps.min()) if len(ps) > 1 else np.nan,
            "f_avg_vig": float(np.mean([x["vig"] for x in use])),
            "f_min_vig": float(np.min([x["vig"] for x in use])),
            "f_p_over_sharp": float(np.mean(sharp)) if sharp else np.nan,
            "f_p_over_soft": float(np.mean(soft)) if soft else np.nan,
            "f_p_sharp_minus_soft": float(np.mean(sharp) - np.mean(soft)) if sharp and soft else np.nan,
            "f_p_fd_minus_dk": float(np.mean(fd) - np.mean(dk)) if fd and dk else np.nan,
            "event_id": use[0]["event_id"],
        }
    return out


def kalshi_main_lines(slate_date: str) -> dict:
    """Fallback main line from the Kalshi KXNBA3PT ladder: rung whose P(over) is closest to 0.5."""
    if not SNAP_DB.exists():
        return {}
    tok = pd.Timestamp(slate_date).strftime("%y%b%d").upper()
    con = sqlite3.connect("file:%s?mode=ro" % SNAP_DB, uri=True, timeout=5)
    try:
        rows = con.execute(
            "select player, line, yes_bid, yes_ask, event_id, fetched_at, start_utc from kalshi_ladder_snapshot "
            "where series='KXNBA3PT' and ticker like ?", ("%-"+ tok + "%",)).fetchall()
    finally:
        con.close()
    latest: dict = {}
    for player, line, yb, ya, eid, fa, st in rows:
        if line is None or ya is None:
            continue
        try:
            if st and pd.Timestamp(fa) > pd.Timestamp(st):
                continue
        except Exception:
            pass
        k = (norm(player), float(line))
        if k not in latest or fa > latest[k][0]:
            latest[k] = (fa, yb, ya, str(eid))
    by_player: dict = {}
    for (pn, line), (fa, yb, ya, eid) in latest.items():
        ya = float(ya)
        yb = float(yb) if yb is not None else ya
        mid = 0.5 * (ya + yb) if 0 < yb <= ya < 1 else ya
        if not (0 < mid < 1):
            continue
        by_player.setdefault(pn, []).append((line, mid, eid))
    out = {}
    for pn, rungs in by_player.items():
        line, mid, eid = min(rungs, key=lambda r: abs(r[1] - 0.5))
        out[pn] = {"f_line": float(line), "f_p_over": float(mid), "f_nbooks": 1.0, "event_id": eid, "line_source": "kalshi_ladder"}
    return out


def event_teams() -> dict:
    """event_id -> (home_name, away_name)."""
    if not SNAP_DB.exists():
        return {}
    con = sqlite3.connect("file:%s?mode=ro" % SNAP_DB, uri=True, timeout=5)
    try:
        rows = con.execute("select event_id, home, away, fetched_at from event_snapshot where league='nba'").fetchall()
    finally:
        con.close()
    out = {}
    for eid, home, away, fa in sorted(rows, key=lambda r: str(r[3])):
        if home and away:
            out[str(eid)] = (str(home), str(away))
    return out


_TEAM_NAMES: dict = {}


def team_name_to_abbr() -> dict:
    if _TEAM_NAMES:
        return _TEAM_NAMES
    for f in sorted(glob.glob(BOX_GLOB)):
        if "season=2027" not in f and "season=2026" not in f:
            continue
        d = pd.read_parquet(f, columns=["team_abbreviation", "team_display_name"])
        for ab, nm in d.drop_duplicates().itertuples(index=False):
            if ab and nm:
                _TEAM_NAMES[norm(nm)] = str(ab)
    return _TEAM_NAMES


def build_live_features(slate_date: str, players: list) -> pd.DataFrame:
    """One row per player with rebuilt society features plus market_p, main_line and feature coverage."""
    slate = pd.Timestamp(slate_date)
    box = load_box(slate_date)
    books = book_lines(slate_date)
    kal = kalshi_main_lines(slate_date)
    teams = team_context(slate)
    events = event_teams()
    name_abbr = team_name_to_abbr()
    rows = []
    for pn in players:
        key = norm(pn)
        hist = box[box["pname"] == key]
        if hist.empty:
            continue
        f = player_features(hist, slate)
        team = f.pop("_team", None)
        f.pop("_last_game_id", None)
        bk = books.get(key)
        src = "sportsbook"
        if not bk:
            bk = kal.get(key)
            src = "kalshi_ladder"
        if bk:
            f.update({k: v for k, v in bk.items() if k.startswith("f_")})
            f["market_p"] = bk["f_p_over"]
            f["main_line"] = bk["f_line"]
            f["event_id"] = bk.get("event_id")
            f["line_source"] = src
        opp = None
        ev = events.get(str(f.get("event_id")))
        if ev and team:
            h_ab, a_ab = name_abbr.get(norm(ev[0])), name_abbr.get(norm(ev[1]))
            if team == h_ab:
                opp, f["f_home_1"] = a_ab, 1.0
            elif team == a_ab:
                opp, f["f_home_1"] = h_ab, 0.0
        if team in teams.index:
            tr = teams.loc[team]
            f["f_own_l10_off"], f["f_own_l10_def"] = tr.get("l10_off_rtg"), tr.get("l10_def_rtg")
            f["f_own_l10_pace"], f["f_own_l10_margin"] = tr.get("l10_pace"), tr.get("l10_margin")
            f["f_t_pace"], f["f_t_def_rtg"] = tr.get("l10_pace"), tr.get("l10_def_rtg")
            f["f_t_net_rtg"] = float(tr.get("l10_off_rtg")) - float(tr.get("l10_def_rtg"))
            f["f_rest_days"] = float((slate - pd.Timestamp(tr.get("game_date"))).days)
            f["f_b2b"] = 1.0 if f["f_rest_days"] <= 1 else 0.0
        if opp is not None and opp in teams.index:
            tr = teams.loc[opp]
            f["f_opp_l10_off"], f["f_opp_l10_def"] = tr.get("l10_off_rtg"), tr.get("l10_def_rtg")
            f["f_opp_l10_pace"], f["f_opp_l10_margin"] = tr.get("l10_pace"), tr.get("l10_margin")
            f["f_ot_pace"], f["f_ot_def_rtg"] = tr.get("l10_pace"), tr.get("l10_def_rtg")
            f["f_ot_net_rtg"] = float(tr.get("l10_off_rtg")) - float(tr.get("l10_def_rtg"))
            f["f_opp_rest_days"] = float((slate - pd.Timestamp(tr.get("game_date"))).days)
            f["f_opp_is_b2b"] = 1.0 if f["f_opp_rest_days"] <= 1 else 0.0
        if pd.notna(f.get("f_t_pace", np.nan)) and pd.notna(f.get("f_ot_pace", np.nan)):
            f["f_pace_sum"] = float(f["f_t_pace"]) + float(f["f_ot_pace"])
        if pd.notna(f.get("f_t_net_rtg", np.nan)) and pd.notna(f.get("f_ot_net_rtg", np.nan)):
            f["f_net_rtg_diff"] = f["f_t_net_rtg"] - f["f_ot_net_rtg"]
            f["f_blowout_abs"] = abs(f["f_net_rtg_diff"])
        if pd.notna(f.get("f_stat10", np.nan)) and f.get("main_line") is not None:
            f["f_stat_vs_line"] = float(f["f_stat10"]) - float(f["main_line"])
            sd = f.get("f_stat_sd")
            f["f_stat_z"] = f["f_stat_vs_line"] / max(float(sd) if sd is not None and pd.notna(sd) else 0.5, 0.5)
        f["player"] = pn
        f["player_norm"] = key
        f["team"] = team
        f["opp"] = opp
        rows.append(f)
    return pd.DataFrame(rows)

