"""CLA-803 shadow writer: one JSON audit per candidate wave, readable by the parlay builder, the Dabble
16-leg builder and the pre-bet audit. Research / dry-run only; selection_effect is always "none".

Input (--wave FILE): {"slate_date": "2026-12-28", "label": "D28", "tickets": [[{"ticker": "...", "side": "yes",
"p": 0.93}, ...], ...]} or a bare list of tickets. `p` is the leg probability the builder uses (tight mid;
pass 2b and CLA-781 show the mid is the leg probability). Optional per leg: "team", "fam".
Output (--out FILE): schema cla803.wave_exposure_audit.v1 (see report §7).

Usage:
  python3 cla803_shadow.py --wave candidate_wave.json --out shadow.json [--table placed_all] [--sims 2000]
"""
import argparse, json, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "CLA-762_scripts"))
import cla803_team_factor as F  # noqa: E402
from p2b_analysis_helpers import split_game, team_of  # noqa: E402

SPORT_PREFIX = [("KXNCAAMB", "ncaab"), ("KXNCAAF", "ncaaf"), ("KXNBA", "nba"), ("KXNHL", "nhl"),
                ("KXNFL", "nfl"), ("KXMLB", "mlb")]
GAME_LEVEL = ("GAME", "SPREAD", "TOTAL", "WINNER", "ML")
PLAYER_KEYS = ("PTS", "REB", "AST", "3PT", "GOAL", "SOG", "PTSREBAST", "RSHYDS", "RECYDS", "PASSYDS", "REC",
               "TD", "HIT", "TB", "KS", "HR", "SAVES", "BLK", "STL")
DATE_TOKEN = re.compile(r"^\d{2}[A-Z]{3}\d{2}")


def parse_ticker(ticker: str, side: str = "yes") -> dict:
    """KXNBAPTSPROT-26DEC23SASBKN-BKNEDEMIN8-5 -> sport nba, game 26DEC23SASBKN, entity BKNEDEMIN8,
    fam PROT_FLOOR_YES. Unknown or non-core series -> sport None (the leg is reported, never coupled)."""
    parts = ticker.split("-")
    series = parts[0]
    sport = next((s for p, s in SPORT_PREFIX if series.startswith(p)), None)
    game = parts[1] if len(parts) > 1 and DATE_TOKEN.match(parts[1]) else None
    ent = parts[2] if len(parts) > 2 else None
    body = series[len(next((p for p, s in SPORT_PREFIX if s == sport), "")):] if sport else series
    is_game = any(k in body for k in GAME_LEVEL)
    is_player = (not is_game) and any(k in body for k in PLAYER_KEYS)
    if is_player:
        fam = "PROT_FLOOR_YES" if body.endswith("PROT") and side == "yes" else (
            "STD_PROP_YES" if side == "yes" else "PROP_CEILING_NO")
    else:
        fam = "GAME_LEVEL"
    return {"sp": sport, "g": game, "e": ent, "fam": fam, "series": series}


def normalise(tickets):
    out = []
    for t in tickets:
        legs = []
        for l in t:
            side = l.get("side", "yes")
            info = parse_ticker(l["ticker"], side)
            legs.append({"leg": f"{l['ticker']}:{side}", "sp": info["sp"] or "other", "fam": l.get("fam", info["fam"]),
                         "g": info["g"] or "NA", "e": info["e"] or "NA", "side": side, "p": float(l["p"]),
                         "team": l.get("team"), "series": info["series"]})
        out.append(legs)
    F.attach_teams([l for t in out for l in t], split_game, team_of)
    return out


def rule_flags(leg):
    flags = []
    if leg["sp"] == "ncaab":
        flags.append("NCAAB_LIVE_BLOCKED")
    if leg["sp"] not in F.CORE:
        flags.append("NON_CORE_SPORT")
    if leg["fam"] in ("STD_PROP_YES",):
        flags.append("YES_PLAYER_PROP_WITHOUT_PROT")      # standing order: YES player props must be *PROT
    if leg["fam"] == "PROT_FLOOR_YES" and leg["p"] < 0.955:
        flags.append("PROT_BELOW_955_SWAP_PLAYER")
    return flags


def wave_audit(tickets, table_name="placed_all", table=None, n_sims=2000, cap_share=0.25, cap_min=3,
               slate_date=None, label=None):
    legs_t = normalise(tickets)
    table = table or F.LAMBDA_TABLE
    per_ticket = []
    for i, t in enumerate(legs_t):
        a = F.ticket_p_factor(t, table)
        a["ticket"] = i
        a["leg_flags"] = {l["leg"]: rule_flags(l) for l in t if rule_flags(l)}
        per_ticket.append(a)
    cap = F.exposure_cap(legs_t, cap_share, cap_min)
    base = F.simulate_wave(legs_t, n_sims=n_sims, seed=803, table=table)
    capped = F.simulate_wave(F.apply_swaps_synthetic(legs_t, cap, 0.01), n_sims=n_sims, seed=803, table=table) \
        if cap["swaps"] else base
    return {"schema": F.SCHEMA_WAVE, "slate_date": slate_date, "label": label, "table": table_name,
            "lambda_table": table, "n_tickets": len(legs_t),
            "tickets": per_ticket,
            "exposure": {k: cap[k] for k in ("cap_tickets_per_unit", "cap_share", "cap_min", "swaps",
                                             "n_swap_legs", "tickets_touched")},
            "sim_as_built": {k: v for k, v in base.items() if k != "ticket_hit"},
            "sim_with_ideal_swaps_pcost_0.01": {k: v for k, v in capped.items() if k != "ticket_hit"},
            "action": "SHADOW_ONLY", "selection_effect": "none", "promotion_status": "NOT_PROMOTED"}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--wave", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sims", type=int, default=2000)
    ap.add_argument("--cap-share", type=float, default=0.25)
    ap.add_argument("--cap-min", type=int, default=3)
    a = ap.parse_args(argv)
    w = json.load(open(a.wave))
    tickets = w["tickets"] if isinstance(w, dict) else w
    res = wave_audit(tickets, n_sims=a.sims, cap_share=a.cap_share, cap_min=a.cap_min,
                     slate_date=w.get("slate_date") if isinstance(w, dict) else None,
                     label=w.get("label") if isinstance(w, dict) else None)
    json.dump(res, open(a.out, "w"), indent=1)
    print(json.dumps({"n_tickets": res["n_tickets"], "swaps": res["exposure"]["n_swap_legs"],
                      "as_built": res["sim_as_built"], "swapped": res["sim_with_ideal_swaps_pcost_0.01"]}))


if __name__ == "__main__":
    main()
