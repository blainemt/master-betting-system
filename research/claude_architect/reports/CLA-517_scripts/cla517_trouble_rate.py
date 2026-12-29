"""CLA-517 cross-sport trouble-rate shadow feature and post-mortem tag.

PROTOTYPE, NOT EXECUTED: python3 needs approval in the runner where this was written.
The reference implementation is the inline jq in README.md. Before trusting this port,
reproduce out_nhl_mech.json, out_mlb_legs.json and out_nfl.json from the same extracts.

Research only. This writes a shadow file and is never read by a placer. It changes no
leg probability. It opens no SQLite database, reads no secrets, and makes no network calls.
"""
from __future__ import annotations

import argparse
import json
from itertools import groupby
from pathlib import Path

SCHEMA = "cla517.trouble_rate.v1"
CORE_SPORTS = ("NBA", "NCAAB", "NHL", "MLB", "NFL", "NCAAF")
LEAGUE_K = {"NBA": 10, "NCAAB": 10, "NHL": 20, "MLB": 4, "NFL": 8}
SEED = {"NBA": (50, 6), "NCAAB": (50, 6), "NHL": (200, 4), "MLB": (100, 15), "NFL": (100, 6)}
TROUBLE_KIND = {"NBA": "NBA_FOUL", "NCAAB": "NCAAB_FOUL", "NHL": "NHL_PENALTY",
                "MLB": "MLB_SHORT_START", "NFL": "NFL_EXIT", "NCAAF": "NCAAF_NONE"}
# Static bound table (report section 4), in probability points.
BOUND_PP = {"NBA": -0.3, "NCAAB": -0.4, "NHL": -0.1, "MLB": -0.95, "NFL": -1.2, "NCAAF": 0.0}
MIN_PRIOR_ROWS = {"NBA": 300, "NCAAB": 200, "NHL": 500, "MLB": 300, "NFL": 300}


def trouble_event(sport: str, r: dict) -> bool:
    if sport == "NBA":
        return r["q1_pf"] >= 2 or r["h1_pf"] >= 3
    if sport == "NCAAB":
        return r["h1_pf_all"] >= 2
    if sport == "NHL":
        return r["minors"] >= 2 or r["majors"] >= 1 or r["misconducts"] >= 1
    if sport == "MLB":
        return r["batters_faced"] <= 18
    if sport == "NFL":
        m = r.get("prior_mean_share")
        return m is not None and r["snap_share"] < 0.5 * m
    raise ValueError(f"no trouble model for {sport}")


def is_regular(sport: str, r: dict) -> bool:
    """Population filters from report section 6, using as-of fields only."""
    if sport in ("NBA", "NCAAB"):
        return r.get("started") == 1 and (r.get("b10") or 0) >= 24 and r.get("asof_n", 0) >= (8 if sport == "NCAAB" else 5)
    if sport == "NHL":
        return r.get("asof_n", 0) >= 10 and (r.get("t10") or 0) >= 900
    if sport == "MLB":
        return r.get("asof_n", 0) >= 3
    if sport == "NFL":
        m = r.get("prior_mean_share")
        return r.get("asof_n", 0) >= 4 and m is not None and m >= (0.9 if r.get("pos") == "QB" else 0.6)
    return False


def shrunk_rate(events: int, n: int, league_rate: float, k: float) -> float:
    return (events + k * league_rate) / (n + k)


def groupby_date(rows):
    rows = sorted(rows, key=lambda r: r["date"])
    for d, g in groupby(rows, key=lambda r: r["date"]):
        yield d, list(g)


def build_asof(rows: list[dict], sport: str) -> list[dict]:
    """Strictly-earlier features. Every row on a date is featurised before the state updates.

    The NHL league counter in the jq reference counts every skater-game, not only regulars;
    `league_all_rows=True` reproduces that.
    """
    league_all_rows = sport == "NHL"
    N, E = SEED[sport]
    state: dict[str, dict] = {}
    out = []
    for _, group in groupby_date(rows):
        # MLB in the jq reference shrinks toward a fixed 15% short-start rate, and its
        # history key is season|pitcher (pass player = f"{season}|{pitcher}").
        L = 0.15 if sport == "MLB" else E / N
        feats = []
        for r in group:
            h = state.get(r["player"], {"n": 0, "e": 0})
            row = {**r, "asof_n": h["n"], "league_rate": L,
                   "asof_rate": shrunk_rate(h["e"], h["n"], L, LEAGUE_K[sport])}
            feats.append(row)
        out.extend(feats)
        for r, f in zip(group, feats):
            ev = trouble_event(sport, r)
            h = state.setdefault(r["player"], {"n": 0, "e": 0})
            h["n"] += 1
            h["e"] += int(ev)
            if league_all_rows or is_regular(sport, f):
                N += 1
                E += int(ev)
    return out


def quantile_floor(values: list[float], q: float) -> float:
    s = sorted(values)
    return s[int((len(s) - 1) * q)]


def add_flags(rows: list[dict], sport: str, q: float = 0.8) -> list[dict]:
    """Expanding cut: q-quantile of asof_rate over regular rows on earlier dates."""
    reg = [r for r in rows if is_regular(sport, r)]
    out, prior = [], []
    for _, group in groupby_date(reg):
        today = [r["asof_rate"] for r in group]
        src = prior if len(prior) >= MIN_PRIOR_ROWS[sport] else today
        cut = quantile_floor(src, q)
        for r in group:
            out.append({**r, "cut_q80": cut, "flag": r["asof_rate"] >= cut})
        prior.extend(today)
    return out


def shadow_row(leg: dict, feat: dict, sport: str, built_at_utc: str, ladder_has_exit: bool) -> dict:
    assert sport in CORE_SPORTS
    assert feat["feature_asof_date"] < leg["slate_date"], "feature must predate the slate"
    flag = bool(feat.get("flag"))
    return {
        "schema": SCHEMA, "built_at_utc": built_at_utc, "slate_date": leg["slate_date"], "sport": sport,
        "event_id": leg["event_id"], "player_id": leg["player_id"], "ticker": leg.get("ticker"),
        "side": leg.get("side", "yes"), "rung": leg.get("rung"),
        "trouble_kind": TROUBLE_KIND[sport], "asof_n": feat.get("asof_n"), "asof_rate": feat.get("asof_rate"),
        "league_rate": feat.get("league_rate"), "cut_q80": feat.get("cut_q80"), "flag": flag,
        "feature_asof_date": feat["feature_asof_date"], "bound_pp": BOUND_PP[sport],
        "ladder_has_exit_component": ladder_has_exit,
        "lint": "EXIT_TAIL_UNMODELLED" if (flag and not ladder_has_exit) else "OK",
        "mid": leg.get("mid"), "ask": leg.get("ask"), "postmortem_tag": None,
    }


def exit_short(sport: str, r: dict) -> bool:
    if sport in ("NBA", "NCAAB"):
        return r["minutes"] <= r["b10"] - 6
    if sport == "NHL":
        return r["toi"] <= r["t10"] - 180
    if sport == "MLB":
        return r["batters_faced"] <= 18
    if sport == "NFL":
        return r["snap_share"] < 0.5 * r["prior_mean_share"]
    return False


def postmortem_tag(sport: str, realised: dict, leg_missed: bool, cla509_tag: str | None = None) -> str | None:
    """Report section 7. Only missed YES floors (or busted NO ceilings, research only) are tagged."""
    if not leg_missed:
        return None
    if sport == "NCAAF":
        return cla509_tag or "OTHER"
    ev = trouble_event(sport, realised)
    short = exit_short(sport, realised)
    if sport == "MLB":
        # Without inning-level pitch counts, a short start is the event; trouble vs other is not separable.
        return "TROUBLE_EXIT" if short else (cla509_tag or "OTHER")
    if ev and short:
        return "TROUBLE_EXIT"
    if short:
        return "EXIT_OTHER"
    if ev:
        return "TROUBLE_NO_EXIT"
    return cla509_tag or "OTHER"


def main() -> None:
    ap = argparse.ArgumentParser(description="CLA-517 shadow trouble-rate rows (research only)")
    ap.add_argument("--sport", required=True, choices=[s for s in CORE_SPORTS if s != "NCAAF"])
    ap.add_argument("--history", required=True, help="JSONL of realised player-games before the slate")
    ap.add_argument("--out", required=True, help="output JSONL of as-of feature rows with flags")
    a = ap.parse_args()
    rows = [json.loads(x) for x in Path(a.history).read_text().splitlines() if x.strip()]
    feats = add_flags(build_asof(rows, a.sport), a.sport)
    with open(a.out, "w") as fh:
        for r in feats:
            fh.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
