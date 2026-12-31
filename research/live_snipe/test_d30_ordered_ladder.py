import copy
import json
import threading

import pytest

from research.live_snipe import fast_parlay_placer as fp
from research.live_snipe import leg_policy_v2 as v
from research.live_snipe import mandatory_model_gate as mg
from research.live_snipe import ordered_ladder as ol
from research.live_snipe import side_first_gate as sf


def mk(i, ask=.88, p=.95, line=5):
    return {
        "ticker": "KXNBASPREAD-26DEC30G%03d-AAA%d" % (i, line),
        "side": "no", "side_ask": ask, "side_bid": ask - .01,
        "model_p": p, "raw_model_p": p, "cal_p": p, "cal_source": "v2:test",
        "model_gate": {"ok": True, "model_p": p, "recal_p": p},
        "side_first": {"status": "aligned", "lean": "under", "main_line": 2.5, "line": line - .5},
        "fetch_ok": True, "status": "active", "sport": "NBA",
    }


def test_full_ladder_is_distinct_ordered_and_top_uses_all_100_legs():
    c = v.load_cfg()
    pool = [mk(i) for i in range(100)]
    r, _ = v.build_ladder(pool, [50, 100, 250, 500, 1000], c,
                          leg_caps={50: 5, 100: 5, 250: 5, 500: 5, 1000: 26})
    assert len(r[1000.0]) == 100
    vals = [ol.estimate(r[t], c) for t in sorted(r)]
    assert vals == sorted(vals)
    assert len({ol.key(x) for x in r.values()}) == 5
    # Lower tiers share the same qualifying direction and markets.
    assert set(ol.key(r[50.0])) < set(ol.key(r[1000.0]))


def test_thin_ladder_and_multiple_markets_in_one_game():
    c = v.load_cfg()
    pool = []
    for i in range(15):
        l = mk(i)
        player = "CHIA%d" % i
        l.update(ticker="KXNBAPTSPROT-26DEC30CHIATL-%s-5" % player, side="yes",
                 player=player,
                 side_first={"status": "aligned", "lean": "over", "main_line": 10.5, "line": 4.5})
        pool.append(l)
    r, _ = v.build_ladder(pool, [50, 100, 250, 500, 1000], c)
    assert len(r[1000.0]) == 15
    assert [len(r[t]) for t in sorted(r)] == sorted(len(r[t]) for t in sorted(r))
    assert len({ol.key(x) for x in r.values()}) == 5


@pytest.mark.parametrize("change", [
    {"side_ask": .84},
    {"side_ask": .96},
    {"model_gate": {"ok": True, "model_p": .95, "recal_p": .849}},
    {"model_gate": {"ok": True, "model_p": .89, "recal_p": .881}},
    {"model_gate": {"ok": False, "model_p": .95, "recal_p": .95}},
    {"model_gate": None},
    {"side_first": {"status": "rejected", "lean": "over", "main_line": 2.5, "line": 4.5}},
    {"side_first": None},
    {"ticker": "KXNBAPTS-26DEC30G099-AAA-5", "player": "AAA"},
    {"sharp_p": .70, "cal_p": .90},
])
def test_ordered_ladder_keeps_every_required_gate(change):
    c = v.load_cfg()
    c["_ordered_strict"] = True
    bad = dict(mk(99), **change)
    pool = [mk(1), mk(2), mk(3), bad]
    r, _ = v.build_ladder(pool, [50, 100, 250, 500, 1000], c)
    for legs in r.values():
        assert all((l["ticker"], l["side"]) != (bad["ticker"], bad["side"]) for l in legs)
    assert len(r[1000.0]) == 3


def test_forward_gate_admits_leg_rejected_by_blended_v2_floor():
    c = v.load_cfg()
    x = mk(3, ask=.85, p=.8889)
    x["model_p"] = .8467
    r, _ = v.build_ladder([mk(1), mk(2), x], [50, 1000], c)
    assert x["ticker"] in {l["ticker"] for l in r[1000.0]}


def audit_fixture(legs):
    return {
        "verdict": "UNVERIFIED", "blocks": [], "flags": [],
        "unverified": [
            {"pillar": "availability_context", "check": "officials_context"},
            {"pillar": "availability_context", "check": "weather_context"},
            {"pillar": "availability_context", "check": "pace_context"},
            {"pillar": "microstructure_portfolio", "check": "rfq_quote_shopping_log"},
            {"pillar": "probability_sharp", "check": "sharp_consensus"},
        ],
        "pillars": {
            "standing_rules": {"status": "PASS"},
            "availability_context": {"status": "UNVERIFIED"},
            "microstructure_portfolio": {"status": "UNVERIFIED"},
            "probability_sharp": {"status": "UNVERIFIED", "legs": [
                {"calibrated_p": l["cal_p"], "calibration_problems": [], "price_proxy": False}
                for l in legs]},
        },
    }


def test_only_harmless_unverified_context_is_allowed(monkeypatch):
    monkeypatch.setattr(fp, "V2_CFG", dict(v.load_cfg(), _ordered_strict=True))
    legs = [mk(1), mk(2)]
    a = audit_fixture(legs)
    h = fp.harmless_unverified_audit(a, {"legs": legs})
    assert h
    summary = {"verdict": "UNVERIFIED", "receipt_ok": True, "standing_rules": "PASS",
               "n_blocks": 0, "block_checks": [], "harmless_unverified": h}
    assert fp.audit_refusal_verdict(summary) is None
    assert fp.audit_refusal_verdict(dict(summary, verdict="BLOCK")) == "BLOCK"
    assert fp.audit_refusal_verdict(dict(summary, receipt_ok=False)) == "UNVERIFIED"
    assert fp.audit_refusal_verdict({"skipped": True}) == "UNVERIFIED"

    critical = copy.deepcopy(a)
    critical["unverified"].append({"pillar": "availability_context", "check": "player_availability"})
    assert fp.harmless_unverified_audit(critical, {"legs": legs}) is None
    blocked = copy.deepcopy(a)
    blocked["blocks"] = [{"check": "sharp_disagreement_gt_7pp"}]
    assert fp.harmless_unverified_audit(blocked, {"legs": legs}) is None
    badlegs = copy.deepcopy(legs)
    badlegs[0]["model_gate"]["ok"] = False
    assert fp.harmless_unverified_audit(a, {"legs": badlegs}) is None


@pytest.fixture
def harness(tmp_path, monkeypatch):
    pool = [mk(i, ask=.88 + .01 * (i % 3)) for i in range(12)]
    # Alternate rungs allow the maximum ticket to remain maximum-sized on a retry.
    pool += [mk(i, ask=.92, p=.97, line=9) for i in range(12)]
    state = {"quotes": {}, "accepted": [], "deleted": [], "n": 0, "quote_fn": None,
             "fail_final": None, "audit": "PASS", "late_dup": None}
    lock = threading.Lock()

    monkeypatch.setattr(fp, "V2_CFG", None)
    monkeypatch.setattr(v, "prior_usage", lambda *a, **k: {})
    monkeypatch.setattr(v, "enrich", lambda legs, *a, **k: [dict(l) for l in legs])
    monkeypatch.setattr(v, "screen", lambda legs, *a, **k: ([dict(l) for l in legs], []))
    monkeypatch.setattr(fp, "refresh_leg", lambda l, m: dict(l))
    monkeypatch.setattr(fp, "apply_standing_rules", lambda legs, **k: ([dict(l) for l in legs], []))
    monkeypatch.setattr(fp, "standing_rule_problems", lambda l, **k: [])
    monkeypatch.setattr(sf.Context, "filter", lambda self, legs: ([dict(l) for l in legs], []))
    monkeypatch.setattr(fp, "log_fill", lambda *a, **k: {})

    def audit(ticket, live, receipt_dir):
        return {"verdict": state["audit"], "standing_rules": "PASS", "receipt_ok": True,
                "n_blocks": 0, "block_checks": []}
    monkeypatch.setattr(fp, "run_prebet_audit", audit)

    def gate(legs, **kw):
        rejected = []
        kept = []
        for l in legs:
            if state["fail_final"] and l["ticker"] == state["fail_final"] and (
                    "ordered_preflight" in kw.get("path", "") or "pre_accept" in kw.get("path", "")
                    or "accept_quoted" in kw.get("path", "")):
                rejected.append({"ticker": l["ticker"], "side": l["side"], "reasons": ["price moved"]})
            else:
                kept.append(dict(l))
        return {"kept": kept, "rejected": rejected, "summary": {"rejected": len(rejected)}}
    monkeypatch.setattr(mg, "gate_legs", gate)

    def quote(transport, res, **kw):
        with lock:
            state["n"] += 1
            n = state["n"]
        legs = list(res["legs"])
        k = ol.key(legs)
        mt = "M-" + str(abs(hash(k)))
        mult = (state["quote_fn"](legs, res) if state["quote_fn"] else .8 * ol.posted(legs))
        res.update(legs=legs, n_legs=len(legs), market_ticker=mt, rfq_id="R%d" % n,
                   chosen_quote={"id": "Q%d" % n}, quote_multiple=round(mult, 2),
                   chosen_quote_summary={"fill_mult": round(mult, 4)},
                   _quoted=True, decision="quoted")
        state["quotes"][res["rfq_id"]] = mt
        if state["late_dup"] and not state.get("late_dup_done"):
            state["late_dup_done"] = True
            state["late_dup"](res)
        return res

    def accept(transport, res, min_fill_ratio=0, **kw):
        if not res.get("_quoted"):
            return res
        assert res["rfq_id"] not in state["deleted"]
        res.update(placed=True, decision="PLACED", _accept_attempted=True)
        state["accepted"].append((res["label"], ol.key(res["legs"]), res["quote_multiple"]))
        return res

    monkeypatch.setattr(fp, "quote_rung_live", quote)
    monkeypatch.setattr(fp, "accept_quoted_rung", accept)

    def request(method, path, body=None):
        if method == "GET" and "/markets/" in path:
            return 200, {"market": {"ticker": path.rsplit("/", 1)[-1], "status": "active"}}
        if method == "DELETE" and "/rfqs/" in path:
            state["deleted"].append(path.rsplit("/", 1)[-1])
            return 204, {}
        if method == "GET":
            return 200, {}
        raise AssertionError((method, path, body))

    p = tmp_path / "pool.json"
    p.write_text(json.dumps(pool))
    ledger = tmp_path / "combos.jsonl"
    ledger.write_text("")

    def run(live=True, extra=()):
        args = ["--pool", str(p), "--leg-policy", "v2", "--stake", "2.5",
                "--slate-date", "2026-12-30", "--label", "TEST", "--live-games", "0",
                "--combos-path", str(ledger), "--real-bets-dir", str(tmp_path / "rb"),
                "--receipt-dir", str(tmp_path / "rcpt"), "--budget-s", "300"]
        if live:
            args += ["--live", "--confirm-live", "PLACE"]
        return fp.run(fp.build_parser().parse_args(args + list(extra)), req=request)

    state.update(run=run, pool=pool, ledger=ledger, tmp=tmp_path)
    return state


def record_bought(h, legs):
    # Use the same event vocabulary as the placer ledger reader.
    event = next(iter(sorted(fp.LEDGER_FILL_EVENTS)))
    with h["ledger"].open("a") as f:
        f.write(json.dumps({"event": event, "placed": True, "slate_date": "2026-12-30",
                            "ticket": "EARLIER", "market_ticker": "EARLIER-M",
                            "legs": [{"ticker": l["ticker"], "side": l["side"]} for l in legs]}) + chr(10))


def test_mocked_live_assigns_actual_quotes_in_increasing_order(harness):
    h = harness

    def discounted(legs, res):
        # A lower-tier combination initially receives a better quote than a larger one.
        n = len(legs)
        if n == 8:
            return 1.0
        if n == 11:
            return 2.0
        if n == 9:
            return 3.0
        if n == 12:
            return 4.0
        return 1.5

    h["quote_fn"] = discounted
    s = h["run"]()
    assert [r["decision"] for r in s["rungs"]] == ["PLACED"] * 5, [
        (r["label"], r["decision"]) for r in s["rungs"]]
    qs = [r["quote_multiple"] for r in s["rungs"]]
    assert qs == sorted(qs)
    assert len(s["rungs"][-1]["legs"]) == 12
    assert len({a[1] for a in h["accepted"]}) == 5


def test_mocked_live_retry_replaces_duplicate_maximum_ticket(harness, monkeypatch):
    h = harness
    dry = h["run"](live=False)
    top = dry["rungs"][-1]["legs"]
    original_load = fp.load_same_day_combos
    calls = {"n": 0}

    # Hide the earlier purchase from the initial build so the live pre-quote path
    # must rebuild the duplicate itself.
    def ledger(path, slate):
        calls["n"] += 1
        out = original_load(path, slate)
        if calls["n"] == 1:
            return out
        out["leg_sets"][fp.combo_leg_set(top)] = "EARLIER"
        return out

    monkeypatch.setattr(fp, "load_same_day_combos", ledger)
    s = h["run"]()
    assert [r["decision"] for r in s["rungs"]] == ["PLACED"] * 5, [
        (r["label"], r["decision"], r.get("distinct_alternative_error")) for r in s["rungs"]]
    assert ol.key(s["rungs"][-1]["legs"]) != ol.key(top)
    assert len(s["rungs"][-1]["legs"]) == len(top)
    assert len({ol.key(r["legs"]) for r in s["rungs"]}) == 5


def test_dry_run_rebuilds_previously_bought_combination(harness):
    h = harness
    dry = h["run"](live=False)
    top = dry["rungs"][-1]["legs"]
    record_bought(h, top)
    again = h["run"](live=False)
    r = again["rungs"][-1]
    assert r.get("distinct_alternative", {}).get("duplicate_of") == "EARLIER"
    assert len(r["legs"]) == len(top)
    assert ol.key(r["legs"]) != ol.key(top)
    assert again["non_get_calls"] == 0


def test_mocked_live_repairs_final_model_gate_failure(harness):
    h = harness
    dry = h["run"](live=False)
    bad = dry["rungs"][-1]["legs"][0]["ticker"]
    h["fail_final"] = bad
    s = h["run"]()
    assert [r["decision"] for r in s["rungs"]] == ["PLACED"] * 5, [
        (r["label"], r["decision"]) for r in s["rungs"]]
    for r in s["rungs"]:
        assert bad not in {l["ticker"] for l in r["legs"]}
    assert len({ol.key(r["legs"]) for r in s["rungs"]}) == 5


def test_mocked_live_still_refuses_blocked_audit(harness):
    h = harness
    h["audit"] = "BLOCK"
    s = h["run"]()
    assert not h["accepted"]
    assert all(r["decision"] == "refuse_audit_block" for r in s["rungs"])


def test_saved_dec30_afternoon_pool_replays_as_distinct_ordered_ladder():
    from pathlib import Path

    data = json.loads((Path(__file__).parent / "fixtures" / "d30_pm_ladder_60.json").read_text())
    cfg = v.load_cfg()
    assert cfg["ordered_ladder"] is True and cfg["true_max_1000"] is True
    cfg["_kalshi_event_limits"] = data["event_limits"]
    cfg["_ordered_strict"] = True
    legs = copy.deepcopy(data["legs"])
    assert len(legs) == 60
    tiers = [50.0, 100.0, 250.0, 500.0, 1000.0]
    r, _ = v.build_ladder(legs, tiers, cfg, shared_cap=2,
                          leg_caps={50.0: 12, 100.0: 17, 250.0: 21, 500.0: 24, 1000.0: 26})
    # The late-slate cap on the top tier is ignored; without caps lower tiers are ordered too.
    assert len(r[1000.0]) == len(ol.maximum(legs, cfg))
    assert len(r[1000.0]) > 26
    r, _ = v.build_ladder(legs, tiers, cfg, shared_cap=2)
    assert len({ol.key(r[t]) for t in tiers}) == 5
    estimates = [ol.estimate(r[t], cfg) for t in tiers]
    assert estimates == sorted(estimates)
    for t in tiers:
        assert ol.combo_ok(r[t], cfg)
        assert all(ol.problem(l, cfg) is None for l in r[t])
    for l in ol.eligible(legs, cfg):
        assert not ol.v._true_max_compatible(r[1000.0], l, cfg)
