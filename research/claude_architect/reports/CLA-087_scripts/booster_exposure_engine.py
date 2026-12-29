"""CLA-087 prototype: cross-sport booster independence and exposure-cap engine.

STATUS: written 2026-12-26, NOT EXECUTED (the research runner refused python3).
Treat as a specification in code form. Pure functions; no network, no orders, no DB.
Golden values for a port are in the report, section 8 (tests T1-T19).

Rules implemented (report section 5):
  C0 scope (six sports), C1 *PROT on YES player props, I1-I6 independence,
  X1-X4 cluster and class caps, R/F/P-NO/P-ALL/R-YES/G caps, S1-S3 switch-players rule.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

SPORT_PREFIXES = (  # order matters: NCAAF before the generic NCAA basketball prefixes
    ("KXNCAAF", "ncaaf"), ("KXNCAAMB", "ncaab"), ("KXNCAAWB", "ncaab"), ("KXNCAAB", "ncaab"),
    ("KXNBA", "nba"), ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb"),
)
TEAM_LEVEL_MARKERS = ("TOTAL", "SPREAD", "GAME", "ML", "MARGIN", "1H", "1Q", "1P", "F5")
_EVENT_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})(?:\d{4})?([A-Z]+)$")
_MONTHS = {m: i + 1 for i, m in enumerate(
    "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


@dataclass(frozen=True)
class Config:
    stake_usd: float = 5.0
    max_boosters: int = 12
    max_per_class: int = 6            # X4, per ticket
    max_per_sport: int = 8            # X4, when another sport has >= 4 candidates
    class_slate_share: float = 0.50   # cap C
    no_rung_tickets: int = 1          # cap R (BP-87)
    no_family_tickets: int = 1        # cap F
    player_no_tickets: int = 1        # cap P-NO
    player_all_tickets: int = 2       # cap P-ALL
    yes_rung_tickets: int = 2         # cap R-YES
    game_usd_mult: float = 2.0        # cap G-$: at most 2 stakes per wave
    slate_share_floor_usd: float = 40.0
    slate_share: float = 0.25
    ask_lo: float = 0.90
    ask_hi: float = 0.96
    p_cons_cap_no: float = 0.93
    live: bool = False                # live mode keeps NCAAB blocked (CoS-037)


@dataclass
class Leg:
    ticker: str
    side: str                         # "yes" | "no"
    ask: float
    p_cons: float
    tier: str = "B90"
    player: Optional[str] = None
    team: Optional[str] = None
    teams: Optional[Tuple[str, str]] = None   # resolved by the caller from the schedule
    rung: Optional[float] = None
    role: str = "booster_no"
    cluster_key: Optional[str] = None
    vet_ok: bool = True

    @property
    def series(self) -> str:
        return self.ticker.split("-")[0]

    @property
    def stat(self) -> str:
        s = self.series
        return s[:-4] if s.endswith("PROT") else s

    @property
    def protected(self) -> bool:
        return self.series.endswith("PROT")

    @property
    def sport(self) -> Optional[str]:
        for pre, sp in SPORT_PREFIXES:
            if self.series.startswith(pre):
                return sp
        return None

    @property
    def team_level(self) -> bool:
        return self.player is None and any(m in self.stat for m in TEAM_LEVEL_MARKERS)

    @property
    def game_key(self) -> Optional[str]:
        parts = self.ticker.split("-")
        if len(parts) < 2 or self.sport is None:
            return None
        m = _EVENT_RE.match(parts[1])
        if not m:
            return None
        yy, mon, dd, letters = m.groups()
        if mon not in _MONTHS:
            return None
        day = f"20{yy}-{_MONTHS[mon]:02d}-{dd}"
        pair = "|".join(sorted(self.teams)) if self.teams else letters
        return f"{self.sport}|{day}|{pair}"

    @property
    def player_key(self) -> Optional[str]:
        if not self.player:
            return None
        name = re.sub(r"[^a-z]", "", self.player.lower())
        return f"{self.sport}|{self.team or ''}|{name}"

    @property
    def rung_key(self) -> str:
        parts = self.ticker.split("-")
        parts[0] = self.stat
        return "-".join(parts) + "|" + self.side

    @property
    def family_key(self) -> str:
        if self.player_key:
            return f"{self.player_key}|{self.stat}|{self.side}"
        return f"{self.game_key}|{self.stat}|{self.side}"

    @property
    def rung_class(self) -> str:
        band = "95-96" if self.ask >= 0.95 else "93-94" if self.ask >= 0.93 else "90-92"
        return f"{self.stat}|{self.side}|{band}"


@dataclass
class Ticket:
    ticket_id: str
    core: List[Leg]
    stake_usd: float = 5.0
    boosters: List[Leg] = field(default_factory=list)


@dataclass
class Ledger:
    """Slate-wide exposure. Rebuild from the day's placed tickets before each wave."""
    by_key: Dict[str, Set[str]] = field(default_factory=dict)      # any key -> ticket ids
    usd: Dict[str, float] = field(default_factory=dict)
    class_slots: Dict[str, int] = field(default_factory=dict)
    booster_slots: int = 0
    slate_usd: float = 0.0

    def tickets(self, key: Optional[str]) -> int:
        return len(self.by_key.get(key, ())) if key else 0

    def add(self, leg: Leg, t: Ticket, booster: bool = True) -> None:
        keys = [leg.rung_key, leg.family_key, "g:" + str(leg.game_key)]
        if leg.player_key:
            keys.append("p:" + leg.player_key)
            if leg.side == "no":
                keys.append("pno:" + leg.player_key)
        for k in keys:
            ids = self.by_key.setdefault(k, set())
            if t.ticket_id not in ids:
                ids.add(t.ticket_id)
                self.usd[k] = self.usd.get(k, 0.0) + t.stake_usd
        if booster:
            self.class_slots[leg.rung_class] = self.class_slots.get(leg.rung_class, 0) + 1
            self.booster_slots += 1


def scope_reason(leg: Leg, cfg: Config) -> Optional[str]:
    if leg.sport is None:
        return "out_of_scope_sport"                       # C0
    if cfg.live and leg.sport == "ncaab":
        return "ncaab_blocked_cos037"                     # C0, until the owner lifts it
    if leg.side == "yes" and leg.player and not leg.protected:
        return "yes_player_prop_missing_prot"             # C1
    if not leg.vet_ok:
        return "vet_failed"
    if leg.role.startswith("booster") and not (cfg.ask_lo <= leg.ask <= cfg.ask_hi):
        return "ask_out_of_band"                          # C4
    return None


def one_safer_rung_per_family(pool: Sequence[Leg]) -> List[Leg]:
    """S1: keep the safest in-band rung of each family (highest line for a NO ceiling)."""
    best: Dict[str, Leg] = {}
    for leg in pool:
        cur = best.get(leg.family_key)
        key = (leg.rung if leg.rung is not None else -math.inf, leg.ticker)
        if cur is None or key > (cur.rung if cur.rung is not None else -math.inf, cur.ticker):
            best[leg.family_key] = leg
    return list(best.values())


def order_key(leg: Leg, ledger: Ledger, cfg: Config):
    p = min(leg.p_cons, cfg.p_cons_cap_no) if leg.role == "booster_no" else leg.p_cons
    tier_rank = {"B95": 0, "B90": 1, "B80": 2}.get(leg.tier, 3)
    return (tier_rank, -round(p, 2),
            ledger.tickets("p:" + leg.player_key) if leg.player_key else 0,   # headroom first
            ledger.tickets("g:" + str(leg.game_key)), leg.ticker)


def _usd_cap(cfg: Config, ledger: Ledger, stake: float) -> float:
    cap = cfg.game_usd_mult * stake
    if ledger.slate_usd > cfg.slate_share_floor_usd:
        cap = max(cap, cfg.slate_share * ledger.slate_usd)
    return cap


def first_failure(leg: Leg, t: Ticket, chosen: Sequence[Leg], ledger: Ledger,
                  closed_players: Set[str], n_tickets: int, cfg: Config,
                  other_sport_has_depth: bool) -> Optional[str]:
    on_ticket = list(t.core) + list(chosen)
    games = {l.game_key for l in on_ticket}
    players = {l.player_key for l in on_ticket if l.player_key}
    teams_on = [x for l in on_ticket for x in (l.teams or ())]
    if leg.game_key is None or leg.game_key in games:
        return "not_independent"                                              # I1-I3, I6
    if leg.teams and any(x in teams_on for x in leg.teams):
        return "team_twice"                                                   # I4
    if leg.player_key and leg.player_key in players:
        return "player_on_ticket"                                             # I5
    if leg.cluster_key:
        same = sum(1 for l in chosen if l.cluster_key == leg.cluster_key)
        cap = 2 if leg.sport == "mlb" else 1
        if same >= cap:
            return "cluster_cap"                                              # X1-X3
    if sum(1 for l in chosen if l.rung_class == leg.rung_class) >= cfg.max_per_class:
        return "rung_class_cap"                                               # X4
    if other_sport_has_depth and sum(1 for l in chosen if l.sport == leg.sport) >= cfg.max_per_sport:
        return "sport_cap"                                                    # X4
    if leg.side == "no":
        if ledger.tickets(leg.rung_key) >= cfg.no_rung_tickets:
            return "rung_cap"                                                 # R
        if ledger.tickets(leg.family_key) >= cfg.no_family_tickets:
            return "family_cap"                                               # F
        if leg.player_key and (leg.player_key in closed_players
                               or ledger.tickets("pno:" + leg.player_key) >= cfg.player_no_tickets):
            return "player_no_cap"                                            # P-NO
    elif ledger.tickets(leg.rung_key) >= cfg.yes_rung_tickets:
        return "yes_rung_cap"                                                 # R-YES
    if leg.player_key:
        pk = "p:" + leg.player_key
        if (ledger.tickets(pk) >= cfg.player_all_tickets
                or ledger.usd.get(pk, 0.0) + t.stake_usd > _usd_cap(cfg, ledger, t.stake_usd)):
            return "player_all_cap"                                           # P-ALL
    gk = "g:" + str(leg.game_key)
    if (ledger.tickets(gk) >= math.ceil(2 * n_tickets / 3)
            or ledger.usd.get(gk, 0.0) + t.stake_usd > _usd_cap(cfg, ledger, t.stake_usd)):
        return "game_cap"                                                     # G-B, G-$
    if ledger.booster_slots >= 8 and (
            ledger.class_slots.get(leg.rung_class, 0) + 1) > cfg.class_slate_share * (ledger.booster_slots + 1):
        return "class_slate_cap"                                              # C
    opposite = leg.family_key.rsplit("|", 1)[0] + ("|yes" if leg.side == "no" else "|no")
    if ledger.tickets(opposite) > 0:
        return "contradiction"                                                # K
    return None


SWITCH_REASONS = ("rung_cap", "family_cap", "player_no_cap", "player_all_cap")


def select_boosters(cands: Iterable[Leg], tickets: Sequence[Ticket], ledger: Ledger,
                    cfg: Config = Config()) -> List[dict]:
    """Returns decision rows (report 7.3). Mutates tickets[i].boosters and the ledger."""
    decisions: List[dict] = []
    pool: List[Leg] = []
    for c in cands:
        r = scope_reason(c, cfg)
        if r:
            decisions.append({"rec": "candidate", "rung_key": c.rung_key, "in_pool": False,
                              "pool_reject_reason": r})
        else:
            pool.append(c)
    pool = one_safer_rung_per_family(pool)
    by_sport: Dict[str, int] = {}
    for c in pool:
        by_sport[c.sport] = by_sport.get(c.sport, 0) + 1
    ledger.slate_usd += sum(t.stake_usd for t in tickets)
    for t in tickets:                                   # core legs count toward exposure first
        for l in t.core:
            ledger.add(l, t, booster=False)
    closed_players: Set[str] = set()
    for t in tickets:
        pending_switch: Optional[str] = None
        for rank, c in enumerate(sorted(pool, key=lambda x: order_key(x, ledger, cfg))):
            if len(t.boosters) >= cfg.max_boosters:
                break
            depth = any(n >= 4 for sp, n in by_sport.items() if sp != c.sport)
            r = first_failure(c, t, t.boosters, ledger, closed_players, len(tickets), cfg, depth)
            decisions.append({"rec": "decision", "ticket_id": t.ticket_id, "rung_key": c.rung_key,
                              "family_key": c.family_key, "player_key": c.player_key,
                              "game_key": c.game_key, "order_rank": rank, "accepted": r is None,
                              "reason": r or "ok",
                              "switched_from": pending_switch if r is None else None})
            if r in SWITCH_REASONS:
                if c.player_key:
                    closed_players.add(c.player_key)    # S2: switch players, never another rung
                pending_switch = c.family_key
                continue
            if r:
                continue
            t.boosters.append(c)
            ledger.add(c, t)
            if c.side == "no" and c.player_key:
                closed_players.add(c.player_key)
            pending_switch = None
    return decisions


def all_hit_band(ps: Sequence[float], phi_lo: float = -0.005, phi_hi: float = 0.003) -> Tuple[float, float, float]:
    """Product and the section 2.5 band for legs from different games."""
    prod = math.prod(ps)
    s = sum(math.sqrt((1 - a) * (1 - b) / (a * b)) for i, a in enumerate(ps) for b in ps[i + 1:])
    return prod, max(0.0, prod * (1 + phi_lo * s)), min(1.0, prod * (1 + phi_hi * s))


def pair_phi(rows: Sequence[dict], cluster: str = "d", group: str = "g", z: str = "z") -> dict:
    """Section 2.1 statistic. rows: {d, g, z}. Returns same-group and different-group phi with clustered SE."""
    by_c: Dict[str, List[dict]] = {}
    for r in rows:
        by_c.setdefault(r[cluster], []).append(r)
    recs = []
    for rs in by_c.values():
        gs: Dict[str, List[float]] = {}
        for r in rs:
            gs.setdefault(r[group], []).append(r[z])
        S = sum(sum(v) for v in gs.values())
        N = sum(len(v) for v in gs.values())
        Q = sum(x * x for v in gs.values() for x in v)
        w_c = sum((sum(v) ** 2 - sum(x * x for x in v)) / 2 for v in gs.values())
        w_p = sum(len(v) * (len(v) - 1) / 2 for v in gs.values())
        recs.append((w_c, w_p, (S * S - Q) / 2 - w_c, N * (N - 1) / 2 - w_p))

    def est(ci: int, pi: int) -> Optional[dict]:
        C, P, D = sum(r[ci] for r in recs), sum(r[pi] for r in recs), len(recs)
        if P <= 0:
            return None
        rho = C / P
        var = sum((r[ci] - rho * r[pi]) ** 2 for r in recs) * (D / (D - 1) if D > 1 else 1.0)
        return {"pairs": P, "phi": rho, "se": math.sqrt(var) / P}

    return {"clusters": len(recs), "same_group": est(0, 1), "diff_group": est(2, 3)}
