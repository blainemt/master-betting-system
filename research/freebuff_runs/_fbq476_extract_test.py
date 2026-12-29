#!/usr/bin/env python3
"""FBQ-476 feature extractor prototype and validation."""
import json, glob, os, pickle, time, re, sys
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
T0 = time.time()
ET = ZoneInfo("America/New_York")

def log(m): print(f"[{time.time()-T0:6.1f}s] {m}", flush=True)

TEAM_FIX = {
    "UTA": "UTAH", "UTH": "UTAH", "NOP": "NO", "NOH": "NO", "NOK": "NO",
    "NYK": "NY", "GSW": "GS", "GOS": "GS", "BRK": "BKN", "NJN": "BKN",
    "PHO": "PHX", "SAS": "SA", "SAN": "SA", "WAS": "WSH", "WASN": "WSH",
    "CHO": "CHA", "CHH": "CHA", "SEA": "OKC", "VAN": "MEM", "NOH2": "NO",
}
def norm_team(x):
    s = str(x or "").strip().upper()
    return TEAM_FIX.get(s, s)

def clock_to_sec(c):
    try:
        s = str(c).strip()
        if not s:
            return None
        if ":" in s:
            m, ss = s.split(":")
            return float(m) * 60 + float(ss)
        return float(s)
    except Exception:
        return None

# ---------- box player table (all seasons) ----------
def parse_box_multi():
    player_rows, team_rows = [], []
    seen = set()
    for p in sorted(glob.glob(os.path.join(ROOT, "data", "raw", "nba_box", "*.json"))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen:
            continue
        seen.add(gid)
        raw = str(d.get("date", ""))
        try:
            date_et = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        game_team_data = []
        for t in d.get("players", []) or []:
            team_obj = t.get("team") or {}
            team = norm_team(team_obj.get("abbreviation", ""))
            teammates = []
            for st in t.get("statistics", []) or []:
                names = st.get("names", []) or []
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []) or []:
                    ath = a.get("athlete", {}) or {}
                    pid = str(ath.get("id", "") or "")
                    disp = str(ath.get("displayName", "") or "")
                    vals = a.get("stats", []) or []
                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None
                    def num(x):
                        try:
                            v = float(x); return v if np.isfinite(v) else np.nan
                        except Exception:
                            return np.nan
                    def split(x):
                        if x is None: return np.nan, np.nan
                        try:
                            a0, a1 = str(x).split("-"); return float(a0), float(a1)
                        except Exception:
                            return np.nan, np.nan
                    mn = num(gv("MIN", "minutes"))
                    fgm, fga = split(gv("FG"))
                    tpm, tpa = split(gv("3PT"))
                    ftm, fta = split(gv("FT"))
                    dnp = int(bool(a.get("didNotPlay")) or (not np.isfinite(mn)) or (mn <= 0))
                    rec = {"gid": gid, "pid": pid, "date": date_et, "player": disp,
                           "name_norm": re.sub(r"\s+", " ", re.sub(r"[^a-z ]", " ", str(disp).lower())).strip(),
                           "team": team, "dnp": dnp, "min": mn, "pts": num(gv("PTS", "points")),
                           "reb": num(gv("REB", "rebounds")), "ast": num(gv("AST", "assists")),
                           "tpm": tpm, "blk": num(gv("BLK")), "oreb": num(gv("OREB")),
                           "dreb": num(gv("DREB")), "stl": num(gv("STL")), "pf": num(gv("PF")),
                           "tov": num(gv("TO")), "fgm": fgm, "fga": fga, "tpa": tpa,
                           "ftm": ftm, "fta": fta, "starter": int(bool(a.get("starter")))}
                    teammates.append(rec); player_rows.append(rec)
            if teammates:
                pdt = pd.DataFrame(teammates).drop_duplicates(["pid"], keep="first")
                played = pdt[pdt["dnp"] == 0]
                tot = {c: float(np.nansum(played[c].to_numpy(float))) for c in
                       ["pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "ast", "blk", "stl", "pf", "tov"]}
                tot["min"] = float(np.nansum(played["min"].to_numpy(float)))
                game_team_data.append((team, tot))
        if len(game_team_data) == 2:
            for i, (team, tot) in enumerate(game_team_data):
                opp, o = game_team_data[1 - i]
                rec = {"gid": gid, "date": date_et, "team": team, "opp": opp}
                rec.update(tot)
                for k in ["pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "ast", "blk", "stl", "pf", "tov", "min"]:
                    rec["o_" + k] = o[k]
                team_rows.append(rec)
    box_p = pd.DataFrame(player_rows).drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    box_team = pd.DataFrame(team_rows).drop_duplicates(["gid", "team"]).reset_index(drop=True)
    tmap = box_team[["gid", "team", "opp"]].drop_duplicates(["gid", "team"])
    opp_map = {(str(r.gid), str(r.team)): str(r.opp) for r in tmap.itertuples(index=False)}
    box_p["opp"] = [opp_map.get((str(g), str(t)), "") for g, t in zip(box_p["gid"], box_p["team"])]
    return box_p, box_team

# ---------- player role prior table ----------
def build_player_roles(box_p):
    pf = pickle.load(open(os.path.join(ROOT, "data/nba_factors/player_features.pkl"), "rb"))
    pf["gid"] = pf["gid"].astype(str); pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].map(norm_team)
    pf["date"] = pd.to_datetime(pf["date"]).dt.strftime("%Y-%m-%d")
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "tpa", "fta", "tov", "stl", "blk", "pf", "starter", "dnp", "height"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce")
    pf["season"] = "20" + pf["season"].astype(str).str[-2:] + "-" + (pf["season"].astype(int) + 1).astype(str).str[-2:]
    cols = ["gid", "pid", "team", "date", "season", "starter", "dnp", "min", "pts", "reb", "ast", "tpm",
            "fga", "tpa", "fta", "tov", "stl", "blk", "pf", "height"]
    a = pf[[c for c in cols if c in pf.columns]].copy()
    bp = box_p.copy()
    bp["season"] = "2026-27"; bp["height"] = np.nan
    for c in cols:
        if c not in bp.columns:
            bp[c] = np.nan
    b = bp[cols].copy()
    allp = pd.concat([a, b], ignore_index=True)
    allp = allp[allp["dnp"] == 0].copy()
    allp = allp.drop_duplicates(["gid", "pid"], keep="first")
    allp["date_ord"] = pd.to_datetime(allp["date"]).map(datetime.toordinal).astype(np.int32)
    allp["gid"] = allp["gid"].astype(str); allp["pid"] = allp["pid"].astype(str)
    allp = allp.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    # height carryforward per pid
    allp["height"] = allp.groupby("pid")["height"].ffill()
    g = allp.groupby("pid", sort=False)
    # date-level cumulative sums excluding current date
    sums = {}
    counts = {}
    for c in ["min", "pts", "ast", "reb", "fga", "tpa", "fta", "tov", "stl", "blk"]:
        allp["_x_" + c] = pd.to_numeric(allp[c], errors="coerce").fillna(0.0)
    # aggregate per player-date first, then map back
    d = allp.groupby(["pid", "date_ord"], as_index=False).agg(
        min=("min", "sum"), pts=("pts", "sum"), ast=("ast", "sum"), reb=("reb", "sum"),
        fga=("fga", "sum"), tpa=("tpa", "sum"), fta=("fta", "sum"), tov=("tov", "sum"),
        stl=("stl", "sum"), blk=("blk", "sum"), starter=("starter", "max"), ng=("gid", "count"))
    d = d.sort_values(["pid", "date_ord"]).reset_index(drop=True)
    gd = d.groupby("pid", sort=False)
    for c in ["min", "pts", "ast", "reb", "fga", "tpa", "fta", "tov", "stl", "blk"]:
        cs = gd[c].cumsum() - d[c]
        d["p_" + c] = cs
    d["p_ng"] = gd["ng"].cumsum() - d["ng"]
    d["p_starter"] = gd["starter"].cumsum() - d["starter"]
    # last-20-game rolling prior (shifted) using groupby rolling on min>0 games
    for c in ["min", "pts", "ast", "reb", "fga", "tpa", "fta", "tov", "stl", "blk", "starter"]:
        d["r_" + c] = gd[c].transform(lambda s: s.shift(1).rolling(20, min_periods=1).sum())
    d["r_ng"] = gd["ng"].transform(lambda s: s.shift(1).rolling(20, min_periods=1).sum())
    # role metrics from rolling window; shrink toward cumulative when few prior
    r_ng = d["r_ng"].fillna(0.0)
    r_min = d["r_min"].fillna(0.0)
    def ratio(num, den, default):
        return np.where(den > 1e-6, num / den, default)
    d["role_min_mean"] = ratio(d["r_min"], r_ng, np.nan)
    d["role_pts_pm"] = ratio(d["r_pts"], d["r_min"], 0.35)
    d["role_ast_pm"] = ratio(d["r_ast"], d["r_min"], 0.05)
    d["role_reb_pm"] = ratio(d["r_reb"], d["r_min"], 0.15)
    d["role_usage_pm"] = ratio(d["r_fga"] + 0.44 * d["r_fta"] + d["r_tov"] + 0.5 * d["r_ast"], d["r_min"], 0.55)
    d["role_tpa_rate"] = ratio(d["r_tpa"], d["r_fga"], 0.25)
    d["role_tpa_pm"] = ratio(d["r_tpa"], d["r_min"], 0.05)
    d["role_stocks_pm"] = ratio(d["r_stl"] + d["r_blk"], d["r_min"], 0.05)
    d["role_starter_rate"] = ratio(d["r_starter"], r_ng, 0.4)
    d["role_has_prior"] = (r_ng >= 1).astype(float)
    # height per pid
    ht = allp.groupby("pid")["height"].last()
    d["role_height"] = d["pid"].map(ht)
    # standardize role scores over all player-dates with prior
    ok = d["role_has_prior"] > 0
    def z(s):
        s = pd.to_numeric(s, errors="coerce")
        mu = float(s[ok].mean()); sd = float(s[ok].std()) or 1.0
        return ((s - mu) / sd).clip(-3, 3)
    d["z_usage"] = z(np.log1p(d["role_usage_pm"]))
    d["z_ast"] = z(np.log1p(d["role_ast_pm"]))
    d["z_tpa"] = z(d["role_tpa_pm"])
    d["z_stocks"] = z(np.log1p(d["role_stocks_pm"]))
    d["z_reb"] = z(d["role_reb_pm"])
    d["z_height"] = z(d["role_height"].fillna(d["role_height"].median()))
    d["off_score"] = 0.6 * d["z_usage"] + 0.4 * d["z_ast"] + 0.25 * d["z_tpa"]
    d["def_score"] = 0.5 * d["z_stocks"] + 0.25 * d["z_reb"] + 0.35 * d["z_height"]
    d["is_nonshooter"] = ((d["role_tpa_rate"] < 0.15) | (d["role_tpa_pm"] < 0.025)).astype(float)
    d["is_offspec"] = (d["off_score"] > 0.6).astype(float)
    d["is_defspec"] = ((d["def_score"] > 0.6) & (d["off_score"] < 0.2)).astype(float)
    d["star_score"] = d["role_min_mean"].fillna(0.0) * (d["role_pts_pm"] + 0.6 * d["role_ast_pm"] + 0.3 * d["role_reb_pm"])
    keep = ["pid", "date_ord", "role_min_mean", "role_pts_pm", "role_ast_pm", "role_reb_pm", "role_usage_pm",
            "role_tpa_rate", "role_tpa_pm", "role_stocks_pm", "role_starter_rate", "role_height",
            "off_score", "def_score", "is_nonshooter", "is_offspec", "is_defspec", "star_score", "role_has_prior"]
    role_tbl = d[keep].copy()
    log(f"roles: {len(role_tbl):,} player-date rows, players={role_tbl['pid'].nunique()}, prior cov={role_tbl['role_has_prior'].mean():.3f}")
    return role_tbl, allp

# ---------- starter map ----------
def build_starter_map(box_p, allp):
    sm = {}
    pf = pickle.load(open(os.path.join(ROOT, "data/nba_factors/player_features.pkl"), "rb"))
    pf["gid"] = pf["gid"].astype(str); pf["pid"] = pf["pid"].astype(str); pf["team"] = pf["team"].map(norm_team)
    st = pf[(pd.to_numeric(pf["starter"], errors="coerce") == 1) & (pd.to_numeric(pf["dnp"], errors="coerce") == 0)]
    for r in st.itertuples(index=False):
        sm.setdefault((str(r.gid), str(r.team)), set()).add(str(r.pid))
    bp = box_p[(box_p["starter"] == 1) & (box_p["dnp"] == 0)]
    for r in bp.itertuples(index=False):
        sm.setdefault((str(r.gid), str(r.team)), set()).add(str(r.pid))
    # fallback top5 minutes per gid/team from box_p
    bp2 = box_p[(box_p["dnp"] == 0)].copy()
    bp2["min"] = pd.to_numeric(bp2["min"], errors="coerce").fillna(0)
    for (g, t), gdf in bp2.groupby(["gid", "team"]):
        key = (str(g), str(t))
        if key not in sm or len(sm[key]) != 5:
            top = gdf.sort_values("min", ascending=False)["pid"].astype(str).head(5).tolist()
            if len(top) == 5:
                sm[key] = set(top)
    return sm

# ---------- PBP parser ----------
def process_pbp_file(path, kind, starter_map, role_lookup, gid_date):
    """Return list of team-game raw feature dicts."""
    try:
        d = json.load(open(path))
    except Exception:
        return []
    if kind == "slim":
        gid = str(d.get("id") or os.path.basename(path).split(".")[0])
        date_raw = str(d.get("date") or "")
        comps = d.get("competitors") or []
        team_abbr = {}; scores = {}
        for c in comps:
            team_abbr[str(c.get("id"))] = norm_team(c.get("abbr"))
            try: scores[c.get("homeAway")] = float(c.get("score"))
            except Exception: scores[c.get("homeAway")] = np.nan
        plays = d.get("plays") or []
    else:
        gid = str(d.get("id") or d.get("header", {}).get("id") or os.path.basename(path).split(".")[0])
        comp = (d.get("header", {}).get("competitions") or [{}])[0]
        date_raw = str(comp.get("date") or d.get("date") or "")
        team_abbr = {}; scores = {}
        for c in comp.get("competitors", []) or []:
            team_abbr[str(c.get("team", {}).get("id"))] = norm_team(c.get("team", {}).get("abbreviation"))
            try: scores[c.get("homeAway")] = float(c.get("score"))
            except Exception: scores[c.get("homeAway")] = np.nan
        plays = d.get("plays") or []
    try:
        date_et = datetime.fromisoformat(date_raw.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
    except Exception:
        date_et = date_raw[:10]
    if not date_et or date_et == "None":
        date_et = gid_date.get(gid, "")
    team_ids = sorted(team_abbr.keys())
    if len(team_ids) != 2:
        return []
    # determine home/away abbr
    if kind == "slim":
        home_abbr = next((norm_team(c.get("abbr")) for c in comps if c.get("homeAway") == "home"), None)
        away_abbr = next((norm_team(c.get("abbr")) for c in comps if c.get("homeAway") == "away"), None)
        id2abbr = {str(c.get("id")): norm_team(c.get("abbr")) for c in comps}
    else:
        home_comp = next((c for c in comp.get("competitors", []) if c.get("homeAway") == "home"), None)
        away_comp = next((c for c in comp.get("competitors", []) if c.get("homeAway") == "away"), None)
        home_abbr = norm_team(home_comp["team"].get("abbreviation")) if home_comp else None
        away_abbr = norm_team(away_comp["team"].get("abbreviation")) if away_comp else None
        id2abbr = {str(c["team"].get("id")): norm_team(c["team"].get("abbreviation")) for c in comp.get("competitors", [])}
    if home_abbr is None or away_abbr is None or home_abbr == away_abbr:
        return []
    final_home = scores.get("home"); final_away = scores.get("away")
    if not np.isfinite(final_home) or not np.isfinite(final_away):
        # try derive from last play score
        for p in reversed(plays):
            if kind == "slim":
                hh, aa = p.get("h"), p.get("a")
            else:
                hh, aa = p.get("homeScore"), p.get("awayScore")
            if hh is not None and aa is not None:
                try:
                    final_home, final_away = float(hh), float(aa); break
                except Exception:
                    pass
    if not np.isfinite(final_home) or not np.isfinite(final_away):
        return []
    teams = {home_abbr: away_abbr, away_abbr: home_abbr}
    starters = {}
    for t in teams:
        s = starter_map.get((gid, t), set())
        if len(s) != 5:
            continue
        starters[t] = set(s)
    if len(starters) != 2:
        return []
    lineup = {t: set(starters[t]) for t in starters}
    # roles lookup by (pid, date_ord)
    date_ord = datetime.strptime(date_et, "%Y-%m-%d").toordinal() if date_et else 0
    def role(pid):
        return role_lookup.get((str(pid), date_ord))
    # events & time
    events = []
    prev_abs = 0.0
    home_score = 0.0; away_score = 0.0
    for p in plays:
        if kind == "slim":
            per = p.get("p"); clk = p.get("c"); typ = str(p.get("t") or ""); tm = p.get("tm")
            hh, aa = p.get("h"), p.get("a")
            ath = p.get("ath") or []
            txt = str(p.get("x") or "")
        else:
            per = (p.get("period") or {}).get("number")
            clk = (p.get("clock") or {}).get("displayValue")
            typ = str((p.get("type") or {}).get("text") or "")
            tm = (p.get("team") or {}).get("id")
            hh, aa = p.get("homeScore"), p.get("awayScore")
            ath = [str((x.get("athlete") or {}).get("id")) for x in (p.get("participants") or [])]
            txt = str(p.get("text") or "")
        try:
            per = int(per)
        except Exception:
            continue
        rem = clock_to_sec(clk)
        if rem is None:
            continue
        if per <= 4:
            plen = 720.0; pstart = (per - 1) * 720.0
        else:
            plen = 300.0; pstart = 2880.0 + (per - 5) * 300.0
        rem = max(0.0, min(rem, plen))
        t_abs = pstart + (plen - rem)
        if hh is not None and aa is not None:
            try:
                nh, na = float(hh), float(aa)
                # score before this play is previous known score; update after event
            except Exception:
                nh, na = home_score, away_score
        else:
            nh, na = home_score, away_score
        is_sub = "substitution" in typ.lower()
        events.append({"per": per, "rem": rem, "t": t_abs, "typ": typ, "is_sub": is_sub,
                       "team": id2abbr.get(str(tm), ""), "ath": ath, "h": nh, "a": na, "txt": txt})
        home_score, away_score = nh, na
        prev_abs = t_abs
    if not events:
        return []
    # intervals and accumulators
    acc = {t: defaultdict(float) for t in starters}
    # interval detail for closing lineup post-processing
    intervals = {t: [] for t in starters}
    sub_counts = {t: defaultdict(float) for t in starters}
    cur_h, cur_a = 0.0, 0.0
    prev_t = 0.0
    # role caching
    def is_star_set(t, lineup_set, roles_played):
        # stars = top 2 by star_score among players on team with prior roles; use all team players known in role table? use current lineup+starters+subbed-in seen
        cand = []
        for pid in roles_played[t]:
            r = role(pid)
            if r is not None:
                cand.append((r.get("star_score", 0.0), pid))
        cand.sort(reverse=True)
        return set(pid for _, pid in cand[:2])
    roles_played = {t: set(starters[t]) for t in starters}
    # first pass events to collect team players
    seen_players = {t: set(starters[t]) for t in starters}
    # process events in order; use score before event for interval
    for ev in events:
        t = ev["t"]
        dt = max(0.0, t - prev_t)
        if dt > 0 and ev["per"] == 4:
            # interval [prev_t, t] in Q4
            margin = cur_h - cur_a
            close_game = abs(final_home - final_away) <= 5.0
            clutch_state = (abs(margin) <= 5.0) and (ev["rem"] <= 300.0 + 1e-9)
            # use time mid? use score at end of interval; good approx
            for tm in starters:
                lu = lineup[tm]
                if not lu:
                    continue
                sec_per_player = dt
                # starter count
                n_st = len(lu & starters[tm])
                n_players = max(len(lu), 1)
                # star ids not computed until after all events? use provisional from seen players so far
                acc[tm]["_q4_secs"] += dt
                acc[tm]["_q4_starter_secs"] += n_st * sec_per_player
                acc[tm]["_q4_players_secs"] += n_players * sec_per_player
                if close_game:
                    acc[tm]["_q4_close_secs"] += dt
                    acc[tm]["_q4_close_starter_secs"] += n_st * sec_per_player
                    acc[tm]["_q4_close_players_secs"] += n_players * sec_per_player
                    intervals[tm].append((t, ev["per"], ev["rem"], margin, set(lu), close_game, clutch_state))
                if clutch_state:
                    acc[tm]["_clutch_secs"] += dt
                    acc[tm]["_clutch_starter_secs"] += n_st * sec_per_player
                    acc[tm]["_clutch_players_secs"] += n_players * sec_per_player
        prev_t = t
        if ev["is_sub"]:
            tm = ev["team"]
            if tm in lineup and len(ev["ath"]) >= 2:
                enter = str(ev["ath"][0]); exitp = str(ev["ath"][1])
                seen_players[tm].add(enter); seen_players[tm].add(exitp)
                # context flags
                margin = cur_h - cur_a
                close_game = abs(final_home - final_away) <= 5.0
                in_q4 = ev["per"] == 4
                clutch_state = in_q4 and (abs(margin) <= 5.0) and (ev["rem"] <= 300.0 + 1e-9)
                if in_q4:
                    sub_counts[tm]["q4_subs"] += 1
                    if close_game:
                        sub_counts[tm]["q4_close_subs"] += 1
                    if clutch_state:
                        sub_counts[tm]["q4_clutch_subs"] += 1
                re_ = role(enter); rx_ = role(exitp)
                if re_ is not None and rx_ is not None:
                    off_diff = re_.get("off_score", 0.0) - rx_.get("off_score", 0.0)
                    def_diff = re_.get("def_score", 0.0) - rx_.get("def_score", 0.0)
                    pp_swap = (off_diff < -0.2) and (def_diff > 0.2)
                    nonshoot_bench = (rx_.get("is_nonshooter", 0.0) > 0.5) and (re_.get("is_nonshooter", 0.0) < 0.5)
                    nonshoot_exit = rx_.get("is_nonshooter", 0.0) > 0.5
                    shooter_enter = re_.get("off_score", 0.0) > rx_.get("off_score", 0.0) + 0.2
                    if in_q4:
                        if pp_swap: sub_counts[tm]["q4_offdef_swaps"] += 1
                        if nonshoot_bench: sub_counts[tm]["q4_nonshooter_bench"] += 1
                        if nonshoot_exit: sub_counts[tm]["q4_nonshooter_exit"] += 1
                        if shooter_enter: sub_counts[tm]["q4_shooter_enter"] += 1
                    if in_q4 and close_game:
                        if pp_swap: sub_counts[tm]["q4_close_offdef_swaps"] += 1
                        if nonshoot_bench: sub_counts[tm]["q4_close_nonshooter_bench"] += 1
                        if nonshoot_exit: sub_counts[tm]["q4_close_nonshooter_exit"] += 1
                        if shooter_enter: sub_counts[tm]["q4_close_shooter_enter"] += 1
                    if clutch_state:
                        if pp_swap: sub_counts[tm]["q4_clutch_offdef_swaps"] += 1
                        if nonshoot_bench: sub_counts[tm]["q4_clutch_nonshooter_bench"] += 1
                        if nonshoot_exit: sub_counts[tm]["q4_clutch_nonshooter_exit"] += 1
                        if shooter_enter: sub_counts[tm]["q4_clutch_shooter_enter"] += 1
                lineup[tm].discard(exitp)
                lineup[tm].add(enter)
        cur_h, cur_a = ev["h"], ev["a"]
    # post-process per team
    rows = []
    for tm in starters:
        opp = teams[tm]
        final_margin = (final_home - final_away) if tm == home_abbr else (final_away - final_home)
        close_game = abs(final_home - final_away) <= 5.0
        # closing five = lineup at end of Q4 (use last Q4 interval lineup; else final lineup)
        q4_ints = intervals[tm]
        closing5 = set(q4_ints[-1][4]) if q4_ints else set(lineup[tm])
        # stars among all team players in game (seen_players), top-2 prior star_score
        star_cand = []
        for pid in seen_players[tm]:
            r = role(pid)
            if r is not None:
                star_cand.append((r.get("star_score", 0.0), pid))
        star_cand.sort(reverse=True)
        stars = set(pid for _, pid in star_cand[:2]) if star_cand else set()
        rec = {"gid": gid, "date": date_et, "team": tm, "opp": opp,
               "final_margin": final_margin, "close_game": float(close_game)}
        q4_secs = acc[tm]["_q4_secs"]
        q4_st_secs = acc[tm]["_q4_starter_secs"]
        q4_pl_secs = acc[tm]["_q4_players_secs"] or 1.0
        rec["q4_close_secs"] = acc[tm]["_q4_close_secs"]
        rec["q4_close_starter_share"] = (acc[tm]["_q4_close_starter_secs"] / max(acc[tm]["_q4_close_players_secs"], 1.0)) if close_game else np.nan
        rec["q4_clutch_secs"] = acc[tm]["_clutch_secs"]
        rec["q4_clutch_starter_share"] = (acc[tm]["_clutch_starter_secs"] / max(acc[tm]["_clutch_players_secs"], 1.0)) if acc[tm]["_clutch_secs"] > 0 else np.nan
        # closing lineup retention metrics on Q4 close intervals
        if q4_ints:
            last5 = [x for x in q4_ints if x[3] == x[3] and x[1] == 4 and x[2] <= 300.0 + 1e-9]
            final2 = [x for x in q4_ints if x[2] <= 120.0 + 1e-9]
            # interval weights: use next start - start or 5 if last
            def wt(lst, idx):
                if not lst: return 0.0, 0.0
                tot = 0.0; hit = 0.0
                for j, x in enumerate(lst):
                    t0 = x[0]
                    # use next interval start within list or +10
                    t1 = lst[j + 1][0] if j + 1 < len(lst) else t0 + 5.0
                    d = max(0.0, t1 - t0)
                    if d <= 0: d = 5.0
                    tot += d
                    if idx(x[4]): hit += d
                return hit, tot
            h5, t5 = wt(last5, lambda lu: len(lu & closing5) >= 4)
            he, te = wt(last5, lambda lu: len(lu & closing5) == 5)
            h2, t2 = wt(final2, lambda lu: len(lu & closing5) >= 4)
            rec["closing5_retention_last5"] = h5 / t5 if t5 > 0 else np.nan
            rec["closing5_exact_last5"] = he / te if te > 0 else np.nan
            rec["closing5_retention_final2"] = h2 / t2 if t2 > 0 else np.nan
            # star metrics
            if stars:
                h_off, t_off = wt(q4_ints, lambda lu: len(lu & stars) < len(stars))
                early = [x for x in q4_ints if x[2] >= 360.0 - 1e-9]
                eh, et = wt(early, lambda lu: len(lu & stars) < len(stars))
                f3 = [x for x in q4_ints if x[2] <= 180.0 + 1e-9]
                fh, ft = wt(f3, lambda lu: len(lu & stars) >= len(stars))
                rec["star_q4_off_share_close"] = h_off / t_off if t_off > 0 else np.nan
                rec["star_q4_early_off_share_close"] = eh / et if et > 0 else np.nan
                rec["star_closing_presence_final3"] = fh / ft if ft > 0 else np.nan
                # longest continuous run star off
                best = 0.0; run = 0.0
                for j, x in enumerate(q4_ints):
                    t0 = x[0]; t1 = q4_ints[j + 1][0] if j + 1 < len(q4_ints) else t0 + 5.0
                    d = max(0.0, t1 - t0) or 5.0
                    if len(x[4] & stars) < len(stars):
                        run += d; best = max(best, run)
                    else:
                        run = 0.0
                rec["star_q4_longest_off_secs_close"] = best
            # closing five roles
            c_3pa = []; c_ht = []; c_od = []
            for pid in closing5:
                r = role(pid)
                if r is not None:
                    c_3pa.append(r.get("role_tpa_rate", np.nan))
                    c_ht.append(r.get("role_height", np.nan))
                    c_od.append(r.get("def_score", 0.0) - r.get("off_score", 0.0))
            rec["closing5_3pa_rate"] = float(np.nanmean(c_3pa)) if c_3pa else np.nan
            rec["closing5_height"] = float(np.nanmean(c_ht)) if c_ht else np.nan
            rec["closing5_offdef_balance"] = float(np.nanmean(c_od)) if c_od else np.nan
            rec["closing5_starter_count"] = float(len(closing5 & starters[tm]))
            rec["q4_close_distinct_players"] = float(len(set().union(*[x[4] for x in q4_ints]))) if q4_ints else np.nan
        # sub counts
        sc = sub_counts[tm]
        rec["q4_subs"] = sc.get("q4_subs", 0.0)
        rec["q4_close_subs"] = sc.get("q4_close_subs", 0.0)
        rec["q4_clutch_subs"] = sc.get("q4_clutch_subs", 0.0)
        rec["q4_offdef_swaps"] = sc.get("q4_offdef_swaps", 0.0)
        rec["q4_close_offdef_swaps"] = sc.get("q4_close_offdef_swaps", 0.0)
        rec["q4_clutch_offdef_swaps"] = sc.get("q4_clutch_offdef_swaps", 0.0)
        rec["q4_nonshooter_bench"] = sc.get("q4_nonshooter_bench", 0.0)
        rec["q4_close_nonshooter_bench"] = sc.get("q4_close_nonshooter_bench", 0.0)
        rec["q4_clutch_nonshooter_bench"] = sc.get("q4_clutch_nonshooter_bench", 0.0)
        rec["q4_close_nonshooter_exit"] = sc.get("q4_close_nonshooter_exit", 0.0)
        rec["q4_clutch_nonshooter_exit"] = sc.get("q4_clutch_nonshooter_exit", 0.0)
        rec["q4_offdef_swap_rate_close"] = sc.get("q4_close_offdef_swaps", 0.0) / max(sc.get("q4_close_subs", 0.0), 1.0)
        rec["q4_nonshooter_bench_rate_close"] = sc.get("q4_close_nonshooter_bench", 0.0) / max(sc.get("q4_close_subs", 0.0), 1.0)
        rec["q4_offdef_swap_rate_clutch"] = sc.get("q4_clutch_offdef_swaps", 0.0) / max(sc.get("q4_clutch_subs", 0.0), 1.0)
        rec["q4_nonshooter_bench_rate_clutch"] = sc.get("q4_clutch_nonshooter_bench", 0.0) / max(sc.get("q4_clutch_subs", 0.0), 1.0)
        rows.append(rec)
    return rows

def main():
    box_p, box_team = parse_box_multi()
    log(f"box_p={box_p.shape} box_team={box_team.shape} dates {box_p['date'].min()}..{box_p['date'].max()}")
    role_tbl, allp = build_player_roles(box_p)
    role_tbl["date_ord"] = role_tbl["date_ord"].astype(int)
    # role lookup dict of dicts (ok size ~80k)
    role_lookup = {}
    for r in role_tbl.itertuples(index=False):
        role_lookup[(str(r.pid), int(r.date_ord))] = {
            "off_score": r.off_score, "def_score": r.def_score,
            "is_nonshooter": r.is_nonshooter, "is_offspec": r.is_offspec, "is_defspec": r.is_defspec,
            "star_score": r.star_score, "role_tpa_rate": r.role_tpa_rate, "role_height": r.role_height,
        }
    starter_map = build_starter_map(box_p, allp)
    log(f"starter maps={len(starter_map)}")
    # gid date fallback from box_p
    gid_date = box_p.drop_duplicates("gid").set_index("gid")["date"].to_dict()
    # summary_slim dates from json only; process all files
    rows = []
    files = [(p, "slim") for p in sorted(glob.glob(os.path.join(ROOT, "data/nba_factors/summary_slim/*.json")))]
    files += [(p, "v2") for p in sorted(glob.glob(os.path.join(ROOT, "data/raw/nba_v2/summary/*.json")))]
    n_fail = 0
    for i, (p, k) in enumerate(files):
        try:
            rr = process_pbp_file(p, k, starter_map, role_lookup, gid_date)
            if not rr:
                n_fail += 1
            rows.extend(rr)
        except Exception as e:
            n_fail += 1
        if (i + 1) % 200 == 0:
            log(f"pbp {i+1}/{len(files)} rows={len(rows)} fail={n_fail}")
    df = pd.DataFrame(rows)
    log(f"pbp raw team-games={len(df)} fail_files={n_fail} games={df['gid'].nunique() if len(df) else 0}")
    if len(df):
        df["season"] = np.where(df["date"] >= "2026-07-01", "2026-27", "2025-26")
        print(df.groupby("season")[["close_game", "q4_close_secs", "closing5_retention_last5", "q4_close_starter_share",
                                    "star_q4_off_share_close", "q4_close_offdef_swaps", "q4_close_nonshooter_bench"]].mean().to_string())
        print("nonnull frac", df[["closing5_retention_last5", "q4_close_starter_share", "star_q4_off_share_close",
                                  "q4_close_offdef_swaps", "q4_close_nonshooter_bench"]].notna().mean().round(3).to_dict())
    df.to_parquet(os.path.join(HERE, "_fbq476_pbp_raw_test.parquet"), index=False)
    role_tbl.to_parquet(os.path.join(HERE, "_fbq476_roles_test.parquet"), index=False)
    log("done")

if __name__ == "__main__":
    main()
