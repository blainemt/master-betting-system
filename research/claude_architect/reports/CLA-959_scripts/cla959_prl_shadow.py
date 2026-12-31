#!/usr/bin/env python3
"""CLA-959 price-relative light (PRL) shadow prototype.

NEVER EXECUTED. Python was refused in the runner that produced CLA-959, so
this file is a desk port of the inline jq stages in README.md. Run
`python3 cla959_prl_shadow.py --selftest` before trusting any output.

Display and audit only: nothing here selects, gates, vetoes or prices a leg.
Standard library only. Reads one JSONL path given on the command line; opens
no database and makes no network call.

Input leg fields: sport, ticker, side ("yes"/"no"), ask, bid, slate_date,
game, and for settled history rows y (0/1). Optional: build_ts, l10_h, l20_h,
light, stat.
"""
import json
import sys

TIGHT_C = 5.01          # jq: .w < 5.01 (width in cents)
K_SHRINK = 5            # jq: ps / (pn + 5)
MIN_N = 3               # jq: .pn > 2
CUT = 0.0299            # nominal cut is 0.03; the jq stages use the literal 0.0299
TEAM_SERIES = ("GAME", "SPREAD")
PROT_SPORTS = ("nba", "nfl")   # CLA-564: protected twins exist only here

# Realized next-game hit rate of quoted, tight 2026-27 NBA legs that were
# 20 of 20 on their side (CLA-959 section on the two-season map). Cells not
# listed have no quoted-universe caption yet.
QUOTED_CAPTION = {"Y|*|10|20": 0.912, "N|*|10|20": 0.921}


def tokens(ticker):
    return ticker.split("-")


def series_of(ticker):
    """Series token with a trailing PROT removed (series token only)."""
    s = tokens(ticker)[0]
    return s[:-4] if s.endswith("PROT") else s


def unit_key(sport, ticker):
    """sport|family|unit, or None for markets with no player or team token."""
    t = tokens(ticker)
    if len(t) == 4:                       # player prop: series-game-player-rung
        return "%s|%s|%s" % (sport, series_of(ticker), t[2])
    if len(t) == 3 and any(s in t[0] for s in TEAM_SERIES):
        team = "".join(c for c in t[2] if not c.isdigit())
        return "%s|TEAM|%s" % (sport, team)
    return None                           # game totals: handled per team pair


def mid_width(leg):
    mid = (leg["ask"] + leg["bid"]) / 2.0
    width_c = (leg["ask"] - leg["bid"]) * 100.0
    return mid, width_c


def side_sign(leg):
    return 1 if leg["side"] == "yes" else -1


def game_residuals(legs):
    """Per (unit key, game): mean of sign * (y - mid) over unique tight tickers."""
    acc = {}
    for leg in legs:
        if leg.get("y") is None:
            continue
        mid, width_c = mid_width(leg)
        if not width_c < TIGHT_C:
            continue
        key = unit_key(leg["sport"], leg["ticker"])
        if key is None:
            continue
        cell = acc.setdefault((key, leg["game"]), {"d": leg["slate_date"], "by_tk": {}})
        # one residual per ticker (jq unique_by on the ticker)
        cell["by_tk"].setdefault(leg["ticker"], side_sign(leg) * (leg["y"] - mid))
    rows = []
    for (key, game), cell in acc.items():
        vals = list(cell["by_tk"].values())
        rows.append({"k": key, "g": game, "d": cell["d"], "E": sum(vals) / len(vals), "nr": len(vals)})
    return rows


def asof_history(game_rows):
    """(unit key, game) -> (prior_sum, prior_n) over strictly earlier dates."""
    by_unit = {}
    for r in game_rows:
        by_unit.setdefault(r["k"], []).append(r)
    out = {}
    for key, rows in by_unit.items():
        rows.sort(key=lambda r: r["d"])
        s, n = 0.0, 0
        for r in rows:
            out[(key, r["g"])] = (s, n)
            s += r["E"]
            n += 1
    return out


def prl_x(sign, prior_sum, prior_n, k=K_SHRINK, min_n=MIN_N):
    """Shrunk history oriented to the leg side; None when history is short."""
    if prior_n is None or prior_n < min_n:
        return None
    return sign * prior_sum / (prior_n + k)


def bucket(x, cut=CUT):
    if x is None:
        return "NH"
    if x > cut:
        return "PG"
    if x < -cut:
        return "PR"
    return "PN"


def history_before(game_rows, key, date):
    """(prior_sum, prior_n) for a unit over games dated strictly before `date`.

    Use this for legs whose own game is not settled yet (the live shadow case);
    asof_history only has entries for games that already carry a residual.
    """
    vals = [r["E"] for r in game_rows if r["k"] == key and r["d"] < date]
    return (sum(vals), len(vals))


def light_caption(h10, h20, side, stat, table=None):
    """Quoted-universe hit rate for a light reading, or None if not measured."""
    table = QUOTED_CAPTION if table is None else table
    sd = "Y" if side == "yes" else "N"
    for key in ("%s|%s|%s|%s" % (sd, stat, h10, h20), "%s|*|%s|%s" % (sd, h10, h20)):
        if key in table:
            return table[key]
    return None


def market_class(leg):
    t = tokens(leg["ticker"])
    if len(t) == 4:
        if leg["side"] == "no":
            return "NO_CEILING"
        return "PROT_YES" if t[0].endswith("PROT") else "STD_YES"
    if any(s in t[0] for s in TEAM_SERIES):
        return "TEAM"
    return "TOTAL"


def placement_ticker(leg):
    """Protected twin for every YES player prop where a twin series exists."""
    t = tokens(leg["ticker"])
    if len(t) == 4 and leg["side"] == "yes" and leg["sport"] in PROT_SPORTS:
        if not t[0].endswith("PROT"):
            return "-".join([t[0] + "PROT"] + t[1:])
    return leg["ticker"]


def build_shadow_row(leg, hist):
    """hist is (prior_sum, prior_n) for this leg's unit before its game, or None."""
    mid, width_c = mid_width(leg)
    tight = width_c < TIGHT_C
    leg_p = mid if tight else None
    ps, pn = hist if hist is not None else (0.0, 0)
    x = prl_x(side_sign(leg), ps, pn)
    return {
        "build_ts": leg.get("build_ts"), "slate_date": leg["slate_date"],
        "sport": leg["sport"], "ticker": leg["ticker"], "side": leg["side"],
        "placement_ticker": placement_ticker(leg), "market_class": market_class(leg),
        "ask": leg["ask"], "bid": leg["bid"], "mid": mid, "width_c": width_c,
        "leg_p": leg_p, "qualifies_90": bool(leg_p is not None and leg_p > 0.8999),
        "l10_h": leg.get("l10_h"), "l20_h": leg.get("l20_h"), "light": leg.get("light"),
        "light_caption_rate": light_caption(leg.get("l10_h"), leg.get("l20_h"), leg["side"], leg.get("stat")),
        "prl_n": pn, "prl_x": x, "prl_bucket": bucket(x),
        "display_only": True, "result": None,
    }


def run(path):
    legs = [json.loads(line) for line in open(path) if line.strip()]
    ge = game_residuals(legs)
    for leg in legs:
        key = unit_key(leg["sport"], leg["ticker"])
        hist = history_before(ge, key, leg["slate_date"]) if key is not None else None
        print(json.dumps(build_shadow_row(leg, hist)))


def _leg(tk, side, ask, bid, d, g, y=None, sport="nba"):
    return {"sport": sport, "ticker": tk, "side": side, "ask": ask, "bid": bid,
            "slate_date": d, "game": g, "y": y}


def selftest():
    p = "AAAPLAYER1"
    legs = [
        _leg("KXNBAPTS-26DEC03AAABBB-%s-20" % p, "yes", 0.91, 0.89, "2026-12-03", "G1", 1),  # +0.10
        _leg("KXNBAPTS-26DEC03AAABBB-%s-30" % p, "no", 0.93, 0.91, "2026-12-03", "G1", 1),   # -0.08
        _leg("KXNBAPTS-26DEC05AAACCC-%s-20" % p, "yes", 0.90, 0.88, "2026-12-05", "G2", 0),  # -0.89
        _leg("KXNBAPTS-26DEC07AAADDD-%s-20" % p, "yes", 0.92, 0.90, "2026-12-07", "G3", 1),  # +0.09
        _leg("KXNBAPTS-26DEC07AAADDD-%s-25" % p, "yes", 0.95, 0.85, "2026-12-07", "G3", 0),  # 10c wide: dropped
        _leg("KXNBAPTS-26DEC09AAAEEE-%s-20" % p, "yes", 0.93, 0.91, "2026-12-09", "G4"),
        _leg("KXNBAPTS-26DEC09AAAEEE-%s-35" % p, "no", 0.94, 0.92, "2026-12-09", "G4"),
        _leg("KXNBAPTSPROT-26DEC09AAAEEE-%s-15" % p, "yes", 0.97, 0.95, "2026-12-09", "G4"),
    ]
    key = "nba|KXNBAPTS|" + p
    ge = {(r["k"], r["g"]): r for r in game_residuals(legs)}
    assert abs(ge[(key, "G1")]["E"] - 0.01) < 1e-9 and ge[(key, "G1")]["nr"] == 2
    assert abs(ge[(key, "G2")]["E"] + 0.89) < 1e-9
    assert abs(ge[(key, "G3")]["E"] - 0.09) < 1e-9 and ge[(key, "G3")]["nr"] == 1
    assert (key, "G4") not in ge                      # unsettled legs carry no residual
    hist = asof_history(list(ge.values()))
    assert hist[(key, "G1")] == (0.0, 0)
    s3, n3 = hist[(key, "G3")]
    assert n3 == 2 and abs(s3 + 0.88) < 1e-9
    assert bucket(prl_x(1, s3, n3)) == "NH"           # two prior games: no history
    # game 4 is unsettled, so its history comes from history_before
    s4, n4 = history_before(list(ge.values()), key, "2026-12-09")
    assert n4 == 3 and abs(s4 + 0.79) < 1e-9
    assert history_before(list(ge.values()), key, "2026-12-07") == hist[(key, "G3")]
    row_yes = build_shadow_row(legs[5], (s4, n4))
    row_no = build_shadow_row(legs[6], (s4, n4))
    row_prot = build_shadow_row(legs[7], (s4, n4))
    assert abs(row_yes["prl_x"] + 0.09875) < 1e-9 and row_yes["prl_bucket"] == "PR"
    assert abs(row_no["prl_x"] - 0.09875) < 1e-9 and row_no["prl_bucket"] == "PG"
    assert row_yes["placement_ticker"].startswith("KXNBAPTSPROT-") and row_yes["market_class"] == "STD_YES"
    assert row_no["placement_ticker"] == legs[6]["ticker"] and row_no["market_class"] == "NO_CEILING"
    assert row_prot["market_class"] == "PROT_YES" and row_prot["placement_ticker"] == legs[7]["ticker"]
    assert abs(row_yes["leg_p"] - 0.92) < 1e-9 and row_yes["qualifies_90"] and row_yes["display_only"]
    assert unit_key("nba", legs[7]["ticker"]) == key  # PROT twin shares the standard history
    assert unit_key("nhl", "KXNHLPTS-26DEC09WSHEDM-WSHAPROTAS21-1") == "nhl|KXNHLPTS|WSHAPROTAS21"
    assert unit_key("ncaab", "KXNCAAMBSPREAD-26DEC03MOSUARST-ARST33") == "ncaab|TEAM|ARST"
    assert unit_key("ncaab", "KXNCAAMBTOTAL-26DEC03MOSUARST-138") is None
    assert bucket(0.03) == "PG" and bucket(0.0299) == "PN" and bucket(-0.03) == "PR" and bucket(0.0) == "PN"
    wide = build_shadow_row(legs[4], None)
    assert wide["leg_p"] is None and not wide["qualifies_90"] and wide["prl_bucket"] == "NH"
    assert light_caption(10, 20, "yes", "pts") == 0.912 and light_caption(9, 18, "no", "reb") is None
    print("selftest ok")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        selftest()
    elif len(sys.argv) == 2:
        run(sys.argv[1])
    else:
        sys.exit("usage: cla959_prl_shadow.py --selftest | <legs.jsonl>")
