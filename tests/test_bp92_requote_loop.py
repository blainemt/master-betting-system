"""BP-92: requote loop, leg swaps, tag cap, per-leg probability floor, ladder inversion.

No network: every Kalshi call goes through an in-memory mock. Run:
  python3 -m pytest -q tests/test_bp92_requote_loop.py
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "live_snipe"))

from scripts import requote_loop as rq  # noqa: E402
from research.live_snipe import fast_parlay_placer as fp  # noqa: E402
import test_fast_parlay_placer as fpt  # noqa: E402


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def leg(t, side="yes", ask=0.95, model_p=0.93, game=None):
    d = {"ticker": t, "side": side, "side_ask": ask, "model_p": model_p}
    if game:
        d["game_key"] = game
    return d


def quote(qid, fill_mult, rfq_id=None):
    fill_mult = max(float(fill_mult), 1.0001)
    q = {"id": qid, "status": "open", "no_bid_dollars": str(round(1 - 1 / fill_mult, 6))}
    if rfq_id:
        q["rfq_id"] = rfq_id
    return q


LEGS = [leg("KXNBAPTSPROT-26DEC29G1-A-5", game="G1"), leg("KXNBAPTSPROT-26DEC29G1-B-5", game="G1"),
        leg("KXNBAPTSPROT-26DEC29G2-C-5", game="G2")] + [    leg("KXNBAPTSPROT-26DEC29G%d-X%d-5" % (4 + i, i), game="G%d" % (4 + i)) for i in range(60)]
FAIR = rq.posted_multiplier(LEGS)  # ~1.17


class LoopMock:
    """open_round returns scripted quotes per round."""

    def __init__(self, rounds, clock):
        self.rounds = list(rounds)
        self.clock = clock
        self.calls = []
        self.n = 1
        self.opened_legs = []

    def request(self, method, path, body=None):
        self.calls.append((method, path))
        return 204, {}

    def open_round(self, legs):
        self.n += 1
        self.clock.t += 6.0
        self.opened_legs.append(list(legs))
        mults = self.rounds[self.n - 2] if self.n - 2 < len(self.rounds) else []
        rid = "rfq%d" % self.n
        return {"rfq_id": rid, "quotes": [quote("q%d_%d" % (self.n, i), m) for i, m in enumerate(mults)],
                "legs": list(legs), "market_ticker": "MVE%d" % self.n}

    def deleted(self):
        return [p.rsplit("/", 1)[1] for m, p in self.calls if m == "DELETE"]


def run_loop(first_mults, later, *, swap=None, max_rounds=3, cap=60.0, clock=None, shorten_check=True):
    clock = clock or Clock()
    mock = LoopMock(later, clock)
    first = {"rfq_id": "rfq1", "quotes": [quote("q1_%d" % i, m) for i, m in enumerate(first_mults)],
             "legs": LEGS}
    out = rq.requote_loop(legs=LEGS, first_round=first, request=mock.request, open_round=mock.open_round,
                          swap=swap, max_rounds=max_rounds, time_cap_s=cap, clock=clock, start=clock.t,
                          shorten_check=shorten_check)
    return out, mock


def test_defaults():
    assert rq.DEFAULT_REQUOTE_ROUNDS == 3
    assert rq.DEFAULT_REQUOTE_TIME_CAP_S == 60.0
    assert rq.DEFAULT_EARLY_ACCEPT_FILL_FAIR == 0.85
    assert rq.DEFAULT_TAG_CAP_RATIO == 1.25
    assert rq.DEFAULT_PROB_FLOOR == 0.85 and rq.FALLBACK_PROB_FLOOR == 0.85
    a = fp.build_parser().parse_args(["--pool", "x"])
    assert a.requote_rounds == 3 and a.requote_time_cap_s == 60.0 and a.tag_cap_ratio == 1.25
    assert a.prob_floor == 0.85 and a.prob_floor_fallback == 0.85 and not a.no_requote


def test_accepts_best_of_3_rounds_and_records_attempts():
    # fair ~1.166; fill 0.3x fair etc, all below 0.85
    out, mock = run_loop([3.0], [[4.5], [3.8]], shorten_check=False)
    assert out["requote_rounds"] == 3
    assert out["requote_stop_reason"] == "max_rounds"
    assert out["best_round"] == 2
    assert out["best"]["fill_mult"] == pytest.approx(4.5, rel=1e-3)
    assert out["requote_improved"] is True
    for a in out["requote_attempts"]:
        assert set(a) >= {"round", "rfq_id", "quote_count", "best_fill_mult", "fair_mult",
                          "fill_over_fair", "swaps", "elapsed_s"}
    assert [a["rfq_id"] for a in out["requote_attempts"]] == ["rfq1", "rfq2", "rfq3"]


def test_stops_at_time_cap():
    clock = Clock()
    out, mock = run_loop([3.0], [[4.0], [5.0]], cap=5.0, clock=clock)
    # each open_round advances 6 s > 5 s cap, so round 2 is the last
    assert out["requote_rounds"] == 2
    assert out["requote_stop_reason"] == "time_cap"
    assert out["best_round"] == 2


def test_early_accept_at_085():
    # BP-95 / RT-20261230-03: early accept is judged on the all-in (after-fee) ratio,
    # so the round-1 quote must clear 0.85 after fees (0.86x fair pre-fee is ~0.81 all-in).
    good = 0.97 * FAIR
    out, mock = run_loop([good], [[0.99 * FAIR], [0.99 * FAIR]])
    assert out["requote_rounds"] == 1
    assert out["requote_stop_reason"] == "early_accept_fill_fair"
    assert mock.opened_legs == []


def test_superseded_rfqs_deleted():
    out, mock = run_loop([3.0], [[4.5], [3.8]], shorten_check=False)
    assert sorted(mock.deleted()) == ["rfq1", "rfq3"]
    assert out["best_rfq_id"] == "rfq2"


def test_leg_swap_improves_quote():
    alt = leg("KXNBAPTSPROT-26DEC29G3-D-5", game="G3", model_p=0.95)
    tried = set()

    def swap(legs, n):
        return rq.propose_swaps(legs, [alt], tried=tried)

    out, mock = run_loop([3.0], [[6.0], [5.5]], swap=swap)
    swaps = out["requote_attempts"][1]["swaps"]
    assert swaps and swaps[0]["in"] == alt["ticker"]
    assert swaps[0]["out_same_game_stack"] is True  # same-game stack leg replaced first
    assert out["best_round"] == 2
    assert out["best"]["fill_mult"] == pytest.approx(6.0, rel=1e-3)
    assert alt["ticker"] in [l["ticker"] for l in out["best_legs"]]


def test_swap_requires_equal_or_higher_probability_and_gates():
    weak = leg("KXNBAPTSPROT-26DEC29G3-W-5", game="G3", model_p=0.80)
    new, swaps = rq.propose_swaps(LEGS, [weak])
    assert swaps == []
    strong = leg("KXNBAPTSPROT-26DEC29G3-S-5", game="G3", model_p=0.95)
    new, swaps = rq.propose_swaps(LEGS, [strong], leg_ok=lambda c: False)
    assert swaps == []


def test_never_unfilled_when_any_quote_exists():
    out, mock = run_loop([], [[], [1.05]])  # terrible quote, still returned
    assert out["any_quote"] is True
    assert out["best"]["fill_mult"] == pytest.approx(1.05, rel=1e-3)
    out2, _ = run_loop([1.02], [[], []])
    assert out2["any_quote"] is True and out2["best_rfq_id"] == "rfq1"


def test_tag_cap_125():
    legs = [leg("T%d" % i, ask=0.95) for i in range(200)]
    kept, dropped, info = rq.cap_legs_to_tag(legs, 100.0)
    pm = rq.posted_multiplier(kept)
    assert pm <= 125.0 + 1e-9 and pm >= 100.0
    assert dropped and all(d["stage"] == "tag_cap" for d in dropped)
    pool = [leg("T%d" % i, ask=0.95 - i * 0.0001) for i in range(200)]
    rungs = fp.build_ladder(pool, [50.0, 100.0, 250.0, 500.0, 1000.0], tag_cap_ratio=1.25)
    for tag, ls in rungs.items():
        assert fp.posted_multiplier(ls) <= tag * 1.25 + 1e-6, tag
    wave, _ = fp.build_wave(pool, [50.0, 100.0, 250.0, 500.0, 1000.0], shared_cap=None, tag_cap_ratio=1.25)
    for tag, ls in wave.items():
        assert fp.posted_multiplier(ls) <= tag * 1.25 + 1e-6, tag


def test_prob_floor_090_falls_back_to_085():
    strong = [leg("S%d" % i, model_p=0.91) for i in range(5)]
    mid = [leg("M%d" % i, model_p=0.87) for i in range(5)]
    ch = rq.choose_prob_floor(strong + mid, lambda ls: len(ls) >= 4, floor=0.90)
    assert ch["prob_floor_used"] == 0.90 and len(ch["legs"]) == 5
    ch = rq.choose_prob_floor(strong[:2] + mid, lambda ls: len(ls) >= 4, floor=0.90)
    assert ch["prob_floor_used"] == 0.85 and len(ch["legs"]) == 7 and ch["fallback_used"]
    nomodel = [{"ticker": "X", "side": "yes", "side_ask": 0.9}]
    ch = rq.choose_prob_floor(nomodel, lambda ls: True)
    assert ch["prob_floor_used"] is None and ch["legs"] == nomodel


def test_inversion_check():
    assert rq.inversion_check(500, 55.0, (250, 58.5))["inverted"] is True
    assert rq.inversion_check(500, 60.0, (250, 58.5)) is None
    assert rq.inversion_check(250, 10.0, None) is None


# ---------------------------------------------------------------- fast placer live (mock)

class LiveKalshi:
    """Mock Kalshi: markets, collections keyed by leg set, RFQs, quotes per collection."""

    def __init__(self, markets, quote_fn, clock):
        self.markets = markets
        self.quote_fn = quote_fn
        self.clock = clock
        self.calls = []
        self.collections = {}
        self.rfqs = {}
        self.deleted = []
        self.accepted = []
        self.n = 0

    def __call__(self, method, path, body=None):
        self.calls.append((method, path, body))
        p = path.split("?")[0]
        if method == "GET" and "/markets/" in p:
            t = p.rsplit("/", 1)[1]
            if t in self.markets:
                return 200, {"market": self.markets[t]}
            if t in self.collections.values():
                return 200, {"market": {"mve_selected_legs": []}}
            return 404, {}
        if method == "POST" and "multivariate_event_collections" in p:
            key = tuple(sorted((s["market_ticker"], s["side"]) for s in body["selected_markets"]))
            mt = self.collections.setdefault(key, "KXMVE-C%d" % len(self.collections))
            return 200, {"market_ticker": mt}
        if method == "POST" and p.endswith("/communications/rfqs"):
            self.n += 1
            rid = "rfq%d" % self.n
            self.rfqs[rid] = body["market_ticker"]
            return 201, {"id": rid}
        if method == "GET" and p.endswith("/communications/quotes"):
            rid = path.split("rfq_id=")[1].split("&")[0]
            mt = self.rfqs[rid]
            key = next(k for k, v in self.collections.items() if v == mt)
            return 200, {"quotes": [quote("q-" + rid, m, rid) for m in self.quote_fn(key, rid)]}
        if method == "DELETE" and "/communications/rfqs/" in p:
            self.deleted.append(p.rsplit("/", 1)[1])
            return 204, {}
        if method == "PUT" and p.endswith("/accept"):
            parts = p.split("/")
            self.accepted.append((parts[-4], parts[-2]))
            return 204, {}
        if method == "GET" and "/portfolio/balance" in p:
            return 200, {"balance_dollars": "100.00"}
        if method == "GET" and "/portfolio/fills" in p:
            mt = path.split("ticker=")[1].split("&")[0]
            return 200, {"fills": [{"fill_id": "f1", "count_fp": "2000", "yes_price_dollars": "0.0025",
                                   "fee_cost": "0", "order_id": "o1", "ticker": mt}]}
        if method == "GET" and "/portfolio/orders" in p:
            return 200, {"orders": [{"order_id": "o1", "initial_count_fp": "10"}]}
        raise AssertionError("unexpected %s %s" % (method, path))


def make_pool(n=40, games=10, ask=0.93, model_p=0.93):
    markets, pool = {}, []
    for i in range(n):
        t = "KXNBAPTSPROT-26DEC29G%d-P%d-5" % (i % games, i)
        markets[t] = fpt.mk(t, ya=ask, yb=ask - 0.02)
        pool.append(fpt.leg(t, model_p=model_p))
    return markets, pool


def live_args(tmp_path, pool_path, extra=()):
    return fp.build_parser().parse_args([
        "--pool", str(pool_path), "--live", "--confirm-live", "PLACE", "--stake", "5",
        "--ladder", "50,100", "--shared-leg-cap", "0", "--min-fill-ratio", "0",
        "--quote-wait-s", "0", "--budget-s", "600", "--receipt-dir", str(tmp_path / "rcpt"),
        "--combos-path", str(tmp_path / "combos.jsonl"), "--real-bets-dir", str(tmp_path / "rb"),
        "--slate-date", "2026-12-29"] + list(extra))


def _patch_sleep(monkeypatch, clock):
    monkeypatch.setattr(fp.time, "sleep", clock.sleep)
    monkeypatch.setattr(rq.time, "sleep", clock.sleep)
    monkeypatch.setattr(fp.time, "monotonic", clock)
    monkeypatch.setattr(rq.time, "monotonic", clock)


def test_fast_loop_runs_on_block_verdict_and_logs(tmp_path, monkeypatch):
    clock = Clock()
    _patch_sleep(monkeypatch, clock)
    markets, pool = make_pool(n=150, games=30)
    pp = tmp_path / "pool.json"
    pp.write_text(json.dumps(pool))
    monkeypatch.setattr(fp, "run_prebet_audit", lambda ticket, live, receipt_dir: {
        "verdict": "BLOCK", "standing_rules": "PASS", "receipt_ok": True})
    fake = LiveKalshi(markets, lambda key, rid: [0.75 * fp.posted_multiplier([{"side_ask": 0.93}] * len(key))], clock)
    s = fp.run(live_args(tmp_path, pp), req=fake)
    assert s["mode"] == "live"
    for r in s["rungs"]:
        assert r["prebet_audit"]["verdict"] == "BLOCK"
        assert r["requote_rounds"] == 3, ([(a["elapsed_s"], a["fill_over_fair"], a["fair_mult"]) for a in r.get("requote_attempts")], r.get("requote_stop_reason"), r.get("decision"), r.get("posted_mult"), fp.time.monotonic, rq.time.monotonic)
        assert r["requote_context"]["prebet_audit_verdict"] == "BLOCK"
        assert r["decision"] == "PLACED"
    assert len(fake.accepted) == len(s["rungs"])
    print([(r["label"], r["decision"], r.get("logging"), r.get("logging_error"), r.get("accept_status")) for r in s["rungs"]])
    rows = [json.loads(x) for x in (tmp_path / "combos.jsonl").read_text().splitlines()]
    assert rows
    for row in rows:
        assert len(row["requote_attempts"]) == 3
        assert row["requote_rounds"] == 3
        assert "requote_improved" in row and "prob_floor_used" in row
        assert row["chosen_quote_summary"]["quote_id"]
    receipts = list((tmp_path / "rb").glob("*.json"))
    assert receipts and all("requote_attempts" in json.loads(p.read_text()) for p in receipts)
    # superseded RFQs deleted: every RFQ except accepted ones
    accepted_rfqs = {a[0] for a in fake.accepted}
    assert set(fake.rfqs) - accepted_rfqs <= set(fake.deleted)


def test_fast_inversion_triggers_rebuild(tmp_path, monkeypatch):
    clock = Clock()
    _patch_sleep(monkeypatch, clock)
    markets, pool = make_pool(n=140, games=28)
    pp = tmp_path / "pool.json"
    pp.write_text(json.dumps(pool))
    # 100x tier gets a worse quote than 50x tier
    def qf(key, rid):
        return [80.0] if len(key) <= 56 else ([95.0] if len(key) > 70 else [40.0])
    fake = LiveKalshi(markets, qf, clock)
    s = fp.run(live_args(tmp_path, pp, ["--requote-rounds", "1"]), req=fake)
    by = {r["target_multiple"]: r for r in s["rungs"]}
    inv = by[100.0].get("ladder_inversion_rebuild")
    assert inv and inv["inverted"] is True
    assert inv["rebuilt"] is True and inv["resolved"] is True
    assert by[100.0]["quote_multiple"] > by[50.0]["quote_multiple"]
    assert "rfq2" in fake.deleted  # superseded original 100x RFQ
    assert all(r["decision"] == "PLACED" for r in s["rungs"])


def test_rebuild_inverted_rung_uses_fresh_or_more_legs():
    legs = [leg("A%d" % i, ask=0.9, game="G%d" % i) for i in range(3)]
    cands = legs + [leg("B%d" % i, ask=0.9, game="H%d" % i) for i in range(8)]
    new, info = fp.rebuild_inverted_rung(legs, cands, lower_multiple=5.0, tag=5.0)
    assert info["rebuild_kind"] in ("fresh_leg_set", "more_legs")
    assert fp.posted_multiplier(new) > fp.posted_multiplier(legs)


# ---------------------------------------------------------------- place_combo (mock)

import test_place_combo as tp  # noqa: E402
from test_place_combo import _cos101_isolate_legacy_lower_oos  # noqa: E402,F401
from scripts import place_combo as pc  # noqa: E402


class PCClient:
    """Mock Kalshi for place_combo: serves scripted quote sets per RFQ in creation order."""

    def __init__(self, quote_sets):
        self.quote_sets = list(quote_sets)
        self.calls = []
        self.rfqs = []
        self.deleted = []
        self.accepted = []

    def req(self, method, path, body=None):
        self.calls.append((method, path, body))
        p = path.split("?")[0]
        if method == "POST" and "multivariate_event_collections" in p:
            return 200, {"market_ticker": "KXMVE-TEST"}
        if method == "POST" and p.endswith("/communications/rfqs"):
            rid = "rfq-live" if not self.rfqs else "rfq-%d" % (len(self.rfqs) + 1)
            self.rfqs.append(rid)
            return 201, {"id": rid}
        if method == "GET" and p.endswith("/communications/quotes"):
            rid = path.split("rfq_id=")[1].split("&")[0]
            idx = self.rfqs.index(rid) if rid in self.rfqs else 0
            qs = self.quote_sets[idx] if idx < len(self.quote_sets) else []
            return 200, {"quotes": [dict(q, rfq_id=rid) for q in qs]}
        if method == "DELETE":
            self.deleted.append(p.rsplit("/", 1)[1])
            return 204, {}
        if method == "PUT" and p.endswith("/accept"):
            self.accepted.append(p)
            return 204, {}
        return 200, {}


def _pc_legs():
    out = []
    for i in (1, 2):
        item = tp._leg(i, p=0.95, ask=0.80, team="BOS", tip=tp.TIP)
        item["prot_available"] = True
        out.append(item)
    return out


def _run_pc(tmp_path, client, **kw):
    tl = _pc_legs()
    args = dict(
        ticket_id="BP92", placer="tests/test_bp92_requote_loop.py",
        posted_mult=1.0 / 0.64, now=tp.FRESH, alt_ladder_params=tp.W1_PARAMS,
        client=client, live=True, dry_run=False,
        ledger_path=tmp_path / "refusals.jsonl",
        forecast_out={}, fresh_out=[], forecast_fetched_at=tp.FC_AT,
        combo_row=tp._full_receipt_row(pc.apply_protected_picks_default(tl)[0], ticket_id="BP92",
                                      mve="KXMVE-TEST"),
        cash_before=10.0, combos_path=tmp_path / "combos.jsonl",
        prebet_receipt_dir=tmp_path / "prebet",
        requote_sleep=lambda s: None, requote_quote_wait_s=0,
    )
    args.update(kw)
    return pc.place_combo(tl, **args)


def test_place_combo_requote_runs_with_allow_under_target_and_logs(tmp_path, _cos101_isolate_legacy_lower_oos):
    # round 1 quote: poor; later rounds better but still < 0.85 fill/fair
    q1 = tp._quote("rfq-live", 0.80, 6.0, qid="q1")
    q2 = tp._quote("x", 0.72, 6.5, qid="q2")
    q3 = tp._quote("x", 0.76, 6.2, qid="q3")
    client = PCClient([[q1], [q2], [q3]])
    res = _run_pc(tmp_path, client, owner_requested=True, allow_under_target=True,
                  under_target_override_reason="test best available")
    rq_log = res.requote or {}
    assert rq_log.get("requote_rounds") == 3, (res.decision, res.reasons, res.notes, rq_log)
    assert rq_log["requote_attempts"][0]["rfq_id"] == "rfq-live"
    assert res.rfq_id == "rfq-2" or rq_log.get("best_rfq_id") == "rfq-2"
    assert "rfq-live" in client.deleted and "rfq-3" in client.deleted
    assert client.accepted and "rfq-2" in client.accepted[0]
