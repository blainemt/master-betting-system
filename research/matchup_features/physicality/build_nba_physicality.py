"""Build leak-free, prior-only NBA physicality matchup features (2023-24 .. 2026-27 + pre-tip slate).
Outputs:
  - research/matchup_features/physicality/nba_physicality.parquet (full 2023-24 .. 2026-27 + pre-tip)
  - research/matchup_features/physicality/nba_physicality_2026_27.parquet (2026-27 + pre-tip slice)
Keyed uniquely by (gid, pid) and (slate_date, pid).
All rolling/prior stats strictly use shift(1) within (entity, season) ordered by (date, gid),
with Bayesian shrinkage toward fixed domain league/position prior means (zero future leakage).
"""
import glob
import json
import math
import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

BASE = "/workspace/master-betting"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
ESPN_JSONL = f"{BASE}/research/matchup_features/phase5_player_perf/cache/espn.jsonl"
ATHLETES_DIR = f"{BASE}/data/nba_factors/athletes"
ROSTERS_ROOT = f"{BASE}/data/raw/nba_v2/rosters"
CACHE_2026 = os.path.join(OUT_DIR, "cache_espn_2026_27")
ET = ZoneInfo("America/New_York")

SEASON_LABELS = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}

TEAM_FIX = {
    "UTA": "UTAH", "UTH": "UTAH", "NOP": "NO", "NOH": "NO", "NOK": "NO",
    "NYK": "NY", "GSW": "GS", "GOS": "GS", "BRK": "BKN", "NJN": "BKN",
    "PHO": "PHX", "SAS": "SA", "SAN": "SA", "WAS": "WSH", "WASN": "WSH",
    "CHO": "CHA", "CHH": "CHA", "DENV": "DEN", "LAClippers": "LAC",
}

FT_RE = re.compile(r"(\d+)-foot")


def norm_team(x) -> str:
    s = str(x or "").strip().upper()
    return TEAM_FIX.get(s, s)


def norm_name(s) -> str:
    s = str(s or "").lower().strip()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def pos_to_posg(pos) -> str:
    p = str(pos or "").strip().upper()
    if p in ("G", "PG", "SG", "G-F", "PG/SG", "SG/PG"):
        return "G"
    if p in ("C", "C-F", "F-C"):
        return "C" if p.startswith("C") else "F"
    if p in ("F", "SF", "PF", "F-G", "SF/PF", "PF/SF"):
        return "F"
    if p.startswith("G"):
        return "G"
    if p.startswith("C"):
        return "C"
    return "F"


def classify_shot_zone(p: dict):
    """Exact ESPN PBP shot-zone classifier matching phase5_player_perf/pull_espn.py."""
    pa = p.get("pointsAttempted")
    t = (p.get("type") or {}).get("text", "").lower()
    txt = (p.get("text") or "").lower()
    if "free throw" in t or pa == 1:
        return None
    if pa == 3 or "three point" in txt:
        return "z3"
    c = p.get("coordinate") or {}
    x, y = c.get("x"), c.get("y")
    d = None
    if x is not None and y is not None and -5 <= x <= 55 and -5 <= y <= 60:
        d = math.hypot(x - 25, y)
    m = FT_RE.search(txt)
    if m:
        d = float(m.group(1))
    if any(w in t for w in ("dunk", "layup", "tip", "alley oop", "finger roll", "putback")):
        return "rim"
    if d is None:
        return "unk2"
    return "rim" if d <= 4 else ("s2" if d <= 14 else "l2")


def load_athlete_bios():
    """Load static height, weight, pos, displayName from nba_factors/athletes + nba_v2/rosters."""
    bios = {}
    for fp in sorted(glob.glob(f"{ATHLETES_DIR}/*.json")):
        try:
            with open(fp) as f:
                a = json.load(f)
            pid = str(a.get("id", ""))
            if not pid:
                continue
            ht = a.get("height")
            wt = a.get("weight")
            pos = (a.get("position") or {}).get("abbreviation", "")
            name = str(a.get("displayName") or a.get("fullName") or "")
            bios[pid] = (
                float(ht) if ht is not None else np.nan,
                float(wt) if wt is not None else np.nan,
                pos,
                name,
            )
        except Exception:
            pass

    # Enrich with 2026-27 ESPN rosters (fills rookies/new players without overwriting existing 2023-25 bios)
    for rdir in sorted(glob.glob(f"{ROSTERS_ROOT}/*")):
        for fp in sorted(glob.glob(f"{rdir}/*.json")):
            try:
                with open(fp) as f:
                    rd = json.load(f)
                for a in rd.get("athletes") or []:
                    pid = str(a.get("id", ""))
                    if not pid:
                        continue
                    ht = float(a["height"]) if a.get("height") is not None else np.nan
                    wt = float(a["weight"]) if a.get("weight") is not None else np.nan
                    pos = (a.get("position") or {}).get("abbreviation", "")
                    name = str(a.get("displayName") or a.get("fullName") or "")
                    if pid not in bios:
                        bios[pid] = (ht, wt, pos, name)
                    else:
                        oh, ow, op, on = bios[pid]
                        bios[pid] = (
                            oh if np.isfinite(oh) else ht,
                            ow if np.isfinite(ow) else wt,
                            op if op else pos,
                            on if on else name,
                        )
            except Exception:
                pass
    return bios


def load_espn_zones():
    t_rows, p_rows = [], []
    if not os.path.exists(ESPN_JSONL):
        return pd.DataFrame(), pd.DataFrame()
    with open(ESPN_JSONL) as f:
        for line in f:
            r = json.loads(line)
            gid = str(r.get("gid", ""))
            for ab, z in (r.get("team") or {}).items():
                t_rows.append({"gid": gid, "team": norm_team(ab), **z})
            for aid, z in (r.get("player") or {}).items():
                row = {"gid": gid, "pid": str(aid)}
                for k, v in z.items():
                    if k != "team":
                        row[k] = v
                p_rows.append(row)
    T = pd.DataFrame(t_rows).fillna(0) if t_rows else pd.DataFrame()
    P = pd.DataFrame(p_rows).fillna(0) if p_rows else pd.DataFrame()
    return T, P


def _num(x):
    try:
        v = float(x)
        return v if np.isfinite(v) else np.nan
    except Exception:
        return np.nan


def _split_made_att(x):
    if x is None:
        return np.nan, np.nan
    try:
        a, b = str(x).split("-")
        return float(a), float(b)
    except Exception:
        return np.nan, np.nan


def load_2026_27_espn_data(bios):
    """Parse all completed 2026-27 ESPN full summaries into pf_2026, tg_2026, T_zones_2026, P_zones_2026."""
    # Priority order of summary directories (all have boxscore + PBP plays)
    src_dirs = [
        f"{BASE}/data/raw/nba_v2/summary/*.json",
        f"{BASE}/research/nba_specialist/blowout_mixture/cache/summary/*.json",
        f"{CACHE_2026}/summary_*.json",
    ]
    gid_to_fp = {}
    for pat in src_dirs:
        for fp in sorted(glob.glob(pat)):
            bn = os.path.basename(fp).replace("summary_", "").replace(".json", "")
            if bn not in gid_to_fp:
                gid_to_fp[bn] = fp

    pf_rows, tg_rows, tz_rows, pz_rows = [], [], [], []
    for gid in sorted(gid_to_fp.keys()):
        fp = gid_to_fp[gid]
        try:
            with open(fp) as f:
                d = json.load(f)
        except Exception:
            continue
        comps = (d.get("header") or {}).get("competitions") or []
        if not comps:
            continue
        comp = comps[0]
        raw_dt = str(comp.get("date") or d.get("date") or "")
        try:
            date_et = datetime.fromisoformat(raw_dt.replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw_dt[:10]
        if not date_et or date_et < "2026-10-20":
            continue

        # Team id -> abbrev map for PBP plays
        tmap = {}
        for c in comp.get("competitors") or []:
            t_obj = c.get("team") or {}
            tid = str(t_obj.get("id") or "")
            ab = norm_team(t_obj.get("abbreviation") or "")
            if tid and ab:
                tmap[tid] = ab

        # Parse boxscore players
        bs_players = (d.get("boxscore") or {}).get("players") or []
        game_teams = []
        game_p_rows = []
        for t_entry in bs_players:
            ab = norm_team((t_entry.get("team") or {}).get("abbreviation") or "")
            if not ab:
                continue
            teammates = []
            for st in t_entry.get("statistics") or []:
                names = st.get("names") or []
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes") or []:
                    ath = a.get("athlete") or {}
                    pid = str(ath.get("id") or "")
                    if not pid:
                        continue
                    disp = str(ath.get("displayName") or "")
                    pos = (ath.get("position") or {}).get("abbreviation") or ""
                    vals = a.get("stats") or []

                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None

                    mn = _num(gv("MIN", "minutes"))
                    fgm, fga = _split_made_att(gv("FG"))
                    tpm, tpa = _split_made_att(gv("3PT"))
                    ftm, fta = _split_made_att(gv("FT"))
                    dnp = int(bool(a.get("didNotPlay")) or (not np.isfinite(mn)) or (mn <= 0))
                    if dnp:
                        continue

                    bio = bios.get(pid, (np.nan, np.nan, "", ""))
                    ht, wt, bpos, bname = bio
                    eff_pos = pos or bpos
                    eff_name = disp or bname
                    if pid not in bios and eff_name:
                        bios[pid] = (ht, wt, eff_pos, eff_name)

                    rec = {
                        "gid": str(gid),
                        "pid": pid,
                        "player_name": eff_name,
                        "team": ab,
                        "date": date_et,
                        "season": 2026,
                        "posg": pos_to_posg(eff_pos),
                        "height": ht,
                        "weight": wt,
                        "min": mn,
                        "pts": _num(gv("PTS", "points")),
                        "reb": _num(gv("REB", "rebounds")),
                        "ast": _num(gv("AST", "assists")),
                        "oreb": _num(gv("OREB")),
                        "dreb": _num(gv("DREB")),
                        "blk": _num(gv("BLK")),
                        "pf": _num(gv("PF")),
                        "fgm": fgm,
                        "fga": fga,
                        "tpm": tpm,
                        "tpa": tpa,
                        "ftm": ftm,
                        "fta": fta,
                        "is_pretip": 0,
                    }
                    teammates.append(rec)
            if teammates:
                tdf = pd.DataFrame(teammates).drop_duplicates(["pid"], keep="first")
                tot = {
                    c: float(np.nansum(tdf[c].to_numpy(dtype=float)))
                    for c in ["fga", "tpa", "fta", "oreb", "dreb", "blk", "pf"]
                }
                game_teams.append((ab, tot))
                game_p_rows.extend(tdf.to_dict("records"))

        if len(game_teams) != 2:
            continue
        opp_lookup = {game_teams[0][0]: game_teams[1][0], game_teams[1][0]: game_teams[0][0]}
        for r in game_p_rows:
            r["opp"] = opp_lookup[r["team"]]
            pf_rows.append(r)
        for ab, tot in game_teams:
            tg_rows.append({
                "gid": str(gid),
                "team": ab,
                "opp": opp_lookup[ab],
                "date": date_et,
                "season": 2026,
                **tot,
            })

        # Parse PBP shot zones (exact pull_espn.py logic)
        T_g, P_g = {}, {}
        for p in d.get("plays") or []:
            if not p.get("shootingPlay"):
                continue
            tid = str((p.get("team") or {}).get("id") or "")
            ab = tmap.get(tid)
            if not ab:
                continue
            z = classify_shot_zone(p)
            if z is None:
                continue
            made = 1 if p.get("scoringPlay") else 0
            td = T_g.setdefault(ab, {})
            td[z + "_a"] = td.get(z + "_a", 0) + 1
            td[z + "_m"] = td.get(z + "_m", 0) + made
            parts = p.get("participants") or []
            if parts:
                aid = str((parts[0].get("athlete") or {}).get("id") or "")
                if aid:
                    pd_row = P_g.setdefault(aid, {})
                    pd_row[z + "_a"] = pd_row.get(z + "_a", 0) + 1
                    pd_row[z + "_m"] = pd_row.get(z + "_m", 0) + made
        for ab, z in T_g.items():
            tz_rows.append({"gid": str(gid), "team": ab, **z})
        for aid, z in P_g.items():
            pz_rows.append({"gid": str(gid), "pid": str(aid), **z})

    pf_26 = pd.DataFrame(pf_rows)
    tg_26 = pd.DataFrame(tg_rows)
    tz_26 = pd.DataFrame(tz_rows).fillna(0) if tz_rows else pd.DataFrame()
    pz_26 = pd.DataFrame(pz_rows).fillna(0) if pz_rows else pd.DataFrame()
    return pf_26, tg_26, tz_26, pz_26


def load_pretip_slate(slate_date: str, pf_26: pd.DataFrame, bios: dict):
    """Build strictly pre-tip placeholder rows for scheduled games on slate_date (e.g. 2026-12-25)."""
    sb_path = os.path.join(CACHE_2026, f"scoreboard_{slate_date}.json")
    if not os.path.exists(sb_path):
        return pd.DataFrame(), pd.DataFrame()
    with open(sb_path) as f:
        sb = json.load(f)

    games = []
    for e in sb.get("events") or []:
        gid = str(e.get("id") or "")
        comps = (e.get("competitions") or [{}])[0].get("competitors") or []
        if len(comps) != 2:
            continue
        teams = [norm_team((c.get("team") or {}).get("abbreviation") or "") for c in comps]
        if all(teams):
            games.append((gid, teams[0], teams[1]))

    if not games:
        return pd.DataFrame(), pd.DataFrame()

    # Load latest roster files from data/raw/nba_v2/rosters/ for the slate teams
    slate_teams = {t for _, t1, t2 in games for t in (t1, t2)}
    team_rosters = {t: {} for t in slate_teams}
    rdirs = sorted(glob.glob(f"{ROSTERS_ROOT}/*"))
    # Scan from latest roster date backward so every slate team gets its most recent roster
    for rdir in reversed(rdirs):
        if all(len(v) > 0 for v in team_rosters.values()):
            break
        for fp in sorted(glob.glob(f"{rdir}/*.json")):
            try:
                with open(fp) as f:
                    rd = json.load(f)
                ab = norm_team((rd.get("team") or {}).get("abbreviation") or "")
                if ab not in slate_teams or len(team_rosters[ab]) > 0:
                    continue
                for a in rd.get("athletes") or []:
                    pid = str(a.get("id") or "")
                    if not pid:
                        continue
                    ht = float(a["height"]) if a.get("height") is not None else np.nan
                    wt = float(a["weight"]) if a.get("weight") is not None else np.nan
                    pos = (a.get("position") or {}).get("abbreviation") or ""
                    name = str(a.get("displayName") or a.get("fullName") or "")
                    team_rosters[ab][pid] = (ht, wt, pos, name)
            except Exception:
                pass

    # Also include any player whose most recent 2026-27 game was on one of the slate teams
    if len(pf_26):
        latest_p = pf_26.sort_values(["date", "gid"]).drop_duplicates(["pid"], keep="last")
        for r in latest_p.itertuples(index=False):
            if r.team in slate_teams and r.pid not in team_rosters[r.team]:
                team_rosters[r.team][r.pid] = (r.height, r.weight, r.posg, r.player_name)

    pf_rows, tg_rows = [], []
    for gid, t1, t2 in games:
        for team, opp in ((t1, t2), (t2, t1)):
            tg_rows.append({
                "gid": gid, "team": team, "opp": opp, "date": slate_date, "season": 2026,
                "fga": 0.0, "tpa": 0.0, "fta": 0.0, "oreb": 0.0, "dreb": 0.0, "blk": 0.0, "pf": 0.0,
            })
            for pid, (ht, wt, pos, name) in sorted(team_rosters[team].items()):
                bio = bios.get(pid, (np.nan, np.nan, "", ""))
                eff_ht = ht if np.isfinite(ht) else bio[0]
                eff_wt = wt if np.isfinite(wt) else bio[1]
                eff_pos = pos or bio[2]
                eff_name = name or bio[3]
                pf_rows.append({
                    "gid": gid, "pid": pid, "player_name": eff_name,
                    "team": team, "opp": opp, "date": slate_date, "season": 2026,
                    "posg": pos_to_posg(eff_pos), "height": eff_ht, "weight": eff_wt,
                    "min": 0.0, "pts": 0.0, "reb": 0.0, "ast": 0.0,
                    "oreb": 0.0, "dreb": 0.0, "blk": 0.0, "pf": 0.0,
                    "fgm": 0.0, "fga": 0.0, "tpm": 0.0, "tpa": 0.0, "ftm": 0.0, "fta": 0.0,
                    "is_pretip": 1,
                })
    return pd.DataFrame(pf_rows), pd.DataFrame(tg_rows)


def shrunk_prior_rate(df, group_cols, num_col, den_col, window=15, k=8.0, prior_mean=None):
    g = df.groupby(group_cols, sort=False)
    num_sum = g[num_col].transform(lambda s: s.shift(1).rolling(window, min_periods=1).sum()).fillna(0.0)
    den_sum = g[den_col].transform(lambda s: s.shift(1).rolling(window, min_periods=1).sum()).fillna(0.0)
    if prior_mean is None:
        prior_mean = float(df[num_col].sum() / max(df[den_col].sum(), 1.0))
    return (num_sum + k * prior_mean) / (den_sum + k)


def build_features(pf_in, tg_in, T_zones, P_zones, bios):
    pf = pf_in.copy()
    tg = tg_in.copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    tg["gid"] = tg["gid"].astype(str)
    pf["team"] = pf["team"].map(norm_team)
    pf["opp"] = pf["opp"].map(norm_team)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    pf["date"] = pd.to_datetime(pf["date"])
    tg["date"] = pd.to_datetime(tg["date"])

    # Populate player_name & player_norm cleanly across all seasons
    if "player_name" not in pf.columns:
        pf["player_name"] = ""
    miss_nm = pf["player_name"].isna() | (pf["player_name"].astype(str).str.strip() == "")
    if miss_nm.any() and bios:
        pf.loc[miss_nm, "player_name"] = pf.loc[miss_nm, "pid"].map(lambda x: bios.get(x, (np.nan, np.nan, "", ""))[3])
    pf["player_name"] = pf["player_name"].fillna("").astype(str)
    pf["player_norm"] = pf["player_name"].map(norm_name)

    if "is_pretip" not in pf.columns:
        pf["is_pretip"] = 0
    pf["is_pretip"] = pf["is_pretip"].fillna(0).astype(int)

    # Fill missing height/weight from athlete JSONs + rosters
    if bios:
        miss_ht = pf["height"].isna()
        if miss_ht.any():
            pf.loc[miss_ht, "height"] = pf.loc[miss_ht, "pid"].map(lambda x: bios.get(x, (np.nan, np.nan, "", ""))[0])
        miss_wt = pf["weight"].isna()
        if miss_wt.any():
            pf.loc[miss_wt, "weight"] = pf.loc[miss_wt, "pid"].map(lambda x: bios.get(x, (np.nan, np.nan, "", ""))[1])

    pf["posg"] = pf["posg"].fillna("F").astype(str).str[0].replace({"": "F"})
    pf.loc[~pf["posg"].isin(["G", "F", "C"]), "posg"] = "F"

    # Position-group static bio baselines (NBA constants, static physical traits)
    POS_HT = {"G": 75.5, "F": 79.5, "C": 83.0}
    POS_HT_SD = {"G": 2.2, "F": 2.1, "C": 1.8}
    POS_WT = {"G": 200.0, "F": 225.0, "C": 250.0}
    POS_WT_SD = {"G": 14.0, "F": 16.0, "C": 18.0}

    pf["height_f"] = pf["height"].fillna(pf["posg"].map(POS_HT))
    pf["weight_f"] = pf["weight"].fillna(pf["posg"].map(POS_WT))
    pf["bmi"] = (pf["weight_f"] / (pf["height_f"] ** 2)) * 703.0

    pf["nba_player_ht_z"] = (pf["height_f"] - pf["posg"].map(POS_HT)) / pf["posg"].map(POS_HT_SD)
    pf["nba_player_wt_z"] = (pf["weight_f"] - pf["posg"].map(POS_WT)) / pf["posg"].map(POS_WT_SD)
    pf["nba_player_bmi_z"] = (pf["bmi"] - 24.8) / 1.7

    # Merge player shot zones from ESPN PBP
    if len(P_zones):
        rim_cols_a = [c for c in P_zones.columns if c in ("rim_a", "paint_a")]
        tot_cols_a = [c for c in P_zones.columns if c.endswith("_a")]
        P_z = P_zones[["gid", "pid"]].copy()
        P_z["p_rim_a"] = P_zones["rim_a"] if "rim_a" in P_zones.columns else (P_zones[rim_cols_a].sum(axis=1) if rim_cols_a else 0.0)
        P_z["p_pbp_a"] = P_zones[tot_cols_a].sum(axis=1) if tot_cols_a else 0.0
        pf = pf.merge(P_z.groupby(["gid", "pid"], as_index=False).sum(), on=["gid", "pid"], how="left")
    else:
        pf["p_rim_a"] = np.nan
        pf["p_pbp_a"] = np.nan

    # Fallback rim proxy = 2PA when PBP shot zones missing
    pf["p_2pa"] = (pf["fga"].fillna(0) - pf["tpa"].fillna(0)).clip(lower=0)
    pf["p_rim_num"] = np.where(pf["p_pbp_a"].fillna(0) > 0, pf["p_rim_a"].fillna(0), pf["p_2pa"] * 0.55)
    pf["p_rim_den"] = np.where(pf["p_pbp_a"].fillna(0) > 0, pf["p_pbp_a"].fillna(0), pf["fga"].fillna(0))

    # Strict sort for player rolling priors
    pf = pf.sort_values(["pid", "season", "date", "gid"]).reset_index(drop=True)
    pf["min_safe"] = pf["min"].fillna(0).clip(lower=0)
    pf["min36"] = pf["min_safe"] / 36.0
    pf["n_prior_p"] = pf.groupby(["pid", "season"], sort=False)["gid"].cumcount()

    # Player strictly prior-only rates (shift(1), rolling 15 games, Bayesian shrinkage)
    pf["nba_p_rim_share_prior"] = shrunk_prior_rate(pf, ["pid", "season"], "p_rim_num", "p_rim_den", window=15, k=25.0, prior_mean=0.33)
    pf["nba_p_ftr_prior"] = shrunk_prior_rate(pf, ["pid", "season"], "fta", "fga", window=15, k=25.0, prior_mean=0.25)
    pf["nba_p_fta36_prior"] = shrunk_prior_rate(pf, ["pid", "season"], "fta", "min36", window=15, k=5.0, prior_mean=3.5)
    pf["nba_p_oreb36_prior"] = shrunk_prior_rate(pf, ["pid", "season"], "oreb", "min36", window=15, k=5.0, prior_mean=1.4)
    pf["nba_p_pf36_prior"] = shrunk_prior_rate(pf, ["pid", "season"], "pf", "min36", window=15, k=5.0, prior_mean=3.0)

    # Composite player contact index (prior-only)
    pf["nba_p_contact_idx_prior"] = (
        ((pf["nba_p_rim_share_prior"] - 0.33) / 0.14)
        + ((pf["nba_p_ftr_prior"] - 0.25) / 0.12)
        + ((pf["nba_p_oreb36_prior"] - 1.4) / 1.1)
    ) / 3.0

    # --- TEAM / OPPONENT INTERIOR PHYSICALITY (STRICTLY PRIOR-ONLY) ---
    pf_act = pf[pf["min_safe"] > 0].copy()
    pf_act["is_fc"] = (pf_act["posg"].isin(["F", "C"]) | (pf_act["height_f"] >= 80.0)).astype(float)
    pf_act["fc_min"] = pf_act["min_safe"] * pf_act["is_fc"]
    pf_act["wt_min"] = pf_act["weight_f"] * pf_act["min_safe"]
    pf_act["ht_min"] = pf_act["height_f"] * pf_act["min_safe"]
    pf_act["fc_wt_min"] = pf_act["weight_f"] * pf_act["fc_min"]
    pf_act["fc_ht_min"] = pf_act["height_f"] * pf_act["fc_min"]

    t_size = pf_act.groupby(["gid", "team"], as_index=False).agg(
        tot_min=("min_safe", "sum"),
        fc_min=("fc_min", "sum"),
        wt_min=("wt_min", "sum"),
        ht_min=("ht_min", "sum"),
        fc_wt_min=("fc_wt_min", "sum"),
        fc_ht_min=("fc_ht_min", "sum"),
    )
    t_size["g_team_wt"] = t_size["wt_min"] / t_size["tot_min"].clip(lower=1)
    t_size["g_team_ht"] = t_size["ht_min"] / t_size["tot_min"].clip(lower=1)
    t_size["g_fc_wt"] = t_size["fc_wt_min"] / t_size["fc_min"].clip(lower=1)
    t_size["g_fc_ht"] = t_size["fc_ht_min"] / t_size["fc_min"].clip(lower=1)

    tg_base = tg[["gid", "team", "opp", "date", "season", "fga", "tpa", "fta", "oreb", "dreb", "blk", "pf"]].copy()
    tg_opp = tg_base[["gid", "team", "fga", "tpa", "fta", "oreb", "dreb", "pf"]].rename(
        columns={"team": "opp", "fga": "opp_fga_g", "tpa": "opp_tpa_g", "fta": "opp_fta_g", "oreb": "opp_oreb_g", "dreb": "opp_dreb_g", "pf": "opp_pf_g"}
    )
    tg_m = tg_base.merge(tg_opp, on=["gid", "opp"], how="left")
    tg_m = tg_m.merge(t_size[["gid", "team", "g_team_wt", "g_team_ht", "g_fc_wt", "g_fc_ht"]], on=["gid", "team"], how="left")

    # Merge opponent shot zones allowed (from ESPN PBP: opponent's rim_m/rim_a in this gid)
    if len(T_zones) and "rim_a" in T_zones.columns and "rim_m" in T_zones.columns:
        tot_a_cols = [c for c in T_zones.columns if c.endswith("_a")]
        tz = T_zones[["gid", "team", "rim_a", "rim_m"]].copy()
        tz["pbp_tot_a"] = T_zones[tot_a_cols].sum(axis=1)
        tz = tz.groupby(["gid", "team"], as_index=False).sum()
        tz_opp = tz.rename(columns={"team": "opp", "rim_a": "opp_rim_a_g", "rim_m": "opp_rim_m_g", "pbp_tot_a": "opp_pbp_a_g"})
        tg_m = tg_m.merge(tz_opp, on=["gid", "opp"], how="left")
    else:
        tg_m["opp_rim_a_g"] = np.nan
        tg_m["opp_rim_m_g"] = np.nan
        tg_m["opp_pbp_a_g"] = np.nan

    tg_m["opp_2pa_g"] = (tg_m["opp_fga_g"].fillna(0) - tg_m["opp_tpa_g"].fillna(0)).clip(lower=0)
    tg_m["dreb_tot_g"] = tg_m["dreb"].fillna(0) + tg_m["opp_oreb_g"].fillna(0)
    tg_m["ones"] = 1.0

    tg_m = tg_m.sort_values(["team", "season", "date", "gid"]).reset_index(drop=True)
    g_t = tg_m.groupby(["team", "season"], sort=False)

    # Prior-only team defensive/physicality profile (rolling 15 games, shift(1), shrunk)
    tg_m["t_fc_wt_prior"] = g_t["g_fc_wt"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(232.0)
    tg_m["t_fc_ht_prior"] = g_t["g_fc_ht"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(80.8)
    tg_m["t_team_wt_prior"] = g_t["g_team_wt"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean()).fillna(216.0)
    tg_m["t_foul_rate_prior"] = shrunk_prior_rate(tg_m, ["team", "season"], "pf", "ones", window=15, k=6.0, prior_mean=19.5)
    tg_m["t_fta_allow_rate_prior"] = shrunk_prior_rate(tg_m, ["team", "season"], "opp_fta_g", "opp_fga_g", window=15, k=400.0, prior_mean=0.25)
    tg_m["t_dreb_pct_prior"] = shrunk_prior_rate(tg_m, ["team", "season"], "dreb", "dreb_tot_g", window=15, k=200.0, prior_mean=0.75)
    tg_m["t_blk_rate_prior"] = shrunk_prior_rate(tg_m, ["team", "season"], "blk", "opp_2pa_g", window=15, k=250.0, prior_mean=0.095)
    tg_m["t_ftr_drawn_prior"] = shrunk_prior_rate(tg_m, ["team", "season"], "fta", "fga", window=15, k=400.0, prior_mean=0.25)
    tg_m["t_rim_fg_allow_prior"] = shrunk_prior_rate(tg_m, ["team", "season"], "opp_rim_m_g", "opp_rim_a_g", window=15, k=120.0, prior_mean=0.635)
    tg_m["t_rim_freq_allow_prior"] = shrunk_prior_rate(tg_m, ["team", "season"], "opp_rim_a_g", "opp_pbp_a_g", window=15, k=400.0, prior_mean=0.33)

    opp_cols = {
        "team": "opp",
        "t_fc_wt_prior": "nba_opp_fc_wt_prior",
        "t_fc_ht_prior": "nba_opp_fc_ht_prior",
        "t_team_wt_prior": "nba_opp_team_wt_prior",
        "t_foul_rate_prior": "nba_opp_foul_rate_prior",
        "t_fta_allow_rate_prior": "nba_opp_fta_allow_rate_prior",
        "t_dreb_pct_prior": "nba_opp_dreb_pct_prior",
        "t_blk_rate_prior": "nba_opp_blk_rate_prior",
        "t_ftr_drawn_prior": "nba_opp_team_ftr_drawn_prior",
        "t_rim_fg_allow_prior": "nba_opp_rim_fg_allow_prior",
        "t_rim_freq_allow_prior": "nba_opp_rim_freq_allow_prior",
    }
    opp_df = tg_m[list(opp_cols.keys()) + ["gid"]].rename(columns=opp_cols)
    pf = pf.merge(opp_df, on=["gid", "opp"], how="left")
    own_fc = tg_m[["gid", "team", "t_fc_wt_prior"]].rename(columns={"t_fc_wt_prior": "nba_team_fc_wt_prior"})
    pf = pf.merge(own_fc, on=["gid", "team"], how="left")

    # Position-specific opponent prior weight on full (gid, team, date, season) x posg grid
    p_pos_wt = pf_act.groupby(["gid", "team", "posg"], as_index=False).agg(wt_m=("wt_min", "sum"), m=("min_safe", "sum"))
    p_pos_wt["g_pos_wt"] = p_pos_wt["wt_m"] / p_pos_wt["m"].clip(lower=1)
    pos_grid = tg_base[["gid", "team", "date", "season"]].drop_duplicates().merge(
        pd.DataFrame({"posg": ["G", "F", "C"]}), how="cross"
    )
    pos_grid = pos_grid.merge(p_pos_wt[["gid", "team", "posg", "g_pos_wt"]], on=["gid", "team", "posg"], how="left")
    pos_grid = pos_grid.sort_values(["team", "posg", "season", "date", "gid"]).reset_index(drop=True)
    pos_grid["opp_pos_wt_prior"] = pos_grid.groupby(["team", "posg", "season"], sort=False)["g_pos_wt"].transform(
        lambda s: s.shift(1).rolling(5, min_periods=1).mean()
    )
    pf = pf.merge(pos_grid[["gid", "team", "posg", "opp_pos_wt_prior"]].rename(columns={"team": "opp"}), on=["gid", "opp", "posg"], how="left")
    pf["opp_pos_wt_prior"] = pf["opp_pos_wt_prior"].fillna(pf["posg"].map(POS_WT))
    pf["nba_weight_delta_pos"] = pf["weight_f"] - pf["opp_pos_wt_prior"]
    pf["nba_team_fc_weight_delta"] = pf["nba_team_fc_wt_prior"].fillna(232.0) - pf["nba_opp_fc_wt_prior"].fillna(232.0)

    # Standardize opponent terms with fixed domain constants (no future-season leakage)
    opp_fc_wt_z = (pf["nba_opp_fc_wt_prior"] - 232.0) / 7.5
    opp_rim_fg_z = (pf["nba_opp_rim_fg_allow_prior"] - 0.635) / 0.035
    opp_blk_z = (pf["nba_opp_blk_rate_prior"] - 0.095) / 0.018
    opp_foul_z = (pf["nba_opp_foul_rate_prior"] - 19.5) / 2.2
    opp_dreb_z = (pf["nba_opp_dreb_pct_prior"] - 0.75) / 0.025
    opp_ftr_drawn_z = (pf["nba_opp_team_ftr_drawn_prior"] - 0.25) / 0.035

    # Mismatch interaction features
    pf["nba_phys_size_vs_opp_fc"] = (0.6 * pf["nba_player_wt_z"] + 0.4 * pf["nba_player_ht_z"]) - opp_fc_wt_z
    pf["nba_phys_rim_x_soft_rim"] = pf["nba_p_rim_share_prior"] * (opp_rim_fg_z - opp_blk_z)
    pf["nba_phys_foul_draw_x_opp_fouls"] = pf["nba_p_ftr_prior"] * opp_foul_z
    pf["nba_phys_oreb_x_opp_weak_dreb"] = pf["nba_p_oreb36_prior"] * (-opp_dreb_z)
    pf["nba_phys_contact_x_soft_interior"] = pf["nba_p_contact_idx_prior"] * (opp_foul_z + opp_rim_fg_z - opp_fc_wt_z) / 3.0
    pf["nba_phys_foul_trouble_risk"] = pf["nba_p_pf36_prior"] * opp_ftr_drawn_z

    pf["slate_date"] = pf["date"].dt.strftime("%Y-%m-%d")
    pf["season_label"] = pf["season"].map(SEASON_LABELS).fillna(pf["season"].astype(str))

    feat_cols = [
        "nba_player_ht_z", "nba_player_wt_z", "nba_player_bmi_z",
        "nba_p_rim_share_prior", "nba_p_ftr_prior", "nba_p_fta36_prior",
        "nba_p_oreb36_prior", "nba_p_pf36_prior", "nba_p_contact_idx_prior",
        "nba_opp_fc_wt_prior", "nba_opp_fc_ht_prior", "nba_opp_team_wt_prior",
        "nba_opp_foul_rate_prior", "nba_opp_fta_allow_rate_prior", "nba_opp_dreb_pct_prior",
        "nba_opp_blk_rate_prior", "nba_opp_rim_fg_allow_prior", "nba_opp_rim_freq_allow_prior",
        "nba_weight_delta_pos", "nba_team_fc_weight_delta", "nba_phys_size_vs_opp_fc", "nba_phys_rim_x_soft_rim", "nba_phys_foul_draw_x_opp_fouls",
        "nba_phys_oreb_x_opp_weak_dreb", "nba_phys_contact_x_soft_interior", "nba_phys_foul_trouble_risk",
    ]
    keep = [
        "gid", "pid", "player_name", "player_norm", "date", "slate_date",
        "season", "season_label", "team", "opp", "posg", "is_pretip", "n_prior_p",
    ] + feat_cols
    return pf[keep], feat_cols


def run_leakage_assertions(pf_in, tg_in, T_zones, P_zones, bios, out_df, feat_cols):
    # 1. Monotonic date check
    s = out_df.sort_values(["pid", "season", "date", "gid"])
    assert (s.groupby(["pid", "season"])["date"].diff().dropna() >= pd.Timedelta(0)).all(), "Date ordering violation"
    assert not out_df.duplicated(["gid", "pid"]).any(), "Duplicate (gid, pid) detected!"
    assert not out_df.duplicated(["slate_date", "pid"]).any(), "Duplicate (slate_date, pid) detected!"

    # 2. First game of player-season must use exact prior mean (zero target leakage)
    g0 = out_df[out_df["n_prior_p"] == 0]
    assert np.allclose(g0["nba_p_ftr_prior"], 0.25, atol=1e-9), "First-game prior leakage in ftr!"
    assert np.allclose(g0["nba_p_fta36_prior"], 3.5, atol=1e-9), "First-game prior leakage in fta36!"

    # 3. Causality mutation test on BOTH 2025-26 max date (2026-04-12) AND 2026-27 latest completed date (2026-12-23)
    mut_results = {}
    for label, target_dt_str in [("2025-26", "2026-04-12"), ("2026-27", "2026-12-23")]:
        target_dt = pd.Timestamp(target_dt_str)
        pf_mut = pf_in.copy()
        tg_mut = tg_in.copy()
        m_pf = pd.to_datetime(pf_mut["date"]) == target_dt
        m_tg = pd.to_datetime(tg_mut["date"]) == target_dt
        assert m_pf.any() and m_tg.any(), f"Missing target date {target_dt_str} for mutation test!"
        for col in ["fta", "fga", "tpa", "oreb", "dreb", "pf", "pts", "reb", "blk"]:
            if col in pf_mut.columns:
                pf_mut.loc[m_pf, col] = 999.0
        pf_mut.loc[m_pf, "min"] = 0.0
        for col in ["fta", "fga", "tpa", "oreb", "dreb", "pf", "blk"]:
            if col in tg_mut.columns:
                tg_mut.loc[m_tg, col] = 999.0
        out_mut, _ = build_features(pf_mut, tg_mut, T_zones, P_zones, bios)
        # Check ALL rows with date <= target_dt (both on target_dt itself and all prior dates!)
        a = out_df[out_df["date"] <= target_dt].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
        b = out_mut[out_mut["date"] <= target_dt].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
        max_diff = float(np.nanmax(np.abs(a.values - b.values)))
        assert max_diff == 0.0, f"CAUSALITY MUTATION TEST FAILED ({label} {target_dt_str}): max_diff={max_diff}"
        mut_results[label] = {"date": target_dt_str, "rows_checked": int(len(a)), "mutation_test_max_diff": max_diff}

    return {
        "monotonic_date": True,
        "unique_gid_pid": True,
        "unique_slate_date_pid": True,
        "first_game_prior_exact": True,
        "mutations": mut_results,
    }


def main():
    pf_hist = pd.read_pickle(f"{BASE}/data/nba_factors/player_features.pkl")
    tg_hist = pd.read_pickle(f"{BASE}/data/nba_factors/team_games.pkl")
    pf_hist = pf_hist[pf_hist["season"].isin([2023, 2024, 2025])].copy()
    tg_hist = tg_hist[tg_hist["season"].isin([2023, 2024, 2025])].copy()
    pf_hist["is_pretip"] = 0

    bios = load_athlete_bios()
    T_hist, P_hist = load_espn_zones()

    # Load 2026-27 completed games (Oct 20 .. Dec 23) + Dec 25 Christmas Day pre-tip slate
    pf_26, tg_26, T_26, P_26 = load_2026_27_espn_data(bios)
    pf_pre, tg_pre = load_pretip_slate("2026-12-25", pf_26, bios)

    pf_cols = [
        "gid", "pid", "team", "opp", "date", "season", "posg", "height", "weight",
        "min", "pts", "reb", "oreb", "pf", "fga", "tpa", "fta", "is_pretip",
    ]
    pf_hist_sub = pf_hist[pf_cols].copy()
    pf_hist_sub["player_name"] = ""
    pf_parts = [pf_hist_sub, pf_26[pf_cols + ["player_name"]]]
    if len(pf_pre):
        pf_parts.append(pf_pre[pf_cols + ["player_name"]])
    pf_all = pd.concat(pf_parts, ignore_index=True)

    tg_cols = ["gid", "team", "opp", "date", "season", "fga", "tpa", "fta", "oreb", "dreb", "blk", "pf"]
    tg_parts = [tg_hist[tg_cols], tg_26[tg_cols]]
    if len(tg_pre):
        tg_parts.append(tg_pre[tg_cols])
    tg_all = pd.concat(tg_parts, ignore_index=True)

    T_all = pd.concat([T_hist, T_26], ignore_index=True).fillna(0)
    P_all = pd.concat([P_hist, P_26], ignore_index=True).fillna(0)

    out_df, feat_cols = build_features(pf_all, tg_all, T_all, P_all, bios)
    leak = run_leakage_assertions(pf_all, tg_all, T_all, P_all, bios, out_df, feat_cols)

    out_path = os.path.join(OUT_DIR, "nba_physicality.parquet")
    out_26_path = os.path.join(OUT_DIR, "nba_physicality_2026_27.parquet")
    out_df.to_parquet(out_path, index=False)
    out_26 = out_df[out_df["season"] == 2026].reset_index(drop=True)
    out_26.to_parquet(out_26_path, index=False)

    cov = {c: round(float(out_df[c].notna().mean() * 100), 4) for c in feat_cols}
    null_pct = round(float(out_df[feat_cols].isna().mean().max() * 100), 4)
    dec25 = out_26[out_26["slate_date"] == "2026-12-25"]
    print(f"NBA physicality built: {out_df.shape}, seasons={out_df['season'].value_counts().sort_index().to_dict()}")
    print(f"Date range: {out_df['slate_date'].min()} .. {out_df['slate_date'].max()}")
    print(f"2026-27 slice: {out_26.shape}, games={out_26['gid'].nunique()} (completed={out_26[out_26['is_pretip']==0]['gid'].nunique()}, pretip={dec25['gid'].nunique()})")
    print(f"Dec 25 slate: {len(dec25)} player rows, {dec25['gid'].nunique()} games, {dec25['team'].nunique()} teams: {sorted(dec25['team'].unique().tolist())}")
    print(f"Leakage assertions: {json.dumps(leak)}")
    print(f"Min feature coverage across {len(feat_cols)} features: {min(cov.values())}% (max null rate: {null_pct}%)")


if __name__ == "__main__":
    main()
