"""CoS-066: combo-leg readers must price NO legs with the bought-side ask.

Receipts store the YES quote in ask_at_place / bid_at_place even on NO legs
(IDEA212_ASK_SIDE_AUDIT_2026-12-03). research/ncaab/cos065_ncaab_fattail_spec/
run_analysis.py preferred raw ask_at_place, which turned KXNCAAMBSPREAD NO legs
(cal_p >= 0.95) into a fake +58.67% ROI; the side-correct ask gives -6.08%.
Canonical rule: research/forward_checks/fc_common.ask_of.
"""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from research.forward_checks import fc_common  # noqa: E402


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


READERS = {
    "run_analysis": "research/ncaab/cos065_ncaab_fattail_spec/run_analysis.py",
    "hidden_lock": "research/model_researcher/hidden_lock_detector_2026-12-23/audit_hidden_locks.py",
    "fc_common": None,
}


@pytest.fixture(scope="module", params=list(READERS))
def ask_of(request):
    rel = READERS[request.param]
    if rel is None:
        return fc_common.ask_of
    return _load("cos066_" + request.param, rel).leg_side_ask


NO_LEG = {
    "ticker": "KXNCAAMBSPREAD-26DEC08MILWSDST-MILW12",
    "side": "no",
    "ask_at_place": 0.08,
    "bid_at_place": 0.06,
    "yes_ask_at_place": 0.08,
    "yes_bid_at_place": 0.06,
    "side_ask": 0.94,
    "ask": 0.94,
}


def test_no_leg_uses_side_ask_not_raw_ask_at_place(ask_of):
    got = ask_of(dict(NO_LEG))
    assert got == pytest.approx(0.94)
    assert got != pytest.approx(0.08)


def test_no_leg_falls_back_to_one_minus_yes_bid_when_side_ask_absent(ask_of):
    leg = dict(NO_LEG)
    del leg["side_ask"]
    del leg["ask"]
    del leg["bid_at_place"]
    assert ask_of(leg) == pytest.approx(0.94)


def test_no_leg_falls_back_to_one_minus_bid_at_place(ask_of):
    leg = dict(NO_LEG)
    del leg["side_ask"]
    del leg["ask"]
    del leg["yes_bid_at_place"]
    assert ask_of(leg) == pytest.approx(0.94)


def test_no_leg_never_returns_raw_ask_at_place(ask_of):
    leg = {"side": "no", "ask_at_place": 0.08, "live_ask": 0.93}
    assert ask_of(leg) == pytest.approx(0.93)
    assert ask_of({"side": "no", "ask_at_place": 0.08}) is None


def test_yes_leg_still_resolves(ask_of):
    assert ask_of({"side": "yes", "ask_at_place": 0.85, "ask": 0.84}) == pytest.approx(0.85)
    assert ask_of({"side": "yes", "side_ask": 0.80, "ask_at_place": 0.85}) == pytest.approx(0.80)
    assert ask_of({"side": "yes", "ask": 0.77}) == pytest.approx(0.77)


def test_readers_match_canonical_on_mixed_legs():
    mods = [_load("cos066_" + k, v).leg_side_ask for k, v in READERS.items() if v]
    legs = [
        NO_LEG,
        {k: v for k, v in NO_LEG.items() if k != "side_ask"},
        {"side": "NO", "ask_at_place": 0.14, "bid_at_place": 0.12},
        {"side": "yes", "ask_at_place": 0.9},
        {"ask_at_place": 0.9},
        {"side": "no", "ask": 0.88},
    ]
    for leg in legs:
        want = fc_common.ask_of(leg)
        for fn in mods:
            got = fn(leg)
            assert (got is None and want is None) or got == pytest.approx(want), leg


def test_diag_overlap_uses_shared_side_ask_helper():
    src = (ROOT / "research/ncaab/cos065_ncaab_fattail_spec/diag_overlap.py").read_text()
    assert "from run_analysis import leg_side_ask" in src
    assert "ask = leg_side_ask(leg) if raw_ask is not None else None" in src
    assert '\n        ask = leg.get("ask_at_place") if' not in src


def test_run_analysis_no_longer_prefers_raw_ask_at_place():
    src = (ROOT / "research/ncaab/cos065_ncaab_fattail_spec/run_analysis.py").read_text()
    assert "ask = leg_side_ask(leg)" in src
    assert '\n        ask = leg.get("ask_at_place") if' not in src
