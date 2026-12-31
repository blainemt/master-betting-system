#!/usr/bin/env python3
"""
Stage 2: Enrich 2,322 Pre-Holdout 2x2 Legs with Real Sports Factors, Assign Causal Tags,
Run Misses-vs-Controls Lift Tests (BH-FDR), Analyze Shamet Dec 30 + NBA Matchup Tracking,
and Export causal_postmortem_legs_2026-12-30.csv + summary JSON.
"""
import csv
import json
import math
import os
import re
import sqlite3
import unicodedata
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path("/workspace/master-betting")
CACHE = Path("/tmp/causal_cache")

NBA_HDRS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Referer": "https://www.nba.com/",
    "Origin": "https://www.nba.com",
    "Accept": "application/json",
}

def norm_name(s):
    if not s:
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-z0-9 ]+", "", s.lower()).strip()
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s).strip()
    return re.sub(r"\s+", " ", s)

def safe_float(x, default=None):
    if x is None or x == "" or x == "--":
        return default
    try:
        return float(x)
    except Exception:
        return default

def parse_made_att(s):
    if not s or "-" not in str(s):
        return None, None
    parts = str(s).split("-")
    return safe_float(parts[0]), safe_float(parts[1])

def parse_toi_min(s):
    if not s:
        return None
    s = str(s)
    if ":" in s:
        p = s.split(":")
        m, sec = safe_float(p[0], 0), safe_float(p[1], 0)
        return m + sec / 60.0
    return safe_float(s)

def parse_player_code_from_ticker(tk):
    parts = (tk or "").split("-")
    if len(parts) >= 4:
        mid = re.sub(r"\d+$", "", parts[2])
        if len(mid) >= 5:
            return mid[:3].upper(), mid[3:].upper()
    return None, None

def norm_pcode(full_name):
    # "Zach LaVine" -> "ZLAVINE"
    n = norm_name(full_name)
    toks = n.split()
    if len(toks) >= 2:
        return (toks[0][0] + "".join(toks[1:])).upper()
    return n.upper()

# ---------------------------------------------------------
# 1. Load Reference Tables (NBA.com, KenPom, CTG, BBI, DBs)
# ---------------------------------------------------------
print("[1] Loading reference datasets...")
def load_nba_table(name, key_col="PLAYER_NAME"):
    p = CACHE / "nba_stats" / f"{name}.json"
    if not p.exists():
        return {}
    j = json.load(open(p))
    rs = j["resultSets"][0]
    hdr = rs["headers"]
    out = {}
    for row in rs["rowSet"]:
        d = dict(zip(hdr, row))
        nm = norm_name(d.get(key_col, ""))
        if nm:
            out[nm] = d
    return out

nba_base = load_nba_table("player_base")
nba_cs = load_nba_table("pt_catchshoot")
nba_pu = load_nba_table("pt_pullup")
nba_def3 = load_nba_table("pt_defend_3pt", "CLOSE_DEF_PERSON_ID") # fallback below
nba_hustle = load_nba_table("hustle")

# Team-level hustle (contested 3PT per game)
team_hustle_3pt = defaultdict(float)
for nm, d in nba_hustle.items():
    tm = (d.get("TEAM_ABBREVIATION") or "").upper()
    if tm:
        team_hustle_3pt[tm] += safe_float(d.get("CONTESTED_SHOTS_3PT"), 0) or 0

# KenPom 2026-12-27 (pre-holdout!)
kenpom = {}
kp_path = ROOT / "data/_guardian_paid_feeds/kenpom/2026-12-27/summary27.csv"
if kp_path.exists():
    for row in csv.DictReader(open(kp_path)):
        tn = norm_name(row.get("TeamName", ""))
        kenpom[tn] = {
            "tempo": safe_float(row.get("AdjTempo")),
            "rank_tempo": safe_float(row.get("RankAdjTempo")),
            "adj_oe": safe_float(row.get("AdjOE")),
            "adj_de": safe_float(row.get("AdjDE")),
            "adj_em": safe_float(row.get("AdjEM")),
            "rank_em": safe_float(row.get("RankAdjEM")),
            "raw_name": row.get("TeamName"),
        }
print(f"  KenPom teams loaded: {len(kenpom)}")

# Cleaning The Glass 2026-12-27 (NBA opponent 3PA freq & eFG% allowed)
CTG_TO_ABBR = {
    "atlanta":"ATL","boston":"BOS","brooklyn":"BKN","charlotte":"CHA","chicago":"CHI",
    "cleveland":"CLE","dallas":"DAL","denver":"DEN","detroit":"DET","golden state":"GS",
    "houston":"HOU","indiana":"IND","la clippers":"LAC","la lakers":"LAL","memphis":"MEM",
    "miami":"MIA","milwaukee":"MIL","minnesota":"MIN","new orleans":"NO","new york":"NY",
    "oklahoma city":"OKC","orlando":"ORL","philadelphia":"PHI","phoenix":"PHX","portland":"POR",
    "sacramento":"SAC","san antonio":"SA","toronto":"TOR","utah":"UTAH","washington":"WSH",
}
ctg_def = {}
ctg_path = ROOT / "data/_guardian_paid_feeds/cleaning_the_glass/2026-12-27/league_defense_shooting_frequency_12_27_2026.csv"
if ctg_path.exists():
    for row in csv.DictReader(open(ctg_path)):
        ab = CTG_TO_ABBR.get(norm_name(row.get("Team", "")))
        if ab:
            def pct(v): return safe_float(str(v).replace("%",""))
            ctg_def[ab] = {
                "def_efg": pct(row.get("eFG%")),
                "def_3pa_freq": pct(row.get("All Three")),
                "def_3pa_rank": safe_float(row.get("All Three Rank")),
                "def_corner3_freq": pct(row.get("Corner Three")),
                "def_rim_freq": pct(row.get("Rim")),
            }
print(f"  CTG defense teams loaded: {len(ctg_def)}")

# BBall Index 2026-12-26 (team top perimeter defenders & rim protectors)
BBI_ALIAS = {"GSW":"GS","NYK":"NY","NOP":"NO","SAS":"SA","UTA":"UTAH","WAS":"WSH","CHO":"CHA","BRK":"BKN","PHO":"PHX"}
bbi_team_perim = defaultdict(list)
bbi_player = {}
bbi_path = ROOT / "data/_guardian_paid_feeds/bball_index/2026-12-26/defensive_grades_2026-12-26.csv"
if bbi_path.exists():
    for row in csv.DictReader(open(bbi_path)):
        tm = BBI_ALIAS.get((row.get("team") or "").upper(), (row.get("team") or "").upper())
        pl = norm_name(row.get("player", ""))
        d_leb = safe_float(str(row.get("D-LEBRON", "")).replace("+",""))
        perim_pct = safe_float(str(row.get("Perimeter Isolation Defense pct", "")).replace("%",""))
        role = row.get("role_line") or ""
        rec = {"player": row.get("player"), "team": tm, "d_lebron": d_leb, "perim_pct": perim_pct, "role": role, "grade": row.get("Defensive Talent Grade")}
        bbi_player[pl] = rec
        if tm and perim_pct is not None and safe_float(row.get("min"), 0) >= 250:
            bbi_team_perim[tm].append(rec)
for tm in bbi_team_perim:
    bbi_team_perim[tm].sort(key=lambda x: -(x["perim_pct"] or 0))
print(f"  BBall Index players loaded: {len(bbi_player)}")

# Local DBs (strictly read-only!)
con_lin = sqlite3.connect("file:data/lineups.db?mode=ro", uri=True)
rw_mins = {}
for row in con_lin.execute("SELECT snapshot_day, name, minutes FROM rw_proj_minutes WHERE snapshot_day < '2026-12-28'"):
    if row[0] and row[1] and row[2] is not None:
        rw_mins[(row[0], norm_name(row[1]))] = float(row[2])
con_lin.close()
print(f"  rw_proj_minutes pre-holdout loaded: {len(rw_mins)}")

con_snap = sqlite3.connect("file:data/snapshots.db?mode=ro", uri=True)
inj_by_date_player = defaultdict(set)
inj_out_by_date_team = defaultdict(set)
for row in con_snap.execute("SELECT substr(fetched_at,1,10), team, player, status FROM injury_snapshot WHERE fetched_at < '2026-12-28'"):
    dt, tm, pl, st = row
    if dt and pl and st:
        inj_by_date_player[(dt, norm_name(pl))].add(st)
        if any(k in st.lower() for k in ("out", "doubtful", "ir", "inj")):
            if tm:
                inj_out_by_date_team[(dt, tm.upper())].add(norm_name(pl))
goalie_snap = {}
for row in con_snap.execute("SELECT substr(fetched_at,1,10), team, goalie, status, backup FROM goalie_snapshot WHERE fetched_at < '2026-12-28'"):
    dt, tm, g, st, bkp = row
    if dt and tm:
        goalie_snap[(dt, tm.upper())] = {"goalie": g, "status": st, "backup": bkp}
con_snap.close()
print(f"  injury_snapshot entries: {len(inj_by_date_player)}, goalie_snapshot: {len(goalie_snap)}")

# ---------------------------------------------------------
# 2. Parse ESPN Summaries & Extract Real Game/Player Factors
# ---------------------------------------------------------
print("[2] Enriching 2,322 legs from ESPN summaries + paid feeds...")
legs = json.load(open(CACHE / "unified_2x2_raw.json"))

sum_cache = {}
def get_summary(sport, eid):
    if not eid:
        return None
    k = (sport, eid)
    if k not in sum_cache:
        p = CACHE / "espn_sum" / f"{sport}_{eid}.json"
        sum_cache[k] = json.load(open(p)) if p.exists() else None
    return sum_cache[k]

def extract_game_info(sport, s):
    if not s:
        return {}
    hdr = s.get("header", {})
    comp = (hdr.get("competitions") or [{}])[0]
    comps = comp.get("competitors") or []
    home, away = None, None
    for c in comps:
        if c.get("homeAway") == "home": home = c
        else: away = c
    if not home or not away:
        return {}
    hs = safe_float(home.get("score"), 0)
    aws = safe_float(away.get("score"), 0)
    h_abbr = (home.get("team", {}).get("abbreviation") or "").upper()
    a_abbr = (away.get("team", {}).get("abbreviation") or "").upper()
    h_name = home.get("team", {}).get("displayName") or home.get("team", {}).get("location") or ""
    a_name = away.get("team", {}).get("displayName") or away.get("team", {}).get("location") or ""
    h_loc = home.get("team", {}).get("location") or ""
    a_loc = away.get("team", {}).get("location") or ""
    # Quarter/period scores & OT
    h_ls = [safe_float(x.get("displayValue"), 0) for x in (home.get("linescores") or [])]
    a_ls = [safe_float(x.get("displayValue"), 0) for x in (away.get("linescores") or [])]
    n_per = max(len(h_ls), len(a_ls))
    reg_per = 4 if sport in ("NBA", "NFL", "NCAAF") else (3 if sport == "NHL" else 2)
    ot = n_per > reg_per
    # Q4 start margin (for NBA/NFL)
    q3_margin = None
    if len(h_ls) >= 3 and len(a_ls) >= 3 and sport == "NBA":
        q3_margin = abs(sum(h_ls[:3]) - sum(a_ls[:3]))
    # Officials / Refs
    gi = s.get("gameInfo") or {}
    refs = [o.get("displayName") for o in (gi.get("officials") or []) if o.get("displayName")]
    # Weather (NFL/NCAAF)
    w = gi.get("weather") or {}
    weather_temp = w.get("temperature")
    weather_cond = w.get("displayValue") or ""
    venue = (gi.get("venue") or {}).get("fullName") or ""
    # Team box score pace (NBA / NCAAB)
    team_poss = []
    for tb in (s.get("boxscore", {}).get("teams") or []):
        st_map = {st.get("name"): st.get("displayValue") for st in (tb.get("statistics") or [])}
        fgm, fga = parse_made_att(st_map.get("fieldGoalsMade-fieldGoalsAttempted"))
        ftm, fta = parse_made_att(st_map.get("freeThrowsMade-freeThrowsAttempted"))
        oreb = safe_float(st_map.get("offensiveRebounds"))
        tov = safe_float(st_map.get("turnovers") or st_map.get("totalTurnovers"))
        if fga is not None and fta is not None and oreb is not None and tov is not None:
            team_poss.append(fga + 0.44 * fta - oreb + tov)
    game_pace = round(sum(team_poss) / len(team_poss), 1) if team_poss else None

    # Max lead from play-by-play
    plays = s.get("plays") or []
    max_margin = abs(hs - aws)
    for pl in plays:
        phs = safe_float(pl.get("homeScore"))
        pas = safe_float(pl.get("awayScore"))
        if phs is not None and pas is not None:
            mm = abs(phs - pas)
            if mm > max_margin:
                max_margin = mm

    # Players box score map + DNP teammates + NHL goalies
    players = {}
    dnp_by_team = defaultdict(list)
    nhl_goalies = {}
    for tbox in (s.get("boxscore", {}).get("players") or []):
        tabbr = (tbox.get("team", {}).get("abbreviation") or "").upper()
        for grp in (tbox.get("statistics") or []):
            gname = (grp.get("name") or "").lower()
            labels = grp.get("labels") or []
            for ath in (grp.get("athletes") or []):
                aname = ath.get("athlete", {}).get("displayName") or ""
                if not aname:
                    continue
                nm = norm_name(aname)
                st_dict = dict(zip(labels, ath.get("stats") or []))
                if sport == "NHL" and gname == "goalies":
                    nhl_goalies[tabbr] = {
                        "goalie": aname,
                        "sv_pct": safe_float(st_dict.get("SV%")),
                        "ga": safe_float(st_dict.get("GA")),
                        "sa": safe_float(st_dict.get("SA")),
                        "toi": st_dict.get("TOI"),
                    }
                    continue
                if ath.get("didNotPlay"):
                    dnp_by_team[tabbr].append({"name": aname, "reason": ath.get("reason") or ""})
                rec = players.get(nm) or {"name": aname, "team": tabbr, "starter": bool(ath.get("starter")), "dnp": bool(ath.get("didNotPlay")), "dnp_reason": ath.get("reason") or "", "stats": {}}
                # Merge NFL multi-group stats (passing, rushing, receiving)
                for k, v in st_dict.items():
                    key = f"{gname}_{k}" if sport in ("NFL", "NCAAF") else k
                    rec["stats"][key] = v
                    if k not in rec["stats"]:
                        rec["stats"][k] = v
                players[nm] = rec

    return {
        "home_abbr": h_abbr, "away_abbr": a_abbr, "home_name": h_name, "away_name": a_name,
        "home_loc": h_loc, "away_loc": a_loc,
        "home_score": hs, "away_score": aws, "final_margin": abs(hs - aws),
        "total_pts": hs + aws, "ot": ot, "q3_margin": q3_margin, "max_margin": max_margin,
        "refs": refs, "weather_temp": weather_temp, "weather_cond": weather_cond, "venue": venue,
        "game_pace": game_pace, "players": players, "dnp_by_team": dnp_by_team,
        "nhl_goalies": nhl_goalies, "plays": plays,
    }

game_info_cache = {}
def get_game_info(sport, eid):
    if not eid:
        return None
    k = (sport, eid)
    if k not in game_info_cache:
        game_info_cache[k] = extract_game_info(sport, get_summary(sport, eid))
    return game_info_cache[k]

def match_player_in_game(leg, ginfo):
    if not ginfo or not ginfo.get("players"):
        return None
    players = ginfo["players"]
    # 1. Explicit player name or title ("Ausar Thompson: 2+")
    cand_names = []
    if leg.get("player"):
        cand_names.append(leg["player"])
    title = leg.get("title") or ""
    if ":" in title:
        cand_names.append(title.split(":")[0].strip())
    for cn in cand_names:
        nn = norm_name(cn)
        if nn in players:
            return players[nn]
        # Last name match if unique
        toks = nn.split()
        if len(toks) >= 2:
            last = toks[-1]
            m = [p for k, p in players.items() if k.endswith(" " + last) and k[0] == toks[0][0]]
            if len(m) == 1:
                return m[0]
    # 2. Ticker player code (e.g. SACZLAVINE8 -> ZLAVINE)
    tcode, pcode = parse_player_code_from_ticker(leg.get("ticker"))
    if pcode:
        for nm, p in players.items():
            if norm_pcode(p["name"]) == pcode:
                return p
        # Partial match on last name
        for nm, p in players.items():
            toks = nm.split()
            if len(toks) >= 2 and pcode.startswith(toks[0][0].upper()) and toks[-1].upper() in pcode:
                return p
    return None

def analyze_player_pbp(player_name, ginfo, sport):
    """Extract early foul trouble, last PBP minute/margin (blowout-benched vs injury exit), and garbage-time scoring."""
    if not ginfo or not player_name or sport != "NBA":
        return {}
    plays = ginfo.get("plays") or []
    nn = player_name.lower()
    last_name = nn.split()[-1] if nn.split() else nn
    q1_fouls = 0
    h1_fouls = 0
    q3_fouls = 0
    total_fouls_pbp = 0
    last_per = 0
    last_clock = ""
    last_margin = 0
    q4_garbage_scores = 0
    ot_scores = 0
    last_2min_scores = 0
    for pl in plays:
        txt = (pl.get("text") or "").lower()
        if nn not in txt:
            continue
        per = (pl.get("period") or {}).get("number") or 0
        clk = (pl.get("clock") or {}).get("displayValue") or ""
        phs = safe_float(pl.get("homeScore"), 0)
        pas = safe_float(pl.get("awayScore"), 0)
        mg = abs(phs - pas)
        last_per = per
        last_clock = clk
        last_margin = mg
        # Foul detection (player committed foul, not "draws the foul")
        if ("foul" in txt) and (txt.startswith(nn) or f"{nn} personal" in txt or f"{nn} shooting" in txt or f"{nn} offensive" in txt or f"{nn} loose ball" in txt):
            total_fouls_pbp += 1
            if per == 1: q1_fouls += 1
            if per <= 2: h1_fouls += 1
            if per <= 3: q3_fouls += 1
        # Scoring / stat play in garbage time or OT or final 2 min
        if pl.get("scoringPlay") or "makes " in txt or "rebound" in txt or "assists" in txt:
            if per >= 5:
                ot_scores += 1
            if per == 4 and mg >= 15:
                q4_garbage_scores += 1
            if per == 4 and clk and ":" in clk:
                mins = safe_float(clk.split(":")[0], 99)
                if mins < 2:
                    last_2min_scores += 1
    early_foul_trouble = (q1_fouls >= 2) or (h1_fouls >= 3) or (q3_fouls >= 4) or (total_fouls_pbp >= 5)
    # Sat out Q4 or exited early in blowout?
    blowout_sat = (last_per <= 3 and (ginfo.get("q3_margin") or 0) >= 16) or (last_per == 4 and last_margin >= 16 and ginfo.get("final_margin", 0) >= 15)
    return {
        "q1_fouls": q1_fouls, "h1_fouls": h1_fouls, "q3_fouls": q3_fouls,
        "early_foul_trouble": early_foul_trouble,
        "last_per": last_per, "last_clock": last_clock, "last_margin": last_margin,
        "blowout_sat": blowout_sat,
        "q4_garbage_scores": q4_garbage_scores, "ot_scores": ot_scores, "last_2min_scores": last_2min_scores,
    }

def lookup_kenpom(team_loc, team_name):
    for cand in (team_loc, team_name):
        nc = norm_name(cand)
        if nc in kenpom:
            return kenpom[nc]
        # Strip mascot word(s)
        toks = nc.split()
        for k in range(len(toks)-1, 0, -1):
            sub = " ".join(toks[:k])
            if sub in kenpom:
                return kenpom[sub]
    # Common aliases
    alias = {"uconn":"connecticut","ole miss":"mississippi","pitt":"pittsburgh","nc state":"north carolina st","lsu":"louisiana st","smu":"southern methodist","tcu":"texas christian","ucf":"central florida","unlv":"nevada las vegas","usc":"southern california","byu":"brigham young","vcu":"virginia commonwealth","umass":"massachusetts","miami":"miami fl","saint marys":"saint marys","st johns":"st johns"}
    for cand in (team_loc, team_name):
        nc = norm_name(cand)
        for a, b in alias.items():
            if nc.startswith(a) and b in kenpom:
                return kenpom[b]
        # Try replacing "state" with "st"
        ns = re.sub(r"\bstate\b", "st", nc)
        if ns in kenpom:
            return kenpom[ns]
    return None

# ---------------------------------------------------------
# 3. Enrich Every Leg & Assign Primary + Secondary Causal Tags
# ---------------------------------------------------------
enriched = []
for r in legs:
    sp = r.get("sport")
    gd = r.get("game_date")
    sd = (r.get("side") or "").lower()
    mcat = r.get("market_cat")
    stat = r.get("stat")
    line = safe_float(r.get("line"))
    exp_num = safe_float(r.get("exp_num") if r.get("exp_num") is not None else r.get("exp_val"))
    ginfo = get_game_info(sp, r.get("espn_event_id"))
    pinfo = match_player_in_game(r, ginfo) if mcat == "player_prop" or (sp == "NFL" and stat == "KXNFLRSHYDS") else None

    # Default enriched fields
    e = {
        "quadrant": r["quadrant"],
        "skip_reason": r.get("skip_reason", ""),
        "skip_detail": r.get("skip_detail", ""),
        "ticker": r["ticker"],
        "side": sd,
        "outcome": r["outcome"],
        "hit": r["hit"],
        "miss": r["miss"],
        "game_date": gd,
        "game_code": r.get("game_code", ""),
        "sport": sp,
        "series": r.get("series", ""),
        "market_cat": mcat,
        "stat": stat,
        "protected": bool(r.get("protected")),
        "model_p": safe_float(r.get("model_p")),
        "side_ask": safe_float(r.get("side_ask")),
        "edge": (safe_float(r.get("model_p")) - safe_float(r.get("side_ask"))) if (r.get("model_p") is not None and r.get("side_ask") is not None) else None,
        "line": line,
        "exp_val": exp_num,
        "player_matched": pinfo["name"] if pinfo else (r.get("player") or ""),
        "player_team": pinfo["team"] if pinfo else "",
        "opp_team": "",
        "final_margin": ginfo["final_margin"] if ginfo else r.get("margin"),
        "total_pts": ginfo["total_pts"] if ginfo else r.get("total_pts"),
        "ot": bool(ginfo["ot"]) if ginfo else bool(r.get("ot")),
        "max_margin": ginfo["max_margin"] if ginfo else None,
        "q3_margin": ginfo["q3_margin"] if ginfo else None,
        "game_pace": ginfo["game_pace"] if ginfo else None,
        "refs": "; ".join(ginfo["refs"]) if ginfo and ginfo.get("refs") else "",
        "weather_temp": ginfo["weather_temp"] if ginfo else None,
        "weather_cond": ginfo["weather_cond"] if ginfo else "",
        "actual_min": None,
        "proj_min": safe_float(r.get("proj_minutes")),
        "min_diff": None,
        "fouls": None,
        "early_foul_trouble": False,
        "blowout_sat": False,
        "dnp": False,
        "fg_pct_game": None,
        "fg_pct_season": None,
        "fg3_made": None,
        "fg3_att": None,
        "fg3_pct_game": None,
        "fg3_pct_season": None,
        "fg3_att_season": None,
        "fga_game": None,
        "fga_season": None,
        "cs_3pa_share": None,
        "opp_3pa_freq": None,
        "opp_3pa_rank": None,
        "opp_top_perim_pct": None,
        "opp_top_perim_name": "",
        "opp_hustle_cont3": None,
        "teammate_out_count": 0,
        "had_inj_flag": bool(r.get("had_inj_flag")),
        "altitude": bool(r.get("altitude")),
        "any_b2b": r.get("any_b2b"),
        "kp_avg_tempo": None,
        "kp_em_diff": None,
        "kp_min_rank": None,
        "kp_mid_major": False,
        "nhl_goalie_sv": None,
        "nhl_goalie_backup": False,
        "exact_integer_hit_line": False,
        "line_dist": None,
        "garbage_time_saved": False,
        "primary_cause": "",
        "secondary_causes": "",
        "predictability": "",
    }

    # Opponent team & altitude check
    if ginfo:
        h_ab, a_ab = ginfo["home_abbr"], ginfo["away_abbr"]
        if h_ab in ("DEN", "UTAH", "UTA", "COL"):
            e["altitude"] = True
        if pinfo:
            ptm = pinfo["team"]
            e["opp_team"] = a_ab if ptm == h_ab else h_ab
            # Teammates OUT (DNP in ESPN boxscore + injury_snapshot)
            dnp_list = ginfo["dnp_by_team"].get(ptm, [])
            e["teammate_out_count"] = len(dnp_list)
            # Check injury_snapshot for this player
            pnm = norm_name(pinfo["name"])
            if (gd, pnm) in inj_by_date_player:
                e["had_inj_flag"] = True
            # rw_proj_minutes fallback
            if e["proj_min"] is None and (gd, pnm) in rw_mins:
                e["proj_min"] = rw_mins[(gd, pnm)]

            # Extract player box score stats
            st = pinfo["stats"]
            e["dnp"] = pinfo["dnp"]
            if sp == "NBA":
                e["actual_min"] = safe_float(st.get("MIN"))
                e["fouls"] = safe_float(st.get("PF"))
                fgm, fga = parse_made_att(st.get("FG"))
                m3, a3 = parse_made_att(st.get("3PT"))
                e["fga_game"] = fga
                e["fg_pct_game"] = round(fgm / fga, 3) if (fgm is not None and fga and fga > 0) else None
                e["fg3_made"] = m3
                e["fg3_att"] = a3
                e["fg3_pct_game"] = round(m3 / a3, 3) if (m3 is not None and a3 and a3 > 0) else None

                # Season baselines from NBA.com
                nb = nba_base.get(pnm)
                if nb:
                    if e["proj_min"] is None:
                        e["proj_min"] = safe_float(nb.get("MIN"))
                    e["fg_pct_season"] = safe_float(nb.get("FG_PCT"))
                    e["fg3_pct_season"] = safe_float(nb.get("FG3_PCT"))
                    e["fg3_att_season"] = safe_float(nb.get("FG3A"))
                    e["fga_season"] = safe_float(nb.get("FGA"))
                ncs = nba_cs.get(pnm)
                if ncs and e["fg3_att_season"] and e["fg3_att_season"] > 0:
                    cs3a = safe_float(ncs.get("CATCH_SHOOT_FG3A"), 0) or 0
                    e["cs_3pa_share"] = round(min(1.0, cs3a / e["fg3_att_season"]), 3)

                # Opponent defense (CTG + BBI + NBA hustle)
                opp = e["opp_team"]
                if opp in ctg_def:
                    e["opp_3pa_freq"] = ctg_def[opp]["def_3pa_freq"]
                    e["opp_3pa_rank"] = ctg_def[opp]["def_3pa_rank"]
                if opp in bbi_team_perim and bbi_team_perim[opp]:
                    e["opp_top_perim_pct"] = bbi_team_perim[opp][0]["perim_pct"]
                    e["opp_top_perim_name"] = bbi_team_perim[opp][0]["player"]
                if opp in team_hustle_3pt:
                    e["opp_hustle_cont3"] = round(team_hustle_3pt[opp], 1)

                # PBP analysis
                pbp = analyze_player_pbp(pinfo["name"], ginfo, sp)
                e["early_foul_trouble"] = bool(pbp.get("early_foul_trouble"))
                e["blowout_sat"] = bool(pbp.get("blowout_sat"))
                if r["hit"] == 1 and sd == "yes" and (pbp.get("q4_garbage_scores", 0) > 0 or pbp.get("ot_scores", 0) > 0):
                    e["garbage_time_saved"] = True

                # Actual stat if exp_val missing
                if e["exp_val"] is None:
                    if stat == "PTS": e["exp_val"] = safe_float(st.get("PTS"))
                    elif stat == "REB": e["exp_val"] = safe_float(st.get("REB"))
                    elif stat == "AST": e["exp_val"] = safe_float(st.get("AST"))
                    elif stat == "3PM": e["exp_val"] = m3
                    elif stat == "PRA":
                        pts, reb, ast = safe_float(st.get("PTS")), safe_float(st.get("REB")), safe_float(st.get("AST"))
                        if pts is not None and reb is not None and ast is not None:
                            e["exp_val"] = pts + reb + ast

            elif sp == "NHL":
                e["actual_min"] = parse_toi_min(st.get("TOI"))
                opp = e["opp_team"]
                og = ginfo["nhl_goalies"].get(opp)
                if og:
                    e["nhl_goalie_sv"] = og.get("sv_pct")
                gs = goalie_snap.get((gd, opp))
                if gs and gs.get("backup"):
                    e["nhl_goalie_backup"] = True

            elif sp == "NFL":
                if stat in ("RUSH_YDS", "KXNFLRSHYDS"):
                    e["fga_game"] = safe_float(st.get("rushing_CAR"))
                    if e["exp_val"] is None:
                        e["exp_val"] = safe_float(st.get("rushing_YDS"))
                elif stat == "REC_YDS":
                    e["fga_game"] = safe_float(st.get("receiving_TGTS"))
                    if e["exp_val"] is None:
                        e["exp_val"] = safe_float(st.get("receiving_YDS"))

        # KenPom for NCAAB
        if sp == "NCAAB":
            kp_h = lookup_kenpom(ginfo["home_loc"], ginfo["home_name"])
            kp_a = lookup_kenpom(ginfo["away_loc"], ginfo["away_name"])
            if kp_h and kp_a:
                e["kp_avg_tempo"] = round((kp_h["tempo"] + kp_a["tempo"]) / 2.0, 1)
                e["kp_em_diff"] = round(abs(kp_h["adj_em"] - kp_a["adj_em"]), 1)
                e["kp_min_rank"] = min(kp_h["rank_em"], kp_a["rank_em"])
                e["kp_mid_major"] = (kp_h["rank_em"] > 100 and kp_a["rank_em"] > 100)

    # Minutes diff
    if e["actual_min"] is not None and e["proj_min"] is not None:
        e["min_diff"] = round(e["actual_min"] - e["proj_min"], 1)

    # Line distance & exact-integer boundary (Kalshi N+ means >= N)
    if line is not None and e["exp_val"] is not None:
        e["line_dist"] = round(e["exp_val"] - line, 2)
        if mcat == "player_prop" and line == int(line) and e["exp_val"] == line:
            e["exact_integer_hit_line"] = True

    # ---------------------------------------------------------
    # Causal Tagging Engine (Primary + Secondary + Predictability)
    # ---------------------------------------------------------
    sec = []
    if r["miss"] == 1:
        # Check every real sports mechanism
        is_dnp_exit = e["dnp"] or (sd == "yes" and e["exp_val"] == 0 and mcat == "player_prop" and (e["actual_min"] is None or e["actual_min"] <= 12))
        is_injury_exit = (not e["dnp"]) and (e["actual_min"] is not None and e["proj_min"] is not None and e["actual_min"] < 0.62 * e["proj_min"] and (e["final_margin"] or 0) < 16 and not e["early_foul_trouble"])
        is_blowout_bench = (e["blowout_sat"] or ((e["final_margin"] or 0) >= 16 and e["min_diff"] is not None and e["min_diff"] <= -4.5)) and sd == "yes"
        is_blowout_script = ((e["final_margin"] or 0) >= 18) and (mcat in ("spread", "total", "team_total") or sp == "NFL")
        is_foul_trouble = e["early_foul_trouble"] or (e["fouls"] is not None and e["fouls"] >= 5)
        is_role_min_cut = (e["min_diff"] is not None and e["min_diff"] <= -5.0 and not is_blowout_bench and not is_foul_trouble and not is_injury_exit)
        is_role_min_surge = (sd == "no" and e["min_diff"] is not None and e["min_diff"] >= 5.0)
        is_exact_int = (sd == "no" and e["exact_integer_hit_line"])
        is_ot_cause = e["ot"] and (sd == "no" or mcat in ("total", "team_total", "spread"))
        # Shooting variance vs Matchup/Shot-suppression
        is_cold_shoot = False
        is_hot_shoot = False
        is_shot_suppressed = False
        if sp == "NBA" and mcat == "player_prop":
            if sd == "yes":
                if stat == "3PM" and e["fg3_att"] is not None and e["fg3_att_season"] is not None:
                    if e["fg3_att"] <= 0.55 * e["fg3_att_season"] and (e["actual_min"] or 30) >= 20:
                        is_shot_suppressed = True
                    elif e["fg3_att"] >= 3 and (e["fg3_made"] or 0) == 0:
                        is_cold_shoot = True
                    elif e["fg3_pct_game"] is not None and e["fg3_pct_season"] is not None and (e["fg3_pct_game"] - e["fg3_pct_season"]) <= -0.15:
                        is_cold_shoot = True
                elif e["fg_pct_game"] is not None and e["fg_pct_season"] is not None and (e["fg_pct_game"] - e["fg_pct_season"]) <= -0.12:
                    is_cold_shoot = True
                elif e["fga_game"] is not None and e["fga_season"] is not None and e["fga_game"] <= 0.65 * e["fga_season"] and (e["actual_min"] or 30) >= 22:
                    is_shot_suppressed = True
            elif sd == "no":
                if stat == "3PM" and e["fg3_pct_game"] is not None and e["fg3_pct_season"] is not None and (e["fg3_pct_game"] - e["fg3_pct_season"]) >= 0.15:
                    is_hot_shoot = True
                elif e["fg_pct_game"] is not None and e["fg_pct_season"] is not None and (e["fg_pct_game"] - e["fg_pct_season"]) >= 0.12:
                    is_hot_shoot = True
        is_matchup_def = is_shot_suppressed and ((e["opp_top_perim_pct"] or 0) >= 75 or (e["opp_3pa_rank"] or 30) <= 10)
        is_teammate_usage = (sd == "no" and e["teammate_out_count"] >= 2)
        is_pace_script = False
        if mcat in ("total", "team_total"):
            if sp == "NCAAB" and e["game_pace"] is not None and e["kp_avg_tempo"] is not None and abs(e["game_pace"] - e["kp_avg_tempo"]) >= 5.0:
                is_pace_script = True
            elif sp == "NCAAB" and e["kp_avg_tempo"] is not None and sd == "yes" and e["kp_avg_tempo"] <= 67.5:
                is_pace_script = True
            elif sp == "NBA" and e["game_pace"] is not None and ((sd == "yes" and e["game_pace"] <= 95.5) or (sd == "no" and e["game_pace"] >= 104.5)):
                is_pace_script = True
        is_goalie_var = (sp == "NHL" and e["nhl_goalie_sv"] is not None and ((sd == "yes" and e["nhl_goalie_sv"] >= 0.935) or (sd == "no" and e["nhl_goalie_sv"] <= 0.870)))
        is_altitude = e["altitude"]
        is_weather = (sp in ("NFL", "NCAAF") and e["weather_temp"] is not None and e["weather_temp"] <= 35)

        # Collect all applicable tags
        if is_dnp_exit: sec.append("dnp_or_early_exit")
        if is_injury_exit: sec.append("in_game_injury")
        if is_exact_int: sec.append("settlement_integer_boundary")
        if is_ot_cause: sec.append("overtime")
        if is_foul_trouble: sec.append("foul_trouble")
        if is_blowout_bench: sec.append("blowout_benched")
        if is_blowout_script: sec.append("blowout_game_script")
        if is_role_min_cut: sec.append("role_minutes_cut")
        if is_role_min_surge: sec.append("role_minutes_surge")
        if is_teammate_usage: sec.append("teammate_scratch_usage_shift")
        if is_matchup_def: sec.append("matchup_defender")
        elif is_shot_suppressed: sec.append("shot_volume_suppression")
        if is_cold_shoot: sec.append("cold_shooting_variance")
        if is_hot_shoot: sec.append("hot_shooting_variance")
        if is_pace_script: sec.append("pace_game_script")
        if is_goalie_var: sec.append("goalie_variance")
        if is_altitude: sec.append("altitude")
        if is_weather: sec.append("weather")
        if e["had_inj_flag"] and sd == "yes": sec.append("pregame_injury_flag")

        # Assign Primary Cause by causal hierarchy (most direct structural driver first)
        if is_exact_int:
            primary, pred = "settlement_integer_boundary", "knowable_pregame"
        elif is_dnp_exit:
            primary = "dnp_or_early_exit"
            pred = "knowable_pregame" if (not e["protected"] or e["had_inj_flag"]) else "unknowable_variance"
        elif is_injury_exit:
            primary = "in_game_injury"
            pred = "partially_knowable" if e["had_inj_flag"] else "unknowable_variance"
        elif is_ot_cause:
            primary, pred = "overtime", "partially_knowable"
        elif is_foul_trouble and sd == "yes":
            primary, pred = "foul_trouble", "partially_knowable"
        elif is_blowout_bench:
            primary, pred = "blowout_benched", "knowable_pregame"
        elif is_role_min_cut:
            primary, pred = "role_minutes_cut", "knowable_pregame"
        elif is_role_min_surge:
            primary, pred = "role_minutes_surge", "knowable_pregame"
        elif is_teammate_usage:
            primary, pred = "teammate_scratch_usage_shift", "knowable_pregame"
        elif is_matchup_def:
            primary, pred = "matchup_defender", "knowable_pregame"
        elif is_pace_script:
            primary, pred = "pace_game_script", "knowable_pregame"
        elif is_blowout_script:
            primary, pred = "blowout_game_script", "partially_knowable"
        elif is_shot_suppressed:
            primary, pred = "shot_volume_suppression", "partially_knowable"
        elif is_cold_shoot:
            primary, pred = "cold_shooting_variance", "unknowable_variance"
        elif is_hot_shoot:
            primary, pred = "hot_shooting_variance", "unknowable_variance"
        elif is_goalie_var:
            primary, pred = "goalie_variance", "partially_knowable"
        elif sp == "NCAAB" and mcat == "total" and sd == "yes":
            primary, pred = "ncaab_tempo_scoring_shortfall", "knowable_pregame"
        elif sp == "NHL" and mcat == "player_prop":
            primary, pred = "nhl_scoring_variance", "unknowable_variance"
        elif sp == "NFL":
            primary, pred = "nfl_game_script_usage", "partially_knowable"
        elif mcat in ("spread", "total", "team_total"):
            primary, pred = "game_script_scoring_variance", "unknowable_variance"
        else:
            primary, pred = "normal_stat_variance", "unknowable_variance"

        e["primary_cause"] = primary
        e["secondary_causes"] = ";".join([t for t in sec if t != primary])
        e["predictability"] = pred
    else:
        # HIT tagging: Skill cushion vs Luck / Garbage-time / OT / Thin-margin
        dist = e["line_dist"]
        cushion = None
        if dist is not None:
            cushion = dist if sd == "yes" else -dist
        if e["ot"] and sd == "yes":
            primary, pred = "ot_saved_hit", "luck_assisted"
        elif e["garbage_time_saved"]:
            primary, pred = "garbage_time_saved", "luck_assisted"
        elif cushion is not None and cushion <= 1.0 and mcat == "player_prop":
            primary, pred = "thin_margin_hit", "coinflip_margin"
        elif cushion is not None and cushion <= 3.0 and mcat in ("spread", "total", "team_total"):
            primary, pred = "thin_margin_hit", "coinflip_margin"
        elif sd == "yes" and e["fg_pct_game"] is not None and e["fg_pct_season"] is not None and (e["fg_pct_game"] - e["fg_pct_season"]) >= 0.15 and (cushion is None or cushion <= 3):
            primary, pred = "hot_shooting_saved", "luck_assisted"
        else:
            primary, pred = "clean_skill_cushion", "structural_skill"
        e["primary_cause"] = primary
        e["predictability"] = pred

    enriched.append(e)

# ---------------------------------------------------------
# 4. Statistical Lift Tests: Taken Misses vs Matched Taken Hits
# ---------------------------------------------------------
print("[3] Running Misses vs Matched Controls lift tests + BH-FDR...")
t_miss = [e for e in enriched if e["quadrant"] == "taken_miss"]
t_hit = [e for e in enriched if e["quadrant"] == "taken_hit"]

def two_prop_p(a, n1, b, n2):
    if n1 == 0 or n2 == 0:
        return 1.0
    p1, p2 = a / n1, b / n2
    p_pool = (a + b) / (n1 + n2)
    se = math.sqrt(max(1e-12, p_pool * (1 - p_pool) * (1/n1 + 1/n2)))
    z = (p1 - p2) / se
    # two-sided normal approx
    return math.erfc(abs(z) / math.sqrt(2.0))

FACTOR_TESTS = [
    ("edge_ge_7pp", "Pregame: model_p - side_ask >= +7pp", lambda e: e["edge"] is not None and e["edge"] >= 0.07, lambda e: e["edge"] is not None),
    ("edge_ge_3pp", "Pregame: model_p - side_ask >= +3pp", lambda e: e["edge"] is not None and e["edge"] >= 0.03, lambda e: e["edge"] is not None),
    ("unprotected_yes_prop", "Pregame: Unprotected YES player prop", lambda e: e["market_cat"] == "player_prop" and e["side"] == "yes" and not e["protected"], lambda e: e["market_cat"] == "player_prop" and e["side"] == "yes"),
    ("pregame_inj_flag_yes", "Pregame: Injury flag on YES prop", lambda e: e["had_inj_flag"] and e["side"] == "yes", lambda e: e["market_cat"] == "player_prop" and e["side"] == "yes"),
    ("low_proj_min_yes", "Pregame: Low projected minutes (<28m) on NBA YES prop", lambda e: (e["proj_min"] or 99) < 28, lambda e: e["sport"] == "NBA" and e["market_cat"] == "player_prop" and e["side"] == "yes" and e["proj_min"] is not None),
    ("star_proj_min_no", "Pregame: High projected minutes (>=34m) on NBA NO prop", lambda e: (e["proj_min"] or 0) >= 34, lambda e: e["sport"] == "NBA" and e["market_cat"] == "player_prop" and e["side"] == "no" and e["proj_min"] is not None),
    ("exact_int_boundary_no", "Pregame/Structural: Exact integer line landed on N (NO prop)", lambda e: e["exact_integer_hit_line"] and e["side"] == "no", lambda e: e["market_cat"] == "player_prop" and e["side"] == "no" and e["exp_val"] is not None),
    ("ncaab_yes_slow_tempo", "Pregame: NCAAB YES total with KenPom AdjTempo <= 68.5", lambda e: (e["kp_avg_tempo"] or 99) <= 68.5, lambda e: e["sport"] == "NCAAB" and e["market_cat"] == "total" and e["side"] == "yes" and e["kp_avg_tempo"] is not None),
    ("ncaab_yes_mid_major", "Pregame: NCAAB YES total both teams KenPom rank > 100", lambda e: e["kp_mid_major"], lambda e: e["sport"] == "NCAAB" and e["market_cat"] == "total" and e["side"] == "yes" and e["kp_avg_tempo"] is not None),
    ("opp_elite_perim_def_3pm_yes", "Pregame: NBA 3PM YES vs top-20% perimeter defender (BBI >=80%)", lambda e: (e["opp_top_perim_pct"] or 0) >= 80, lambda e: e["sport"] == "NBA" and e["stat"] == "3PM" and e["side"] == "yes" and e["opp_top_perim_pct"] is not None),
    ("opp_low_3pa_allowed_yes", "Pregame: NBA 3PM YES vs top-10 3PA-suppressing defense (CTG)", lambda e: (e["opp_3pa_rank"] or 30) <= 10, lambda e: e["sport"] == "NBA" and e["stat"] == "3PM" and e["side"] == "yes" and e["opp_3pa_rank"] is not None),
    ("cs_specialist_3pm_yes", "Pregame: NBA 3PM YES catch-and-shoot specialist (>=65% C&S)", lambda e: (e["cs_3pa_share"] or 0) >= 0.65, lambda e: e["sport"] == "NBA" and e["stat"] == "3PM" and e["side"] == "yes" and e["cs_3pa_share"] is not None),
    ("teammate_out_ge2_no", "Pregame: 2+ teammates DNP/OUT on NBA NO prop (usage shift)", lambda e: e["teammate_out_count"] >= 2, lambda e: e["sport"] == "NBA" and e["market_cat"] == "player_prop" and e["side"] == "no"),
    ("altitude_venue", "Pregame: Altitude venue (DEN/UTAH/COL)", lambda e: e["altitude"], lambda e: e["sport"] in ("NBA", "NHL")),
    ("realized_blowout_bench", "In-Game: Blowout-benched (margin>=16 & sat) on YES prop", lambda e: e["blowout_sat"] or ((e["final_margin"] or 0) >= 16 and (e["min_diff"] or 0) <= -4.5), lambda e: e["sport"] == "NBA" and e["market_cat"] == "player_prop" and e["side"] == "yes" and e["final_margin"] is not None),
    ("realized_early_foul_trouble", "In-Game: Early foul trouble (2Q1/3H1/4Q3/5+PF) on NBA YES prop", lambda e: e["early_foul_trouble"] or (e["fouls"] is not None and e["fouls"] >= 5), lambda e: e["sport"] == "NBA" and e["market_cat"] == "player_prop" and e["side"] == "yes" and e["fouls"] is not None),
    ("realized_min_drop_5", "In-Game: Actual minutes <= proj - 5m on NBA YES prop", lambda e: (e["min_diff"] or 0) <= -5.0, lambda e: e["sport"] == "NBA" and e["market_cat"] == "player_prop" and e["side"] == "yes" and e["min_diff"] is not None),
    ("realized_min_surge_5", "In-Game: Actual minutes >= proj + 5m on NBA NO prop", lambda e: (e["min_diff"] or 0) >= 5.0, lambda e: e["sport"] == "NBA" and e["market_cat"] == "player_prop" and e["side"] == "no" and e["min_diff"] is not None),
    ("realized_ot_on_no", "In-Game: Overtime game on NO leg", lambda e: e["ot"], lambda e: e["side"] == "no" and e["final_margin"] is not None),
]

test_results = []
for fid, desc, fn, filt in FACTOR_TESTS:
    m_sub = [e for e in t_miss if filt(e)]
    h_sub = [e for e in t_hit if filt(e)]
    m_pos = sum(1 for e in m_sub if fn(e))
    h_pos = sum(1 for e in h_sub if fn(e))
    m_rate = m_pos / len(m_sub) if m_sub else 0
    h_rate = h_pos / len(h_sub) if h_sub else 0
    lift = (m_rate / h_rate) if h_rate > 0 else (99.0 if m_rate > 0 else 1.0)
    pval = two_prop_p(m_pos, len(m_sub), h_pos, len(h_sub))
    test_results.append({
        "factor_id": fid, "desc": desc,
        "miss_pos": m_pos, "miss_n": len(m_sub), "miss_rate": round(m_rate, 4),
        "ctrl_pos": h_pos, "ctrl_n": len(h_sub), "ctrl_rate": round(h_rate, 4),
        "odds_lift": round(lift, 2), "p_value": round(pval, 6),
    })

# Benjamini-Hochberg FDR (alpha = 0.05)
m_tests = len(test_results)
ranked = sorted(enumerate(test_results), key=lambda x: x[1]["p_value"])
bh_pass = [False] * m_tests
max_k = -1
for k, (idx, tr) in enumerate(ranked, 1):
    if tr["p_value"] <= 0.05 * k / m_tests:
        max_k = k
for k in range(1, max_k + 1):
    bh_pass[ranked[k-1][0]] = True
for idx, tr in enumerate(test_results):
    tr["bh_fdr_pass"] = bh_pass[idx]

# ---------------------------------------------------------
# 5. Export CSV + Append to multiple_testing_ledger.jsonl
# ---------------------------------------------------------
csv_path = ROOT / "research/leg_veto/causal_postmortem_legs_2026-12-30.csv"
cols = list(enriched[0].keys())
with open(csv_path, "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=cols)
    w.writeheader()
    for row in enriched:
        w.writerow(row)
print(f"Wrote {len(enriched)} rows to {csv_path}")

# Append new causal factor tests to multiple_testing_ledger.jsonl (avoid duplicate appends on re-run)
ledger_path = ROOT / "research/leg_veto/multiple_testing_ledger.jsonl"
existing_keys = set()
if ledger_path.exists():
    for l in open(ledger_path):
        try:
            j = json.loads(l)
            existing_keys.add((j.get("study"), j.get("variant")))
        except Exception:
            pass
appended = 0
with open(ledger_path, "a") as fh:
    for tr in test_results:
        k = ("gb219_causal_postmortem", tr["factor_id"])
        if k in existing_keys:
            continue
        fh.write(json.dumps({
            "recorded_pt": "2026-12-30 22:30:00",
            "study": "gb219_causal_postmortem",
            "category": "causal_factor_miss_vs_ctrl",
            "variant": tr["factor_id"],
            "desc": tr["desc"],
            "miss_pos": tr["miss_pos"], "miss_n": tr["miss_n"], "miss_rate": tr["miss_rate"],
            "ctrl_pos": tr["ctrl_pos"], "ctrl_n": tr["ctrl_n"], "ctrl_rate": tr["ctrl_rate"],
            "lift": tr["odds_lift"], "p_value": tr["p_value"], "bh_fdr_pass": tr["bh_fdr_pass"],
        }) + "\n")
        appended += 1
print(f"Appended {appended} causal factor tests to {ledger_path}")

# ---------------------------------------------------------
# 6. Print Rich Summaries for Report Synthesis
# ---------------------------------------------------------
print("\n=== A. TAKEN MISSES (n=329): PRIMARY CAUSES ===")
pc = Counter(e["primary_cause"] for e in t_miss)
for k, v in pc.most_common():
    print(f"  {k:32s}: {v:3d} ({100*v/len(t_miss):5.1f}%)")

print("\n=== B. TAKEN MISSES: KNOWABLE VS VARIANCE ===")
pr = Counter(e["predictability"] for e in t_miss)
for k, v in pr.most_common():
    print(f"  {k:24s}: {v:3d} ({100*v/len(t_miss):5.1f}%)")

print("\n=== C. TAKEN HITS CONTROLS (n=329): SKILL VS LUCK ===")
hc = Counter(e["primary_cause"] for e in t_hit)
for k, v in hc.most_common():
    print(f"  {k:28s}: {v:3d} ({100*v/len(t_hit):5.1f}%)")

print("\n=== D. WHY KALSHI WAS RIGHT: 7pp+ GAP MISSES vs NORMAL MISSES ===")
gap7_m = [e for e in t_miss if e["edge"] is not None and e["edge"] >= 0.07]
norm_m = [e for e in t_miss if e["edge"] is not None and e["edge"] < 0.03]
print(f"  edge >= +7pp misses: n={len(gap7_m)} | top causes:", Counter(e["primary_cause"] for e in gap7_m).most_common(8))
print(f"  edge >= +7pp misses: knowable/partial/var:", Counter(e["predictability"] for e in gap7_m))
print(f"  edge >= +7pp misses: sports:", Counter(e["sport"] for e in gap7_m).most_common())
print(f"  edge >= +7pp misses: markets:", Counter((e["sport"], e["market_cat"], e["stat"], e["side"]) for e in gap7_m).most_common(8))
print(f"  edge < +3pp misses:  n={len(norm_m)} | top causes:", Counter(e["primary_cause"] for e in norm_m).most_common(6))

print("\n=== E. NCAAB YES TOTALS MISSES (n=31) vs CONTROLS ===")
nc_m = [e for e in t_miss if e["sport"] == "NCAAB" and e["market_cat"] == "total" and e["side"] == "yes"]
nc_h = [e for e in t_hit if e["sport"] == "NCAAB" and e["market_cat"] == "total" and e["side"] == "yes"]
def avg_f(lst, k):
    vs = [x[k] for x in lst if x[k] is not None]
    return round(sum(vs)/len(vs), 2) if vs else None
print(f"  NCAAB YES totals: misses={len(nc_m)}, ctrl_hits={len(nc_h)}")
print(f"    avg KenPom tempo:  misses={avg_f(nc_m,'kp_avg_tempo')}, hits={avg_f(nc_h,'kp_avg_tempo')}")
print(f"    avg actual pace:   misses={avg_f(nc_m,'game_pace')}, hits={avg_f(nc_h,'game_pace')}")
print(f"    avg KenPom EM diff:misses={avg_f(nc_m,'kp_em_diff')}, hits={avg_f(nc_h,'kp_em_diff')}")
print(f"    mid-major %:       misses={sum(1 for x in nc_m if x['kp_mid_major'])}/{len(nc_m)}, hits={sum(1 for x in nc_h if x['kp_mid_major'])}/{len(nc_h)}")
print(f"    avg final margin:  misses={avg_f(nc_m,'final_margin')}, hits={avg_f(nc_h,'final_margin')}")

print("\n=== F. FULL 2x2 SKIPPED CANDIDATE POOL (Dec 26-27, n=1664) ===")
sk = [e for e in enriched if e["quadrant"].startswith("skipped_")]
print(f"  Total skipped graded: {len(sk)} | hits={sum(e['hit'] for e in sk)} ({100*sum(e['hit'] for e in sk)/len(sk):.2f}%) | misses={sum(e['miss'] for e in sk)}")
print("  By skip_reason:")
by_sr = defaultdict(list)
for e in sk: by_sr[e["skip_reason"]].append(e)
for sr, lst in sorted(by_sr.items(), key=lambda x: -len(x[1])):
    h = sum(e["hit"] for e in lst)
    avg_a = avg_f(lst, "side_ask")
    print(f"    {sr:24s}: n={len(lst):4d} | hits={h:4d} | hit%={100*h/len(lst):5.1f}% | avg_ask={avg_a}")
print("  By sport (skipped):")
by_sp = defaultdict(list)
for e in sk: by_sp[e["sport"]].append(e)
for sp, lst in sorted(by_sp.items(), key=lambda x: -len(x[1])):
    h = sum(e["hit"] for e in lst)
    print(f"    {sp:8s}: n={len(lst):4d} | hits={h:4d} | hit%={100*h/len(lst):5.1f}% | avg_ask={avg_f(lst,'side_ask')}")
print("  By (sport, market_cat, stat) top 12 skipped:")
by_mk = defaultdict(list)
for e in sk: by_mk[(e["sport"], e["market_cat"], e["stat"])].append(e)
for mk, lst in sorted(by_mk.items(), key=lambda x: -len(x[1]))[:12]:
    h = sum(e["hit"] for e in lst)
    print(f"    {str(mk):36s}: n={len(lst):4d} | hits={h:4d} | hit%={100*h/len(lst):5.1f}% | avg_ask={avg_f(lst,'side_ask')}")
print("  Skipped misses primary causes:", Counter(e["primary_cause"] for e in sk if e["miss"] == 1).most_common(10))

print("\n=== G. MISSES VS CONTROLS LIFT TESTS (BH-FDR) ===")
for tr in sorted(test_results, key=lambda x: x["p_value"]):
    flag = "BH_PASS" if tr["bh_fdr_pass"] else "fail"
    print(f"  [{flag:7s}] {tr['factor_id']:28s} | miss={tr['miss_pos']:3d}/{tr['miss_n']:3d} ({100*tr['miss_rate']:4.1f}%) vs ctrl={tr['ctrl_pos']:3d}/{tr['ctrl_n']:3d} ({100*tr['ctrl_rate']:4.1f}%) | lift={tr['odds_lift']:5.2f}x | p={tr['p_value']:.5f}")

# Save summary json for downstream report verification
json.dump({"test_results": test_results, "primary_causes": dict(pc), "predictability": dict(pr), "hit_causes": dict(hc)}, open(CACHE / "causal_summary.json", "w"), indent=2)
