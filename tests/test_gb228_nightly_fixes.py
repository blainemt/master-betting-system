"""GB-228: Dec 30 nightly fixes (N-20261230-01/02/04/05). Local only: no network, no orders."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from research.live_snipe import exposure_report as ex
from research.live_snipe import fast_parlay_placer as fp
from research.live_snipe import mandatory_model_gate as mg
from research.live_snipe import ordered_ladder as ol
from research.live_snipe import projection_sanity as ps
from research.live_snipe.test_d30_ordered_ladder import harness  # noqa: F401  (pytest fixture)

NOW = datetime(2026, 12, 31, 17, 0, tzinfo=timezone.utc)


def game_leg(**kw):
    d = {"ticker": "KXNBASPREAD-26DEC31AAABBB-AAA5", "side": "no", "side_ask": 0.88, "no_ask": 0.88,
         "sport": "NBA", "series": "KXNBASPREAD", "cal_source": "v2:mid+derived_check",
         "model_p": 0.86, "cal_p": 0.86, "raw_model_p": 0.95, "prob_source": "sharp",
         "model_generated": (NOW - timedelta(hours=1)).isoformat(), "model_source": "test:game_line"}
    d.update(kw)
    return d


@pytest.fixture
def quiet_gate(monkeypatch):
    monkeypatch.setattr(mg, "load_injuries", lambda now: {})
    monkeypatch.setattr(mg, "load_trades", lambda now, allow_refresh=False: {"ok": True, "players": {}})
    monkeypatch.setattr(mg, "load_extra_filters", lambda: {"present": False, "ok": True, "filters": {}})
    yield


# ---------------------------------------------------------------- N-02 canonical probability

def test_canonical_probability_stamped_and_consistent(quiet_gate):
    res = mg.gate_legs([game_leg()], floor=0.85, now=NOW, log=False)
    assert not res["rejected"], res["rejected"]
    k = res["kept"][0]
    gate_p = k["model_gate"].get("recal_p", k["model_gate"]["model_p"])
    # One number everywhere: leg model_p == gate probability == ordered-ladder build probability.
    assert k["model_p"] == pytest.approx(gate_p)
    assert ol.probability(k) == pytest.approx(k["model_p"])
    assert k["canonical_p"] == pytest.approx(k["model_p"])
    assert k["canonical_version"] == mg.CANONICAL_VERSION
    assert k["prob_source"] == "model"
    assert k["model_p"] >= k["side_ask"] + mg.__dict__.get("_unused", 0)  # never below the price paid
    # Originals are preserved for audit, never silently lost.
    assert k["pre_canonical"]["model_p"] == 0.86 and k["pre_canonical"]["prob_source"] == "sharp"
    # The v2 market-anchored value is labelled as a cross-check, not the canonical probability.
    assert k["cal_p_role"].startswith("v2_market_anchored")


def test_regating_is_idempotent_no_double_recalibration(quiet_gate):
    first = mg.gate_legs([game_leg()], floor=0.85, now=NOW, log=False)["kept"][0]
    second = mg.gate_legs([first], floor=0.85, now=NOW, log=False)["kept"][0]
    assert second["model_p"] == pytest.approx(first["model_p"])
    assert second["canonical_model_p"] == pytest.approx(first["canonical_model_p"])
    assert second["pre_canonical"] == first["pre_canonical"]


def test_canonical_flag_off_keeps_old_behaviour(quiet_gate, monkeypatch):
    monkeypatch.setenv("MB_CANONICAL_P", "0")
    k = mg.gate_legs([game_leg()], floor=0.85, now=NOW, log=False)["kept"][0]
    assert k["model_p"] == 0.86 and "canonical_p" not in k


def test_floor_and_fee_rules_unchanged(quiet_gate):
    # In-house model below the 85% floor is still rejected; canonical stamping never rescues it.
    res = mg.gate_legs([game_leg(raw_model_p=0.84)], floor=0.85, now=NOW, log=False)
    assert res["rejected"] and not res["kept"]
    # Model below ask + fee is still rejected.
    res = mg.gate_legs([game_leg(raw_model_p=0.885, side_ask=0.88, no_ask=0.88)], floor=0.85, now=NOW, log=False)
    assert res["rejected"]


def test_require_all_legs_raises_structured_rejection(quiet_gate):
    with pytest.raises(mg.ModelGateRejected) as ei:
        mg.require_all_legs([game_leg(raw_model_p=0.80)], floor=0.85, now=NOW, log=False)
    assert isinstance(ei.value, RuntimeError)
    assert str(ei.value).startswith("mandatory model gate rejected 1/1 legs")
    assert ei.value.rejected[0]["ticker"] == "KXNBASPREAD-26DEC31AAABBB-AAA5"


# ---------------------------------------------------------------- N-01 projection sanity

def sf(proj, main, edge=None, status="aligned"):
    d = {"status": status, "lean": "under", "main_line": main, "line": main + 11, "projection": proj,
         "source": "gameline_sim"}
    if edge is not None:
        d.update(main_line_edge=edge, model_p_main_side=0.5 + edge, market_p_main_side=0.5)
    return d


def test_auburn_dec30_projection_is_flagged():
    leg = {"ticker": "KXNCAAFTEAMTOTAL-26DEC30LOUAUB-AUB46", "side": "no",
           "side_first": dict(sf(22.0, 34.5), main_line_edge=0.2781, model_p_main_side=0.8381,
                              market_p_main_side=0.56)}
    reasons, info = ps.check(leg)
    assert reasons and all(r.startswith("implausible_projection") for r in reasons)
    assert info["projection_gap"] == pytest.approx(-12.5)


@pytest.mark.parametrize("ticker,proj,main,ok", [
    ("KXNBATEAMTOTAL-26DEC31AAABBB-AAA120", 112.0, 115.5, True),
    ("KXNBATEAMTOTAL-26DEC31AAABBB-AAA120", 104.0, 115.5, False),
    ("KXNBA1HSPREAD-26DEC31AAABBB-AAA5", 3.0, -1.5, True),
    ("KXNBA1HSPREAD-26DEC31AAABBB-AAA5", 6.0, -1.5, False),
    ("KXNHLTOTAL-26DEC31AAABBB-6", 5.5, 6.5, True),
    ("KXNHLTOTAL-26DEC31AAABBB-6", 4.0, 6.5, False),
    ("KXNFLSPREAD-26DEC31AAABBB-AAA7", 2.0, 3.5, True),
    ("KXNFLSPREAD-26DEC31AAABBB-AAA7", 13.0, 3.5, False),
    ("KXMLBTOTAL-27APR01AAABBB-9", 8.0, 8.5, True),
    ("KXNCAAMBTOTAL-26DEC31AAABBB-150", 141.0, 146.5, True),
    ("KXNCAAMBSPREAD-26DEC31AAABBB-AAA10", -12.2, 0.0, False),
])
def test_projection_limits_all_sports(ticker, proj, main, ok):
    reasons, _ = ps.check({"ticker": ticker, "side": "no", "side_first": sf(proj, main)})
    assert (not reasons) is ok, reasons


def test_main_line_edge_flag_and_missing_data_not_narrowed(monkeypatch):
    prop = {"ticker": "KXNBAPTSPROT-26DEC31AAABBB-AAAX-20", "side": "yes", "side_first": sf(24.0, 22.5, edge=0.26)}
    assert ps.check(prop)[0]
    prop["side_first"] = sf(24.0, 22.5, edge=0.10)
    assert not ps.check(prop)[0]
    assert ps.check({"ticker": "KXNBASPREAD-26DEC31AAABBB-AAA5", "side": "no"}) == ([], {})
    assert not ps.check({"ticker": "KXNBASPREAD-26DEC31AAABBB-AAA5", "side_first": sf(30, 2, status="missing")})[0]
    monkeypatch.setenv("MB_PROJECTION_SANITY", "0")
    assert ps.check({"ticker": "KXNCAAFTEAMTOTAL-26DEC30LOUAUB-AUB46", "side_first": sf(22.0, 34.5)}) == ([], {})


def test_gate_rejects_implausible_projection(quiet_gate):
    leg = game_leg(side_first=sf(20.0, 2.5))
    res = mg.gate_legs([leg], floor=0.85, now=NOW, log=False)
    assert res["rejected"] and any("implausible_projection" in r for r in res["rejected"][0]["reasons"])
    ok = mg.gate_legs([game_leg(side_first=sf(5.0, 2.5))], floor=0.85, now=NOW, log=False)
    assert ok["kept"], ok["rejected"]


# ---------------------------------------------------------------- N-05 exposure report

def test_exposure_report_dollars_by_game_and_player(tmp_path):
    rows = [{"event": "combo_fill", "slate_date": "2026-12-31", "ticket_id": "A", "market_ticker": "MA",
             "all_in": 5.0, "legs": [{"ticker": "KXNBA3PTPROT-26DEC31NYKUTA-NYKLSHAMET44-1", "side": "yes",
                                      "game_key": "26DEC31NYKUTA", "player": "Landry Shamet"}]},
            {"event": "combo_fill", "slate_date": "2026-12-31", "ticket_id": "A", "market_ticker": "MA",
             "all_in": 5.0, "legs": []},
            {"event": "combo_fill", "slate_date": "2026-12-30", "ticket_id": "OLD", "market_ticker": "MO",
             "all_in": 5.0, "legs": [{"ticker": "X-26DEC30NYKUTA-1", "game_key": "26DEC31NYKUTA"}]}]
    p = tmp_path / "c.jsonl"
    p.write_text("".join(json.dumps(r) + chr(10) for r in rows))
    prior = ex.prior_exposure(p, "2026-12-31")
    assert len(prior) == 1 and prior[0]["dollars"] == 5.0
    cand = [{"ticker": "KXNBAPTSPROT-26DEC31NYKUTA-NYKLSHAMET44-5", "game_key": "26DEC31NYKUTA", "player": "Landry Shamet"},
            {"ticker": "KXNBASPREAD-26DEC31NYKUTA-NYK5", "game_key": "26DEC31NYKUTA"},
            {"ticker": "KXNHLTOTAL-26DEC31BOSTOR-6", "game_key": "26DEC31BOSTOR"}]
    r = ex.ticket_exposure(cand, 5.0, prior)
    assert r["shared_games"]["26DEC31NYKUTA"]["dollars_with_ticket"] == 10.0
    assert r["shared_games"]["26DEC31NYKUTA"]["legs_in_ticket"] == 2
    assert r["shared_players"]["landry shamet"]["tickets"] == ["A"]
    assert r["multi_leg_games"] == {"26DEC31NYKUTA": 2}
    assert r["max_game_dollars"] == 10.0


# ---------------------------------------------------------------- N-04 replace only the failing leg

def test_kq_accept_gate_failure_replaces_only_that_leg(harness, monkeypatch):
    h = harness
    dry = h["run"](live=False)
    bad = dry["rungs"][-1]["legs"][0]["ticker"]
    accept_ok = fp.accept_quoted_rung
    sent = []

    def accept(transport, res, min_fill_ratio=0, **kw):
        res["_accept_attempted"] = True
        if any(l["ticker"] == bad for l in res["legs"]):
            # kq raises before the accept PUT is sent.
            raise mg.ModelGateRejected("mandatory model gate rejected 1/%d legs" % len(res["legs"]),
                                       rejected=[{"ticker": bad, "side": "no",
                                                  "reasons": ["recal_p 0.9001 < side_ask 0.9000 + fee 0.0063"]}])
        sent.append(res["label"])
        return accept_ok(transport, res, min_fill_ratio=min_fill_ratio)

    monkeypatch.setattr(fp, "accept_quoted_rung", accept)
    s = h["run"]()
    assert [r["decision"] for r in s["rungs"]] == ["PLACED"] * 5, [(r["label"], r["decision"]) for r in s["rungs"]]
    repaired = [r for r in s["rungs"] if r.get("final_check_repairs")]
    assert repaired, "expected at least one repaired rung"
    for r in s["rungs"]:
        assert bad not in {l["ticker"] for l in r["legs"]}
    for r in repaired:
        rec = r["final_check_repairs"][-1]
        assert rec["result"] == "repaired" and rec["stage"] == "kq_accept_gate"
        assert rec["prebet_audit_verdict"] == "PASS"      # fresh audit on the repaired ticket
        assert r["rfq_id"] in h["quotes"]                  # fresh quote
    # each ticket's exposure was computed before accept
    assert all("shared_exposure" in r for r in s["rungs"])


def test_kq_accept_gate_failure_without_replacement_records_refusal(harness, monkeypatch):
    h = harness
    dry = h["run"](live=False)
    bad = dry["rungs"][-1]["legs"][0]["ticker"]
    accept_ok = fp.accept_quoted_rung

    def accept(transport, res, min_fill_ratio=0, **kw):
        res["_accept_attempted"] = True
        if any(l["ticker"] == bad for l in res["legs"]):
            h["audit"] = "BLOCK"   # every replacement audit now fails -> no qualifying replacement
            raise mg.ModelGateRejected("mandatory model gate rejected", rejected=[
                {"ticker": bad, "side": "no", "reasons": ["price moved"]}])
        return accept_ok(transport, res, min_fill_ratio=min_fill_ratio)

    monkeypatch.setattr(fp, "accept_quoted_rung", accept)
    s = h["run"]()
    failed = [r for r in s["rungs"] if r.get("final_check_repairs")]
    assert failed
    r = failed[0]
    assert r["decision"] == "refuse_final_check_no_replacement", r["decision"]
    assert "no qualifying replacement" in r["refusal_reason"]
    assert r["mandatory_model_gate_rejected"][0]["ticker"] == bad
    assert not r.get("placed")


def test_final_audit_block_without_override_is_refused(harness):
    h = harness
    h["audit"] = "BLOCK"
    s = h["run"]()
    assert not h["accepted"]
    assert all(r["decision"].startswith("refuse_audit_block") for r in s["rungs"])
