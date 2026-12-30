import copy
from research.live_snipe import leg_policy_v2 as lp


def _cfg(**overrides):
    c = lp.load_cfg()
    c.update(overrides)
    return c


def _leg(ticker, side="no", ask=0.90, bid=0.88, model_p=0.91, volume=None, open_interest=None):
    return {
        "ticker": ticker,
        "side": side,
        "side_ask": ask,
        "side_bid": bid,
        "spread": round(ask - bid, 4),
        "model_p": model_p,
        "volume": volume,
        "open_interest": open_interest,
        "sport": "NBA",
    }


def test_default_on():
    cfg = lp.load_cfg()
    assert lp.liquidity_preference_enabled(cfg) is True
    assert cfg.get("liquidity_preference") is True


def test_prefers_traded_over_zero_volume_ghost_book():
    cfg = _cfg()
    # Two otherwise-identical legs on different games; traded leg should be picked before zero-volume ghost book
    ghost = _leg("KXNBAPTS-26DEC30LALBOS-LALAAA-25", ask=0.88, bid=0.86, model_p=0.90, volume=0.0, open_interest=0.0)
    traded = _leg("KXNBAPTS-26DEC30NYKDEN-NYKBBB-25", ask=0.88, bid=0.86, model_p=0.90, volume=150.0, open_interest=80.0)
    other = _leg("KXNBAPTS-26DEC30PHXMIA-PHXCCC-25", ask=0.88, bid=0.86, model_p=0.90, volume=90.0, open_interest=40.0)

    sel = lp.build([ghost, traded, other], target=1.25, cfg=cfg)
    tickers = [l["ticker"] for l in sel]
    assert len(sel) == 2
    assert traded["ticker"] in tickers
    assert other["ticker"] in tickers
    assert ghost["ticker"] not in tickers


def test_prefers_tighter_spread_within_cap():
    cfg = _cfg()
    wide = _leg("KXNBAPTS-26DEC30LALBOS-LALAAA-25", ask=0.88, bid=0.84, model_p=0.90, volume=50.0, open_interest=20.0)
    tight = _leg("KXNBAPTS-26DEC30NYKDEN-NYKBBB-25", ask=0.88, bid=0.87, model_p=0.90, volume=50.0, open_interest=20.0)
    other = _leg("KXNBAPTS-26DEC30PHXMIA-PHXCCC-25", ask=0.88, bid=0.87, model_p=0.90, volume=50.0, open_interest=20.0)

    sel = lp.build([wide, tight, other], target=1.25, cfg=cfg)
    tickers = [l["ticker"] for l in sel]
    assert tight["ticker"] in tickers
    assert other["ticker"] in tickers
    assert wide["ticker"] not in tickers


def test_never_drops_zero_volume_when_needed_for_fill():
    cfg = _cfg()
    g1 = _leg("KXNBAPTS-26DEC30LALBOS-LALAAA-25", ask=0.88, bid=0.86, model_p=0.90, volume=0.0, open_interest=0.0)
    g2 = _leg("KXNBAPTS-26DEC30NYKDEN-NYKBBB-25", ask=0.88, bid=0.86, model_p=0.90, volume=0.0, open_interest=0.0)

    sel = lp.build([g1, g2], target=1.25, cfg=cfg)
    assert len(sel) == 2


def test_missing_volume_is_neutral():
    cfg = _cfg()
    leg_none = _leg("KXNBAPTS-26DEC30LALBOS-LALAAA-25", ask=0.88, bid=0.86, model_p=0.90, volume=None, open_interest=None)
    assert lp._is_zero_liquidity(leg_none) is False
    assert lp._liquidity_penalty(leg_none, cfg) == 0.0


def test_can_disable_via_config():
    cfg = _cfg(liquidity_preference=False)
    ghost = _leg("KXNBAPTS-26DEC30LALBOS-LALAAA-25", ask=0.88, bid=0.86, model_p=0.90, volume=0.0, open_interest=0.0)
    assert lp._liquidity_penalty(ghost, cfg) == 0.0
