"""GB-213: alternate-rung retention, NFL game-line model wiring, NHL period abstain, coverage monitor helpers."""
from research.live_snipe import prewarm_pool as pw
from research.live_snipe import game_line_model as glm
from research.live_snipe import model_coverage_monitor as mcm


def test_spread_no_alternate_not_blocked_by_moneyline_yes():
    pool = [{"ticker": "KXNBAGAME-26DEC30BOSCHI-BOS", "side": "yes"},
            {"ticker": "KXNBASPREAD-26DEC30BOSCHI-CHI15", "side": "no"}]
    alt = {"ticker": "KXNBASPREAD-26DEC30BOSCHI-CHI5", "side": "no"}
    assert pw.alternate_conflicts_retained(alt, pool) is False


def test_team_total_alternate_not_blocked_by_other_side_of_other_line():
    pool = [{"ticker": "KXNBATEAMTOTAL-26DEC30BOSCHI-CHI94", "side": "yes"}]
    alt = {"ticker": "KXNBATEAMTOTAL-26DEC30BOSCHI-CHI122", "side": "no"}
    assert pw.alternate_conflicts_retained(alt, pool) is False


def test_same_market_opposite_side_still_conflicts():
    pool = [{"ticker": "KXNBATEAMTOTAL-26DEC30BOSCHI-CHI94", "side": "yes"}]
    alt = {"ticker": "KXNBATEAMTOTAL-26DEC30BOSCHI-CHI94", "side": "no"}
    assert pw.alternate_conflicts_retained(alt, pool) is True


def test_run_no_longer_drops_alternates_by_unit_side():
    import inspect
    src = inspect.getsource(pw.run)
    assert "alternate rung conflicts with retained side" not in src


def test_nfl_game_lines_are_supported():
    assert glm.SPORT_KEY.get("NFL") == "nfl"
    assert glm.PATHS.get("nfl") == "football/nfl"
    p = glm.parse_ticker("KXNFLSPREAD-26DEC31BALCIN-BAL4")
    assert p and p["kind"] == "SPREAD" and p["day"] == "2026-12-31"


def test_nhl_period_markets_abstain():
    assert glm.parse_ticker("KXNHL1PSPREAD-26DEC31NYRDAL-NYR2") is None
    assert glm.parse_ticker("KXNHL1PTOTAL-26DEC30TORLA-2") is None
    assert glm.parse_ticker("KXNHLTOTAL-26DEC30TORLA-7") is not None


def test_monitor_family_labels():
    assert mcm.family("KXNBA1HSPREAD") == "period"
    assert mcm.family("KXNHL1PSPREAD") == "period"
    assert mcm.family("KXNBAPTSPROT") == "prot_prop"
    assert mcm.family("KXNBATEAMTOTAL") == "team_total"
    assert mcm.family("KXNCAAMBTOTAL") == "game_total"
    assert mcm.event_day("KXNBASPREAD-26DEC30BOSCHI") == "2026-12-30"
