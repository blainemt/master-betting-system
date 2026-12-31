"""Unit tests for scripts/kalshi_readonly_listener.py (dummy keys only, never real keys)."""
import base64
import gzip
import importlib.util
import json
import os
import sys
import time

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("krl", os.path.join(ROOT, "scripts", "kalshi_readonly_listener.py"))
krl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(krl)


def dummy_env(fmt="der_b64"):
    k = Ed25519PrivateKey.generate()
    if fmt == "der_b64":
        raw = base64.b64encode(k.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                               serialization.NoEncryption())).decode()
    elif fmt == "pem":
        raw = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                              serialization.NoEncryption()).decode()
    else:
        raw = base64.b64encode(k.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                               serialization.NoEncryption())).decode()
    return k, {"KALSHI_READONLY_API_KEY_ID": "dummy-readonly-id", "KALSHI_READONLY_PRIVATE_KEY": raw}


@pytest.mark.parametrize("fmt", ["der_b64", "pem", "raw_b64"])
def test_signing_matches_ed25519_verify(fmt):
    k, env = dummy_env(fmt)
    kid, key = krl.load_readonly_credentials(env)
    assert kid == "dummy-readonly-id"
    ts = "1700000000123"
    sig = krl.sign(key, ts, "GET", "/trade-api/ws/v2")
    k.public_key().verify(base64.b64decode(sig), (ts + "GET" + "/trade-api/ws/v2").encode())
    # query string must be stripped before signing
    sig2 = krl.sign(key, ts, "GET", "/trade-api/v2/markets?limit=5")
    k.public_key().verify(base64.b64decode(sig2), (ts + "GET" + "/trade-api/v2/markets").encode())


def test_guard_refuses_trading_key_request():
    _, env = dummy_env()
    env["KALSHI_LISTENER_KEY_ENV"] = "KALSHI_PRIVATE_KEY"
    with pytest.raises(krl.GuardError):
        krl.load_readonly_credentials(env)
    _, env = dummy_env()
    env["KALSHI_LISTENER_USE_TRADING_KEY"] = "1"
    with pytest.raises(krl.GuardError):
        krl.load_readonly_credentials(env)


def test_guard_refuses_when_readonly_is_trading_key():
    _, env = dummy_env()
    env["KALSHI_API_KEY_ID"] = env["KALSHI_READONLY_API_KEY_ID"]
    with pytest.raises(krl.GuardError):
        krl.load_readonly_credentials(env)


def test_guard_refuses_missing_readonly():
    with pytest.raises(krl.GuardError):
        krl.load_readonly_credentials({"KALSHI_API_KEY_ID": "x", "KALSHI_PRIVATE_KEY": "y"})


def test_source_never_reads_trading_private_key():
    src = open(os.path.join(ROOT, "scripts", "kalshi_readonly_listener.py")).read()
    assert 'env.get("KALSHI_PRIVATE_KEY"' not in src
    assert 'environ["KALSHI_PRIVATE_KEY"]' not in src
    assert 'environ.get("KALSHI_PRIVATE_KEY"' not in src


def test_rest_refuses_non_get():
    c = krl.RestClient("id", None)
    for m in ("POST", "PUT", "DELETE", "PATCH"):
        with pytest.raises(krl.GuardError):
            c.request(m, "/trade-api/v2/communications/rfqs")


SPORTS = {"KXNBAGAME", "KXNBAPTS", "KXNFLGAME", "KXMLBGAME", "KXNHLGAME"}


def test_parse_ticker_filters_and_halves_volume():
    d = {"type": "ticker", "msg": {"market_ticker": "KXNBAGAME-26DEC30LALBOS-LAL", "price_dollars": "0.6000",
                                   "yes_bid_dollars": "0.5900", "yes_ask_dollars": "0.6100",
                                   "volume_fp": "100.00", "open_interest_fp": "40.00",
                                   "yes_bid_size_fp": "10.00", "yes_ask_size_fp": "5.00", "ts_ms": 1}}
    r = krl.parse_ticker_msg(d, SPORTS)
    assert r["spread"] == 0.02 and r["volume"] == 50.0 and r["open_interest"] == 20.0 and r["sport"] == "NBA"
    d["msg"]["market_ticker"] = "KXBTC15M-26DEC300300-00"
    assert krl.parse_ticker_msg(d, SPORTS) is None


def test_rfq_create_delete_matching():
    idx = krl.OrderedDict()
    created = {"type": "rfq_created", "msg": {"id": "r1", "market_ticker": "KXMVECROSSCATEGORY-X-Y",
               "mve_selected_legs": [{"market_ticker": "KXNBAGAME-26DEC30LALBOS-LAL", "side": "yes"},
                                     {"market_ticker": "KXNFLGAME-26DEC31BALCIN-CIN", "side": "yes"}]}}
    r = krl.parse_rfq_msg(created, SPORTS, idx)
    assert r["n_legs"] == 2 and r["core_legs"] == 2 and r["leg_sports"] == "NBA,NFL"
    assert r["type"] == "c" and r["legs"] == "KXNBAGAME-26DEC30LALBOS-LAL,KXNFLGAME-26DEC31BALCIN-CIN"
    crypto = {"type": "rfq_created", "msg": {"id": "r2", "market_ticker": "KXMVECROSSCATEGORY-X-Z",
              "mve_selected_legs": [{"market_ticker": "KXBTC15M-26DEC300300-00", "side": "no"}]}}
    assert krl.parse_rfq_msg(crypto, SPORTS, idx) is None
    assert krl.parse_rfq_msg({"type": "rfq_deleted", "msg": {"id": "r2"}}, SPORTS, idx) is None
    dele = krl.parse_rfq_msg({"type": "rfq_deleted", "msg": {"id": "r1", "deleted_ts": "x"}}, SPORTS, idx)
    assert dele["rfq_id"] == "r1" and dele["lifetime_ms_obs"] >= 0 and dele["type"] == "d"


def test_mixed_sports_rfq_kept_if_all_legs_sports():
    idx = krl.OrderedDict()
    m = {"type": "rfq_created", "msg": {"id": "r3", "market_ticker": "KXMVECROSSCATEGORY-X",
         "mve_selected_legs": [{"market_ticker": "KXNHLGAME-26DEC30A-B", "side": "yes"},
                               {"market_ticker": "KXEPLGAME-26DEC30C-D", "side": "no"}]}}
    assert krl.parse_rfq_msg(m, SPORTS | {"KXEPLGAME"}, idx) is not None
    assert krl.parse_rfq_msg(m, SPORTS, krl.OrderedDict()) is None


def test_orderbook_top():
    b = krl.Book()
    b.apply_snapshot({"yes_dollars_fp": [["0.0800", "300.00"], ["0.2200", "333.00"]],
                      "no_dollars_fp": [["0.5400", "20.00"], ["0.5600", "146.00"]]})
    t = b.top()
    assert t["yes_bid"] == 0.22 and t["yes_ask"] == 0.44 and t["spread"] == 0.22
    b.apply_delta({"side": "no", "price_dollars": "0.5600", "delta_fp": "-146.00"})
    assert b.top()["yes_ask"] == 0.46
    b.apply_delta({"side": "yes", "price_dollars": "0.2300", "delta_fp": "5"})
    assert b.top()["yes_bid"] == 0.23


def test_snapshot_row_fields():
    m = {"ticker": "KXNCAAMBSPREAD-26DEC30GBOAK-OAK25", "event_ticker": "KXNCAAMBSPREAD-26DEC30GBOAK",
         "yes_bid_dollars": "0.0100", "yes_ask_dollars": "0.0300", "no_bid_dollars": "0.9700",
         "no_ask_dollars": "0.9900", "volume_fp": "0.00", "open_interest_fp": "0.00", "status": "active"}
    r = krl.snapshot_row(m, 1)
    assert r["sport"] == "NCAAB" and r["spread"] == 0.02 and r["volume"] == 0.0 and r["open_interest"] == 0.0


def test_writer_partitions_and_disk_pause(tmp_path):
    w = krl.BronzeWriter(base=str(tmp_path), min_free_bytes=0)
    w.write("ticker", {"a": 1})
    w.flush(force=True)
    w.close()
    files = [os.path.join(dp, f) for dp, _, fs in os.walk(tmp_path) for f in fs]
    assert len(files) == 1 and "stream=ticker/date=" in files[0] and "/hour=" in files[0]
    if files[0].endswith(".zst"):
        import subprocess
        out = subprocess.run(["zstd", "-dc", files[0]], stdout=subprocess.PIPE, check=True).stdout
        assert json.loads(out.splitlines()[0]) == {"a": 1}
    else:
        with gzip.open(files[0], "rt") as f:
            assert json.loads(f.readline()) == {"a": 1}
    w2 = krl.BronzeWriter(base=str(tmp_path / "p"), min_free_bytes=10**18)
    w2.check_disk()
    assert w2.paused
    w2.write("ticker", {"a": 2})
    w2.flush(force=True)
    assert w2.rows_dropped["ticker"] == 1


def test_retention_removes_old(tmp_path):
    old = tmp_path / "stream=ticker" / "date=2020-01-01" / "hour=00"
    old.mkdir(parents=True)
    (old / "part.jsonl.gz").write_bytes(b"x")
    w = krl.BronzeWriter(base=str(tmp_path), retention_days=7)
    assert w.retention() == 1
    assert not old.exists()


def make_listener(tmp_path, monkeypatch, orderbook_max=2):
    from types import SimpleNamespace
    _, env = dummy_env()
    k, _ = krl.load_readonly_credentials(env), None
    monkeypatch.setattr(krl, "load_readonly_credentials", lambda: k)
    args = SimpleNamespace(lake_dir=str(tmp_path / "lake"), max_gb=1, retention_days=7, min_free_gb=0,
                           rest_interval=0, rfq_index_ttl_min=10, orderbook_max=orderbook_max,
                           max_rss_mb=250, horizon_hours=72, snapshot_sec=300)
    monkeypatch.setattr(krl, "RUN_DIR", str(tmp_path))
    l = krl.Listener(args)
    l.sports_series = set(SPORTS)
    return l


def rfq_event(i, typ="rfq_created"):
    return {"type": typ, "msg": {"id": "r%d" % i, "market_ticker": "KXNBAGAME-26DEC30LALBOS-LAL"}}


def test_rfq_index_cap_and_expiry(tmp_path, monkeypatch):
    l = make_listener(tmp_path, monkeypatch)
    monkeypatch.setattr(krl, "RFQ_INDEX_MAX", 3)
    for i in range(5):
        l.handle_ws(rfq_event(i))
    assert list(l.rfq_index) == ["r2", "r3", "r4"]
    l.rfq_index["r2"] -= 11 * 60 * 1000
    l.prune_rfq_index()
    assert list(l.rfq_index) == ["r3", "r4"]
    l.handle_ws(rfq_event(3, "rfq_deleted"))
    assert list(l.rfq_index) == ["r4"]


def test_concurrent_rfq_pruning_does_not_raise(tmp_path, monkeypatch):
    import threading
    l = make_listener(tmp_path, monkeypatch)
    l.writer.paused = True
    monkeypatch.setattr(krl, "RFQ_INDEX_MAX", 100)
    stop = threading.Event()

    def producer():
        i = 0
        while not stop.is_set():
            l.handle_ws(rfq_event(i))
            if i >= 2:
                l.handle_ws(rfq_event(i - 2, "rfq_deleted"))
            i += 1

    th = threading.Thread(target=producer)
    th.start()
    try:
        end = time.time() + 0.5
        while time.time() < end:
            l.prune_rfq_index()
    finally:
        stop.set()
        th.join()
    assert len(l.rfq_index) <= 100


def book_event(t):
    return {"type": "orderbook_snapshot", "msg": {"market_ticker": t,
            "yes_dollars_fp": [["0.20", "10"]], "no_dollars_fp": [["0.70", "10"]]}}


def test_settled_markets_dropped_and_unsubscribed(tmp_path, monkeypatch):
    import asyncio
    l = make_listener(tmp_path, monkeypatch)
    a = "KXNBAGAME-26DEC30LALBOS-LAL"
    b = "KXNBAGAME-26DEC30LALBOS-BOS"
    c = "KXNBAGAME-26DEC31NYKMIA-NYK"
    l.universe = {a: (1, .2, .3), b: (1, .2, .3)}
    l.ob_markets = [a, b]
    l.ob_subscribed = {a, b}
    l.ob_sid = 5
    l.cmd_id = 10
    l.handle_ws(book_event(a))
    l.handle_ws(book_event(b))
    l.handle_ws({"type": "market_lifecycle_v2", "msg": {"market_ticker": a, "event_type": "settled"}})
    assert a not in l.books and a not in l.ob_last_top and a not in l.universe and a not in l.ob_markets
    l.handle_ws(book_event(a))  # late message must not recreate the book
    assert a not in l.books
    l.ob_markets.append(c)

    sent = []
    class WS:
        async def send(self, raw):
            sent.append(json.loads(raw))
    asyncio.run(l.sync_orderbook_subscription(WS()))
    assert sent[0]["params"]["action"] == "delete_markets"
    assert sent[0]["params"]["market_tickers"] == [a]
    assert sent[1]["params"]["action"] == "add_markets"
    assert l.ob_subscribed == {b, c}
    l.handle_ws(book_event(c))
    assert set(l.books) == {b, c}


def test_universe_refresh_drops_markets_no_longer_open(tmp_path, monkeypatch):
    l = make_listener(tmp_path, monkeypatch)
    a = "KXNBAGAME-26DEC30LALBOS-LAL"
    b = "KXNBAGAME-26DEC30LALBOS-BOS"
    l.ob_markets = [a, b]
    l.ob_subscribed = {a, b}
    l.handle_ws(book_event(a))
    l.handle_ws(book_event(b))
    monkeypatch.setattr(l, "prewarm_tickers", lambda: set())

    class Rest:
        def get(self, path, params=None):
            return 200, {"markets": [{"ticker": b, "event_ticker": b.rsplit("-", 1)[0],
                                      "status": "active"}], "cursor": ""}
    l.rest = Rest()
    assert l.refresh_universe()
    assert set(l.universe) == {b}
    assert a not in l.books and a not in l.ob_last_top
    assert a in l.ob_pending_delete


def test_reconnect_clears_connection_state(tmp_path, monkeypatch):
    import asyncio
    l = make_listener(tmp_path, monkeypatch)
    a = "KXNBAGAME-26DEC30LALBOS-LAL"
    l.ob_subscribed = {a}
    l.ob_sid = 1
    l.ob_pending_initial = [a]
    l.ob_pending_delete.add(a)
    l.last_seq[1] = 10
    l.handle_ws(book_event(a))
    l.handle_ws(rfq_event(1))
    l.cleanup_ws_state()
    assert not l.books and not l.ob_last_top and not l.ob_subscribed
    assert not l.ob_pending_initial and not l.ob_pending_delete and not l.last_seq
    assert l.ob_sid is None and not l.ws_connected
    assert "r1" in l.rfq_index  # recent RFQs can still be matched to deletions after reconnect

    calls = []
    async def fail_session(ws):
        l.books[a] = krl.Book()
        l.ob_last_top[a] = ()
        calls.append(1)
        if len(calls) >= 2:
            l.stop = True
        raise ConnectionError("dropped")

    class Conn:
        def __init__(self, *args, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): return False

    import websockets
    monkeypatch.setattr(websockets, "connect", Conn)
    monkeypatch.setattr(l, "ws_session", fail_session)
    async def no_sleep(_): return None
    monkeypatch.setattr(krl.asyncio, "sleep", no_sleep)
    asyncio.run(l.ws_loop())
    assert len(calls) == 2 and not l.books and not l.ob_last_top


def test_writer_buffer_bounded_and_chunked(tmp_path, monkeypatch):
    import subprocess
    monkeypatch.setattr(krl, "WRITER_CHUNK_BYTES", 100)
    monkeypatch.setattr(krl, "WRITER_HARD_LIMIT_BYTES", 300)
    w = krl.BronzeWriter(base=str(tmp_path), min_free_bytes=0)
    for i in range(100):
        w.write("ticker", {"i": i, "pad": "x" * 20})
    assert 0 < w.buffered_bytes <= 300
    assert w.rows_dropped["ticker"] > 0
    expected = 100 - w.rows_dropped["ticker"]
    w.flush(force=True)
    w.close()
    assert w.buffered_bytes == 0
    path = next(tmp_path.rglob("part-*"))
    if path.suffix == ".zst":
        out = subprocess.run(["zstd", "-dc", str(path)], stdout=subprocess.PIPE, check=True).stdout.decode()
    else:
        out = gzip.open(path, "rt").read()
    assert [json.loads(x)["i"] for x in out.splitlines()] == list(range(expected))


def test_rss_limit_requests_clean_stop(tmp_path, monkeypatch):
    l = make_listener(tmp_path, monkeypatch)
    timers = []
    class Timer:
        daemon = False
        def __init__(self, delay, fn): timers.append(self)
        def start(self): pass
    monkeypatch.setattr(krl.threading, "Timer", Timer)
    monkeypatch.setattr(krl, "rss_mb", lambda: 249.0)
    assert not l.check_rss() and not l.stop
    monkeypatch.setattr(krl, "rss_mb", lambda: 250.0)
    assert l.check_rss() and l.stop and l.rss_restart
    assert len(timers) == 1
    assert krl.RSS_RESTART_EXIT == 75
