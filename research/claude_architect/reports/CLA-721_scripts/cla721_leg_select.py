"""CLA-721 leg-selection prototype (research only, NOT executed: python3 needed approval in this runner).

Port of the jq programs in README.md (Q3 ladder builder + shadow row). The first test should
reproduce `q3_ladder_summary.jsonl` (policy D, M=100: 19 dates, mean L 49.37, kappa_mid 1.078)
and the shadow action counts in README §S1.

Never import kq, never send orders or RFQs. Input rows follow CLA-692 a692.jsonl:
  l (ticker:side), s (sport), g (game), d (date), y (result, research only), sd (yes/no),
  cl (class), a1 (ask at T_refresh), b1 (bid at T_refresh), w1 (width cents).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

FLOOR_DEFAULT = 0.90       # Blaine's probability floor, applied to the two-sided mid
ONE_SIDED_BID = 0.30       # bid below this = one-sided book -> BLOCK (CLA-692)
MAX_WIDTH_C = 4            # hard width cap for combo legs (cents)
MAX_TAU = 1.25             # spread-tax cap: ln(mid)/ln(ask)
PROT_MIN_ASK = 0.96        # G6: *PROT YES under 96c -> switch player
PROT_MAX_WIDTH_C = 2
NHL_PTS_NO_PER_TEAM = 2    # teammate NO points legs correlate (r ~0.17)


def player_key(ticker: str) -> str | None:
    parts = ticker.split(":")[0].split("-")
    return parts[2] if len(parts) >= 4 else None


def team_key(ticker: str, game: str) -> str:
    parts = ticker.split(":")[0].split("-")
    gt = parts[1][7:] if len(parts) > 1 else ""
    pk = parts[2] if len(parts) > 2 else ""
    if len(gt) == 6:
        for code in (gt[:3], gt[3:]):
            if pk.startswith(code):
                return f"{game}:{code}"
    return f"{game}:UNK"


def leg_row(r: dict, floor: float = FLOOR_DEFAULT, is_prot_yes: bool = False) -> dict:
    ask, bid = r["a1"], r["b1"]
    one_sided = bid < ONE_SIDED_BID
    mid = (ask + bid) / 2
    width_c = round(100 * (ask - bid))
    tau = None if one_sided or mid >= 1 or ask >= 1 else math.log(mid) / math.log(ask)
    yes_prop = r["sd"] == "yes" and r["cl"] == "FLOOR_YES"
    if one_sided:
        action = "BLOCK_ONESIDED"
    elif mid < floor:
        action = "DROP_MID_BELOW_FLOOR"
    elif yes_prop and not is_prot_yes:
        action = "YES_STANDARD_SERIES_LIVE_BLOCK"      # standing order: YES props must be *PROT
    elif yes_prop and ask < PROT_MIN_ASK:
        action = "FLAG_PROT_UNDER_96_SWITCH_PLAYER"
    elif yes_prop and width_c > PROT_MAX_WIDTH_C:
        action = "DROP_WIDE"
    elif not yes_prop and width_c > MAX_WIDTH_C:
        action = "DROP_WIDE"
    elif not yes_prop and tau is not None and tau > MAX_TAU:
        action = "DROP_TAU"
    else:
        action = "ELIGIBLE"
    return {
        "schema": "cla721.leg_select.v1", "leg": r["l"], "sport": r["s"], "cls": r["cl"],
        "game": r["g"], "date": r["d"], "player_key": player_key(r["l"]),
        "team_key": team_key(r["l"], r["g"]), "ask": ask, "bid": bid, "width_c": width_c,
        "one_sided": one_sided, "mid": mid, "leg_p": None if one_sided else mid,
        "floor": floor, "tau": tau, "action": action,
    }


@dataclass
class Ticket:
    legs: list = field(default_factory=list)
    log_ask: float = 0.0
    log_mid: float = 0.0
    players: set = field(default_factory=set)
    team_counts: dict = field(default_factory=dict)

    @property
    def kappa(self) -> float | None:
        return None if self.log_ask == 0 else self.log_mid / self.log_ask

    @property
    def expected_misses(self) -> float:
        return sum(1 - x["mid"] for x in self.legs)


def build_ticket(rows: list[dict], target_mult: float) -> Ticket:
    """Greedy: rank ELIGIBLE legs by (tau asc, mid desc); one leg per player; NHL NO points <= 2/team.
    Stop once product of asks <= 1/target_mult. Never drop to a tighter rung on a capped player:
    the player key blocks every other rung of that player, so the next candidate is a different player."""
    cand = [x for x in rows if x["action"] == "ELIGIBLE"]
    cand.sort(key=lambda x: (x["tau"], -x["mid"]))
    t = Ticket()
    stop = -math.log(target_mult)
    for x in cand:
        if t.log_ask <= stop:
            break
        if x["player_key"] in t.players:
            continue
        if x["sport"] == "nhl" and x["cls"] == "NO_CEIL" and t.team_counts.get(x["team_key"], 0) >= NHL_PTS_NO_PER_TEAM:
            continue
        t.legs.append(x)
        t.log_ask += math.log(x["ask"])
        t.log_mid += math.log(x["mid"])
        t.players.add(x["player_key"])
        t.team_counts[x["team_key"]] = t.team_counts.get(x["team_key"], 0) + 1
    return t


def ticket_audit(t: Ticket, target_mult: float) -> dict:
    """Pre-bet audit row (cla721.ticket_audit.v1)."""
    mult_ach = math.exp(-t.log_ask) if t.legs else 1.0
    return {
        "schema": "cla721.ticket_audit.v1", "target_mult": target_mult, "n_legs": len(t.legs),
        "mult_by_asks": mult_ach, "p_win_mid": math.exp(t.log_mid), "kappa": t.kappa,
        "expected_misses": t.expected_misses, "full": t.log_ask <= -math.log(target_mult),
        "veto": "KAPPA_OVER_1_15" if (t.kappa or 0) > 1.15 else None,
        "dup_players": len(t.legs) - len({x["player_key"] for x in t.legs}),
    }


def dabble16(rows: list[dict], per_game_cap: int = 3) -> list[dict]:
    """Dabble: fixed payout, so rank by mid only (no spread tax). Exactly 16 legs or nothing."""
    cand = [x for x in rows if not x["one_sided"] and x["sport"] != "ncaab" and x["mid"] <= 0.97]
    cand.sort(key=lambda x: -x["mid"])
    out, players, games, teams = [], set(), {}, {}
    for x in cand:
        if len(out) == 16:
            break
        if x["player_key"] in players or games.get(x["game"], 0) >= per_game_cap:
            continue
        if x["sport"] == "nhl" and x["cls"] == "NO_CEIL" and teams.get(x["team_key"], 0) >= NHL_PTS_NO_PER_TEAM:
            continue
        out.append(x)
        players.add(x["player_key"])
        games[x["game"]] = games.get(x["game"], 0) + 1
        teams[x["team_key"]] = teams.get(x["team_key"], 0) + 1
    return out if len(out) == 16 else []
