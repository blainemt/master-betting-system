"""CoS-039: shared Kalshi pre-placement validator (Blindspots Pass 172, Pass 173, QA-2026-12-23-0750 #1).

Read-only on data/real_kalshi_combos.jsonl. No network, no Kalshi calls; place_combo runs with a mock client.
"""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from scripts import kalshi_order_validator as V
from scripts import leg_provenance_check as LPC
from scripts.kalshi_order_validator import KalshiOrderValidationError
from scripts.place_combo import place_combo

ROOT = Path(__file__).resolve().parents[1]
RECEIPTS = ROOT / "data" / "real_kalshi_combos.jsonl"
NOW = datetime(2026, 12, 23, 16, 0, tzinfo=timezone.utc)
# w=1 so alt_ladder.cal_prob returns model_p unchanged (same fixture as tests/test_place_combo.py).
W1_PARAMS = {"leg_prob": {"nba|prop": {"w": 1.0, "model_cap": 1.0}}}


class MockClient:
    def __init__(self, responses=None):
        self.calls = []
        self.responses = list(responses or [])

    def req(self, method, path, body=None):
        self.calls.append((method, path, body))
        if self.responses:
            return self.responses.pop(0)
        return 200, {}

    def writes(self):
        return [c for c in self.calls if c[0] in {"POST", "PUT", "DELETE", "PATCH"}]


def leg(i=1, ticker=None, **kw):
    row = {
        "ticker": ticker or f"KXNBAPTS-26DEC23BOSNYK-P{i}-10",
        "event": "KXNBAPTS-26DEC23BOSNYK",
        "side": "yes",
        "sport": "nba",
        "market": "PROP:player_points",
        "model_p": 0.95,
        "side_ask": 0.80,
        "ask": 0.80,
        "model_floor": 0.80,
        "game": "BOSNYK",
        "team": "BOS",
        "tip": "2026-12-23T23:00:00+00:00",
    }
    row.update(kw)
    return row


def ncaab_leg(i=1, series="KXNCAAMBSPREAD", **kw):
    row = leg(i, ticker=f"{series}-26DEC23DUKEUNC-DUKE{i}", sport="cbb", market=series)
    row.update(kw)
    return row


def quote(rfq_id, yes_price, contracts, qid="q1", age_s=10):
    created = (NOW - timedelta(seconds=age_s)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"id": qid, "rfq_id": rfq_id, "status": "open", "no_bid_dollars": 1.0 - yes_price,
            "no_contracts_fp": contracts, "created_ts": created, "creator_id": "maker"}


def _receipt_row(legs):
    """Minimal combo row satisfying the preplacement_gate receipt schema (Pass 174: required live)."""
    return {
        "event": "combo_fill", "ticket_id": "T", "mve": "KXMVE-TEST", "slate_date": "2026-12-23",
        "model_floor": 0.80, "target_multiple": 2, "tags": ["test"],
        "cal_joint": 0.9025, "posted_mult": 1.5625, "fill_to_fair": 0.95,
        "chosen_quote": {"created_ts": "2026-12-23T15:59:50Z", "no_contracts_fp": "8.0"},
        "fills": [{"created_time": "2026-12-23T15:59:51Z"}],
        "order": {"initial_count_fp": "8.0"},
        "allin": 0.98,
        "legs": [dict(l, side_ask=l.get("side_ask", l.get("ask")), event_ticker=l.get("event")) for l in legs],
    }


def live_place(legs, tmp_path, **kw):
    client = MockClient(responses=[(200, {"market_ticker": "KXMVE-TEST"}), (201, {"id": "rfq-live"}), (200, {})])
    args = dict(ticket_id="T", alt_ladder_params=W1_PARAMS, placer="tests/test_kalshi_order_validator_cos039.py", our_rfq_id="rfq-live",
                now=NOW, client=client, live=True, dry_run=False, ledger_path=tmp_path / "ref.jsonl",
                forecast_out={}, fresh_out=[], forecast_fetched_at="2026-12-23T22:30:00+00:00",
                combo_row=_receipt_row(legs), cash_before=10.0,
                combos_path=tmp_path / "combos.jsonl")  # BUG-058: never append KXMVE-TEST to the real ledger
    args.update(kw)
    res = place_combo(legs, **args)
    return res, client


# ---------------- validator unit checks ----------------

@pytest.mark.parametrize("field", ["model_p", "side_ask", "model_floor"])
def test_missing_required_field_raises(field):
    legs = [leg(1), leg(2)]
    if field == "side_ask":
        legs[1].pop("side_ask")
        legs[1].pop("ask")
    else:
        legs[1][field] = None
    with pytest.raises(KalshiOrderValidationError) as ei:
        V.validate_order(legs)
    v = ei.value.violations
    assert any(x["code"] == "MISSING_REQUIRED_FIELD" and field in x["fields"] and x["leg_index"] == 1 for x in v)
    d = ei.value.to_dict()
    assert d["ok"] is False and "MISSING_REQUIRED_FIELD" in d["codes"]


def test_ticket_level_model_floor_satisfies_legs():
    legs = [leg(1), leg(2)]
    for L in legs:
        L.pop("model_floor")
    with pytest.raises(KalshiOrderValidationError):
        V.validate_order(legs)
    assert V.validate_order(legs, ticket={"model_floor": 0.75})["ok"]
    assert V.validate_order(legs, model_floor=0.75)["ok"]


def test_complete_nba_ticket_passes():
    assert V.validate_order([leg(1), leg(2)])["ok"]


@pytest.mark.parametrize("series", ["KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])
def test_excluded_ncaab_series_raises(series):
    legs = [leg(1), ncaab_leg(2, series=series)]
    assert V.validate_order(legs)["ok"]
    with pytest.raises(KalshiOrderValidationError) as ei:
        V.validate_order(legs, excluded_series_prefixes=("KXNCAAMB",),
                         excluded_sports=V.NCAAB_EXCLUDED_SPORTS)
    assert "EXCLUDED_SERIES" in ei.value.codes


def test_excluded_series_list_is_configurable():
    legs = [leg(1), ncaab_leg(2)]
    rep = V.check_order(legs, excluded_series_prefixes=(), excluded_sports=())
    assert "EXCLUDED_SERIES" not in rep["codes"]
    rep = V.check_order([leg(1, ticker="KXWNBAGAME-26DEC23NYLLV-NY", sport="wnba")], excluded_series_prefixes=("KXWNBA",),
                        excluded_sports=("wnba",))
    assert "EXCLUDED_SERIES" in rep["codes"]


def paper_legs(n, **kw):
    return [leg(i, model_id="cbb_track_travel_v1", **kw) for i in range(n)]


def test_more_than_two_uncertified_model_legs_raises_unless_waived():
    with pytest.raises(KalshiOrderValidationError) as ei:
        V.validate_order(paper_legs(3))
    assert "PAPER_MODEL_LEG_CAP" in ei.value.codes
    assert V.validate_order(paper_legs(2))["ok"]
    assert V.validate_order(paper_legs(3), approval_waiver="paper-cap waiver: test")["ok"]
    assert V.validate_order(paper_legs(3), approval_waiver=True)["ok"]
    assert V.validate_order(paper_legs(3), ticket={"approval": {"override": ["PAPER_CAP_WAIVER"]}})["ok"]


def test_unrelated_override_is_not_a_paper_cap_waiver():
    with pytest.raises(KalshiOrderValidationError):
        V.validate_order(paper_legs(3), ticket={"approval": {"override": ["LIVE_IN_GAME_BY_BLAINE_REQUEST"],
                                                            "ladder_override": True}})
    with pytest.raises(KalshiOrderValidationError):
        V.validate_order(paper_legs(3), approval_waiver="")


@pytest.mark.parametrize("label", [{"cal_status": "UNCALIBRATED_paper_model"}, {"cal_status": "UNCALIBRATED_NCAAB_OVERRIDE"},
                                   {"model_source": "ncaab_shadow:cbb_track_travel_v1_2026-11-30"},
                                   {"cal_source": "shadow_platt"}, {"paper_only": True}, {"uncertified": True}])
def test_uncertified_labels_count_toward_cap(label):
    legs = [leg(i, **label) for i in range(3)]
    assert len(V.uncertified_legs(legs)) == 3


def test_planner_family_table_shrink_is_certified():
    legs = [leg(i, cal_status="family_table_shrink") for i in range(4)]
    assert V.uncertified_legs(legs) == []


def test_fill_fair_below_085_fails_and_at_or_above_passes():
    legs = [leg(1), leg(2)]
    with pytest.raises(KalshiOrderValidationError) as ei:
        V.validate_order(legs, fill_fair=0.8499)
    assert "FILL_FAIR_BELOW_MIN" in ei.value.codes
    assert V.validate_order(legs, fill_fair=0.85)["ok"]
    assert V.validate_order(legs, fill_fair=1.30)["ok"]  # better than fair is never rejected
    # computed from contracts / all-in / leg asks: fair mult = 1/0.64 = 1.5625
    assert V.fill_fair_ratio(1.0, 1.0, [0.8, 0.8]) == pytest.approx(0.64)
    assert V.fill_fair_ratio(1.5, 1.0, [0.8, 0.8]) == pytest.approx(0.96)
    with pytest.raises(KalshiOrderValidationError):
        V.validate_order(legs, contracts=1.0, all_in=1.0)


def test_no_upper_target_multiple_cap_better_quote_not_skipped():
    assert V.UPPER_TARGET_MULTIPLE_CAP is None
    # D17_LAD_50 tier: lo 42, hi 65. Filled 62.4x; skipped better quote 77.9x (Pass 173).
    filled = {"id": "filled", "mult": 62.4, "pct": 0.80, "allin": 0.9959, "age": 10, "fill_fair": 0.86}
    better = {"id": "better", "mult": 77.9, "pct": 0.957, "allin": 0.9945, "age": 10, "fill_fair": 0.957}
    bad = {"id": "bad", "mult": 60.0, "pct": 0.70, "allin": 0.99, "age": 10, "fill_fair": 0.70}
    old_band = [c for c in (filled, better, bad) if 42 <= c["mult"] <= 65]
    assert better not in old_band
    ranked = V.select_quotes([filled, better, bad], max_all_in=1.05, max_age_s=85)
    assert [q["id"] for q in ranked] == ["better", "filled"]


# ---------------- place_combo wiring ----------------

@pytest.mark.parametrize("field", ["model_p", "side_ask", "model_floor"])
def test_place_combo_refuses_missing_field_before_any_api_call(field, tmp_path):
    legs = [leg(1), leg(2)]
    if field == "side_ask":
        legs[0].pop("side_ask")
        legs[0].pop("ask")
    else:
        legs[0][field] = None
    kw = {}
    if field == "model_floor":
        # Pass 174: live calls carry a receipt row; drop its ticket-level floor too so none is recorded.
        row = _receipt_row(legs)
        row.pop("model_floor", None)
        kw["combo_row"] = row
    res, client = live_place(legs, tmp_path, quote=quote("rfq-live", 0.64, 8.0), **kw)
    assert res.placed is False and res.allowed is False
    assert any(r.startswith("validator:MISSING_REQUIRED_FIELD") for r in res.reasons)
    assert client.calls == []


@pytest.mark.parametrize("series", ["KXNCAAMBGAME", "KXNCAAMBSPREAD"])
def test_place_combo_refuses_ncaab_before_any_api_call(series, tmp_path):
    res, client = live_place([leg(1), ncaab_leg(2, series=series)], tmp_path, quote=quote("rfq-live", 0.64, 8.0),
                             excluded_series_prefixes=("KXNCAAMB",))
    assert res.placed is False
    assert "validator:EXCLUDED_SERIES[1]" in res.reasons
    assert client.calls == []


def test_place_combo_refuses_paper_model_cap_before_any_api_call(tmp_path):
    legs = [leg(i, model_id="cbb_track_travel_v1") for i in range(3)]
    res, client = live_place(legs, tmp_path, quote=quote("rfq-live", 0.512, 8.0))
    assert res.placed is False
    assert "validator:PAPER_MODEL_LEG_CAP" in res.reasons
    assert client.calls == []


def test_place_combo_ticket_model_floor_and_valid_ticket_still_places_with_mock(tmp_path):
    legs = [leg(1), leg(2)]
    for L in legs:
        L.pop("model_floor")
    res, client = live_place(legs, tmp_path, quote=quote("rfq-live", 0.64, 8.0), model_floor=0.8)
    assert res.placed is True, (res.reasons, res.notes)
    assert [c[0] for c in client.calls] == ["POST", "POST", "PUT"]


def test_place_combo_skips_quote_below_fill_fair_085(tmp_path):
    legs = [leg(1), leg(2)]
    # fair mult 1.5625; yes 0.80 -> 1.25x -> fill/fair 0.80
    res, client = live_place(legs, tmp_path, quote=quote("rfq-live", 0.80, 8.0))
    assert res.placed is False
    assert "fill_fair_below_min" in res.reasons
    assert not any(c[0] == "PUT" for c in client.calls)


def test_place_combo_takes_better_quote_above_old_upper_band(tmp_path):
    legs = [leg(1), leg(2)]
    # posted 1.5625x. worse quote yes 0.70 (~1.43x); better quote yes 0.50 (2.0x), far above any rung 'hi' near posted.
    worse = quote("rfq-live", 0.70, 8.0, qid="worse")
    better = quote("rfq-live", 0.50, 8.0, qid="better")
    res, client = live_place(legs, tmp_path, quotes=[worse, better])
    assert res.placed is True, (res.reasons, res.notes)
    puts = [c for c in client.calls if c[0] == "PUT"]
    assert puts and "/quotes/better/accept" in puts[0][1]


def test_place_combo_has_no_upper_multiple_bound():
    src = (ROOT / "scripts" / "place_combo.py").read_text()
    assert "tier['hi']" not in src and 'tier["hi"]' not in src


# ---------------- leg_provenance_check wiring ----------------

def test_provenance_does_not_exclude_ncaab_series_and_reports_ticket_cap(tmp_path):
    ticket = {"tag": "T_NCAAB", "model_floor": 0.8,
              "legs": [leg(1), ncaab_leg(2), ncaab_leg(3, series="KXNCAAMBGAME"), ncaab_leg(4)]}
    p = tmp_path / "ticket.json"
    p.write_text(json.dumps(ticket))
    out = tmp_path / "prov.json"
    import subprocess, sys
    subprocess.run([sys.executable, str(ROOT / "scripts" / "leg_provenance_check.py"), "--date", "2026-12-23",
                    "--wave", "cos039_test", "--candidates", str(p), "--ignore-date-filter", "--out", str(out)],
                   cwd=ROOT, check=True, capture_output=True)
    d = json.loads(out.read_text())
    ncaab_excl = [e for e in d["exclude"] if any(r["rule"] == "EXCLUDED_SERIES_COS037" for r in e["reasons"])]
    assert ncaab_excl == []
    checks = d["cos039_ticket_paper_cap"]
    assert len(checks) == 1 and checks[0]["ticket"] == "T_NCAAB"
    assert checks[0]["n_uncertified"] == 3 and checks[0]["paper_cap_ok"] is False


def test_provenance_ticket_cap_helper():
    assert LPC.ticket_paper_cap_violations(paper_legs(3))[0]["code"] == "PAPER_MODEL_LEG_CAP"
    assert LPC.ticket_paper_cap_violations(paper_legs(2)) == []


# ---------------- Pass 172 replay of real receipts (read-only) ----------------

MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def _tdate(t):
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)", str(t or ""))
    if not m or m.group(2) not in MON:
        return None
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{m.group(3)}"


def _pass172_ncaab_model_legs(legs):
    """Pass 172 definition: NCAAB legs with model_p present, excluding market_fallback, live and mid sources."""
    n = 0
    for L in legs:
        if not isinstance(L, dict):
            continue
        if not (str(L.get("ticker") or "").startswith("KXNCAAMB") or str(L.get("sport", "")).lower() in ("cbb", "ncaab")):
            continue
        srcs = " ".join(str(L.get(k) or "") for k in ("model_source", "p_source", "cal_status", "model_p_kind")).lower()
        if L.get("model_p") is None:
            continue
        if any(s in srcs for s in ("market_fallback", "live", "mid", "market-implied")):
            continue
        n += 1
    return n


def _placement_receipts(lo, hi="2026-12-16", placed_true_only=False):
    out = []
    with RECEIPTS.open() as f:  # read-only
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            legs = r.get("legs")
            if not isinstance(legs, list) or not legs or not isinstance(legs[0], dict) or not legs[0].get("ticker"):
                continue  # grading / settlement copies carry legs without tickers
            if r.get("paper") is True or r.get("placed") is False:
                continue
            if placed_true_only and r.get("placed") is not True:
                continue
            ds = [d for d in (_tdate(L.get("ticker")) for L in legs if isinstance(L, dict)) if d]
            d = min(ds) if ds else str(r.get("slate_date") or "")[:10]
            if lo <= d <= hi:
                out.append(r)
    return out


def _replay(receipts):
    with_model, violating, viol_fail, nonviol_fail = [], [], [], []
    for r in receipts:
        n = _pass172_ncaab_model_legs(r["legs"])
        if not n:
            continue
        with_model.append(r)
        rep = V.check_order(r["legs"], ticket=r, require_fields=False, check_excluded=False)
        failed = "PAPER_MODEL_LEG_CAP" in rep["codes"]
        if n > 2:
            violating.append(r)
            if failed:
                viol_fail.append(r)
        elif failed:
            nonviol_fail.append(r)
    return with_model, violating, viol_fail, nonviol_fail


def test_replay_pass172_every_violating_ticket_fails_cap():
    receipts = _placement_receipts("2026-12-03")
    with_model, violating, viol_fail, nonviol_fail = _replay(receipts)
    assert len(violating) >= 50
    assert len(viol_fail) == len(violating), [r.get("tag") for r in violating if r not in viol_fail]
    assert nonviol_fail == []
    # every one of them is also refused by the full validator (excluded series / missing fields / cap)
    for r in violating:
        assert not V.check_order(r["legs"], ticket=r)["ok"]


def test_replay_pass172_population_counts_documented():
    """Pass 172 reported 60 tickets / 55 over the cap for 'Dec 3-16'. On today's file the literal window
    (leg date Dec 3-16) gives 52 placed=true tickets / 48 over the cap (57 / 52 counting placed=None receipts
    FW1-3, FX1, DEC09A). Including the Dec 2 evening slate (26DEC02 NCAAB tickers, placed Dec 2 PT) with
    placed=true gives 62 / 57 and Pass 172's 427 unique legs. Whatever the window, every violating ticket fails."""
    lit = _replay(_placement_receipts("2026-12-03", placed_true_only=True))
    assert (len(lit[0]), len(lit[1])) == (52, 48)
    lit_nf = _replay(_placement_receipts("2026-12-03"))
    assert (len(lit_nf[0]), len(lit_nf[1])) == (57, 52)
    wide = _replay(_placement_receipts("2026-12-02", placed_true_only=True))
    assert (len(wide[0]), len(wide[1])) == (62, 57)
    for pop in (lit, lit_nf, wide):
        assert len(pop[2]) == len(pop[1])
    uniq = {(L.get("ticker"), L.get("side")) for r in wide[0] for L in r["legs"]
            if isinstance(L, dict) and V.is_ncaab_leg(L) and V.uncertified_model_reason(L)}
    assert len(uniq) == 427


def test_replay_dec22_adhoc_tickets_fail_validator():
    bad = []
    with RECEIPTS.open() as f:
        for line in f:
            if not line.strip():
                continue
            r = json.loads(line)
            tag = str(r.get("tag") or "")
            if (tag.startswith("D22_TODAY") or tag.startswith("D22_P80") or tag.startswith("D22_LOCK")
                    or tag in ("U_VEUZUILJT", "U_S7SVMUUQQ", "U_FSDGARKGS", "U_FISOFCWG2", "U_DTJKYJI5D")):
                legs = r.get("legs")
                if isinstance(legs, list) and legs and isinstance(legs[0], dict) and legs[0].get("ticker"):
                    bad.append(r)
    assert bad, "Dec 22 ad-hoc receipts not found"
    for r in bad:
        rep = V.check_order(r["legs"], ticket=r)
        assert not rep["ok"], tag
        assert "MISSING_REQUIRED_FIELD" in rep["codes"], (r.get("tag"), rep["codes"])


# ---------------- Pass 174 (BUG-057): out-of-range values and below-floor legs ----------------

@pytest.mark.parametrize("mp", [0.0, -0.5, 1.0, 1.5])
def test_pass174_model_p_outside_open_unit_interval_rejected(mp):
    rep = V.check_order([leg(1, model_p=mp), leg(2)])
    assert not rep["ok"]
    assert "OUT_OF_RANGE_FIELD" in rep["codes"]
    with pytest.raises(KalshiOrderValidationError):
        V.validate_order([leg(1, model_p=mp), leg(2)])


@pytest.mark.parametrize("sa", [0.0, -0.1, 1.0, 1.2])
def test_pass174_side_ask_outside_open_unit_interval_rejected(sa):
    L = leg(1, side_ask=sa, ask=sa)
    rep = V.check_order([L, leg(2)])
    assert not rep["ok"]
    assert "OUT_OF_RANGE_FIELD" in rep["codes"]


def test_pass174_model_p_below_leg_floor_rejected():
    rep = V.check_order([leg(1, model_p=0.40, side_ask=0.85, ask=0.85, model_floor=0.85)])
    assert not rep["ok"]
    assert "MODEL_P_BELOW_FLOOR" in rep["codes"]


def test_pass174_model_p_below_ticket_floor_rejected():
    legs = [leg(1, model_p=0.70), leg(2)]
    for L in legs:
        L.pop("model_floor")
    rep = V.check_order(legs, ticket={"model_floor": 0.85})
    assert "MODEL_P_BELOW_FLOOR" in rep["codes"]
    assert rep["violations"][0]["leg_index"] == 0


def test_pass174_model_p_equal_to_floor_passes_within_tolerance():
    assert V.check_order([leg(1, model_p=0.85, model_floor=0.85)])["ok"]
    assert V.check_order([leg(1, model_p=0.85 - 5e-10, model_floor=0.85)])["ok"]
    assert not V.check_order([leg(1, model_p=0.85 - 1e-6, model_floor=0.85)])["ok"]


def test_pass174_place_combo_refuses_out_of_range_and_below_floor_before_api(tmp_path):
    for bad in (leg(1, model_p=1.5), leg(1, side_ask=0.0, ask=0.0), leg(1, model_p=0.40, model_floor=0.85)):
        res, client = live_place([bad, leg(2)], tmp_path, quote=quote("rfq-live", 0.64, 8.0))
        assert res.placed is False
        assert any(r.startswith("validator:OUT_OF_RANGE_FIELD") or r.startswith("validator:MODEL_P_BELOW_FLOOR")
                   for r in res.reasons), res.reasons
        assert client.calls == []
