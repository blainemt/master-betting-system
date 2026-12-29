"""Unit tests for scripts/cashout_combo.py (CoS-093A).

100% mock Kalshi client — ZERO live Kalshi network calls.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Optional

import pytest

from scripts.cashout_combo import (
    CashoutResult,
    cashout_combo,
    estimate_cashout_fee,
    evaluate_sell_quote,
    net_cashout_proceeds,
)


class MockKalshiClient:
    """In-memory mock Kalshi client recording every request."""

    def __init__(
        self,
        *,
        positions: Optional[list[dict[str, Any]]] = None,
        quotes_by_call: Optional[list[list[dict[str, Any]]]] = None,
        fills_after_accept: Optional[list[dict[str, Any]]] = None,
        prior_fills: Optional[list[dict[str, Any]]] = None,
        balance_dollars: float = 557.9933,
        accept_status: int = 204,
        rfq_id: str = "rfq-mock-001",
    ) -> None:
        self.positions = positions if positions is not None else []
        self.quotes_by_call = quotes_by_call if quotes_by_call is not None else [[]]
        self.fills_after_accept = fills_after_accept if fills_after_accept is not None else []
        self.prior_fills = prior_fills if prior_fills is not None else []
        self.balance_dollars = balance_dollars
        self.accept_status = accept_status
        self.rfq_id = rfq_id
        self.accepted = False
        self.quote_poll_idx = 0
        self.calls: list[tuple[str, str, Any]] = []

    @property
    def write_calls(self) -> list[tuple[str, str, Any]]:
        return [c for c in self.calls if c[0] in ("POST", "PUT", "DELETE")]

    def req(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        self.calls.append((method, path, body))
        if method == "GET" and "/portfolio/positions" in path:
            return (200, {"market_positions": list(self.positions)})
        if method == "GET" and "/portfolio/fills" in path:
            fills = list(self.prior_fills) + (list(self.fills_after_accept) if self.accepted else [])
            return (200, {"fills": fills})
        if method == "GET" and "/portfolio/orders" in path:
            return (200, {"orders": []})
        if method == "GET" and "/portfolio/balance" in path:
            return (200, {"balance_dollars": f"{self.balance_dollars:.4f}"})
        if method == "POST" and path.endswith("/communications/rfqs"):
            return (201, {"id": self.rfq_id})
        if method == "GET" and "/communications/quotes" in path:
            idx = min(self.quote_poll_idx, len(self.quotes_by_call) - 1)
            self.quote_poll_idx += 1
            return (200, {"quotes": list(self.quotes_by_call[idx])})
        if method == "PUT" and path.endswith("/accept"):
            if self.accept_status in (200, 201, 204):
                self.accepted = True
            return (self.accept_status, {})
        if method == "DELETE" and "/communications/rfqs/" in path:
            return (204, {})
        return (404, {"error": f"unhandled {method} {path}"})


class FakeClock:
    def __init__(self, start: Optional[datetime] = None) -> None:
        self.now_dt = start or datetime(2026, 12, 26, 4, 50, 0, tzinfo=timezone.utc)

    def now(self) -> datetime:
        return self.now_dt

    def sleep(self, seconds: float) -> None:
        self.now_dt = self.now_dt + timedelta(seconds=seconds)


# 1. Exact fee formula verification against all 3 real Dec 25 cash-out fills
@pytest.mark.parametrize(
    "ticker,contracts,yes_bid,expected_gross,expected_fee,expected_net",
    [
        ("MZNGRATHN", 1044.88, 0.3760, 392.87488, 17.16078, 375.7141),
        ("E2I2NMAUR", 247.52, 0.4200, 103.95840, 4.22080, 99.7376),
        ("PSPHSHSCH", 166.66, 0.4630, 77.16358, 2.90058, 74.2630),
    ],
)
def test_exact_fee_formula_dec25_real_fills(
    ticker: str,
    contracts: float,
    yes_bid: float,
    expected_gross: float,
    expected_fee: float,
    expected_net: float,
) -> None:
    fee = estimate_cashout_fee(contracts, yes_bid)
    gross, fee2, net = net_cashout_proceeds(contracts, yes_bid)
    assert fee == pytest.approx(expected_fee, abs=1e-6), f"{ticker} fee mismatch"
    assert fee2 == pytest.approx(expected_fee, abs=1e-6)
    assert gross == pytest.approx(expected_gross, abs=1e-6)
    assert net == pytest.approx(expected_net, abs=1e-6)


# 2. dry_run=True default makes zero write calls
def test_dry_run_default_makes_zero_writes(tmp_path: Path) -> None:
    ticker = "KXMVECROSSCATEGORY-S2026TEST-DRYRUN"
    client = MockKalshiClient(positions=[{"ticker": ticker, "position_fp": "200.00"}])
    res = cashout_combo(
        ticker,
        min_yes_bid=0.40,
        client=client,
        state_path=tmp_path / "state.json",
        log_path=tmp_path / "audit.jsonl",
    )
    assert res.dry_run is True
    assert res.executed is False
    assert res.decision == "dry_run_ready"
    assert res.owned_contracts == 200.0
    assert res.requested_contracts == 200.0
    assert res.writes == []
    assert client.write_calls == []

    # Even with dry_run=False, live=False must remain fail-closed with zero writes
    res2 = cashout_combo(
        ticker,
        client=client,
        dry_run=False,
        live=False,
        state_path=tmp_path / "state.json",
        log_path=tmp_path / "audit.jsonl",
    )
    assert res2.dry_run is True
    assert res2.executed is False
    assert client.write_calls == []


# 3. Happy-path mock live cash-out (full fill + audit log + Kalshi fill side="no" quirk)
def test_happy_path_live_cashout(tmp_path: Path) -> None:
    ticker = "KXMVECROSSCATEGORY-S2026RQD2NTSH63EXVLES-MZNGRATHN"
    clock = FakeClock()
    now_iso = clock.now().isoformat().replace("+00:00", "Z")
    quotes = [
        {
            "id": "q-low",
            "rfq_id": "rfq-mock-001",
            "status": "open",
            "yes_bid_dollars": "0.3500",
            "updated_ts": now_iso,
            "creator_user_id": "maker-aaa",
        },
        {
            "id": "q-best",
            "rfq_id": "rfq-mock-001",
            "status": "open",
            "yes_bid_dollars": "0.3760",
            "updated_ts": now_iso,
            "creator_user_id": "maker-bbb",
        },
    ]
    fills = [
        {
            "fill_id": "fill-new-1",
            "order_id": "ord-sell-1",
            "action": "sell",
            "side": "no",  # Real Kalshi quirk on combo YES sell fills
            "count_fp": "1044.88",
            "yes_price_dollars": "0.3760",
            "no_price_dollars": "0.6240",
            "fee_cost": "17.160780",
        }
    ]
    client = MockKalshiClient(
        positions=[{"ticker": ticker, "position_fp": "1044.88"}],
        quotes_by_call=[quotes],
        fills_after_accept=fills,
        balance_dollars=557.9933,
    )
    state_path = tmp_path / "state.json"
    log_path = tmp_path / "audit.jsonl"

    res = cashout_combo(
        ticker,
        min_yes_bid=0.36,
        min_net_proceeds=350.0,
        client=client,
        idempotency_key="mz-key-1",
        state_path=state_path,
        log_path=log_path,
        dry_run=False,
        live=True,
        now_fn=clock.now,
        sleep_fn=clock.sleep,
    )
    assert res.executed is True
    assert res.decision == "executed"
    assert res.quote_id == "q-best"
    assert res.order_id == "ord-sell-1"
    assert res.filled_contracts == pytest.approx(1044.88)
    assert res.remaining_contracts == pytest.approx(0.0)
    assert res.gross_proceeds == pytest.approx(392.87488, abs=1e-5)
    assert res.fee_dollars == pytest.approx(17.16078, abs=1e-5)
    assert res.net_proceeds == pytest.approx(375.7141, abs=1e-4)
    assert res.balance_after == pytest.approx(557.9933)

    # Verify exact RFQ payload & accepted_side="yes"
    post_calls = [c for c in client.write_calls if c[0] == "POST"]
    put_calls = [c for c in client.write_calls if c[0] == "PUT"]
    assert len(post_calls) == 1
    assert post_calls[0][2] == {
        "market_ticker": ticker,
        "contracts_fp": "1044.88",
        "rest_remainder": False,
    }
    assert len(put_calls) == 1
    assert put_calls[0][1] == "/trade-api/v2/communications/rfqs/rfq-mock-001/quotes/q-best/accept"
    assert put_calls[0][2] == {"accepted_side": "yes"}

    # Verify structured audit log
    rows = [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]
    assert len(rows) == 1
    assert rows[0]["event"] == "combo_cashout"
    assert rows[0]["ts_pt"].endswith("-08:00")
    assert rows[0]["net_proceeds"] == pytest.approx(375.7141, abs=1e-4)
    assert rows[0]["balance_after"] == pytest.approx(557.9933)


# 4. Idempotency guard blocks duplicate sell on retry with 0 extra writes
def test_idempotency_blocks_duplicate_sell(tmp_path: Path) -> None:
    ticker = "KXMVECROSSCATEGORY-S2026TEST-IDEM"
    clock = FakeClock()
    now_iso = clock.now().isoformat().replace("+00:00", "Z")
    client = MockKalshiClient(
        positions=[{"ticker": ticker, "position_fp": "100.00"}],
        quotes_by_call=[[{"id": "q1", "rfq_id": "rfq-mock-001", "status": "open", "yes_bid_dollars": "0.5000", "updated_ts": now_iso}]],
        fills_after_accept=[{"fill_id": "f1", "order_id": "o1", "action": "sell", "side": "no", "count_fp": "100.00", "yes_price_dollars": "0.5000", "fee_cost": "1.750000"}],
    )
    state_path = tmp_path / "state.json"
    log_path = tmp_path / "audit.jsonl"

    r1 = cashout_combo(
        ticker,
        client=client,
        idempotency_key="same-key",
        state_path=state_path,
        log_path=log_path,
        dry_run=False,
        live=True,
        now_fn=clock.now,
        sleep_fn=clock.sleep,
    )
    assert r1.executed is True
    writes_after_first = len(client.write_calls)

    r2 = cashout_combo(
        ticker,
        client=client,
        idempotency_key="same-key",
        state_path=state_path,
        log_path=log_path,
        dry_run=False,
        live=True,
        now_fn=clock.now,
        sleep_fn=clock.sleep,
    )
    assert r2.executed is False
    assert r2.decision == "duplicate_blocked"
    assert "duplicate_idempotency_key" in r2.reasons
    assert len(client.write_calls) == writes_after_first


# 5. Refuses when owned position is 0; caps sell size at owned position
def test_zero_position_refused_and_cap_to_owned(tmp_path: Path) -> None:
    ticker = "KXMVECROSSCATEGORY-S2026TEST-POS"
    client_zero = MockKalshiClient(positions=[])
    r_zero = cashout_combo(
        ticker,
        client=client_zero,
        dry_run=False,
        live=True,
        state_path=tmp_path / "s1.json",
        log_path=tmp_path / "a1.jsonl",
    )
    assert r_zero.executed is False
    assert "no_owned_position" in r_zero.reasons
    assert client_zero.write_calls == []

    # Requesting 500 contracts when only 120.50 owned -> caps RFQ to 120.50
    clock = FakeClock()
    now_iso = clock.now().isoformat().replace("+00:00", "Z")
    client_cap = MockKalshiClient(
        positions=[{"ticker": ticker, "position_fp": "120.50"}],
        quotes_by_call=[[{"id": "q1", "rfq_id": "rfq-mock-001", "status": "open", "yes_bid_dollars": "0.4500", "updated_ts": now_iso}]],
        fills_after_accept=[{"fill_id": "f1", "order_id": "o1", "action": "sell", "side": "no", "count_fp": "120.50", "yes_price_dollars": "0.4500", "fee_cost": "2.087700"}],
    )
    r_cap = cashout_combo(
        ticker,
        contracts=500.0,
        client=client_cap,
        dry_run=False,
        live=True,
        state_path=tmp_path / "s2.json",
        log_path=tmp_path / "a2.jsonl",
        now_fn=clock.now,
        sleep_fn=clock.sleep,
    )
    assert r_cap.executed is True
    assert r_cap.requested_contracts == pytest.approx(120.50)
    post_call = [c for c in client_cap.write_calls if c[0] == "POST"][0]
    assert post_call[2]["contracts_fp"] == "120.50"


# 6. Refuses & cancels RFQ on low bid, low net proceeds, stale quote, or timeout
@pytest.mark.parametrize(
    "case,quote_override,min_yes_bid,min_net_proceeds,expected_reason",
    [
        ("low_bid", {"yes_bid_dollars": "0.3000"}, 0.40, None, "yes_bid_below_min"),
        ("low_net", {"yes_bid_dollars": "0.4000"}, None, 50.0, "net_proceeds_below_min"),
        ("stale", {"yes_bid_dollars": "0.5000", "stale_s": 45.0}, 0.40, None, "quote_stale"),
        ("timeout", None, 0.40, None, "no_quotes_timeout"),
    ],
)
def test_refuses_and_cancels_rfq(
    tmp_path: Path,
    case: str,
    quote_override: Optional[dict[str, Any]],
    min_yes_bid: Optional[float],
    min_net_proceeds: Optional[float],
    expected_reason: str,
) -> None:
    ticker = f"KXMVECROSSCATEGORY-S2026TEST-{case.upper()}"
    clock = FakeClock()
    if quote_override is None:
        quotes_list: list[list[dict[str, Any]]] = [[]]
    else:
        stale_s = float(quote_override.get("stale_s", 1.0))
        q_ts = (clock.now() - timedelta(seconds=stale_s)).isoformat().replace("+00:00", "Z")
        quotes_list = [[{
            "id": "q-fail",
            "rfq_id": "rfq-mock-001",
            "status": "open",
            "yes_bid_dollars": quote_override["yes_bid_dollars"],
            "updated_ts": q_ts,
        }]]

    client = MockKalshiClient(
        positions=[{"ticker": ticker, "position_fp": "100.00"}],
        quotes_by_call=quotes_list,
    )
    res = cashout_combo(
        ticker,
        min_yes_bid=min_yes_bid,
        min_net_proceeds=min_net_proceeds,
        client=client,
        dry_run=False,
        live=True,
        poll_timeout_s=2.0,
        poll_interval_s=1.0,
        max_quote_age_s=20.0,
        state_path=tmp_path / f"state_{case}.json",
        log_path=tmp_path / f"audit_{case}.jsonl",
        now_fn=clock.now,
        sleep_fn=clock.sleep,
    )
    assert res.executed is False
    assert expected_reason in res.reasons
    # Must have created RFQ, NOT accepted, and ALWAYS cancelled RFQ via DELETE
    methods = [c[0] for c in client.write_calls]
    assert "POST" in methods
    assert "PUT" not in methods
    assert "DELETE" in methods


# 7. Partial fill: reports filled + remaining contracts and cancels leftover RFQ
def test_partial_fill_cancels_leftover_rfq(tmp_path: Path) -> None:
    ticker = "KXMVECROSSCATEGORY-S2026TEST-PARTIAL"
    clock = FakeClock()
    now_iso = clock.now().isoformat().replace("+00:00", "Z")
    client = MockKalshiClient(
        positions=[{"ticker": ticker, "position_fp": "200.00"}],
        quotes_by_call=[[{"id": "q-part", "rfq_id": "rfq-mock-001", "status": "open", "yes_bid_dollars": "0.4500", "updated_ts": now_iso}]],
        fills_after_accept=[{
            "fill_id": "f-part-1",
            "order_id": "o-part-1",
            "action": "sell",
            "side": "no",
            "count_fp": "80.00",
            "yes_price_dollars": "0.4500",
            "fee_cost": "1.386000",
        }],
        balance_dollars=134.6140,
    )
    log_path = tmp_path / "audit_partial.jsonl"
    res = cashout_combo(
        ticker,
        min_yes_bid=0.40,
        client=client,
        idempotency_key="partial-1",
        dry_run=False,
        live=True,
        fill_poll_timeout_s=1.0,
        fill_poll_interval_s=0.5,
        state_path=tmp_path / "state_partial.json",
        log_path=log_path,
        now_fn=clock.now,
        sleep_fn=clock.sleep,
    )
    assert res.executed is True
    assert res.decision == "partial_fill"
    assert res.filled_contracts == pytest.approx(80.00)
    assert res.remaining_contracts == pytest.approx(120.00)
    assert res.net_proceeds == pytest.approx(34.6140, abs=1e-4)
    methods = [c[0] for c in client.write_calls]
    assert methods == ["POST", "PUT", "DELETE"]
    assert log_path.exists()


# ---------------------------------------------------------------------------------------------
# probe_cashout_quote (read-only default; opt-in quote-only-then-cancel RFQ)
# ---------------------------------------------------------------------------------------------

from scripts.cashout_combo import probe_cashout_quote, reset_probe_rate_limit


class ProbeMockClient:
    """Mock Kalshi client for probe_cashout_quote. Records every call; never hits the network."""

    def __init__(
        self,
        *,
        market: Optional[dict[str, Any]] = None,
        market_status: int = 200,
        quotes_by_call: Optional[list[list[dict[str, Any]]]] = None,
        rfq_id: str = "rfq-probe-001",
        poll_raises: bool = False,
        delete_status: int = 204,
    ) -> None:
        self.market = market if market is not None else {}
        self.market_status = market_status
        self.quotes_by_call = quotes_by_call if quotes_by_call is not None else [[]]
        self.rfq_id = rfq_id
        self.poll_raises = poll_raises
        self.delete_status = delete_status
        self.quote_poll_idx = 0
        self.calls: list[tuple[str, str, Any]] = []

    @property
    def write_calls(self) -> list[tuple[str, str, Any]]:
        return [c for c in self.calls if c[0] in ("POST", "PUT", "DELETE", "PATCH")]

    def req(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        self.calls.append((method, path, body))
        if method == "GET" and "/markets/" in path and "/communications/" not in path:
            if self.market_status != 200:
                return (self.market_status, {"error": "nope"})
            return (200, {"market": dict(self.market)})
        if method == "POST" and path.endswith("/communications/rfqs"):
            return (201, {"id": self.rfq_id})
        if method == "GET" and "/communications/quotes" in path:
            if self.poll_raises:
                raise RuntimeError("simulated quote poll failure")
            idx = min(self.quote_poll_idx, len(self.quotes_by_call) - 1)
            self.quote_poll_idx += 1
            return (200, {"quotes": list(self.quotes_by_call[idx])})
        if method == "DELETE" and "/communications/rfqs/" in path:
            return (self.delete_status, {})
        if method == "PUT" and path.endswith("/accept"):
            raise AssertionError("probe_cashout_quote must NEVER accept a quote")
        return (404, {"error": f"unhandled {method} {path}"})


class MonoClock:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


def _assert_never_accepted(client: ProbeMockClient) -> None:
    assert not any(c[0] == "PUT" or str(c[1]).endswith("/accept") for c in client.calls)


def test_probe_readonly_positive_bid_exact_fee_zero_writes() -> None:
    reset_probe_rate_limit()
    ticker = "KXMVECROSSCATEGORY-S2026RQD2NTSH63EXVLES-MZNGRATHN"
    client = ProbeMockClient(market={
        "ticker": ticker,
        "yes_bid_dollars": "0.3760",
        "yes_ask_dollars": "0.4100",
        "yes_bid_size_fp": "1044.88",
    })
    clock = FakeClock()
    out = probe_cashout_quote(ticker, 1044.88, client=client, now_fn=clock.now)

    assert isinstance(out, dict)
    assert out["available"] is True
    assert out["ticker"] == ticker
    assert out["contracts"] == pytest.approx(1044.88)
    assert out["bid_price"] == pytest.approx(0.3760)
    assert out["gross_proceeds_usd"] == pytest.approx(392.87488, abs=1e-6)
    assert out["fee_usd"] == pytest.approx(17.16078, abs=1e-6)
    assert out["net_proceeds_usd"] == pytest.approx(375.7141, abs=1e-6)
    gross, fee, net = net_cashout_proceeds(1044.88, 0.3760)
    assert out["gross_proceeds_usd"] == pytest.approx(gross, abs=1e-9)
    assert out["fee_usd"] == pytest.approx(fee, abs=1e-9)
    assert out["net_proceeds_usd"] == pytest.approx(net, abs=1e-9)
    assert out["spread"] == pytest.approx(0.0340, abs=1e-6)
    assert out["source"] == "market_book"
    assert out["rfq_available"] is False
    assert out["n_quotes"] == 0
    assert out["rfq_id"] is None
    assert out["quoted_at"].endswith("-08:00")
    assert out["writes"] == []

    assert client.write_calls == []
    assert [c[0] for c in client.calls] == ["GET"]
    assert client.calls[0][1] == f"/trade-api/v2/markets/{ticker}"
    _assert_never_accepted(client)


def test_probe_readonly_zero_bid_unavailable_zero_writes() -> None:
    reset_probe_rate_limit()
    ticker = "KXMVECROSSCATEGORY-S2026ZG2QD5MOPV5JGTL6-E2I2NMAUR"
    client = ProbeMockClient(market={
        "ticker": ticker,
        "yes_bid_dollars": "0.0000",
        "yes_ask_dollars": "0.9900",
    })
    out = probe_cashout_quote(ticker, 247.52, client=client)  # allow_rfq_probe defaults False

    assert out["available"] is False
    assert out["bid_price"] == 0.0
    assert out["gross_proceeds_usd"] == 0.0
    assert out["fee_usd"] == 0.0
    assert out["net_proceeds_usd"] == 0.0
    assert out["source"] == "market_book"
    assert out["rfq_available"] is False
    assert out["n_quotes"] == 0
    assert out["spread"] is None  # bid is 0, so spread unknown
    assert out["quoted_at"].endswith("-08:00")
    assert client.write_calls == []
    assert all(c[0] == "GET" for c in client.calls)
    assert not any("/communications/" in c[1] for c in client.calls)


def test_probe_rfq_quote_then_cancel_picks_highest_bid_never_accepts() -> None:
    reset_probe_rate_limit()
    ticker = "KXMVECROSSCATEGORY-S2026UEQJPZ5L7HPP5Y6O-PSPHSHSCH"
    clock = FakeClock()
    quotes = [
        {"id": "q-low", "rfq_id": "rfq-probe-001", "status": "open", "yes_bid_dollars": "0.4100"},
        {"id": "q-best", "rfq_id": "rfq-probe-001", "status": "open", "yes_bid_dollars": "0.4630"},
        {"id": "q-closed", "rfq_id": "rfq-probe-001", "status": "cancelled", "yes_bid_dollars": "0.9000"},
        {"id": "q-other", "rfq_id": "rfq-someone-else", "status": "open", "yes_bid_dollars": "0.9500"},
        {"id": "q-zero", "rfq_id": "rfq-probe-001", "status": "open", "yes_bid_dollars": "0.0000"},
    ]
    client = ProbeMockClient(quotes_by_call=[[], quotes])
    mono = MonoClock()
    out = probe_cashout_quote(
        ticker,
        166.66,
        allow_rfq_probe=True,
        client=client,
        poll_seconds=4.0,
        poll_interval=0.5,
        now_fn=clock.now,
        sleep_fn=clock.sleep,
        monotonic_fn=mono,
    )

    assert out["available"] is True
    assert out["source"] == "rfq_probe"
    assert out["bid_price"] == pytest.approx(0.4630)
    assert out["quote_id"] == "q-best"
    assert out["gross_proceeds_usd"] == pytest.approx(77.16358, abs=1e-6)
    assert out["fee_usd"] == pytest.approx(2.90058, abs=1e-6)
    assert out["net_proceeds_usd"] == pytest.approx(74.2630, abs=1e-6)
    assert out["rfq_available"] is True
    assert out["n_quotes"] == 2
    assert out["rfq_id"] == "rfq-probe-001"
    assert out["rfq_canceled"] is True
    assert out["quoted_at"].endswith("-08:00")

    methods = [(c[0], c[1]) for c in client.calls]
    assert methods[0] == ("POST", "/trade-api/v2/communications/rfqs")
    post_body = client.calls[0][2]
    assert post_body == {"market_ticker": ticker, "contracts_fp": "166.66", "rest_remainder": False}
    quote_gets = [p for m, p in methods if m == "GET" and "/communications/quotes" in p]
    assert len(quote_gets) == 2
    assert all("rfq_id=rfq-probe-001" in p and "rfq_creator_user_id=" in p for p in quote_gets)
    assert methods[-1] == ("DELETE", "/trade-api/v2/communications/rfqs/rfq-probe-001")
    assert [c[0] for c in client.write_calls] == ["POST", "DELETE"]
    _assert_never_accepted(client)


def test_probe_rfq_cancels_even_when_polling_raises() -> None:
    reset_probe_rate_limit()
    ticker = "KXMVECROSSCATEGORY-S2026TEST-POLLERR"
    client = ProbeMockClient(poll_raises=True)
    out = probe_cashout_quote(
        ticker, 50.0, allow_rfq_probe=True, client=client,
        now_fn=FakeClock().now, sleep_fn=FakeClock().sleep, monotonic_fn=MonoClock(),
    )
    assert out["available"] is False
    assert out["source"] == "rfq_probe"
    assert out["reason"].startswith("exception:")
    assert out["rfq_canceled"] is True
    assert [c[0] for c in client.write_calls] == ["POST", "DELETE"]
    assert client.write_calls[-1][1] == "/trade-api/v2/communications/rfqs/rfq-probe-001"
    _assert_never_accepted(client)


def test_probe_rfq_no_quotes_cancels_and_reports_unavailable() -> None:
    reset_probe_rate_limit()
    ticker = "KXMVECROSSCATEGORY-S2026TEST-NOQUOTES"
    clock = FakeClock()
    client = ProbeMockClient(quotes_by_call=[[]])
    out = probe_cashout_quote(
        ticker, 10.0, allow_rfq_probe=True, client=client,
        poll_seconds=1.0, poll_interval=0.5,
        now_fn=clock.now, sleep_fn=clock.sleep, monotonic_fn=MonoClock(),
    )
    assert out["available"] is False
    assert out["rfq_available"] is False
    assert out["n_quotes"] == 0
    assert out["rfq_canceled"] is True
    assert out["reason"] == "no_quotes"
    assert [c[0] for c in client.write_calls] == ["POST", "DELETE"]
    _assert_never_accepted(client)


def test_probe_rfq_rate_limits_back_to_back_same_ticker() -> None:
    reset_probe_rate_limit()
    ticker = "KXMVECROSSCATEGORY-S2026TEST-RATELIMIT"
    other = "KXMVECROSSCATEGORY-S2026TEST-OTHER"
    clock = FakeClock()
    mono = MonoClock()
    quotes = [[{"id": "q1", "rfq_id": "rfq-probe-001", "status": "open", "yes_bid_dollars": "0.4200"}]]
    client = ProbeMockClient(quotes_by_call=quotes)
    kw = dict(allow_rfq_probe=True, client=client, now_fn=clock.now, sleep_fn=clock.sleep, monotonic_fn=mono)

    first = probe_cashout_quote(ticker, 247.52, **kw)
    assert first["available"] is True
    assert first["net_proceeds_usd"] == pytest.approx(99.7376, abs=1e-6)
    n_posts = sum(1 for c in client.calls if c[0] == "POST")
    assert n_posts == 1

    mono.advance(5.0)  # inside the default 15s window
    second = probe_cashout_quote(ticker, 247.52, **kw)
    assert second["available"] is False
    assert second["reason"] == "rate_limited"
    assert second["source"] == "rfq_probe"
    assert sum(1 for c in client.calls if c[0] == "POST") == 1  # no new RFQ

    # A different ticker is not blocked by this ticker's limit.
    third = probe_cashout_quote(other, 10.0, **kw)
    assert third["reason"] != "rate_limited"
    assert sum(1 for c in client.calls if c[0] == "POST") == 2

    mono.advance(15.0)  # window elapsed for the original ticker
    fourth = probe_cashout_quote(ticker, 247.52, **kw)
    assert fourth["available"] is True
    assert sum(1 for c in client.calls if c[0] == "POST") == 3
    assert [c[0] for c in client.write_calls].count("DELETE") == 3
    _assert_never_accepted(client)
    reset_probe_rate_limit()



# ---------------------------------------------------------------------------------------------
# BP-91: live leg-ask snapshot on cash-outs (H26 sell/fair scoring)
# ---------------------------------------------------------------------------------------------
from urllib.parse import parse_qs, unquote, urlparse  # noqa: E402

from scripts.cashout_combo import snapshot_combo_leg_asks  # noqa: E402

COMBO = "KXMVECROSSCATEGORY-S2026TEST-LEGASKS"
LEG_A = "KXNBAPTS-26DEC28AAAA-A-10"   # YES side, open
LEG_B = "KXNHLTOTAL-26DEC28BBBB-10"  # NO side, open
LEG_C = "KXNFLGAME-26DEC28CCCC-CCC"  # YES side, settled YES (won)
LEG_D = "KXNBAPTS-26DEC28DDDD-D-30"   # NO side, settled YES (lost)

MARKETS = {
    COMBO: {
        "ticker": COMBO,
        "status": "active",
        "mve_selected_legs": [
            {"market_ticker": LEG_A, "side": "yes"},
            {"market_ticker": LEG_B, "side": "no"},
            {"market_ticker": LEG_C, "side": "yes"},
            {"market_ticker": LEG_D, "side": "no"},
        ],
    },
    # dollar-string fields
    LEG_A: {"ticker": LEG_A, "status": "active", "result": "",
            "yes_bid_dollars": "0.8800", "yes_ask_dollars": "0.9000",
            "no_bid_dollars": "0.1000", "no_ask_dollars": "0.1200"},
    # legacy integer-cent fields
    LEG_B: {"ticker": LEG_B, "status": "active", "result": "",
            "yes_bid": 5, "yes_ask": 7, "no_bid": 93, "no_ask": 95},
    LEG_C: {"ticker": LEG_C, "status": "settled", "result": "yes",
            "yes_bid_dollars": "0.0000", "yes_ask_dollars": "0.0000"},
    LEG_D: {"ticker": LEG_D, "status": "finalized", "result": "yes",
            "yes_bid_dollars": "0.0000", "yes_ask_dollars": "0.0000"},
}


class LegMarketMockClient(MockKalshiClient):
    """MockKalshiClient plus read-only market endpoints."""

    def __init__(self, *, markets=None, fail_markets=False, batch_supported=True, **kw) -> None:
        super().__init__(**kw)
        self.markets = dict(MARKETS if markets is None else markets)
        self.fail_markets = fail_markets
        self.batch_supported = batch_supported

    def req(self, method: str, path: str, body: Any = None) -> tuple[int, Any]:
        if method == "GET" and path.startswith("/trade-api/v2/markets"):
            self.calls.append((method, path, body))
            if self.fail_markets:
                raise RuntimeError("simulated market fetch failure")
            parsed = urlparse(path)
            if parsed.path == "/trade-api/v2/markets":
                if not self.batch_supported:
                    return (400, {"error": "batch unsupported"})
                tickers = parse_qs(parsed.query).get("tickers", [""])[0].split(",")
                return (200, {"markets": [self.markets[t] for t in tickers if t in self.markets]})
            t = unquote(parsed.path.rsplit("/", 1)[-1])
            if t in self.markets:
                return (200, {"market": self.markets[t]})
            return (404, {"error": "not found"})
        return super().req(method, path, body)


def test_snapshot_combo_leg_asks_open_and_settled_legs() -> None:
    clock = FakeClock()
    client = LegMarketMockClient()
    snap = snapshot_combo_leg_asks(client, COMBO, now_fn=clock.now)
    assert snap["live_leg_asks_ts_pt"].endswith("-08:00")
    assert "live_leg_asks_error" not in snap
    legs = {l["ticker"]: l for l in snap["live_legs"]}
    assert [l["ticker"] for l in snap["live_legs"]] == [LEG_A, LEG_B, LEG_C, LEG_D]

    a = legs[LEG_A]
    assert a["side"] == "yes" and a["settled"] is False
    assert a["side_ask"] == pytest.approx(0.90)
    assert a["side_bid"] == pytest.approx(0.88)
    assert a["leg_p_ask"] == pytest.approx(0.90)

    b = legs[LEG_B]
    assert b["side"] == "no"
    assert b["no_ask"] == pytest.approx(0.95)
    assert b["side_ask"] == pytest.approx(0.95)
    assert b["side_bid"] == pytest.approx(0.93)
    assert b["leg_p_ask"] == pytest.approx(0.95)

    c = legs[LEG_C]
    assert c["settled"] is True and c["result"] == "yes"
    assert c["leg_p_ask"] == 1.0 and c["leg_p_bid"] == 1.0

    d = legs[LEG_D]
    assert d["side"] == "no" and d["settled"] is True
    assert d["leg_p_ask"] == 0.0 and d["leg_p_bid"] == 0.0

    assert snap["live_leg_asks_complete"] is True
    assert snap["live_fair_yes_ask"] == pytest.approx(0.90 * 0.95 * 1.0 * 0.0)
    assert snap["live_fair_yes_bid"] == pytest.approx(0.0)
    assert client.write_calls == []
    assert all(c[0] == "GET" for c in client.calls)


def test_snapshot_fair_product_without_losing_leg_and_individual_fallback() -> None:
    markets = dict(MARKETS)
    markets[COMBO] = dict(MARKETS[COMBO], mve_selected_legs=MARKETS[COMBO]["mve_selected_legs"][:3])
    client = LegMarketMockClient(markets=markets, batch_supported=False)
    snap = snapshot_combo_leg_asks(client, COMBO)
    assert snap["live_leg_asks_complete"] is True
    assert snap["live_fair_yes_ask"] == pytest.approx(0.90 * 0.95)
    assert snap["live_fair_yes_bid"] == pytest.approx(0.88 * 0.93)
    # batch failed -> individual GETs used
    assert any(c[1] == f"/trade-api/v2/markets/{LEG_A}" for c in client.calls)
    assert client.write_calls == []


def test_snapshot_chunks_over_50_legs() -> None:
    legs = [{"market_ticker": f"KXLEG-{i}", "side": "yes"} for i in range(120)]
    markets = {COMBO: {"ticker": COMBO, "mve_selected_legs": legs}}
    for i in range(120):
        markets[f"KXLEG-{i}"] = {"ticker": f"KXLEG-{i}", "status": "active", "yes_ask_dollars": "0.9900",
                                "yes_bid_dollars": "0.9800"}
    client = LegMarketMockClient(markets=markets)
    snap = snapshot_combo_leg_asks(client, COMBO)
    assert len(snap["live_legs"]) == 120
    assert snap["live_leg_asks_complete"] is True
    assert snap["live_fair_yes_ask"] == pytest.approx(0.99 ** 120)
    batch_calls = [c for c in client.calls if c[1].startswith("/trade-api/v2/markets?")]
    assert len(batch_calls) == 3


def _live_cashout_kwargs(tmp_path: Path, clock: FakeClock) -> dict[str, Any]:
    return dict(
        min_yes_bid=0.30,
        idempotency_key="legasks-1",
        state_path=tmp_path / "state.json",
        log_path=tmp_path / "audit.jsonl",
        dry_run=False,
        live=True,
        now_fn=clock.now,
        sleep_fn=clock.sleep,
    )


def _legasks_live_client(cls=LegMarketMockClient, **kw):
    clock = FakeClock()
    now_iso = clock.now().isoformat().replace("+00:00", "Z")
    markets = dict(MARKETS)
    markets[COMBO] = dict(MARKETS[COMBO], mve_selected_legs=MARKETS[COMBO]["mve_selected_legs"][:3])
    client = cls(
        markets=markets,
        positions=[{"ticker": COMBO, "position_fp": "100.00"}],
        quotes_by_call=[[{"id": "q-best", "rfq_id": "rfq-mock-001", "status": "open",
                          "yes_bid_dollars": "0.8200", "updated_ts": now_iso,
                          "creator_user_id": "maker-bbb"}]],
        fills_after_accept=[{"fill_id": "f1", "order_id": "o1", "action": "sell", "side": "no",
                             "count_fp": "100.00", "yes_price_dollars": "0.8200",
                             "no_price_dollars": "0.1800", "fee_cost": "1.033200"}],
        **kw,
    )
    return client, clock


def test_cashout_audit_row_includes_live_leg_asks(tmp_path: Path) -> None:
    client, clock = _legasks_live_client()
    res = cashout_combo(COMBO, client=client, **_live_cashout_kwargs(tmp_path, clock))
    assert res.decision == "executed" and res.executed is True
    fair = 0.90 * 0.95
    assert res.live_leg_asks_complete is True
    assert res.live_fair_yes_ask == pytest.approx(fair)
    assert res.sell_over_fair == pytest.approx(round(0.82 / fair, 6))
    assert len(res.live_legs) == 3
    d = res.to_dict()
    assert d["sell_over_fair"] == pytest.approx(round(0.82 / fair, 6))
    assert len(d["live_legs"]) == 3

    rows = [json.loads(l) for l in (tmp_path / "audit.jsonl").read_text().splitlines() if l.strip()]
    assert len(rows) == 1
    row = rows[0]
    assert row["event"] == "combo_cashout"
    assert len(row["live_legs"]) == 3
    assert row["live_fair_yes_ask"] == pytest.approx(fair)
    assert row["live_fair_yes_bid"] == pytest.approx(0.88 * 0.93)
    assert row["sell_over_fair"] == pytest.approx(round(0.82 / fair, 6))
    assert row["live_leg_asks_complete"] is True
    assert row["live_leg_asks_ts_pt"].endswith("-08:00")
    # snapshot taken before accept, read-only
    paths = [(c[0], c[1]) for c in client.calls]
    acc_idx = next(i for i, c in enumerate(paths) if c[0] == "PUT")
    leg_idx = next(i for i, c in enumerate(paths) if c[1] == f"/trade-api/v2/markets/{COMBO}")
    assert leg_idx < acc_idx


def test_cashout_market_snapshot_failure_does_not_abort(tmp_path: Path) -> None:
    client, clock = _legasks_live_client(fail_markets=True)
    res = cashout_combo(COMBO, client=client, **_live_cashout_kwargs(tmp_path, clock))
    assert res.decision == "executed" and res.executed is True
    assert res.net_proceeds > 0
    assert res.live_leg_asks_complete is False
    assert res.live_fair_yes_ask is None
    assert res.sell_over_fair is None
    assert res.live_leg_asks_error and "combo_fetch_error" in res.live_leg_asks_error
    rows = [json.loads(l) for l in (tmp_path / "audit.jsonl").read_text().splitlines() if l.strip()]
    assert len(rows) == 1
    assert rows[0]["live_legs"] == []
    assert rows[0]["live_fair_yes_ask"] is None
    assert rows[0]["sell_over_fair"] is None
    assert "combo_fetch_error" in rows[0]["live_leg_asks_error"]


def test_cashout_mock_without_market_endpoints_still_executes(tmp_path: Path) -> None:
    # Plain MockKalshiClient returns 404 for /markets -> snapshot records error, cash-out unaffected.
    client, clock = _legasks_live_client()
    plain = MockKalshiClient(positions=client.positions, quotes_by_call=client.quotes_by_call,
                             fills_after_accept=client.fills_after_accept)
    client = plain
    res = cashout_combo(COMBO, client=client, **_live_cashout_kwargs(tmp_path, clock))
    assert res.decision == "executed"
    assert res.live_leg_asks_error


def test_dry_run_snapshot_is_read_only_and_defaults_intact(tmp_path: Path) -> None:
    client = LegMarketMockClient(positions=[{"ticker": COMBO, "position_fp": "10.00"}])
    res = cashout_combo(COMBO, client=client, state_path=tmp_path / "s.json", log_path=tmp_path / "a.jsonl")
    assert res.dry_run is True and res.decision == "dry_run_ready"
    assert client.write_calls == [] and res.writes == []
    assert len(res.live_legs) == 4
    assert res.sell_over_fair is None  # no sell price on a dry run
    assert not (tmp_path / "a.jsonl").exists()


def test_probe_include_leg_asks_optional() -> None:
    from scripts.cashout_combo import probe_cashout_quote

    client = LegMarketMockClient()
    base = probe_cashout_quote(COMBO, 10.0, client=client)
    assert "live_legs" not in base
    assert [c[0] for c in client.calls] == ["GET"]
    client2 = LegMarketMockClient()
    with_legs = probe_cashout_quote(COMBO, 10.0, client=client2, include_leg_asks=True)
    assert len(with_legs["live_legs"]) == 4
    assert client2.write_calls == []
