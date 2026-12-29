"""CLA-796 shadow engine: Dec 24 discovery "Findings" (pass 3), implementation prototype.

Research only. Reads a prewarm pool JSON (prices only) plus the certification table
(cert_table.jsonl) and writes one cla796.findings_shadow.v1 row per leg, plus ticket
and Dabble 16-leg helpers.

Reference implementation: cla796_stage.jq (executed inline in jq on Dec 28, 2026).
This port was NOT executed: the parallel runner refuses python3. Run
    python3 -m unittest tests.test_cla796
from this folder before any import. Expected values come from the jq run:
tests/expected_shadow.jsonl and tests/expected_ticket_dabble.json.

Never places bets, never sends RFQs, never opens SQLite. Stdlib only.
"""
from __future__ import annotations

import json
import math
import sys
from typing import Dict, Iterable, List, Optional

SCHEMA = "cla796.findings_shadow.v1"

# Walk-forward class haircuts on (1 - ask), last training date Dec 26 (report section 3.2).
# Used only when a leg has no bid. With a bid, p_leg = mid.
H_CLASS = {
    "PROT_YES_96": 1.00,
    "PROT_YES_LO": 1.58,
    "TAIL": 1.13,
    "YES_PROP": 1.20,
    "NO_CEIL": 0.99,
    "ML": 1.00,
}
H_GLOBAL = 1.12
MODEL_CAP = 0.95          # CLA-780 model guard
WIDE = 0.05               # width threshold (after 4 dp rounding)
PROT_FLOOR = 0.96         # standing research guidance
THIN_NEFF = 30
THIN_MARGIN_PP = -10.0
Z95 = 1.645


def r4(x: float) -> float:
    # jq: . * 10000 | round / 10000 (round half away from zero)
    v = x * 10000.0
    return (math.floor(v + 0.5) if v >= 0 else -math.floor(-v + 0.5)) / 10000.0


def rnd(x: float, k: int) -> float:
    # jq: . * 10^k | round / 10^k  (C round: half away from zero)
    m = 10.0 ** k
    v = x * m
    return (math.floor(v + 0.5) if v >= 0 else -math.floor(-v + 0.5)) / m


def band(a: float) -> str:
    if a >= 0.98:
        return "e_98+"
    if a >= 0.96:
        return "d_96-98"
    if a >= 0.93:
        return "c_93-96"
    if a >= 0.90:
        return "b_90-93"
    return "a_85-90"


def classify(leg: dict) -> str:
    lt = leg.get("leg_type") or ""
    if lt == "prot_yes_floor":
        return "PROT_YES"
    if "spread" in lt or "total" in lt:
        return "TAIL"
    if "moneyline" in lt:
        return "ML"
    if leg.get("side") == "no":
        return "NO_CEIL"
    return "YES_PROP"


def wilson_lb(p: float, n_eff: float, z: float = Z95) -> float:
    """One-sided Wilson lower bound on an effective sample size."""
    if n_eff <= 0:
        return 0.0
    z2 = z * z
    num = p + z2 / (2 * n_eff) - z * math.sqrt((p * (1 - p) + z2 / (4 * n_eff)) / n_eff)
    return num / (1 + z2 / n_eff)


SPORT_DEFF = {"nba": 1.09, "nhl": 1.35, "cbb": 1.86, "ncaab": 1.86}


def cert_table(placed: Iterable[dict], max_date: str = "2026-12-26") -> List[dict]:
    """Build the class x ask-band certification table from unique placed legs.

    placed rows: {m, s, a, y, g, d, sp, cls} (CLA-175 tl.jsonl layout).
    deff_used = max(observed game design effect, mean sport design effect, 1).
    """
    seen = {}
    for r in placed:
        if r.get("a") is None or r["a"] < 0.85 or r.get("sp") == "cwbb" or r["d"] > max_date:
            continue
        seen.setdefault(r["m"] + "|" + r["s"], r)
    cells: Dict[str, List[dict]] = {}
    for r in seen.values():
        cells.setdefault(r["cls"] + "|" + band(r["a"]), []).append(r)
    out = []
    for key in sorted(cells):
        rows = cells[key]
        n = len(rows)
        h = sum(r["y"] for r in rows)
        p = h / n
        a = sum(r["a"] for r in rows) / n
        games: Dict[str, float] = {}
        for r in rows:
            games[r["g"]] = games.get(r["g"], 0.0) + (r["y"] - p)
        g = len(games)
        de_obs = None
        if 0 < p < 1 and g > 1:
            var_cl = sum(x * x for x in games.values()) * g / (g - 1) / (n * n)
            de_obs = var_cl / (p * (1 - p) / n)
        de_sp = sum(SPORT_DEFF.get(r["sp"], 1.5) for r in rows) / n
        de = max(de_obs or 0.0, de_sp, 1.0)
        ne = n / de
        lb = wilson_lb(p, ne)
        cls, bd = key.split("|")
        out.append({
            "cls": cls, "band": bd, "n": n, "games": g,
            "dates": len({r["d"] for r in rows}),
            "ask": round(a, 3), "hit": round(p, 3),
            "deff_obs": None if de_obs is None else round(de_obs, 2),
            "deff_used": round(de, 2), "n_eff": round(ne, 1),
            "cert_lb": round(lb, 3), "cert_margin_pp": round((lb - a) * 100, 1),
        })
    return out


def leg_row(leg: dict, ct: Dict[str, dict], generated_pt: Optional[str]) -> dict:
    cls = classify(leg)
    a = leg["side_ask"]
    b = leg.get("side_bid") or 0
    mid = r4((a + b) / 2) if b > 0 else None
    w = r4(a - b) if b > 0 else None
    bd = band(a)
    ce = ct.get(cls + "|" + bd, {})
    hk = ("PROT_YES_96" if a >= PROT_FLOOR else "PROT_YES_LO") if cls == "PROT_YES" else cls
    h = H_CLASS.get(hk, H_GLOBAL)
    pah = r4(1 - h * (1 - a))
    sport = (leg.get("sport") or "").lower()
    flags = []
    if sport == "ncaab":
        flags.append("BLOCK_NCAAB_LIVE")
    if cls == "YES_PROP" and leg.get("protected") is not True:
        flags.append("BLOCK_UNPROT_YES_PROP")
    if cls == "PROT_YES" and a < PROT_FLOOR:
        flags.append("WARN_PROT_BELOW_96")
    if w is not None and w >= WIDE:
        flags.append("WARN_WIDE_QUOTE")
    if b <= 0:
        flags.append("WARN_NO_BID")
    n_eff = ce.get("n_eff") if ce.get("n_eff") is not None else 0
    margin = ce.get("cert_margin_pp") if ce.get("cert_margin_pp") is not None else -100
    if n_eff < THIN_NEFF or margin < THIN_MARGIN_PP:
        flags.append("WARN_THIN_EVIDENCE")
    if leg.get("phase") != "pregame":
        flags.append("INFO_NOT_PREGAME")
    if any(f.startswith("BLOCK") for f in flags):
        audit = "BLOCK"
    elif any(f.startswith("WARN") for f in flags):
        audit = "WARN"
    else:
        audit = "PASS"
    mp = leg.get("model_p")
    return {
        "schema": SCHEMA, "pool_generated_pt": generated_pt,
        "ticker": leg.get("ticker"), "game_key": leg.get("game_key"), "sport": leg.get("sport"),
        "phase": leg.get("phase"), "cls": cls, "leg_type": leg.get("leg_type"), "side": leg.get("side"),
        "protected": leg.get("protected"), "player": leg.get("player"),
        "ask": a, "bid": b, "mid": mid, "width": w, "ask_band": bd,
        "p_leg": mid if mid is not None else pah,
        "p_source": "mid" if mid is not None else "ask_haircut",
        "p_ask_haircut": pah, "h_class": h,
        # jq treats 0 as true, so only null/absent gives a null clip
        "model_p": mp, "model_clip": min(mp, MODEL_CAP) if mp is not None else None,
        "sharp_p": leg.get("sharp_p"),
        "cert_n": ce.get("n"), "cert_n_eff": ce.get("n_eff"), "cert_hit": ce.get("hit"),
        "cert_lb": ce.get("cert_lb"), "cert_margin_pp": ce.get("cert_margin_pp"),
        "noise_gate": "NOISE", "verdict": "KEEP_MID",
        "flags": flags, "audit": audit,
    }


def shadow(pool: dict, cert_rows: Iterable[dict]) -> List[dict]:
    ct = {c["cls"] + "|" + c["band"]: c for c in cert_rows}
    return [leg_row(l, ct, pool.get("generated_pt")) for l in pool["legs"]]


def _prod(xs: Iterable[float]) -> float:
    p = 1.0
    for x in xs:
        p *= x
    return p


def ticket(rows: List[dict]) -> dict:
    pm = _prod(r["p_leg"] for r in rows)
    pa = _prod(r["ask"] for r in rows)
    ph = _prod(r["p_ask_haircut"] for r in rows)
    if any(r["audit"] == "BLOCK" for r in rows):
        verdict = "BLOCK"
    elif any(r["audit"] == "WARN" for r in rows):
        verdict = "WARN"
    else:
        verdict = "PASS"
    return {
        "n_legs": len(rows), "n_games": len({r["game_key"] for r in rows}),
        "p_joint_mid": rnd(pm, 4), "p_joint_ask": rnd(pa, 4),
        "p_joint_ask_haircut": rnd(ph, 4),
        "overstate_ratio": rnd(pa / pm, 3),
        "n_block": sum(r["audit"] == "BLOCK" for r in rows),
        "n_warn": sum(r["audit"] == "WARN" for r in rows),
        "verdict": verdict,
    }


def dabble16(rows: List[dict], gcap: int = 3) -> dict:
    """Exactly 16 legs or SHORT_NO_SLIP. One leg per player, <= gcap per game,
    BLOCK and non-pregame legs skipped. Rank is p_leg; for real Dabble slips feed
    Dabble's own no-vig p as p_leg."""
    cand = [r for r in rows if r["audit"] != "BLOCK" and r["phase"] == "pregame"]
    cand.sort(key=lambda r: -r["p_leg"])  # stable, like jq sort_by
    legs, players, games = [], set(), {}
    for r in cand:
        if len(legs) >= 16:
            break
        if r.get("player") and r["player"] in players:
            continue
        if games.get(r["game_key"], 0) >= gcap:
            continue
        legs.append(r)
        games[r["game_key"]] = games.get(r["game_key"], 0) + 1
        if r.get("player"):
            players.add(r["player"])
    if len(legs) == 16:
        return {"status": "OK", "n_legs": 16,
                "exp_hits": rnd(sum(r["p_leg"] for r in legs), 2),
                "p_all16_indep": rnd(_prod(r["p_leg"] for r in legs), 3),
                "legs": [r["ticker"] for r in legs]}
    return {"status": "SHORT_NO_SLIP", "n_legs": 0, "available": len(legs), "legs": []}


def haircut_fit(train_legs: Iterable[dict]) -> float:
    """h = sum(1 - y) / sum(1 - a) over training legs with an ask."""
    miss = exp = 0.0
    for l in train_legs:
        if l.get("a") is None:
            continue
        miss += 1 - l["y"]
        exp += 1 - l["a"]
    return miss / exp if exp > 0 else 1.0


def ticket_clean_logloss(legs: List[dict], p_of) -> float:
    """Log loss of the all-legs-hit indicator under independence."""
    ps = [min(max(p_of(l), 0.005), 0.995) for l in legs]
    lc = sum(math.log(p) for p in ps)
    clean = all(l["y"] == 1 for l in legs)
    return -lc if clean else -math.log(1 - math.exp(lc))


def main(argv: List[str]) -> int:
    if len(argv) != 4:
        print("usage: cla796_findings_shadow.py POOL.json CERT_TABLE.jsonl OUT.jsonl")
        return 2
    with open(argv[1]) as f:
        pool = json.load(f)
    with open(argv[2]) as f:
        cert = [json.loads(x) for x in f if x.strip()]
    rows = shadow(pool, cert)
    with open(argv[3], "w") as f:
        for r in rows:
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
    print(json.dumps({"n": len(rows), "audit": {k: sum(r["audit"] == k for r in rows) for k in ("PASS", "WARN", "BLOCK")}}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
