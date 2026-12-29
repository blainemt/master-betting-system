"""CLA-491 shadow lint v2 and rule evaluator (research only; UNEXECUTED in the parallel runner).

Follow-through on CLA-458. Changes from cla458_booster_postmortem.py:
  * component(): sport-aware series parser. The CLA-458 substring test `"ML" in series` classifies every
    KXMLB* contract as a moneyline, so an unprotected MLB YES prop would escape H2 (latent; 0 MLB legs in Dec).
  * None-safe asks: an unpriced NO ceiling no longer raises TypeError in `a >= 0.98` / `a < 0.95`.
  * Copy counts keyed by ticker + side (CLA-458 keyed by ticker only).
  * p_leg anchor = mid if bid >= 0.30 else ask (CLA-470 empty-book trap), not a bare (ask+bid)/2.
  * H4 copy cap and H5 one-game-level-leg-per-game demoted to WARN: neither beat the random-drop null on Dec 1-25
    (CLA-491 sections 3 and 6).
  * New G1 rung-feasibility gate: after H1-H3, if compliant legs (ask >= 0.85, one per player) cannot reach the
    requested rung, verdict SKIP_RUNG (report, do not pad with non-compliant legs).
  * evaluate(): rule replay with exact random-drop null and slate-clustered z (the CLA-491 promotion metric).

Never places orders, sends RFQs or reads SQLite. Outcomes (`y`) are only read by evaluate() on settled data.
Self-test: python3 -I cla491_lint_v2.py --selftest  (expects the jq golden values in README.md).
"""
from __future__ import annotations

import json
import math
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
TK458 = HERE.parent / "CLA-458_scripts" / "tk458.jsonl"
TK491 = HERE / "tk491_d26.jsonl"

PROT_ASK_FLOOR = 0.96
NFL_RUSH_NO_FLOOR = 0.95
TAIL_NO_BAND = (0.85, 0.97)
COMPLIANT_FLOOR = 0.85
COPY_WARN_AT = 3            # third copy of one contract on a slate -> WARN (dispersion only)
BID_ANCHOR_MIN = 0.30       # CLA-470: below this bid the mid is an empty-book artefact; use the ask

LEAGUES = ("NCAAMB", "NCAAWB", "NCAAB", "NCAAF", "NBA", "NFL", "NHL", "MLB", "WNBA")
PERIOD = re.compile(r"^(1H|2H|1Q|2Q|3Q|4Q|1P|2P|3P|F5|1I)")
GAME_LEVEL = {"GAME": "ml", "SPREAD": "spread", "WINMARGIN": "spread", "TOTAL": "total", "TEAMTOTAL": "tt"}


def series(t: str) -> str:
    return t.split("-")[0]


def game_key(t: str) -> str:
    p = t.split("-")
    return p[1] if len(p) > 1 else ""


def player_key(t: str) -> str:
    p = t.split("-")
    return f"{p[1]}|{p[2]}" if len(p) >= 4 else f"{game_key(t)}|GL|{series(t)}"


def market_kind(ser: str) -> tuple[str, str, bool]:
    """(league, kind, protected). kind is ml/spread/total/tt for game-level series, else 'prop'."""
    s = ser[2:] if ser.startswith("KX") else ser
    league = next((lg for lg in LEAGUES if s.startswith(lg)), "")
    rest = s[len(league):]
    prot = rest.endswith("PROT")
    if prot:
        rest = rest[:-4]
    rest = PERIOD.sub("", rest)
    return league, GAME_LEVEL.get(rest, "prop"), prot


def component(leg: dict) -> str:
    league, kind, prot = market_kind(series(leg["t"]))
    sd, a = leg["sd"], leg.get("a")
    if leg.get("sp") == "ncaab" or league.startswith("NCAAMB") or league == "NCAAB":
        return "X_ncaab"
    if prot:
        if sd == "yes":
            return "C6_prot96" if (a is not None and a >= PROT_ASK_FLOOR) else "C6_protlt96"  # unpriced -> blocked
        return "C6_prot_no"
    if kind == "tt":
        return "C1_tt_no" if sd == "no" else "C1_tt_yes"
    if kind == "total":
        return "C1_total_no" if sd == "no" else "C1_total_yes"
    if kind == "spread":
        return "C1_spread_no" if sd == "no" else "C1_spread_yes"
    if kind == "ml":
        return "A_ml_yes" if sd == "yes" else "A_ml_no"
    return "C2_no_ceiling" if sd == "no" else "S_std_yes"


def p_leg(ask: float | None, bid: float | None) -> float | None:
    if ask is None:
        return None
    if bid is None or bid < BID_ANCHOR_MIN:
        return ask
    return round((ask + bid) / 2, 4)


def _lt(a, x):
    return a is not None and a < x


def _ge(a, x):
    return a is not None and a >= x


VETO = {
    "prot": lambda l: l["c"] == "C6_protlt96",
    "ncaab": lambda l: l["c"] == "X_ncaab",
    "std": lambda l: l["c"] == "S_std_yes",
    "spread": lambda l: l["c"] == "C1_spread_no",
    "rush": lambda l: l["c"] == "C2_no_ceiling" and l["ser"] == "KXNFLRSHYDS" and _lt(l.get("a"), NFL_RUSH_NO_FLOOR),
    "n98": lambda l: l["c"] == "C2_no_ceiling" and _ge(l.get("a"), 0.98),
    "tail": lambda l: l["c"] in ("C1_total_no", "C1_tt_no"),
}


@dataclass
class LintResult:
    verdict: str = "PASS"     # PASS | WARN | BLOCK | SKIP_RUNG
    hard: list[str] = field(default_factory=list)
    soft: list[str] = field(default_factory=list)
    compliant_mult: float | None = None


def lint_ticket(legs: list[dict], slate_copies: dict[str, int], target_mult: float | None = None) -> LintResult:
    res = LintResult()
    gl_per_game: dict[str, int] = defaultdict(int)
    players: dict[str, int] = defaultdict(int)
    kept_p = 1.0
    for raw in legs:
        l = dict(raw, c=component(raw), ser=series(raw["t"]), g=game_key(raw["t"]))
        key = f"{l['t']}|{l['sd']}"
        if l["c"] == "X_ncaab":
            res.hard.append(f"H1_ncaab:{l['t']}")
        if l["c"] == "S_std_yes":
            res.hard.append(f"H2_yes_prop_not_prot:{l['t']}")
        if l["c"] == "C6_protlt96":
            res.hard.append(f"H3_prot_yes_below_96c_switch_player:{l['t']}")
        if l["c"] in ("C1_spread_no",):
            res.soft.append(f"W2_spread_no_shadow:{l['t']}")
        if VETO["rush"](l):
            res.soft.append(f"W4_nfl_rush_no_below_95c:{l['t']}")
        if slate_copies.get(key, 0) + 1 >= COPY_WARN_AT:
            res.soft.append(f"W1_copy_{slate_copies.get(key, 0) + 1}:{l['t']}")
        if l["c"].startswith("C1_") or l["c"].startswith("A_"):
            gl_per_game[l["g"]] += 1
        players[player_key(l["t"])] += 1
        if l["c"] not in ("X_ncaab", "S_std_yes", "C6_protlt96") and l.get("a") is not None:
            kept_p *= l["a"]
    for g, n in gl_per_game.items():
        if n > 1:
            res.soft.append(f"W3_game_level_legs:{g}={n}")
    for pk, n in players.items():
        if n > 1 and "|GL|" not in pk:
            res.soft.append(f"W5_same_player_legs:{pk}={n}")
    res.compliant_mult = round(1 / kept_p, 2) if kept_p > 0 else None
    if res.hard:
        res.verdict = "BLOCK"
        if target_mult and res.compliant_mult and res.compliant_mult < target_mult:
            res.verdict = "SKIP_RUNG"          # G1: compliant legs alone cannot reach the rung
    else:
        res.verdict = "WARN" if res.soft else "PASS"
    return res


def rand_drop_null(n: int, m: int, k: int) -> float:
    """P(all k kept legs hit) when k of n legs are kept at random and m of the n missed. Exact."""
    if k > n - m:
        return 0.0
    p = 1.0
    for i in range(k):
        p *= (n - m - i) / (n - i)
    return p


def evaluate(tickets: list[dict], keys: list[str]) -> dict:
    """Two-sided replay: clean vs ask product vs random-drop null, plus slate-clustered z."""
    rows = []
    for tk in tickets:
        if not tk.get("priced"):
            continue
        legs = tk["legs"]
        kept = [l for l in legs if not any(VETO[k](l) for k in keys)]
        if not kept:
            continue                                   # emptied-ticket trap (CLA-458)
        pa = math.prod(l["a"] for l in kept)
        m_all = sum(1 - l["y"] for l in legs)
        rows.append({"d": tk["d"], "clean": int(all(l["y"] == 1 for l in kept)), "pa": pa,
                     "rn": rand_drop_null(len(legs), m_all, len(kept))})
    clean = sum(r["clean"] for r in rows)
    exp = sum(r["pa"] for r in rows)
    by_d = defaultdict(float)
    for r in rows:
        by_d[r["d"]] += r["clean"] - r["pa"]
    den = math.sqrt(sum(v * v for v in by_d.values()))
    return {"tickets": len(rows), "clean": clean, "exp_clean_ask": round(exp, 2),
            "rho": round(clean / exp, 2) if exp else None,
            "rand_drop_null": round(sum(r["rn"] for r in rows), 2),
            "z_date_clustered": round((clean - exp) / den, 2) if den else None}


def _load(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


def selftest() -> None:
    assert market_kind("KXMLBHITS")[1] == "prop", "MLB props must not parse as moneylines"
    assert market_kind("KXNBA1HSPREAD")[1] == "spread"
    assert market_kind("KXNHLTEAMTOTAL")[1] == "tt"
    assert market_kind("KXNBAREBPROT") == ("NBA", "prop", True)
    assert component({"t": "KXMLBHITS-26APR01NYYBOS-NYYAJUDGE99-2", "sd": "yes", "sp": "mlb", "a": 0.9}) == "S_std_yes"
    assert p_leg(0.95, 0.05) == 0.95 and p_leg(0.92, 0.88) == 0.9
    assert abs(rand_drop_null(10, 2, 3) - (8 / 10) * (7 / 9) * (6 / 8)) < 1e-12
    tk458 = _load(TK458)
    r7 = evaluate(tk458, ["prot", "ncaab", "std"])
    assert (r7["tickets"], r7["clean"], r7["exp_clean_ask"], r7["rand_drop_null"]) == (193, 22, 16.88, 12.77), r7
    assert r7["z_date_clustered"] == 0.53, r7
    if TK491.exists():
        d26 = evaluate(_load(TK491), ["prot", "ncaab", "std"])
        assert (d26["tickets"], d26["clean"], d26["exp_clean_ask"], d26["rand_drop_null"]) == (33, 10, 7.06, 1.01), d26
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        for name, keys in {"R0": [], "R1": ["prot"], "R7": ["prot", "ncaab", "std"],
                           "R8": ["prot", "ncaab", "std", "spread"]}.items():
            print(name, json.dumps(evaluate(_load(TK458), keys)))
