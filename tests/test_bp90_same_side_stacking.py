"""BP-90 / CoS-104: fail-closed guard against same-side ML/spread stacking."""
import pytest

from research.live_snipe import preplacement_gate as g
from scripts import place_combo as pc


def leg(ticker, side="yes", **extra):
    d = {
        "ticker": ticker, "market_ticker": ticker, "series": ticker.split("-")[0],
        "event_ticker": "-".join(ticker.split("-")[:2]),
        "side": side, "side_ask": 0.90, "ask": 0.90, "side_bid": 0.88,
        "model_p": 0.96, "model_floor": 0.80,
        "has_model": True, "model_source": "alt_ladder",
    }
    d.update(extra)
    return d


def build(pairs):
    return [leg(t, s) for t, s in pairs]


def gate(legs, **kw):
    return g.validate_pregame_ticket(
        {"ticket_id": "BP90_T", "slate_date": "2026-12-26", "stake": 1.0,
         "model_floor": 0.80, "legs": legs},
        load_slate_history=False, require_cash=False, allow_ncaab=True, **kw,
    )


UNC = "KXNCAAMBGAME-26DEC26UNCILL-UNC"
ILL_SPREAD = "KXNCAAMBSPREAD-26DEC26UNCILL-ILL4"
DET = "KXNBAGAME-26DEC26DETCHI-DET"
DET_SPREAD = "KXNBASPREAD-26DEC26DETCHI-DET4"
CHI = "KXNBAGAME-26DEC26DETCHI-CHI"
CHI_SPREAD = "KXNBASPREAD-26DEC26DETCHI-CHI7"
MIN = "KXNFLGAME-26DEC26WASMIN-MIN"
WAS_SPREAD = "KXNFLSPREAD-26DEC26WASMIN-WAS4"
TOTAL = "KXNBATOTAL-26DEC26DETCHI-250"
PROP = "KXNBAREBPROT-26DEC26DETCHI-DETCUNNINGHAM2-4"
OTHER_PROP = "KXNBAREBPROT-26DEC26BOSNYK-BOSJTATUM0-6"


BLOCKED = [
    ((UNC, "yes"), (ILL_SPREAD, "no"), "NCAAB", "26DEC26UNCILL", "UNC"),
    ((UNC, "yes"), ("KXNCAAMBSPREAD-26DEC26UNCILL-UNC4", "yes"), "NCAAB", "26DEC26UNCILL", "UNC"),
    (("KXNCAAMBGAME-26DEC26UNCILL-ILL", "no"), (ILL_SPREAD, "no"), "NCAAB", "26DEC26UNCILL", "UNC"),
    ((DET, "yes"), (CHI_SPREAD, "no"), "NBA", "26DEC26DETCHI", "DET"),
    ((MIN, "yes"), (WAS_SPREAD, "no"), "NFL", "26DEC26WASMIN", "MIN"),
    ((DET, "yes"), (DET_SPREAD, "yes"), "NBA", "26DEC26DETCHI", "DET"),
    ((CHI, "no"), (CHI_SPREAD, "no"), "NBA", "26DEC26DETCHI", "DET"),
    ((DET_SPREAD, "yes"), ("KXNBASPREAD-26DEC26DETCHI-DET8", "yes"), "NBA", "26DEC26DETCHI", "DET"),
    ((DET_SPREAD, "yes"), (CHI_SPREAD, "no"), "NBA", "26DEC26DETCHI", "DET"),
    ((DET, "yes"), (CHI, "no"), "NBA", "26DEC26DETCHI", "DET"),
    (("KXNHLGAME-26DEC26LASJ-LA", "yes"), ("KXNHLSPREAD-26DEC26LASJ-SJ2", "no"),
     "NHL", "26DEC26LASJ", "LA"),
    (("KXNCAAFGAME-26DEC26ILLUNC-UNC", "yes"), ("KXNCAAFSPREAD-26DEC26ILLUNC-ILL4", "no"),
     "NCAAF", "26DEC26ILLUNC", "UNC"),
    (("KXNCAABGAME-26DEC26UNCILL-UNC", "yes"), (ILL_SPREAD, "no"),
     "NCAAB", "26DEC26UNCILL", "UNC"),
    ((DET, "yes"), ("KXNBA1HSPREAD-26DEC26DETCHI-DET2", "yes"),
     "NBA", "26DEC26DETCHI", "DET"),
]


@pytest.mark.parametrize("first,second,sport,game,team", BLOCKED)
def test_same_side_game_line_stacks_blocked(first, second, sport, game, team):
    # Different caller-supplied game keys must not split one Kalshi game.
    legs = [leg(*first, game_key="A"), leg(*second, game_key="B")]
    for result in (g.validate_same_side_game_line_stacking(legs), gate(legs)):
        assert not result.allowed
        hits = [r for r in result.reasons if r.startswith("same_side_game_line_stack ")]
        assert len(hits) == 1, result.reasons
        for token in (first[0], second[0], sport, game, team):
            assert token in hits[0]


ALLOWED = [
    [(DET, "yes"), (TOTAL, "no")],
    [(DET_SPREAD, "yes"), (TOTAL, "yes")],
    [(DET, "yes"), (PROP, "yes")],
    [(CHI_SPREAD, "no"), (PROP, "yes")],
    [(UNC, "yes"), ("KXNCAAMBTOTAL-26DEC26UNCILL-180", "no")],
    [(DET, "yes"), (OTHER_PROP, "yes")],
    [(DET_SPREAD, "yes"), (OTHER_PROP, "yes")],
    [(CHI, "no"), (OTHER_PROP, "yes")],
    [(DET, "yes"), (MIN, "yes")],
    [(DET_SPREAD, "yes"), (WAS_SPREAD, "no")],
    [(UNC, "yes"), ("KXNHLGAME-26DEC26LASJ-SJ", "no")],
    [(DET, "yes"), ("KXNBASPREAD-26DEC27DETCHI-DET4", "yes")],
    [(DET, "yes"), (CHI, "yes")],
    [(TOTAL, "yes"), (PROP, "yes")],
]


@pytest.mark.parametrize("pairs", ALLOWED)
def test_non_stacking_combinations_allowed(pairs):
    legs = build(pairs)
    direct = g.validate_same_side_game_line_stacking(legs)
    assert direct.allowed, direct.reasons
    result = gate(legs)
    assert not any(r.startswith("same_side_game_line_") for r in result.reasons), result.reasons


@pytest.mark.parametrize("pairs", [
    [(DET, "yes"), (TOTAL, "no")],
    [(DET_SPREAD, "yes"), (PROP, "yes")],
    [(DET, "yes"), ("KXNBAGAME-26DEC26BOSNYK-BOS", "yes")],
])
def test_non_stacking_full_ticket_allowed(pairs):
    result = gate(build(pairs))
    assert result.allowed, result.reasons


@pytest.mark.parametrize("ticker,side,expected", [
    (UNC, "yes", ("NCAAB", "26DEC26UNCILL", "UNC")),
    (UNC, "no", ("NCAAB", "26DEC26UNCILL", "ILL")),
    (ILL_SPREAD, "yes", ("NCAAB", "26DEC26UNCILL", "ILL")),
    (ILL_SPREAD, "no", ("NCAAB", "26DEC26UNCILL", "UNC")),
    ("KXNHLGAME-26DEC26LASJ-SJ", "NO", ("NHL", "26DEC26LASJ", "LA")),
    ("KXMLBGAME-26SEP231840MILPHI-MIL", "yes", ("MLB", "26SEP231840MILPHI", "MIL")),
    (TOTAL, "yes", None),
    (PROP, "yes", None),
])
def test_parse_game_line_direction(ticker, side, expected):
    assert g.parse_game_line_direction(leg(ticker, side)) == expected


@pytest.mark.parametrize("bad", [
    leg("KXNBAGAME-26DEC26DETCHI", "yes"),
    leg("KXNBAGAME-26DEC26DETCHI-BOS", "yes"),
    leg("KXNBASPREAD-26DEC26DETCHI-DET", "yes"),
    leg("KXNBASPREAD-26DEC26DETCHI-DET4-X", "yes"),
    leg("KXNBAGAME-BAD-DET", "yes"),
    leg(DET, ""),
    leg(DET, "maybe"),
    leg(DET, "yes", market_ticker=CHI),
    leg("KXNCAAMBSPREAD-26DEC26UNCIL-ILL4", "no"),
    leg("KXNCAAFGAME-26DEC26ABCABC-ABC", "yes"),
    {"event_ticker": "KXNBAGAME-26DEC26DETCHI", "side": "yes"},
])
def test_unparseable_game_lines_fail_closed(bad):
    legs = [bad, leg(OTHER_PROP)]
    for result in (g.validate_same_side_game_line_stacking(legs), gate(legs)):
        assert not result.allowed
        assert any(r.startswith("same_side_game_line_unparseable") for r in result.reasons), result.reasons


def test_market_ticker_only_and_protected_series():
    legs = [
        {"market_ticker": DET, "side": "yes"},
        {"market_ticker": "KXNBASPREADPROT-26DEC26DETCHI-CHI7", "side": "no"},
    ]
    result = g.validate_same_side_game_line_stacking(legs)
    assert not result.allowed
    assert any(r.startswith("same_side_game_line_stack ") for r in result.reasons)


def test_stacking_has_no_correlation_override():
    legs = build([(DET, "yes"), (CHI_SPREAD, "no")])
    ticket = {"ticket_id": "BP90_O", "slate_date": "2026-12-26", "stake": 1.0,
              "model_floor": 0.80, "legs": legs, "correlation_modeled": True,
              "owner_requested": True}
    result = g.validate_pregame_ticket(
        ticket, load_slate_history=False, require_cash=False,
        allow_correlated_nhl_stack=True, enforce_bp87_slate_guards=False)
    assert not result.allowed
    assert any(r.startswith("same_side_game_line_stack ") for r in result.reasons)


@pytest.mark.parametrize("enabled", [True, False])
def test_place_combo_refuses_stack_before_any_api_call(tmp_path, monkeypatch, enabled):
    import test_place_combo as tp

    legs = build([(DET, "yes"), (CHI_SPREAD, "no")])
    client = tp.MockClient()
    calls = []
    original = pc._ppg_pregame

    def spy(*args, **kwargs):
        calls.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(pc, "_ppg_pregame", spy)
    result = pc.place_combo(
        legs, ticket_id="BP90_STACK", placer="tests/test_bp90_same_side_stacking.py",
        posted_mult=1.0 / 0.81, now=tp.FRESH, alt_ladder_params=tp.W1_PARAMS,
        client=client, live=False, dry_run=True,
        ledger_path=tmp_path / "refusals.jsonl",
        combos_path=tmp_path / "combos.jsonl",
        preplacement_gate=enabled,
    )
    assert not result.allowed and not result.placed
    assert any("same_side_game_line_stack" in r for r in result.reasons), result.reasons
    assert client.calls == []
    assert bool(calls) is enabled
