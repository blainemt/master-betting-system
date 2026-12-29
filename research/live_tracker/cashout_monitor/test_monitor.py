"""Unit tests for the CoS-093C cash-out monitor. Everything runs in tmp_path; no network, no data/ writes."""
from __future__ import annotations

import datetime as dt
import fcntl
import json
import os
import sys
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import interfaces  # noqa: E402
import monitor  # noqa: E402
from interfaces import (CashoutExecution, CashoutQuote, ConservativeStubTriggerRule,  # noqa: E402
                         DryRunSellAdapter, LoadedPlugin, TriggerDecision)

PT = monitor.PT
NOW = dt.datetime(2026, 12, 26, 19, 0, 0, tzinfo=PT)
TICKER = "KXMVECROSSCATEGORY-S2026TEST-ABCDEFGH"


def iso(t):
    return t.isoformat()


def live_row(**kw):
    row = {
        "name": "D26_TEST \u00b7 01abcdef", "platform": "Kalshi", "stake": 5.0, "payout": 250.0,
        "n_legs": 20, "won": 12, "lost": 0, "open": 8, "unknown": 0, "partial": False,
        "hit_pct": 30.0, "status": "live", "bucket": "alive", "closed": False,
        "order_id": "01abcdef-0000", "ticker": TICKER, "contracts": 250.0, "sold_contracts": 0,
        "combo_status": "active", "unknown_legs": [],
    }
    row.update(kw)
    return row


def snapshot(rows, age_s=60, date="2026-12-26"):
    return {"generated_at": iso(NOW - dt.timedelta(seconds=age_s)), "date": date, "rows": rows}


def write_snapshot(path, snap):
    with open(path, "w") as fh:
        json.dump(snap, fh)
    return str(path)


def good_quote(ticker=TICKER, contracts=250.0, **kw):
    q = dict(ticker=ticker, contracts=contracts, bid_price=0.40, gross_proceeds_usd=100.0, fee_usd=4.2,
             net_proceeds_usd=95.8, quoted_at=iso(NOW - dt.timedelta(seconds=5)), ask_price=0.42,
             depth_contracts=500.0, source="mock")
    q.update(kw)
    return CashoutQuote(**q)


class MockSell:
    """Stand-in for the CoS-093A adapter (non-stub)."""
    is_stub = False

    def __init__(self, quote=None, execution=None, raise_on_execute=False):
        self.quote = quote if quote is not None else good_quote()
        self.execution = execution
        self.raise_on_execute = raise_on_execute
        self.quote_calls = []
        self.execute_calls = []

    def get_cashout_quote(self, ticker, contracts):
        self.quote_calls.append((ticker, contracts))
        return self.quote

    def execute_cashout(self, ticker, contracts, min_proceeds_usd, client_order_id):
        self.execute_calls.append((ticker, contracts, min_proceeds_usd, client_order_id))
        if self.raise_on_execute:
            raise TimeoutError("simulated")
        if self.execution is not None:
            return self.execution
        return CashoutExecution(ticker, client_order_id, "filled", contracts, contracts, 0.40, 100.0, 4.2,
                                95.8, order_id="close-1", executed_at=iso(NOW), dry_run=False)


class MockRule:
    """Stand-in for the CoS-093B trigger (non-stub)."""
    is_stub = False

    def __init__(self, cash_out=True):
        self.cash_out = cash_out
        self.calls = []

    def evaluate(self, ticket, quote, bankroll_usd):
        self.calls.append((ticket, quote, bankroll_usd))
        return TriggerDecision(self.cash_out, "mock", rule_name="MockRule")


def plugin(obj, stub=None):
    return LoadedPlugin(obj, "mock", bool(getattr(obj, "is_stub", False)) if stub is None else stub)


def make_monitor(tmp_path, snap, sell=None, rule=None, mode="dry_run", **kw):
    sp = write_snapshot(tmp_path / "latest.json", snap)
    return monitor.Monitor(workdir=str(tmp_path / "work"), snapshot_path=sp,
                           sell=plugin(sell or MockSell()), rule=plugin(rule or MockRule()),
                           mode=mode, clock=lambda: NOW, log=lambda *a: None,
                           receipts_dir=str(tmp_path / "receipts"), ledger_path=str(tmp_path / "ledger.jsonl"),
                           **kw)


def events(mon):
    if not os.path.exists(mon.events_path):
        return []
    with open(mon.events_path) as fh:
        return [json.loads(l) for l in fh if l.strip()]


# ------------------------------------------------------------------------------------------
# Parsing
# ------------------------------------------------------------------------------------------

def test_hit_pct_is_percentage():
    t = monitor.ticket_from_row(live_row(hit_pct=32.0893), None)
    assert t.hit_prob == pytest.approx(0.320893)
    assert monitor.ticket_skip_reason(t) is None


def test_contracts_held_subtracts_sold():
    t = monitor.ticket_from_row(live_row(sold_contracts=10.0), None)
    assert t.contracts == 240.0


# ------------------------------------------------------------------------------------------
# Fail-closed data guards
# ------------------------------------------------------------------------------------------

def test_stale_snapshot_skips_cycle(tmp_path):
    sell = MockSell()
    mon = make_monitor(tmp_path, snapshot([live_row()], age_s=3600), sell=sell)
    s = mon.run_once()
    assert s["snapshot_problem"] and "stale" in s["snapshot_problem"]
    assert sell.quote_calls == []


def test_previous_day_snapshot_skips_cycle(tmp_path):
    mon = make_monitor(tmp_path, snapshot([live_row()], date="2026-12-25"))
    assert "not today" in mon.run_once()["snapshot_problem"]


def test_unreadable_snapshot_skips_cycle(tmp_path):
    mon = make_monitor(tmp_path, snapshot([]))
    with open(mon.snapshot_path, "w") as fh:
        fh.write("{not json")
    assert "unreadable" in mon.run_once()["snapshot_problem"]


@pytest.mark.parametrize("kw,frag", [
    ({"status": "lost"}, "status lost"),
    ({"status": "sold"}, "status sold"),
    ({"bucket": "busted"}, "bucket busted"),
    ({"closed": True}, "closed"),
    ({"combo_status": "finalized"}, "combo_status"),
    ({"lost": 1}, "leg already lost"),
    ({"sold_contracts": 250.0, "status": "live"}, "already sold"),
    ({"unknown": 2}, "unpriced"),
    ({"unknown_legs": ["x"]}, "unpriced"),
    ({"partial": True}, "unpriced"),
    ({"hit_pct": 0.0}, "hit_prob"),
    ({"hit_pct": 100.0}, "hit_prob"),
    ({"hit_pct": None}, "hit_prob"),
    ({"contracts": 0}, "no contracts"),
])
def test_ticket_guards_skip(tmp_path, kw, frag):
    sell, rule = MockSell(), MockRule()
    mon = make_monitor(tmp_path, snapshot([live_row(**kw)]), sell=sell, rule=rule)
    s = mon.run_once()
    reasons = list(s["skipped"].values())
    assert reasons and frag in reasons[0], reasons
    assert sell.execute_calls == [] and rule.calls == []


@pytest.mark.parametrize("qkw,frag", [
    ({"net_proceeds_usd": 0.0}, "net proceeds"),
    ({"net_proceeds_usd": 250.0}, "net proceeds"),
    ({"net_proceeds_usd": None}, "net proceeds"),
    ({"net_proceeds_usd": float("nan")}, "net proceeds"),
    ({"fee_usd": None}, "fee"),
    ({"fee_usd": -1.0}, "fee"),
    ({"bid_price": 1.2}, "bid"),
    ({"contracts": 100.0}, "contracts"),
    ({"ask_price": 0.60}, "spread"),
    ({"ask_price": 0.30}, "ask below bid"),
    ({"depth_contracts": 10.0}, "depth"),
    ({"quoted_at": iso(NOW - dt.timedelta(seconds=600))}, "stale"),
    ({"ticker": "OTHER"}, "mismatch"),
])
def test_quote_guards_skip(tmp_path, qkw, frag):
    sell, rule = MockSell(quote=good_quote(**qkw)), MockRule()
    mon = make_monitor(tmp_path, snapshot([live_row()]), sell=sell, rule=rule)
    s = mon.run_once()
    reasons = list(s["skipped"].values())
    assert reasons and frag in reasons[0], reasons
    assert rule.calls == [] and sell.execute_calls == []


def test_missing_quote_skips(tmp_path):
    class NoQuote(MockSell):
        def get_cashout_quote(self, ticker, contracts):
            return None
    mon = make_monitor(tmp_path, snapshot([live_row()]), sell=NoQuote())
    assert "no cash-out quote" in list(mon.run_once()["skipped"].values())[0]


def test_quote_exception_skips(tmp_path):
    class Boom(MockSell):
        def get_cashout_quote(self, ticker, contracts):
            raise ConnectionError("x")
    mon = make_monitor(tmp_path, snapshot([live_row()]), sell=Boom())
    assert "quote error" in list(mon.run_once()["skipped"].values())[0]


def test_trigger_exception_holds(tmp_path):
    class Boom(MockRule):
        def evaluate(self, *a):
            raise ValueError("x")
    sell = MockSell()
    mon = make_monitor(tmp_path, snapshot([live_row()]), sell=sell, rule=Boom())
    assert "trigger error" in list(mon.run_once()["skipped"].values())[0]
    assert sell.execute_calls == []


def test_stub_rule_never_triggers(tmp_path):
    sell = MockSell()
    mon = make_monitor(tmp_path, snapshot([live_row()]), sell=sell, rule=ConservativeStubTriggerRule())
    s = mon.run_once()
    assert s["eligible"] == 1 and s["triggered"] == 0 and sell.execute_calls == []


def test_single_instance_lock(tmp_path):
    lock_path = str(tmp_path / "monitor.lock")
    with monitor.SingleInstanceLock(lock_path):
        with pytest.raises(RuntimeError):
            with monitor.SingleInstanceLock(lock_path):
                pass
    with monitor.SingleInstanceLock(lock_path):
        pass  # released


# ------------------------------------------------------------------------------------------
# Dry-run isolation + idempotency
# ------------------------------------------------------------------------------------------

def test_dry_run_never_calls_real_execute_and_writes_only_workdir(tmp_path):
    sell = MockSell()
    mon = make_monitor(tmp_path, snapshot([live_row()]), sell=sell)
    os.makedirs(mon.workdir, exist_ok=True)
    s = mon.run_once()
    assert s["triggered"] == 1 and s["cashed_out"] == 1
    assert sell.execute_calls == []                      # real adapter never asked to sell
    assert not os.path.exists(tmp_path / "receipts")
    assert not os.path.exists(tmp_path / "ledger.jsonl")
    ev = events(mon)
    dr = [e for e in ev if e["event"] == "dry_run_cashout"]
    assert len(dr) == 1 and dr[0]["receipt"]["dry_run"] is True
    assert dr[0]["ledger_row"]["result"] == "sold"
    for f in os.listdir(mon.workdir):
        assert f in {"dry_run_events.jsonl", "state.json", "pending_notifications.jsonl"}


def test_dry_run_stub_adapter_simulates(tmp_path):
    quotes = tmp_path / "quotes.json"
    quotes.write_text(json.dumps({TICKER: {"bid_price": 0.40, "fee_usd": 4.2, "ask_price": 0.42,
                                           "depth_contracts": 300}}))
    stub = DryRunSellAdapter(str(quotes))
    mon = make_monitor(tmp_path, snapshot([live_row()]), sell=stub)
    s = mon.run_once()
    assert s["cashed_out"] == 1
    dr = [e for e in events(mon) if e["event"] == "dry_run_cashout"][0]
    assert dr["receipt"]["net_proceeds_usd"] == pytest.approx(0.40 * 250 - 4.2)


def test_double_sell_idempotency(tmp_path):
    mon = make_monitor(tmp_path, snapshot([live_row()]))
    os.makedirs(mon.workdir, exist_ok=True)
    assert mon.run_once()["cashed_out"] == 1
    s2 = mon.run_once()
    assert s2["cashed_out"] == 0
    assert "idempotency" in list(s2["skipped"].values())[0]
    assert len([e for e in events(mon) if e["event"] == "dry_run_cashout"]) == 1
    pend = mon.notifier.pending()
    assert len(pend) == 1


def test_pending_state_blocks(tmp_path):
    mon = make_monitor(tmp_path, snapshot([live_row()]))
    os.makedirs(mon.workdir, exist_ok=True)
    st = monitor.State(mon.state_path)
    st.mark(TICKER, "pending")
    s = mon.run_once()
    assert "already pending" in list(s["skipped"].values())[0]


def test_client_order_id_deterministic():
    a = monitor.client_order_id_for(monitor.ticket_from_row(live_row(), None))
    b = monitor.client_order_id_for(monitor.ticket_from_row(live_row(), None))
    assert a == b and a.startswith("cos093c-")


# ------------------------------------------------------------------------------------------
# Live-mode guard
# ------------------------------------------------------------------------------------------

def test_live_guard_refuses_without_kill_switch(tmp_path, monkeypatch):
    monkeypatch.setenv("DRY_RUN", "false")
    reasons = monitor.live_guard(True, plugin(MockSell()), plugin(MockRule()),
                                 kill_switch=str(tmp_path / "LIVE_ENABLED"))
    assert any("kill-switch" in r for r in reasons)


def test_live_guard_refuses_stubs_and_dry_run_env(tmp_path, monkeypatch):
    ks = tmp_path / "LIVE_ENABLED"
    ks.write_text("enabled by owner\n")
    monkeypatch.delenv("DRY_RUN", raising=False)
    reasons = monitor.live_guard(True, plugin(DryRunSellAdapter()), plugin(ConservativeStubTriggerRule()),
                                 kill_switch=str(ks))
    assert any("CoS-093A" in r for r in reasons)
    assert any("CoS-093B" in r for r in reasons)
    assert any("DRY_RUN" in r for r in reasons)
    monkeypatch.setenv("DRY_RUN", "false")
    assert monitor.live_guard(True, plugin(MockSell()), plugin(MockRule()), kill_switch=str(ks)) == []
    assert monitor.live_guard(False, plugin(MockSell()), plugin(MockRule()), kill_switch=str(ks))


def test_cli_live_refused_by_default(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("DRY_RUN", raising=False)
    monkeypatch.delenv("CASHOUT_SELL_ADAPTER", raising=False)
    monkeypatch.delenv("CASHOUT_TRIGGER_RULE", raising=False)
    rc = monitor.main(["--live", "--once", "--workdir", str(tmp_path)])
    assert rc == 2
    assert "REFUSED --live" in capsys.readouterr().err
    assert not os.path.exists(tmp_path / "live_events.jsonl")


def test_cli_default_is_dry_run(tmp_path):
    snap = write_snapshot(tmp_path / "latest.json", snapshot([live_row(status="lost")]))
    rc = monitor.main(["--once", "--snapshot", snap, "--workdir", str(tmp_path / "w")])
    assert rc == 0
    with open(tmp_path / "w" / "dry_run_events.jsonl") as fh:
        assert '"mode": "dry_run"' in fh.read()


# ------------------------------------------------------------------------------------------
# Live path (mocked adapter, tmp receipts/ledger only)
# ------------------------------------------------------------------------------------------

def test_live_end_to_end_mock_plugins_write_receipt_ledger_alert(tmp_path):
    sell = MockSell()
    mon = make_monitor(tmp_path, snapshot([live_row()]), sell=sell, mode="live")
    os.makedirs(mon.workdir, exist_ok=True)
    s = mon.run_once()
    assert s["cashed_out"] == 1
    assert len(sell.execute_calls) == 1
    ticker, contracts, min_proceeds, coid = sell.execute_calls[0]
    assert ticker == TICKER and contracts == 250.0 and min_proceeds == pytest.approx(95.8)
    receipts = os.listdir(tmp_path / "receipts")
    assert len(receipts) == 1 and receipts[0].startswith("D26_TEST_cashout_")
    rec = json.load(open(tmp_path / "receipts" / receipts[0]))
    assert rec["net_proceeds_usd"] == 95.8 and rec["pnl"] == pytest.approx(90.8)
    rows = [json.loads(l) for l in open(tmp_path / "ledger.jsonl")]
    assert rows[0]["event"] == "close" and rows[0]["result"] == "sold" and rows[0]["revenue"] == 95.8
    pend = mon.notifier.pending()
    assert len(pend) == 1 and pend[0]["to_agent_id"] == monitor.MAIN_GROK_BOT_ID
    assert "locked in $95.80" in pend[0]["text"]
    # second cycle must not sell again
    assert mon.run_once()["cashed_out"] == 0 and len(sell.execute_calls) == 1


def test_live_execute_exception_blocks_ticket(tmp_path):
    sell = MockSell(raise_on_execute=True)
    mon = make_monitor(tmp_path, snapshot([live_row()]), sell=sell, mode="live")
    os.makedirs(mon.workdir, exist_ok=True)
    mon.run_once()
    s2 = mon.run_once()
    assert len(sell.execute_calls) == 1
    assert "unknown" in list(s2["skipped"].values())[0]
    assert not os.path.exists(tmp_path / "ledger.jsonl")


def test_live_rejected_allows_retry(tmp_path):
    rej = CashoutExecution(TICKER, "c", "rejected", 250.0, 0.0, None, None, None, None, dry_run=False,
                           error="no fill")
    sell = MockSell(execution=rej)
    mon = make_monitor(tmp_path, snapshot([live_row()]), sell=sell, mode="live")
    os.makedirs(mon.workdir, exist_ok=True)
    mon.run_once()
    mon.run_once()
    assert len(sell.execute_calls) == 2
    assert not os.path.exists(tmp_path / "ledger.jsonl")


def test_live_partial_fill_blocks_and_records(tmp_path):
    part = CashoutExecution(TICKER, "c", "partial", 250.0, 100.0, 0.40, 40.0, 1.7, 38.3, order_id="p1",
                            dry_run=False)
    sell = MockSell(execution=part)
    mon = make_monitor(tmp_path, snapshot([live_row()]), sell=sell, mode="live")
    os.makedirs(mon.workdir, exist_ok=True)
    mon.run_once()
    s2 = mon.run_once()
    assert len(sell.execute_calls) == 1
    assert "partial" in list(s2["skipped"].values())[0]
    assert monitor.State(mon.state_path).status(TICKER) == "partial"


# ------------------------------------------------------------------------------------------
# Atomic writes + notifications
# ------------------------------------------------------------------------------------------

def test_atomic_write_json_leaves_no_tmp(tmp_path):
    p = tmp_path / "r.json"
    monitor.atomic_write_json(str(p), {"a": 1})
    monitor.atomic_write_json(str(p), {"a": 2})
    assert json.load(open(p)) == {"a": 2}
    assert [f for f in os.listdir(tmp_path) if f.endswith(".tmp")] == []


def test_locked_append_jsonl(tmp_path):
    p = str(tmp_path / "l.jsonl")
    monitor.locked_append_jsonl(p, {"n": 1})
    monitor.locked_append_jsonl(p, {"n": 2})
    assert [json.loads(l)["n"] for l in open(p)] == [1, 2]


def test_notification_queue_retry_and_ack(tmp_path, monkeypatch):
    q, a = str(tmp_path / "pending.jsonl"), str(tmp_path / "acked.json")
    calls = []

    def failing_post(url, payload, auth):
        calls.append(payload["id"])
        raise OSError("down")

    n = monitor.Notifier(q, a, allow_webhook=True, log=lambda *x: None, post=failing_post)
    payload = {"id": "abc", "text": "x"}
    n.enqueue(payload)
    n.enqueue(payload)  # dedupe
    monkeypatch.setenv(monitor.WEBHOOK_URL_ENV, "https://example.invalid/hook")
    r = n.deliver_pending()
    assert r["pending"] == 1 and r["delivered"] == 0 and len(n.pending()) == 1

    ok = monitor.Notifier(q, a, allow_webhook=True, log=lambda *x: None, post=lambda u, p, h: True)
    r = ok.deliver_pending()
    assert r["delivered"] == 1 and ok.pending() == []

    n2 = monitor.Notifier(q, a, allow_webhook=False)
    n2.enqueue({"id": "def"})
    assert [p["id"] for p in n2.pending()] == ["def"]
    n2.ack("def")
    assert n2.pending() == []


def test_dry_run_never_posts_webhook(tmp_path, monkeypatch):
    monkeypatch.setenv(monitor.WEBHOOK_URL_ENV, "https://example.invalid/hook")
    mon = make_monitor(tmp_path, snapshot([live_row()]), allow_webhook=True)
    os.makedirs(mon.workdir, exist_ok=True)
    posted = []
    mon.notifier.post = lambda *a: posted.append(a) or True
    mon.run_once()
    assert posted == [] and len(mon.notifier.pending()) == 1


# ------------------------------------------------------------------------------------------
# Plugin loading
# ------------------------------------------------------------------------------------------

def test_loader_defaults_to_stubs(monkeypatch, tmp_path):
    monkeypatch.delenv("CASHOUT_SELL_ADAPTER", raising=False)
    monkeypatch.delenv("CASHOUT_TRIGGER_RULE", raising=False)
    monkeypatch.setattr(interfaces, "DEFAULT_SELL_ADAPTER_PATH", str(tmp_path / "none_a.py"))
    monkeypatch.setattr(interfaces, "DEFAULT_TRIGGER_RULE_PATH", str(tmp_path / "none_b.py"))
    assert interfaces.load_sell_adapter().is_stub
    assert interfaces.load_trigger_rule().is_stub


def test_loader_loads_plugin_file(tmp_path):
    a = tmp_path / "cos093a_sell_adapter.py"
    a.write_text(
        "import sys\n"
        f"sys.path.insert(0, {HERE!r})\n"
        "from interfaces import CashoutQuote, CashoutExecution\n"
        "class A:\n"
        "    def get_cashout_quote(self, ticker, contracts): return None\n"
        "    def execute_cashout(self, ticker, contracts, min_proceeds_usd, client_order_id): return None\n"
        "def build_sell_adapter(): return A()\n")
    b = tmp_path / "rule.py"
    b.write_text(
        "class R:\n"
        "    is_stub = True\n"
        "    def evaluate(self, t, q, b): return None\n"
        "def build_trigger_rule(): return R()\n")
    la = interfaces.load_sell_adapter(str(a))
    lb = interfaces.load_trigger_rule(str(b) + ":build_trigger_rule")
    assert la.is_stub is False and lb.is_stub is True


def test_loader_rejects_bad_plugin(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text("def build_sell_adapter(): return object()\n")
    with pytest.raises(TypeError):
        interfaces.load_sell_adapter(str(bad))


# ------------------------------------------------------------------------------------------
# CoS-093A bridge
# ------------------------------------------------------------------------------------------

class FakeProbeHelper:
    """Mock of scripts/cashout_combo.py probe + sell. Never touches Kalshi."""

    def __init__(self, probe=None, sell_decision="executed"):
        self.probe = probe
        self.probe_calls = []
        self.sell_calls = []
        self.sell_decision = sell_decision

    def probe_cashout_quote(self, ticker, contracts, *, allow_rfq_probe=False, client=None):
        self.probe_calls.append((ticker, contracts, allow_rfq_probe))
        if isinstance(self.probe, Exception):
            raise self.probe
        return dict(self.probe) if self.probe is not None else None

    def cashout_combo(self, ticker, **kw):
        self.sell_calls.append((ticker, kw))
        helper = self

        class Res:
            decision = helper.sell_decision
            filled_contracts = kw.get("contracts") or 0.0
            yes_bid = 0.376
            gross_proceeds = 392.87488
            fee_dollars = 17.16078
            net_proceeds = 375.7141
            order_id = "close-mock"
            reasons = []

            def to_dict(self):
                return {"decision": self.decision}
        return Res()


def probe_dict(source="market_book", contracts=1044.88, bid=0.376, **kw):
    mod = _rule_mod()
    gross, fee, net = mod.net_cashout_proceeds(contracts, bid)
    d = dict(available=True, ticker=TICKER, contracts=contracts, bid_price=bid,
             ask_price=0.39 if source == "market_book" else None,
             gross_proceeds_usd=gross, fee_usd=fee, net_proceeds_usd=net,
             quoted_at=iso(NOW - dt.timedelta(seconds=5)),
             spread=0.014 if source == "market_book" else None,
             depth_contracts=None, source=source, rfq_available=(source == "rfq_probe"),
             n_quotes=2 if source == "rfq_probe" else 0, rfq_id=None, rfq_canceled=None,
             quote_id=None, reason=None, writes=[] if source == "market_book" else ["POST rfq 201", "DELETE rfq 204"])
    d.update(kw)
    return d


def make_bridge(tmp_path, helper, **kw):
    import cos093a_bridge
    return cos093a_bridge.CoS093ABridge(
        helper=helper, state_path=str(tmp_path / "s.json"), log_path=str(tmp_path / "l.jsonl"),
        probe_log_path=str(tmp_path / "quote_probe_log.jsonl"), **kw)


def probe_log(tmp_path):
    p = tmp_path / "quote_probe_log.jsonl"
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def test_bridge_without_quote_provider_is_stub_and_quotes_none(tmp_path):
    import cos093a_bridge
    b = cos093a_bridge.build_sell_adapter()
    assert b.is_stub is True
    h = FakeProbeHelper(probe={"available": False, "reason": "no_market_bid"})
    b = make_bridge(tmp_path, h)
    assert b.get_cashout_quote(TICKER, 250.0) is None
    loaded = interfaces.load_sell_adapter(os.path.join(HERE, "cos093a_bridge.py"))
    assert loaded.is_stub is True


def test_bridge_execute_maps_helper_result_and_stays_dry(tmp_path):
    import cos093a_bridge

    class FakeRes:
        decision = "executed"
        filled_contracts = 250.0
        yes_bid = 0.40
        gross_proceeds = 100.0
        fee_dollars = 4.2
        net_proceeds = 95.8
        order_id = "o1"
        reasons = []

    class FakeHelper:
        def __init__(self):
            self.calls = []

        def cashout_combo(self, ticker, **kw):
            self.calls.append((ticker, kw))
            return FakeRes()

    h = FakeHelper()
    b = cos093a_bridge.CoS093ABridge(helper=h, state_path=str(tmp_path / "s.json"), log_path=str(tmp_path / "l.jsonl"))
    x = b.execute_cashout(TICKER, 250.0, 95.8, "cos093c-x")
    kw = h.calls[0][1]
    assert kw["dry_run"] is True and kw["live"] is False      # never live unless allow_live
    assert kw["idempotency_key"] == "cos093c-x" and kw["min_net_proceeds"] == 95.8
    assert x.status == "filled" and x.dry_run is True and x.net_proceeds_usd == 95.8


# ------------------------------------------------------------------------------------------
# Real CoS-093B plug-in (plugins/cos093b_trigger_rule.py)
# ------------------------------------------------------------------------------------------

PLUGIN_093B = os.path.join(HERE, "plugins", "cos093b_trigger_rule.py")
RULE_DIR_093B = os.path.join(HERE, "..", "..", "model_researcher", "cos093b_optimal_cashout_2026-12-25")


def _rule_mod():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "cos093b_rule_for_tests", os.path.join(RULE_DIR_093B, "cashout_trigger_rule.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def prot_row(**kw):
    """D25W4_45_PROT-like ticket: 1044.88 contracts, $11.4466 stake."""
    base = dict(name="D25W4_45_PROT \u00b7 01a2afd5", stake=11.4466, payout=1044.88, contracts=1044.88,
                hit_pct=38.0, n_legs=45, won=35, open=10)
    base.update(kw)
    return live_row(**base)


def prot_quote(bid=0.376, contracts=1044.88, **kw):
    mod = _rule_mod()
    gross, fee, net = mod.net_cashout_proceeds(contracts, bid)
    q = dict(ticker=TICKER, contracts=contracts, bid_price=bid, gross_proceeds_usd=gross, fee_usd=fee,
             net_proceeds_usd=net, quoted_at=iso(NOW - dt.timedelta(seconds=5)), ask_price=None,
             depth_contracts=None, source="mock")
    q.update(kw)
    return CashoutQuote(**q)


def load_093b():
    return interfaces.load_trigger_rule(PLUGIN_093B)


def test_093b_plugin_autodiscovered_and_not_stub(monkeypatch):
    monkeypatch.delenv("CASHOUT_TRIGGER_RULE", raising=False)
    assert os.path.isfile(interfaces.DEFAULT_TRIGGER_RULE_PATH)
    loaded = interfaces.load_trigger_rule()
    assert loaded.is_stub is False
    assert loaded.source == interfaces.DEFAULT_TRIGGER_RULE_PATH
    assert type(loaded.obj).__name__ == "CoS093BTriggerRule"


def test_093b_real_cash_out_decision():
    rule = load_093b().obj
    t = monitor.ticket_from_row(prot_row(), None)
    q = prot_quote()
    d = rule.evaluate(t, q, 8.28)
    mod = _rule_mod()
    ref = mod.evaluate_cashout(8.28, 11.4466, 1044.88, q.gross_proceeds_usd, [], mod.load_config(),
                               p_rem_override=0.38, bid_is_net=False)
    assert ref.action == "CASH_OUT"
    assert d.cash_out is True
    assert d.min_proceeds_usd == ref.ce_hold_usd          # exact, unrounded floor
    assert d.metrics["net_cashout_usd"] == round(ref.net_cashout_usd, 4)


def test_093b_real_hold_decision():
    rule = load_093b().obj
    t = monitor.ticket_from_row(prot_row(hit_pct=60.0), None)
    d = rule.evaluate(t, prot_quote(), 558.0)
    assert d.cash_out is False and d.min_proceeds_usd is None
    assert "HOLD" in d.reason


def test_093b_fee_not_double_counted():
    """Gross bid goes in with bid_is_net=False; CoS-093B net must equal the verified Dec 25 net."""
    rule = load_093b().obj
    t = monitor.ticket_from_row(prot_row(), None)
    d = rule.evaluate(t, prot_quote(), 8.28)
    assert d.metrics["net_cashout_usd"] == pytest.approx(375.7141, abs=1e-4)


def test_093b_end_to_end_passes_ce_hold_floor(tmp_path):
    sell = MockSell(quote=prot_quote())
    sell.execution = CashoutExecution(TICKER, "c", "filled", 1044.88, 1044.88, 0.376, 392.87488,
                                      17.16078, 375.7141, order_id="x", dry_run=False)
    mon = make_monitor(tmp_path, snapshot([prot_row()]), sell=sell, rule=load_093b().obj,
                       mode="live", bankroll_usd=8.28)
    os.makedirs(mon.workdir, exist_ok=True)
    s = mon.run_once()
    assert s["triggered"] == 1 and s["cashed_out"] == 1
    assert len(sell.execute_calls) == 1
    mod = _rule_mod()
    q = prot_quote()
    ref = mod.evaluate_cashout(8.28, 11.4466, 1044.88, q.gross_proceeds_usd, [], mod.load_config(),
                               p_rem_override=0.38, bid_is_net=False)
    assert sell.execute_calls[0][2] == ref.ce_hold_usd
    assert sell.execute_calls[0][2] < q.net_proceeds_usd


def test_093b_end_to_end_hold_does_not_sell(tmp_path):
    sell = MockSell(quote=prot_quote())
    mon = make_monitor(tmp_path, snapshot([prot_row(hit_pct=60.0)]), sell=sell, rule=load_093b().obj,
                       mode="live", bankroll_usd=558.0)
    os.makedirs(mon.workdir, exist_ok=True)
    s = mon.run_once()
    assert s["eligible"] == 1 and s["triggered"] == 0 and sell.execute_calls == []


def test_093b_dry_run_with_real_rule_never_sells(tmp_path):
    sell = MockSell(quote=prot_quote())
    mon = make_monitor(tmp_path, snapshot([prot_row()]), sell=sell, rule=load_093b().obj, bankroll_usd=8.28)
    os.makedirs(mon.workdir, exist_ok=True)
    s = mon.run_once()
    assert s["cashed_out"] == 1 and sell.execute_calls == []
    dr = [e for e in events(mon) if e["event"] == "dry_run_cashout"][0]
    assert dr["receipt"]["trigger"]["metrics"]["ce_hold_usd"] > 0


class _FloorRule:
    is_stub = False

    def __init__(self, floor):
        self.floor = floor

    def evaluate(self, t, q, b):
        return TriggerDecision(True, "x", min_proceeds_usd=self.floor)


class _FillSell(MockSell):
    def execute_cashout(self, ticker, contracts, min_proceeds_usd, client_order_id):
        self.execute_calls.append((ticker, contracts, min_proceeds_usd, client_order_id))
        return CashoutExecution(ticker, client_order_id, "filled", contracts, contracts, 0.376,
                                392.87488, 17.16078, 375.7141, dry_run=False)


_BAD_FLOORS = [0.0, -1.0, float("nan"), 5000.0]


# "above quote" is checked separately against the actual quote net


@pytest.mark.parametrize("floor", _BAD_FLOORS)
def test_invalid_trigger_floor_fails_closed(tmp_path, floor):
    sell = _FillSell(quote=prot_quote())
    mon = make_monitor(tmp_path, snapshot([prot_row()]), sell=sell, rule=_FloorRule(floor), mode="live")
    os.makedirs(mon.workdir, exist_ok=True)
    s = mon.run_once()
    assert sell.execute_calls == [] and s["cashed_out"] == 0


def test_trigger_floor_above_quote_fails_closed(tmp_path):
    q = prot_quote()
    sell = _FillSell(quote=q)
    mon = make_monitor(tmp_path, snapshot([prot_row()]), sell=sell,
                       rule=_FloorRule(q.net_proceeds_usd + 1.0), mode="live")
    os.makedirs(mon.workdir, exist_ok=True)
    mon.run_once()
    assert sell.execute_calls == []


def _ticket_and_quote(**rowkw):
    return monitor.ticket_from_row(prot_row(**rowkw), None), prot_quote()


@pytest.mark.parametrize("bankroll", [None, 0.0, -5.0, float("nan")])
def test_093b_missing_bankroll_holds(bankroll):
    t, q = _ticket_and_quote()
    d = load_093b().obj.evaluate(t, q, bankroll)
    assert d.cash_out is False and "bankroll" in d.reason


def test_093b_missing_quote_fields_hold():
    rule = load_093b().obj
    t, _ = _ticket_and_quote()
    q = prot_quote(gross_proceeds_usd=None, bid_price=None)
    assert rule.evaluate(t, q, 8.28).cash_out is False
    t2, _ = _ticket_and_quote(stake=None)
    assert rule.evaluate(t2, prot_quote(), 8.28).cash_out is False
    t3, _ = _ticket_and_quote(hit_pct=None)
    assert rule.evaluate(t3, prot_quote(), 8.28).cash_out is False


def test_093b_quote_net_mismatch_holds():
    rule = load_093b().obj
    t, _ = _ticket_and_quote()
    q = prot_quote()
    bad = prot_quote(net_proceeds_usd=q.net_proceeds_usd - 17.16)   # fee subtracted twice
    d = rule.evaluate(t, bad, 8.28)
    assert d.cash_out is False and "disagrees" in d.reason


def test_093b_exception_holds():
    class Boom:
        def load_config(self):
            return {"rule_name": "boom"}

        def evaluate_cashout(self, *a, **k):
            raise RuntimeError("boom")
    import importlib.util
    spec = importlib.util.spec_from_file_location("plug093b", PLUGIN_093B)
    plug = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = plug
    spec.loader.exec_module(plug)
    rule = plug.CoS093BTriggerRule(rule_module=Boom())
    t, q = _ticket_and_quote()
    d = rule.evaluate(t, q, 8.28)
    assert d.cash_out is False and "fail-closed" in d.reason


def test_093b_uses_remaining_legs_when_present():
    rule = load_093b().obj
    legs = [{"ticker": "KXNBASTL-X", "game": "DENGSW", "state": "open"},
            {"ticker": "KXNBA3PT-X", "game": "DENGSW", "state": "open"}] + \
           [{"ticker": "KXNBAPTS-X", "game": "DENGSW", "state": "open"}] * 5 + \
           [{"ticker": "KXNBAPTS-Y", "game": "DENGSW", "state": "won"}]
    t, q = _ticket_and_quote(legs=legs)
    d = rule.evaluate(t, q, 8.28)
    assert d.metrics["remaining_legs_supplied"] == 7
    assert d.metrics["n_volatile_open"] == 2


def test_live_still_refused_with_093b_wired(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("DRY_RUN", raising=False)
    monkeypatch.delenv("CASHOUT_SELL_ADAPTER", raising=False)
    monkeypatch.delenv("CASHOUT_TRIGGER_RULE", raising=False)
    assert not os.path.exists(os.path.join(HERE, "LIVE_ENABLED"))
    rc = monitor.main(["--live", "--once", "--workdir", str(tmp_path), "--bankroll", "558"])
    err = capsys.readouterr().err
    assert rc == 2 and "REFUSED --live" in err
    assert "kill-switch" in err and "CoS-093A" in err
    assert "CoS-093B trigger rule not loaded" not in err   # 093B is wired now
    assert not os.path.exists(tmp_path / "live_events.jsonl")



# ------------------------------------------------------------------------------------------
# CoS-093A probe_cashout_quote wiring (mocked; zero Kalshi calls)
# ------------------------------------------------------------------------------------------

def test_bridge_probe_defaults_read_only(tmp_path):
    h = FakeProbeHelper(probe=probe_dict())
    b = make_bridge(tmp_path, h)
    assert b.allow_rfq_probe is False and b.allow_live is False and b.is_stub is True
    b.get_cashout_quote(TICKER, 1044.88)
    assert h.probe_calls == [(TICKER, 1044.88, False)]


def test_bridge_rfq_probe_only_when_opted_in(tmp_path):
    h = FakeProbeHelper(probe=probe_dict("rfq_probe"))
    b = make_bridge(tmp_path, h, allow_rfq_probe=True)
    q = b.get_cashout_quote(TICKER, 1044.88)
    assert h.probe_calls[0][2] is True
    assert q is not None and q.source == "rfq_probe" and q.ask_price is None


def test_bridge_unavailable_returns_none_and_logs(tmp_path):
    h = FakeProbeHelper(probe=probe_dict(available=False, reason="no_market_bid", bid_price=0.0,
                                         net_proceeds_usd=0.0))
    b = make_bridge(tmp_path, h)
    assert b.get_cashout_quote(TICKER, 1044.88) is None
    log = probe_log(tmp_path)
    assert len(log) == 1 and log[0]["available"] is False and log[0]["mapped"] == "unavailable"
    assert log[0]["reason"] == "no_market_bid" and log[0]["ticker"] == TICKER


def test_bridge_probe_exception_returns_none_and_logs(tmp_path):
    b = make_bridge(tmp_path, FakeProbeHelper(probe=RuntimeError("x")))
    assert b.get_cashout_quote(TICKER, 1044.88) is None
    assert probe_log(tmp_path)[0]["mapped"] == "error"


@pytest.mark.parametrize("source", ["market_book", "rfq_probe"])
def test_bridge_available_quote_passes_guards(tmp_path, source):
    h = FakeProbeHelper(probe=probe_dict(source))
    b = make_bridge(tmp_path, h, allow_rfq_probe=(source == "rfq_probe"))
    q = b.get_cashout_quote(TICKER, 1044.88)
    assert isinstance(q, CashoutQuote)
    if source == "rfq_probe":
        assert q.ask_price is None and q.raw["spread"] is None
    t = monitor.ticket_from_row(prot_row(), None)
    assert monitor.quote_problem(t, q, max_spread=0.05, max_quote_age_s=120, now=NOW) is None
    log = probe_log(tmp_path)
    assert log[0]["mapped"] == "quoted" and log[0]["source"] == source
    for k in ("available", "rfq_available", "n_quotes", "writes", "quoted_at", "ticker"):
        assert k in log[0]


def test_bridge_rfq_zero_ask_not_rejected(tmp_path):
    h = FakeProbeHelper(probe=probe_dict("rfq_probe", ask_price=0.0))
    q = make_bridge(tmp_path, h).get_cashout_quote(TICKER, 1044.88)
    t = monitor.ticket_from_row(prot_row(), None)
    assert q.ask_price is None
    assert monitor.quote_problem(t, q, max_spread=0.05, max_quote_age_s=120, now=NOW) is None


@pytest.mark.parametrize("source", ["market_book", "rfq_probe"])
def test_bridge_probe_to_093b_to_cashout_combo_floor(tmp_path, source):
    """Probe quote -> monitor guards -> real CoS-093B -> execute passes ce_hold_usd to cashout_combo."""
    h = FakeProbeHelper(probe=probe_dict(source))
    bridge = make_bridge(tmp_path, h, allow_live=True, allow_rfq_probe=(source == "rfq_probe"))
    assert bridge.is_stub is False
    mon = make_monitor(tmp_path, snapshot([prot_row()]), sell=bridge, rule=load_093b().obj,
                       mode="live", bankroll_usd=8.28)
    os.makedirs(mon.workdir, exist_ok=True)
    s = mon.run_once()
    assert s["eligible"] == 1 and s["triggered"] == 1 and s["cashed_out"] == 1, s
    assert len(h.sell_calls) == 1
    kw = h.sell_calls[0][1]
    mod = _rule_mod()
    pd = probe_dict(source)
    ref = mod.evaluate_cashout(8.28, 11.4466, 1044.88, pd["gross_proceeds_usd"], [], mod.load_config(),
                               p_rem_override=0.38, bid_is_net=False)
    assert ref.action == "CASH_OUT"
    assert kw["min_net_proceeds"] == ref.ce_hold_usd
    assert kw["live"] is True and kw["dry_run"] is False
    # fee alignment: probe net == CoS-093B net (fee applied once)
    d = load_093b().obj.evaluate(monitor.ticket_from_row(prot_row(), None),
                                 bridge.get_cashout_quote(TICKER, 1044.88), 8.28)
    assert d.metrics["net_cashout_usd"] == pytest.approx(pd["net_proceeds_usd"], abs=0.0001)
    assert pd["net_proceeds_usd"] == pytest.approx(375.7141, abs=1e-4)


def test_bridge_default_dry_run_never_sells_live(tmp_path):
    h = FakeProbeHelper(probe=probe_dict())
    bridge = make_bridge(tmp_path, h)
    mon = make_monitor(tmp_path, snapshot([prot_row()]), sell=bridge, rule=load_093b().obj, bankroll_usd=8.28)
    os.makedirs(mon.workdir, exist_ok=True)
    mon.run_once()
    for _, kw in h.sell_calls:
        assert kw["live"] is False and kw["dry_run"] is True
    assert all(c[2] is False for c in h.probe_calls)


def test_live_still_refused_with_bridge_and_093b(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("DRY_RUN", raising=False)
    monkeypatch.delenv("CASHOUT_TRIGGER_RULE", raising=False)
    assert not os.path.exists(os.path.join(HERE, "LIVE_ENABLED"))
    rc = monitor.main(["--live", "--once", "--workdir", str(tmp_path), "--bankroll", "558",
                       "--sell-adapter", os.path.join(HERE, "cos093a_bridge.py")])
    err = capsys.readouterr().err
    assert rc == 2 and "REFUSED --live" in err and "kill-switch" in err
    assert not os.path.exists(tmp_path / "live_events.jsonl")
    assert not os.path.exists(os.path.join(HERE, "quote_probe_log.jsonl"))  # refused before any probe


# ------------------------------------------------------------------------------------------
# open_legs export (compute.py) -> CoS-093B volatility / same-game penalties
# ------------------------------------------------------------------------------------------

def _compute_mod():
    import importlib.util
    path = os.path.join(HERE, "..", "compute.py")
    spec = importlib.util.spec_from_file_location("lt_compute_for_tests", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


OPEN_LEG_KEYS = {"ticker", "series", "game", "side", "state", "live_p", "title"}


def test_compute_open_legs_export_schema():
    c = _compute_mod()
    legs = [
        {"ticker": "KXNBASTL-26DEC25DENGSW-DENDJONES5-3", "side": "no", "state": "open", "p_now": 0.9, "name": "Derrick Jones Jr.: 3+ steals"},
        {"ticker": "KXNBAPTS-26DEC25DENGSW-DENNJOKIC15-25", "side": "yes", "state": "won", "p_now": 1.0, "name": "won leg"},
        {"ticker": "KXNBA3PT-26DEC26OKCMIN-OKCSHOLMgren7-3", "side": "yes", "state": "unknown", "p_now": None, "name": "unpriced"},
        {"ticker": "KXNBAAST-26DEC25DENGSW-DENJMURRAY27-10", "side": "yes", "state": "open", "p_now": 0.88, "name": "Murray 10+ ast"},
    ]
    out = c.open_legs_export(legs)
    assert len(out) == 2
    for l in out:
        assert set(l) == OPEN_LEG_KEYS and l["state"] == "open"
    assert out[0]["series"] == "KXNBASTL" and out[0]["game"] == "26DEC25DENGSW" and out[0]["live_p"] == 0.9
    assert out[1]["game"] == "26DEC25DENGSW"


def test_compute_cleanup_stale_tmp(tmp_path):
    c = _compute_mod()
    old = tmp_path / "latest.json.111.tmp"
    new = tmp_path / "latest.json.222.tmp"
    keep = tmp_path / "latest.json"
    for f in (old, new, keep):
        f.write_text("{}")
    past = time.time() - 3600
    os.utime(old, (past, past))
    assert c.cleanup_stale_tmp(str(tmp_path)) == 1
    assert not old.exists() and new.exists() and keep.exists()


def _legs_for_penalty():
    legs = [{"ticker": "KXNBASTL-26DEC25DENGSW-DENDJONES5-3", "series": "KXNBASTL", "game": "26DEC25DENGSW",
             "side": "no", "state": "open", "live_p": 0.9, "title": "steals"},
            {"ticker": "KXNBA3PT-26DEC25DENGSW-DENCJOHNSON23-5", "series": "KXNBA3PT", "game": "26DEC25DENGSW",
             "side": "no", "state": "open", "live_p": 0.94, "title": "threes"}]
    legs += [{"ticker": "KXNBAPTS-26DEC25DENGSW-X%d-10" % i, "series": "KXNBAPTS", "game": "26DEC25DENGSW",
              "side": "yes", "state": "open", "live_p": 0.9, "title": "points"} for i in range(5)]
    return legs


def test_snapshot_parses_open_legs():
    t = monitor.ticket_from_row(prot_row(open_legs=_legs_for_penalty()), None)
    assert t.open_legs is not None and len(t.open_legs) == 7
    assert monitor.ticket_from_row(prot_row(), None).open_legs is None


def test_open_legs_activate_093b_penalties():
    rule = load_093b().obj
    q = prot_quote()
    without = rule.evaluate(monitor.ticket_from_row(prot_row(), None), q, 8.28)
    with_legs = rule.evaluate(monitor.ticket_from_row(prot_row(open_legs=_legs_for_penalty()), None), q, 8.28)
    assert without.metrics["remaining_legs_supplied"] == 0
    assert with_legs.metrics["remaining_legs_supplied"] == 7
    assert without.metrics["n_volatile_open"] == 0 and with_legs.metrics["n_volatile_open"] == 2
    assert without.metrics["n_same_game_extra"] == 0 and with_legs.metrics["n_same_game_extra"] == 6
    assert with_legs.metrics["p_rem_eff"] < without.metrics["p_rem_eff"]
    assert with_legs.metrics["ce_hold_usd"] < without.metrics["ce_hold_usd"]
    # matches calling CoS-093B directly with the same legs
    mod = _rule_mod()
    ref = mod.evaluate_cashout(8.28, 11.4466, 1044.88, q.gross_proceeds_usd, _legs_for_penalty(), mod.load_config(),
                               p_rem_override=0.38, bid_is_net=False)
    assert with_legs.metrics["ce_hold_usd"] == round(ref.ce_hold_usd, 4)


def test_open_legs_penalties_end_to_end_monitor(tmp_path):
    sell = MockSell(quote=prot_quote())
    mon = make_monitor(tmp_path, snapshot([prot_row(open_legs=_legs_for_penalty())]), sell=sell,
                       rule=load_093b().obj, bankroll_usd=8.28)
    os.makedirs(mon.workdir, exist_ok=True)
    s = mon.run_once()
    assert s["eligible"] == 1
    ev = [e for e in events(mon) if e["event"] in ("hold", "dry_run_cashout")]
    assert ev
    metrics = ev[0]["receipt"]["trigger"]["metrics"] if ev[0]["event"] == "dry_run_cashout" else None
    if metrics is None:
        # hold events don't carry metrics; re-evaluate directly on the parsed snapshot row
        snap = json.load(open(mon.snapshot_path))
        d = load_093b().obj.evaluate(monitor.ticket_from_row(snap["rows"][0], None), prot_quote(), 8.28)
        metrics = d.metrics
    assert metrics["remaining_legs_supplied"] == 7 and metrics["n_volatile_open"] == 2


def test_093b_series_avoids_false_volatile_matches_from_title_or_team():
    rule = load_093b().obj
    legs = [
        {"ticker": "KXNBAAST-26DEC23CHAORL-CHACANDERSON5-6", "series": "KXNBAAST", "game": "26DEC23CHAORL",
         "side": "no", "state": "open", "live_p": 0.9, "title": "Christian Anderson Jr.: 6+ ast NO"},
        {"ticker": "KXNHLGAME-26DEC26STLCHI-STL", "series": "KXNHLGAME", "game": "26DEC26STLCHI",
         "side": "yes", "state": "open", "live_p": 0.7, "title": "St. Louis wins YES"},
    ]
    d = rule.evaluate(monitor.ticket_from_row(prot_row(open_legs=legs), None), prot_quote(), 8.28)
    assert d.metrics["remaining_legs_supplied"] == 2
    assert d.metrics["n_volatile_open"] == 0
    assert d.metrics["n_same_game_extra"] == 0
