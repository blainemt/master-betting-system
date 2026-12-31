"""BUG-32 (Dec 30 2026): fast_parlay_placer live guards.

1. pre-bet audit BLOCK / UNVERIFIED refuse by default in live mode; explicit
   --allow-audit-block "<reason>" override is accepted and logged.
2. cross-rung duplicate combo guard (same run + open same-day ledger rows).
3. fill attribution: fills of earlier tickets on the same combo market are not
   counted for this rung (D30_MAX_1000X logged stake 4.998 vs requested 2.5).
4. rung label vs posted multiple: under-target rungs fill at the best quote and log the actual multiple.

No network: every Kalshi call goes through an in-memory mock. The ledger is a
tmp_path file; data/real_kalshi_combos.jsonl is never written.
"""
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research" / "live_snipe"))

from research.live_snipe import fast_parlay_placer as fp  # noqa: E402
from research.live_snipe import mandatory_model_gate as mg  # noqa: E402
import test_fast_parlay_placer as fpt  # noqa: E402

REAL_LEDGER = ROOT / "data" / "real_kalshi_combos.jsonl"


def _md5(p):
    return hashlib.md5(p.read_bytes()).hexdigest() if p.exists() else None


@pytest.fixture(autouse=True)
def _never_touch_real_ledger(monkeypatch, tmp_path):
    before = _md5(REAL_LEDGER)
    monkeypatch.setattr(mg, "LOG_PATH", tmp_path / "gate_log.jsonl")
    monkeypatch.setattr(fp.time, "sleep", lambda s: None)
    # mandatory model gate is not under test here; let every synthetic leg through
    monkeypatch.setattr(mg, "gate_legs", lambda legs, **kw: {
        "kept": list(legs), "rejected": [], "summary": {"mocked": True}})
    yield
    assert _md5(REAL_LEDGER) == before, "test wrote data/real_kalshi_combos.jsonl"


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


class Kalshi:
    """Mock Kalshi with per-accept fills.

    fill_mode:
      * "after_accept": a new fill appears only after this market's accept (realistic).
      * "always": the fills endpoint always lists a fill (legacy mock behaviour).
    stale_visible_after: polls after accept before the new fill shows up.
    """

    def __init__(self, markets, quote_mult=None, *, fill_mode="after_accept", stake=2.5,
                 contracts=None, delay_polls=0):
        self.markets = markets
        self.quote_mult = quote_mult
        self.fill_mode = fill_mode
        self.stake = stake
        self.contracts = contracts
        self.delay_polls = delay_polls
        self.collections = {}
        self.rfqs = {}
        self.accepted = []
        self.deleted = []
        self.fills = {}  # mt -> list of fills
        self.pending = {}  # mt -> polls remaining before new fill visible
        self.n = 0
        self.calls = []

    def __call__(self, method, path, body=None):
        self.calls.append((method, path))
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
            posted = 1.0
            for _, side in key:
                posted *= 1.0 / 0.93
            mult = self.quote_mult if self.quote_mult is not None else 0.9 * posted
            price = round(1.0 / mult, 4)
            contracts = round(self.stake / price, 2)
            return 200, {"quotes": [{"id": "q-" + rid, "rfq_id": rid, "status": "open",
                                     "no_bid_dollars": str(round(1 - price, 4)),
                                     "yes_bid_dollars": "0.01", "no_contracts_fp": str(contracts),
                                     "market_ticker": mt}]}
        if method == "DELETE" and "/communications/rfqs/" in p:
            self.deleted.append(p.rsplit("/", 1)[1])
            return 204, {}
        if method == "PUT" and p.endswith("/accept"):
            parts = p.split("/")
            rid, qid = parts[-4], parts[-2]
            mt = self.rfqs[rid]
            self.accepted.append((rid, qid, mt))
            k = len(self.accepted)
            price = 0.05
            contracts = self.contracts if self.contracts is not None else round(self.stake / price, 2)
            fill = {"fill_id": "fill-%d" % k, "order_id": "order-%d" % k, "count_fp": str(contracts),
                    "yes_price_dollars": str(price), "fee_cost": "0.0", "ticker": mt, "market_ticker": mt}
            if self.fill_mode == "after_accept":
                if self.delay_polls:
                    self.pending[mt] = [self.delay_polls, fill]
                else:
                    self.fills.setdefault(mt, []).append(fill)
            return 204, {}
        if method == "GET" and "/portfolio/balance" in p:
            return 200, {"balance_dollars": "100.00"}
        if method == "GET" and "/portfolio/fills" in p:
            mt = path.split("ticker=")[1].split("&")[0]
            if self.fill_mode == "always":
                return 200, {"fills": [{"fill_id": "f1", "count_fp": "50", "yes_price_dollars": "0.05",
                                        "fee_cost": "0", "order_id": "o1", "ticker": mt}]}
            pend = self.pending.get(mt)
            if pend:
                pend[0] -= 1
                if pend[0] <= 0:
                    self.fills.setdefault(mt, []).append(pend[1])
                    del self.pending[mt]
            return 200, {"fills": list(reversed(self.fills.get(mt, [])))}
        if method == "GET" and "/portfolio/orders" in p:
            mt = path.split("ticker=")[1].split("&")[0]
            return 200, {"orders": [{"order_id": f.get("order_id")} for f in self.fills.get(mt, [])]}
        raise AssertionError("unexpected %s %s" % (method, path))


def make_pool(n=120, games=40, ask=0.93):
    markets, pool = {}, []
    for i in range(n):
        t = "KXNBAPTSPROT-26DEC30G%d-P%d-5" % (i % games, i)
        markets[t] = fpt.mk(t, ya=ask, yb=ask - 0.02)
        pool.append(fpt.leg(t, model_p=0.95))
    return markets, pool


def rung_file(tmp_path, name, legs):
    p = tmp_path / name
    p.write_text(json.dumps(legs))
    return p


def live_args(tmp_path, rungs, extra=()):
    spec = []
    for mult, path in rungs:
        spec.append("%s=%s" % (mult, path))
    return fp.build_parser().parse_args([
        "--rungs", *spec, "--live", "--confirm-live", "PLACE", "--stake", "2.5",
        "--leg-policy", "legacy", "--shared-leg-cap", "0", "--min-fill-ratio", "0",
        "--quote-wait-s", "0", "--budget-s", "600", "--no-inversion-guard",
        "--receipt-dir", str(tmp_path / "rcpt"),
        "--combos-path", str(tmp_path / "combos.jsonl"), "--real-bets-dir", str(tmp_path / "rb"),
        "--slate-date", "2026-12-30", "--label", "T"] + list(extra))


def audit(monkeypatch, verdict):
    monkeypatch.setattr(fp, "run_prebet_audit", lambda ticket, live, receipt_dir: {
        "verdict": verdict, "standing_rules": "PASS", "receipt_ok": True, "block_checks": []})


def two_distinct_rungs(tmp_path, pool):
    a = rung_file(tmp_path, "a.json", pool[:55])
    b = rung_file(tmp_path, "b.json", pool[60:120])
    return [("50", a), ("100", b)]


# ------------------------------------------------------------------ defect 1: audit

@pytest.mark.parametrize("verdict", ["BLOCK", "UNVERIFIED"])
def test_live_refuses_audit_block_and_unverified_by_default(tmp_path, monkeypatch, verdict):
    audit(monkeypatch, verdict)
    markets, pool = make_pool()
    fake = Kalshi(markets)
    s = fp.run(live_args(tmp_path, two_distinct_rungs(tmp_path, pool)), req=fake)
    assert s["mode"] == "live"
    for r in s["rungs"]:
        assert r["decision"] == "refuse_audit_%s" % verdict.lower(), r["decision"]
        assert not r["placed"]
    assert fake.accepted == []
    assert not any(m != "GET" for m, _ in fake.calls)
    assert not (tmp_path / "combos.jsonl").exists()


def test_live_pass_audit_still_places(tmp_path, monkeypatch):
    audit(monkeypatch, "PASS")
    markets, pool = make_pool()
    fake = Kalshi(markets)
    s = fp.run(live_args(tmp_path, two_distinct_rungs(tmp_path, pool)), req=fake)
    assert [r["decision"] for r in s["rungs"]] == ["PLACED", "PLACED"]
    assert len(fake.accepted) == 2


def test_skipped_audit_is_unverified_in_live(tmp_path, monkeypatch):
    markets, pool = make_pool()
    fake = Kalshi(markets)
    s = fp.run(live_args(tmp_path, two_distinct_rungs(tmp_path, pool), ["--skip-audit"]), req=fake)
    assert all(r["decision"] == "refuse_audit_unverified" for r in s["rungs"])
    assert fake.accepted == []


def test_explicit_override_with_reason_allows_block_and_is_logged(tmp_path, monkeypatch, capsys):
    audit(monkeypatch, "BLOCK")
    markets, pool = make_pool()
    fake = Kalshi(markets)
    s = fp.run(live_args(tmp_path, two_distinct_rungs(tmp_path, pool),
                         ["--allow-audit-block", "team decision D30 test"]), req=fake)
    assert [r["decision"] for r in s["rungs"]] == ["PLACED", "PLACED"]
    for r in s["rungs"]:
        assert r["audit_override"]["reason"] == "team decision D30 test"
        assert r["audit_override"]["verdict"] == "BLOCK"
    err = capsys.readouterr().err
    assert "AUDIT OVERRIDE" in err and "team decision D30 test" in err
    rows = [json.loads(x) for x in (tmp_path / "combos.jsonl").read_text().splitlines()]
    assert rows and all(row.get("audit_override", {}).get("reason") == "team decision D30 test" for row in rows)


def test_override_requires_non_empty_reason(tmp_path, monkeypatch):
    audit(monkeypatch, "BLOCK")
    markets, pool = make_pool()
    fake = Kalshi(markets)
    with pytest.raises(fp.LiveGuardError):
        fp.run(live_args(tmp_path, two_distinct_rungs(tmp_path, pool), ["--allow-audit-block", "  "]), req=fake)
    assert fake.accepted == []


def test_enforce_audit_pass_flag_still_accepted(tmp_path):
    a = fp.build_parser().parse_args(["--enforce-audit-pass"])
    assert a.enforce_audit_pass is True
    assert a.allow_audit_block is None


def test_dry_run_does_not_refuse_on_audit(tmp_path, monkeypatch):
    audit(monkeypatch, "BLOCK")
    markets, pool = make_pool()
    fake = Kalshi(markets)
    args = live_args(tmp_path, two_distinct_rungs(tmp_path, pool))
    args.live = False
    s = fp.run(args, req=fake)
    assert s["mode"] == "dry_run"
    assert all(r["decision"] == "dry_run_ready" for r in s["rungs"])


# ------------------------------------------------------------------ defect 2: duplicates

def test_same_run_duplicate_leg_set_places_once(tmp_path, monkeypatch):
    audit(monkeypatch, "PASS")
    markets, pool = make_pool()
    same = pool[:55]
    a = rung_file(tmp_path, "a.json", same)
    b = rung_file(tmp_path, "b.json", list(reversed(same)))
    fake = Kalshi(markets)
    s = fp.run(live_args(tmp_path, [("50", a), ("100", b)]), req=fake)
    decisions = sorted(r["decision"].split(" ")[0] for r in s["rungs"])
    assert decisions == ["PLACED", "refuse_duplicate_combo"], [r["decision"] for r in s["rungs"]]
    assert len(fake.accepted) == 1


def test_ledger_same_day_same_market_ticker_refused(tmp_path, monkeypatch):
    audit(monkeypatch, "PASS")
    markets, pool = make_pool()
    legs = pool[:55]
    # learn the combo ticker the mock assigns to this leg set
    key = tuple(sorted((l["ticker"], l.get("side", "yes")) for l in legs))
    ledger = tmp_path / "combos.jsonl"
    ledger.write_text(json.dumps({
        "event": "combo_fill", "ticket": "D30_MAX_100X", "slate_date": "2026-12-30", "placed": True,
        "market_ticker": "KXMVE-C0", "ticker": "KXMVE-C0",
        "legs": [{"ticker": "OTHER-1", "side": "yes"}, {"ticker": "OTHER-2", "side": "no"}],
        "fills": [{"fill_id": "old-1", "order_id": "old-o1"}]}) + "\n")
    a = rung_file(tmp_path, "a.json", legs)
    fake = Kalshi(markets)
    s = fp.run(live_args(tmp_path, [("50", a)]), req=fake)
    r = s["rungs"][0]
    assert r["decision"].startswith("refuse_duplicate_combo"), r["decision"]
    assert r["duplicate_combo"]["ticket"] == "D30_MAX_100X"
    assert r["duplicate_combo"]["match"] == "market_ticker"
    assert fake.accepted == []
    assert key  # leg set built


def test_ledger_same_day_identical_leg_set_refused(tmp_path, monkeypatch):
    audit(monkeypatch, "PASS")
    markets, pool = make_pool()
    legs = pool[:55]
    ledger = tmp_path / "combos.jsonl"
    ledger.write_text(json.dumps({
        "event": "combo_fill", "ticket": "D30_MAX_250X", "slate_date": "2026-12-30", "placed": True,
        "market_ticker": "KXMVE-OTHER",
        "legs": [{"market_ticker": l["ticker"], "side": l.get("side", "yes")} for l in legs]}) + "\n")
    fake = Kalshi(markets)
    s = fp.run(live_args(tmp_path, [("50", rung_file(tmp_path, "a.json", legs))]), req=fake)
    r = s["rungs"][0]
    assert r["decision"].startswith("refuse_duplicate_combo"), r["decision"]
    assert r["duplicate_combo"]["match"] == "leg_set"
    assert fake.accepted == []


def test_ledger_other_day_or_settled_does_not_block(tmp_path, monkeypatch):
    audit(monkeypatch, "PASS")
    markets, pool = make_pool()
    legs = pool[:55]
    ledger = tmp_path / "combos.jsonl"
    rows = [
        {"event": "combo_fill", "ticket": "D29_X", "slate_date": "2026-12-29", "placed": True,
         "market_ticker": "KXMVE-C0", "legs": [{"ticker": l["ticker"], "side": "yes"} for l in legs]},
        {"event": "combo_fill", "ticket": "D30_SETTLED", "slate_date": "2026-12-30", "placed": True,
         "market_ticker": "KXMVE-C0", "legs": [{"ticker": l["ticker"], "side": "yes"} for l in legs]},
        {"event": "settlement", "ticket": "D30_SETTLED", "slate_date": "2026-12-30", "ticker": "KXMVE-C0"},
    ]
    ledger.write_text("".join(json.dumps(x) + "\n" for x in rows))
    fake = Kalshi(markets)
    s = fp.run(live_args(tmp_path, [("50", rung_file(tmp_path, "a.json", legs))]), req=fake)
    assert s["rungs"][0]["decision"] == "PLACED", s["rungs"][0]["decision"]


# ------------------------------------------------------------------ defect 3: stake / fills

def test_prior_ticket_fills_on_same_market_are_not_counted(tmp_path, monkeypatch):
    """Replays D30_MAX_500X/1000X: the fills endpoint lists earlier tickets' fills on the
    same combo market. Only the fill created by this accept may count."""
    audit(monkeypatch, "PASS")
    markets, pool = make_pool()
    legs = pool[:55]
    fake = Kalshi(markets, delay_polls=2)
    key = tuple(sorted((l["ticker"], l.get("side", "yes")) for l in legs))
    fake.collections[key] = "KXMVE-SAME"
    fake.fills["KXMVE-SAME"] = [
        {"fill_id": "old-100x", "order_id": "o-100x", "count_fp": "32.59", "yes_price_dollars": "0.072",
         "fee_cost": "0.15252", "ticker": "KXMVE-SAME"},
        {"fill_id": "old-500x", "order_id": "o-500x", "count_fp": "32.59", "yes_price_dollars": "0.072",
         "fee_cost": "0.15252", "ticker": "KXMVE-SAME"},
    ]
    # earlier tickets are on another slate day so the duplicate guard does not mask this check
    ledger = tmp_path / "combos.jsonl"
    ledger.write_text(json.dumps({"event": "combo_fill", "ticket": "OLD", "slate_date": "2026-12-29",
                                  "placed": True, "market_ticker": "KXMVE-SAME",
                                  "fills": [{"fill_id": "old-100x"}, {"fill_id": "old-500x"}]}) + "\n")
    s = fp.run(live_args(tmp_path, [("50", rung_file(tmp_path, "a.json", legs))]), req=fake)
    r = s["rungs"][0]
    assert r["decision"] == "PLACED", r["decision"]
    assert [f["fill_id"] for f in r["fills"]] == ["fill-1"]
    assert r["filled_cost"] == pytest.approx(2.5, abs=0.01)
    assert r["stake_guard"]["overrun"] is False
    rows = [json.loads(x) for x in ledger.read_text().splitlines()]
    assert rows[-1]["stake"] == pytest.approx(2.5, abs=0.01)


def test_accept_with_only_stale_fills_is_not_marked_placed(tmp_path, monkeypatch):
    audit(monkeypatch, "PASS")
    markets, pool = make_pool()
    legs = pool[:55]
    fake = Kalshi(markets, delay_polls=99)  # new fill never shows up within the poll window
    key = tuple(sorted((l["ticker"], l.get("side", "yes")) for l in legs))
    fake.collections[key] = "KXMVE-SAME"
    fake.fills["KXMVE-SAME"] = [{"fill_id": "old-100x", "order_id": "o-100x", "count_fp": "32.59",
                                 "yes_price_dollars": "0.072", "fee_cost": "0.15", "ticker": "KXMVE-SAME"}]
    s = fp.run(live_args(tmp_path, [("50", rung_file(tmp_path, "a.json", legs))]), req=fake)
    r = s["rungs"][0]
    assert r["placed"] is False
    assert r["decision"].startswith("accepted_not_filled")
    assert not (tmp_path / "combos.jsonl").exists()


def test_second_accept_for_same_rung_is_blocked(tmp_path):
    markets, pool = make_pool()
    fake = Kalshi(markets)
    transport = fp.Transport(fake, allow_writes=True)
    legs = [fp.refresh_leg(l, markets[l["ticker"]]) for l in pool[:4]]
    res = {"label": "T_50X", "target_multiple": 50.0, "stake": 2.5, "legs": legs, "placed": False}
    fp.quote_rung_live(transport, res, stake=2.5, quote_wait_s=0, requote=False)
    fp.accept_quoted_rung(transport, res, min_fill_ratio=0)
    assert res["placed"] is True
    n = len(fake.accepted)
    fp.accept_quoted_rung(transport, res, min_fill_ratio=0)
    assert len(fake.accepted) == n
    assert res["duplicate_accept_blocked"] is True
    fp.quote_rung_live(transport, res, stake=2.5, quote_wait_s=0, requote=False)
    assert res.get("requote_skipped_already_accepted") is True


def test_stake_overrun_flagged(tmp_path, monkeypatch):
    audit(monkeypatch, "PASS")
    markets, pool = make_pool()
    fake = Kalshi(markets, contracts=100.0)  # 100 * 0.05 = $5.00 vs requested $2.50
    s = fp.run(live_args(tmp_path, [("50", rung_file(tmp_path, "a.json", pool[:55]))]), req=fake)
    r = s["rungs"][0]
    assert r["placed"] is True
    assert r["stake_guard"]["overrun"] is True
    assert r["filled_cost"] == pytest.approx(5.0)


# ------------------------------------------------------------------ defect 4: rung multiple

def test_live_fills_posted_far_below_rung_target_and_labels_actual(tmp_path, monkeypatch):
    audit(monkeypatch, "PASS")
    markets, pool = make_pool()
    # 6 legs at 0.93 -> posted ~1.55x, like D30_AM_500X (1.44x) / D30_AM_1000X (1.60x)
    fake = Kalshi(markets)
    s = fp.run(live_args(tmp_path, [("500", rung_file(tmp_path, "a.json", pool[:6])),
                                    ("1000", rung_file(tmp_path, "b.json", pool[10:16]))]), req=fake)
    rows = [json.loads(x) for x in (tmp_path / "combos.jsonl").read_text().splitlines()]
    for r in s["rungs"]:
        assert r["decision"] == "PLACED", r["decision"]
        assert r["rung_multiple_check"]["far_below_target"] is True
        assert r["target_mult"] == r["target_multiple"]
        assert r["under_target"] is True
        assert "%.2fx posted" % fp.posted_multiplier(r["legs"]) in r["actual_multiple_label"]
        logged = [x for x in rows if x.get("ticket_id") == r["label"]]
        assert logged and logged[-1]["actual_multiple_label"] == r["actual_multiple_label"]
    assert len(fake.accepted) == 2


@pytest.mark.parametrize("verdict", ["BLOCK", "UNVERIFIED"])
def test_under_target_still_refuses_audit(tmp_path, monkeypatch, verdict):
    audit(monkeypatch, verdict)
    markets, pool = make_pool()
    fake = Kalshi(markets)
    s = fp.run(live_args(tmp_path, [("1000", rung_file(tmp_path, "a.json", pool[:6]))]), req=fake)
    assert s["rungs"][0]["decision"] == "refuse_audit_" + verdict.lower()
    assert fake.accepted == []


def test_under_target_still_refuses_duplicate_combo(tmp_path, monkeypatch):
    audit(monkeypatch, "PASS")
    markets, pool = make_pool()
    fake = Kalshi(markets)
    s = fp.run(live_args(tmp_path, [("500", rung_file(tmp_path, "a.json", pool[:6])),
                                    ("1000", rung_file(tmp_path, "b.json", pool[:6]))]), req=fake)
    assert len(fake.accepted) == 1, [r["decision"] for r in s["rungs"]]
    assert sum(str(r["decision"]).startswith("refuse_duplicate_combo") for r in s["rungs"]) == 1


def test_posted_near_target_places_and_logs_target_and_posted(tmp_path, monkeypatch):
    audit(monkeypatch, "PASS")
    markets, pool = make_pool()
    fake = Kalshi(markets)
    s = fp.run(live_args(tmp_path, [("50", rung_file(tmp_path, "a.json", pool[:60]))]), req=fake)
    r = s["rungs"][0]
    assert r["decision"] == "PLACED", r["decision"]
    row = json.loads((tmp_path / "combos.jsonl").read_text().splitlines()[-1])
    assert row["target_mult"] == 50.0
    assert row["posted_mult"] == pytest.approx(round(fp.posted_multiplier(r["legs"]), 2))
    assert row["rung_multiple_check"]["far_below_target"] is False


def test_rung_multiple_check_thresholds():
    assert fp.rung_multiple_check(500, 1.44)["far_below_target"] is True
    assert fp.rung_multiple_check(1000, 1.60)["far_below_target"] is True
    assert fp.rung_multiple_check(50, 30.0)["far_below_target"] is False
    assert fp.rung_multiple_check(50, 24.9)["far_below_target"] is True
    assert fp.rung_multiple_check(10, 1.0)["far_below_target"] is False
