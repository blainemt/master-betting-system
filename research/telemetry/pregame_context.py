"""Read-only pregame context enricher for research/telemetry (Step 2).

Attaches verifiable pregame-only fields to every candidate_leg (taken AND skipped):
  - snapshot_ts, tip_ts, minutes_to_start
  - normalized_line (normalized to N rather than floor_strike N-0.5)
  - pmf_at_n, minutes_forecast
  - pregame_injury_status, pregame_lineup_status
  - teammate_out_announced_pregame, teammate_out_list, teammate_late_absence_announced_pregame
  - injury_snapshot_asof_ts

Opens data/snapshots.db strictly read-only (?mode=ro) with short timeout and
per-batch caching so hooks remain fast and non-blocking.
"""
from __future__ import annotations

import datetime as dt
import math
import re
import sqlite3
from pathlib import Path
from typing import Any

from .emit import REPO_ROOT
from .schema import PT, now_pt_iso

DEFAULT_SNAPSHOTS_DB = REPO_ROOT / "data" / "snapshots.db"

_OUT_STATUSES = frozenset({"out", "doubtful", "injured reserve", "ir", "suspended", "inactive"})

# Team abbreviation normalization for matching Kalshi tickers/legs to snapshots.db
_ABBR_TO_TOKEN = {
    "ATL": "hawks", "BOS": "celtics", "BKN": "nets", "CHA": "hornets", "CHI": "bulls",
    "CLE": "cavaliers", "DAL": "mavericks", "DEN": "nuggets", "DET": "pistons", "GSW": "warriors",
    "HOU": "rockets", "IND": "pacers", "LAC": "clippers", "LAL": "lakers", "MEM": "grizzlies",
    "MIA": "heat", "MIL": "bucks", "MIN": "timberwolves", "NOP": "pelicans", "NYK": "knicks",
    "OKC": "thunder", "ORL": "magic", "PHI": "76ers", "PHX": "suns", "POR": "blazers",
    "SAC": "kings", "SAS": "spurs", "TOR": "raptors", "UTA": "jazz", "WAS": "wizards",
    "WSH": "wizards", "SA": "spurs", "NO": "pelicans", "GS": "warriors", "NY": "knicks",
}


def _parse_iso(ts: str | None) -> dt.datetime | None:
    if not ts:
        return None
    try:
        s = str(ts).strip().replace("Z", "+00:00")
        d = dt.datetime.fromisoformat(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=PT)
        return d.astimezone(dt.timezone.utc)
    except Exception:
        return None


def _norm_name(name: str | None) -> str:
    if not name:
        return ""
    return re.sub(r"[^a-z0-9]+", "", str(name).lower())


def normalize_line_to_n(leg: dict[str, Any]) -> float | None:
    """Normalize Kalshi over N-0.5 contracts to N across props and game lines."""
    from .pregame_full import normalized_line
    raw = leg.get("line")
    if raw is not None and leg.get("floor_strike") is None and not str(
            leg.get("ticker") or leg.get("market_ticker") or "").upper().startswith("KX"):
        try:
            return float(raw)
        except (TypeError, ValueError):
            return None
    return normalized_line(leg)


def extract_pmf_at_n(leg: dict[str, Any], norm_line: float | None) -> float | None:
    """Return P(X = N) if a discrete PMF array/dict is attached to the leg."""
    if leg.get("pmf_at_n") is not None:
        try:
            return round(float(leg["pmf_at_n"]), 6)
        except (TypeError, ValueError):
            pass
    pmf = leg.get("pmf")
    if pmf is None or norm_line is None:
        return None
    try:
        k = int(math.ceil(float(norm_line)))
        if isinstance(pmf, (list, tuple)) and 0 <= k < len(pmf):
            return round(float(pmf[k]), 6)
        if isinstance(pmf, dict):
            v = pmf.get(k, pmf.get(str(k)))
            if v is not None:
                return round(float(v), 6)
    except Exception:
        return None
    return None


class PregameSnapshotCache:
    """Per-emit read-only cache of pre-tip injury/lineup/goalie snapshots from snapshots.db."""

    def __init__(self, db_path: Path = DEFAULT_SNAPSHOTS_DB):
        self.db_path = Path(db_path)
        self._inj_by_league: dict[str, list[dict[str, Any]]] = {}
        self._lineup_by_league: dict[str, list[dict[str, Any]]] = {}
        self._goalie_rows: list[dict[str, Any]] | None = None
        self._events_by_id: dict[str, dict[str, Any]] = {}
        self._conn: sqlite3.Connection | None = None

    def _open(self) -> sqlite3.Connection | None:
        if self._conn is not None:
            return self._conn
        if not self.db_path.exists():
            return None
        try:
            self._conn = sqlite3.connect(
                f"file:{self.db_path.resolve()}?mode=ro", uri=True, timeout=2.0
            )
            self._conn.row_factory = sqlite3.Row
            return self._conn
        except Exception:
            return None

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None

    def _read_window(self, table, columns, league, cutoff_iso_utc, days):
        conn = self._open()
        if conn is None:
            return []
        cutoff = _parse_iso(cutoff_iso_utc)
        if cutoff is None:
            return []
        lower = cutoff - dt.timedelta(days=days)
        args = []
        where = ""
        if league is not None:
            where = "lower(league) = ? AND "
            args.append(league)
        args.extend([lower.isoformat(), cutoff.isoformat()])
        try:
            cur = conn.execute(
                f"SELECT {columns} FROM {table} WHERE {where}"
                "julianday(fetched_at) >= julianday(?) AND julianday(fetched_at) <= julianday(?) "
                "ORDER BY julianday(fetched_at) DESC",
                args,
            )
            return [dict(r) for r in cur.fetchall()]
        except sqlite3.Error:
            return []

    def _load_injuries(self, league: str, cutoff_iso_utc: str) -> list[dict[str, Any]]:
        key = f"{league.lower()}|{cutoff_iso_utc}"
        if key not in self._inj_by_league:
            self._inj_by_league[key] = self._read_window(
                "injury_snapshot", "team, player, status, detail, report_time, fetched_at",
                league, cutoff_iso_utc, 2)
        return self._inj_by_league[key]

    def _load_lineups(self, league: str, cutoff_iso_utc: str) -> list[dict[str, Any]]:
        key = f"{league.lower()}|{cutoff_iso_utc}"
        if key not in self._lineup_by_league:
            self._lineup_by_league[key] = self._read_window(
                "lineup_snapshot", "event_id, team, player, starter, status, fetched_at",
                league, cutoff_iso_utc, 1)
        return self._lineup_by_league[key]

    def _load_goalies(self, cutoff_iso_utc: str) -> list[dict[str, Any]]:
        cache = getattr(self, "_goalies_by_cutoff", None)
        if cache is None:
            cache = self._goalies_by_cutoff = {}
        if cutoff_iso_utc not in cache:
            cache[cutoff_iso_utc] = self._read_window(
                "goalie_snapshot", "event_id, team, goalie, status, backup, fetched_at",
                None, cutoff_iso_utc, 1)
        return cache[cutoff_iso_utc]

    def lookup(
        self,
        *,
        sport: str,
        player: str | None,
        team: str | None,
        snapshot_ts: str,
        tip_ts: str | None,
    ) -> dict[str, Any]:
        """Return strictly pre-tip injury, lineup, and teammate-out context."""
        t_snap = _parse_iso(snapshot_ts) or dt.datetime.now(dt.timezone.utc)
        t_tip = _parse_iso(tip_ts)
        # Strict pregame cutoff: min(snapshot_ts, tip_ts) so no post-tip info ever enters
        cutoff = min(t_snap, t_tip) if t_tip is not None else t_snap
        cutoff_iso = cutoff.isoformat()

        league_map = {"NBA": "nba", "NFL": "nfl", "NHL": "nhl", "NCAAB": "ncaab", "NCAAF": "ncaaf", "MLB": "mlb"}
        league = league_map.get(str(sport or "").upper(), str(sport or "").lower())

        p_norm = _norm_name(player)
        t_raw = str(team or "").upper().strip()
        t_tok = _ABBR_TO_TOKEN.get(t_raw, t_raw.lower())

        inj_rows = self._load_injuries(league, cutoff_iso)
        latest_asof: str | None = None
        player_inj: dict[str, Any] | None = None
        teammates_out: dict[str, dict[str, Any]] = {}
        late_teammate_out = False

        for r in inj_rows:
            rf = _parse_iso(r.get("fetched_at"))
            if rf is None or rf > cutoff:
                continue
            if latest_asof is None:
                latest_asof = r.get("fetched_at")
            rp_norm = _norm_name(r.get("player"))
            rt_low = str(r.get("team") or "").lower()
            same_team = bool(t_tok and (t_tok in rt_low or rt_low == t_raw.lower()))
            if p_norm and rp_norm == p_norm and player_inj is None:
                player_inj = {
                    "status": r.get("status"),
                    "detail": (r.get("detail") or "")[:160],
                    "report_time": r.get("report_time"),
                    "fetched_at": r.get("fetched_at"),
                }
            elif same_team and rp_norm and rp_norm != p_norm:
                st = str(r.get("status") or "").strip().lower()
                if st in _OUT_STATUSES and rp_norm not in teammates_out:
                    teammates_out[rp_norm] = {
                        "player": r.get("player"),
                        "status": r.get("status"),
                        "report_time": r.get("report_time"),
                        "fetched_at": r.get("fetched_at"),
                    }
                    # Check if announced within 6h before tip (late pregame scratch)
                    if t_tip is not None:
                        rt_dt = _parse_iso(r.get("report_time")) or rf
                        if rt_dt <= t_tip and (t_tip - rt_dt).total_seconds() <= 6 * 3600:
                            late_teammate_out = True

        # Lineup / Goalie pregame status
        lineup_status: dict[str, Any] | None = None
        if league == "nhl" and t_raw:
            for g in self._load_goalies(cutoff_iso):
                gf = _parse_iso(g.get("fetched_at"))
                if gf is None or gf > cutoff:
                    continue
                if str(g.get("team") or "").upper() == t_raw:
                    lineup_status = {
                        "type": "goalie",
                        "goalie": g.get("goalie"),
                        "status": g.get("status"),
                        "backup": g.get("backup"),
                        "fetched_at": g.get("fetched_at"),
                    }
                    break
        elif p_norm:
            for lr in self._load_lineups(league, cutoff_iso):
                lf = _parse_iso(lr.get("fetched_at"))
                if lf is None or lf > cutoff:
                    continue
                if _norm_name(lr.get("player")) == p_norm:
                    lineup_status = {
                        "type": "lineup",
                        "starter": bool(lr.get("starter")),
                        "status": lr.get("status"),
                        "fetched_at": lr.get("fetched_at"),
                    }
                    break

        mins_to_start: float | None = None
        if t_tip is not None:
            mins_to_start = round((t_tip - t_snap).total_seconds() / 60.0, 2)

        return {
            "snapshot_ts": snapshot_ts,
            "tip_ts": tip_ts,
            "minutes_to_start": mins_to_start,
            "pregame_injury_status": player_inj,
            "pregame_lineup_status": lineup_status,
            "teammate_out_announced_pregame": len(teammates_out) > 0,
            "teammate_out_count_pregame": len(teammates_out),
            "teammate_out_list": list(teammates_out.values())[:10],
            "teammate_late_absence_announced_pregame": late_teammate_out,
            "injury_snapshot_asof_ts": latest_asof,
        }


def enrich_leg_for_telemetry(
    leg: dict[str, Any],
    *,
    sport: str,
    snapshot_ts: str | None = None,
    skip_reason: str | None = None,
    cache: PregameSnapshotCache | None = None,
) -> tuple[float | None, float | None, dict[str, Any]]:
    """Return (normalized_line, minutes_to_start, features_dict) for candidate_leg payload."""
    if cache is not None and hasattr(cache, "enrich"):
        return cache.enrich(leg, sport, snapshot_ts, skip_reason)
    ts = snapshot_ts or leg.get("snapshot_ts") or leg.get("ts_pt") or now_pt_iso()
    tip_ts = leg.get("start_utc") or leg.get("tip_ts") or leg.get("commence_time")
    norm_line = normalize_line_to_n(leg)
    pmf_n = extract_pmf_at_n(leg, norm_line)
    mins_fc = next((leg[k] for k in ("minutes_forecast", "projected_minutes", "proj_min", "proj_minutes") if leg.get(k) is not None), None)

    ctx: dict[str, Any] = {
        "snapshot_ts": ts,
        "tip_ts": tip_ts,
        "normalized_line": norm_line,
        "raw_line": leg.get("line"),
        "floor_strike": leg.get("floor_strike"),
        "pmf_at_n": pmf_n,
        "minutes_forecast": mins_fc,
        "skip_reason": skip_reason,
    }
    mins_to_start: float | None = None
    if cache is not None:
        player = leg.get("player") or leg.get("player_name")
        team = leg.get("team") or leg.get("player_team")
        snap = cache.lookup(sport=sport, player=player, team=team, snapshot_ts=ts, tip_ts=tip_ts)
        mins_to_start = snap.pop("minutes_to_start", None)
        ctx.update(snap)
    else:
        t_snap = _parse_iso(ts)
        t_tip = _parse_iso(tip_ts)
        if t_snap and t_tip:
            mins_to_start = round((t_tip - t_snap).total_seconds() / 60.0, 2)
    return norm_line, mins_to_start, ctx
