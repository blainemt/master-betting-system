#!/usr/bin/env python3
"""CLA-799 live/sharp leg-context prototype (shadow only).

Pass 3 of the CLA-659 -> CLA-684 -> CLA-731 -> CLA-775 chain. It computes, from data
on disk, the features and gate logic that the parlay builder, the Dabble 16-leg
builder and the pre-bet audit can read as shadow rows (schema
``cla799.live_sharp_leg.v2``).

RESEARCH / SHADOW ONLY.
- Never places orders, never sends or accepts RFQs, never edits production code.
- Opens no SQLite database. Reads only JSON/JSONL files that the caller names.
- Never reads environment variables or credentials.
- Live admission is unchanged: R1 (``*PROT`` YES floor at 96c, pregame verified)
  is the only rule that admits a player-prop YES leg. Everything else is logged.

Pure standard library (Python 3.8+). Run ``python3 cla799_live_sharp.py --selftest``
or ``python3 -m unittest test_cla799_live_sharp`` from this directory.

Rules implemented (see the CLA-799 report for evidence):
  L1 freeze   V1 is computed once on the first two-way main-line capture of the slate.
  L2 books    V1 is NOT_EVALUATED unless that open main line has >= 2 books.
  L3 as-of    only captures polled strictly before the evaluation time; two-way only.
  L4 re-lint  any injury status change OR list removal (return) on a ticket game
              between lint and fill returns the ticket to REBUILD.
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
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "cla799.live_sharp_leg.v2"

# --- thresholds (frozen; any change is a new look in the multiple-testing ledger) ---
R1_FLOOR = 0.96            # live *PROT YES floor
BAND_LO, BAND_HI = 0.90, 0.96
V1_MARGIN = 0.03           # V1: pwf_open <= ask - 0.03
MIN_OPEN_BOOKS = 2         # L2
STEAM_PP = 2.0             # L5 logging threshold (pp)
PREGAME_GUARD_S = 300      # L6: trusted tip - 5 min
ASK_MAX_AGE_S = 60
TWIN_MAX_AGE_S = 900
INJ_POLL_MAX_AGE_S = 900   # inside the last 2 h before tip
INJ_POLL_WINDOW_S = 7200
SELF_RETURN_WINDOW_S = 72 * 3600
SNAPSHOT_TEAM_TOLERANCE = 3  # drop injury snapshots with < median - 3 teams (partial pulls)
CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
LIVE_EXCLUDED_SPORTS = {"NCAAB"}  # standing order: no NCAAB on live Kalshi tickets
DABBLE_SLIP_LEGS = 16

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


class ParamsTable:
    """Walk-forward NB dispersion and side shifts (CLA-684 ``w1_params.json``).

    Row ``D`` was fit on legs with date < D. For a slate date with no exact row,
    the latest row with D <= date is used (the Dec 27 row is the forward v2 fit).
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


@dataclass
class Leg:
    ticker: str
    side: str               # "yes" | "no"
    fam: str                # points | rebounds | assists | threes
    rung_n: int
    ask: float
    slate_date: str
    game: str
    sport: str = "NBA"
    player: Optional[str] = None
    is_player_prop: bool = True
    placement_ts: Optional[int] = None
    trusted_tip: Optional[int] = None
    ask_read_ts: Optional[int] = None
    twin_ts: Optional[int] = None
    inj_poll_ts: Optional[int] = None
    self_status: Optional[str] = None

    @property
    def is_prot(self) -> bool:
        return "PROT" in self.ticker.split("-")[0]

    @property
    def team_code(self) -> str:
        return self.ticker.split("-")[2][:3]

    @property
    def opp_code(self) -> str:
        g = self.ticker.split("-")[1]
        h1, h2 = g[7:10], g[10:13]
        return h2 if self.team_code == h1 else h1


def sharp_context(leg: Leg, captures: Iterable[Capture], now: int, params: ParamsTable) -> dict:
    """L1-L3 and L5 fields for one leg. ``captures`` hold the player-family main-line ladder."""
    rows = [c for c in captures
            if c.polled_at < now and c.two_way and c.slate_date == leg.slate_date and c.rungs]
    if not rows:
        return {"v1_state": "NOT_EVALUATED", "v1_missing": "book_open"}
    prm = params.for_date(leg.slate_date)
    first = min(rows, key=lambda c: c.polled_at)
    last = max(rows, key=lambda c: c.polled_at)
    m0, m1 = main_line(first.rungs), main_line(last.rungs)
    out = {"book_open_ts": first.polled_at, "book_open_nb": m0.n_books,
           "book_last_ts": last.polled_at, "book_last_nb": m1.n_books}
    p_open = pwf(leg.rung_n, leg.side, leg.fam, m0.n, m0.p_over, prm)
    p_last = pwf(leg.rung_n, leg.side, leg.fam, m1.n, m1.p_over, prm)
    out.update(pwf_open=p_open, pwf_last=p_last, steam_pp=100 * (p_last - p_open))
    in_band = BAND_LO <= leg.ask < BAND_HI
    if m0.n_books < MIN_OPEN_BOOKS:
        out.update(v1_state="NOT_EVALUATED", v1_missing="open_books_lt2")
    elif not in_band:
        out.update(v1_state="OUT_OF_BAND")
    else:
        out["v1_state"] = "VET" if p_open <= leg.ask - V1_MARGIN else "PASS"
    vet = out["v1_state"] == "VET"
    out["v1_last_shadow"] = (p_last <= leg.ask - V1_MARGIN) if in_band else None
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
    kind: str           # NEW_OUT | NEW_DTD | DTD_TO_OUT | OUT_TO_DTD | RETURN
    prev: Optional[str]
    ts: int             # first snapshot time that shows the event


class InjuryFeed:
    """Derived from ESPN injury snapshots ``{"timestamp", "injuries":[{displayName, injuries:[...]}]}``.

    - Re-dated notes are ignored: only status transitions between consecutive snapshots count.
    - A RETURN is a (team, player) present in snapshot k and absent in snapshots k+1 and k+2
      (persistence guard against flaky pulls).
    - Snapshots with fewer than median - 3 teams are dropped as partial pulls.
    """

    def __init__(self, snapshots: Sequence[dict]):
        snaps = []
        for s in snapshots:
            ts = _iso_to_epoch(s["timestamp"])
            entries = {}
            for t in s.get("injuries", []):
                for e in t.get("injuries", []):
                    entries[(t["displayName"], e["athlete"]["displayName"])] = e.get("status")
            snaps.append((ts, len(s.get("injuries", [])), entries))
        snaps.sort(key=lambda x: x[0])
        if snaps:
            counts = sorted(x[1] for x in snaps)
            med = counts[len(counts) // 2]
            snaps = [x for x in snaps if x[1] >= med - SNAPSHOT_TEAM_TOLERANCE]
        self.snaps = snaps
        self.events: List[InjEvent] = self._derive()

    def _derive(self) -> List[InjEvent]:
        ev: List[InjEvent] = []
        S = self.snaps
        for k in range(1, len(S)):
            prev, cur = S[k - 1][2], S[k][2]
            ts = S[k][0]
            for key, st in cur.items():
                was = prev.get(key)
                if was == st:
                    continue
                if was is None:
                    kind = "NEW_OUT" if st == "Out" else "NEW_DTD"
                elif was == "Day-To-Day" and st == "Out":
                    kind = "DTD_TO_OUT"
                elif was == "Out" and st == "Day-To-Day":
                    kind = "OUT_TO_DTD"
                else:
                    kind = "OTHER"
                ev.append(InjEvent(key[0], key[1], kind, was, ts))
        for k in range(len(S) - 1):
            a, b1 = S[k][2], S[k + 1][2]
            b2 = S[k + 2][2] if k + 2 < len(S) else b1
            for key, st in a.items():
                if st is not None and key not in b1 and key not in b2:
                    ev.append(InjEvent(key[0], key[1], "RETURN", st, S[k + 1][0]))
        return ev

    def window(self, team: Optional[str], after: int, before: int, exclude_player: Optional[str] = None,
               kinds: Optional[set] = None) -> List[InjEvent]:
        return [e for e in self.events
                if (team is None or e.team == team) and after < e.ts <= before
                and e.player != exclude_player and (kinds is None or e.kind in kinds)]

    def last_status(self, team: str, player: str, before: int) -> Optional[str]:
        st = None
        for ts, _, entries in self.snaps:
            if ts >= before:
                break
            st = entries.get((team, player))
        return st


def _iso_to_epoch(s: str) -> int:
    from datetime import datetime, timezone
    s = s[:19]
    return int(datetime.strptime(s, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp())


def injury_context(leg: Leg, feed: InjuryFeed, book_open_ts: Optional[int]) -> dict:
    own = KALSHI_TO_ESPN_NBA.get(leg.team_code)
    opp = KALSHI_TO_ESPN_NBA.get(leg.opp_code)
    if leg.trusted_tip is None or book_open_ts is None:
        return {"teammate_return_after_open": None, "teammate_out_return_after_open": None,
                "opp_return_after_open": None, "own_change_to_out_after_open": None,
                "self_return_72h": None}
    lo, hi = book_open_ts, leg.trusted_tip
    ret_own = feed.window(own, lo, hi, leg.player, {"RETURN"})
    out = {
        "teammate_return_after_open": len(ret_own),
        "teammate_out_return_after_open": sum(1 for e in ret_own if e.prev == "Out"),
        "opp_return_after_open": len(feed.window(opp, lo, hi, None, {"RETURN"})),
        "own_change_to_out_after_open": len(feed.window(own, lo, hi, leg.player, {"NEW_OUT", "DTD_TO_OUT"})),
        "self_return_72h": None,
    }
    if leg.player:
        out["self_return_72h"] = sum(1 for e in feed.events if e.player == leg.player and e.kind == "RETURN"
                                     and hi - SELF_RETURN_WINDOW_S < e.ts <= hi)
    return out


def needs_relint(ticket: Sequence[Leg], feed: InjuryFeed, lint_ts: int, now: int) -> List[str]:
    """L4 (widened in CLA-799): any status change or list removal on a ticket game since lint."""
    hits = []
    for g in sorted({l.game for l in ticket}):
        legs = [l for l in ticket if l.game == g]
        teams = {KALSHI_TO_ESPN_NBA.get(l.team_code) for l in legs} | {KALSHI_TO_ESPN_NBA.get(l.opp_code) for l in legs}
        if any(feed.window(t, lint_ts, now) for t in teams if t):
            hits.append(g)
    return hits


# ----------------------------------------------------------------------------------
# 4. Gates (live unchanged) and shadow tiers
# ----------------------------------------------------------------------------------
def pregame_verified(leg: Leg) -> bool:
    return (leg.placement_ts is not None and leg.trusted_tip is not None
            and leg.placement_ts < leg.trusted_tip - PREGAME_GUARD_S)


def gate_live(leg: Leg) -> str:
    """Live admission for player-prop legs. Only R1_PASS admits."""
    if leg.sport not in CORE_SPORTS:
        return "BLOCK_SPORT"
    if leg.sport in LIVE_EXCLUDED_SPORTS:
        return "BLOCK_NCAAB_LIVE"
    if leg.is_player_prop and leg.side == "yes" and not leg.is_prot:
        return "BLOCK_YES_PROP_NOT_PROT"
    if leg.is_player_prop and leg.side == "no":
        return "BLOCK_PLAYER_NO_CEILING"
    if leg.self_status in ("Out", "Day-To-Day"):
        return "BLOCK_SELF_STATUS"
    if leg.ask < R1_FLOOR:
        return "BLOCK_R1_floor_96c"
    if not pregame_verified(leg):
        return "V3_TIMING_UNVERIFIED"
    return "R1_PASS"


def gate_shadow(leg: Leg, v1_state: str) -> str:
    if leg.ask >= R1_FLOOR:
        return "R1"
    if leg.ask < BAND_LO:
        return "LT90_BLOCK"
    return {"VET": "V1_BLOCK", "PASS": "R2_KEPT"}.get(v1_state, "NOT_EVALUATED_L2")


def placement_staleness_ok(leg: Leg, now: int) -> Tuple[bool, List[str]]:
    bad = []
    if leg.ask_read_ts is None or now - leg.ask_read_ts > ASK_MAX_AGE_S:
        bad.append("ask_stale")
    if leg.twin_ts is not None and now - leg.twin_ts > TWIN_MAX_AGE_S:
        bad.append("twin_stale")
    if leg.trusted_tip is not None and leg.trusted_tip - now <= INJ_POLL_WINDOW_S:
        if leg.inj_poll_ts is None or now - leg.inj_poll_ts > INJ_POLL_MAX_AGE_S:
            bad.append("injury_poll_stale")
    if leg.trusted_tip is None or now >= leg.trusted_tip - PREGAME_GUARD_S:
        bad.append("not_pregame")
    return (not bad, bad)


def dabble_flag(row: dict) -> str:
    """Dabble D2 swap advice from a shadow row (Blaine builds the slip himself)."""
    if row.get("self_status") in ("Out", "Day-To-Day"):
        return "SWAP_SELF_STATUS"
    if row.get("v1_state") == "VET":
        return "SWAP_V1"
    if row.get("v1_state") == "NOT_EVALUATED" and row.get("v1_missing") == "open_books_lt2":
        return "SWAP_L2_UNEVALUATED"
    return "OK"


def build_shadow_row(leg: Leg, sharp: dict, inj: dict, y: Optional[int] = None) -> dict:
    v1_state = sharp.get("v1_state", "NOT_EVALUATED")
    row = {
        "schema": SCHEMA, "ticker": leg.ticker, "side": leg.side, "sport": leg.sport,
        "d": leg.slate_date, "g": leg.game, "fam": leg.fam, "rung_n": leg.rung_n,
        "player": leg.player, "ask_used": leg.ask,
        "book_open_ts": sharp.get("book_open_ts"), "book_open_nb": sharp.get("book_open_nb"),
        "book_last_ts": sharp.get("book_last_ts"), "book_last_nb": sharp.get("book_last_nb"),
        "pwf_open": _r4(sharp.get("pwf_open")), "pwf_last": _r4(sharp.get("pwf_last")),
        "v1_state": v1_state, "v1_missing": sharp.get("v1_missing"),
        "v1_last_shadow": sharp.get("v1_last_shadow"),
        "steam_pp": _r2(sharp.get("steam_pp")),
        "steam_rescue_shadow": sharp.get("steam_rescue_shadow"),
        "steam_rescue_status": "KILLED_OOS_CLA799",
        "steam_against_kept": sharp.get("steam_against_kept"),
        **inj,
        "self_status": leg.self_status,
        "placement_ts": leg.placement_ts, "trusted_tip": leg.trusted_tip,
        "pregame_verified": pregame_verified(leg),
        "gate_live": gate_live(leg), "gate_shadow": gate_shadow(leg, v1_state),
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
def prebet_audit(ticket_rows: Sequence[dict], protected_picks: bool, relint_games: Sequence[str] = (),
                 stale: Sequence[str] = ()) -> dict:
    """Read shadow rows for one Kalshi ticket. Returns {status, reasons}.

    status: PASS | BLOCK | REBUILD | RETRY_QUOTE. Shadow fields never turn BLOCK into PASS.
    """
    reasons = []
    if not protected_picks:
        reasons.append("protected_picks_off")
    seen = {}
    for r in ticket_rows:
        if r.get("gate_live") != "R1_PASS":
            reasons.append(f"{r['ticker']}:{r.get('gate_live')}")
        key = (r.get("player"), r.get("fam"))
        if r.get("player") and key in seen:
            reasons.append(f"{r['ticker']}:same_player_family_twice")
        seen[key] = r["ticker"]
    if reasons:
        return {"status": "BLOCK", "reasons": reasons}
    if relint_games:
        return {"status": "REBUILD", "reasons": [f"relint:{g}" for g in relint_games]}
    if stale:
        return {"status": "RETRY_QUOTE", "reasons": list(stale)}
    return {"status": "PASS", "reasons": []}


def dabble_slip_check(rows: Sequence[dict]) -> dict:
    problems = []
    if len(rows) != DABBLE_SLIP_LEGS:
        problems.append(f"slip_has_{len(rows)}_legs_needs_16")
    for r in rows:
        if r.get("sport", "NBA") not in CORE_SPORTS:
            problems.append(f"{r['ticker']}:non_core_sport")
        if r.get("dabble_flag", "OK") != "OK":
            problems.append(f"{r['ticker']}:{r['dabble_flag']}")
    keys = [(r.get("player"), r.get("fam")) for r in rows if r.get("player")]
    if len(keys) != len(set(keys)):
        problems.append("duplicate_player_family")
    return {"ok": not problems, "problems": problems}


# ----------------------------------------------------------------------------------
# 6. Replay over the CLA-799 extract (x799_legs.jsonl) -> shadow rows
# ----------------------------------------------------------------------------------
def replay_row(x: dict) -> dict:
    """Shadow row from a precomputed extract row (pwf/pcm already inverted by the jq stages)."""
    leg = Leg(ticker=x["t"], side=x["sd"], fam=x["fam"], rung_n=x["n"], ask=x["a"],
              slate_date=x["d"], game=x["g"], player=x.get("pl"),
              placement_ts=x.get("pqt"), trusted_tip=x.get("tip"))
    sharp = {"book_open_ts": x.get("osnap"), "book_open_nb": x.get("onb"),
             "book_last_nb": x.get("cnb"), "pwf_open": x.get("pwf"), "pwf_last": x.get("pcm")}
    in_band = BAND_LO <= leg.ask < BAND_HI
    if x.get("onb") is None or x.get("pwf") is None:
        sharp.update(v1_state="NOT_EVALUATED", v1_missing="book_open")
    elif x["onb"] < MIN_OPEN_BOOKS:
        sharp.update(v1_state="NOT_EVALUATED", v1_missing="open_books_lt2")
    elif not in_band:
        sharp["v1_state"] = "OUT_OF_BAND"
    else:
        sharp["v1_state"] = "VET" if x["pwf"] <= leg.ask - V1_MARGIN else "PASS"
    if x.get("pcm") is not None and x.get("pwf") is not None:
        sharp["steam_pp"] = 100 * (x["pcm"] - x["pwf"])
        sharp["v1_last_shadow"] = (x["pcm"] <= leg.ask - V1_MARGIN) if in_band else None
        sharp["steam_rescue_shadow"] = sharp["v1_state"] == "VET" and sharp["steam_pp"] >= STEAM_PP
        sharp["steam_against_kept"] = sharp["v1_state"] == "PASS" and sharp["steam_pp"] <= -STEAM_PP
    inj = {"teammate_return_after_open": x.get("r_own"),
           "teammate_out_return_after_open": x.get("r_own_out"),
           "opp_return_after_open": x.get("r_opp"),
           "own_change_to_out_after_open": x.get("c_own_out"),
           "self_return_72h": x.get("self_ret")}
    row = build_shadow_row(leg, sharp, inj, y=x.get("y"))
    row["set"] = x.get("set")
    return row


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--replay", help="x799_legs.jsonl extract")
    ap.add_argument("--out", help="write shadow rows here (JSONL)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        import unittest
        import test_cla799_live_sharp as t  # noqa: E402
        res = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromModule(t))
        return 0 if res.wasSuccessful() else 1
    if a.replay:
        out = open(a.out, "w") if a.out else sys.stdout
        with open(a.replay) as fh:
            for line in fh:
                if line.strip():
                    out.write(json.dumps(replay_row(json.loads(line)), separators=(",", ":")) + "\n")
        if a.out:
            out.close()
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
