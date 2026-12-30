from datetime import datetime, timezone
from research.live_snipe import leg_policy_v2 as lp


def _cfg(**overrides):
    c = lp.load_cfg()
    c.update(overrides)
    return c


def _base_leg(ticker, side="yes", ask=0.90, bid=0.88, sport="NBA", **extra):
    d = {
        "ticker": ticker,
        "side": side,
        "side_ask": ask,
        "side_bid": bid,
        "spread": round(ask - bid, 4),
        "model_p": 0.92,
        "raw_model_p": 0.92,
        "sharp_p": 0.91,
        "sharp_source": "pinnacle",
        "sharp_age_min": 5.0,
        "sharp_commence_utc": "2026-12-30T23:00:00Z",
        "model_generated": "2026-12-30T18:00:00Z",
        "injury_fetched_at": "2026-12-30T19:00:00Z",
        "sport": sport,
    }
    d.update(extra)
    return d


def test_gb206_defaults_on():
    cfg = lp.load_cfg()
    assert cfg["max_ask"] == 0.95
    assert cfg["veto_ncaab_total_yes"] is True
    assert lp.veto_ncaab_total_yes_enabled(cfg) is True


def test_cap_max_ask_95_vetoes_ultra_safe_rungs():
    cfg = _cfg()
    now = datetime(2026, 12, 30, 20, 0, tzinfo=timezone.utc)
    ok_leg = _base_leg("KXNBAGAME-26DEC30LALBOS-LAL", side="yes", ask=0.95, bid=0.93, sharp_p=0.94)
    bad_leg = _base_leg("KXNBAGAME-26DEC30NYKDEN-NYK", side="yes", ask=0.96, bid=0.94, sharp_p=0.95)
    kept, dropped = lp.screen([ok_leg, bad_leg], cfg, "2026-12-30", {}, now=now)
    assert [l["ticker"] for l in kept] == [ok_leg["ticker"]]
    assert any("ask 0.96 outside band" in r for d in dropped if d["ticker"] == bad_leg["ticker"] for r in d["reasons"])


def test_veto_ncaab_total_yes_default_on_and_allows_no():
    cfg = _cfg()
    now = datetime(2026, 12, 30, 20, 0, tzinfo=timezone.utc)
    tot_yes = _base_leg("KXNCAAMBTOTAL-26DEC30DUKEUNC-145", side="yes", ask=0.90, bid=0.88, sport="NCAAB")
    h1_yes = _base_leg("KXNCAAMB1HTOTAL-26DEC30DUKEUNC-70", side="yes", ask=0.90, bid=0.88, sport="NCAAB")
    tt_yes = _base_leg("KXNCAAMBTEAMTOTAL-26DEC30DUKEUNC-DUKE75", side="yes", ask=0.90, bid=0.88, sport="NCAAB")
    tot_no = _base_leg("KXNCAAMBTOTAL-26DEC30DUKEUNC-165", side="no", ask=0.90, bid=0.88, sport="NCAAB")
    assert lp._is_ncaab_total_yes(tot_yes) is True
    assert lp._is_ncaab_total_yes(h1_yes) is True
    assert lp._is_ncaab_total_yes(tt_yes) is True
    assert lp._is_ncaab_total_yes(tot_no) is False

    _, dropped = lp.screen([tot_yes, h1_yes, tt_yes], cfg, "2026-12-30", {}, now=now)
    assert len(dropped) == 3
    for d in dropped:
        assert any("NCAAB total YES vetoed" in r for r in d["reasons"])


def test_ncaab_wide_spread_over_04_vetoed():
    cfg = _cfg()
    now = datetime(2026, 12, 30, 20, 0, tzinfo=timezone.utc)
    wide = _base_leg("KXNCAAMBSPREAD-26DEC30DUKEUNC-DUKE3", side="no", ask=0.92, bid=0.86, sport="NCAAB")
    _, dropped = lp.screen([wide], cfg, "2026-12-30", {}, now=now)
    assert len(dropped) == 1
    assert any("spread 0.06 too wide" in r for r in dropped[0]["reasons"])


def test_nhl_ast_no_blocked():
    cfg = _cfg()
    now = datetime(2026, 12, 30, 20, 0, tzinfo=timezone.utc)
    nhl_ast = _base_leg("KXNHLASTPROT-26DEC30EDMNYR-EDMMCDAVID97-2", side="no", ask=0.91, bid=0.89, sport="NHL")
    kept, dropped = lp.screen([nhl_ast], cfg, "2026-12-30", {}, now=now)
    assert len(kept) == 0
    assert len(dropped) == 1
