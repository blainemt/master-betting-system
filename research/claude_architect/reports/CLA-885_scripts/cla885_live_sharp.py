#!/usr/bin/env python3
"""CLA-885 live/sharp leg-context prototype (shadow only), corrected copy of
CLA-799 ``cla799_live_sharp.py`` after a desk-check.

*** UNEXECUTED IN THIS RUNNER. ***  python3 was refused in the CLA-885 session, so
this file was written and read, never run. Nothing in it has been imported,
compiled or tested. Treat every line as unverified until
``python3 -m py_compile cla885_live_sharp.py`` and the unit tests have run once.
The defect list it answers is ``port_desk_check_cla799.md`` in this folder; each
change is marked ``FIX D<n>``.

RESEARCH / SHADOW ONLY.
- Never places orders, never sends or accepts RFQs, never edits production code.
- Opens no SQLite database. Reads only JSON/JSONL files that the caller names.
- Never reads environment variables or credentials. No network.
- Live admission is unchanged: R1 (``*PROT`` YES floor at 96c, pregame verified)
  is the only rule that admits a player-prop YES leg. Everything else is logged.

Design rule added in this copy: MISSING EVIDENCE NEVER PASSES. A None ask, tip,
sport, twin stamp, injury poll or team mapping yields a BLOCK / NOT_EVALUATED /
REBUILD / RETRY_QUOTE value, never a pass and never an exception.

Rules implemented (evidence: CLA-775, CLA-799, CLA-885 reports):
  L1 freeze   V1 is computed once on the first two-way main-line capture of the slate
              and can be persisted by the caller (``frozen_open``) so it is never refreshed.
  L2 books    V1 is NOT_EVALUATED unless that open main line has >= 2 books.
  L3 as-of    only captures polled strictly before the evaluation time; two-way only.
  L4 re-lint  any injury status change, re-listing, pending or confirmed list removal on
              a ticket game between lint and fill returns the ticket to REBUILD; so does a
              game whose teams cannot be mapped or a missing feed.
  L5 steam    steam fields are logged only; the steam rescue is KILLED (CLA-799 OOS).
  L6 pregame  no admission evaluation after trusted tip - 5 min.
  R1          live floor: *PROT YES ask >= 0.96 and pregame verified.
  V1          shadow veto in the 90-96c band: pwf_open <= ask - 0.03.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import unicodedata
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "cla885.live_sharp_leg.v3"

# --- thresholds (frozen; any change is a new look in the multiple-testing ledger) ---
R1_FLOOR = 0.96            # live *PROT YES floor
BAND_LO, BAND_HI = 0.90, 0.96
V1_MARGIN = 0.03           # V1: pwf_open <= ask - 0.03
# FIX D8: cent thresholds are compared in integer half-cents (0.96 -> 192).
R1_FLOOR_HC = 192
BAND_LO_HC, BAND_HI_HC = 180, 192
V1_MARGIN_HC = 6
EPS = 1e-9
MIN_OPEN_BOOKS = 2         # L2
STEAM_PP = 2.0             # L5 logging threshold (pp)
PREGAME_GUARD_S = 300      # L6: trusted tip - 5 min
ASK_MAX_AGE_S = 60
TWIN_MAX_AGE_S = 900
INJ_POLL_MAX_AGE_S = 900   # inside the last 2 h before tip
INJ_POLL_WINDOW_S = 7200
SELF_RETURN_WINDOW_S = 72 * 3600
SNAPSHOT_TEAM_TOLERANCE = 3  # drop injury snapshots with < median - 3 teams (partial pulls)
EPOCH_SECONDS_MAX = 1e11     # FIX D19: anything larger is milliseconds, not seconds
CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
LIVE_EXCLUDED_SPORTS = {"NCAAB"}  # standing order: no NCAAB on live Kalshi tickets
DABBLE_SLIP_LEGS = 16

# FIX D6: sport is read from the ticker series, never defaulted. Longest prefixes first.
# This table is a guess at the production series names and must be checked against
# research/discovery/gb145_rfq_experiments/series_table.json before any wiring.
# Unknown series (including women's college basketball, soccer, tennis, UFC) map to None.
SERIES_SPORT_PREFIXES = (
    ("KXNCAAMB", "NCAAB"), ("KXNCAAB", "NCAAB"), ("KXNCAAF", "NCAAF"),
    ("KXNBA", "NBA"), ("KXNFL", "NFL"), ("KXNHL", "NHL"), ("KXMLB", "MLB"),
)

KALSHI_TO_ESPN_NBA = {
    "ATL": "Atlanta Hawks", "BKN": "Brooklyn Nets", "BOS": "Boston Celtics",
    "CHA": "Charlotte Hornets", "CHI": "Chicago Bulls", "CLE": "Cleveland Cavaliers",
    "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets", "DET": "Detroit Pistons",
    "GSW": "Golden State Warriors", "HOU": "Houston Rockets", "IND": "Indiana Pacers",
    "LAC": "LA Clippers", "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies",
    "MIA": "Miami Heat", "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves",
    "NOP": "New Orleans Pelicans", "NYK": "New York Knicks", "OKC": "Oklahoma City Thunder",
    "ORL": "Orlando Magic", "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns",
    "POR": "Portland Trail Blazers", "SAC": "Sacramento Kings", "SAS": "San Antonio Spurs",
    "TOR": "Toronto Raptors", "UTA": "Utah Jazz", "WAS": "Washington Wizards",
}


# ----------------------------------------------------------------------------------
# 0. Small guards
# ----------------------------------------------------------------------------------
def _is_num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def ask_ok(x) -> bool:
    """FIX D7: a usable ask is a finite number strictly between 0 and 1."""
    return _is_num(x) and 0.0 < x < 1.0


def half_cents(x: float) -> int:
    """FIX D8: price in integer half-cents (0.96 -> 192, 0.935 -> 187)."""
    return int(round(float(x) * 200))


def in_band(ask) -> bool:
    return ask_ok(ask) and BAND_LO_HC <= half_cents(ask) < BAND_HI_HC


def v1_veto(p: float, ask: float) -> bool:
    """FIX D8: pwf <= ask - 0.03, with the ask on the half-cent grid and an epsilon so
    that pwf == ask - 0.03 vetoes for every ask (0.95 - 0.03 is 0.9199999999999999 in
    floating point while 0.93 - 0.03 is exactly 0.9)."""
    return p <= (half_cents(ask) - V1_MARGIN_HC) / 200.0 + EPS


def _epoch_ok(x) -> bool:
    """FIX D19: epoch seconds only; None, bool, non-positive and millisecond stamps fail."""
    return _is_num(x) and 0 < x < EPOCH_SECONDS_MAX


def _norm(s) -> str:
    """FIX D26: accent-free, lower-case, alphanumeric name key."""
    if not isinstance(s, str):
        return ""
    t = unicodedata.normalize("NFKD", s)
    return "".join(ch for ch in t.lower() if ch.isalnum() and not unicodedata.combining(ch))


def sport_from_ticker(ticker) -> Optional[str]:
    """FIX D6: core sport from the series prefix of ticker segment 1, else None."""
    if not isinstance(ticker, str) or not ticker:
        return None
    series = ticker.split("-")[0].upper()
    for pre, sp in SERIES_SPORT_PREFIXES:
        if series.startswith(pre):
            return sp
    return None


# ----------------------------------------------------------------------------------
# 1. Negative-binomial inversion (identical arithmetic to the CLA-684 jq programs)
# ----------------------------------------------------------------------------------
def nbsf(n: int, mu: float, r: float) -> float:
    """P(X >= n) for a negative binomial with size r and mean mu."""
    if n <= 0:
        return 1.0
    p = r / (r + mu)
    pm = p ** r
    c = 0.0
    for k in range(n):
        c += pm
        pm = pm * (k + r) / (k + 1) * (1 - p)
    return 1.0 - c


def solve_mu(n0: int, p0: float, r: float, iters: int = 44) -> float:
    """Mean mu such that nbsf(n0, mu, r) == p0 (bisection on [0.001, 3*n0+30])."""
    lo, hi = 0.001, 3 * n0 + 30.0
    for _ in range(iters):
        m = (lo + hi) / 2
        if nbsf(n0, m, r) < p0:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def _clip(x: float) -> float:
    return min(max(x, 0.000001), 0.999999)


def _logit(x: float) -> float:
    return math.log(x / (1 - x))


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


@dataclass
class ParamRow:
    D: str
    r: Dict[str, float]
    sh: Dict[str, float]


def _iso_date_ok(d) -> bool:
    return (isinstance(d, str) and len(d) == 10 and d[4] == "-" and d[7] == "-"
            and d[:4].isdigit() and d[5:7].isdigit() and d[8:].isdigit())


class ParamsTable:
    """Walk-forward NB dispersion and side shifts (CLA-684 ``w1_params.json``).

    Row ``D`` was fit on legs with date < D. For a slate date with no exact row,
    the latest row with D <= date is used (the Dec 27 row is the forward v2 fit).
    The lookup was checked and is as-of; it now also rejects non-ISO dates, because
    the comparison is a string comparison.
    """

    def __init__(self, rows: Sequence[dict]):
        self.rows = sorted(
            (ParamRow(D=x["D"], r={k: float(v) for k, v in x["r"].items()},
                      sh={k: float(v) for k, v in x["sh"].items()}) for x in rows),
            key=lambda p: p.D)

    @classmethod
    def load(cls, path: str) -> "ParamsTable":
        with open(path) as fh:
            return cls(json.load(fh))

    def for_date(self, d: str) -> ParamRow:
        if not _iso_date_ok(d):
            raise KeyError(f"slate date is not YYYY-MM-DD: {d!r}")
        best = None
        for p in self.rows:
            if p.D <= d:
                best = p
        if best is None:
            raise KeyError(f"no walk-forward parameters on or before {d}")
        return best


def pwf(rung_n: int, side: str, fam: str, main_n: int, main_p: float, prm: ParamRow) -> float:
    """VT-684-1: invert the two-way main line, evaluate the leg's rung, apply the side shift."""
    r = prm.r[fam]
    mu = solve_mu(main_n, main_p, r)
    q = nbsf(rung_n, mu, r)
    pside = q if side == "yes" else 1 - q
    return _sigmoid(_logit(_clip(pside)) + prm.sh[side])


# ----------------------------------------------------------------------------------
# 2. Book feed: main-line selection, L1 freeze, L2 books, L3 as-of
# ----------------------------------------------------------------------------------
@dataclass
class Rung:
    n: int              # rung threshold: Over means X >= n
    p_over: float       # power-devigged two-way Over probability
    n_books: int


@dataclass
class Capture:
    polled_at: int      # OUR poll time (epoch s); never Odds API last_update
    two_way: bool
    rungs: List[Rung]
    slate_date: str


def main_line(rungs: Sequence[Rung]) -> Rung:
    """Rung with p_over closest to 0.5; ties broken by more books (CLA-659 rule)."""
    return min(rungs, key=lambda z: (abs(z.p_over - 0.5), -z.n_books))


def _valid_rungs(c: Capture) -> List[Rung]:
    """FIX D10: rungs that can be inverted. A missing book count is read as 0 books."""
    out = []
    for z in (c.rungs or []):
        if _is_num(z.n) and z.n >= 1 and _is_num(z.p_over) and 0.0 < z.p_over < 1.0:
            out.append(Rung(int(z.n), float(z.p_over), int(z.n_books) if _is_num(z.n_books) else 0))
    return out


@dataclass
class Leg:
    ticker: str
    side: str               # "yes" | "no"
    fam: str                # points | rebounds | assists | threes
    rung_n: int
    ask: float
    slate_date: str
    game: str
    sport: Optional[str] = None     # FIX D6: no "NBA" default; checked against the ticker series
    player: Optional[str] = None
    is_player_prop: bool = True
    placement_ts: Optional[int] = None
    trusted_tip: Optional[int] = None
    ask_read_ts: Optional[int] = None
    twin_ts: Optional[int] = None
    inj_poll_ts: Optional[int] = None
    self_status: Optional[str] = None
    tip_source: Optional[str] = None    # logged only; the module cannot verify a tip (D19)

    @property
    def series(self) -> str:
        return self.ticker.split("-")[0].upper() if isinstance(self.ticker, str) else ""

    @property
    def is_prot(self) -> bool:
        # FIX D9: suffix of the series (segment 1), never a substring of anything.
        return self.series.endswith("PROT")

    @property
    def game_codes(self) -> Optional[Tuple[str, str]]:
        """FIX D24: the two 3-letter team codes of an NBA-style game token, else None."""
        seg = self.ticker.split("-") if isinstance(self.ticker, str) else []
        if len(seg) < 2 or len(seg[1]) != 13:
            return None
        return seg[1][7:10], seg[1][10:13]

    @property
    def team_code(self) -> Optional[str]:
        # FIX D24: None unless the player segment starts with one of the two game codes.
        seg = self.ticker.split("-") if isinstance(self.ticker, str) else []
        gc = self.game_codes
        if len(seg) < 3 or gc is None or len(seg[2]) < 3:
            return None
        code = seg[2][:3]
        return code if code in gc else None

    @property
    def opp_code(self) -> Optional[str]:
        gc, tc = self.game_codes, self.team_code
        if gc is None or tc is None:
            return None
        return gc[1] if tc == gc[0] else gc[0]


def sharp_context(leg: Leg, captures: Iterable[Capture], now: int, params: ParamsTable,
                  frozen_open: Optional[dict] = None) -> dict:
    """L1-L3 and L5 fields for one leg. ``captures`` hold the player-family main-line ladder.

    FIX D11: pass the ``frozen_open`` dict returned by the first successful call on every
    later call. When it is supplied the open is never recomputed, so a pruned or rolling
    capture cache cannot re-open V1.
    """
    if not ask_ok(leg.ask):                                           # FIX D7
        return {"v1_state": "NOT_EVALUATED", "v1_missing": "ask"}
    side = leg.side.lower() if isinstance(leg.side, str) else ""
    if side not in ("yes", "no") or not _is_num(leg.rung_n):
        return {"v1_state": "NOT_EVALUATED", "v1_missing": "leg_fields"}
    rows = []
    for c in captures:
        if (_is_num(c.polled_at) and _is_num(now) and c.polled_at < now and c.two_way
                and c.slate_date == leg.slate_date and _valid_rungs(c)):
            rows.append(c)
    if not rows and frozen_open is None:
        return {"v1_state": "NOT_EVALUATED", "v1_missing": "book_open"}
    try:                                                              # FIX D10
        prm = params.for_date(leg.slate_date)
    except KeyError:
        return {"v1_state": "NOT_EVALUATED", "v1_missing": "params_asof"}
    if leg.fam not in prm.r or side not in prm.sh:
        return {"v1_state": "NOT_EVALUATED", "v1_missing": "fam_params"}

    out: dict = {}
    if frozen_open is not None:                                       # FIX D11
        need = ("ticker", "side", "book_open_ts", "book_open_nb", "pwf_open")
        if (any(frozen_open.get(k) is None for k in need)
                or frozen_open.get("ticker") != leg.ticker or frozen_open.get("side") != side):
            return {"v1_state": "NOT_EVALUATED", "v1_missing": "frozen_open_invalid"}
        open_ts, open_nb = frozen_open["book_open_ts"], frozen_open["book_open_nb"]
        p_open = frozen_open["pwf_open"]
        params_d = frozen_open.get("params_D")
    else:
        first = min(rows, key=lambda c: c.polled_at)
        m0 = main_line(_valid_rungs(first))
        open_ts, open_nb = first.polled_at, m0.n_books
        p_open = pwf(int(leg.rung_n), side, leg.fam, m0.n, m0.p_over, prm)
        params_d = prm.D
    out.update(book_open_ts=open_ts, book_open_nb=open_nb, pwf_open=p_open, params_D=params_d)
    out["frozen_open"] = {"ticker": leg.ticker, "side": side, "book_open_ts": open_ts,
                          "book_open_nb": open_nb, "pwf_open": p_open, "params_D": params_d}

    p_last = None
    if rows:
        last = max(rows, key=lambda c: c.polled_at)
        m1 = main_line(_valid_rungs(last))
        p_last = pwf(int(leg.rung_n), side, leg.fam, m1.n, m1.p_over, prm)
        out.update(book_last_ts=last.polled_at, book_last_nb=m1.n_books, pwf_last=p_last,
                   steam_pp=100 * (p_last - p_open))

    band = in_band(leg.ask)
    if open_nb < MIN_OPEN_BOOKS:
        out.update(v1_state="NOT_EVALUATED", v1_missing="open_books_lt2")
    elif not band:
        out.update(v1_state="OUT_OF_BAND")
    else:
        out["v1_state"] = "VET" if v1_veto(p_open, leg.ask) else "PASS"
    if p_last is not None:
        vet = out["v1_state"] == "VET"
        out["v1_last_shadow"] = v1_veto(p_last, leg.ask) if band else None
        out["steam_rescue_shadow"] = vet and out["steam_pp"] >= STEAM_PP           # logged; KILLED
        out["steam_against_kept"] = out["v1_state"] == "PASS" and out["steam_pp"] <= -STEAM_PP
    return out


# ----------------------------------------------------------------------------------
# 3. Injury feed: real status changes and list removals ("returns"), L4 re-lint
# ----------------------------------------------------------------------------------
@dataclass
class InjEvent:
    team: str
    player: str
    kind: str           # NEW_OUT | NEW_DTD | DTD_TO_OUT | OUT_TO_DTD | OTHER | REAPPEAR
                        # | RETURN_PENDING | RETURN
    prev: Optional[str]
    ts: int             # time at which the event was knowable (see _derive)
    first_absent_ts: Optional[int] = None   # RETURN only: first snapshot without the player


CHANGE_TO_OUT_KINDS = {"NEW_OUT", "DTD_TO_OUT"}


class InjuryFeed:
    """Derived from ESPN injury snapshots ``{"timestamp", "injuries":[{displayName, injuries:[...]}]}``.

    - Re-dated notes are ignored: only status transitions between consecutive snapshots count.
    - Snapshots with fewer than median - 3 teams are dropped as partial pulls.
    - FIX D1: a (team, player) present in snapshot k and absent in k+1 is RETURN_PENDING,
      stamped at k+1. It becomes RETURN only if snapshot k+2 exists and is also without
      the player. A removal first seen in the newest snapshot therefore stays PENDING.
    - FIX D2: a confirmed RETURN is stamped at snapshot k+2, the first time the
      confirmation was knowable (CLA-799 stamped it at k+1, one snapshot early).
    - FIX D13: a player missing for exactly one snapshot and re-listed with the status he
      had two snapshots back is REAPPEAR, not NEW_OUT / NEW_DTD.
    """

    def __init__(self, snapshots: Sequence[dict]):
        snaps = []
        self.dropped_unreadable = 0
        for s in snapshots:
            try:
                ts = _iso_to_epoch(s["timestamp"])
            except (KeyError, TypeError, ValueError):
                self.dropped_unreadable += 1
                continue
            teams = s.get("injuries") or []
            entries = {}
            for t in teams:
                tn = t.get("displayName")
                for e in (t.get("injuries") or []):
                    nm = (e.get("athlete") or {}).get("displayName")
                    if tn and nm:
                        entries[(tn, nm)] = e.get("status")
            snaps.append((ts, len(teams), entries))
        snaps.sort(key=lambda x: x[0])
        if snaps:
            counts = sorted(x[1] for x in snaps)
            med = counts[len(counts) // 2]      # upper median; see desk-check D25
            snaps = [x for x in snaps if x[1] >= med - SNAPSHOT_TEAM_TOLERANCE]
        self.snaps = snaps
        self.events: List[InjEvent] = self._derive()

    def _derive(self) -> List[InjEvent]:
        ev: List[InjEvent] = []
        S = self.snaps
        for k in range(1, len(S)):
            prev, cur = S[k - 1][2], S[k][2]
            prev2 = S[k - 2][2] if k >= 2 else None
            ts = S[k][0]
            for key, st in cur.items():
                if key in prev:
                    was = prev[key]
                    if was == st:
                        continue
                    if was == "Day-To-Day" and st == "Out":
                        kind = "DTD_TO_OUT"
                    elif was == "Out" and st == "Day-To-Day":
                        kind = "OUT_TO_DTD"
                    else:
                        kind = "OTHER"
                else:
                    was = None
                    if prev2 is not None and key in prev2 and prev2[key] == st:
                        kind = "REAPPEAR"                                   # FIX D13
                    else:
                        kind = "NEW_OUT" if st == "Out" else "NEW_DTD"
                ev.append(InjEvent(key[0], key[1], kind, was, ts))
        for k in range(len(S) - 1):
            a, b1 = S[k][2], S[k + 1][2]
            for key, st in a.items():
                if st is None or key in b1:
                    continue
                first_absent = S[k + 1][0]
                ev.append(InjEvent(key[0], key[1], "RETURN_PENDING", st, first_absent))   # FIX D1
                if k + 2 < len(S) and key not in S[k + 2][2]:
                    ev.append(InjEvent(key[0], key[1], "RETURN", st, S[k + 2][0],       # FIX D2
                                       first_absent_ts=first_absent))
        return ev

    def window(self, team: Optional[str], after: int, before: int, exclude_player: Optional[str] = None,
               kinds: Optional[set] = None, any_team: bool = False) -> List[InjEvent]:
        # FIX D12: team=None no longer means "every team" unless any_team is set.
        if team is None and not any_team:
            return []
        ex = _norm(exclude_player) if exclude_player else None
        return [e for e in self.events
                if (any_team or e.team == team) and after < e.ts <= before
                and (ex is None or _norm(e.player) != ex) and (kinds is None or e.kind in kinds)]

    def status_asof(self, team: str, player: str, before: int) -> Tuple[Optional[str], Optional[int]]:
        """(status, snapshot time) from the newest snapshot polled before ``before``.

        (None, None) means there is no snapshot, which is missing evidence, not health.
        (None, ts) means the snapshot at ts does not list the player.
        """
        got_ts = None
        got = None
        key = _norm(player)
        for ts, _, entries in self.snaps:
            if ts >= before:
                break
            got_ts = ts
            got = None
            for (tm, nm), st in entries.items():
                if tm == team and _norm(nm) == key:
                    got = st if st is not None else "LISTED"
                    break
        return got, got_ts

    def last_status(self, team: str, player: str, before: int) -> Optional[str]:
        return self.status_asof(team, player, before)[0]


def _iso_to_epoch(s: str) -> int:
    """UTC epoch seconds from an ISO stamp. FIX D32: an explicit +HH:MM / -HH:MM offset is
    applied; 'Z' or no suffix is read as UTC (the ESPN snapshots on disk end in Z)."""
    from datetime import datetime, timedelta, timezone
    if not isinstance(s, str) or len(s) < 19:
        raise ValueError(f"not an ISO timestamp: {s!r}")
    base = datetime.strptime(s[:19].replace(" ", "T"), "%Y-%m-%dT%H:%M:%S")
    rest = s[19:]
    if rest.startswith("."):
        i = 1
        while i < len(rest) and rest[i].isdigit():
            i += 1
        rest = rest[i:]
    off = timedelta(0)
    if rest and rest not in ("Z", "z"):
        if rest[0] not in "+-" or len(rest) < 3:
            raise ValueError(f"unreadable UTC offset: {s!r}")
        hh = int(rest[1:3])
        mm = int(rest[-2:]) if len(rest) >= 5 else 0
        off = timedelta(hours=hh, minutes=mm)
        if rest[0] == "-":
            off = -off
    return int((base - off).replace(tzinfo=timezone.utc).timestamp())


def resolve_self_status(leg: Leg, feed: Optional[InjuryFeed], now: int) -> Tuple[Optional[str], Optional[int]]:
    """FIX D3: fill ``leg.self_status`` and ``leg.inj_poll_ts`` from the feed, as of ``now``.

    Returns (status, poll_ts). poll_ts None means no usable evidence; gate_live then
    returns BLOCK_SELF_STATUS_UNVERIFIED. The caller assigns the two values to the leg.
    """
    if feed is None or not leg.player or not _is_num(now):
        return None, None
    team = KALSHI_TO_ESPN_NBA.get(leg.team_code) if leg.team_code else None
    if team is None:
        return None, None
    return feed.status_asof(team, leg.player, now)


_INJ_NULL = {"teammate_return_after_open": None, "teammate_out_return_after_open": None,
             "teammate_return_pending_after_open": None, "opp_return_after_open": None,
             "own_change_to_out_after_open": None, "self_return_72h": None}


def injury_context(leg: Leg, feed: Optional[InjuryFeed], book_open_ts: Optional[int]) -> dict:
    own = KALSHI_TO_ESPN_NBA.get(leg.team_code) if leg.team_code else None
    opp = KALSHI_TO_ESPN_NBA.get(leg.opp_code) if leg.opp_code else None
    # FIX D12: an unmapped own team gives nulls, not league-wide counts.
    if feed is None or not _epoch_ok(leg.trusted_tip) or not _is_num(book_open_ts) or own is None:
        return dict(_INJ_NULL)
    lo, hi = book_open_ts, leg.trusted_tip
    ret_own = feed.window(own, lo, hi, leg.player, {"RETURN"})
    out = dict(_INJ_NULL)
    out.update({
        "teammate_return_after_open": len(ret_own),
        "teammate_out_return_after_open": sum(1 for e in ret_own if e.prev == "Out"),
        "teammate_return_pending_after_open": len(feed.window(own, lo, hi, leg.player, {"RETURN_PENDING"})),
        "opp_return_after_open": (len(feed.window(opp, lo, hi, None, {"RETURN"})) if opp else None),
        "own_change_to_out_after_open": len(feed.window(own, lo, hi, leg.player, CHANGE_TO_OUT_KINDS)),
    })
    if leg.player:
        me = _norm(leg.player)
        out["self_return_72h"] = sum(1 for e in feed.events
                                     if e.team == own and _norm(e.player) == me and e.kind == "RETURN"
                                     and hi - SELF_RETURN_WINDOW_S < e.ts <= hi)
    return out


def relint_detail(ticket: Sequence[Leg], feed: Optional[InjuryFeed], lint_ts: Optional[int],
                  now: Optional[int]) -> Dict[str, str]:
    """L4. game -> reason for every ticket game that must be re-linted.

    FIX D4: fails closed. Reasons: ``no_feed`` (feed or clock missing), ``team_unmapped``
    (a team of the game has no ESPN name, which includes every non-NBA game), ``event``
    (any injury event on either team in (lint_ts, now], pending removals included).
    """
    out: Dict[str, str] = {}
    for g in sorted({str(l.game) for l in ticket}):
        legs = [l for l in ticket if str(l.game) == g]
        if feed is None or not _is_num(lint_ts) or not _is_num(now):
            out[g] = "no_feed"
            continue
        teams = set()
        unmapped = False
        for l in legs:
            gc = l.game_codes
            if gc is None:
                unmapped = True
                continue
            for code in gc:
                name = KALSHI_TO_ESPN_NBA.get(code)
                if name is None:
                    unmapped = True
                else:
                    teams.add(name)
        if unmapped:
            out[g] = "team_unmapped"
        elif any(feed.window(t, lint_ts, now) for t in sorted(teams)):
            out[g] = "event"
    return out


def needs_relint(ticket: Sequence[Leg], feed: Optional[InjuryFeed], lint_ts: Optional[int],
                 now: Optional[int]) -> List[str]:
    """L4 (widened in CLA-799, fail-closed in CLA-885): games that return the ticket to REBUILD."""
    return sorted(relint_detail(ticket, feed, lint_ts, now).keys())


# ----------------------------------------------------------------------------------
# 4. Gates (live unchanged) and shadow tiers
# ----------------------------------------------------------------------------------
def pregame_verified(leg: Leg) -> bool:
    # FIX D19: both stamps must be epoch seconds; a missing or millisecond stamp is unverified.
    if not _epoch_ok(leg.placement_ts) or not _epoch_ok(leg.trusted_tip):
        return False
    return leg.placement_ts < leg.trusted_tip - PREGAME_GUARD_S


def gate_live(leg: Leg, require_injury_evidence: bool = True) -> str:
    """Live admission for player-prop legs. Only R1_PASS admits.

    Order (CLA-799 table, with the fail-closed additions marked):
      core sport -> ticker series agrees [D6] -> no NCAAB live -> non-prop out of scope [D17]
      -> side known -> YES prop must be *PROT -> no player NO ceiling -> own status listed [D18]
      -> own status evidence present [D3] -> ask present [D7] -> R1 96c floor [D8]
      -> pregame verified [D19].
    """
    derived = sport_from_ticker(leg.ticker)
    if leg.sport is not None and leg.sport not in CORE_SPORTS:
        return "BLOCK_SPORT"
    if derived is None:                                                # FIX D6
        return "BLOCK_SPORT"
    if leg.sport in LIVE_EXCLUDED_SPORTS or derived in LIVE_EXCLUDED_SPORTS:
        return "BLOCK_NCAAB_LIVE"
    if leg.sport is not None and leg.sport != derived:                 # FIX D6
        return "BLOCK_SPORT_MISMATCH"
    if not leg.is_player_prop:                                         # FIX D17
        return "OUT_OF_SCOPE_NON_PROP"
    side = leg.side.lower() if isinstance(leg.side, str) else ""
    if side not in ("yes", "no"):
        return "BLOCK_SIDE_UNKNOWN"
    if side == "yes" and not leg.is_prot:
        return "BLOCK_YES_PROP_NOT_PROT"
    if side == "no":
        return "BLOCK_PLAYER_NO_CEILING"
    if leg.self_status not in (None, ""):                              # FIX D18: any listed status
        return "BLOCK_SELF_STATUS"
    if require_injury_evidence and not _epoch_ok(leg.inj_poll_ts):     # FIX D3
        return "BLOCK_SELF_STATUS_UNVERIFIED"
    if not ask_ok(leg.ask):                                            # FIX D7
        return "BLOCK_ASK_MISSING"
    if half_cents(leg.ask) < R1_FLOOR_HC:                              # FIX D8
        return "BLOCK_R1_floor_96c"
    if not pregame_verified(leg):
        return "V3_TIMING_UNVERIFIED"
    return "R1_PASS"


def gate_shadow(leg: Leg, v1_state: str, v1_missing: Optional[str] = None) -> str:
    if not ask_ok(leg.ask):                                            # FIX D7
        return "NOT_EVALUATED_ASK"
    hc = half_cents(leg.ask)
    if hc >= R1_FLOOR_HC:
        return "R1"
    if hc < BAND_LO_HC:
        return "LT90_BLOCK"
    if v1_state == "VET":
        return "V1_BLOCK"
    if v1_state == "PASS":
        return "R2_KEPT"
    # FIX D22: one-book opens keep the L2 label; every other missing input is OTHER.
    if v1_missing in (None, "open_books_lt2"):
        return "NOT_EVALUATED_L2"
    return "NOT_EVALUATED_OTHER"


def placement_staleness_ok(leg: Leg, now: int) -> Tuple[bool, List[str]]:
    bad = []
    if not _is_num(now):
        return False, ["clock_missing"]
    # FIX D20: a stamp in the future (clock skew) is not fresh.
    if not _epoch_ok(leg.ask_read_ts) or not (0 <= now - leg.ask_read_ts <= ASK_MAX_AGE_S):
        bad.append("ask_stale")
    # FIX D5: a *PROT leg with no twin stamp fails; the twin mid is the leg p of record.
    if leg.twin_ts is None:
        if leg.is_prot:
            bad.append("twin_missing")
    elif not _epoch_ok(leg.twin_ts) or not (0 <= now - leg.twin_ts <= TWIN_MAX_AGE_S):
        bad.append("twin_stale")
    # FIX D5: no injury poll at all fails at any lead; inside 2 h of tip it must be fresh.
    if not _epoch_ok(leg.inj_poll_ts):
        inside = _epoch_ok(leg.trusted_tip) and leg.trusted_tip - now <= INJ_POLL_WINDOW_S
        bad.append("injury_poll_stale" if inside else "injury_poll_missing")
    elif now - leg.inj_poll_ts < 0:
        bad.append("injury_poll_stale")
    elif (_epoch_ok(leg.trusted_tip) and leg.trusted_tip - now <= INJ_POLL_WINDOW_S
          and now - leg.inj_poll_ts > INJ_POLL_MAX_AGE_S):
        bad.append("injury_poll_stale")
    if not _epoch_ok(leg.trusted_tip) or now >= leg.trusted_tip - PREGAME_GUARD_S:
        bad.append("not_pregame")
    return (not bad, bad)


def dabble_flag(row: dict) -> str:
    """Dabble D2 swap advice from a shadow row (Blaine builds the slip himself)."""
    if row.get("self_status") not in (None, ""):                       # FIX D18
        return "SWAP_SELF_STATUS"
    if row.get("v1_state") == "VET":
        return "SWAP_V1"
    if row.get("v1_state") == "NOT_EVALUATED":
        if row.get("v1_missing") == "open_books_lt2":
            return "SWAP_L2_UNEVALUATED"
        if in_band(row.get("ask_used")):                               # FIX D14
            return "WARN_V1_UNEVALUATED"
    return "OK"


def build_shadow_row(leg: Leg, sharp: dict, inj: dict, y: Optional[int] = None,
                     eval_ts: Optional[int] = None, require_injury_evidence: bool = True) -> dict:
    v1_state = sharp.get("v1_state", "NOT_EVALUATED")
    inj_all = dict(_INJ_NULL)                                          # FIX D23
    inj_all.update(inj or {})
    row = {
        "schema": SCHEMA, "ticker": leg.ticker, "side": leg.side,
        "sport": leg.sport if leg.sport is not None else sport_from_ticker(leg.ticker),
        "d": leg.slate_date, "g": leg.game, "fam": leg.fam, "rung_n": leg.rung_n,
        "player": leg.player, "ask_used": leg.ask,
        "eval_ts": eval_ts, "params_D": sharp.get("params_D"),          # FIX D27
        "book_open_ts": sharp.get("book_open_ts"), "book_open_nb": sharp.get("book_open_nb"),
        "book_last_ts": sharp.get("book_last_ts"), "book_last_nb": sharp.get("book_last_nb"),
        "pwf_open": _r4(sharp.get("pwf_open")), "pwf_last": _r4(sharp.get("pwf_last")),
        "v1_state": v1_state, "v1_missing": sharp.get("v1_missing"),
        "v1_last_shadow": sharp.get("v1_last_shadow"),
        "steam_pp": _r2(sharp.get("steam_pp")),
        "steam_rescue_shadow": sharp.get("steam_rescue_shadow"),
        "steam_rescue_status": "KILLED_OOS_CLA799",
        "steam_against_kept": sharp.get("steam_against_kept"),
        **inj_all,
        "self_status": leg.self_status, "inj_poll_ts": leg.inj_poll_ts,
        "self_status_evidence": ("CHECKED" if _epoch_ok(leg.inj_poll_ts) else
                                 ("NOT_CHECKED_REPLAY" if not require_injury_evidence else "MISSING")),
        "placement_ts": leg.placement_ts, "trusted_tip": leg.trusted_tip, "tip_source": leg.tip_source,
        "pregame_verified": pregame_verified(leg),
        "gate_live": gate_live(leg, require_injury_evidence),
        "gate_shadow": gate_shadow(leg, v1_state, sharp.get("v1_missing")),
        "y": y,
    }
    row["dabble_flag"] = dabble_flag(row)
    return row


def _r4(x):
    return None if x is None else round(x, 4)


def _r2(x):
    return None if x is None else round(x, 2)


# ----------------------------------------------------------------------------------
# 5. Consumers: pre-bet audit and Dabble slip check
# ----------------------------------------------------------------------------------
def _player_key(r: dict) -> Optional[str]:
    """FIX D16: player identity without relying on a name being present.

    Kalshi prop tickers have 4 segments and segment 3 is the player code (team, initial,
    surname, jersey), which is the same on the *PROT and the standard series. Other rows
    fall back to the normalised name. None means the row cannot be de-duplicated.
    """
    tk = r.get("ticker")
    if isinstance(tk, str):
        seg = tk.split("-")
        if len(seg) >= 4 and seg[2]:
            return "T:" + seg[2].upper()
    nm = _norm(r.get("player"))
    return ("N:" + nm) if nm else None


def prebet_audit(ticket_rows: Sequence[dict], protected_picks: bool,
                 relint_games: Optional[Sequence[str]] = None,
                 stale: Optional[Sequence[str]] = None) -> dict:
    """Read shadow rows for one Kalshi ticket. Returns {status, reasons, not_evaluated}.

    status: PASS | PASS_PROPS_ONLY | BLOCK | REBUILD | RETRY_QUOTE.
    Order: BLOCK, then REBUILD, then RETRY_QUOTE, then PASS (unchanged from CLA-799).
    Shadow fields never turn BLOCK into PASS.
    FIX D15: an empty ticket blocks; ``protected_picks`` must be the boolean True;
    ``relint_games=None`` / ``stale=None`` mean "the check was not run" and do not pass.
    Pass an empty list when the check ran and found nothing.
    FIX D17: non-prop legs (boosters) are listed in ``not_evaluated`` and the best
    status is then PASS_PROPS_ONLY, because this module has no rule for them.
    """
    reasons = []
    not_eval = []
    if protected_picks is not True:
        reasons.append("protected_picks_off")
    if not ticket_rows:
        reasons.append("empty_ticket")
    seen = {}
    seen_legs = set()
    for r in ticket_rows:
        tk = r.get("ticker") or "?"
        g = r.get("gate_live")
        if g == "OUT_OF_SCOPE_NON_PROP":
            not_eval.append(tk)
        elif g != "R1_PASS":
            reasons.append(f"{tk}:{g}")
        lk = (tk, r.get("side"))
        if lk in seen_legs:
            reasons.append(f"{tk}:duplicate_leg")
        seen_legs.add(lk)
        pk = _player_key(r)
        if pk is not None:
            key = (pk, r.get("fam"))
            if key in seen:
                reasons.append(f"{tk}:same_player_family_twice")
            else:
                seen[key] = tk
    if reasons:
        return {"status": "BLOCK", "reasons": reasons, "not_evaluated": not_eval}
    if relint_games is None:
        return {"status": "REBUILD", "reasons": ["relint_not_evaluated"], "not_evaluated": not_eval}
    if relint_games:
        return {"status": "REBUILD", "reasons": [f"relint:{g}" for g in relint_games],
                "not_evaluated": not_eval}
    if stale is None:
        return {"status": "RETRY_QUOTE", "reasons": ["staleness_not_evaluated"], "not_evaluated": not_eval}
    if stale:
        return {"status": "RETRY_QUOTE", "reasons": list(stale), "not_evaluated": not_eval}
    return {"status": "PASS_PROPS_ONLY" if not_eval else "PASS", "reasons": [], "not_evaluated": not_eval}


def dabble_slip_check(rows: Sequence[dict]) -> dict:
    """Exactly 16 legs, core 6 sports, no swap flag, no duplicate player and family.

    FIX D6 / D21: a missing sport or a missing dabble_flag is a problem, not a pass.
    FIX D14: WARN_* flags are returned under ``warnings`` and do not fail the slip.
    """
    problems = []
    warnings = []
    if len(rows) != DABBLE_SLIP_LEGS:
        problems.append(f"slip_has_{len(rows)}_legs_needs_16")
    seen = {}
    for r in rows:
        tk = r.get("ticker") or r.get("leg_id") or "?"
        sp = r.get("sport")
        if sp is None:
            problems.append(f"{tk}:sport_missing")
        elif sp not in CORE_SPORTS:
            problems.append(f"{tk}:non_core_sport")
        fl = r.get("dabble_flag")
        if fl is None:
            problems.append(f"{tk}:not_evaluated")
        elif isinstance(fl, str) and fl.startswith("WARN_"):
            warnings.append(f"{tk}:{fl}")
        elif fl != "OK":
            problems.append(f"{tk}:{fl}")
        pk = _player_key(r)
        if pk is None:
            warnings.append(f"{tk}:no_player_key")
            continue
        key = (pk, r.get("fam"))
        if key in seen:
            if "duplicate_player_family" not in problems:
                problems.append("duplicate_player_family")
        else:
            seen[key] = tk
    return {"ok": not problems, "problems": problems, "warnings": warnings}


# ----------------------------------------------------------------------------------
# 6. Replay over the CLA-799 extract (x799_legs.jsonl) -> shadow rows
# ----------------------------------------------------------------------------------
def replay_row(x: dict) -> dict:
    """Shadow row from a precomputed extract row (pwf/pcm already inverted by the jq stages).

    The extract has no injury-poll stamp, so the replay runs gate_live with
    ``require_injury_evidence=False`` and writes ``self_status_evidence =
    NOT_CHECKED_REPLAY``. On x799_legs.jsonl this is meant to reproduce the CLA-799
    ``gate_live`` / ``gate_shadow`` / ``v1_state`` / ``dabble_flag`` values (all tickers
    are KXNBA series and all asks are whole cents). That parity is claimed by
    construction and has NOT been run.
    """
    leg = Leg(ticker=x["t"], side=x["sd"], fam=x["fam"], rung_n=x["n"], ask=x.get("a"),
              slate_date=x["d"], game=x["g"], player=x.get("pl"),
              placement_ts=x.get("pqt"), trusted_tip=x.get("tip"))
    sharp = {"book_open_ts": x.get("osnap"), "book_open_nb": x.get("onb"),
             "book_last_nb": x.get("cnb"), "pwf_open": x.get("pwf"), "pwf_last": x.get("pcm")}
    band = in_band(leg.ask)
    if not ask_ok(leg.ask):                                            # FIX D7
        sharp.update(v1_state="NOT_EVALUATED", v1_missing="ask")
    elif x.get("onb") is None or x.get("pwf") is None:
        sharp.update(v1_state="NOT_EVALUATED", v1_missing="book_open")
    elif x["onb"] < MIN_OPEN_BOOKS:
        sharp.update(v1_state="NOT_EVALUATED", v1_missing="open_books_lt2")
    elif not band:
        sharp["v1_state"] = "OUT_OF_BAND"
    else:
        sharp["v1_state"] = "VET" if v1_veto(x["pwf"], leg.ask) else "PASS"
    if x.get("pcm") is not None and x.get("pwf") is not None:
        sharp["steam_pp"] = 100 * (x["pcm"] - x["pwf"])
        sharp["v1_last_shadow"] = v1_veto(x["pcm"], leg.ask) if band else None
        sharp["steam_rescue_shadow"] = sharp["v1_state"] == "VET" and sharp["steam_pp"] >= STEAM_PP
        sharp["steam_against_kept"] = sharp["v1_state"] == "PASS" and sharp["steam_pp"] <= -STEAM_PP
    inj = {"teammate_return_after_open": x.get("r_own"),
           "teammate_out_return_after_open": x.get("r_own_out"),
           "opp_return_after_open": x.get("r_opp"),
           "own_change_to_out_after_open": x.get("c_own_out"),
           "self_return_72h": x.get("self_ret")}
    row = build_shadow_row(leg, sharp, inj, y=x.get("y"), require_injury_evidence=False)
    row["set"] = x.get("set")
    return row


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="CLA-885 live/sharp leg-context prototype (shadow only)")
    ap.add_argument("--replay", help="x799_legs.jsonl extract")
    ap.add_argument("--out", help="write shadow rows here (JSONL)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        import unittest
        try:
            import test_cla885_live_sharp as t  # noqa: E402
        except ImportError:
            print("no test_cla885_live_sharp.py beside this module; see port_desk_check_cla799.md "
                  "for the edits the CLA-799 test file needs", file=sys.stderr)
            return 2
        res = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromModule(t))
        return 0 if res.wasSuccessful() else 1
    if a.replay:
        with open(a.replay) as fh:
            lines = [json.dumps(replay_row(json.loads(line)), separators=(",", ":"))
                     for line in fh if line.strip()]
        if a.out:
            with open(a.out, "w") as out:
                out.write("\n".join(lines) + ("\n" if lines else ""))
        else:
            sys.stdout.write("\n".join(lines) + ("\n" if lines else ""))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
