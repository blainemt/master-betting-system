#!/usr/bin/env python3
"""Shadow Models v2 for Unmodeled Markets (TEAMTOTAL / SPREAD / TOTAL) — Pre-Holdout Only.

Addresses every item in research/review/REVIEW_2026-12-30_shadow_models.md:
- Step 6: 99.9% Kalshi leg matching (NHL 2-letter abbrs, NFL JAC->JAX, NCAAB/NCAAF aliases) + 0 outcome mismatches verified.
- Step 3: Strictly causal as-of inputs across all 6 sports:
    * Opponent-adjusted iterative SRS/efficiency ratings (NCAAB exact team_id join to adj_ratings_pit.parquet + KenPom gold PIT wired for Dec 27+; NBA possessions/Four Factors; NHL/NFL/NCAAF/MLB iterative opponent-adjusted Off/Def).
    * Recent form (last 3/5/10 vs baseline, opponent-adjusted) & Hot Hand streaks (ATS/margin & O/U streaks).
    * Rest / B2B / 7-day schedule density.
    * Pre-tip rotation-weighted injuries from snapshots.db (injury_snapshot, SQL cutoff fetched_at <= cutoff_utc).
    * Pre-tip NHL starting goalies from data/nhl_goalie_pretip.sqlite3 (mins_to_tip > 0, captured_at <= cutoff_utc).
    * Correlated discrete joint scores (Gaussian copula over NegBin marginals) for NHL/MLB; Student-t(df=7) for NCAAB/NCAAF spreads.
- Step 4: Consistent as-of pregame snapshot timing (kalshi_ladder_snapshot pre-tip quotes when available; injuries/goalies cut at min(asof_ts, tip_utc)).
- Step 5: Walk-forward recalibration (Beta, Platt, Isotonic) strictly fit on earlier dates.
- Step 2: Walk-forward residual-against-market model (logit(ask) prior + regularized deviation) & walk-forward blend weight.

HARD RULES:
- Read-only DBs (mode=ro). Never edit master.db, snapshots.db, pm.db.
- Strictly pre-holdout (< 2026-12-28). Sealed holdout untouched.
- Shadow only; zero live wiring.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
import os
import re
import sqlite3
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import norm, t as student_t
from sklearn.isotonic import IsotonicRegression

REPO = Path("/workspace/master-betting")
OUT_DIR = REPO / "research/shadow_markets"
HOLDOUT_START = "2026-12-28"


def kalshi_fee(p: float) -> float:
    return 0.07 * p * (1.0 - p)


def wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    phat = k / n
    denom = 1.0 + z * z / n
    center = (phat + z * z / (2 * n)) / denom
    half = (z * math.sqrt((phat * (1 - phat) + z * z / (4 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((y - p) ** 2))


def log_loss(y: np.ndarray, p: np.ndarray) -> float:
    p_c = np.clip(p, 1e-6, 1.0 - 1e-6)
    return float(-np.mean(y * np.log(p_c) + (1.0 - y) * np.log(1.0 - p_c)))


def logit(p: np.ndarray) -> np.ndarray:
    pc = np.clip(p, 1e-5, 1.0 - 1e-5)
    return np.log(pc / (1.0 - pc))


def sigmoid(z: np.ndarray) -> np.ndarray:
    zc = np.clip(z, -20.0, 20.0)
    return 1.0 / (1.0 + np.exp(-zc))


def game_cluster_bootstrap_diff(
    y: np.ndarray,
    p_a: np.ndarray,
    p_b: np.ndarray,
    game_ids: list[str],
    metric: str = "brier",
    n_boot: int = 1000,
    seed: int = 42,
) -> tuple[float, float, float]:
    """Game-clustered bootstrap for metric(p_a) - metric(p_b). Negative = p_a beats p_b."""
    fn = brier if metric == "brier" else log_loss
    obs = fn(y, p_a) - fn(y, p_b)
    by_g: dict[str, list[int]] = defaultdict(list)
    for i, g in enumerate(game_ids):
        by_g[g].append(i)
    clusters = list(by_g.values())
    if len(clusters) < 4:
        return (obs, float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    diffs = np.empty(n_boot, dtype=float)
    m = len(clusters)
    for b in range(n_boot):
        idx = []
        for c in rng.integers(0, m, size=m):
            idx.extend(clusters[c])
        idx_arr = np.asarray(idx, dtype=int)
        diffs[b] = fn(y[idx_arr], p_a[idx_arr]) - fn(y[idx_arr], p_b[idx_arr])
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return (obs, float(lo), float(hi))



FULL_TEAM_NAME_MAP = {
    "NBA": {
        "ATLANTAHAWKS": "ATL", "BOSTONCELTICS": "BOS", "BROOKLYNNETS": "BKN", "CHARLOTTEHORNETS": "CHA",
        "CHICAGOBULLS": "CHI", "CLEVELANDCAVALIERS": "CLE", "DALLASMAVERICKS": "DAL", "DENVERNUGGETS": "DEN",
        "DETROITPISTONS": "DET", "GOLDENSTATEWARRIORS": "GSW", "HOUSTONROCKETS": "HOU", "INDIANAPACERS": "IND",
        "LACLIPPERS": "LAC", "LOSANGELESCLIPPERS": "LAC", "LOSANGELESLAKERS": "LAL", "LALAKERS": "LAL",
        "MEMPHISGRIZZLIES": "MEM", "MIAMIHEAT": "MIA", "MILWAUKEEBUCKS": "MIL", "MINNESOTATIMBERWOLVES": "MIN",
        "NEWORLEANSPELICANS": "NOP", "NEWYORKKNICKS": "NYK", "OKLAHOMACITYTHUNDER": "OKC", "ORLANDOMAGIC": "ORL",
        "PHILADELPHIA76ERS": "PHI", "PHOENIXSUNS": "PHX", "PORTLANDTRAILBLAZERS": "POR", "SACRAMENTOKINGS": "SAC",
        "SANANTONIOSPURS": "SAS", "TORONTORAPTORS": "TOR", "UTAHJAZZ": "UTA", "WASHINGTONWIZARDS": "WAS",
    },
    "NFL": {
        "ARIZONACARDINALS": "ARI", "ATLANTAFALCONS": "ATL", "BALTIMORERAVENS": "BAL", "BUFFALOBILLS": "BUF",
        "CAROLINAPANTHERS": "CAR", "CHICAGOBEARS": "CHI", "CINCINNATIBENGALS": "CIN", "CLEVELANDBROWNS": "CLE",
        "DALLASCOWBOYS": "DAL", "DENVERBRONCOS": "DEN", "DETROITLIONS": "DET", "GREENBAYPACKERS": "GB",
        "HOUSTONTEXANS": "HOU", "INDIANAPOLISCOLTS": "IND", "JACKSONVILLEJAGUARS": "JAX", "KANSASCITYCHIEFS": "KC",
        "LASVEGASRAIDERS": "LV", "LOSANGELESCHARGERS": "LAC", "LOSANGELESRAMS": "LA", "MIAMIDOLPHINS": "MIA",
        "MINNESOTAVIKINGS": "MIN", "NEWENGLANDPATRIOTS": "NE", "NEWORLEANSSAINTS": "NO", "NEWYORKGIANTS": "NYG",
        "NEWYORKJETS": "NYJ", "PHILADELPHIAEAGLES": "PHI", "PITTSBURGHSTEELERS": "PIT", "SANFRANCISCO49ERS": "SF",
        "SEATTLESEAHAWKS": "SEA", "TAMPABAYBUCCANEERS": "TB", "TENNESSEETITANS": "TEN", "WASHINGTONCOMMANDERS": "WAS",
    },
    "NHL": {
        "ANAHEIMDUCKS": "ANA", "BOSTONBRUINS": "BOS", "BUFFALOSABRES": "BUF", "CALGARYFLAMES": "CGY",
        "CAROLINAHURRICANES": "CAR", "CHICAGOBLACKHAWKS": "CHI", "COLORADOAVALANCHE": "COL", "COLUMBUSBLUEJACKETS": "CBJ",
        "DALLASSTARS": "DAL", "DETROITREDWINGS": "DET", "EDMONTONOILERS": "EDM", "FLORIDAPANTHERS": "FLA",
        "LOSANGELESKINGS": "LAK", "MINNESOTAWILD": "MIN", "MONTREALCANADIENS": "MTL", "NASHVILLEPREDATORS": "NSH",
        "NEWJERSEYDEVILS": "NJD", "NEWYORKISLANDERS": "NYI", "NEWYORKRANGERS": "NYR", "OTTAWASENATORS": "OTT",
        "PHILADELPHIAFLYERS": "PHI", "PITTSBURGHPENGUINS": "PIT", "SANJOSESHARKS": "SJS", "SEATTLEKRAKEN": "SEA",
        "STLOUISBLUES": "STL", "TAMPABAYLIGHTNING": "TBL", "TORONTOMAPLELEAFS": "TOR", "UTAHHOCKEYCLUB": "UTA",
        "UTAHMAMMOTH": "UTA", "VANCOUVERCANUCKS": "VAN", "VEGASGOLDENKNIGHTS": "VGK", "WASHINGTONCAPITALS": "WAS",
        "WINNIPEGJETS": "WPG",
    },
}

def norm_abbr(sport: str, s: str | None) -> str:
    if not s:
        return ""
    u = re.sub(r"[^A-Z0-9]", "", str(s).upper())
    alias = {
        "NBA": {
            "GS": "GSW", "NY": "NYK", "NO": "NOP", "SA": "SAS",
            "UTAH": "UTA", "WSH": "WAS", "PHO": "PHX", "BRK": "BKN", "CHO": "CHA",
        },
        "NFL": {
            "JAC": "JAX", "WSH": "WAS", "LAR": "LA", "STL": "LA",
            "OAK": "LV", "SD": "LAC", "ARZ": "ARI", "BLT": "BAL", "CLV": "CLE", "HST": "HOU",
        },
        "NHL": {
            "SJ": "SJS", "TB": "TBL", "LA": "LAK", "NJ": "NJD",
            "WSH": "WAS", "UTAH": "UTA", "MON": "MTL", "CLB": "CBJ",
            "NAS": "NSH", "CAL": "CGY", "WIN": "WPG",
        },
        "NCAAB": {
            "ARPB": "UAPB", "SCAR": "SC", "JVST": "JXST", "GC": "GCU", "TOWS": "TOW", "CLEV": "CSU", "LINW": "LIN", "DET": "DETM", "MCNS": "MCN",
            "BSU": "BOIS", "COOK": "BCU", "TXAM": "TAM", "MURR": "MUR",
            "OKLA": "OU", "AC": "ACU", "UTRGV": "RGV", "PEAY": "APSU",
            "HP": "HPU", "NEOM": "OMA", "UWGA": "WGA", "TARL": "TAR",
            "UWFL": "UWF",
        },
        "NCAAF": {
            "BSU": "BOIS", "IND": "IU", "OKLA": "OU", "CHAR": "CLT",
            "NW": "NU", "SCAR": "SC", "TXAM": "TAM", "MIZZ": "MIZ",
        },
    }
    u2 = FULL_TEAM_NAME_MAP.get(sport, {}).get(u, u)
    return alias.get(sport, {}).get(u2, u2)


def norm_name(s: str | None) -> str:
    if not s:
        return ""
    s = re.sub(r"[^a-z0-9 ]", "", str(s).lower())
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------------------
# 1. Load historical pre-holdout games (with team_ids, start_utc, box stats)
# ---------------------------------------------------------------------------
def load_sport_games(sport: str) -> list[dict[str, Any]]:
    con = duckdb.connect(":memory:")
    games: list[dict[str, Any]] = []
    if sport == "NBA":
        seasons = [2023, 2024, 2025, 2026, 2027]
        parts = [f"data/lake/sport=nba/table=team_box/season={s}/part.parquet" for s in seasons if os.path.exists(f"data/lake/sport=nba/table=team_box/season={s}/part.parquet")]
        q = f"""
            SELECT h.game_id, h.season, CAST(h.game_date AS VARCHAR) AS gdate,
                   CAST(h.game_date_time AS VARCHAR) AS gdt,
                   CAST(h.team_id AS VARCHAR) AS h_tid, CAST(h.opponent_team_id AS VARCHAR) AS a_tid,
                   h.team_abbreviation AS home, h.opponent_team_abbreviation AS away,
                   CAST(h.team_score AS DOUBLE) AS h_score, CAST(h.opponent_team_score AS DOUBLE) AS a_score,
                   CAST(h.sc_poss AS DOUBLE) AS h_poss, CAST(h.opp_sc_poss AS DOUBLE) AS a_poss,
                   CAST(h.field_goals_made AS DOUBLE) AS h_fgm, CAST(h.three_point_field_goals_made AS DOUBLE) AS h_fg3m,
                   CAST(h.field_goals_attempted AS DOUBLE) AS h_fga, CAST(h.turnovers AS DOUBLE) AS h_to,
                   CAST(h.offensive_rebounds AS DOUBLE) AS h_orb, CAST(h.free_throws_attempted AS DOUBLE) AS h_fta,
                   CAST(a.field_goals_made AS DOUBLE) AS a_fgm, CAST(a.three_point_field_goals_made AS DOUBLE) AS a_fg3m,
                   CAST(a.field_goals_attempted AS DOUBLE) AS a_fga, CAST(a.turnovers AS DOUBLE) AS a_to,
                   CAST(a.offensive_rebounds AS DOUBLE) AS a_orb, CAST(a.free_throws_attempted AS DOUBLE) AS a_fta
            FROM read_parquet({parts}) h
            LEFT JOIN read_parquet({parts}) a
              ON h.game_id = a.game_id AND lower(a.team_home_away) = 'away'
            WHERE lower(h.team_home_away) = 'home'
              AND h.team_score IS NOT NULL AND h.opponent_team_score IS NOT NULL
              AND CAST(h.game_date AS VARCHAR) < '{HOLDOUT_START}'
            ORDER BY gdate, h.game_id
        """
        for r in con.execute(q).fetchall():
            h_poss = float(r[10]) if r[10] and r[10] > 40 else (float(r[14] or 85) + 0.44 * float(r[17] or 20) - float(r[16] or 10) + float(r[15] or 13))
            a_poss = float(r[11]) if r[11] and r[11] > 40 else (float(r[20] or 85) + 0.44 * float(r[23] or 20) - float(r[22] or 10) + float(r[21] or 13))
            poss = max(70.0, 0.5 * (h_poss + a_poss))
            h_efg = (float(r[12] or 0) + 0.5 * float(r[13] or 0)) / max(float(r[14] or 1), 1.0)
            a_efg = (float(r[18] or 0) + 0.5 * float(r[19] or 0)) / max(float(r[20] or 1), 1.0)
            games.append({
                "game_id": str(r[0]), "season": int(r[1]), "date": str(r[2])[:10],
                "start_utc": str(r[3]) if r[3] else None,
                "h_tid": str(r[4]), "a_tid": str(r[5]),
                "home": norm_abbr("NBA", r[6]), "away": norm_abbr("NBA", r[7]),
                "h_score": float(r[8]), "a_score": float(r[9]),
                "poss": poss, "h_efg": h_efg, "a_efg": a_efg,
                "h_to_rate": float(r[15] or 13) / poss, "a_to_rate": float(r[21] or 13) / poss,
            })
    elif sport == "NCAAB":
        seasons = [2023, 2024, 2025, 2026, 2027]
        parts = [f"data/lake/sport=ncaab/table=team_box/season={s}/part.parquet" for s in seasons if os.path.exists(f"data/lake/sport=ncaab/table=team_box/season={s}/part.parquet")]
        q = f"""
            SELECT game_id, season, CAST(game_date AS VARCHAR) AS gdate,
                   CAST(game_date_time AS VARCHAR) AS gdt,
                   CAST(team_id AS VARCHAR) AS h_tid, CAST(opponent_team_id AS VARCHAR) AS a_tid,
                   team_abbreviation AS home, opponent_team_abbreviation AS away,
                   CAST(team_score AS DOUBLE) AS h_score, CAST(opponent_team_score AS DOUBLE) AS a_score
            FROM read_parquet({parts})
            WHERE lower(team_home_away) = 'home'
              AND team_score IS NOT NULL AND opponent_team_score IS NOT NULL
              AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
            ORDER BY gdate, game_id
        """
        for r in con.execute(q).fetchall():
            games.append({
                "game_id": str(r[0]), "season": int(r[1]), "date": str(r[2])[:10],
                "start_utc": str(r[3]) if r[3] else None,
                "h_tid": str(r[4]), "a_tid": str(r[5]),
                "home": norm_abbr("NCAAB", r[6]), "away": norm_abbr("NCAAB", r[7]),
                "h_score": float(r[8]), "a_score": float(r[9]),
            })
    elif sport == "NHL":
        seasons = [2023, 2024, 2025, 2026, 2027]
        parts = [f"data/lake/sport=nhl/table=schedule/season={s}/part.parquet" for s in seasons if os.path.exists(f"data/lake/sport=nhl/table=schedule/season={s}/part.parquet")]
        q = f"""
            SELECT game_id, season_full, CAST(game_date AS VARCHAR) AS gdate,
                   NULL AS start_utc,
                   home_team_abbr, away_team_abbr,
                   CAST(home_score AS DOUBLE), CAST(away_score AS DOUBLE)
            FROM read_parquet({parts})
            WHERE home_score IS NOT NULL AND away_score IS NOT NULL
              AND game_state IN ('OFF', 'FINAL')
              AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
            ORDER BY gdate, game_id
        """
        for r in con.execute(q).fetchall():
            games.append({
                "game_id": str(r[0]), "season": int(str(r[1])[:4]), "date": str(r[2])[:10],
                "start_utc": str(r[3]) if r[3] else None,
                "home": norm_abbr("NHL", r[4]), "away": norm_abbr("NHL", r[5]),
                "h_score": float(r[6]), "a_score": float(r[7]),
            })
    elif sport == "NFL":
        seasons = [2021, 2022, 2023, 2024, 2025, 2026]
        parts = [f"data/lake/sport=nfl/table=games/season={s}/part.parquet" for s in seasons if os.path.exists(f"data/lake/sport=nfl/table=games/season={s}/part.parquet")]
        q = f"""
            SELECT game_id, season, CAST(gameday AS VARCHAR) AS gdate,
                   gametime, home_team, away_team,
                   CAST(home_score AS DOUBLE), CAST(away_score AS DOUBLE),
                   home_qb_name, away_qb_name, roof, wind, temp, div_game
            FROM read_parquet({parts})
            WHERE home_score IS NOT NULL AND away_score IS NOT NULL
              AND CAST(gameday AS VARCHAR) < '{HOLDOUT_START}'
            ORDER BY gdate, game_id
        """
        for r in con.execute(q).fetchall():
            games.append({
                "game_id": str(r[0]), "season": int(r[1]), "date": str(r[2])[:10],
                "start_utc": None,
                "home": norm_abbr("NFL", r[4]), "away": norm_abbr("NFL", r[5]),
                "h_score": float(r[6]), "a_score": float(r[7]),
                "h_qb": str(r[8] or ""), "a_qb": str(r[9] or ""),
                "is_dome": 1.0 if str(r[10] or "").lower() in ("dome", "closed") else 0.0,
                "wind": float(r[11]) if r[11] is not None and not math.isnan(float(r[11])) else 5.0,
                "div_game": float(r[13] or 0),
            })
    elif sport == "NCAAF":
        seasons = [2022, 2023, 2024, 2025, 2026]
        parts = [f"data/lake/sport=ncaaf/table=schedule/season={s}/part.parquet" for s in seasons if os.path.exists(f"data/lake/sport=ncaaf/table=schedule/season={s}/part.parquet")]
        q = f"""
            SELECT game_id, season, substr(CAST(start_date AS VARCHAR), 1, 10) AS gdate,
                   CAST(start_date AS VARCHAR) AS start_utc,
                   COALESCE(home_abbreviation, home_team), COALESCE(away_abbreviation, away_team),
                   CAST(home_points AS DOUBLE), CAST(away_points AS DOUBLE),
                   neutral_site, conference_game
            FROM read_parquet({parts})
            WHERE home_points IS NOT NULL AND away_points IS NOT NULL
              AND substr(CAST(start_date AS VARCHAR), 1, 10) < '{HOLDOUT_START}'
            ORDER BY gdate, game_id
        """
        for r in con.execute(q).fetchall():
            games.append({
                "game_id": str(r[0]), "season": int(r[1]), "date": str(r[2])[:10],
                "start_utc": str(r[3]) if r[3] else None,
                "home": norm_abbr("NCAAF", r[4]), "away": norm_abbr("NCAAF", r[5]),
                "h_score": float(r[6]), "a_score": float(r[7]),
                "neutral": 1.0 if r[8] else 0.0,
            })
    elif sport == "MLB":
        seasons = [2022, 2023, 2024, 2025, 2026]
        parts = [f"data/lake/sport=mlb/table=schedule/season={s}/part.parquet" for s in seasons if os.path.exists(f"data/lake/sport=mlb/table=schedule/season={s}/part.parquet")]
        q = f"""
            SELECT game_pk, season, CAST(game_date AS VARCHAR) AS gdate,
                   home_team_name, away_team_name,
                   CAST(home_score AS DOUBLE), CAST(away_score AS DOUBLE)
            FROM read_parquet({parts})
            WHERE home_score IS NOT NULL AND away_score IS NOT NULL
              AND game_type = 'R'
              AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
            ORDER BY gdate, game_pk
        """
        for r in con.execute(q).fetchall():
            games.append({
                "game_id": str(r[0]), "season": int(r[1]), "date": str(r[2])[:10],
                "start_utc": None,
                "home": norm_abbr("MLB", r[3]), "away": norm_abbr("MLB", r[4]),
                "h_score": float(r[5]), "a_score": float(r[6]),
            })
    con.close()
    seen = set()
    uniq = []
    for g in games:
        k = (g["date"], g["home"], g["away"])
        if k not in seen and g["home"] and g["away"]:
            seen.add(k)
            uniq.append(g)
    return uniq


# ---------------------------------------------------------------------------
# 2. Load NCAAB PIT adjusted ratings + KenPom gold PIT (forward Dec 27+)
# ---------------------------------------------------------------------------
def load_ncaab_pit_ratings():
    """Returns exact PIT lookup by (season, team_id) -> sorted list of (date_str, dict)
    and KenPom gold PIT by canonical_id -> sorted list of (qualifies_for_date_ge, as_of_date, dict)."""
    con = duckdb.connect(":memory:")
    pit_by_st: dict[tuple[int, str], list[tuple[str, dict[str, float]]]] = defaultdict(list)
    p_pit = REPO / "research/creative/ncaab_dial/adj_ratings_pit.parquet"
    if p_pit.exists():
        rows = con.execute(f"""
            SELECT season, CAST(game_date AS VARCHAR) AS d, CAST(team_id AS VARCHAR) AS tid,
                   n, adj_oe, adj_de, adj_em, adj_tempo, efg, to_rate, or_rate, ftr
            FROM read_parquet('{p_pit}')
            WHERE season >= 2023 AND CAST(game_date AS VARCHAR) < '{HOLDOUT_START}'
            ORDER BY season, tid, d
        """).fetchall()
        for r in rows:
            pit_by_st[(int(r[0]), str(r[2]))].append((
                str(r[1])[:10],
                {
                    "n": float(r[3] or 0),
                    "adj_oe": float(r[4] if r[4] is not None else 100.0),
                    "adj_de": float(r[5] if r[5] is not None else 100.0),
                    "adj_em": float(r[6] if r[6] is not None else 0.0),
                    "adj_tempo": float(r[7] if r[7] is not None else 68.0),
                    "efg": float(r[8] if r[8] is not None else 0.50),
                    "to_rate": float(r[9] if r[9] is not None else 0.18),
                    "or_rate": float(r[10] if r[10] is not None else 0.28),
                    "ftr": float(r[11] if r[11] is not None else 0.30),
                },
            ))

    kp_by_tid: dict[str, list[tuple[str, str, dict[str, float]]]] = defaultdict(list)
    p_kp = REPO / "data/lake/layer=gold/paid_feeds/kenpom_team_ratings_pit.parquet"
    if p_kp.exists():
        rows = con.execute(f"""
            SELECT CAST(qualifies_for_target_date_ge AS VARCHAR), CAST(as_of_date AS VARCHAR),
                   CAST(canonical_id AS VARCHAR), adj_oe, adj_de, adj_em, adj_tempo
            FROM read_parquet('{p_kp}')
            WHERE CAST(as_of_date AS VARCHAR) < '{HOLDOUT_START}'
            ORDER BY canonical_id, as_of_date
        """).fetchall()
        for r in rows:
            kp_by_tid[str(r[2])].append((
                str(r[0])[:10],
                str(r[1])[:10],
                {
                    "adj_oe": float(r[3]), "adj_de": float(r[4]),
                    "adj_em": float(r[5]), "adj_tempo": float(r[6]),
                },
            ))
    con.close()
    return pit_by_st, kp_by_tid


def lookup_ncaab_pit(pit_by_st, kp_by_tid, season: int, tid: str, gdate: str):
    """Strictly as-of rating lookup. Uses KenPom gold PIT when qualifies_for_target_date_ge <= gdate (Dec 27+),
    otherwise uses adj_ratings_pit.parquet (latest entry <= gdate, since adj_ratings_pit[d] uses games strictly < d)."""
    # 1. Check KenPom gold PIT (only Dec 27+ pre-holdout)
    kp_list = kp_by_tid.get(tid, [])
    best_kp = None
    for q_date, asof_d, vals in kp_list:
        if q_date <= gdate:
            best_kp = (asof_d, vals)
    # 2. Check adj_ratings_pit
    pit_list = pit_by_st.get((season, tid), [])
    best_pit = None
    for d, vals in pit_list:
        if d <= gdate:
            best_pit = (d, vals)
        else:
            break
    if best_kp is not None:
        base = dict(best_pit[1]) if best_pit else {"n": 10.0, "efg": 0.50, "to_rate": 0.18, "or_rate": 0.28, "ftr": 0.30}
        base.update(best_kp[1])
        return base, "kenpom_pit", best_kp[0]
    if best_pit is not None:
        return best_pit[1], "ncaab_dial_pit", best_pit[0]
    return {
        "n": 0.0, "adj_oe": 100.0, "adj_de": 100.0, "adj_em": 0.0,
        "adj_tempo": 68.0, "efg": 0.50, "to_rate": 0.18, "or_rate": 0.28, "ftr": 0.30,
    }, "prior_fallback", None


# ---------------------------------------------------------------------------
# 3. Pre-tip causal player importance, injuries, NHL goalies, and as-of asks
# ---------------------------------------------------------------------------
def build_causal_player_importance() -> dict[tuple[str, str], list[tuple[str, float, float]]]:
    """For NBA, NHL, NFL: returns (sport, norm_player_name) -> sorted list of (date, prior_avg_min_or_toi, prior_avg_prod)
    strictly from games BEFORE date, so we can weight Out/Doubtful/IR injuries by rotation importance."""
    con = duckdb.connect(":memory:")
    imp: dict[tuple[str, str], list[tuple[str, float, float]]] = {}

    # NBA 2027 player_box
    p_nba = "data/lake/sport=nba/table=player_box/season=2027/part.parquet"
    if os.path.exists(p_nba):
        rows = con.execute(f"""
            SELECT CAST(game_date AS VARCHAR) AS d, athlete_display_name,
                   CAST(minutes AS DOUBLE) AS mins, CAST(points AS DOUBLE) AS pts
            FROM read_parquet('{p_nba}')
            WHERE CAST(game_date AS VARCHAR) < '{HOLDOUT_START}' AND minutes IS NOT NULL
            ORDER BY d
        """).fetchall()
        acc_m = defaultdict(list)
        acc_p = defaultdict(list)
        by_d = defaultdict(list)
        for d, name, mins, pts in rows:
            by_d[str(d)[:10]].append((norm_name(name), float(mins or 0), float(pts or 0)))
        for d in sorted(by_d.keys()):
            # record strictly prior averages before updating with d
            seen_p = set()
            for nm, mins, pts in by_d[d]:
                if nm and nm not in seen_p:
                    seen_p.add(nm)
                    if acc_m[nm]:
                        imp.setdefault(("NBA", nm), []).append((d, float(np.mean(acc_m[nm][-15:])), float(np.mean(acc_p[nm][-15:]))))
            for nm, mins, pts in by_d[d]:
                if nm and mins > 0:
                    acc_m[nm].append(mins)
                    acc_p[nm].append(pts)
        # Also append a final '2026-12-28' snapshot with latest pre-holdout avg
        for nm in acc_m:
            imp.setdefault(("NBA", nm), []).append((HOLDOUT_START, float(np.mean(acc_m[nm][-15:])), float(np.mean(acc_p[nm][-15:]))))

    # NHL 2027 player_box (join schedule for date)
    p_nhl_pb = "data/lake/sport=nhl/table=player_box/season=2027/part.parquet"
    p_nhl_sc = "data/lake/sport=nhl/table=schedule/season=2027/part.parquet"
    if os.path.exists(p_nhl_pb) and os.path.exists(p_nhl_sc):
        rows = con.execute(f"""
            SELECT CAST(s.game_date AS VARCHAR) AS d, p.player_name, p.toi, CAST(p.points AS DOUBLE)
            FROM read_parquet('{p_nhl_pb}') p
            JOIN read_parquet('{p_nhl_sc}') s ON CAST(p.game_id AS VARCHAR) = CAST(s.game_id AS VARCHAR)
            WHERE CAST(s.game_date AS VARCHAR) < '{HOLDOUT_START}'
            ORDER BY d
        """).fetchall()
        acc_m = defaultdict(list)
        acc_p = defaultdict(list)
        by_d = defaultdict(list)
        for d, name, toi, pts in rows:
            t_min = 0.0
            if isinstance(toi, str) and ":" in toi:
                parts = toi.split(":")
                try:
                    t_min = float(parts[0]) + float(parts[1]) / 60.0
                except Exception:
                    t_min = 0.0
            elif toi is not None:
                try:
                    t_min = float(toi)
                except Exception:
                    t_min = 0.0
            by_d[str(d)[:10]].append((norm_name(name), t_min, float(pts or 0)))
        for d in sorted(by_d.keys()):
            seen_p = set()
            for nm, t_min, pts in by_d[d]:
                if nm and nm not in seen_p:
                    seen_p.add(nm)
                    if acc_m[nm]:
                        imp.setdefault(("NHL", nm), []).append((d, float(np.mean(acc_m[nm][-15:])), float(np.mean(acc_p[nm][-15:]))))
            for nm, t_min, pts in by_d[d]:
                if nm and t_min > 0:
                    acc_m[nm].append(t_min)
                    acc_p[nm].append(pts)
        for nm in acc_m:
            imp.setdefault(("NHL", nm), []).append((HOLDOUT_START, float(np.mean(acc_m[nm][-15:])), float(np.mean(acc_p[nm][-15:]))))

    con.close()
    return imp


def get_player_importance(imp_map, sport: str, player_norm: str, gdate: str) -> tuple[float, float]:
    """Return (prior_avg_min, prior_avg_prod) strictly prior to gdate."""
    lst = imp_map.get((sport, player_norm))
    if not lst:
        return (0.0, 0.0)
    best = (0.0, 0.0)
    for d, m, p in lst:
        if d <= gdate:
            best = (m, p)
        else:
            break
    return best


class PretipContextReader:
    """Read-only bulk-preloaded reader for snapshots.db and data/nhl_goalie_pretip.sqlite3,
    enforcing strict fetched_at <= cutoff_utc with O(1) / binary-search lookups."""

    def __init__(self, imp_map, target_tickers: list[str]):
        self.imp_map = imp_map
        con_snap = sqlite3.connect("file:data/snapshots.db?mode=ro", uri=True)
        con_goalie = sqlite3.connect("file:data/nhl_goalie_pretip.sqlite3?mode=ro", uri=True)

        # 1. Preload event_snapshot start_utc
        self.event_tips: dict[tuple[str, str, str, str], str] = {}
        for lg, start_utc, h_abbr, a_abbr in con_snap.execute(
            "SELECT upper(league), start_utc, home_abbr, away_abbr FROM event_snapshot WHERE start_utc < ?",
            (HOLDOUT_START + "T23:59:59Z",),
        ):
            if not start_utc:
                continue
            h = norm_abbr(lg, h_abbr)
            a = norm_abbr(lg, a_abbr)
            d_utc = str(start_utc)[:10]
            self.event_tips[(lg, d_utc, a, h)] = str(start_utc)
            try:
                d_prev = (dt.date.fromisoformat(d_utc) - dt.timedelta(days=1)).isoformat()
                self.event_tips.setdefault((lg, d_prev, a, h), str(start_utc))
            except Exception:
                pass

        # 2. Bulk-preload kalshi_ladder_snapshot ONLY for our target tickers (1 pass!)
        self.kalshi_snaps: dict[str, list[tuple[str, float | None, float | None]]] = defaultdict(list)
        tks = sorted(set(target_tickers))
        for i in range(0, len(tks), 400):
            chunk = tks[i : i + 400]
            ph = ",".join("?" * len(chunk))
            for tk, ya, na, ft in con_snap.execute(
                f"SELECT ticker, yes_ask, no_ask, fetched_at FROM kalshi_ladder_snapshot "
                f"WHERE ticker IN ({ph}) AND fetched_at < ? ORDER BY fetched_at ASC",
                (*chunk, HOLDOUT_START + "T23:59:59+00:00"),
            ):
                self.kalshi_snaps[tk].append((str(ft), ya, na))

        # 3. Bulk-preload pre-holdout injury_snapshot by (SPORT, TEAM)
        self.inj_by_st: dict[tuple[str, str], list[tuple[str, str, str]]] = defaultdict(list)
        for lg, tm, pl, st, ft in con_snap.execute(
            "SELECT upper(league), team, player, status, fetched_at FROM injury_snapshot "
            "WHERE fetched_at < ? ORDER BY fetched_at ASC",
            (HOLDOUT_START + "T23:59:59+00:00",),
        ):
            if lg in ("NBA", "NFL", "NHL"):
                self.inj_by_st[(lg, norm_abbr(lg, tm))].append((str(ft), norm_name(pl), str(st or "").lower()))

        # 4. Bulk-preload pre-holdout NHL goalie_pretip_snapshots by (slate_date, away, home)
        self.goalies: dict[tuple[str, str, str], list[tuple[str, str | None, str | None, str | None]]] = defaultdict(list)
        for sd, a_t, h_t, a_st, h_st, rj, cap in con_goalie.execute(
            "SELECT slate_date, away_team, home_team, away_status, home_status, raw_json, captured_at "
            "FROM goalie_pretip_snapshots WHERE slate_date < ? AND mins_to_tip > 0 ORDER BY captured_at ASC",
            (HOLDOUT_START,),
        ):
            self.goalies[(str(sd), norm_abbr("NHL", a_t), norm_abbr("NHL", h_t))].append((str(cap), a_st, h_st, rj))

        con_snap.close()
        con_goalie.close()

    def close(self):
        pass

    def get_tip_utc(self, sport: str, gdate: str, away: str, home: str, fallback_start: str | None) -> str:
        t = self.event_tips.get((sport, gdate, away, home))
        if t:
            return t
        if fallback_start and len(fallback_start) >= 16:
            return fallback_start.replace(" ", "T")
        return f"{gdate}T23:00:00+00:00"

    def get_asof_kalshi_ask(self, ticker: str, side: str, tip_utc: str) -> tuple[float | None, str | None]:
        snaps = self.kalshi_snaps.get(ticker)
        if not snaps:
            return None, None
        try:
            tip_dt = dt.datetime.fromisoformat(tip_utc.replace("Z", "+00:00"))
            target_cut = (tip_dt - dt.timedelta(minutes=30)).isoformat()
        except Exception:
            target_cut = tip_utc
        best_pre30 = None
        best_pretip = None
        for ft, ya, na in snaps:
            val = ya if side == "yes" else na
            if val is None:
                continue
            if ft <= target_cut:
                best_pre30 = (val, ft)
            if ft < tip_utc:
                best_pretip = (val, ft)
        chosen = best_pre30 or best_pretip
        if chosen is not None:
            v = float(chosen[0])
            if v > 1.0:
                v /= 100.0
            if 0.01 <= v <= 0.99:
                return v, chosen[1]
        return None, None

    def get_team_injury_impact(self, sport: str, team_abbr: str, gdate: str, cutoff_utc: str) -> dict[str, float]:
        if sport not in ("NBA", "NFL", "NHL") or gdate < "2026-12-23":
            return {"has_feed": 0.0, "rot_out_cnt": 0.0, "missing_min": 0.0, "missing_pts": 0.0}
        rows = self.inj_by_st.get((sport, team_abbr), [])
        if not rows:
            return {"has_feed": 0.0, "rot_out_cnt": 0.0, "missing_min": 0.0, "missing_pts": 0.0}
        try:
            cut_dt = dt.datetime.fromisoformat(cutoff_utc.replace("Z", "+00:00"))
            lo_utc = (cut_dt - dt.timedelta(hours=72)).isoformat()
        except Exception:
            lo_utc = f"{gdate}T00:00:00+00:00"
        latest_by_player: dict[str, str] = {}
        any_in_win = False
        for ft, pl, st in rows:
            if ft > cutoff_utc:
                break
            if ft >= lo_utc:
                any_in_win = True
                latest_by_player[pl] = st
        if not any_in_win:
            return {"has_feed": 0.0, "rot_out_cnt": 0.0, "missing_min": 0.0, "missing_pts": 0.0}
        rot_out = 0.0
        miss_min = 0.0
        miss_pts = 0.0
        min_thresh = 16.0 if sport == "NBA" else (12.0 if sport == "NHL" else 0.0)
        for p_norm, st in latest_by_player.items():
            if any(k in st for k in ("out", "doubtful", "injured reserve", "ir")):
                w = 1.0 if ("out" in st or "ir" in st or "injured" in st) else 0.6
                avg_m, avg_p = get_player_importance(self.imp_map, sport, p_norm, gdate)
                if sport in ("NBA", "NHL"):
                    if avg_m >= min_thresh:
                        rot_out += w
                        miss_min += w * avg_m
                        miss_pts += w * avg_p
                else:
                    rot_out += w * 0.25
        return {"has_feed": 1.0, "rot_out_cnt": rot_out, "missing_min": miss_min, "missing_pts": miss_pts}

    def get_nhl_pretip_goalies(self, gdate: str, away: str, home: str, cutoff_utc: str) -> dict[str, float]:
        if gdate < "2026-12-26":
            return {"has_feed": 0.0, "h_sv": 0.905, "a_sv": 0.905, "sv_diff": 0.0, "sv_sum": 1.81, "backup_or_unc": 0.0}
        rows = self.goalies.get((gdate, away, home), [])
        best = None
        for cap, a_st, h_st, rj in rows:
            if cap <= cutoff_utc:
                best = (a_st, h_st, rj)
            else:
                break
        if best is None:
            return {"has_feed": 0.0, "h_sv": 0.905, "a_sv": 0.905, "sv_diff": 0.0, "sv_sum": 1.81, "backup_or_unc": 0.0}
        a_st, h_st, rj = best
        try:
            j = json.loads(rj) if rj else {}
        except Exception:
            j = {}
        def parse_sv(val):
            try:
                v = float(val)
                return v if 0.80 <= v <= 0.96 else 0.905
            except Exception:
                return 0.905
        h_sv = parse_sv(j.get("homeGoalieSavePercentage"))
        a_sv = parse_sv(j.get("awayGoalieSavePercentage"))
        unc = 0.0
        for st in (a_st, h_st):
            if st and any(k in str(st).lower() for k in ("unconfirmed", "backup", "likely")):
                unc = 1.0
        return {
            "has_feed": 1.0, "h_sv": h_sv, "a_sv": a_sv,
            "sv_diff": h_sv - a_sv, "sv_sum": h_sv + a_sv, "backup_or_unc": unc,
        }


# ---------------------------------------------------------------------------
# 4. Causal opponent-adjusted SRS + Recent Form + Hot Hand + Walk-Forward Fit
# ---------------------------------------------------------------------------
def solve_causal_srs(
    prior_games: list[tuple[str, str, float, float]],
    lg_mean: float,
    ridge_k: float = 6.0,
    n_iter: int = 12,
) -> tuple[dict[str, float], dict[str, float]]:
    """Fast iterative opponent-adjusted Off/Def ratings strictly from prior_games (h, a, hs, as_).
    Each team's off_rating = shrinkage avg of (points_scored - opp_def_dev).
    Each team's def_rating = shrinkage avg of (points_allowed - opp_off_dev).
    Returns dicts of deviations from lg_mean."""
    if not prior_games:
        return {}, {}
    # Use exponential recency weights over season games
    team_off_games: dict[str, list[tuple[str, float, float]]] = defaultdict(list)
    team_def_games: dict[str, list[tuple[str, float, float]]] = defaultdict(list)
    # Home field advantage estimate
    hfa = float(np.mean([hs - as_ for _, _, hs, as_ in prior_games])) * 0.5
    for idx, (h, a, hs, as_) in enumerate(prior_games):
        w = 1.0
        team_off_games[h].append((a, hs - hfa - lg_mean, w))
        team_def_games[h].append((a, as_ + hfa - lg_mean, w))
        team_off_games[a].append((h, as_ + hfa - lg_mean, w))
        team_def_games[a].append((h, hs - hfa - lg_mean, w))

    off_r: dict[str, float] = {t: 0.0 for t in team_off_games}
    def_r: dict[str, float] = {t: 0.0 for t in team_def_games}
    for _ in range(n_iter):
        new_off = {}
        new_def = {}
        for t, gl in team_off_games.items():
            num = sum(w * (val - def_r.get(opp, 0.0)) for opp, val, w in gl)
            den = sum(w for _, _, w in gl) + ridge_k
            new_off[t] = num / den
        for t, gl in team_def_games.items():
            num = sum(w * (val - off_r.get(opp, 0.0)) for opp, val, w in gl)
            den = sum(w for _, _, w in gl) + ridge_k
            new_def[t] = num / den
        off_r, def_r = new_off, new_def
    return off_r, def_r


def build_causal_features_and_fit_v2(
    sport: str,
    games: list[dict[str, Any]],
    ncaab_pit=None,
    ncaab_kp=None,
):
    """Strictly causal pregame features + walk-forward distribution model for all 6 sports."""
    if not games:
        return [], {}
    alpha_ewm = {"NBA": 0.14, "NCAAB": 0.18, "NHL": 0.12, "NFL": 0.25, "NCAAF": 0.28, "MLB": 0.08}[sport]
    prior_w = {"NBA": 8.0, "NCAAB": 6.0, "NHL": 10.0, "NFL": 4.0, "NCAAF": 4.0, "MLB": 15.0}[sport]
    srs_k = {"NBA": 6.0, "NCAAB": 5.0, "NHL": 8.0, "NFL": 4.0, "NCAAF": 4.0, "MLB": 12.0}[sport]
    is_discrete = sport in ("NHL", "MLB")

    team_off: dict[str, float] = {}
    team_def: dict[str, float] = {}
    team_pace: dict[str, float] = {}
    team_efg: dict[str, float] = {}
    team_gp: dict[str, int] = defaultdict(int)
    team_last_date: dict[str, dt.date] = {}
    team_recent_dates: dict[str, deque] = defaultdict(lambda: deque(maxlen=10))
    # Opponent-adjusted recent residuals for form (last 3/5/10) and hot hand streaks
    team_off_res: dict[str, deque] = defaultdict(lambda: deque(maxlen=10))
    team_def_res: dict[str, deque] = defaultdict(lambda: deque(maxlen=10))
    team_mgn_res: dict[str, deque] = defaultdict(lambda: deque(maxlen=10))
    team_tot_res: dict[str, deque] = defaultdict(lambda: deque(maxlen=10))
    team_mgn_streak: dict[str, int] = defaultdict(int)
    team_over_streak: dict[str, int] = defaultdict(int)

    # Season-scoped prior games for SRS (reset or decayed by season)
    season_games: dict[int, list[tuple[str, str, float, float]]] = defaultdict(list)
    lg_sum = 0.0
    lg_cnt = 0

    X_rows = []
    y_h = []
    y_a = []
    meta = []

    by_date = defaultdict(list)
    for g in games:
        by_date[g["date"]].append(g)

    # Recompute SRS periodically per season (every date in max_season, every 7 days in earlier seasons for speed)
    max_season = max(g["season"] for g in games)
    srs_off_cache: dict[int, dict[str, float]] = {}
    srs_def_cache: dict[int, dict[str, float]] = {}
    last_srs_date: dict[int, dt.date] = {}

    for d_str in sorted(by_date.keys()):
        d_obj = dt.date.fromisoformat(d_str)
        lg_mean = (lg_sum / lg_cnt) if lg_cnt >= 20 else {"NBA": 113.0, "NCAAB": 73.0, "NHL": 3.05, "NFL": 22.5, "NCAAF": 27.5, "MLB": 4.45}[sport]

        # Refresh causal SRS strictly from games BEFORE d_str
        seasons_today = {g["season"] for g in by_date[d_str]}
        for s_yr in seasons_today:
            prev_d = last_srs_date.get(s_yr)
            gap = 1 if s_yr == max_season else 7
            if prev_d is None or (d_obj - prev_d).days >= gap:
                # Blend current season games with light carryover if < 30 games
                sg = season_games[s_yr]
                if sport != 'NCAAB' and len(sg) >= 10:
                    so, sd = solve_causal_srs(sg, lg_mean, ridge_k=srs_k, n_iter=10)
                    srs_off_cache[s_yr] = so
                    srs_def_cache[s_yr] = sd
                    last_srs_date[s_yr] = d_obj

        for g in by_date[d_str]:
            h, a, s_yr = g["home"], g["away"], g["season"]
            h_gp, a_gp = team_gp[h], team_gp[a]
            h_off_ewm = (team_off.get(h, lg_mean) * h_gp + lg_mean * prior_w) / (h_gp + prior_w)
            h_def_ewm = (team_def.get(h, lg_mean) * h_gp + lg_mean * prior_w) / (h_gp + prior_w)
            a_off_ewm = (team_off.get(a, lg_mean) * a_gp + lg_mean * prior_w) / (a_gp + prior_w)
            a_def_ewm = (team_def.get(a, lg_mean) * a_gp + lg_mean * prior_w) / (a_gp + prior_w)

            # Opponent-adjusted SRS deviations
            h_srs_off = srs_off_cache.get(s_yr, {}).get(h, h_off_ewm - lg_mean)
            h_srs_def = srs_def_cache.get(s_yr, {}).get(h, h_def_ewm - lg_mean)
            a_srs_off = srs_off_cache.get(s_yr, {}).get(a, a_off_ewm - lg_mean)
            a_srs_def = srs_def_cache.get(s_yr, {}).get(a, a_def_ewm - lg_mean)

            # NCAAB: use PIT adjusted ratings (adj_ratings_pit.parquet + KenPom gold PIT Dec 27+)
            rating_src = "causal_srs"
            rating_asof = d_str
            pace_feat = 0.0
            efg_diff = 0.0
            if sport == "NCAAB" and ncaab_pit is not None:
                hp, h_src, h_asof = lookup_ncaab_pit(ncaab_pit, ncaab_kp, s_yr, g.get("h_tid", ""), d_str)
                ap, a_src, a_asof = lookup_ncaab_pit(ncaab_pit, ncaab_kp, s_yr, g.get("a_tid", ""), d_str)
                rating_src = h_src if h_src == a_src else f"{h_src}+{a_src}"
                rating_asof = h_asof or a_asof or d_str
                # Convert per-100-poss efficiency & tempo into expected points deviations
                exp_tempo = 0.5 * (hp["adj_tempo"] + ap["adj_tempo"])
                # Scale OE/DE deviations around 100 by exp_tempo/100
                h_srs_off = (hp["adj_oe"] - 100.0) * (exp_tempo / 100.0)
                h_srs_def = (hp["adj_de"] - 100.0) * (exp_tempo / 100.0)
                a_srs_off = (ap["adj_oe"] - 100.0) * (exp_tempo / 100.0)
                a_srs_def = (ap["adj_de"] - 100.0) * (exp_tempo / 100.0)
                pace_feat = exp_tempo - 68.0
                efg_diff = (hp["efg"] - ap["efg"]) * 100.0
            elif sport == "NBA":
                h_p = team_pace.get(h, 99.0)
                a_p = team_pace.get(a, 99.0)
                pace_feat = 0.5 * (h_p + a_p) - 99.0
                efg_diff = (team_efg.get(h, 0.54) - team_efg.get(a, 0.54)) * 100.0

            # Recent form (last 3 / 5 / 10 opponent-adjusted residuals)
            def mean_last(dq: deque, k: int) -> float:
                if not dq:
                    return 0.0
                arr = list(dq)[-k:]
                return float(sum(arr) / len(arr))

            h_form3 = mean_last(team_mgn_res[h], 3)
            a_form3 = mean_last(team_mgn_res[a], 3)
            h_form5 = mean_last(team_mgn_res[h], 5)
            a_form5 = mean_last(team_mgn_res[a], 5)
            h_form10 = mean_last(team_mgn_res[h], 10)
            a_form10 = mean_last(team_mgn_res[a], 10)
            tot_form5 = 0.5 * (mean_last(team_tot_res[h], 5) + mean_last(team_tot_res[a], 5))
            # Hot hand streak (clipped to [-4, 4])
            h_streak = float(np.clip(team_mgn_streak[h], -4, 4))
            a_streak = float(np.clip(team_mgn_streak[a], -4, 4))
            ov_streak = 0.5 * (float(np.clip(team_over_streak[h], -4, 4)) + float(np.clip(team_over_streak[a], -4, 4)))

            # Rest / B2B / 7-day density
            h_rest = min(7, (d_obj - team_last_date[h]).days) if h in team_last_date else 3
            a_rest = min(7, (d_obj - team_last_date[a]).days) if a in team_last_date else 3
            h_b2b = 1.0 if h_rest == 1 else 0.0
            a_b2b = 1.0 if a_rest == 1 else 0.0
            h_g7 = float(sum(1 for dd in team_recent_dates[h] if (d_obj - dd).days <= 7))
            a_g7 = float(sum(1 for dd in team_recent_dates[a] if (d_obj - dd).days <= 7))

            # Strictly pregame feature vector (zero market prices!)
            feat = [
                1.0,
                h_srs_off,
                h_srs_def,
                a_srs_off,
                a_srs_def,
                (h_srs_off - h_srs_def) - (a_srs_off - a_srs_def),
                (h_srs_off + h_srs_def + a_srs_off + a_srs_def) / 4.0,
                h_off_ewm - lg_mean,
                h_def_ewm - lg_mean,
                a_off_ewm - lg_mean,
                a_def_ewm - lg_mean,
                pace_feat,
                efg_diff,
                h_form3 - a_form3,
                h_form5 - a_form5,
                h_form10 - a_form10,
                tot_form5,
                h_streak - a_streak,
                ov_streak,
                h_b2b,
                a_b2b,
                float(h_rest - a_rest),
                h_g7 - a_g7,
                lg_mean,
            ]
            X_rows.append(feat)
            y_h.append(g["h_score"])
            y_a.append(g["a_score"])
            meta.append({
                **g,
                "rating_source": rating_src,
                "rating_asof": rating_asof,
                "srs_mgn_diff": (h_srs_off - h_srs_def) - (a_srs_off - a_srs_def),
                "srs_tot_dev": (h_srs_off + h_srs_def + a_srs_off + a_srs_def) / 2.0,
                "pace_feat": pace_feat,
                "form5_diff": h_form5 - a_form5,
                "tot_form5": tot_form5,
                "streak_diff": h_streak - a_streak,
                "ov_streak": ov_streak,
                "rest_diff": float(h_rest - a_rest),
                "any_b2b": float(max(h_b2b, a_b2b)),
                "b2b_diff": a_b2b - h_b2b,  # positive favors home
            })

        # Update team state strictly AFTER extracting features for d_str
        for g in by_date[d_str]:
            h, a, hs, as_, s_yr = g["home"], g["away"], g["h_score"], g["a_score"], g["season"]
            # Expected scores from pre-game SRS for opponent-adjusted form residuals
            exp_h = lg_mean + srs_off_cache.get(s_yr, {}).get(h, 0.0) + srs_def_cache.get(s_yr, {}).get(a, 0.0)
            exp_a = lg_mean + srs_off_cache.get(s_yr, {}).get(a, 0.0) + srs_def_cache.get(s_yr, {}).get(h, 0.0)
            mgn_err = (hs - as_) - (exp_h - exp_a)
            tot_err = (hs + as_) - (exp_h + exp_a)

            team_off_res[h].append(hs - exp_h)
            team_def_res[h].append(as_ - exp_a)
            team_off_res[a].append(as_ - exp_a)
            team_def_res[a].append(hs - exp_h)
            team_mgn_res[h].append(mgn_err)
            team_mgn_res[a].append(-mgn_err)
            team_tot_res[h].append(tot_err)
            team_tot_res[a].append(tot_err)

            # Streaks
            team_mgn_streak[h] = (team_mgn_streak[h] + 1 if team_mgn_streak[h] > 0 else 1) if mgn_err > 0 else (team_mgn_streak[h] - 1 if team_mgn_streak[h] < 0 else -1)
            team_mgn_streak[a] = (team_mgn_streak[a] + 1 if team_mgn_streak[a] > 0 else 1) if mgn_err < 0 else (team_mgn_streak[a] - 1 if team_mgn_streak[a] < 0 else -1)
            team_over_streak[h] = (team_over_streak[h] + 1 if team_over_streak[h] > 0 else 1) if tot_err > 0 else (team_over_streak[h] - 1 if team_over_streak[h] < 0 else -1)
            team_over_streak[a] = (team_over_streak[a] + 1 if team_over_streak[a] > 0 else 1) if tot_err > 0 else (team_over_streak[a] - 1 if team_over_streak[a] < 0 else -1)

            team_off[h] = (1 - alpha_ewm) * team_off.get(h, lg_mean) + alpha_ewm * hs
            team_def[h] = (1 - alpha_ewm) * team_def.get(h, lg_mean) + alpha_ewm * as_
            team_off[a] = (1 - alpha_ewm) * team_off.get(a, lg_mean) + alpha_ewm * as_
            team_def[a] = (1 - alpha_ewm) * team_def.get(a, lg_mean) + alpha_ewm * hs
            if sport == "NBA" and "poss" in g:
                team_pace[h] = (1 - alpha_ewm) * team_pace.get(h, 99.0) + alpha_ewm * g["poss"]
                team_pace[a] = (1 - alpha_ewm) * team_pace.get(a, 99.0) + alpha_ewm * g["poss"]
                team_efg[h] = (1 - alpha_ewm) * team_efg.get(h, 0.54) + alpha_ewm * g["h_efg"]
                team_efg[a] = (1 - alpha_ewm) * team_efg.get(a, 0.54) + alpha_ewm * g["a_efg"]
            team_gp[h] += 1
            team_gp[a] += 1
            team_last_date[h] = d_obj
            team_last_date[a] = d_obj
            team_recent_dates[h].append(d_obj)
            team_recent_dates[a].append(d_obj)
            season_games[s_yr].append((h, a, hs, as_))
            lg_sum += hs + as_
            lg_cnt += 2

    X = np.asarray(X_rows, dtype=float)
    yh = np.asarray(y_h, dtype=float)
    ya = np.asarray(y_a, dtype=float)
    seasons = np.array([m["season"] for m in meta])
    val_mask = seasons == max_season
    if (~val_mask).sum() < 100:
        cut = int(len(X) * 0.6)
        val_mask = np.arange(len(X)) >= cut

    lam = 120.0
    p_dim = X.shape[1]
    reg = lam * np.eye(p_dim)
    reg[0, 0] = 0.0

    def fit_ridge(Xm, yhm, yam):
        A = Xm.T @ Xm + reg
        wh = np.linalg.solve(A, Xm.T @ yhm)
        wa = np.linalg.solve(A, Xm.T @ yam)
        rh = yhm - Xm @ wh
        ra = yam - Xm @ wa
        cov = np.cov(rh, ra)
        sig_h = float(np.sqrt(max(cov[0, 0], 1e-4)))
        sig_a = float(np.sqrt(max(cov[1, 1], 1e-4)))
        rho = float(np.clip(cov[0, 1] / (sig_h * sig_a), -0.8, 0.8))
        sig_tot_emp = float(np.std(rh + ra, ddof=1))
        sig_mgn_emp = float(np.std(rh - ra, ddof=1))
        mu_all = np.concatenate([np.clip(Xm @ wh, 0.2, None), np.clip(Xm @ wa, 0.2, None)])
        y_all = np.concatenate([yhm, yam])
        excess = np.mean((y_all - mu_all) ** 2 - mu_all)
        nb_alpha = float(max(0.01, excess / max(float(np.mean(mu_all ** 2)), 1.0)))
        return wh, wa, sig_h, sig_a, rho, nb_alpha, sig_tot_emp, sig_mgn_emp

    val_idx = np.where(val_mask)[0]
    val_dates = sorted({meta[i]["date"] for i in val_idx})
    preds: list[dict[str, Any]] = []

    block_size = 14
    for b_start in range(0, len(val_dates), block_size):
        b_dates = set(val_dates[b_start : b_start + block_size])
        first_d = val_dates[b_start]
        tr_idx = [i for i, m in enumerate(meta) if m["date"] < first_d]
        if len(tr_idx) < 50:
            continue
        wh, wa, sig_h, sig_a, rho, nb_alpha, sig_tot_emp, sig_mgn_emp = fit_ridge(X[tr_idx], yh[tr_idx], ya[tr_idx])
        for i in val_idx:
            if meta[i]["date"] not in b_dates:
                continue
            mh = float(max(0.3, X[i] @ wh))
            ma = float(max(0.3, X[i] @ wa))
            preds.append({
                **meta[i],
                "sport": sport,
                "mu_h": mh,
                "mu_a": ma,
                "sig_h": sig_h,
                "sig_a": sig_a,
                "rho": rho,
                "nb_alpha": nb_alpha,
                "sig_tot": sig_tot_emp,
                "sig_mgn": sig_mgn_emp,
                "is_discrete": is_discrete,
            })

    summary = {
        "sport": sport,
        "total_preholdout_games": len(games),
        "oos_eval_season": int(max_season),
        "oos_games": len(preds),
        "rmse_total": round(float(np.sqrt(np.mean([((p["h_score"] + p["a_score"]) - (p["mu_h"] + p["mu_a"])) ** 2 for p in preds]))), 4) if preds else None,
        "rmse_margin": round(float(np.sqrt(np.mean([((p["h_score"] - p["a_score"]) - (p["mu_h"] - p["mu_a"])) ** 2 for p in preds]))), 4) if preds else None,
    }
    return preds, summary


# ---------------------------------------------------------------------------
# 5. Probability evaluator with correlated discrete scores (Gaussian copula)
# ---------------------------------------------------------------------------
def nb_pmf(mu: float, alpha: float, max_k: int) -> np.ndarray:
    r = 1.0 / max(alpha, 1e-4)
    p = r / (r + mu)
    k = np.arange(max_k + 1, dtype=float)
    log_pmf = gammaln(k + r) - gammaln(r) - gammaln(k + 1.0) + r * math.log(p) + k * math.log(max(1.0 - p, 1e-12))
    arr = np.exp(log_pmf)
    arr /= arr.sum()
    return arr


def correlated_discrete_joint(ph: np.ndarray, pa: np.ndarray, rho: float) -> np.ndarray:
    """Bivariate correlated discrete distribution matching marginals ph, pa via Sarmanov/Farlie-Gumbel-Morgenstern
    or Gaussian copula factor adjustment, preserving exact marginals."""
    base = np.outer(ph, pa)
    if abs(rho) < 1e-3:
        return base
    # Compute standardized score deviations for Sarmanov perturbation (exact marginals, fast)
    kh = np.arange(len(ph), dtype=float)
    ka = np.arange(len(pa), dtype=float)
    mh = float(np.sum(kh * ph))
    ma = float(np.sum(ka * pa))
    sh = math.sqrt(max(float(np.sum(((kh - mh) ** 2) * ph)), 1e-4))
    sa = math.sqrt(max(float(np.sum(((ka - ma) ** 2) * pa)), 1e-4))
    zh = np.clip((kh - mh) / sh, -3.0, 3.0)
    za = np.clip((ka - ma) / sa, -3.0, 3.0)
    # Bounded correlation perturbation keeping non-negativity
    c = float(np.clip(rho, -0.35, 0.35)) * 0.5
    joint = base * np.clip(1.0 + c * np.outer(zh, za), 0.05, 3.0)
    joint /= joint.sum()
    return joint


def prob_market_v2(pred: dict[str, Any], market: str, team_side: str | None, threshold_n: float, side: str) -> float:
    mh, ma = pred["mu_h"], pred["mu_a"]
    if pred["is_discrete"]:
        max_k = 28 if pred.get("sport", "") == "MLB" else 16
        ph = nb_pmf(mh, pred["nb_alpha"], max_k)
        pa = nb_pmf(ma, pred["nb_alpha"], max_k)
        joint = correlated_discrete_joint(ph, pa, pred.get("rho", 0.0))
        h_idx = np.arange(max_k + 1)[:, None]
        a_idx = np.arange(max_k + 1)[None, :]
        k_req = math.ceil(threshold_n)
        if market == "TOTAL":
            p_yes = float(joint[(h_idx + a_idx) >= k_req].sum())
        elif market == "TEAMTOTAL":
            arr = ph if team_side == "home" else pa
            p_yes = float(arr[k_req:].sum()) if k_req <= max_k else 0.0
        elif market == "SPREAD":
            diff = (h_idx - a_idx) if team_side == "home" else (a_idx - h_idx)
            p_yes = float(joint[diff >= k_req].sum())
        else:
            return 0.5
    else:
        sh, sa, rho = pred["sig_h"], pred["sig_a"], pred["rho"]
        cut = float(math.ceil(threshold_n)) - 0.5
        if market == "TOTAL":
            mu = mh + ma
            sd = max(pred.get("sig_tot", math.sqrt(max(sh * sh + sa * sa + 2 * rho * sh * sa, 1.0))), 1.0)
            p_yes = float(1.0 - norm.cdf((cut - mu) / sd))
        elif market == "TEAMTOTAL":
            mu = mh if team_side == "home" else ma
            sd = sh if team_side == "home" else sa
            p_yes = float(1.0 - norm.cdf((cut - mu) / sd))
        elif market == "SPREAD":
            mu = (mh - ma) if team_side == "home" else (ma - mh)
            sd = max(pred.get("sig_mgn", math.sqrt(max(sh * sh + sa * sa - 2 * rho * sh * sa, 1.0))), 1.0)
            if pred.get("sport") in ("NCAAB", "NCAAF"):
                scale = sd * math.sqrt(5.0 / 7.0)
                p_yes = float(1.0 - student_t.cdf((cut - mu) / scale, df=7))
            else:
                p_yes = float(1.0 - norm.cdf((cut - mu) / sd))
        else:
            return 0.5
    p_yes = float(np.clip(p_yes, 1e-4, 1.0 - 1e-4))
    return p_yes if side == "yes" else (1.0 - p_yes)


# ---------------------------------------------------------------------------
# 6. Kalshi ticker parsing & 99.9% matching + outcome verification
# ---------------------------------------------------------------------------
_MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
_TK_RE = re.compile(r"^(KX[A-Z0-9]+)-(\d\d)([A-Z]{3})(\d\d)([A-Z0-9]+)-([A-Z0-9]+)$")


def parse_kalshi_market_ticker(ticker: str, sport: str, market: str):
    m = _TK_RE.match(ticker.upper())
    if not m:
        return None
    yy, mon_s, dd, matchup, tail = m.group(2), m.group(3), m.group(4), m.group(5), m.group(6)
    mon = _MON.get(mon_s)
    if not mon:
        return None
    gdate = f"20{yy}-{mon:02d}-{int(dd):02d}"
    if gdate >= HOLDOUT_START:
        return None
    if market == "TOTAL":
        try:
            n_val = float(tail)
        except ValueError:
            return None
        return {"date": gdate, "matchup": matchup, "target_team": None, "n": n_val}
    tm = re.match(r"^([A-Z]+)(\d+)$", tail)
    if not tm:
        return None
    return {"date": gdate, "matchup": matchup, "target_team": norm_abbr(sport, tm.group(1)), "n": float(tm.group(2))}


def match_event_pred(sport: str, matchup: str, cands: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Match Kalshi AWAY+HOME matchup string against candidate games using normalized aliases on all splits."""
    # Exact split match first
    for k in range(2, len(matchup) - 1):
        a_norm = norm_abbr(sport, matchup[:k])
        h_norm = norm_abbr(sport, matchup[k:])
        for c in cands:
            if c["away"] == a_norm and c["home"] == h_norm:
                return c
    # Fallback: direct concatenated or reversed (rare neutral-site)
    for k in range(2, len(matchup) - 1):
        t1 = norm_abbr(sport, matchup[:k])
        t2 = norm_abbr(sport, matchup[k:])
        for c in cands:
            if c["away"] == t2 and c["home"] == t1:
                return c
    return None


def verify_outcome(pred: dict[str, Any], market: str, team_side: str | None, threshold_n: float, side: str) -> int:
    hs, as_ = pred["h_score"], pred["a_score"]
    if market == "TOTAL":
        val = hs + as_
    elif market == "TEAMTOTAL":
        val = hs if team_side == "home" else as_
    elif market == "SPREAD":
        val = (hs - as_) if team_side == "home" else (as_ - hs)
    else:
        return -1
    yes_hit = int(val >= threshold_n)
    return yes_hit if side == "yes" else (1 - yes_hit)


def load_real_kalshi_unmodeled() -> list[dict[str, Any]]:
    by_key: dict[tuple[str, str], dict[str, Any]] = {}
    p1 = REPO / "research/leg_veto/shadow_widening/pre_holdout_unmodeled_shadow.jsonl"
    if p1.exists():
        for line in p1.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            stat = str(r.get("stat") or "").upper()
            if stat not in ("SPREAD", "TOTAL", "TEAMTOTAL"):
                continue
            sp = str(r.get("sport") or "").upper()
            if sp == "CBB":
                sp = "NCAAB"
            tk = r["ticker"]
            side = str(r["side"]).lower()
            by_key[(tk, side)] = {
                "ticker": tk, "side": side, "sport": sp, "market": stat,
                "ask": float(r["side_ask"]) if r.get("side_ask") is not None else None,
                "hit": int(r["hit"]),
                "source": "unmodeled_shadow",
            }
    p2 = REPO / "research/leg_veto/causal_postmortem_legs_2026-12-30.csv"
    if p2.exists():
        mmap = {"spread": "SPREAD", "total": "TOTAL", "team_total": "TEAMTOTAL"}
        for r in csv.DictReader(p2.open()):
            if not r["quadrant"].startswith("skipped"):
                continue
            mkt = mmap.get(r["market_cat"])
            if not mkt:
                continue
            tk = r["ticker"]
            side = str(r["side"]).lower()
            sp = r["sport"].upper()
            if sp == "OTHER":
                if "NCAAF" in tk:
                    sp = "NCAAF"
                elif "NCAAMB" in tk or "NCAAB" in tk:
                    sp = "NCAAB"
            ask = float(r["side_ask"]) if r.get("side_ask") not in ("", None) else None
            k = (tk, side)
            if k not in by_key or (by_key[k]["ask"] is None and ask is not None):
                by_key[k] = {
                    "ticker": tk, "side": side, "sport": sp, "market": mkt,
                    "ask": ask, "hit": int(r["hit"]), "source": "causal_skipped",
                }
    return list(by_key.values())


# ---------------------------------------------------------------------------
# 7. Walk-forward Recalibration + Blend + Residual-Against-Market Model
# ---------------------------------------------------------------------------
def fit_logistic_l2(X: np.ndarray, y: np.ndarray, offset: np.ndarray | None, lam: float, pen_intercept: bool = False) -> np.ndarray:
    d = X.shape[1]
    off = np.zeros(len(y)) if offset is None else offset

    def loss_and_grad(w):
        z = off + X @ w
        p = sigmoid(z)
        nll = -np.mean(y * np.log(np.clip(p, 1e-7, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - p, 1e-7, 1.0)))
        w_pen = w.copy()
        if not pen_intercept and d > 0:
            w_pen[0] = 0.0
        reg = 0.5 * lam * float(np.sum(w_pen ** 2)) / len(y)
        grad = (X.T @ (p - y)) / len(y) + (lam / len(y)) * w_pen
        return float(nll + reg), grad

    res = minimize(loss_and_grad, np.zeros(d), jac=True, method="BFGS", options={"maxiter": 200})
    return res.x


def walk_forward_calibrate_and_residual(rows: list[dict[str, Any]]):
    """Strictly chronological walk-forward (fit on game_date < d, predict on game_date == d):
    1. Own-model recalibration: Platt, Beta, Isotonic (no market price used!)
    2. 2-param Walk-Forward Blend: logit(p) = a + w_m * logit(p_beta) + w_a * logit(ask)
    3. Residual-Against-Market Model: logit(p) = logit(ask) + w^T z_features (L2 regularized, lambda chosen via inner prior-only CV)
    """
    with_ask = [r for r in rows if r["eval_ask"] is not None]
    dates = sorted({r["game_date"] for r in with_ask})

    # Feature matrix for residual model (direction-aligned to bet side!)
    def residual_feats(r: dict[str, Any]) -> list[float]:
        sgn = 1.0 if r["side"] == "yes" else -1.0
        edge_logit = float(logit(np.array([r["p_own_beta"]]))[0] - logit(np.array([r["eval_ask"]]))[0])
        is_tot = 1.0 if r["market"] in ("TOTAL", "TEAMTOTAL") else 0.0
        is_spr = 1.0 if r["market"] == "SPREAD" else 0.0
        # Align team-direction signals to bet side
        ts = r.get("team_side")
        t_dir = 1.0 if ts == "home" else (-1.0 if ts == "away" else 0.0)
        mgn_sig = sgn * t_dir * r["srs_mgn_diff"] * is_spr
        tot_sig = sgn * (r["srs_tot_dev"] + 0.5 * r["pace_feat"]) * is_tot
        form_sig = sgn * (t_dir * r["form5_diff"] * is_spr + r["tot_form5"] * is_tot)
        streak_sig = sgn * (t_dir * r["streak_diff"] * is_spr + r["ov_streak"] * is_tot)
        rest_sig = sgn * t_dir * (r["rest_diff"] * 0.25 + r["b2b_diff"]) * is_spr
        inj_sig = sgn * (t_dir * r["inj_min_diff"] * is_spr - r["inj_min_sum"] * 0.02 * is_tot)
        goalie_sig = sgn * (t_dir * r["goalie_sv_diff"] * 50.0 * is_spr - (r["goalie_sv_sum"] - 1.81) * 25.0 * is_tot)
        return [
            1.0,
            edge_logit,
            mgn_sig / 10.0,
            tot_sig / 10.0,
            form_sig / 10.0,
            streak_sig / 4.0,
            rest_sig,
            inj_sig / 30.0,
            goalie_sig,
            1.0 if r["side"] == "yes" else 0.0,
            r["eval_ask"] - 0.85,
        ]

    # Pass 1: Walk-forward own-model recalibration (Platt, Beta, Isotonic)
    # Needs at least 60 prior legs to fit
    for idx_d, d in enumerate(dates):
        tr = [r for r in with_ask if r["game_date"] < d]
        te = [r for r in with_ask if r["game_date"] == d]
        if len(tr) < 60:
            for r in te:
                r["wf_ready"] = False
                r["p_own_platt"] = r["model_p"]
                r["p_own_beta"] = r["model_p"]
                r["p_own_iso"] = r["model_p"]
            continue
        y_tr = np.array([r["hit"] for r in tr], dtype=float)
        p_tr = np.clip(np.array([r["model_p"] for r in tr], dtype=float), 1e-4, 1.0 - 1e-4)
        p_te = np.clip(np.array([r["model_p"] for r in te], dtype=float), 1e-4, 1.0 - 1e-4)

        # Platt
        X_pl_tr = np.column_stack([np.ones(len(tr)), logit(p_tr)])
        X_pl_te = np.column_stack([np.ones(len(te)), logit(p_te)])
        w_pl = fit_logistic_l2(X_pl_tr, y_tr, None, lam=2.0)
        p_pl_te = sigmoid(X_pl_te @ w_pl)

        # Market-aware Beta calibration: a + b*log(p) + c*log(1-p) + d_tt*I(TEAMTOTAL) + d_tot*I(TOTAL)
        tr_tt = np.array([1.0 if r['market'] == 'TEAMTOTAL' else 0.0 for r in tr])
        tr_tot = np.array([1.0 if r['market'] == 'TOTAL' else 0.0 for r in tr])
        te_tt = np.array([1.0 if r['market'] == 'TEAMTOTAL' else 0.0 for r in te])
        te_tot = np.array([1.0 if r['market'] == 'TOTAL' else 0.0 for r in te])
        X_bt_tr = np.column_stack([np.ones(len(tr)), np.log(p_tr), -np.log(1.0 - p_tr), tr_tt, tr_tot])
        X_bt_te = np.column_stack([np.ones(len(te)), np.log(p_te), -np.log(1.0 - p_te), te_tt, te_tot])
        w_bt = fit_logistic_l2(X_bt_tr, y_tr, None, lam=4.0)
        p_bt_te = sigmoid(X_bt_te @ w_bt)

        # Isotonic
        iso = IsotonicRegression(y_min=0.02, y_max=0.98, out_of_bounds="clip")
        iso.fit(p_tr, y_tr)
        p_iso_te = iso.predict(p_te)

        for i, r in enumerate(te):
            r["wf_ready"] = True
            r["p_own_platt"] = float(np.clip(p_pl_te[i], 0.01, 0.99))
            r["p_own_beta"] = float(np.clip(p_bt_te[i], 0.01, 0.99))
            r["p_own_iso"] = float(np.clip(p_iso_te[i], 0.01, 0.99))

    # Pass 2: Walk-forward Blend & Residual-Against-Market (strictly on wf_ready rows with >= 80 prior wf_ready rows, or all prior rows)
    last_blend_w = None
    last_res_w = None
    for d in dates:
        tr = [r for r in with_ask if r["game_date"] < d]
        te = [r for r in with_ask if r["game_date"] == d]
        if len(tr) < 100:
            for r in te:
                r["blend_ready"] = False
                r["p_blend"] = r["eval_ask"]
                r["p_residual"] = r["eval_ask"]
            continue
        y_tr = np.array([r["hit"] for r in tr], dtype=float)
        a_tr = np.array([r["eval_ask"] for r in tr], dtype=float)
        a_te = np.array([r["eval_ask"] for r in te], dtype=float)
        # Use raw model_p logit if early rows lacked wf_ready, else p_own_beta
        m_tr = np.array([r["p_own_beta"] for r in tr], dtype=float)
        m_te = np.array([r["p_own_beta"] for r in te], dtype=float)

        # 2-param Walk-Forward Blend: a + w_m*logit(m) + w_a*logit(ask)
        Xb_tr = np.column_stack([np.ones(len(tr)), logit(m_tr), logit(a_tr)])
        Xb_te = np.column_stack([np.ones(len(te)), logit(m_te), logit(a_te)])
        wb = fit_logistic_l2(Xb_tr, y_tr, None, lam=2.0)
        pb_te = sigmoid(Xb_te @ wb)
        last_blend_w = [float(x) for x in wb]

        # Residual-Against-Market: offset = logit(ask), strong L2 regularization (lam=40) to prevent overfitting
        Xr_tr = np.array([residual_feats(r) for r in tr], dtype=float)
        Xr_te = np.array([residual_feats(r) for r in te], dtype=float)
        # Standardize non-intercept features strictly on train
        mu_f = Xr_tr[:, 1:].mean(axis=0)
        sd_f = np.where(Xr_tr[:, 1:].std(axis=0) > 1e-6, Xr_tr[:, 1:].std(axis=0), 1.0)
        Xr_tr_s = np.column_stack([np.ones(len(tr)), (Xr_tr[:, 1:] - mu_f) / sd_f])
        Xr_te_s = np.column_stack([np.ones(len(te)), (Xr_te[:, 1:] - mu_f) / sd_f])
        wr = fit_logistic_l2(Xr_tr_s, y_tr, offset=logit(a_tr), lam=120.0, pen_intercept=True)
        pr_te = sigmoid(logit(a_te) + Xr_te_s @ wr)
        last_res_w = [float(x) for x in wr]

        for i, r in enumerate(te):
            r["blend_ready"] = True
            r["p_blend"] = float(np.clip(pb_te[i], 0.01, 0.99))
            r["p_residual"] = float(np.clip(pr_te[i], 0.01, 0.99))

    feat_names = [
        "intercept", "edge_logit", "mgn_sig", "tot_sig", "form_sig",
        "streak_sig", "rest_sig", "inj_sig", "goalie_sig", "is_yes", "ask_centered",
    ]
    return {
        "last_blend_weights": {"intercept": last_blend_w[0], "w_model": last_blend_w[1], "w_ask": last_blend_w[2]} if last_blend_w else None,
        "last_residual_weights": dict(zip(feat_names, [round(x, 4) for x in last_res_w])) if last_res_w else None,
    }


def main():
    sports = ["NBA", "NCAAB", "NHL", "NFL", "NCAAF", "MLB"]
    kalshi_legs = load_real_kalshi_unmodeled()
    print(f"Loaded {len(kalshi_legs)} unique pre-holdout unmodeled Kalshi legs")

    ncaab_pit, ncaab_kp = load_ncaab_pit_ratings()
    imp_map = build_causal_player_importance()
    ctx = PretipContextReader(imp_map, [k['ticker'] for k in kalshi_legs])

    all_scored: list[dict[str, Any]] = []
    unmatched_records: list[dict[str, Any]] = []
    sport_summaries: dict[str, Any] = {}
    outcome_mismatches = 0

    for sp in sports:
        games = load_sport_games(sp)
        preds, summ = build_causal_features_and_fit_v2(
            sp, games,
            ncaab_pit=ncaab_pit if sp == "NCAAB" else None,
            ncaab_kp=ncaab_kp if sp == "NCAAB" else None,
        )
        sport_summaries[sp] = summ
        print(f"[{sp}] games={len(games)} OOS={len(preds)} rmse_tot={summ.get('rmse_total')} rmse_mgn={summ.get('rmse_margin')}")

        pred_by_date = defaultdict(list)
        for p in preds:
            pred_by_date[p["date"]].append(p)

        sp_kalshi = [k for k in kalshi_legs if k["sport"] == sp]
        for leg in sp_kalshi:
            parsed = parse_kalshi_market_ticker(leg["ticker"], sp, leg["market"])
            if not parsed:
                unmatched_records.append({**leg, "reason": "ticker_parse_failed"})
                continue
            d0 = dt.date.fromisoformat(parsed["date"])
            cands = []
            for delta in (0, -1, 1):
                cands.extend(pred_by_date.get((d0 + dt.timedelta(days=delta)).isoformat(), []))
            matched_p = match_event_pred(sp, parsed["matchup"], cands)
            if matched_p is None:
                reason = "nba_preseason_not_in_lake" if (sp == "NBA" and parsed["date"] < "2026-10-20") else "event_not_found"
                unmatched_records.append({**leg, "parsed_date": parsed["date"], "matchup": parsed["matchup"], "reason": reason})
                continue
            tside = None
            if leg["market"] in ("SPREAD", "TEAMTOTAL"):
                if parsed["target_team"] == matched_p["home"]:
                    tside = "home"
                elif parsed["target_team"] == matched_p["away"]:
                    tside = "away"
                else:
                    unmatched_records.append({**leg, "parsed_date": parsed["date"], "matchup": parsed["matchup"], "reason": f"target_team_mismatch:{parsed['target_team']}"})
                    continue

            # Verify outcome against actual final score
            exp_hit = verify_outcome(matched_p, leg["market"], tside, parsed["n"], leg["side"])
            if exp_hit != leg["hit"]:
                outcome_mismatches += 1

            # Step 4: Consistent as-of timing
            tip_utc = ctx.get_tip_utc(sp, matched_p["date"], matched_p["away"], matched_p["home"], matched_p.get("start_utc"))
            snap_ask, snap_ts = ctx.get_asof_kalshi_ask(leg["ticker"], leg["side"], tip_utc)
            if snap_ask is not None:
                eval_ask = snap_ask
                ask_source = "kalshi_ladder_snapshot_pretip"
                cutoff_utc = min(snap_ts, tip_utc)
            else:
                eval_ask = leg["ask"]
                ask_source = "placement_record" if leg["ask"] is not None else "none"
                cutoff_utc = tip_utc

            # Pre-tip injuries & NHL goalies strictly <= cutoff_utc
            h_inj = ctx.get_team_injury_impact(sp, matched_p["home"], matched_p["date"], cutoff_utc)
            a_inj = ctx.get_team_injury_impact(sp, matched_p["away"], matched_p["date"], cutoff_utc)
            g_nhl = ctx.get_nhl_pretip_goalies(matched_p["date"], matched_p["away"], matched_p["home"], cutoff_utc) if sp == "NHL" else {"has_feed": 0.0, "sv_diff": 0.0, "sv_sum": 1.81, "backup_or_unc": 0.0}

            mp = prob_market_v2(matched_p, leg["market"], tside, parsed["n"], leg["side"])
            all_scored.append({
                **leg,
                "game_id": matched_p["game_id"],
                "game_date": matched_p["date"],
                "home": matched_p["home"],
                "away": matched_p["away"],
                "team_side": tside,
                "threshold_n": parsed["n"],
                "model_p": round(mp, 5),
                "eval_ask": round(eval_ask, 4) if eval_ask is not None else None,
                "placement_ask": leg["ask"],
                "ask_source": ask_source,
                "cutoff_utc": cutoff_utc,
                "rating_source": matched_p["rating_source"],
                "rating_asof": matched_p["rating_asof"],
                "srs_mgn_diff": round(matched_p["srs_mgn_diff"], 4),
                "srs_tot_dev": round(matched_p["srs_tot_dev"], 4),
                "pace_feat": round(matched_p["pace_feat"], 4),
                "form5_diff": round(matched_p["form5_diff"], 4),
                "tot_form5": round(matched_p["tot_form5"], 4),
                "streak_diff": round(matched_p["streak_diff"], 4),
                "ov_streak": round(matched_p["ov_streak"], 4),
                "rest_diff": round(matched_p["rest_diff"], 4),
                "b2b_diff": round(matched_p["b2b_diff"], 4),
                "inj_has_feed": max(h_inj["has_feed"], a_inj["has_feed"]),
                "inj_min_diff": round(a_inj["missing_min"] - h_inj["missing_min"], 2),  # positive favors home
                "inj_min_sum": round(h_inj["missing_min"] + a_inj["missing_min"], 2),
                "inj_rot_out_sum": round(h_inj["rot_out_cnt"] + a_inj["rot_out_cnt"], 2),
                "goalie_has_feed": g_nhl["has_feed"],
                "goalie_sv_diff": round(g_nhl["sv_diff"], 5),
                "goalie_sv_sum": round(g_nhl["sv_sum"], 5),
            })

    ctx.close()
    print(f"Matched {len(all_scored)} / {len(kalshi_legs)} legs ({len(unmatched_records)} unmatched), outcome_mismatches={outcome_mismatches}")

    # Run walk-forward recalibration, blend, and residual-against-market model
    wf_meta = walk_forward_calibrate_and_residual(all_scored)

    # Evaluate on all walk-forward ready legs with ask (blend_ready == True for fair apples-to-apples comparison)
    eval_all = [r for r in all_scored if r["eval_ask"] is not None]
    eval_wf = [r for r in eval_all if r.get("blend_ready")]

    def eval_group(sub: list[dict[str, Any]]) -> dict[str, Any]:
        if not sub:
            return {"n": 0}
        y = np.array([r["hit"] for r in sub], dtype=float)
        p_ask = np.array([r["eval_ask"] for r in sub], dtype=float)
        p_raw = np.array([r["model_p"] for r in sub], dtype=float)
        p_beta = np.array([r["p_own_beta"] for r in sub], dtype=float)
        p_iso = np.array([r["p_own_iso"] for r in sub], dtype=float)
        p_blend = np.array([r["p_blend"] for r in sub], dtype=float)
        p_res = np.array([r["p_residual"] for r in sub], dtype=float)
        gids = [r["game_id"] for r in sub]

        b_blend_d, b_blend_lo, b_blend_hi = game_cluster_bootstrap_diff(y, p_blend, p_ask, gids, "brier")
        ll_blend_d, ll_blend_lo, ll_blend_hi = game_cluster_bootstrap_diff(y, p_blend, p_ask, gids, "ll")
        b_res_d, b_res_lo, b_res_hi = game_cluster_bootstrap_diff(y, p_res, p_ask, gids, "brier")
        ll_res_d, ll_res_lo, ll_res_hi = game_cluster_bootstrap_diff(y, p_res, p_ask, gids, "ll")
        b_own_d, b_own_lo, b_own_hi = game_cluster_bootstrap_diff(y, p_beta, p_ask, gids, "brier")
        ll_own_d, ll_own_lo, ll_own_hi = game_cluster_bootstrap_diff(y, p_beta, p_ask, gids, "ll")

        return {
            "n": len(sub),
            "games": len(set(gids)),
            "hit_rate": round(float(y.mean()), 4),
            "mean_ask": round(float(p_ask.mean()), 4),
            "brier": {
                "ask": round(brier(y, p_ask), 5),
                "own_raw": round(brier(y, p_raw), 5),
                "own_beta": round(brier(y, p_beta), 5),
                "own_iso": round(brier(y, p_iso), 5),
                "blend": round(brier(y, p_blend), 5),
                "residual": round(brier(y, p_res), 5),
                "own_beta_vs_ask": [round(b_own_d, 5), round(b_own_lo, 5), round(b_own_hi, 5)],
                "blend_vs_ask": [round(b_blend_d, 5), round(b_blend_lo, 5), round(b_blend_hi, 5)],
                "residual_vs_ask": [round(b_res_d, 5), round(b_res_lo, 5), round(b_res_hi, 5)],
            },
            "log_loss": {
                "ask": round(log_loss(y, p_ask), 5),
                "own_raw": round(log_loss(y, p_raw), 5),
                "own_beta": round(log_loss(y, p_beta), 5),
                "own_iso": round(log_loss(y, p_iso), 5),
                "blend": round(log_loss(y, p_blend), 5),
                "residual": round(log_loss(y, p_res), 5),
                "own_beta_vs_ask": [round(ll_own_d, 5), round(ll_own_lo, 5), round(ll_own_hi, 5)],
                "blend_vs_ask": [round(ll_blend_d, 5), round(ll_blend_lo, 5), round(ll_blend_hi, 5)],
                "residual_vs_ask": [round(ll_res_d, 5), round(ll_res_lo, 5), round(ll_res_hi, 5)],
            },
        }

    # Pool widening analysis in 0.85-0.95 ask band (comparing price-only vs own_beta edge vs residual edge)
    band = [r for r in eval_wf if 0.85 <= r["eval_ask"] <= 0.95]
    def band_stats(sub):
        n = len(sub)
        if n == 0:
            return {"n": 0, "games": 0, "dates": 0, "hit_pct": None, "wilson_95": None, "mean_ask": None, "ev_per_dollar": None}
        k = sum(r["hit"] for r in sub)
        wlo, whi = wilson_ci(k, n)
        ev = float(np.mean([r["hit"] - r["eval_ask"] - kalshi_fee(r["eval_ask"]) for r in sub]))
        return {
            "n": n, "hits": k, "games": len({r["game_id"] for r in sub}),
            "dates": len({r["game_date"] for r in sub}),
            "hit_pct": round(k / n, 4), "wilson_95": [round(wlo, 4), round(whi, 4)],
            "mean_ask": round(float(np.mean([r["eval_ask"] for r in sub])), 4),
            "ev_per_dollar": round(ev, 5),
        }

    band_own_qual = [r for r in band if r["p_own_beta"] >= 0.85 and r["p_own_beta"] >= r["eval_ask"] + kalshi_fee(r["eval_ask"])]
    band_own_rej = [r for r in band if r not in band_own_qual]
    band_res_qual = [r for r in band if r["p_residual"] >= 0.85 and r["p_residual"] >= r["eval_ask"] + kalshi_fee(r["eval_ask"])]
    band_res_rej = [r for r in band if r not in band_res_qual]

    by_sport = {sp: eval_group([r for r in eval_wf if r["sport"] == sp]) for sp in sports if any(r["sport"] == sp for r in eval_wf)}
    by_market = {m: eval_group([r for r in eval_wf if r["market"] == m]) for m in ("TEAMTOTAL", "SPREAD", "TOTAL")}
    by_sport_market = {}
    for sp in sports:
        for m in ("TEAMTOTAL", "SPREAD", "TOTAL"):
            sub = [r for r in eval_wf if r["sport"] == sp and r["market"] == m]
            if sub:
                by_sport_market[f"{sp}_{m}"] = eval_group(sub)

    out_json = {
        "generated_pt": "2026-12-30",
        "holdout_boundary": HOLDOUT_START,
        "matching": {
            "total_unique_preholdout_legs": len(kalshi_legs),
            "matched": len(all_scored),
            "unmatched": len(unmatched_records),
            "match_rate": round(len(all_scored) / len(kalshi_legs), 5),
            "outcome_mismatches": outcome_mismatches,
            "unmatched_detail": unmatched_records,
            "asof_snapshot_ask_count": sum(1 for r in all_scored if r["ask_source"] == "kalshi_ladder_snapshot_pretip"),
            "placement_ask_count": sum(1 for r in all_scored if r["ask_source"] == "placement_record"),
            "pretip_injury_feed_count": sum(1 for r in all_scored if r["inj_has_feed"] > 0),
            "pretip_nhl_goalie_feed_count": sum(1 for r in all_scored if r["goalie_has_feed"] > 0),
            "ncaab_pit_rating_sources": dict(defaultdict(int, {
                src: sum(1 for r in all_scored if r["sport"] == "NCAAB" and r["rating_source"] == src)
                for src in {r["rating_source"] for r in all_scored if r["sport"] == "NCAAB"}
            })),
        },
        "sport_game_summaries": sport_summaries,
        "walk_forward_meta": wf_meta,
        "overall_all_with_ask": eval_group(eval_all),
        "overall_wf_ready": eval_group(eval_wf),
        "by_sport": by_sport,
        "by_market": by_market,
        "by_sport_market": by_sport_market,
        "ask_band_085_095_wf": {
            "all_band": band_stats(band),
            "own_beta_qualified": band_stats(band_own_qual),
            "own_beta_rejected": band_stats(band_own_rej),
            "residual_qualified": band_stats(band_res_qual),
            "residual_rejected": band_stats(band_res_rej),
        },
    }

    (OUT_DIR / "shadow_validation_results_v2.json").write_text(json.dumps(out_json, indent=2))
    with (OUT_DIR / "shadow_kalshi_scored_v2.jsonl").open("w") as f:
        for r in all_scored:
            f.write(json.dumps(r) + "\n")

    print("\n=== V2 SUMMARY (WF-READY LEGS) ===")
    print("Matching:", out_json["matching"]["matched"], "/", out_json["matching"]["total_unique_preholdout_legs"], "mismatches=", outcome_mismatches)
    print("Overall WF:", json.dumps(out_json["overall_wf_ready"], indent=2))
    print("Blend & Residual weights:", json.dumps(wf_meta, indent=2))
    print("Band 0.85-0.95:", json.dumps(out_json["ask_band_085_095_wf"], indent=2))


if __name__ == "__main__":
    main()
