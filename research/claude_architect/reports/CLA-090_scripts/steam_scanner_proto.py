#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CLA-090 steam scanner prototype: replay detector, live window detector,
leg signal builder for the pre-bet audit, credit governor.

STATUS: written but NOT executed in the authoring run (the research runner
refused python3). The reference results in the CLA-090 report were produced
with jq programs that implement the same rules (README.md, programs P1-P3).
First acceptance test, to be run by the owner from the repo root:

    python3 research/claude_architect/reports/CLA-090_scripts/steam_scanner_proto.py replay-probe \
        "data/odds_api_historical/_probes/probes/open_2026-12-20T12:09:00Z.json" \
        "data/odds_api_historical/_probes/probes/open_2026-12-20T18:09:00Z.json" \
        "data/odds_api_historical/_probes/probes/open_2026-12-20T22:09:00Z.json" \
        data/odds_api_historical/_probes/probe_nba_event.json \
      | diff - research/claude_architect/reports/CLA-090_scripts/expected_events.tsv

An empty diff means the Python detector reproduces the jq reference (13 events).

Safety envelope: standard library only (pyarrow is imported lazily by the
optional parquet loader). No network client, no sqlite3, no import from placer,
gate or RFQ code, and no environment variable is read. It reads the JSON or
parquet files named on the command line and writes to stdout.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

# --------------------------------------------------------------------------
# 1. Constants (report section 2)
# --------------------------------------------------------------------------

# One billing group of ten named books. Keys are Odds API bookmaker keys.
BOOKS = ("pinnacle", "circasports", "betonlineag", "lowvig", "draftkings",
         "fanduel", "betmgm", "williamhill_us", "betrivers", "fanatics")

# Books that share an operator count once in a quorum.
FAMILY = {"betonlineag": "betonline", "lowvig": "betonline",
          "circasports": "circa", "williamhill_us": "caesars"}
SHARP_FAMILIES = frozenset({"pinnacle", "circa", "betonline"})

SPORT_KEY = {"nba": "basketball_nba", "nfl": "americanfootball_nfl",
             "nhl": "icehockey_nhl", "ncaab": "basketball_ncaab",
             "ncaaf": "americanfootball_ncaaf", "mlb": "baseball_mlb"}
CORE_SPORTS = tuple(SPORT_KEY)          # nothing outside these six is ever polled

# Probability per unit of line, used to restate a quote at the reference line.
# Prop slopes are the values used in the jq reference run; game-line slopes are
# 1 / (sigma * sqrt(2 pi)) with the sigma shown, defaults to be replaced by the
# book's own ladder wherever bundle B is on hand.
SLOPE = {
    "player_points": 0.053, "player_rebounds": 0.125,
    "player_assists": 0.16, "player_threes": 0.30,
}
GAME_SLOPE = {  # (spread per point, total per point)
    "nba": (0.033, 0.021), "nfl": (0.030, 0.030), "ncaab": (0.036, 0.023),
    "ncaaf": (0.025, 0.023), "nhl": (0.16, 0.11), "mlb": (0.12, 0.09),
}


@dataclass(frozen=True)
class SteamCfg:
    theta_book: float            # per-family move that counts, in probability
    window_s: int                # speed: the move must complete inside this window
    k_quorum: int = 3            # families moving the same way
    k_any: Optional[int] = None  # families of any tier that replace the sharp mover
    max_opposing: int = 1
    min_fresh: int = 4
    cons_min: float = 0.020      # move of the median over all fresh families


CFG = {
    "featured": SteamCfg(theta_book=0.010, window_s=300),
    "prop": SteamCfg(theta_book=0.015, window_s=600, k_any=4),
}
SEVERITY = ((0.060, "S3"), (0.035, "S2"), (0.0, "S1"))

# Leg-level thresholds, in probability of OUR side at the leg's own rung.
LEG_WARN = 0.020
LEG_BLOCK_BOOK = 0.040
LEG_BLOCK_VENUE = 0.050
BETA_VENUE = 1.00     # walk-forward pass-through of a Kalshi mid move (report 1.3)
BETA_BOOK = 0.85      # walk-forward pass-through of a multi-book move (report 1.6)
STALE_ABSORB = 0.5    # venue absorbed under half of the book move => stale venue price
MAX_QUOTE_AGE_S = {"hot": 120.0, "active": 300.0}
LEVEL_OK_BASIS = frozenset({"ladder_direct", "ladder_interp", "featured_exact"})

# Cadence in seconds by tier (report section 2.2).
FEATURED_CADENCE = {"hot": 30, "active": 60, "idle": 300}
PILOT_FEATURED_CADENCE = {"hot": 60, "active": 60, "idle": 300}

# --------------------------------------------------------------------------
# 2. Small numeric helpers
# --------------------------------------------------------------------------


def american_to_prob(a: float) -> float:
    return (-a) / ((-a) + 100.0) if a < 0 else 100.0 / (a + 100.0)


def decimal_to_prob(d: float) -> float:
    return 1.0 / d


def price_to_prob(price: float, fmt: str) -> float:
    return american_to_prob(price) if fmt == "american" else decimal_to_prob(price)


def median(vals: Sequence[float]) -> Optional[float]:
    v = sorted(vals)
    n = len(v)
    if n == 0:
        return None
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2.0


def r4(x: float) -> float:
    """Round half away from zero to 4 places, as jq's round does."""
    return math.copysign(math.floor(abs(x) * 10000.0 + 0.5), x) / 10000.0


def clip(p: float, lo: float = 0.01, hi: float = 0.99) -> float:
    return lo if p < lo else hi if p > hi else p


def family(book: str) -> str:
    return FAMILY.get(book, book)


def severity(abs_cons: float) -> str:
    for cut, name in SEVERITY:
        if abs_cons >= cut:
            return name
    return "S1"


def fmt_cell(x: Any) -> str:
    if isinstance(x, bool):
        return "true" if x else "false"
    if x is None:
        return "na"
    if isinstance(x, float):
        return str(int(x)) if x == int(x) else repr(x)
    return str(x)


# --------------------------------------------------------------------------
# 3. Normalisation
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Quote:
    key: str        # "<market>|<participant>"
    book: str
    family: str
    market: str
    line: float
    p: float        # proportional no-vig probability of Over / named side
    hold: float


def prop_quotes_from_event_json(blob: Mapping[str, Any], fmt: str = "american") -> List[Quote]:
    """Two-sided main-line player props from one historical event-odds response."""
    out: List[Quote] = []
    for bk in blob["data"]["bookmakers"]:
        b = bk["key"]
        for mk in bk.get("markets", []):
            m = mk["key"]
            if not m.startswith("player_") or m.endswith("_alternate") or m not in SLOPE:
                continue
            by_desc: Dict[Any, List[Mapping[str, Any]]] = defaultdict(list)
            for o in mk.get("outcomes", []):
                by_desc[o.get("description")].append(o)
            for desc, outs in by_desc.items():
                if len(outs) != 2:
                    continue
                over = next((o for o in outs if o.get("name") == "Over"), None)
                under = next((o for o in outs if o.get("name") == "Under"), None)
                if over is None or under is None or over.get("point") != under.get("point"):
                    continue
                io = price_to_prob(float(over["price"]), fmt)
                iu = price_to_prob(float(under["price"]), fmt)
                out.append(Quote(key="%s|%s" % (m, desc), book=b, family=family(b), market=m,
                                 line=float(over["point"]), p=io / (io + iu), hold=io + iu - 1.0))
    return out


def game_slopes(sport: str) -> Dict[str, float]:
    sp_slope, tot_slope = GAME_SLOPE[sport]
    return {"h2h": 0.0, "spreads": sp_slope, "totals": tot_slope}


def featured_rows_from_parquet(root: str, sport: str) -> List[Dict[str, Any]]:
    """Optional loader for data/odds_api_historical/game_snapshots (not run here).

    Columns per research/odds_api_backfill/README.md. Rows after the event's
    commence_time are dropped (snapshots include games in play)."""
    import pyarrow.dataset as ds  # lazy: keeps the default path stdlib-only

    d = ds.dataset(str(Path(root) / "game_snapshots" / ("sport=%s" % sport)), format="parquet")
    cols = ["snapshot_ts", "event_id", "commence_time", "home_team", "away_team",
            "bookmaker", "book_last_update", "market", "outcome", "point", "price"]
    t = d.to_table(columns=cols, filter=ds.field("market").isin(["h2h", "spreads", "totals"]))
    return [r for r in t.to_pylist() if r["snapshot_ts"] < r["commence_time"]]


def featured_quotes(rows: Sequence[Mapping[str, Any]], sport: str,
                    fmt: str = "american") -> Dict[Tuple[str, str], List[Quote]]:
    """Group featured rows into {(snapshot_ts, event_id): [Quote]} at the home / Over side.

    Pass slopes=game_slopes(sport) to detect_interval for these quotes."""
    if sport not in CORE_SPORTS:
        raise ValueError("sport outside the six core sports: %r" % (sport,))
    cell: Dict[Tuple[str, str, str, str], Dict[str, Tuple[float, Optional[float]]]] = defaultdict(dict)
    home: Dict[str, str] = {}
    for r in rows:
        home[r["event_id"]] = r["home_team"]
        cell[(r["snapshot_ts"], r["event_id"], r["bookmaker"], r["market"])][r["outcome"]] = (
            price_to_prob(float(r["price"]), fmt), r.get("point"))
    out: Dict[Tuple[str, str], List[Quote]] = defaultdict(list)
    for (ts, ev, book, market), sides in cell.items():
        if len(sides) != 2:
            continue
        pick = "Over" if market == "totals" else home[ev]
        if pick not in sides:
            continue
        (ip, pt), (iq, _) = sides[pick], next(v for k, v in sides.items() if k != pick)
        line = float(pt) if pt is not None else 0.0
        out[(ts, ev)].append(Quote(key="%s|%s" % (market, pick), book=book, family=family(book),
                                   market=market, line=line, p=ip / (ip + iq), hold=ip + iq - 1.0))
    return out


# --------------------------------------------------------------------------
# 4. Detector
# --------------------------------------------------------------------------


@dataclass
class SteamEvent:
    interval: int
    t_detected: str
    key: str
    ref_line: float
    n_fresh: int
    n_side: int
    n_opp: int
    sharp_mover: bool
    cons_before: float
    cons_move: float
    severity: str
    laggards: str
    retention: Optional[float]

    def row(self) -> List[Any]:
        return [self.interval, self.t_detected, self.key, self.ref_line, self.n_fresh, self.n_side,
                self.n_opp, self.sharp_mover, r4(self.cons_before), r4(self.cons_move), self.severity,
                self.laggards, r4(self.retention) if self.retention is not None else None]


def detect_interval(q0: Sequence[Quote], q1: Sequence[Quote], cfg: SteamCfg, interval: int = 0,
                    t_detected: str = "", final: Optional[Sequence[Quote]] = None,
                    slopes: Optional[Mapping[str, float]] = None) -> List[SteamEvent]:
    """Replay rule between two snapshots. Pure function of its inputs.

    Every quote is restated at the reference line L0 (median line at the first
    snapshot); one representative per family (largest absolute move); quorum,
    opposing cap, sharp-or-any-k, and a consensus move over all fresh families."""
    by_key: Dict[str, List[Quote]] = defaultdict(list)
    for q in q0:
        by_key[q.key].append(q)
    nxt: Dict[Tuple[str, str], Quote] = {}
    for q in q1:
        nxt.setdefault((q.key, q.book), q)
    events: List[SteamEvent] = []
    for key in sorted(by_key):
        g0 = by_key[key]
        slope = (slopes if slopes is not None else SLOPE)[g0[0].market]
        l0 = median([q.line for q in g0])
        fam: Dict[str, Tuple[str, float, float, float]] = {}
        for a in g0:
            n = nxt.get((key, a.book))
            if n is None:
                continue
            v0 = a.p + slope * (a.line - l0)
            v1 = n.p + slope * (n.line - l0)
            cur = fam.get(a.family)
            if cur is None or abs(v1 - v0) >= abs(cur[3]):
                fam[a.family] = (a.book, v0, v1, v1 - v0)
        reps = [fam[f] for f in sorted(fam)]
        if len(reps) < cfg.min_fresh:
            continue
        up = [f for f in sorted(fam) if fam[f][3] >= cfg.theta_book]
        dn = [f for f in sorted(fam) if fam[f][3] <= -cfg.theta_book]
        side, opp, direction = (up, dn, 1.0) if len(up) >= len(dn) else (dn, up, -1.0)
        c0 = median([r[1] for r in reps])
        c1 = median([r[2] for r in reps])
        cons = c1 - c0
        sharp_ok = any(f in SHARP_FAMILIES for f in side)
        quorum = (len(side) >= cfg.k_quorum and len(opp) <= cfg.max_opposing and
                  (sharp_ok or (cfg.k_any is not None and len(side) >= cfg.k_any)))
        if not (quorum and abs(cons) >= cfg.cons_min and cons * direction > 0):
            continue
        retention = None
        if final is not None:
            vals = [q.p + slope * (q.line - l0) for q in final if q.key == key]
            cf = median(vals)
            if cf is not None:
                retention = (cf - c0) / (c1 - c0)
        lag = ",".join(fam[f][0] for f in sorted(fam) if fam[f][3] * direction < cfg.theta_book / 2.0)
        events.append(SteamEvent(interval, t_detected, key, l0, len(reps), len(side), len(opp), sharp_ok,
                                 c0, cons, severity(abs(cons)), lag, retention))
    return events


@dataclass
class Tick:
    received_ts: float
    provider_ts: float
    q: float            # fair probability restated at the reference line
    state: str = "open"  # open | missing | suspended


def detect_window(series: Mapping[str, Sequence[Tick]], now: float, cfg: SteamCfg,
                  max_age_s: float = 120.0) -> Optional[Dict[str, Any]]:
    """Live rule for one (event, market, participant). series: book -> ticks, oldest first.

    Baseline = the quote in force when the window opened (last open tick at or
    before now - window), else the first open tick inside the window (late
    listing or reopen). With change-only storage the CLA-052 sketch ("earliest
    quote inside the window") misses a move whose only tick is the move itself."""
    start = now - cfg.window_s
    fam: Dict[str, Tuple[str, float, float, float, float]] = {}
    for book, ticks in series.items():
        if not ticks:
            continue
        cur = ticks[-1]
        if cur.state != "open" or now - cur.provider_ts > max_age_s:
            continue
        base: Optional[Tick] = None
        for t in ticks:
            if t.state != "open":
                base = None                 # a gap resets the baseline
            elif t.received_ts <= start or base is None:
                base = t
        if base is None or base is cur:
            continue
        d = cur.q - base.q
        f = family(book)
        if f not in fam or abs(d) >= abs(fam[f][3]):
            fam[f] = (book, base.q, cur.q, d, cur.provider_ts)
    if len(fam) < cfg.min_fresh:
        return None
    up = [f for f in fam if fam[f][3] >= cfg.theta_book]
    dn = [f for f in fam if fam[f][3] <= -cfg.theta_book]
    side, opp, direction = (up, dn, 1.0) if len(up) >= len(dn) else (dn, up, -1.0)
    c0 = median([v[1] for v in fam.values()])
    c1 = median([v[2] for v in fam.values()])
    cons = c1 - c0
    sharp_ok = any(f in SHARP_FAMILIES for f in side)
    quorum = (len(side) >= cfg.k_quorum and len(opp) <= cfg.max_opposing and
              (sharp_ok or (cfg.k_any is not None and len(side) >= cfg.k_any)))
    if not (quorum and abs(cons) >= cfg.cons_min and cons * direction > 0):
        return None
    return {"cons_before": c0, "cons_move": cons, "severity": severity(abs(cons)),
            "families_fresh": len(fam), "moved_with": sorted(side), "moved_against": sorted(opp),
            "sharp_mover": sharp_ok, "t_first_move": min(fam[f][4] for f in side),
            "laggards": sorted(fam[f][0] for f in fam if fam[f][3] * direction < cfg.theta_book / 2.0)}


# --------------------------------------------------------------------------
# 5. Leg signal for the pre-bet audit (report sections 2.4-2.7 and 3)
# --------------------------------------------------------------------------


@dataclass
class LegRef:
    """Frozen when the leg enters the candidate universe or a draft ticket."""
    leg_key: str                 # "<ticker>|<side>" (the audit's sharp_lookup key) or a Dabble key
    venue: str                   # kalshi | dabble
    sport: str
    ref_ts: float
    p_ticket: float              # calibrated probability the ticket carries for our side
    p_book_ref: Optional[float]  # consensus fair probability of our side at the leg's rung
    venue_ref: Optional[float]   # Kalshi mid of our side; Dabble: no-vig probability of the posted price
    is_prot: bool = False
    is_yes_player_prop: bool = False


def leg_signal(ref: LegRef, now_ts: float, p_book_now: Optional[float], venue_now: Optional[float],
               quote_age_s: Optional[float], n_families: int, basis: str,
               venue_polls_confirming: int = 1, hot: bool = True) -> Dict[str, Any]:
    """All probabilities are for OUR side. Negative moves are moves against us."""
    max_age = MAX_QUOTE_AGE_S["hot" if hot else "active"]
    out: Dict[str, Any] = {
        "schema": "cla090_prebet_signal_v1", "paper_only": True, "leg_key": ref.leg_key,
        "venue": ref.venue, "sport": ref.sport, "ref_ts": ref.ref_ts, "as_of_ts": now_ts,
        "p_ticket": ref.p_ticket, "p_book_ref": ref.p_book_ref, "p_book_now": p_book_now,
        "venue_ref": ref.venue_ref, "venue_now": venue_now, "basis": basis,
        "n_families": n_families, "quote_age_s": quote_age_s, "flags": [], "status": "UNVERIFIED",
        "is_prot": ref.is_prot,
    }
    if ref.sport not in CORE_SPORTS:
        out["flags"].append("NON_CORE_SPORT")
        return out
    fresh = quote_age_s is not None and quote_age_s <= max_age and n_families >= 4
    dp_book = (p_book_now - ref.p_book_ref) if (fresh and p_book_now is not None and
                                                ref.p_book_ref is not None) else None
    dp_venue = (venue_now - ref.venue_ref) if (venue_now is not None and
                                               ref.venue_ref is not None) else None
    confirmed_venue = dp_venue is not None and (
        venue_polls_confirming >= 2 or (dp_book is not None and dp_book <= -0.010))
    out.update(dp_book=dp_book, dp_venue=dp_venue, venue_move_confirmed=confirmed_venue)
    if dp_book is None and dp_venue is None:
        out["flags"].append("NO_FRESH_QUOTE")
        return out
    status = "PASS"
    if dp_book is not None and dp_book <= -LEG_WARN:
        out["flags"].append("SHARP_MOVED_AGAINST")
        status = "BLOCK" if dp_book <= -LEG_BLOCK_BOOK else "FLAG"
        absorbed = (dp_venue / dp_book) if dp_venue is not None else 0.0
        out["absorbed_share"] = absorbed
        if absorbed < STALE_ABSORB:
            out["flags"].append("STALE_VENUE_PRICE")
    if dp_venue is not None and dp_venue <= -LEG_WARN and confirmed_venue:
        out["flags"].append("VENUE_MOVED_AGAINST")
        if dp_venue <= -LEG_BLOCK_VENUE:
            status = "BLOCK"
        elif status == "PASS":
            status = "FLAG"
    adj = [0.0]
    if dp_book is not None:
        adj.append(BETA_BOOK * dp_book)
    if confirmed_venue:
        adj.append(BETA_VENUE * dp_venue)
    p_adj = clip(ref.p_ticket + min(adj))        # most adverse confirmed move; rises are not credited
    if dp_book is None and status == "PASS":
        # A venue quote alone can raise FLAG or BLOCK; it can never earn PASS.
        status = "UNVERIFIED"
        out["flags"].append("NO_FRESH_QUOTE")
    out.update(status=status, p_adj=p_adj, dln_p=math.log(p_adj / ref.p_ticket))
    if p_book_now is not None and fresh and basis in LEVEL_OK_BASIS:
        # The one field the audit reads today. A model_transfer level is withheld so an
        # uncertain level never reaches the audit's 7 pp disagreement block.
        out["sharp_no_vig_p"] = p_book_now
    if status == "BLOCK":
        # Standing rules: never drop to a tighter rung of the same player; a Dabble slip
        # stays at exactly 16 legs; a YES player prop is replaced by another *PROT market.
        out["replace_hint"] = {"rule": "different_player_same_rung_class",
                               "keep_prot": bool(ref.is_prot or ref.is_yes_player_prop),
                               "dabble_keep_16": ref.venue == "dabble"}
    return out


def build_sharp_lookup(signals: Sequence[Mapping[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """File the audit can take as sharp_lookup: stale or thin entries are left out
    so the audit reports UNVERIFIED instead of passing on an old number."""
    out: Dict[str, Dict[str, Any]] = {}
    for s in signals:
        if s.get("sharp_no_vig_p") is None:
            continue
        out[s["leg_key"]] = {k: s.get(k) for k in (
            "sharp_no_vig_p", "p_book_ref", "dp_book", "dp_venue", "p_adj", "status", "flags",
            "basis", "n_families", "quote_age_s", "as_of_ts")}
    return out


def ticket_rollup(signals: Sequence[Mapping[str, Any]], n_legs_total: int) -> Dict[str, Any]:
    mapped = [s for s in signals if s.get("dln_p") is not None]
    dln = sum(s["dln_p"] for s in mapped)
    return {"legs_total": n_legs_total, "legs_mapped": len(mapped),
            "coverage": (len(mapped) / n_legs_total) if n_legs_total else 0.0,
            "dln_p": dln, "win_prob_ratio": math.exp(dln),
            "blocked": [s["leg_key"] for s in signals if s.get("status") == "BLOCK"],
            "flagged": [s["leg_key"] for s in signals if s.get("status") == "FLAG"],
            "dabble_leg_count_ok": None if not signals or signals[0].get("venue") != "dabble"
            else n_legs_total == 16}


# --------------------------------------------------------------------------
# 6. Credit governor with the backfill interlock (report section 2.3)
# --------------------------------------------------------------------------


@dataclass
class Governor:
    cycle_cap: int                    # 1_000_000 in cycle 1, 2_000_000 afterwards
    harvester_floor: int = 1_500_000
    margin: int = 100_000
    spent: int = 0

    @staticmethod
    def backfill_reserve(manifest: Optional[Mapping[str, Any]]) -> int:
        if manifest and manifest.get("status") == "running":
            return max(0, int(manifest.get("max_spend", 0)) - int(manifest.get("credits_spent_by_harvester", 0)))
        return 0

    def allow(self, cost: int, tier: str, api_remaining: int, manifest: Optional[Mapping[str, Any]],
              day_allowance_left: int) -> Tuple[bool, str]:
        if self.spent + cost > self.cycle_cap:
            return False, "cycle_cap"
        if tier == "featured":                      # 3 credits a call; shed only at the hard halt
            ok = api_remaining - cost >= 250_000
            return ok, ("ok" if ok else "hard_halt")
        if cost > day_allowance_left:
            return False, "daily_allowance"
        need = self.harvester_floor + self.backfill_reserve(manifest) + self.margin
        if api_remaining - cost < need:
            return False, "backfill_interlock"
        return True, "ok"

    def reconcile(self, billed: int) -> None:
        self.spent += int(billed)                   # billed = x-requests-last from the response


# --------------------------------------------------------------------------
# 7. CLI
# --------------------------------------------------------------------------


def cmd_replay_probe(paths: Sequence[str]) -> int:
    blobs = [json.loads(Path(p).read_text(encoding="utf-8")) for p in paths]
    quotes = [prop_quotes_from_event_json(b) for b in blobs]
    stamps = [b.get("timestamp", "") for b in blobs]
    cfg = SteamCfg(theta_book=0.015, window_s=0, k_any=4)    # the reference run's settings
    last = len(quotes) - 1
    for i in range(last):
        final = quotes[last] if i + 1 < last else None
        for ev in detect_interval(quotes[i], quotes[i + 1], cfg, i, stamps[i + 1], final):
            row = ev.row()
            if final is None:
                row[-1] = None
            sys.stdout.write("\t".join(fmt_cell(c) for c in row) + "\n")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-090 steam scanner prototype (files only, no network)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    rp = sub.add_parser("replay-probe", help="run the quorum rule over consecutive event-odds JSON snapshots")
    rp.add_argument("paths", nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "replay-probe":
        return cmd_replay_probe(a.paths)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
