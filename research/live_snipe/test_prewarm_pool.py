import json
from datetime import datetime
from zoneinfo import ZoneInfo

from research.live_snipe import prewarm_pool as pw

PT = ZoneInfo("America/Los_Angeles")
NOW = datetime(2026, 12, 26, 19, 0, tzinfo=PT)
PROT = "Important Information: This Contract is designated as protected."


def mk(ticker, ya, yb, na=None, nb=None, title="", fs=None, prot=False, status="active"):
    na = round(1 - yb, 2) if na is None else na
    nb = round(1 - ya, 2) if nb is None else nb
    return {"ticker": ticker, "event_ticker": "-".join(ticker.split("-")[:2]), "status": status,
            "yes_ask_dollars": str(ya), "yes_bid_dollars": str(yb), "no_ask_dollars": str(na),
            "no_bid_dollars": str(nb), "yes_sub_title": title, "floor_strike": fs,
            "rules_secondary": PROT if prot else "", "occurrence_datetime": "2026-12-27T04:00:00Z"}


def test_sport_and_kind_filters():
    assert pw.series_sport("KXNBAPTSPROT") == "nba"
    assert pw.series_sport("KXNCAAFGAME") == "ncaaf"
    assert pw.series_sport("KXNCAAMBGAME") == "ncaab"
    assert pw.series_sport("KXNCAAWBGAME") is None
    assert pw.series_sport("KXEPLGAME") is None
    assert pw.series_sport("KXATPMATCH") is None
    assert pw.market_kind("KXNBAPTSPROT") == "prot_prop"
    assert pw.market_kind("KXNHLTOTAL") == "game_total"
    assert pw.market_kind("KXNHLTEAMTOTAL") == "team_total"
    assert pw.market_kind("KXNBA1HTOTAL") == "game_total"  # GB-214: calibrated NBA 1H live
    assert pw.market_kind("KXNHL1PTOTAL") is None  # GB-214: NHL 1P shadow-only
    assert pw.market_kind("KXNBA2HTOTAL") == "game_total"  # GB-216: calibrated NBA 2H live
    assert pw.market_kind("KXNHL2PTOTAL") is None  # NHL periods shadow-only
    assert pw.event_date_token("KXNBAGAME-26DEC26DETCHI") == "26DEC26"


def test_candidates_rules():
    mbs = {
        "KXNBAPTSPROT": [mk("KXNBAPTSPROT-26DEC26DETCHI-DETAPLAYER1-10", 0.95, 0.93, title="A Player: 10+", fs=9.5, prot=True),
                         mk("KXNBAPTSPROT-26DEC26DETCHI-DETBPLAYER2-10", 0.95, 0.93, title="B Player: 10+", fs=9.5, prot=False)],
        "KXNBAPTS": [mk("KXNBAPTS-26DEC26DETCHI-DETCPLAYER3-30", 0.30, 0.28, na=0.90, nb=0.88, title="C Player: 30+")],
        "KXNBASPREAD": [mk("KXNBASPREAD-26DEC26DETCHI-CHI12", 0.08, 0.06, na=0.94, nb=0.92, title="Chicago wins by over 11.5", fs=11.5)],
        "KXEPLTOTAL": [mk("KXEPLTOTAL-26DEC26ARSCHE-5", 0.05, 0.03, na=0.96, nb=0.94)],
    }
    legs, rej = pw.build_candidates(mbs, NOW)
    keys = {(l["ticker"], l["side"]) for l in legs}
    assert ("KXNBAPTSPROT-26DEC26DETCHI-DETAPLAYER1-10", "yes") in keys
    assert ("KXNBAPTSPROT-26DEC26DETCHI-DETBPLAYER2-10", "yes") not in keys  # not protected
    assert not any(t.startswith("KXNBAPTS-") for t, s in keys)  # unprotected / player market ignored
    assert ("KXNBASPREAD-26DEC26DETCHI-CHI12", "no") in keys
    assert not any("KXEPL" in t for t, s in keys)
    assert all(not (l["side"] == "no" and l["kind"] == "prot_prop") for l in legs)


def test_collapse_and_dedupe():
    legs = [
        {"ticker": "KXNBAPTSPROT-26DEC26DETCHI-DETAPLAYER1-10", "side": "yes", "kind": "prot_prop", "series": "KXNBAPTSPROT",
         "player": "A Player", "rung": 10, "side_ask": 0.95, "game_key": "26DEC26DETCHI"},
        {"ticker": "KXNBAPTSPROT-26DEC26DETCHI-DETAPLAYER1-15", "side": "yes", "kind": "prot_prop", "series": "KXNBAPTSPROT",
         "player": "A Player", "rung": 15, "side_ask": 0.88, "game_key": "26DEC26DETCHI"},
        {"ticker": "KXNBATOTAL-26DEC26DETCHI-240", "side": "no", "kind": "game_total", "series": "KXNBATOTAL",
         "side_ask": 0.93, "game_key": "26DEC26DETCHI", "line": 239.5},
        {"ticker": "KXNBATEAMTOTAL-26DEC26DETCHI-DET130", "side": "no", "kind": "team_total", "series": "KXNBATEAMTOTAL",
         "side_ask": 0.91, "game_key": "26DEC26DETCHI", "team": "DET", "line": 129.5},
    ]
    col, dropped = pw.collapse_alternates(legs)
    assert len(col) == 3 and len(dropped) == 1
    kept, dd = pw.dedupe_same_game(col)
    totals = [l for l in kept if l["side"] == "no" and l["kind"] in ("game_total", "team_total")]
    assert len(totals) == 2  # GB-214: pool keeps distinct game_total + team_total markets; ticket builder checks conflicts


def test_model_pmf_and_quantiles():
    assert pw._pmf_ge([0.1, 0.2, 0.3, 0.4], 2) == 0.7
    q = [float(i) for i in range(1, 100)]
    p = pw._quantile_gt(q, 50)
    assert 0.45 < p < 0.55


def test_combine_probs_flags():
    l = {"side_ask": 0.9}
    pw.combine_probs(l)
    assert l["prob_source"] == "NO_MODEL_P" and l["best_p"] is None
    l = {"side_ask": 0.9, "model_p": 0.9, "sharp_p": 0.8}
    pw.combine_probs(l)
    assert l["prob_source"] == "model+sharp" and abs(l["best_p"] - 0.85) < 1e-9


def test_normal_tail_monotone():
    p_main = 0.5
    assert pw.normal_tail_under(6.0, 9.5, "nhl", p_main) > 0.9
    assert pw.normal_tail_under(6.0, 4.5, "nhl", p_main) < 0.5


def test_rungs_nested_and_get_only():
    pool = [{"ticker": "T%d" % i, "side": "yes", "side_ask": 0.95, "best_p": 0.9} for i in range(80)]
    r = pw.build_rungs(pool)
    assert len(r[100]) <= len(r[250]) <= len(r[500]) <= len(r[1000]) == 80
    g = pw.GetOnly(lambda m, p, b=None: (200, {}))
    try:
        g("POST", "/x")
        assert False
    except RuntimeError:
        pass
    assert g.non_get == 1


def test_team_match_abbrev():
    assert pw._team_match("Los Angeles C", "Los Angeles Clippers")
    assert pw._team_match("Detroit", "Detroit Pistons")
    assert not pw._team_match("Boston", "Detroit Pistons")


# ---------------------------------------------------------------- LPS upgrades

def test_prewarm_builds_moneyline_yes_team_total_yes_and_extreme_tails_only():
    mbs = {
        "KXNBAGAME": [mk("KXNBAGAME-26DEC26DETCHI-CHI", 0.90, 0.88, title="Chicago")],
        "KXNBATEAMTOTAL": [mk("KXNBATEAMTOTAL-26DEC26DETCHI-CHI120", 0.88, 0.86, fs=119.5)],
        "KXNHLTOTAL": [mk("KXNHLTOTAL-26DEC26UTALA-10", 0.06, 0.04, na=0.94, nb=0.92, fs=9.5),
                       mk("KXNHLTOTAL-26DEC26VANCGY-9", 0.10, 0.08, na=0.90, nb=0.88, fs=8.5)],
        "KXNBATOTAL": [mk("KXNBATOTAL-26DEC27UTASAC-262", 0.06, 0.04, na=0.94, nb=0.92, fs=261.5),
                       mk("KXNBATOTAL-26DEC27MEMLAL-249", 0.08, 0.06, na=0.92, nb=0.90, fs=248.5)],
        "KXNCAAMBGAME": [mk("KXNCAAMBGAME-26DEC26DUKEUNC-DUKE", 0.90, 0.88)],
    }
    legs, rej = pw.build_candidates(mbs, NOW)
    keys = {(l["ticker"], l["side"]) for l in legs}
    assert ("KXNBAGAME-26DEC26DETCHI-CHI", "yes") in keys
    assert ("KXNBATEAMTOTAL-26DEC26DETCHI-CHI120", "yes") in keys
    assert ("KXNHLTOTAL-26DEC26UTALA-10", "no") in keys
    assert ("KXNBATOTAL-26DEC27UTASAC-262", "no") in keys
    assert ("KXNHLTOTAL-26DEC26VANCGY-9", "no") not in keys  # tighter rung never used
    assert ("KXNBATOTAL-26DEC27MEMLAL-249", "no") not in keys
    assert ("KXNCAAMBGAME-26DEC26DUKEUNC-DUKE", "yes") in keys
    disabled, _ = pw.build_candidates(mbs, NOW, include_ncaab=False)
    assert not any("NCAAMB" in l["ticker"] for l in disabled)
    tails = [l for l in legs if l["kind"] == "game_total"]
    assert all(l["leg_type"] == "tail_total_no" for l in tails)
    compat = pw.placer_compatible([dict(l, fetch_ok=True) for l in legs])
    assert {l["ticker"] for l in compat} == {l["ticker"] for l in legs}  # ML/TT YES now placer-compatible


def test_tail_vetting_marks_and_drops(monkeypatch):
    from research.live_snipe import tail_total_boosters as tb

    class V:
        def __init__(self, ok, reasons):
            self.ok, self.reasons = ok, reasons

    def fake_eval(leg, **ctx):
        return V(leg["ticker"].endswith("-262"), [] if leg["ticker"].endswith("-262") else ["goalies_unconfirmed"])
    monkeypatch.setattr(tb, "evaluate_tail_total_booster", fake_eval)
    legs = [
        {"ticker": "KXNBATOTAL-26DEC27UTASAC-262", "side": "no", "kind": "game_total", "sport": "NBA",
         "game_key": "26DEC27UTASAC", "side_ask": 0.94, "sharp_p": 0.95, "leg_type": "tail_total_no"},
        {"ticker": "KXNHLTOTAL-26DEC27DALMTL-10", "side": "no", "kind": "game_total", "sport": "NHL",
         "game_key": "26DEC27DALMTL", "side_ask": 0.93, "sharp_p": 0.95, "leg_type": "tail_total_no"},
        {"ticker": "KXNBAPTSPROT-26DEC26DETCHI-A-10", "side": "yes", "kind": "prot_prop", "sport": "NBA",
         "game_key": "26DEC26DETCHI", "side_ask": 0.95},
    ]
    game_idx = {"nba": [{"home": "Sacramento Kings", "away": "Utah Jazz", "h2h": {},
                         "totals": {233.5: {"over": {"pin": 0.5}, "under": {"pin": 0.5}}}}],
                "nhl": [{"home": "Montreal Canadiens", "away": "Dallas Stars", "h2h": {},
                         "totals": {6.5: {"over": {"pin": 0.5}, "under": {"pin": 0.5}}}}]}
    names = {("nba", "26DEC27UTASAC"): {"UTA": "Utah", "SAC": "Sacramento"},
             ("nhl", "26DEC27DALMTL"): {"DAL": "Dallas", "MTL": "Montreal"}}
    kept, dropped = pw.vet_tail_total_legs(legs, game_idx, names, {})
    assert [l["ticker"] for l in kept] == ["KXNBATOTAL-26DEC27UTASAC-262", "KXNBAPTSPROT-26DEC26DETCHI-A-10"]
    assert kept[0]["tail_vetted"] is True and kept[0]["consensus_total"] == 233.5
    assert dropped[0]["ticker"] == "KXNHLTOTAL-26DEC27DALMTL-10" and dropped[0]["stage"] == "tail_vet"


def test_consensus_from_sharp_index_picks_balanced_main_line():
    idx = {"nhl": [{"home": "B", "away": "A", "h2h": {},
                    "totals": {9.5: {"over": {"x": 0.2}}, 6.5: {"over": {"x": 0.5}}, 5.5: {"over": {"x": 0.62}}}}]}
    out = pw._consensus_from_sharp_index(idx)
    assert out["nhl"][0]["total"] == 6.5
