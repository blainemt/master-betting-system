#!/usr/bin/env python3
"""CLA-810 leg-selection rules prototype (research only; NOT executed in the parallel runner).

Standard library only. Reads JSON/JSONL leg lists; never touches SQLite, the network,
fast_parlay_placer.py or prewarm_pool.py. It never changes p_leg (the tight mid).

Rules implemented (see the CLA-810 report, section 11):
  vetoes V1-V5, caps C1 / C3 / C-TOT / C-WAVE (with the X810-1 switch),
  reach check V6 (ln_reach vs ln(M)), Dabble 16 builder (one per player, <= 3 per game, C3),
  shadow rows cla810.leg_rules_shadow.v1.

Leg dict keys used: ticker, side, sport, cls, ask, mid, width, model_p, game_id,
  player_key, team_side, kind ("player" | "team" | "total" | "spread").
"""
import json
import math
import re
import sys

SCHEMA_LEG = "cla810.leg_rules_shadow.v1"
LIVE_SPORTS = {"nba", "nfl", "nhl", "ncaaf", "mlb"}          # NCAAB excluded (V1)
CORE_SPORTS = LIVE_SPORTS | {"ncaab"}
TOKEN_RE = re.compile(r"-(26[A-Z]{3}\d{2})")
HOLDOUT_OK = re.compile(r"^26DEC(0[1-9]|1[0-9]|2[0-6])$")


def date_token(ticker):
    m = TOKEN_RE.search(ticker or "")
    return m.group(1) if m else None


def pre_holdout(leg):
    """Research replays only: drop Dec 27+ tickers (sealed holdout)."""
    tok = date_token(leg.get("ticker"))
    return bool(tok and HOLDOUT_OK.match(tok))


def p_leg(leg):
    """I1: tight mid (width <= 0.05), else ask. Never offset."""
    mid, width = leg.get("mid"), leg.get("width")
    if mid is not None and width is not None and width <= 0.05 + 1e-9:
        return mid
    return leg.get("ask")


def veto(leg, floor=0.85, min_price=0.80, max_price=0.99):
    """Return a V-code or None. Kalshi live rules."""
    sport = (leg.get("sport") or "").lower()
    cls = leg.get("cls")
    ask = leg.get("ask")
    width = leg.get("width")
    p = p_leg(leg)
    if sport not in CORE_SPORTS:
        return "V0_non_core"
    if sport == "ncaab":
        return "V1_ncaab"
    if cls == "pyes":
        return "V2_unprotected_yes"
    if cls == "protlo" or (cls == "prot96" and (ask is None or ask < 0.96)):
        return "V3_prot_under_96"
    if cls == "pno":
        return "V4_player_no_ceiling"
    if ask is None or p is None:
        return "V5_no_quote"
    if width is not None and width > 0.08 + 1e-9:
        return "V5_wide"
    if ask < min_price or ask > max_price or p < floor:
        return "I2_floor"
    return None


def _cap_key_total(leg):
    return ("tot", leg.get("game_id")) if leg.get("kind") in ("total",) and leg.get("side") == "no" else None


def _cap_key_spread(leg):
    if leg.get("kind") == "spread" and leg.get("side") == "no":
        return ("spr", leg.get("game_id"), leg.get("team_side"))
    return None


def apply_caps(legs, wave_usage=None, wave_cap=2, exempt_edge=None, nhl_c3=True):
    """C1 one per player; C3 one NHL player NO per team per game; C-TOT one total NO per game,
    one spread NO per team per game; C-WAVE leg on at most wave_cap tickets per wave.
    exempt_edge=None implements X810-1 (no model-gap exemption); 0.05 mimics the current placer.
    Legs are processed safest first (highest p_leg); returns (kept, drops)."""
    wave_usage = wave_usage or {}
    kept, drops = [], []
    seen_player, seen_c3, seen_tot, seen_spr = set(), set(), set(), set()
    for leg in sorted(legs, key=lambda x: (-(p_leg(x) or 0.0), x.get("ticker", ""))):
        key = (leg.get("ticker"), leg.get("side"))
        used = wave_usage.get(key, 0)
        if used >= wave_cap:
            gap = (leg.get("model_p") or 0.0) - (leg.get("ask") or 0.0)
            if exempt_edge is None or gap < exempt_edge:
                drops.append((leg, "C_WAVE"))
                continue
        pk = leg.get("player_key")
        if pk:
            if pk in seen_player:
                drops.append((leg, "C1"))
                continue
        if nhl_c3 and leg.get("sport") == "nhl" and leg.get("cls") == "pno":
            k3 = (leg.get("game_id"), leg.get("team_side"))
            if k3 in seen_c3:
                drops.append((leg, "C3"))
                continue
            seen_c3.add(k3)
        kt = _cap_key_total(leg)
        if kt is not None:
            if kt in seen_tot:
                drops.append((leg, "C_TOT"))
                continue
            seen_tot.add(kt)
        ks = _cap_key_spread(leg)
        if ks is not None:
            if ks in seen_spr:
                drops.append((leg, "C_TOT"))
                continue
            seen_spr.add(ks)
        if pk:
            seen_player.add(pk)
        kept.append(leg)
    return kept, drops


def ln_reach(legs):
    return sum(-math.log(p_leg(l)) for l in legs if p_leg(l))


def rung_feasible(legs, mult):
    """V6: a rung is buildable only if the capped eligible legs can reach it."""
    return ln_reach(legs) >= math.log(mult) - 1e-12


def legs_needed(mult, pbar):
    """n = ln(M) / (-ln pbar), rounded up to 0.1 as in report section 10.1."""
    return math.ceil(math.log(mult) / -math.log(pbar) * 10) / 10


def build_ticket(legs, mult):
    """Safest first until 1/prod(ask) >= mult. Returns (ticket, posted_mult, met)."""
    ticket, prod = [], 1.0
    for leg in sorted(legs, key=lambda x: -(p_leg(x) or 0.0)):
        ticket.append(leg)
        prod *= leg["ask"]
        if 1.0 / prod >= mult:
            return ticket, 1.0 / prod, True
    return ticket, (1.0 / prod if ticket else 1.0), False


def build_dabble16(legs, per_game=3, nhl_c3=True):
    """Exactly 16 legs, ranked by mid; one per player, <= per_game per game, C3 on NHL player NO.
    Returns None if 16 legs cannot be filled (never pads below the rules)."""
    slip, players, games, c3 = [], set(), {}, set()
    for leg in sorted(legs, key=lambda x: (-(p_leg(x) or 0.0), x.get("ticker", ""))):
        pk, g = leg.get("player_key"), leg.get("game_id")
        if pk and pk in players:
            continue
        if games.get(g, 0) >= per_game:
            continue
        if nhl_c3 and leg.get("sport") == "nhl" and leg.get("side") == "no" and pk:
            k3 = (g, leg.get("team_side"))
            if k3 in c3:
                continue
            c3.add(k3)
        slip.append(leg)
        if pk:
            players.add(pk)
        games[g] = games.get(g, 0) + 1
        if len(slip) == 16:
            return slip
    return None


def band_9698(leg):
    p = p_leg(leg)
    return leg.get("cls") == "pno" and p is not None and 0.96 <= p < 0.98


def dabble_expected_hits(slip):
    """S810-2 expectation only: mid - 0.01 on 96-98c player NO legs. Order is unchanged."""
    return sum(p_leg(l) - (0.01 if band_9698(l) else 0.0) for l in slip)


def shadow_rows(ticket_legs, slate_date, label, rung, wave_usage):
    rows = []
    for leg in ticket_legs:
        key = (leg.get("ticker"), leg.get("side"))
        k = wave_usage.get(key, 0) + 1
        gap = None
        if leg.get("model_p") is not None and leg.get("ask") is not None:
            gap = leg["model_p"] - leg["ask"]
        rows.append({
            "schema": SCHEMA_LEG, "slate_date": slate_date, "ticket_label": label, "rung": rung,
            "ticker": leg.get("ticker"), "side": leg.get("side"), "sport": leg.get("sport"),
            "cls": leg.get("cls"), "p_leg": p_leg(leg), "ask": leg.get("ask"),
            "width": leg.get("width"), "model_p": leg.get("model_p"),
            "player_key": leg.get("player_key"), "team_side": leg.get("team_side"),
            "game_id": leg.get("game_id"), "sh_leg_ticket_count": k,
            "sh_band_9698": band_9698(leg),
            "sh_model_gap_exempt": bool(gap is not None and gap >= 0.05 and k > 2),
            "veto": veto(leg), "cap_drop": None, "outcome": None,
        })
    return rows


def _selftest():
    assert legs_needed(100, 0.96) == 112.9
    assert legs_needed(1000, 0.90) == 65.6
    nhl = [
        {"ticker": "KXNHLPTS-26DEC20AAABBB-AAAX1-1", "side": "no", "sport": "nhl", "cls": "pno",
         "ask": 0.91, "mid": 0.91, "width": 0.01, "game_id": "g1", "player_key": "AAAX1", "team_side": "A"},
        {"ticker": "KXNHLPTS-26DEC20AAABBB-AAAX2-1", "side": "no", "sport": "nhl", "cls": "pno",
         "ask": 0.90, "mid": 0.90, "width": 0.01, "game_id": "g1", "player_key": "AAAX2", "team_side": "A"},
        {"ticker": "KXNHLPTS-26DEC20AAABBB-BBBX3-1", "side": "no", "sport": "nhl", "cls": "pno",
         "ask": 0.92, "mid": 0.92, "width": 0.01, "game_id": "g1", "player_key": "BBBX3", "team_side": "B"},
    ]
    kept, drops = apply_caps(nhl)
    assert [l["player_key"] for l in kept] == ["BBBX3", "AAAX1"]
    assert drops[0][1] == "C3" and drops[0][0]["player_key"] == "AAAX2"
    gapleg = {"ticker": "KXNBASPREAD-26DEC20AAABBB-AAA5", "side": "no", "sport": "nba", "cls": "team_no",
              "ask": 0.88, "mid": 0.88, "width": 0.01, "model_p": 0.94, "game_id": "g2", "kind": "spread",
              "team_side": "A"}
    usage = {(gapleg["ticker"], "no"): 2}
    assert apply_caps([gapleg], usage, exempt_edge=None)[1][0][1] == "C_WAVE"      # X810-1
    assert len(apply_caps([gapleg], usage, exempt_edge=0.05)[0]) == 1               # current placer
    prot95 = {"ticker": "KXNBAPTSPROT-26DEC20AAABBB-AAAY1-20", "side": "yes", "sport": "nba",
              "cls": "prot96", "ask": 0.95, "mid": 0.955, "width": 0.01}
    assert veto(prot95) == "V3_prot_under_96"
    assert veto(dict(prot95, ask=0.97, mid=0.97)) is None
    assert veto(dict(prot95, sport="ncaab", ask=0.97)) == "V1_ncaab"
    assert not pre_holdout({"ticker": "KXNBAGAME-26DEC27AAABBB-AAA"})
    assert pre_holdout({"ticker": "KXNBAGAME-26DEC26AAABBB-AAA"})
    legs = [{"ticker": "T%d" % i, "side": "yes", "ask": 0.9, "mid": 0.9, "width": 0.01} for i in range(44)]
    assert rung_feasible(legs, 100) and not rung_feasible(legs[:43], 100)
    t, m, met = build_ticket(legs, 100)
    assert met and len(t) == 44 and m >= 100
    board = [{"ticker": "D%d" % i, "side": "no", "sport": "nba", "cls": "pno", "ask": 0.95, "mid": 0.95,
              "width": 0.01, "game_id": "g%d" % (i // 4), "player_key": "P%d" % i} for i in range(40)]
    slip = build_dabble16(board)
    assert slip is not None and len(slip) == 16
    assert max(sum(1 for l in slip if l["game_id"] == g) for g in {l["game_id"] for l in slip}) <= 3
    assert build_dabble16(board[:10]) is None
    assert abs(dabble_expected_hits([dict(board[0], mid=0.97, ask=0.97)]) - 0.96) < 1e-9
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        print(json.dumps({"usage": "cla810_leg_rules.py --selftest"}))
