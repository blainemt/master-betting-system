#!/usr/bin/env python3
"""CLA-578 shadow linter v2: cross-sport dependence-cluster rule (fixes CLA-549 v1 defects D1-D8).

Research/shadow only. Never imported by production code, never places orders, never sends
RFQs, never opens any SQLite database, reads only stdin (or a registry JSONL path given on the
command line). NOT EXECUTED in the runner that wrote it (python3 needed approval). Run
`python3 cla578_cluster_rule_v2.py --selftest` before any use.

Input (stdin, one JSON object per line): {"ticket_id": ..., "context": "live"|"research",
  "protected_picks": true, "legs": [{ticker, side, sport, ask, bid?, mid?, width?, model_p?}]}
Output: one `cla578.cluster_rule.v2` row per line.
"""
from __future__ import annotations

import json
import math
import re
import sys

CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
SPORT_CODE = r"(NBA|NFL|NHL|MLB|NCAAF|NCAAMB|NCAAWB)"
# D2 fix: exact pattern for line series. A substring test made every KXMLB* series a line
# ("ML") and the player series KXNFL1HTD a line ("1H").
LINE_SERIES_RE = re.compile(
    r"^KX" + SPORT_CODE
    + r"((1H|1Q|1P|F5)(GAME|SPREAD|TOTAL|TEAMTOTAL)?|(GAME|SPREAD|TOTAL|TEAMTOTAL|TOTALPRECISE|RL|WINMARGIN))$"
)
LINE_KINDS = {"game", "spread", "total", "team_total", "teamtotal", "winmargin"}
# D1 fix: player blocks may end in a jersey number or a two-letter position code.
PLAYER_SUFFIX_RE = re.compile(r"([0-9]+|PG|SG|SF|PF)$")
TWO_LETTER_TEAMS = {"LA", "SJ", "TB", "NJ", "KC", "LV", "NO", "NE", "SF", "GB"}

RHO_LINE = {"nba": 0.16, "ncaab": 0.21, "nhl": 0.11, "nfl": 0.0, "ncaaf": 0.0, "mlb": 0.0}
PROT_FLOOR = 0.96          # standing finding (CLA-276/296), checked on the MID (D4)
PROT_MAX_WIDTH = 0.04      # quotes 5c and wider are a trap (CLA-125)
PROT_HAIRCUT = 0.06        # *PROT YES under 96c runs about 6 pp under (CLA-296)
PAD_ASK = 0.975
NHL_TOTAL_BASE = {"9": 0.926, "10": 0.952}   # NO Over 9.5 / 10.5 base rates (CLA-543 rungs)
UNMEASURED_PAD_SPORTS = {"nhl", "nfl", "ncaaf", "mlb"}


def load_registry_lines(path: str) -> set[str]:
    out = set()
    with open(path) as fh:
        for line in fh:
            if line.strip():
                row = json.loads(line)
                if row.get("kind") in LINE_KINDS:
                    out.add(row["series"])
    return out


def series_of(leg: dict) -> str:
    return leg["ticker"].split("-")[0]


def is_line(leg: dict, registry_lines: set[str] | None = None) -> bool:
    s = series_of(leg)
    if registry_lines and s in registry_lines:
        return True
    return bool(LINE_SERIES_RE.match(s))


def game_of(leg: dict) -> str:
    parts = leg["ticker"].split("-")
    return parts[1] if len(parts) > 1 else ""


def unit_key(leg: dict, registry_lines: set[str] | None = None) -> tuple[str, str]:
    parts = leg["ticker"].split("-")
    if not is_line(leg, registry_lines) and len(parts) >= 3:
        return ("P", PLAYER_SUFFIX_RE.sub("", parts[2]))
    return ("L", game_of(leg))


def teams_of(game: str) -> tuple[str, str] | None:
    """Split the team part of a game block such as 26DEC28NOPTOR. None if ambiguous (D8)."""
    t = game[7:]
    cands = []
    for i in range(2, len(t) - 1):
        a, b = t[:i], t[i:]
        ok_a = len(a) >= 3 or a in TWO_LETTER_TEAMS
        ok_b = len(b) >= 3 or b in TWO_LETTER_TEAMS
        if ok_a and ok_b and len(a) <= 4 and len(b) <= 4:
            cands.append((a, b))
    if len(cands) == 1:
        return cands[0]
    if (t[:3], t[3:]) in cands and len(t) == 6:
        return (t[:3], t[3:])
    return None


def team_of(leg: dict) -> str | None:
    parts = leg["ticker"].split("-")
    if len(parts) < 3:
        return None
    tt = teams_of(game_of(leg))
    if not tt:
        return None
    hits = [x for x in tt if parts[2].startswith(x)]
    return max(hits, key=len) if hits else None


def is_prot(leg: dict) -> bool:
    return "PROT" in series_of(leg)


def mid_of(leg: dict) -> float:
    if leg.get("mid") is not None:
        return float(leg["mid"])
    if leg.get("bid") is not None:
        return (float(leg["bid"]) + float(leg["ask"])) / 2
    return float(leg["ask"])


def width_of(leg: dict) -> float | None:
    if leg.get("width") is not None:
        return float(leg["width"])
    if leg.get("bid") is not None:
        return float(leg["ask"]) - float(leg["bid"])
    return None


def p_leg(leg: dict, registry_lines=None) -> float:
    m = mid_of(leg)
    if leg["side"] == "yes" and unit_key(leg, registry_lines)[0] == "P" and is_prot(leg) and m < PROT_FLOOR:
        m = max(0.0, m - PROT_HAIRCUT)
    return m


def stat_stem(leg: dict) -> str:
    s = re.sub(r"^KX" + SPORT_CODE, "", series_of(leg))
    return s.replace("PROT", "")


def lint(ticket: dict, registry_lines: set[str] | None = None) -> dict:
    legs = ticket["legs"]
    context = ticket.get("context", "research")
    flags: list[str] = []
    if not ticket.get("protected_picks", True):
        flags.append("PROTECTED_PICKS_OFF")
    clusters: dict[tuple, list[dict]] = {}
    leg_rows = []
    for leg in legs:
        sp = leg.get("sport")
        lf: list[str] = []
        if sp not in CORE:
            lf.append("OUT_OF_SCOPE_SPORT")
        if sp == "ncaab":
            lf.append("NCAAB_LIVE_EXCLUDED" if context == "live" else "NCAAB_RESEARCH_ONLY")
        uk = unit_key(leg, registry_lines)
        if not is_line(leg, registry_lines) and len(leg["ticker"].split("-")) < 3:
            lf.append("UNKNOWN_SERIES")
        yes_prop = leg["side"] == "yes" and uk[0] == "P"
        m, w = mid_of(leg), width_of(leg)
        if yes_prop and not is_prot(leg):
            lf.append("YES_PROP_NOT_PROT")
        if yes_prop and is_prot(leg) and (m < PROT_FLOOR or (w is not None and w > PROT_MAX_WIDTH + 1e-9)):
            lf.append("PROT_YES_WIDE_OR_MID_UNDER_96")
        if leg["ask"] >= PAD_ASK:
            if sp == "nba" and leg["side"] == "no" and stat_stem(leg) == "REB":
                lf.append("PAD_REB_NO_98")
            elif sp in UNMEASURED_PAD_SPORTS:
                lf.append("PAD_UNMEASURED")
        if sp == "nhl" and series_of(leg) == "KXNHLTOTAL" and leg["side"] == "no":
            k = leg["ticker"].split("-")[-1]
            base = NHL_TOTAL_BASE.get(k)
            if base is not None and m > base + 0.02 and leg.get("model_p") is None:
                lf.append("TAIL_ABOVE_BASE_RATE")
        clusters.setdefault((sp,) + uk, []).append(leg)
        leg_rows.append({"ticker": leg["ticker"], "side": leg["side"], "cluster": "|".join((str(sp),) + uk),
                         "team": team_of(leg) if uk[0] == "P" else None, "p_leg": round(p_leg(leg, registry_lines), 4),
                         "mid": round(m, 4), "width": w, "flags": lf})
        flags.extend(lf)

    stacked = {k: v for k, v in clusters.items() if len(v) >= 2}
    for (sp, kind, _), _v in stacked.items():
        flags.append("SAME_PLAYER_STACK" if kind == "P" else "LINE_CLUSTER_STACK")

    # S578-5: NBA opposing-team 3PT YES x REB YES pairs.
    n_opp = 0
    nba_yes = [(l, r) for l, r in zip(legs, leg_rows)
               if l.get("sport") == "nba" and l["side"] == "yes" and r["team"] and stat_stem(l) in ("3PT", "REB")]
    for i in range(len(nba_yes)):
        for j in range(i + 1, len(nba_yes)):
            (a, ra), (b, rb) = nba_yes[i], nba_yes[j]
            if game_of(a) == game_of(b) and ra["team"] != rb["team"] and {stat_stem(a), stat_stem(b)} == {"3PT", "REB"}:
                n_opp += 1
    if n_opp:
        flags.append("OPP_3PT_REB_YES")

    # D5 fix: lift line clusters only; player clusters use the product of haircut marginals.
    log_joint, log_indep = 0.0, 0.0
    for (sp, kind, _), v in clusters.items():
        ps = [p_leg(x, registry_lines) for x in v]
        prod = math.prod(ps)
        log_indep += math.log(max(prod, 1e-12))
        if kind == "L" and len(ps) > 1:
            rho = RHO_LINE.get(sp, 0.0)
            lift = sum(rho * math.sqrt(ps[i] * (1 - ps[i]) * ps[j] * (1 - ps[j]))
                       for i in range(len(ps)) for j in range(i + 1, len(ps)))
            prod = min(min(ps), prod + lift)
        log_joint += math.log(max(prod, 1e-12))

    ask_prod = math.prod(float(x["ask"]) for x in legs)
    ln_ask = sum(math.log(float(x["ask"])) for x in legs)
    ln_mid = sum(math.log(mid_of(x)) for x in legs)
    block_flags = {"PROTECTED_PICKS_OFF", "YES_PROP_NOT_PROT", "OUT_OF_SCOPE_SPORT", "NCAAB_LIVE_EXCLUDED"}
    fl = sorted(set(flags))
    return {
        "schema": "cla578.cluster_rule.v2",
        "ticket_id": ticket.get("ticket_id"),
        "context": context,
        "n_legs": len(legs),
        "n_games": len({game_of(x) for x in legs}),
        "n_clusters": len(clusters),
        "n_stacked_clusters": len(stacked),
        "n_opp_3pt_reb_pairs": n_opp,
        "p_joint_est": round(math.exp(log_joint), 6),
        "p_joint_indep": round(math.exp(log_indep), 6),
        "ask_product": round(ask_prod, 6),
        "posted_mult_at_ask": round(1 / ask_prod, 4) if ask_prod > 0 else None,
        "keep_ratio": round(ln_ask / ln_mid, 4) if ln_mid < 0 else None,
        "exp_misses_at_mid": round(sum(1 - p_leg(x, registry_lines) for x in legs), 3),
        "legs": leg_rows,
        "flags": fl,
        "verdict": "BLOCK" if block_flags & set(fl) else ("WARN" if fl else "OK"),
        "live_effect": "none (shadow)",
    }


def _selftest() -> None:
    # D1: position-suffix player block is a player, not a line.
    assert unit_key({"ticker": "KXNBA3PT-26DEC16LACCHA-LACMSTRUSSF-4"}) == ("P", "LACMSTRUS")
    assert unit_key({"ticker": "KXNBAPTS-26DEC16LACCHA-LACMSTRUS5-10"}) == ("P", "LACMSTRUS")
    # D2: MLB player props and NFL 1H TD scorer are players; MLB/NBA game lines are lines.
    assert unit_key({"ticker": "KXMLBKS-27APR01NYYBOS-NYYGCOLE45-7"})[0] == "P"
    assert unit_key({"ticker": "KXNFL1HTD-26DEC28DETNYG-DETJGIBBS26"})[0] == "P"
    assert unit_key({"ticker": "KXMLBTOTAL-27APR01NYYBOS-9"}) == ("L", "27APR01NYYBOS")
    assert unit_key({"ticker": "KXNBA1HSPREAD-26DEC23DALSAC-DAL19"}) == ("L", "26DEC23DALSAC")
    assert unit_key({"ticker": "KXNHLSPREAD-26DEC28SJTB-TB3"}) == ("L", "26DEC28SJTB")
    # D8: team parsing.
    assert teams_of("26DEC28NOPTOR") == ("NOP", "TOR")
    assert teams_of("26DEC28SJTB") == ("SJ", "TB")

    nhl_lines = [
        {"ticker": "KXNHLTOTAL-26DEC26PITCAR-10", "side": "no", "sport": "nhl", "ask": 0.94, "mid": 0.935},
        {"ticker": "KXNHLSPREAD-26DEC26PITCAR-PIT3", "side": "no", "sport": "nhl", "ask": 0.95, "mid": 0.945},
    ]
    out = lint({"legs": nhl_lines})
    assert out["n_clusters"] == 1 and "LINE_CLUSTER_STACK" in out["flags"], out
    # D7: exact value. prod = 0.935*0.945 = 0.883575; lift = 0.11*sqrt(0.935*0.065*0.945*0.055)
    # = 0.11*sqrt(0.0031588...) = 0.11*0.0562033... = 0.0061824; joint = 0.8897574.
    assert abs(out["p_joint_est"] - 0.889757) < 2e-6, out["p_joint_est"]
    assert abs(out["p_joint_indep"] - 0.883575) < 2e-6, out

    # D4: *PROT YES with a 98c ask but a 94.5c mid and a 7c width is flagged; haircut applies.
    prot = {"ticker": "KXNBAREBPROT-26DEC28NOPTOR-NOPYMISSI21-2", "side": "yes", "sport": "nba",
            "ask": 0.98, "bid": 0.91}
    o = lint({"legs": [prot]})
    assert "PROT_YES_WIDE_OR_MID_UNDER_96" in o["flags"] and o["verdict"] == "WARN", o
    assert abs(o["legs"][0]["p_leg"] - 0.885) < 1e-9, o

    # D3: NCAAB blocks only in live context.
    nc = {"ticker": "KXNCAAMBSPREAD-26DEC20DUKUNC-DUK12", "side": "no", "sport": "ncaab", "ask": 0.93, "mid": 0.925}
    assert lint({"legs": [nc], "context": "live"})["verdict"] == "BLOCK"
    assert lint({"legs": [nc], "context": "research"})["verdict"] == "WARN"

    # Unprotected YES prop is a BLOCK.
    bad = {"ticker": "KXNBAPTS-26DEC26DENLAL-DENNJOKIC15-20", "side": "yes", "sport": "nba", "ask": 0.97, "mid": 0.965}
    assert lint({"legs": [bad]})["verdict"] == "BLOCK"

    # D6: rebounds NO at 98c flagged; points NO at 98c not.
    reb_no = {"ticker": "KXNBAREB-26DEC26DENLAL-DENNJOKIC15-20", "side": "no", "sport": "nba", "ask": 0.98, "mid": 0.97}
    pts_no = {"ticker": "KXNBAPTS-26DEC26DENLAL-LALLJAMES23-40", "side": "no", "sport": "nba", "ask": 0.98, "mid": 0.97}
    assert "PAD_REB_NO_98" in lint({"legs": [reb_no]})["flags"]
    assert lint({"legs": [pts_no]})["flags"] == []

    # S578-5: opposing 3PT YES x REB YES pair (both *PROT, mids 0.965, widths 2c).
    a = {"ticker": "KXNBA3PTPROT-26DEC28NOPTOR-NOPJGREEN4-1", "side": "yes", "sport": "nba", "ask": 0.975, "bid": 0.955}
    b = {"ticker": "KXNBAREBPROT-26DEC28NOPTOR-TORRBARRETT9-2", "side": "yes", "sport": "nba", "ask": 0.975, "bid": 0.955}
    o = lint({"legs": [a, b]})
    assert o["n_opp_3pt_reb_pairs"] == 1 and "OPP_3PT_REB_YES" in o["flags"] and o["n_clusters"] == 2, o
    # Same player in two series is one cluster (no lift for player clusters).
    c = {"ticker": "KXNBAPTSPROT-26DEC28NOPTOR-NOPJGREEN4-10", "side": "yes", "sport": "nba", "ask": 0.975, "bid": 0.955}
    o = lint({"legs": [a, c]})
    assert "SAME_PLAYER_STACK" in o["flags"] and abs(o["p_joint_est"] - o["p_joint_indep"]) < 1e-12, o
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
        sys.exit(0)
    reg = None
    if "--registry" in sys.argv:
        reg = load_registry_lines(sys.argv[sys.argv.index("--registry") + 1])
    for line in sys.stdin:
        if line.strip():
            print(json.dumps(lint(json.loads(line), reg)))
