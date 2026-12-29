#!/usr/bin/env python3
"""CLA-101 ladder allocator prototype (report sections 5 and 6).

NOT EXECUTED: the research runner refuses python3. Run it and check the golden
values in README.md before any use. Research only: reads JSON, writes JSON,
imports nothing from production, opens no database and no network connection.

Usage:
  python3 ladder_allocator.py candidates.json ledger.json [--budget 20] [--replay]

candidates.json: list of {"ticker", "side", "ask", "ask_age_s", "started", "gate_ok",
                          "p_cal" (optional)}
ledger.json:     list of slate tickets already placed or planned, any placer:
                 {"ticket_id", "stake", "legs": [{"ticker", "side", "ask"}]}
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from collections import defaultdict

SPORT_PREFIX = [("KXNCAAMB", "ncaab"), ("KXNCAAF", "ncaaf"), ("KXNBA", "nba"),
                ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb")]
TEAM_MARKERS = ("SPREAD", "TOTAL", "GAME", "1H", "1Q", "2H", "F5")
RUNG_PRICE = {100: 0.0093, 250: 0.0037, 500: 0.0018, 1000: 0.0009}   # CLA-080 caps
FEE = 0.07
MAX_ASK = 0.97            # C4
MAX_ASK_AGE_S = 120       # F1
DRIFT_REFUSE = -0.03      # C5
YES_LEG_TICKETS = 2       # L2
NO_LEG_TICKETS = 1        # L1 (BP-87)
PLAYER_TICKETS = 2        # P1
LEGS_PER_PLAYER_TICKET = 2  # P2
OV_SHARE = 1.0 / 3.0      # O1
SPORT_SHARE = 0.70        # S1
SPORT_MIN_POOL_SHARE = 0.20
SHRINK = 200              # offsets: sum(hit - ask) / (n + SHRINK)
BANDS = [(0.75, 0.85), (0.85, 0.90), (0.90, 0.93), (0.93, 0.9601)]


# ---------- keys (5.1) ----------
def keys(leg: dict) -> dict | None:
    tk, side = leg["ticker"].upper(), leg["side"].lower()
    seg = tk.split("-")
    series = seg[0]
    sport = next((s for p, s in SPORT_PREFIX if series.startswith(p)), None)
    if sport is None or len(seg) < 2:
        return None                                  # C0: outside the six sports
    prot = series.endswith("PROT")
    stat = series[2:-4] if prot else series[2:]
    team_line = any(m in stat for m in TEAM_MARKERS)
    game = seg[1]
    player = "" if team_line or len(seg) < 3 else seg[2]
    fam_owner = game if team_line else player
    if side == "yes":
        cls = "yes_team" if team_line else ("yes_prot" if prot else "yes_plain")
    else:
        cls = "no_team" if team_line else "no_ceiling"
    out = dict(leg)
    out.update(ticker=tk, side=side, leg_key=f"{tk}|{side}", sport=sport, game_key=game,
               player_key=player, stat=stat, family_key=f"{fam_owner}|{stat}|{side}",
               opp_family_key=f"{fam_owner}|{stat}|{'no' if side == 'yes' else 'yes'}",
               cls=cls, w=-math.log(leg["ask"]))
    return out


# ---------- probability (F3) ----------
def fit_offsets(settled: list[dict]) -> dict:
    """settled: legs from dates strictly before the slate, each {"cls", "ask", "hit"}."""
    acc = defaultdict(lambda: [0.0, 0])
    for r in settled:
        for k in (r["cls"], band_of(r["ask"])):
            if k:
                acc[k][0] += r["hit"] - r["ask"]
                acc[k][1] += 1
    return {k: s / (n + SHRINK) for k, (s, n) in acc.items()}


def band_of(ask: float) -> str | None:
    for lo, hi in BANDS:
        if lo <= ask < hi:
            return f"band_{int(round(lo * 100))}_{int(round(hi * 100))}"
    return None


def p_hat(leg: dict, offsets: dict) -> float:
    d = min(0.0, offsets.get(leg["cls"], 0.0), offsets.get(band_of(leg["ask"]) or "", 0.0))
    p = leg["ask"] + d
    if leg.get("p_cal") is not None:
        p = min(p, leg["p_cal"])
    return max(0.01, min(p, leg["ask"]))


# ---------- exposure state ----------
class State:
    def __init__(self, ledger: list[dict]):
        self.leg_tickets = defaultdict(set)      # leg_key -> ticket ids
        self.player_tickets = defaultdict(set)   # player_key -> ticket ids
        self.player_no = set()                   # players held through a NO ceiling
        self.families = set()                    # family keys on the slate
        self.first_ask = {}                      # leg_key -> ask at first use
        self.stake = {}                          # ticket id -> dollars
        self.need = {}                           # ticket id -> log price target (L)
        self.legs = defaultdict(list)            # ticket id -> legs
        self.ov = defaultdict(float)             # frozenset(t, u) -> shared log price
        for t in ledger:
            self.stake[t["ticket_id"]] = t["stake"]
            placed = [k for k in (keys(l) for l in t["legs"]) if k]
            self.need[t["ticket_id"]] = sum(l["w"] for l in placed)
            for l in placed:
                self._add(t["ticket_id"], l)

    def _add(self, tid: str, leg: dict) -> None:
        for other in self.leg_tickets[leg["leg_key"]]:
            if other != tid:
                self.ov[frozenset((tid, other))] += leg["w"]
        self.leg_tickets[leg["leg_key"]].add(tid)
        self.first_ask.setdefault(leg["leg_key"], leg["ask"])
        self.families.add(leg["family_key"])
        self.legs[tid].append(leg)
        if leg["player_key"]:
            self.player_tickets[leg["player_key"]].add(tid)
            if leg["cls"] == "no_ceiling":
                self.player_no.add(leg["player_key"])

    def usd(self, tids) -> float:
        return sum(self.stake[t] for t in tids)

    def reason(self, leg: dict, tid: str, max_stake: float, sport_rule: bool) -> str | None:
        """None if the leg may go on ticket tid, else the cap id that refuses it."""
        lk, pk = leg["leg_key"], leg["player_key"]
        held = self.leg_tickets[lk]
        if tid in held:
            return "duplicate"
        if leg["opp_family_key"] in self.families:
            return "K1_contradiction"
        if leg["side"] == "no" and len(held) >= NO_LEG_TICKETS:
            return "L1_no_leg"
        if len(held) >= YES_LEG_TICKETS or self.usd(held) + self.stake[tid] > 2 * max_stake + 1e-9:
            return "L2_yes_leg"
        if pk:
            pt = self.player_tickets[pk]
            cap = 1 if (leg["cls"] == "no_ceiling" or pk in self.player_no) else PLAYER_TICKETS
            if tid not in pt and (len(pt) >= cap
                                  or self.usd(pt) + self.stake[tid] > 2 * max_stake + 1e-9):
                return "P1_player_cap"
            mine = [l for l in self.legs[tid] if l["player_key"] == pk]
            if mine:
                if (leg["cls"] != "yes_prot" or any(l["cls"] != "yes_prot" for l in mine)
                        or len(mine) >= LEGS_PER_PLAYER_TICKET
                        or any(l["stat"] == leg["stat"] for l in mine)):
                    return "P2_player_on_ticket"
        if sport_rule:
            s = sum(l["w"] for l in self.legs[tid] if l["sport"] == leg["sport"]) + leg["w"]
            if s > SPORT_SHARE * self.need[tid]:
                return "S1_sport"
        return None

    def overlap_ok(self, leg: dict, tid: str) -> bool:
        """O1 against every ticket that already holds the leg or would after this placement."""
        for other in self.leg_tickets[leg["leg_key"]]:
            lim = OV_SHARE * min(self.need[tid], self.need[other])
            if self.ov[frozenset((tid, other))] + leg["w"] > lim + 1e-9:
                return False
        return True


# ---------- candidate preparation ----------
def prepare(cands: list[dict], state: State, offsets: dict) -> tuple[list[dict], list[dict]]:
    skips, ok = [], []
    for raw in cands:
        leg = keys(raw)
        if leg is None:
            skips.append({"ticker": raw.get("ticker"), "reason": "C0_scope"})
            continue
        r = None
        if leg["cls"] == "yes_plain":
            r = "C1_protection"                      # YES player prop must be *PROT
        elif raw.get("started"):
            r = "C2_started"
        elif raw.get("gate_ok") is False:
            r = "C3_gate"                            # BP-87 / BP-88, evaluated upstream
        elif leg["ask"] >= MAX_ASK or raw.get("ask_age_s", 0) > MAX_ASK_AGE_S:
            r = "C4_ask"
        elif leg["ask"] - state.first_ask.get(leg["leg_key"], leg["ask"]) <= DRIFT_REFUSE:
            r = "C5_drift"
        if r:
            skips.append({"leg_key": leg["leg_key"], "reason": r})
            continue
        leg["p_hat"] = p_hat(leg, offsets)
        ok.append(leg)
    best = {}                                        # L3: safer rung = highest ask in family
    for leg in ok:
        cur = best.get(leg["family_key"])
        if cur is None or (leg["ask"], leg["leg_key"]) > (cur["ask"], cur["leg_key"]):
            best[leg["family_key"]] = leg
    for leg in ok:
        if best[leg["family_key"]] is not leg:
            skips.append({"leg_key": leg["leg_key"], "reason": "L3_family"})
    return list(best.values()), skips


# ---------- fill (6.3) ----------
def fill(active: list[int], targets: dict, cands: list[dict], ledger: list[dict],
         stake: float, wave_id: str, sport_rule: bool):
    st = State(ledger)
    tids = {r: f"{wave_id}_{r}" for r in active}
    for r in active:
        st.stake[tids[r]] = stake
        st.need[tids[r]] = -math.log(targets[r])
    max_stake = stake                    # L2/P1 dollars: 2 x the wave's own stake, not a manual ticket's
    got = {tids[r]: 0.0 for r in active}
    short, skips, seen = set(), [], set()

    def frac(tid):
        return (st.need[tid] - got[tid]) / st.need[tid]

    def open_tickets():
        o = [tids[r] for r in active if got[tids[r]] < st.need[tids[r]] and tids[r] not in short]
        return sorted(o, key=lambda t: (-frac(t), active.index(int(t.rsplit("_", 1)[1]))))

    def order_key(leg, tid):
        sport_nats = sum(l["w"] for l in st.legs[tid] if l["sport"] == leg["sport"])
        return (-round(leg["p_hat"], 2), len(st.player_tickets[leg["player_key"]]),
                len({t for l_ in st.legs.values() for l in l_ if l["game_key"] == leg["game_key"]
                     for t in st.leg_tickets[l["leg_key"]]}),
                sport_nats, leg["leg_key"])

    while True:
        op = open_tickets()
        if not op:
            break
        t1 = op[0]
        pick = None
        for leg in sorted(cands, key=lambda l: order_key(l, t1)):
            r = st.reason(leg, t1, max_stake, sport_rule)
            if r is None and st.overlap_ok(leg, t1):
                pick = leg
                break
            r = r or "O1_overlap"
            if r != "duplicate" and (t1, leg["leg_key"]) not in seen:
                seen.add((t1, leg["leg_key"]))
                skips.append({"ticket_id": t1, "leg_key": leg["leg_key"], "reason": r})
        if pick is None:
            short.add(t1)
            skips.append({"ticket_id": t1, "reason": "no_switch_candidate"})
            continue
        st._add(t1, pick)
        got[t1] += pick["w"]
        if pick["side"] == "yes":
            for t2 in op[1:]:
                if st.reason(pick, t2, max_stake, sport_rule) is None and st.overlap_ok(pick, t2):
                    st._add(t2, pick)
                    got[t2] += pick["w"]
                    break
    full = all(got[tids[r]] >= st.need[tids[r]] for r in active)
    return st, tids, full, skips


def sport_rule_active(cands: list[dict]) -> bool:
    by = defaultdict(float)
    for c in cands:
        by[c["sport"]] += c["w"]
    tot = sum(by.values()) or 1.0
    return sum(1 for v in by.values() if v / tot >= SPORT_MIN_POOL_SHARE) >= 2


# ---------- reporting ----------
def contracts(stake: float, price: float) -> float:
    all_in = math.ceil(price * (1 + FEE * (1 - price)) * 10000 - 1e-9) / 10000
    return math.floor(stake / all_in * 100) / 100


def p_any(ticket_legs: list[list[dict]], field: str = "p_hat") -> float:
    """Inclusion-exclusion over tickets; legs independent, shared legs identical."""
    total = 0.0
    for n in range(1, len(ticket_legs) + 1):
        for combo in itertools.combinations(ticket_legs, n):
            union = {l["leg_key"]: l[field] for legs in combo for l in legs}
            total += (-1) ** (n + 1) * math.exp(sum(math.log(p) for p in union.values()))
    return total


def allocate_wave(cands_raw, ledger, budget=20.0, rungs=(100, 250, 500, 1000),
                  targets=None, offsets=None, wave_id="WAVE", replay=False):
    targets = targets or RUNG_PRICE
    offsets = offsets or {}
    cands, skips = prepare(cands_raw, State(ledger), offsets)
    stake = budget / len(rungs)
    rule = (not replay) and sport_rule_active(cands)
    tries = [len(rungs)] if replay else range(len(rungs), 0, -1)
    for n in tries:
        active = list(rungs[:n])
        st, tids, full, fskips = fill(active, targets, cands, ledger, stake, wave_id, rule)
        if full or replay:
            tl = [st.legs[tids[r]] for r in active]
            pairs = [frozenset(p) for p in itertools.combinations(tids.values(), 2)]
            return {
                "rungs_built": active if full else [], "all_at_target": full,
                "unspent_usd": round(budget - n * stake, 2) if full else budget,
                "p_any": p_any(tl), "p_any_at_ask": p_any(tl, "ask"),
                "sum_q": sum(math.exp(sum(math.log(l["p_hat"]) for l in legs)) for legs in tl),
                "max_k_leg": max((len(v) for v in st.leg_tickets.values()), default=0),
                "max_usd_leg": max((st.usd(v) for v in st.leg_tickets.values()), default=0.0),
                "max_k_player": max((len(v) for v in st.player_tickets.values()), default=0),
                "max_ov_share": max((st.ov[p] / min(st.need[a] for a in p) for p in pairs),
                                    default=0.0),
                "tickets": [{"ticket_id": tids[r], "rung": r, "stake_usd": stake,
                             "contracts": contracts(stake, targets[r]),
                             "n_legs": len(st.legs[tids[r]]),
                             "ask_product": math.exp(-sum(l["w"] for l in st.legs[tids[r]])),
                             "protected_picks": True,
                             "legs": [l["leg_key"] for l in st.legs[tids[r]]]} for r in active],
                "skips": skips + fskips,
            }
    return {"rungs_built": [], "all_at_target": False, "unspent_usd": budget,
            "reason_short": "capacity", "tickets": [], "skips": skips}


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    budget = float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 20.0
    with open(args[0]) as f:
        candidates = json.load(f)
    with open(args[1]) as f:
        slate_ledger = json.load(f)
    json.dump(allocate_wave(candidates, slate_ledger, budget, replay="--replay" in sys.argv),
              sys.stdout, indent=1)
