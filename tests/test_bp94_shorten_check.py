"""BP-94: shorter-ticket check and per-attempt logging. All Kalshi calls are mocked."""
import copy
import json

import pytest

from scripts import requote_loop as rq
from scripts import bp92_requote as bp
from research.live_snipe import fast_parlay_placer as fp
import test_bp92_requote_loop as t92
from test_place_combo import _cos101_isolate_legacy_lower_oos  # noqa: F401


def make_legs(n=12, ask=0.90):
    return [{"ticker": "KXNBAPTSPROT-26DEC30G%d-P%d-5" % (i, i),
             "event_ticker": "KXNBAPTSPROT-26DEC30G%d" % i,
             "side": "yes", "side_ask": ask, "model_p": 0.96,
             "p_cal": 0.90 + i * 0.005, "game_key": "G%d" % i}
            for i in range(n)]


def quote(qid, allin, contracts_base=2.0):
    return {"id": qid, "status": "open", "no_bid_dollars": str(1.0 - 1.0 / (allin * 1.02)),
            "contracts": allin * contracts_base, "all_in": contracts_base}


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, seconds):
        self.t += seconds


class MockClient:
    def __init__(self, legs, short_ratio=0.95, full_ratio=0.60, *,
                 short_error=False, short_empty=False, target_secs=1.0, full_mult=None):
        self.legs = legs
        self.short_ratio = short_ratio
        self.full = full_mult if full_mult is not None else full_ratio * rq.posted_multiplier(legs)
        self.short_error = short_error
        self.short_empty = short_empty
        self.clock = Clock()
        self.seconds = target_secs
        self.opened = []
        self.deleted = []
        self.created = {"full"}
        self.by_market = {}

    def request(self, method, path, body=None):
        if method == "GET" and path.endswith("/portfolio/balance"):
            return 200, {"balance_dollars": "100"}
        if method == "GET" and "/portfolio/fills" in path:
            return 200, {"fills": []}
        if method == "GET" and "/portfolio/orders" in path:
            return 200, {"orders": []}
        if method == "DELETE":
            self.deleted.append(path.rsplit("/", 1)[1])
            return 204, {}
        raise AssertionError("unexpected request: %s %s" % (method, path))

    def open_round(self, legs):
        rid = "short%d" % (len(self.opened) + 1)
        self.opened.append(copy.deepcopy(list(legs)))
        self.clock.t += self.seconds
        if self.short_error:
            raise RuntimeError("mock RFQ error")
        self.created.add(rid)
        qs = [] if self.short_empty else [quote(rid, self.full * self.short_ratio)]
        return {"rfq_id": rid, "quotes": qs, "legs": list(legs), "market_ticker": "M-" + rid}

    def run(self, **kw):
        first = {"rfq_id": "full", "quotes": [quote("qf", self.full)],
                 "legs": list(self.legs), "market_ticker": "M-full"}
        args = dict(legs=self.legs, first_round=first, request=self.request,
                    open_round=self.open_round, max_rounds=1, clock=self.clock, start=0.0)
        args.update(kw)
        return rq.requote_loop(**args)

    def accept(self, out):
        assert out["any_quote"] and out["best_rfq_id"] not in self.deleted
        return out["best_rfq_id"]


@pytest.mark.parametrize("ratio", [0.90, 0.95, 1.05])
def test_short_ticket_chosen_within_tolerance(ratio):
    legs = make_legs()
    m = MockClient(legs, short_ratio=ratio)
    out = m.run()
    assert out["shorten_check"]["chosen"] == "short"
    assert len(out["best_legs"]) == len(legs) - 5
    assert [l["ticker"] for l in out["best_legs"]] == [l["ticker"] for l in legs[5:]]
    assert m.accept(out) == "short1"
    assert m.deleted == ["full"]


def test_full_ticket_kept_when_short_is_more_than_ten_percent_lower():
    m = MockClient(make_legs(), short_ratio=0.89)
    out = m.run()
    assert out["shorten_check"]["chosen"] == "full"
    assert len(out["best_legs"]) == 12
    assert m.accept(out) == "full"
    assert 1 <= len(m.opened) <= 2
    assert set(m.deleted) == m.created - {"full"}


def test_configurable_drop_and_tolerance():
    legs = make_legs()
    m = MockClient(legs, short_ratio=0.85)
    out = m.run(shorten_drop_legs=4, shorten_payout_tolerance=0.20)
    assert out["shorten_check"]["chosen"] == "short"
    assert len(out["best_legs"]) == 8


@pytest.mark.parametrize("ratio", [0.85, 0.90])
def test_skipped_when_full_ticket_fill_fair_is_good(ratio):
    m = MockClient(make_legs(), full_ratio=ratio)
    out = m.run()
    assert not m.opened
    assert out["shorten_check"]["ran"] is False
    assert m.accept(out) == "full"
    assert m.deleted == []


def test_disabled():
    m = MockClient(make_legs())
    out = m.run(shorten_check=False)
    assert not m.opened
    assert out["shorten_check"]["reason"] == "disabled"


@pytest.mark.parametrize("n,minimum", [(12, 9), (5, 4), (4, 4), (3, 2), (2, 2)])
def test_min_legs_floor(n, minimum):
    legs = make_legs(n)
    m = MockClient(legs)
    out = m.run(min_legs=minimum)
    assert len(out["best_legs"]) >= minimum
    assert all(len(x) >= minimum for x in m.opened)
    if n == minimum:
        assert not m.opened
        assert out["shorten_check"]["reason"] == "min_legs"


def test_drops_lowest_calibrated_probability_then_highest_leg_payout():
    legs = make_legs(8)
    for l in legs:
        l["p_cal"] = 0.95
        l["side_ask"] = 0.90
    legs[0]["p_cal"] = 0.86
    legs[0]["model_p"] = 0.99
    legs[1]["p_cal"] = 0.86
    legs[1]["side_ask"] = 0.70
    legs[6]["p_cal"] = 0.87
    kept, dropped = rq.shorten_legs(legs, 3, 2)
    assert [d["ticker"] for d in dropped] == [legs[1]["ticker"], legs[0]["ticker"], legs[6]["ticker"]]
    assert kept == [l for i, l in enumerate(legs) if i not in (0, 1, 6)]


@pytest.mark.parametrize("stage", ["pre", "post"])
def test_failed_validation_keeps_full_ticket(stage):
    m = MockClient(make_legs())

    def validate(legs, rnd):
        if stage == "pre" or rnd is not None:
            return "duplicate_combo"
        return None

    out = m.run(shorten_validate=validate)
    assert out["shorten_check"]["chosen"] == "full"
    assert m.accept(out) == "full"
    assert set(m.deleted) == m.created - {"full"}
    if stage == "pre":
        assert not m.opened


def test_under_target_keeps_full_ticket():
    legs = make_legs(40, ask=0.90)
    posted = rq.posted_multiplier(legs)
    target = posted * 1.5
    assert rq.shortened_target_problem(legs, target) is None
    m = MockClient(legs)
    out = m.run(target_multiple=target)
    assert out["shorten_check"]["chosen"] == "full"
    assert "under_target" in out["shorten_check"]["reason"]
    assert not m.opened
    assert m.accept(out) == "full"


def test_time_budget_is_respected():
    m = MockClient(make_legs(), short_ratio=0.5, target_secs=10)
    m.clock.t = 0
    out = m.run(time_cap_s=5)
    assert len(m.opened) == 1
    assert m.accept(out) == "full"

    m2 = MockClient(make_legs())
    out2 = m2.run(time_cap_s=0)
    assert not m2.opened
    assert m2.accept(out2) == "full"


@pytest.mark.parametrize("mode", ["empty", "error", "exception_validator"])
@pytest.mark.parametrize("approved", [True, False])
def test_ticket_never_ends_unfilled(mode, approved):
    m = MockClient(make_legs(), short_ratio=0.95 if approved else 0.5,
                   short_error=mode == "error", short_empty=mode == "empty")

    def validate(legs, rnd):
        if mode == "exception_validator":
            raise ValueError("validation failed")
        return None

    out = m.run(shorten_validate=validate)
    accepted = m.accept(out)
    assert accepted == "full"
    assert out["shorten_check"]["chosen"] == "full"
    assert set(m.deleted) == m.created - {accepted}
    assert len(m.deleted) == len(set(m.deleted))


def test_attempt_logging_includes_all_fields():
    legs = make_legs()
    m = MockClient(legs)
    out = m.run(stake=2.0)
    assert len(out["requote_attempts"]) == 2
    for a in out["requote_attempts"]:
        assert {"leg_count", "allin_mult", "posted_mult", "fill_mult", "fill_over_fair"} <= set(a)
        assert a["allin_mult"] > 0
    full, short = out["requote_attempts"]
    assert full["leg_count"] == 12 and short["leg_count"] == 7
    assert short["shorten"] is True
    assert full["allin_mult"] == pytest.approx(m.full, rel=1e-4)
    assert short["posted_mult"] == pytest.approx(rq.posted_multiplier(legs[5:]), rel=1e-4)
    info = rq.requote_log_fields(out)["shorten_check"]
    assert info["ran"] and info["chosen"] == "short"
    assert len(info["dropped_legs"]) == 5
    assert info["full_allin_mult"] == full["allin_mult"]
    assert info["short_allin_mult"] == short["allin_mult"]


def test_allin_includes_fees():
    q = {"no_bid_dollars": "0.8", "contracts": "10"}
    assert rq.quote_allin_mult(q) < 5.0
    q2 = {"no_bid_dollars": "0.8", "contracts": "10", "cost": 2.0, "fee": 0.5}
    assert rq.quote_allin_mult(q2) == pytest.approx(4.0)
    assert rq.quote_allin_mult(dict(q2, allin_mult=3.5)) == 3.5
    assert rq.quote_allin_mult({"no_bid_dollars": "0.8"}, stake=5) < 5.0


@pytest.mark.parametrize("case", ["short", "duplicate_legs", "duplicate_ticker", "under_target",
                                  "audit_block", "final_duplicate", "min_legs"])
def test_fast_placer_checks_shortened_ticket(monkeypatch, case):
    legs = make_legs(40 if case == "under_target" else 12)
    posted = rq.posted_multiplier(legs)
    target = posted * 1.5 if case == "under_target" else 2.0

    class FastMock(MockClient):
        def __init__(self):
            super().__init__(legs)
            self.markets = {}
            self.accepted = []

        def __call__(self, method, path, body=None):
            p = path.split("?")[0]
            if method == "POST" and "multivariate_event_collections" in p:
                sel = list(body["selected_markets"])
                mt = "M-full" if len(sel) == len(legs) else "M-short-%d" % len(sel)
                self.markets[mt] = sel
                return 200, {"market_ticker": mt}
            if method == "POST" and p.endswith("/communications/rfqs"):
                mt = body["market_ticker"]
                rid = "full" if mt == "M-full" else "short-%s" % len(self.markets[mt])
                self.by_market[rid] = mt
                self.created.add(rid)
                return 201, {"id": rid}
            if method == "GET" and p.endswith("/communications/quotes"):
                rid = path.split("rfq_id=")[1].split("&")[0]
                mult = self.full if rid == "full" else self.full * 0.95
                return 200, {"quotes": [dict(quote("q-" + rid, mult), rfq_id=rid)]}
            if method == "PUT" and p.endswith("/accept"):
                self.accepted.append(p.split("/")[-4])
                return 204, {}
            if method == "GET" and "/markets/" in p:
                return 200, {"market": {"mve_selected_legs": []}}
            if method == "GET" and "/portfolio/fills" in p:
                if self.accepted:
                    return 200, {"fills": [{"fill_id": "f1", "count_fp": "10",
                                           "yes_price_dollars": "0.1", "fee_cost": "0",
                                           "order_id": "o1"}]}
                return 200, {"fills": []}
            return self.request(method, path, body)

    from research.live_snipe import mandatory_model_gate as mg
    monkeypatch.setattr(mg, "gate_legs", lambda legs, **kw: {"rejected": [], "summary": {}})
    monkeypatch.setattr(fp, "run_prebet_audit", lambda ticket, live, receipt_dir: {
        "verdict": "BLOCK" if case == "audit_block" else "PASS", "standing_rules": "PASS"})
    m = FastMock()
    short5, _ = rq.shorten_legs(legs, 5)
    short3, _ = rq.shorten_legs(legs, 3)
    ledger = {"tickers": {}, "leg_sets": {}, "fill_ids": {}, "order_ids": {}}
    if case == "duplicate_legs":
        for sl in (short5, short3):
            ledger["leg_sets"][fp.combo_leg_set(sl)] = "earlier"
    if case == "duplicate_ticker":
        for sl in (short5, short3):
            ledger["tickers"]["M-short-%d" % len(sl)] = "earlier"
    reg = fp.ComboRegistry(ledger)
    res = {"label": "T1", "legs": legs, "target_multiple": target,
           "prebet_audit": {"verdict": "PASS"}, "_combo_registry": reg}
    fp.quote_rung_live(m, res, stake=2.0, quote_wait_s=0, requote_rounds=1,
                       sleep=m.clock.sleep, min_legs=12 if case == "min_legs" else 2)
    if case == "final_duplicate":
        assert res["shorten_check"]["chosen"] == "short"
        reg.ledger["leg_sets"][fp.combo_leg_set(res["legs"])] = "concurrent"
        # The run-level final checker restores the full ticket; exercise that restoration.
        fp._restore_full_rung(m, res, "duplicate_combo")
    fp.accept_quoted_rung(m, res, min_fill_ratio=0, sleep=lambda _: None)
    assert len(m.accepted) == 1
    if case == "short":
        assert m.accepted == ["short-7"]
        assert len(res["legs"]) == 7
        assert res["market_ticker"] == "M-short-7"
    else:
        assert m.accepted == ["full"]
        assert len(res["legs"]) == len(legs)
        assert res["market_ticker"] == "M-full"
    assert set(m.by_market) - set(m.accepted) == set(m.deleted)

    # The same final checks are used by log_fill for receipts and the combos ledger.
    assert "shorten_check" in rq.requote_log_fields(res)


def test_cli_flags():
    ap = fp.build_parser()
    default = ap.parse_args(["--pool", "x"])
    assert not default.no_shorten_check
    assert default.shorten_drop_legs is None
    assert default.shorten_payout_tolerance == 0.10
    args = ap.parse_args(["--pool", "x", "--no-shorten-check", "--shorten-drop-legs", "3",
                          "--shorten-payout-tolerance", "0.05"])
    assert args.no_shorten_check and args.shorten_drop_legs == 3
    assert args.shorten_payout_tolerance == 0.05
    with pytest.raises(SystemExit):
        ap.parse_args(["--pool", "x", "--shorten-drop-legs", "0"])
    with pytest.raises(SystemExit):
        ap.parse_args(["--pool", "x", "--shorten-payout-tolerance", "1.5"])


@pytest.mark.parametrize("short_ratio,chosen", [(0.95, "short"), (0.70, "full")])
def test_fast_run_writes_shorten_log(tmp_path, monkeypatch, short_ratio, chosen):
    clock = t92.Clock()
    t92._patch_sleep(monkeypatch, clock)
    markets, pool = t92.make_pool(n=150, games=30)
    pp = tmp_path / "pool.json"
    pp.write_text(json.dumps(pool))
    monkeypatch.setattr(fp, "run_prebet_audit", lambda ticket, live, receipt_dir: {
        "verdict": "PASS", "standing_rules": "PASS", "receipt_ok": True})
    from research.live_snipe import mandatory_model_gate as mg
    monkeypatch.setattr(mg, "gate_legs", lambda legs, **kw: {
        "rejected": [], "kept": list(legs), "summary": {}})
    original_count = [None]

    def qf(key, rid):
        if original_count[0] is None:
            original_count[0] = len(key)
        full = 0.60 * (0.93 ** -original_count[0])
        return [full if len(key) == original_count[0] else full * short_ratio]

    class AfterAcceptKalshi(t92.LiveKalshi):
        def __call__(self, method, path, body=None):
            if method == "GET" and "/portfolio/fills" in path and not self.accepted:
                return 200, {"fills": []}
            return super().__call__(method, path, body)

    fake = AfterAcceptKalshi(markets, qf, clock)
    args = t92.live_args(tmp_path, pp, ["--ladder", "50", "--no-inversion-guard",
                                       "--requote-rounds", "1", "--leg-policy", "legacy"])
    summary = fp.run(args, req=fake)
    r = summary["rungs"][0]
    assert r["decision"] == "PLACED", r
    assert r["shorten_check"]["chosen"] == chosen, r["shorten_check"]
    rows = [json.loads(x) for x in (tmp_path / "combos.jsonl").read_text().splitlines()]
    assert rows[-1]["shorten_check"] == r["shorten_check"]
    receipts = list((tmp_path / "rb").glob("*.json"))
    assert receipts
    assert json.loads(receipts[0].read_text())["shorten_check"] == r["shorten_check"]
    for a in rows[-1]["requote_attempts"]:
        assert {"leg_count", "allin_mult", "posted_mult", "fill_mult", "fill_over_fair"} <= set(a)
    accepted = {a[0] for a in fake.accepted}
    assert set(fake.rfqs) - accepted == set(fake.deleted)
    assert len(accepted) == 1



@pytest.mark.parametrize("case", ["short", "full", "duplicate", "disabled", "short_quote_refused",
                                  "short_accept_refused"])
def test_place_combo_shortening(tmp_path, monkeypatch, case):
    import test_place_combo as tp
    from scripts import place_combo as pc

    teams = ["BOS", "NYK", "ATL", "CHI", "DAL", "DEN", "MIA", "ORL"]
    legs = []
    for i in range(8):
        ev = "KXNBAPTSPROT-26DEC01G%d" % i
        item = tp._leg(i + 1, p=0.98, ask=0.80, team=teams[i], tip=tp.TIP,
                       ticker=ev + "-P%d-10" % i, event=ev, game="G%d" % i)
        item["prot_available"] = True
        legs.append(item)
    prepared = [dict(x) for x in pc.apply_protected_picks_default(legs)[0]]

    class Client(t92.PCClient):
        def __init__(self):
            super().__init__([])
            self.markets = {}
            self.rfq_markets = {"rfq-live": "KXMVE-full"}
            self.last_mt = "KXMVE-full"

        def req(self, method, path, body=None):
            p = path.split("?")[0]
            if method == "POST" and "multivariate_event_collections" in p:
                self.calls.append((method, path, body))
                n = len(body["selected_markets"])
                mt = "KXMVE-full" if n == len(legs) else "KXMVE-short-%d" % n
                self.markets[mt] = n
                self.last_mt = mt
                return 200, {"market_ticker": mt}
            if method == "POST" and p.endswith("/communications/rfqs"):
                self.calls.append((method, path, body))
                rid = "rfq-%d" % (len(self.rfqs) + 1)
                self.rfqs.append(rid)
                self.rfq_markets[rid] = body["market_ticker"]
                return 201, {"id": rid}
            if method == "GET" and p.endswith("/communications/quotes"):
                self.calls.append((method, path, body))
                rid = path.split("rfq_id=")[1].split("&")[0]
                mt = self.rfq_markets[rid]
                full = 0.70 / (0.80 ** len(legs))
                ratio = 0.70 if case == "full" else 0.95
                mult = full if mt == "KXMVE-full" else full * ratio
                q = tp._quote(rid, 1.0 / mult, 3.0 * mult, qid="q-" + rid)
                if case == "short_quote_refused" and mt != "KXMVE-full":
                    q["creator_id"] = "own-maker"
                return 200, {"quotes": [q]}
            if method == "PUT" and p.endswith("/accept"):
                self.calls.append((method, path, body))
                self.accepted.append(p)
                if case == "short_accept_refused" and "/rfq-1/" in p:
                    return 400, {"error": "expired"}
                return 204, {}
            return super().req(method, path, body)

    client = Client()
    # place_combo uses the supplied initial RFQ and quotes.
    full = 0.70 / (0.80 ** len(legs))
    initial = tp._quote("rfq-live", 1.0 / full, 3.0 * full, qid="q-initial")
    combos = tmp_path / "combos.jsonl"
    kw = dict(
        ticket_id="BP94", placer="tests/test_bp94_shorten_check.py",
        posted_mult=1.0 / (0.80 ** len(legs)), now=tp.FRESH, alt_ladder_params=tp.W1_PARAMS,
        client=client, live=True, dry_run=False, ledger_path=tmp_path / "refusals.jsonl",
        forecast_out={}, fresh_out=[], forecast_fetched_at=tp.FC_AT,
        combo_row=tp._full_receipt_row(prepared, ticket_id="BP94", mve="KXMVE-full"),
        cash_before=10.0, combos_path=combos, prebet_receipt_dir=tmp_path / "prebet",
        requote_sleep=lambda s: None, requote_quote_wait_s=0, requote_rounds=1,
        our_rfq_id="rfq-live", quotes=[initial], market_ticker="KXMVE-full",
        owner_requested=True, self_creator_prefix="own-",
    )
    if case == "disabled":
        kw["shorten_check"] = False
    if case == "duplicate":
        from research.live_snipe import fast_parlay_placer as _fp
        duplicate_shorts = [rq.shorten_legs(prepared, n)[0] for n in (5, 3)]
        duplicate_sets = {_fp.combo_leg_set(sl): "OLD" for sl in duplicate_shorts}
        original_load = _fp.load_same_day_combos

        def load(path, day):
            data = original_load(path, day)
            data["leg_sets"].update(duplicate_sets)
            return data

        monkeypatch.setattr(_fp, "load_same_day_combos", load)

    res = pc.place_combo(legs, **kw)
    assert res.placed, (res.decision, res.reasons, res.notes, res.requote)
    expected = "short" if case == "short" else "full"
    assert res.requote["shorten_check"]["chosen"] == expected, res.requote
    rows = [json.loads(x) for x in combos.read_text().splitlines()]
    written = [r for r in rows if r.get("ticket_id") == "BP94"]
    assert written, (res.notes, rows)
    assert written[-1]["shorten_check"]["chosen"] == expected
    assert "_shorten_fallback" not in res.requote
    final_rfq = client.accepted[-1].split("/")[-4]
    all_rfqs = {"rfq-live"} | set(client.rfqs)
    assert all_rfqs - {final_rfq} == set(client.deleted)
    if expected == "short":
        assert len(written[-1]["legs"]) == 3
