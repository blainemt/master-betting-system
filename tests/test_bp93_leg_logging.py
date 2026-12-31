"""BP-93: logging-only multiplier and leg-type fields. All trading calls are mocked."""
import builtins
import copy
import io
import json
import sys
import time
import types
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from research.live_snipe import fast_parlay_placer as fp
from research.live_snipe import mandatory_model_gate
from scripts import leg_tags, place_combo as pc, requote_loop as rq


@pytest.mark.parametrize("ticker,protected,sport", [
    ("KXNBAPTSPROT-26DEC30AAABBB-AAA1-10", True, "NBA"),
    ("KXNBAGAME-26DEC30AAABBB-AAA", False, "NBA"),
    ("KXNHLTOTAL-26DEC30AAABBB-9", False, "NHL"),
    ("KXNFLRECPROT-26DEC30AAABBB-AAA1-2", True, "NFL"),
    ("KXNCAAMBSPREAD-26DEC30AAABBB-AAA7", False, "NCAAB"),
    ("KXNCAAFGAME-26DEC30AAABBB-AAA", False, "NCAAF"),
    ("KXMLBGAME-26DEC30AAABBB-AAA", False, "OTHER"),
    ("KXNBAGAME-26DEC30PROT-AAA", False, "NBA"),
    ("kxnba3ptprot-26dec30aaabbb-aaa1-2", True, "NBA"),
])
def test_tag_leg(ticker, protected, sport):
    leg = {"ticker": ticker, "side": "yes", "protected": "old", "sport": "old"}
    before = copy.deepcopy(leg)
    out = leg_tags.tag_leg(leg)
    assert out["protected"] is protected
    assert out["sport"] == sport
    assert leg == before
    assert out is not leg


def test_tag_alternatives_and_non_dicts():
    assert leg_tags.tag_leg({"market_ticker": "KXNHLPTSPROT-X-Y"})["protected"] is True
    assert leg_tags.tag_leg({"event_ticker": "KXNHLGAME-X"})["sport"] == "NHL"
    assert leg_tags.tag_leg({}) == {"protected": False, "sport": "OTHER"}
    assert leg_tags.tag_leg("not a leg") == "not a leg"
    row = leg_tags.tag_logged_row({"legs": [{"ticker": "KXNBAGAME-X"}, "x"]})
    assert row["legs"][0]["sport"] == "NBA"
    assert row["legs"][1] == "x"


def sample_legs():
    return [
        {"ticker": "KXNBAPTSPROT-26DEC30AAABBB-AAA1-10", "event_ticker": "KXNBAPTSPROT-26DEC30AAABBB",
         "side": "yes", "game": "AAABBB", "side_ask": 0.9, "model_p": 0.95, "has_model": True},
        {"ticker": "KXNHLTOTAL-26DEC30CCCDDD-9", "event_ticker": "KXNHLTOTAL-26DEC30CCCDDD",
         "side": "no", "game": "CCCDDD", "side_ask": 0.95, "model_p": 0.97, "has_model": True},
    ]


QUOTE = {"id": "quote-1", "no_bid_dollars": "0.05", "no_contracts_fp": "10"}
FILL = {"order_id": "order-1", "count_fp": "10", "yes_price_dollars": "0.95",
        "fee_cost": "0.01", "outcome_side": "yes"}
ORDER = {"order_id": "order-1"}


def assert_tags(legs):
    assert [(l["protected"], l["sport"]) for l in legs] == [(True, "NBA"), (False, "NHL")]
    assert all(type(l["protected"]) is bool for l in legs)


def read_rows(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def test_place_combo_row_and_direct_append(tmp_path):
    legs = sample_legs()
    before = copy.deepcopy(legs)
    row = pc.build_combo_fill_row(
        {"ticker": "KXMVE-TEST", "posted_mult": 1.17},
        legs=legs, ticket_id="T1", placer="scripts/place_combo.py",
        chosen_quote=QUOTE, order=ORDER, fills=[FILL])
    assert_tags(row["legs"])
    assert row["posted_mult"] == 1.17
    assert [l["side_ask"] for l in row["legs"]] == [0.9, 0.95]

    supplied = pc.build_combo_fill_row(
        {"ticker": "KXMVE-TEST", "legs": legs},
        legs=legs, ticket_id="T1", placer="scripts/place_combo.py",
        chosen_quote=QUOTE, order=ORDER, fills=[FILL])
    assert_tags(supplied["legs"])

    path = tmp_path / "combos.jsonl"
    pc.append_combo_row(row, path=path, ledger_path=tmp_path / "refusals.jsonl")
    direct = {"event": "combo_fill", "ticker": "KXMVE-TEST2", "order_id": "order-2", "legs": legs}
    pc.append_combo_row(direct, path=path, ledger_path=tmp_path / "refusals.jsonl")
    for written in read_rows(path):
        assert_tags(written["legs"])
    assert legs == before
    assert "sport" not in direct["legs"][0]


def test_fast_parlay_log_fill(tmp_path, monkeypatch):
    monkeypatch.setattr(pc, "_append_ledger", lambda *a, **k: None)
    legs = sample_legs()
    before = copy.deepcopy(legs)
    res = {
        "label": "FAST_T1", "legs": legs, "market_ticker": "KXMVE-FAST",
        "target_multiple": 1.0, "stake": 10, "orders": [ORDER], "fills": [FILL],
        "chosen_quote": QUOTE, "quote_multiple": 20.0, "decision": "PLACED", "placed": True,
    }
    path = tmp_path / "combos.jsonl"
    out = fp.log_fill(res, combos_path=path, real_bets_dir=tmp_path / "receipts", slate_date="2026-12-30")
    receipt = json.loads(Path(out["real_bets_path"]).read_text())
    rows = read_rows(path)
    assert len(rows) == 1
    for record in (receipt, rows[0]):
        assert_tags(record["legs"])
        assert record["posted_mult"] == 1.17
        assert [l["side_ask"] for l in record["legs"]] == [0.9, 0.95]
    assert legs == before


@pytest.mark.parametrize("name,source", [
    ("place_alt90", "alt90_legs.json"),
    ("place_90floor", "floor90_legs.json"),
])
@pytest.mark.parametrize("mode", ["filled", "no_quotes", "unfilled"])
def test_rinser_receipt_and_combo_row(tmp_path, monkeypatch, name, source, mode):
    legs = sample_legs()
    script = ROOT / "research" / "live_snipe" / "dec29_rinser" / (name + ".py")
    src = {"dropped": [], "legs": [
        {"card": str(i), "game": l["game"],
         "pick": {"ticker": l["ticker"], "side": l["side"], "desc": "test", "kind": "test"}}
        for i, l in enumerate(legs)
    ]}
    combos = tmp_path / "combos.jsonl"
    receipts = tmp_path / "real_bets"
    calls = []
    by_ticker = {l["ticker"]: l for l in legs}
    returned = []

    def request(method, path, body=None):
        calls.append((method, path))
        if method == "PUT" and path.endswith("/accept"):
            return 204, {}
        assert method == "GET", (method, path)
        if "/portfolio/balance" in path:
            return 200, {"balance_dollars": "100"}
        if "/portfolio/fills" in path:
            return 200, {"fills": [dict(FILL)] if mode == "filled" else []}
        if "/portfolio/orders" in path:
            return 200, {"orders": [dict(ORDER)] if mode == "filled" else []}
        if "/markets/" in path:
            ticker = path.rsplit("/", 1)[-1]
            if ticker in by_ticker:
                l = by_ticker[ticker]
                return 200, {"market": {
                    "status": "active", "event_ticker": l["event_ticker"],
                    "yes_ask_dollars": str(l["side_ask"] if l["side"] == "yes" else 0.2),
                    "no_ask_dollars": str(l["side_ask"] if l["side"] == "no" else 0.2),
                }}
            return 200, {"market": {"mve_selected_legs": [
                {"market_ticker": l["ticker"], "side": l["side"]} for l in legs]}}
        raise AssertionError((method, path))

    def open_round(transport, selected, **kwargs):
        returned.extend(copy.deepcopy(selected))
        returned_refs.append(selected)
        return {"rfq_id": "rfq-1", "market_ticker": "KXMVE-TEST", "legs": selected,
                "quotes": [] if mode == "no_quotes" else [dict(QUOTE)]}

    returned_refs = []
    fake_fp = types.SimpleNamespace(
        TRADE=fp.TRADE, default_req=lambda: request,
        Transport=lambda req, **kw: req, _open_rfq_round=open_round)

    def fake_path(value):
        assert str(value) == str(script.parent)
        return tmp_path

    fake_writer_calls = []

    def writer(receipt, row=None, *, directory):
        fake_writer_calls.append(True)
        return original_writer(receipt, row, directory=directory,
                               combos_path=combos, real_bets_dir=receipts)

    def fake_open(path, *args, **kwargs):
        assert Path(path) == tmp_path / source
        return io.StringIO(json.dumps(src))

    gate = Mock()
    monkeypatch.setattr(mandatory_model_gate, "require_all_legs", gate)
    monkeypatch.setattr(pc, "_append_ledger", lambda *a, **k: None)
    original_writer = leg_tags.write_rinser_logs
    monkeypatch.setattr(leg_tags, "write_rinser_logs", writer)
    fake_pathlib = types.ModuleType("pathlib")
    fake_pathlib.Path = fake_path

    import research.live_snipe as live_snipe
    monkeypatch.setattr(live_snipe, "fast_parlay_placer", fake_fp)

    builtins_copy = dict(vars(builtins))
    builtins_copy["open"] = fake_open

    def script_import(module, globals=None, locals=None, fromlist=(), level=0):
        if module == "pathlib":
            return fake_pathlib
        return builtins.__import__(module, globals, locals, fromlist, level)

    builtins_copy["__import__"] = script_import
    namespace = {"__name__": "__mock_bp93__", "__file__": str(script), "__builtins__": builtins_copy}
    monkeypatch.setattr(time, "sleep", lambda *_: None)
    monkeypatch.setattr(sys, "path", list(sys.path))

    exec(compile(script.read_text(), str(script), "exec"), namespace)

    assert fake_writer_calls == [True]
    receipt = json.loads((tmp_path / ("result_%s.json" % namespace["LABEL"])).read_text())
    posted = 1.0 / (0.9 * 0.95)
    assert receipt["posted_mult"] == round(posted, 2)
    assert receipt["fair_mult"] == round(posted, 4)
    assert [l["side_ask"] for l in receipt["legs"]] == [0.9, 0.95]
    assert_tags(receipt["legs"])
    assert returned_refs[0] == returned  # placement legs were not mutated

    if mode == "filled":
        fill_mult = 1.0 / 0.95
        assert receipt["fill_mult"] == pytest.approx(fill_mult, abs=1e-4)
        assert receipt["fill_over_fair"] == pytest.approx(fill_mult / posted, abs=1e-4)
        rows = read_rows(combos)
        assert len(rows) == 1
        saved = list(receipts.glob("*.json"))
        assert len(saved) == 1
        permanent = json.loads(saved[0].read_text())
        for record in (rows[0], permanent):
            assert_tags(record["legs"])
            assert record["event"] == "combo_fill"
            assert record["placer"] == "research/live_snipe/dec29_rinser/%s.py" % name
            assert [l["side_ask"] for l in record["legs"]] == [0.9, 0.95]
            for key in ("posted_mult", "fair_mult", "fill_mult", "fill_over_fair"):
                assert record[key] == receipt[key]
        if name == "place_90floor":
            assert_tags(receipt["combo_selected"])
    else:
        assert receipt["fill_mult"] is None
        assert receipt["fill_over_fair"] is None
        assert not combos.exists()

    accepts = [c for c in calls if c[0] == "PUT"]
    assert len(accepts) == (0 if mode == "no_quotes" else 1)


def test_rinser_missing_ask_aliases():
    legs = sample_legs()
    legs[0]["ask"] = legs[0].pop("side_ask")
    legs[1].pop("side_ask")
    legs[1]["no_ask_dollars"] = "0.95"
    receipt = leg_tags.build_rinser_receipt({"label": "X", "legs": legs}, best=None)
    assert [l["side_ask"] for l in receipt["legs"]] == [0.9, 0.95]
    assert receipt["posted_mult"] == round(rq.posted_multiplier(sample_legs()), 2)

    legs[1].pop("no_ask_dollars")
    missing = leg_tags.build_rinser_receipt({"label": "X", "legs": legs}, best=None)
    assert missing["legs"][1]["side_ask"] is None
    assert missing["posted_mult"] is None
    assert missing["fair_mult"] is None
