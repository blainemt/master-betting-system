"""GB-216: coverage expansion and teammate props."""
from research.live_snipe import leg_policy_v2 as v2
from research.live_snipe import period_model as pm
from research.live_snipe import prewarm_pool as pw
from research.live_snipe import rare_prop_model as rpm


def _leg(ticker, side, ask=0.88):
    return {"ticker": ticker, "market_ticker": ticker, "side": side, "side_ask": ask}


def test_new_periods_live_and_calibrated():
    for s in ("KXNBA2HSPREAD", "KXNBA2QTOTAL", "KXNBA3QSPREAD", "KXNBA4QTOTAL", "KXNCAAMB2HSPREAD"):
        assert pm.is_live_period_series(s)
        assert pw.market_kind(s) is not None
    assert not pm.is_live_period_series("KXNHL2PTOTAL")
    for key in (("NBA", "2H"), ("NBA", "2Q"), ("NBA", "3Q"), ("NBA", "4Q"), ("NCAAB", "2H")):
        p = pm.PERIOD_PARAMS[key]
        assert p["status"] == "live"
        assert p["holdout_actual"] >= p["holdout_pred"] - 0.015


def test_teammates_props_are_distinct_and_not_blocked_by_totals():
    a = _leg("KXNBAPTSPROT-26DEC31SASCHA-SASVWEMBANYAMA1-10", "yes")
    b = _leg("KXNBAPTSPROT-26DEC31SASCHA-SASDFOX4-8", "yes")
    c = _leg("KXNBAREBPROT-26DEC31SASCHA-SASVWEMBANYAMA1-6", "yes")
    assert v2.unit(a) != v2.unit(b)
    assert not v2._conflicts([a], b)
    tt_no = _leg("KXNBATEAMTOTAL-26DEC31SASCHA-SAS136", "no")
    assert not v2._conflicts([tt_no, a], b)
    # Alternate rungs of the same player and stat still collapse to one market.
    alt = _leg("KXNBAPTSPROT-26DEC31SASCHA-SASVWEMBANYAMA1-15", "yes")
    assert v2.unit(a) == v2.unit(alt)
    assert v2.unit(a) != v2.unit(c)
    assert not v2._true_max_compatible([a], alt, {})
    assert v2._true_max_compatible([a, b], c, {})


def test_rare_pmf_and_lookup_keys():
    pmf = rpm._nb_pmf(1.5, 0.12)
    assert abs(sum(pmf) - 1) < 1e-6
    assert all(x >= 0 for x in pmf)
