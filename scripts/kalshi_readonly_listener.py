#!/usr/bin/env python3
"""Always-on, strictly read-only Kalshi sports market listener (Kalshi Market Scout, KMS-15).

What it does
- Websocket (authenticated with the READ-ONLY key) subscriptions:
    communications  -> rfq_created / rfq_deleted / rfq_batch_* (all users' RFQs), quote_* (only quotes on
                       RFQs this account created; Kalshi does not publish other makers' quotes)
    ticker          -> all-market price/volume/OI/top-size updates, filtered client-side to sports
    trade           -> all public trades, filtered client-side to sports
    market_lifecycle_v2 -> market state changes, filtered client-side to sports
    orderbook_delta -> conflated (1 s) deltas for a bounded set of core-sport markets; a local book is
                       kept and a compact top-of-book + depth record is written when the top changes
- REST (GET only) snapshot of the sports universe every few minutes: bid/ask/spread, sizes, volume,
  open interest, last price, for leg_policy_v2 liquidity_preference and the prewarm pool.
- Polling fallback: if the websocket is down, polls GET /markets per universe series and
  GET /communications/rfqs.

Safety
- Uses ONLY KALSHI_READONLY_API_KEY_ID / KALSHI_READONLY_PRIVATE_KEY. Refuses to start if asked to use
  the trading key (KALSHI_API_KEY_ID / KALSHI_PRIVATE_KEY), and refuses if the read-only key id equals
  the trading key id.
- HTTP is GET-only (guard raises on any other method). Websocket sends only subscribe /
  update_subscription / unsubscribe / list_subscriptions.
- Never writes any project DB. Output goes only to the bronze lake directory below.
- Never logs secrets.

Output (bronze lake, Hive-style partitions, UTC date/hour):
  data/lake/layer=bronze/source=kalshi_listener/stream=<stream>/date=YYYY-MM-DD/hour=HH/part-<HHMMSS>-<pid>.jsonl.gz
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import ctypes
import datetime as dt
import fcntl
import gc
import gzip
import json
import os
import re
import shutil
import threading
import subprocess
import signal
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, OrderedDict, defaultdict

ROOT = os.environ.get("KMS_LISTENER_ROOT", "/workspace/master-betting")
LAKE_DIR = os.path.join(ROOT, "data", "lake", "layer=bronze", "source=kalshi_listener")
RUN_DIR = os.path.join(ROOT, "data", "logs", "kalshi_readonly_listener")  # gitignored runtime dir
PREWARM_POOL = os.path.join(ROOT, "data", "prewarm_pool", "latest_pool.json")

REST_BASE = "https://api.elections.kalshi.com"
WS_URLS = ["wss://api.elections.kalshi.com/trade-api/ws/v2",
           "wss://external-api-ws.kalshi.com/trade-api/ws/v2"]
WS_SIGN_PATH = "/trade-api/ws/v2"

READONLY_ID_ENV = "KALSHI_READONLY_API_KEY_ID"
READONLY_KEY_ENV = "KALSHI_READONLY_PRIVATE_KEY"
TRADING_ENVS = ("KALSHI_API_KEY_ID", "KALSHI_PRIVATE_KEY")

# Core sports used by leg_policy_v2 / prewarm pool (prewarm_pool.series_sport prefixes).
CORE_PREFIXES = ("KXNBA", "KXNHL", "KXNFL", "KXNCAAMB", "KXNCAAB", "KXNCAAF", "KXMLB")
# Other sports prefixes counted as "sports" for RFQ/ticker filtering (series category=Sports).
OTHER_SPORT_PREFIXES = ("KXWNBA", "KXEPL", "KXMLS", "KXUCL", "KXUEL", "KXLALIGA", "KXSERIEA", "KXBUNDES",
                        "KXLIGUE1", "KXATP", "KXWTA", "KXITF", "KXUFC", "KXMMA", "KXBOX", "KXPGA",
                        "KXNCAAWB", "KXNCAAW", "KXSOCCER", "KXFIFA", "KXNHL", "KXEFLCHAMPIONSHIP")
SPORT_TAGS_EXCLUDE = set()

DATE_TOKEN = re.compile(r"-\d{2}(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\d{2}")
WS_ALLOWED_CMDS = {"subscribe", "unsubscribe", "update_subscription", "list_subscriptions"}


RFQ_INDEX_MAX = 60000
CLOSED_MARKETS_MAX = 10000
WRITER_EARLY_FLUSH_BYTES = 4 * 1024**2
WRITER_HARD_LIMIT_BYTES = 32 * 1024**2
WRITER_CHUNK_BYTES = 2 * 1024**2
RSS_RESTART_EXIT = 75
CLOSED_EVENTS = {"determined", "settled"}

try:
    _LIBC = ctypes.CDLL("libc.so.6")
except OSError:
    _LIBC = None


def configure_allocator():
    """Limit glibc per-thread arenas and return large temporary buffers to the OS."""
    if _LIBC is None:
        return
    try:
        _LIBC.mallopt(-8, 2)            # M_ARENA_MAX
        _LIBC.mallopt(-3, 512 * 1024)   # M_MMAP_THRESHOLD; fixed value disables upward adaptation
        _LIBC.mallopt(-1, 2 * 1024**2)  # M_TRIM_THRESHOLD
    except Exception:
        pass


def release_memory(collect=True):
    if collect:
        gc.collect()
    if _LIBC is not None:
        try:
            _LIBC.malloc_trim(0)
        except Exception:
            pass


class _MallInfo2(ctypes.Structure):
    _fields_ = [(n, ctypes.c_size_t) for n in (
        "arena", "ordblks", "smblks", "hblks", "hblks2", "usmblks",
        "fsmblks", "uordblks", "fordblks", "keepcost")]


def allocator_stats():
    """glibc allocator usage, to distinguish live allocations from retained memory."""
    if _LIBC is None or not hasattr(_LIBC, "mallinfo2"):
        return {}
    try:
        _LIBC.mallinfo2.restype = _MallInfo2
        mi = _LIBC.mallinfo2()
        return {"used_mb": round((mi.uordblks + mi.hblks2) / 1024**2, 1),
                "free_retained_mb": round(mi.fordblks / 1024**2, 1)}
    except Exception:
        return {}


class GuardError(RuntimeError):
    pass


# ----------------------------------------------------------------------------- credentials
def load_readonly_credentials(env=None):
    """Return (key_id, private_key). Refuses trading-key usage. Never logs values."""
    env = os.environ if env is None else env
    for name in ("KALSHI_LISTENER_KEY_ENV", "KALSHI_KEY_ENV", "KALSHI_LISTENER_USE_TRADING_KEY"):
        v = (env.get(name) or "").strip()
        if v and (v in TRADING_ENVS or v.lower() in ("1", "true", "yes", "trading")):
            raise GuardError("refusing to start: %s asks for the trading key; listener is read-only-key only" % name)
    kid = (env.get(READONLY_ID_ENV) or "").strip()
    raw = (env.get(READONLY_KEY_ENV) or "").strip()
    if not kid or not raw:
        raise GuardError("refusing to start: %s / %s not set" % (READONLY_ID_ENV, READONLY_KEY_ENV))
    trading_id = (env.get(TRADING_ENVS[0]) or "").strip()
    if trading_id and trading_id == kid:
        raise GuardError("refusing to start: read-only key id equals the trading key id")
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    data = raw.encode()
    try:
        if b"-----BEGIN" in data:
            key = serialization.load_pem_private_key(data.replace(b"\\n", b"\n"), password=None)
        else:
            der = base64.b64decode(data)
            if b"-----BEGIN" in der:
                key = serialization.load_pem_private_key(der, password=None)
            else:
                try:
                    key = serialization.load_der_private_key(der, password=None)
                except Exception:
                    key = Ed25519PrivateKey.from_private_bytes(der[:32]) if len(der) in (32, 64) else None
    except Exception:
        raise GuardError("could not load read-only private key (format not recognised)")
    if not isinstance(key, Ed25519PrivateKey):
        raise GuardError("read-only private key is not Ed25519")
    return kid, key


def sign(key, ts_ms: str, method: str, path: str) -> str:
    """Ed25519 signature of timestamp_ms + METHOD + path (no query), base64. No PSS."""
    path = path.split("?", 1)[0]
    return base64.b64encode(key.sign((str(ts_ms) + method.upper() + path).encode())).decode()


def auth_headers(kid, key, method, path):
    ts = str(int(time.time() * 1000))
    return {"KALSHI-ACCESS-KEY": kid,
            "KALSHI-ACCESS-SIGNATURE": sign(key, ts, method, path),
            "KALSHI-ACCESS-TIMESTAMP": ts}


# ----------------------------------------------------------------------------- REST (GET only)
class RestClient:
    def __init__(self, kid, key, min_interval=0.15):
        self.kid, self.key = kid, key
        self.min_interval = min_interval
        self._last = 0.0
        self.calls = 0
        self.errors = 0
        self.status_counts = Counter()

    def request(self, method, path, params=None):
        if method.upper() != "GET":
            raise GuardError("read-only listener: HTTP %s refused" % method)
        if not path.startswith("/trade-api/v2/"):
            raise GuardError("unexpected path")
        wait = self.min_interval - (time.time() - self._last)
        if wait > 0:
            time.sleep(wait)
        backoff = 1.0
        for attempt in range(6):
            self._last = time.time()
            headers = auth_headers(self.kid, self.key, "GET", path)
            headers["Accept"] = "application/json"
            url = REST_BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
            req = urllib.request.Request(url, headers=headers, method="GET")
            self.calls += 1
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    self.status_counts[r.status] += 1
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                self.status_counts[e.code] += 1
                if e.code in (429, 500, 502, 503, 504):
                    time.sleep(backoff)
                    backoff = min(backoff * 2, 30)
                    continue
                try:
                    body = e.read()[:300].decode(errors="replace")
                except Exception:
                    body = ""
                return e.code, {"error": body}
            except Exception as e:  # network / SSL
                self.errors += 1
                self.status_counts[type(e).__name__] += 1
                time.sleep(backoff)
                backoff = min(backoff * 2, 30)
        self.errors += 1
        return 0, {"error": "retries exhausted"}

    def get(self, path, params=None):
        return self.request("GET", path, params)


# ----------------------------------------------------------------------------- helpers
def fnum(x):
    if x is None or x == "":
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def series_of(ticker: str) -> str:
    return (ticker or "").split("-", 1)[0]


def sport_of_series(series: str):
    s = (series or "").upper()
    if s.startswith("KXNCAAF"):
        return "NCAAF"
    if s.startswith(("KXNCAAMB", "KXNCAAB")) and not s.startswith("KXNCAAW"):
        return "NCAAB"
    for p, n in (("KXNBA", "NBA"), ("KXNHL", "NHL"), ("KXNFL", "NFL"), ("KXMLB", "MLB")):
        if s.startswith(p):
            return n
    return None


def utc_now_iso():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def rss_mb():
    try:
        with open("/proc/self/status") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return round(int(line.split()[1]) / 1024, 1)
    except Exception:
        pass
    return None


def parse_iso(s):
    if not s:
        return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


# ----------------------------------------------------------------------------- writer
def zstd_compress(data: bytes, level=12) -> bytes:
    """Compress one chunk with the zstd CLI (one frame per flush; concatenated frames stay readable)."""
    p = subprocess.run(["zstd", "-q", "-%d" % level, "-c"], input=data, stdout=subprocess.PIPE,
                       stderr=subprocess.DEVNULL, check=True)
    return p.stdout


HAS_ZSTD = shutil.which("zstd") is not None


class BronzeWriter:
    """Hourly-partitioned gzip JSONL writer with rotation, retention and disk-free guard."""

    def __init__(self, base=LAKE_DIR, max_total_bytes=3 * 1024**3, retention_days=7,
                 min_free_bytes=6 * 1024**3, rotate_bytes=256 * 1024**2, flush_sec=10.0):
        self.base = base
        self.max_total_bytes = max_total_bytes
        self.retention_days = retention_days
        self.min_free_bytes = min_free_bytes
        self.rotate_bytes = rotate_bytes
        self.flush_sec = flush_sec
        self.buffers = defaultdict(list)   # stream -> list[str]
        self.files = {}                    # stream -> (hour_key, path, gz, raw_bytes)
        self.bytes_written = 0             # compressed bytes (approx, via file size deltas)
        self.rows_written = Counter()
        self.rows_dropped = Counter()
        self.paused = False
        self.paused_since = None
        self.last_flush = time.time()
        self.errors = 0
        os.makedirs(base, exist_ok=True)
        self.lock = threading.Lock()
        self.flush_lock = threading.Lock()
        self.buffered_bytes = 0

    def write(self, stream, rec):
        if self.paused:
            self.rows_dropped[stream] += 1
            return
        line = json.dumps(rec, separators=(",", ":")).encode() + b"\n"
        with self.lock:
            if self.buffered_bytes + len(line) > WRITER_HARD_LIMIT_BYTES:
                self.rows_dropped[stream] += 1
                return
            self.buffers[stream].append(line)
            self.buffered_bytes += len(line)

    def _hour_key(self, t=None):
        d = dt.datetime.fromtimestamp(t or time.time(), dt.timezone.utc)
        return d.strftime("%Y-%m-%d/%H")

    def _open(self, stream, hour_key):
        date, hour = hour_key.split("/")
        d = os.path.join(self.base, "stream=%s" % stream, "date=%s" % date, "hour=%s" % hour)
        os.makedirs(d, exist_ok=True)
        ext = "jsonl.zst" if HAS_ZSTD else "jsonl.gz"
        path = os.path.join(d, "part-%s-%d.%s" % (dt.datetime.now(dt.timezone.utc).strftime("%H%M%S"), os.getpid(), ext))
        i = 0
        while os.path.exists(path):
            i += 1
            path = os.path.join(d, "part-%s-%d-%d.%s" % (dt.datetime.now(dt.timezone.utc).strftime("%H%M%S"), os.getpid(), i, ext))
        fh = open(path, "ab") if HAS_ZSTD else gzip.open(path, "ab", compresslevel=6)
        self.files[stream] = [hour_key, path, fh, 0]

    def _close(self, stream):
        f = self.files.pop(stream, None)
        if f:
            try:
                f[2].close()
            except Exception:
                self.errors += 1

    def check_disk(self):
        try:
            free = shutil.disk_usage(self.base).free
        except Exception:
            return
        total = self.total_bytes()
        if free < self.min_free_bytes or total > self.max_total_bytes * 1.05:
            if not self.paused:
                self.paused = True
                self.paused_since = utc_now_iso()
        elif self.paused and free > self.min_free_bytes * 1.1 and total <= self.max_total_bytes:
            self.paused = False
            self.paused_since = None

    def flush(self, force=False):
        with self.flush_lock:
            self._flush_locked(force)

    def _flush_locked(self, force=False):
        now = time.time()
        if not force and now - self.last_flush < self.flush_sec and self.buffered_bytes < WRITER_EARLY_FLUSH_BYTES:
            return
        self.last_flush = now
        hk = self._hour_key()
        with self.lock:
            pending = {k: v for k, v in self.buffers.items() if v}
            for k in pending:
                self.buffers[k] = []
        for stream in list(pending):
            lines = pending.pop(stream)
            size = sum(len(x) for x in lines)
            try:
                if self.paused:
                    self.rows_dropped[stream] += len(lines)
                    continue
                f = self.files.get(stream)
                if f and (f[0] != hk or f[3] >= self.rotate_bytes):
                    self._close(stream)
                    f = None
                if not f:
                    self._open(stream, hk)
                    f = self.files[stream]
                chunks = []
                chunk_size = 0

                def emit():
                    nonlocal chunks, chunk_size
                    if not chunks:
                        return
                    data = b"".join(chunks)
                    chunks = []
                    chunk_size = 0
                    if HAS_ZSTD:
                        data = zstd_compress(data)
                    before = os.path.getsize(f[1]) if os.path.exists(f[1]) else 0
                    f[2].write(data)
                    after = os.path.getsize(f[1])
                    self.bytes_written += max(0, after - before)

                for i in range(len(lines)):
                    line = lines[i]
                    lines[i] = b""
                    chunks.append(line)
                    chunk_size += len(line)
                    if chunk_size >= WRITER_CHUNK_BYTES:
                        emit()
                emit()
                f[2].flush()
                f[3] += size
                self.rows_written[stream] += len(lines)
            except Exception:
                self.errors += 1
            finally:
                with self.lock:
                    self.buffered_bytes -= size
                lines.clear()

    def close(self):
        with self.flush_lock:
            self._flush_locked(force=True)
            for s in list(self.files):
                self._close(s)

    def total_bytes(self):
        tot = 0
        for dp, _, fns in os.walk(self.base):
            for fn in fns:
                try:
                    tot += os.path.getsize(os.path.join(dp, fn))
                except OSError:
                    pass
        return tot

    def retention(self):
        """Delete oldest hour partitions beyond retention_days or when over max_total_bytes."""
        cutoff = time.time() - self.retention_days * 86400
        hours = []  # (sortkey, path, bytes)
        if not os.path.isdir(self.base):
            return 0
        for sdir in os.listdir(self.base):
            sp = os.path.join(self.base, sdir)
            if not (sdir.startswith("stream=") and os.path.isdir(sp)):
                continue
            for ddir in os.listdir(sp):
                dp = os.path.join(sp, ddir)
                if not (ddir.startswith("date=") and os.path.isdir(dp)):
                    continue
                for hdir in os.listdir(dp):
                    hp = os.path.join(dp, hdir)
                    if not (hdir.startswith("hour=") and os.path.isdir(hp)):
                        continue
                    key = ddir[5:] + "/" + hdir[5:]
                    size = sum(os.path.getsize(os.path.join(hp, f)) for f in os.listdir(hp)
                               if os.path.isfile(os.path.join(hp, f)))
                    hours.append((key, hp, size))
        hours.sort()
        open_paths = {os.path.dirname(f[1]) for f in list(self.files.values())}
        removed = 0
        total = sum(h[2] for h in hours)
        for key, hp, size in hours:
            try:
                end = dt.datetime.strptime(key, "%Y-%m-%d/%H").replace(tzinfo=dt.timezone.utc).timestamp() + 3600
            except ValueError:
                continue
            too_old = end < cutoff
            over_cap = total > self.max_total_bytes
            if (too_old or over_cap) and hp not in open_paths:
                shutil.rmtree(hp, ignore_errors=True)
                total -= size
                removed += 1
        # drop empty date dirs
        for sdir in os.listdir(self.base):
            sp = os.path.join(self.base, sdir)
            if sdir.startswith("stream=") and os.path.isdir(sp):
                for ddir in os.listdir(sp):
                    dp = os.path.join(sp, ddir)
                    if os.path.isdir(dp) and not os.listdir(dp):
                        os.rmdir(dp)
        return removed


# ----------------------------------------------------------------------------- record parsing
def parse_ticker_msg(d, sports_series):
    m = d.get("msg") or {}
    t = m.get("market_ticker") or ""
    se = series_of(t)
    if se not in sports_series:
        return None
    yb, ya = fnum(m.get("yes_bid_dollars")), fnum(m.get("yes_ask_dollars"))
    vol, oi = fnum(m.get("volume_fp")), fnum(m.get("open_interest_fp"))
    return {
        "recv_ms": int(time.time() * 1000),
        "ts_ms": m.get("ts_ms"),
        "ticker": t, "series": se, "sport": sport_of_series(se),
        "price": fnum(m.get("price_dollars")),
        "yes_bid": yb, "yes_ask": ya,
        "spread": round(ya - yb, 4) if yb is not None and ya is not None else None,
        "yes_bid_size": fnum(m.get("yes_bid_size_fp")), "yes_ask_size": fnum(m.get("yes_ask_size_fp")),
        # ws volume/OI are counted on both sides; /2 matches REST market volume_fp / open_interest_fp
        "volume": vol / 2 if vol is not None else None,
        "open_interest": oi / 2 if oi is not None else None,
        "dollar_volume": m.get("dollar_volume"), "dollar_open_interest": m.get("dollar_open_interest"),
        "last_trade_size": fnum(m.get("last_trade_size_fp")),
    }


def parse_trade_msg(d, sports_series):
    m = d.get("msg") or {}
    t = m.get("market_ticker") or ""
    se = series_of(t)
    if se not in sports_series:
        return None
    return {"recv_ms": int(time.time() * 1000), "ts_ms": m.get("ts_ms"), "trade_id": m.get("trade_id"),
            "ticker": t, "series": se, "sport": sport_of_series(se),
            "yes_price": fnum(m.get("yes_price_dollars")), "no_price": fnum(m.get("no_price_dollars")),
            "count": fnum(m.get("count_fp")), "taker_side": m.get("taker_side"),
            "is_block_trade": m.get("is_block_trade")}


def rfq_legs(m):
    legs = m.get("mve_selected_legs") or m.get("legs") or []
    return [(l.get("market_ticker") or "", l.get("side")) for l in legs if isinstance(l, dict)]


def classify_rfq(m, sports_series):
    """Return (is_sports, core_legs, n_legs, leg_sports)."""
    legs = rfq_legs(m)
    tick = m.get("market_ticker") or ""
    if legs:
        sports = [sport_of_series(series_of(t)) for t, _ in legs]
        is_sp = all(series_of(t) in sports_series for t, _ in legs)
        core = sum(1 for s in sports if s)
        return is_sp, core, len(legs), sorted({s for s in sports if s})
    se = series_of(tick)
    return (se in sports_series), (1 if sport_of_series(se) else 0), 1, ([sport_of_series(se)] if sport_of_series(se) else [])


def parse_rfq_msg(d, sports_series, rfq_index):
    """rfq_index: OrderedDict rfq_id -> created_recv_ms for sports RFQs (for delete matching/lifetime)."""
    typ = d.get("type")
    m = d.get("msg") or {}
    now_ms = int(time.time() * 1000)
    if typ in ("rfq_created", "rfq_deleted"):
        rid = m.get("id")
        if typ == "rfq_created":
            is_sp, core, n, sports = classify_rfq(m, sports_series)
            if not is_sp:
                return None
            rfq_index[rid] = now_ms
            legs = rfq_legs(m)
            rec = {"recv_ms": now_ms, "type": "c", "rfq_id": rid, "market_ticker": m.get("market_ticker"),
                   "n_legs": n, "core_legs": core}
            tc = fnum(m.get("target_cost_dollars"))
            ct = fnum(m.get("contracts_fp"))
            if tc is not None:
                rec["target_cost"] = tc
            if ct:
                rec["contracts"] = ct
            if sports:
                rec["leg_sports"] = ",".join(sports)
            if legs:
                rec["legs"] = ",".join(t + (":n" if sd == "no" else "") for t, sd in legs)
            if m.get("rfq_batch_id"):
                rec["rfq_batch_id"] = m.get("rfq_batch_id")
            return rec
        created = rfq_index.pop(rid, None)
        if created is None:
            return None
        return {"recv_ms": now_ms, "type": "d", "rfq_id": rid, "lifetime_ms_obs": now_ms - created}
    if typ in ("quote_created", "quote_accepted", "quote_executed"):
        tick = m.get("market_ticker") or ""
        if not (series_of(tick) in sports_series or m.get("rfq_id") in rfq_index):
            return None
        rec = {"recv_ms": now_ms, "type": typ, "quote_id": m.get("quote_id"), "rfq_id": m.get("rfq_id"),
               "market_ticker": tick, "yes_bid": fnum(m.get("yes_bid_dollars")),
               "no_bid": fnum(m.get("no_bid_dollars")),
               "yes_contracts_offered": fnum(m.get("yes_contracts_offered_fp")),
               "no_contracts_offered": fnum(m.get("no_contracts_offered_fp")),
               "rfq_target_cost": fnum(m.get("rfq_target_cost_dollars")),
               "created_ts": m.get("created_ts"), "accepted_side": m.get("accepted_side")}
        return {k: v for k, v in rec.items() if v is not None}
    if typ in ("rfq_batch_created", "rfq_batch_deleted"):
        legs = rfq_legs(m)
        if legs:
            is_sp = all(series_of(t) in sports_series for t, _ in legs)
            if not is_sp:
                return None
        rec = {"recv_ms": now_ms, "type": typ, "batch_id": m.get("id"), "created_ts": m.get("created_ts"),
               "deleted_ts": m.get("deleted_ts"), "n_legs": len(legs) or None,
               "legs": ",".join(t + (":n" if sd == "no" else "") for t, sd in legs) or None,
               "n_rfqs": len(m.get("rfq_ids") or []) or None}
        return {k: v for k, v in rec.items() if v is not None}
    return None


def snapshot_row(m, snap_ms):
    t = m.get("ticker") or ""
    se = series_of(t)
    yb, ya = fnum(m.get("yes_bid_dollars")), fnum(m.get("yes_ask_dollars"))
    nb, na = fnum(m.get("no_bid_dollars")), fnum(m.get("no_ask_dollars"))
    return {
        "snap_ms": snap_ms, "ticker": t, "event_ticker": m.get("event_ticker"), "series": se,
        "sport": sport_of_series(se), "status": m.get("status"),
        "yes_bid": yb, "yes_ask": ya, "no_bid": nb, "no_ask": na,
        "spread": round(ya - yb, 4) if yb is not None and ya is not None else None,
        "yes_bid_size": fnum(m.get("yes_bid_size_fp")), "yes_ask_size": fnum(m.get("yes_ask_size_fp")),
        "volume": fnum(m.get("volume_fp") if m.get("volume_fp") is not None else m.get("volume")),
        "volume_24h": fnum(m.get("volume_24h_fp") if m.get("volume_24h_fp") is not None else m.get("volume_24h")),
        "open_interest": fnum(m.get("open_interest_fp") if m.get("open_interest_fp") is not None else m.get("open_interest")),
        "liquidity": fnum(m.get("liquidity_dollars") if m.get("liquidity_dollars") is not None else m.get("liquidity")),
        "last_price": fnum(m.get("last_price_dollars") if m.get("last_price_dollars") is not None else m.get("last_price")),
        "open_time": m.get("open_time"), "close_time": m.get("close_time"),
        "occurrence_datetime": m.get("occurrence_datetime"),
        "expected_expiration_time": m.get("expected_expiration_time"),
        "floor_strike": m.get("floor_strike"), "yes_sub_title": m.get("yes_sub_title"),
    }


# ----------------------------------------------------------------------------- orderbook
class Book:
    __slots__ = ("yes", "no")

    def __init__(self):
        self.yes = {}
        self.no = {}

    def apply_snapshot(self, m):
        self.yes = {fnum(p): fnum(q) for p, q in (m.get("yes_dollars_fp") or m.get("yes_dollars") or [])}
        self.no = {fnum(p): fnum(q) for p, q in (m.get("no_dollars_fp") or m.get("no_dollars") or [])}

    def apply_delta(self, m):
        side = self.yes if m.get("side") == "yes" else self.no
        p = fnum(m.get("price_dollars"))
        q = side.get(p, 0.0) + (fnum(m.get("delta_fp")) or 0.0)
        if q <= 1e-9:
            side.pop(p, None)
        else:
            side[p] = q

    def top(self, levels=3):
        yb = sorted(self.yes.items(), key=lambda kv: -kv[0])[:levels]
        nb = sorted(self.no.items(), key=lambda kv: -kv[0])[:levels]
        best_yb = yb[0][0] if yb else None
        best_nb = nb[0][0] if nb else None
        yes_ask = round(1 - best_nb, 4) if best_nb is not None else None
        return {
            "yes_bid": best_yb, "yes_bid_size": yb[0][1] if yb else 0.0,
            "yes_ask": yes_ask, "yes_ask_size": nb[0][1] if nb else 0.0,
            "spread": round(yes_ask - best_yb, 4) if yes_ask is not None and best_yb is not None else None,
            "yes_depth3": round(sum(q for _, q in yb), 2), "no_depth3": round(sum(q for _, q in nb), 2),
            "yes_levels": [[p, q] for p, q in yb], "no_levels": [[p, q] for p, q in nb],
        }


# ----------------------------------------------------------------------------- listener
class Listener:
    def __init__(self, args):
        self.args = args
        kid, key = load_readonly_credentials()
        self.kid, self.key = kid, key
        self.rest = RestClient(kid, key, min_interval=args.rest_interval)
        self.writer = BronzeWriter(base=args.lake_dir, max_total_bytes=int(args.max_gb * 1024**3),
                                   retention_days=args.retention_days,
                                   min_free_bytes=int(args.min_free_gb * 1024**3))
        self.sports_series = set()
        self.universe = {}          # ticker -> (volume, yes_bid, yes_ask), game-dated core markets
        self.universe_series = set()
        self.ob_markets = []        # orderbook subscribed target set
        self.ob_subscribed = set()
        self.books = {}
        self.ob_last_top = {}
        self.ob_sid = None
        self.rfq_index = OrderedDict()
        self.rfq_lock = threading.Lock()
        self.market_lock = threading.RLock()
        self.closed_markets = OrderedDict()   # bounded tombstones for determined/settled markets
        self.ob_pending_delete = set()
        self.ob_pending_initial = []
        self.poll_seen_rfq = OrderedDict()
        self.rss_restart = False
        self.last_maintenance_error = None
        self.last_trim = time.time()
        self.counts = Counter()
        self.msg_counts = Counter()
        self.errors = Counter()
        self.last_msg_ms = None
        self.last_msg_by_type = {}
        self.ws_connected = False
        self.ws_url = None
        self.ws_connects = 0
        self.started = time.time()
        self.stop = False
        self.seq_gaps = 0
        self.last_seq = {}
        self.rate_window = []  # (t, counts snapshot)
        self.log_path = os.path.join(RUN_DIR, "listener.log")

    # ---- logging (never secrets)
    def log(self, msg):
        line = "%s %s\n" % (dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S PT"), msg)
        try:
            if os.path.exists(self.log_path) and os.path.getsize(self.log_path) > 5 * 1024**2:
                os.replace(self.log_path, self.log_path + ".1")
            with open(self.log_path, "a") as f:
                f.write(line)
        except Exception:
            pass

    # ---- universe
    def load_sports_series(self):
        s, b = self.rest.get("/trade-api/v2/series", {"category": "Sports"})
        if s == 200:
            ss = {x["ticker"] for x in b.get("series") or []}
            ss |= {p for p in CORE_PREFIXES}
            self.sports_series = ss
            self.log("sports series loaded: %d" % len(ss))
        else:
            self.errors["series_http_%s" % s] += 1

    def is_game_market(self, m, now):
        t = m.get("ticker") or ""
        se = series_of(t)
        if not se.startswith(CORE_PREFIXES) or se.startswith("KXWNBA"):
            return False
        if not DATE_TOKEN.search(m.get("event_ticker") or t):
            return False
        exp = parse_iso(m.get("expected_expiration_time")) or parse_iso(m.get("close_time"))
        if exp is not None and exp > now + self.args.horizon_hours * 3600:
            return False
        return True

    def refresh_universe(self):
        now = time.time()
        snap_ms = int(now * 1000)
        cur = None
        new = {}
        pages = 0
        while not self.stop:
            p = {"status": "open", "limit": 1000, "mve_filter": "exclude"}
            if cur:
                p["cursor"] = cur
            s, b = self.rest.get("/trade-api/v2/markets", p)
            if s != 200:
                self.errors["markets_http_%s" % s] += 1
                return False
            pages += 1
            for m in b.get("markets") or []:
                if self.is_game_market(m, now) and m.get("ticker") not in self.closed_markets:
                    row = snapshot_row(m, snap_ms)
                    self.writer.write("market_snapshot", row)
                    new[m["ticker"]] = (row["volume"], row["yes_bid"], row["yes_ask"])
            cur = b.get("cursor")
            if not cur or not b.get("markets"):
                break
            if pages > 400:
                break
        if not new or self.stop:
            return False
        with self.market_lock:
            for t in self.closed_markets:
                new.pop(t, None)
            self.universe = new
            self.universe_series = {series_of(t) for t in new}
            for t in (set(self.books) | set(self.ob_last_top) | self.ob_subscribed) - set(new):
                self._drop_book(t, unsubscribe=True)
            expire = time.time() - 6 * 3600
            while self.closed_markets:
                k = next(iter(self.closed_markets))
                if self.closed_markets[k] < expire:
                    self.closed_markets.popitem(last=False)
                else:
                    break
        release_memory()
        self.counts["universe_refreshes"] += 1
        self.counts["universe_pages_last"] = pages
        self.pick_orderbook_markets()
        self.log("universe refreshed: %d game markets, %d series, %d pages" % (len(new), len(self.universe_series), pages))
        return True

    def prewarm_tickers(self):
        try:
            with open(PREWARM_POOL) as f:
                d = json.load(f)
            legs = d.get("legs") or d.get("pool") or d.get("pool_legs") or []
            return {l.get("ticker") or l.get("market_ticker") for l in legs if isinstance(l, dict)}
        except Exception:
            return set()

    def pick_orderbook_markets(self):
        pre = self.prewarm_tickers()
        def band(v):
            _, yb, ya = v
            # near-guaranteed legs on either side: side ask >= 0.85
            if ya is not None and ya >= 0.85:
                return 0
            if yb is not None and 0 < yb <= 0.15:
                return 0
            return 1

        def key(t):
            v = self.universe[t]
            return (0 if t in pre else 1, band(v), -(v[0] or 0), t)

        with self.market_lock:
            universe = dict(self.universe)

            def safe_key(t):
                v = universe[t]
                return (0 if t in pre else 1, band(v), -(v[0] or 0), t)

            tick = sorted((t for t in universe if t not in self.closed_markets), key=safe_key)
            self.ob_markets = tick[: max(0, self.args.orderbook_max)]

    def _drop_book(self, t, unsubscribe=False):
        self.books.pop(t, None)
        self.ob_last_top.pop(t, None)
        if unsubscribe and t in self.ob_subscribed:
            self.ob_pending_delete.add(t)

    def close_market(self, t):
        """Drop all local state for a determined or settled market."""
        with self.market_lock:
            if t not in self.universe and t not in self.books and t not in self.ob_subscribed \
                    and not t.startswith(CORE_PREFIXES):
                return
            self.closed_markets[t] = time.time()
            self.closed_markets.move_to_end(t)
            while len(self.closed_markets) > CLOSED_MARKETS_MAX:
                self.closed_markets.popitem(last=False)
            self.universe.pop(t, None)
            had_book = t in self.books or t in self.ob_subscribed or t in self.ob_last_top
            self._drop_book(t, unsubscribe=True)
            if t in self.ob_markets:
                self.ob_markets = [x for x in self.ob_markets if x != t]
            if had_book:
                self.counts["closed_orderbooks_dropped"] += 1

    def cleanup_ws_state(self):
        """Release connection-specific state before and after every websocket session."""
        with self.market_lock:
            self.ws_connected = False
            self.ob_sid = None
            self.ob_subscribed = set()
            self.ob_pending_initial = []
            self.ob_pending_delete.clear()
            self.books.clear()
            self.ob_last_top.clear()
            self.last_seq.clear()
        self.prune_rfq_index()
        release_memory()

    # ---- websocket
    async def ws_send(self, ws, obj):
        if obj.get("cmd") not in WS_ALLOWED_CMDS:
            raise GuardError("websocket cmd refused: %s" % obj.get("cmd"))
        await ws.send(json.dumps(obj))

    async def ws_loop(self):
        import websockets
        backoff = 1
        i = 0
        while not self.stop:
            url = WS_URLS[i % len(WS_URLS)]
            try:
                self.cleanup_ws_state()
                headers = auth_headers(self.kid, self.key, "GET", WS_SIGN_PATH)
                async with websockets.connect(url, additional_headers=headers, max_size=2**23,
                                              ping_interval=20, ping_timeout=60, close_timeout=5,
                                              max_queue=16) as ws:
                    self.ws_connected = True
                    self.ws_url = url
                    self.ws_connects += 1
                    self.log("ws connected %s" % url)
                    backoff = 1
                    await self.ws_session(ws)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self.errors["ws_" + type(e).__name__] += 1
                self.log("ws error %s: %s" % (type(e).__name__, str(e)[:200]))
                if type(e).__name__ == "InvalidStatus" or "403" in str(e) or "404" in str(e):
                    i += 1  # endpoint rejected us: try the alternate host next time
            finally:
                self.cleanup_ws_state()
            if self.stop:
                break
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)

    async def ws_session(self, ws):
        self.cmd_id = 10
        await self.ws_send(ws, {"id": 1, "cmd": "subscribe", "params": {"channels": ["communications"]}})
        await self.ws_send(ws, {"id": 2, "cmd": "subscribe", "params": {"channels": ["ticker"]}})
        await self.ws_send(ws, {"id": 3, "cmd": "subscribe", "params": {"channels": ["trade"]}})
        await self.ws_send(ws, {"id": 4, "cmd": "subscribe", "params": {"channels": ["market_lifecycle_v2"]}})
        if self.ob_markets:
            await self.ws_send(ws, {"id": 5, "cmd": "subscribe", "params": {
                "channels": ["orderbook_delta"], "market_tickers": self.ob_markets[:500],
                "update_interval_ms": 1000}})
            self.ob_pending_initial = self.ob_markets[500:]
        last_ob_sync = 0
        last_rx = time.time()
        while not self.stop:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=30)
            except asyncio.TimeoutError:
                # idle: probe with a ping
                pong = await ws.ping()
                await asyncio.wait_for(pong, timeout=20)
                continue
            last_rx = time.time()
            try:
                d = json.loads(raw)
            except Exception:
                self.errors["bad_json"] += 1
                continue
            self.handle_ws(d)
            if d.get("type") == "subscribed" and (d.get("msg") or {}).get("channel") == "orderbook_delta":
                self.ob_sid = d["msg"].get("sid")
                self.ob_subscribed = set(self.ob_markets[:500])
                rest = getattr(self, "ob_pending_initial", [])
                for j in range(0, len(rest), 500):
                    self.cmd_id += 1
                    await self.ws_send(ws, {"id": self.cmd_id, "cmd": "update_subscription", "params": {
                        "sid": self.ob_sid, "market_tickers": rest[j:j + 500], "action": "add_markets"}})
                self.ob_subscribed |= set(rest)
                self.ob_pending_initial = []
            if self.ob_sid is None and self.ob_markets and d.get("type") == "error" and d.get("id") == 5:
                self.log("orderbook subscribe error: %s" % json.dumps(d.get("msg"))[:200])
            if self.ob_sid is None and self.ob_markets and time.time() - last_ob_sync > 60:
                last_ob_sync = time.time()
                await self.ws_send(ws, {"id": 5, "cmd": "subscribe", "params": {
                    "channels": ["orderbook_delta"], "market_tickers": self.ob_markets[:500],
                    "update_interval_ms": 1000}})
                self.ob_pending_initial = self.ob_markets[500:]
            # sync orderbook subscriptions with target set
            if self.ob_sid is not None and (time.time() - last_ob_sync > 30 or
                                            (self.ob_pending_delete and time.time() - last_ob_sync > 5)):
                last_ob_sync = time.time()
                await self.sync_orderbook_subscription(ws)
            d = None
            raw = None

    async def sync_orderbook_subscription(self, ws):
        with self.market_lock:
            target = set(self.ob_markets) - set(self.closed_markets)
            add = sorted(target - self.ob_subscribed)
            rem = sorted((self.ob_subscribed - target) | (self.ob_pending_delete & self.ob_subscribed))
            for t in (set(self.books) | set(self.ob_last_top)) - target:
                self._drop_book(t)
        async def send_add():
            for j in range(0, len(add), 500):
                self.cmd_id += 1
                batch = add[j:j + 500]
                with self.market_lock:
                    self.ob_subscribed.update(batch)
                await self.ws_send(ws, {"id": self.cmd_id, "cmd": "update_subscription", "params": {
                    "sid": self.ob_sid, "market_tickers": batch, "action": "add_markets"}})

        # Free local books first so replacement snapshots fit within the book limit.
        with self.market_lock:
            for t in rem:
                self._drop_book(t)

        async def send_remove():
            for j in range(0, len(rem), 500):
                self.cmd_id += 1
                batch = rem[j:j + 500]
                await self.ws_send(ws, {"id": self.cmd_id, "cmd": "update_subscription", "params": {
                    "sid": self.ob_sid, "market_tickers": batch, "action": "delete_markets"}})
                with self.market_lock:
                    self.ob_subscribed.difference_update(batch)
                    self.ob_pending_delete.difference_update(batch)
                    for t in batch:
                        self._drop_book(t)

        if rem and not (self.ob_subscribed - set(rem)):
            if not add:
                raise ConnectionError("orderbook subscription fully retired; reconnecting")
            await send_add()
            await send_remove()
        else:
            await send_remove()
            await send_add()
        with self.market_lock:
            self.ob_pending_delete.intersection_update(self.ob_subscribed)

    def handle_ws(self, d):
        typ = d.get("type")
        self.msg_counts[typ] += 1
        now_ms = int(time.time() * 1000)
        self.last_msg_ms = now_ms
        self.last_msg_by_type[typ] = now_ms
        sid, seq = d.get("sid"), d.get("seq")
        if sid is not None and seq is not None and typ not in ("subscribed", "ok"):
            prev = self.last_seq.get(sid)
            if prev is not None and seq != prev + 1:
                self.seq_gaps += 1
            self.last_seq[sid] = seq
        if typ == "ticker":
            r = parse_ticker_msg(d, self.sports_series)
            if r:
                self.writer.write("ticker", r)
                self.counts["ticker_sports"] += 1
        elif typ == "trade":
            r = parse_trade_msg(d, self.sports_series)
            if r:
                self.writer.write("trade", r)
                self.counts["trade_sports"] += 1
        elif typ in ("rfq_created", "rfq_deleted", "quote_created", "quote_accepted", "quote_executed",
                     "rfq_batch_created", "rfq_batch_deleted"):
            with self.rfq_lock:
                r = parse_rfq_msg(d, self.sports_series, self.rfq_index)
                if typ == "rfq_created":
                    rid = (d.get("msg") or {}).get("id")
                    if r is not None and rid in self.rfq_index:
                        self.rfq_index.move_to_end(rid)
                while len(self.rfq_index) > RFQ_INDEX_MAX:
                    self.rfq_index.popitem(last=False)
                # The front is the oldest entry; expire without scanning the whole index.
                cutoff = now_ms - int(getattr(self.args, "rfq_index_ttl_min", 10) * 60000)
                while self.rfq_index:
                    k = next(iter(self.rfq_index))
                    if self.rfq_index[k] >= cutoff:
                        break
                    self.rfq_index.popitem(last=False)
            if r:
                self.writer.write("rfq", r)
                self.counts["rfq_sports_" + typ] += 1
        elif typ in ("orderbook_snapshot", "orderbook_delta"):
            m = d.get("msg") or {}
            t = m.get("market_ticker")
            if not t:
                return
            with self.market_lock:
                if t in self.closed_markets:
                    return
                if self.ob_subscribed and t not in self.ob_subscribed:
                    return
                bk = self.books.get(t)
                if typ == "orderbook_snapshot":
                    if bk is None and len(self.books) >= max(1, getattr(self.args, "orderbook_max", 1000)):
                        self.counts["orderbook_limit_skipped"] += 1
                        return
                    bk = self.books[t] = Book()
                    bk.apply_snapshot(m)
                elif bk is None:
                    return
                else:
                    bk.apply_delta(m)
                top = bk.top(3)
                sig = (top["yes_bid"], top["yes_ask"], top["yes_bid_size"], top["yes_ask_size"],
                       top["yes_depth3"], top["no_depth3"])
                changed = self.ob_last_top.get(t) != sig or typ == "orderbook_snapshot"
                if changed:
                    self.ob_last_top[t] = sig
            if changed:
                se = series_of(t)
                rec = {"recv_ms": now_ms, "kind": typ, "ticker": t, "series": se, "sport": sport_of_series(se),
                       "ts_ms": m.get("ts_ms")}
                rec.update(top)
                self.writer.write("orderbook_top", rec)
                self.counts["orderbook_top_rows"] += 1
        elif typ in ("market_lifecycle_v2", "event_lifecycle"):
            m = d.get("msg") or {}
            t = m.get("market_ticker") or m.get("event_ticker") or ""
            se = m.get("series_ticker") or series_of(t)
            if typ == "market_lifecycle_v2" and m.get("market_ticker"):
                ev = m.get("event_type")
                mt = m["market_ticker"]
                if ev in CLOSED_EVENTS:
                    self.close_market(mt)
                elif ev == "activated":
                    with self.market_lock:
                        self.closed_markets.pop(mt, None)
            if se in self.sports_series:
                rec = {"recv_ms": now_ms, "type": typ}
                rec.update({k: v for k, v in m.items() if not isinstance(v, (dict, list))})
                self.writer.write("lifecycle", rec)
        elif typ == "error":
            self.errors["ws_msg_error_%s" % ((d.get("msg") or {}).get("code"))] += 1
            self.log("ws error msg: %s" % json.dumps(d)[:300])

    # ---- periodic tasks
    async def universe_loop(self):
        if self.universe:
            await asyncio.sleep(self.args.snapshot_sec)
        while not self.stop:
            try:
                if not self.sports_series or self.counts["universe_refreshes"] % 4 == 0:
                    await asyncio.to_thread(self.load_sports_series)
                await asyncio.to_thread(self.refresh_universe)
            except Exception as e:
                self.errors["universe_" + type(e).__name__] += 1
                self.log("universe error %s: %s" % (type(e).__name__, str(e)[:200]))
            await asyncio.sleep(self.args.snapshot_sec)

    async def poll_fallback_loop(self):
        """When the websocket is down, poll REST for universe markets and recent RFQs."""
        seen_rfq = self.poll_seen_rfq
        while not self.stop:
            await asyncio.sleep(self.args.poll_sec)
            if self.ws_connected or not self.universe_series:
                if seen_rfq:
                    seen_rfq.clear()
                continue
            try:
                snap_ms = int(time.time() * 1000)
                for se in sorted(self.universe_series):
                    s, b = await asyncio.to_thread(self.rest.get, "/trade-api/v2/markets",
                                                   {"series_ticker": se, "status": "open", "limit": 1000})
                    if s != 200:
                        continue
                    for m in b.get("markets") or []:
                        if m.get("ticker") in self.universe:
                            r = snapshot_row(m, snap_ms)
                            r["poll_fallback"] = True
                            self.writer.write("market_poll", r)
                    if self.ws_connected:
                        break
                cur = None
                for _ in range(5):
                    p = {"limit": 100}
                    if cur:
                        p["cursor"] = cur
                    s, b = await asyncio.to_thread(self.rest.get, "/trade-api/v2/communications/rfqs", p)
                    if s != 200:
                        break
                    new = 0
                    for q in b.get("rfqs") or []:
                        if q.get("id") in seen_rfq:
                            continue
                        seen_rfq[q.get("id")] = 1
                        new += 1
                        is_sp, core, n, sports = classify_rfq(q, self.sports_series)
                        if is_sp:
                            self.writer.write("rfq", {"recv_ms": int(time.time() * 1000), "type": "rfq_poll",
                                                      "rfq_id": q.get("id"), "market_ticker": q.get("market_ticker"),
                                                      "status": q.get("status"), "created_ts": q.get("created_ts"),
                                                      "contracts": fnum(q.get("contracts_fp")),
                                                      "target_cost": fnum(q.get("target_cost_dollars")),
                                                      "n_legs": n, "core_legs": core, "leg_sports": sports,
                                                      "legs": [[t, sd] for t, sd in rfq_legs(q)]})
                    while len(seen_rfq) > 10000:
                        seen_rfq.popitem(last=False)
                    cur = b.get("cursor")
                    if not cur or new == 0:
                        break
                self.counts["poll_fallback_cycles"] += 1
            except Exception as e:
                self.errors["poll_" + type(e).__name__] += 1

    def _maintain(self, do_retention):
        self.writer.flush()
        self.writer.check_disk()
        if do_retention:
            try:
                n = self.writer.retention()
                if n:
                    self.log("retention removed %d hour partitions" % n)
            except Exception as e:
                self.errors["retention_" + type(e).__name__] += 1
        self.prune_rfq_index()
        if time.time() - self.last_trim >= 60:
            self.last_trim = time.time()
            release_memory()

    def prune_rfq_index(self):
        cutoff = int(time.time() * 1000) - self.args.rfq_index_ttl_min * 60000
        idx = self.rfq_index
        with self.rfq_lock:
            while idx:
                k = next(iter(idx))
                if idx[k] < cutoff or len(idx) > RFQ_INDEX_MAX:
                    idx.popitem(last=False)
                else:
                    break

    def check_rss(self):
        rss = rss_mb()
        limit = getattr(self.args, "max_rss_mb", 250)
        if rss is not None and limit and rss >= limit and not self.rss_restart:
            release_memory()
            rss = rss_mb()
            if rss is not None and rss >= limit:
                self.rss_restart = True
                self.log("RSS %.1f MB reached limit %.1f MB; exiting for supervisor restart" % (rss, limit))
                self.stop = True
                timer = threading.Timer(20.0, self._force_rss_exit)
                timer.daemon = True
                timer.start()
        return self.rss_restart

    def _force_rss_exit(self):
        self.log("RSS restart shutdown timed out; forcing exit")
        os._exit(RSS_RESTART_EXIT)

    def _memory_watchdog(self, done):
        while not done.wait(5.0):
            try:
                self.check_rss()
            except Exception as e:
                self.errors["watchdog_" + type(e).__name__] += 1

    async def maintenance_loop(self):
        last_ret = 0
        prev = Counter()
        prev_t = time.time()
        while not self.stop:
            await asyncio.sleep(2)
            do_ret = time.time() - last_ret > 900
            if do_ret:
                last_ret = time.time()
            try:
                await asyncio.to_thread(self._maintain, do_ret)
            except Exception as e:
                self.errors["maintain_" + type(e).__name__] += 1
                self.last_maintenance_error = "%s: %s" % (type(e).__name__, str(e)[:200])
                self.log("maintenance error " + self.last_maintenance_error)
            self.write_status(prev, prev_t)
            prev = Counter(self.msg_counts)
            prev_t = time.time()
            if self.args.run_seconds and time.time() - self.started > self.args.run_seconds:
                self.stop = True

    def write_status(self, prev, prev_t):
        el = max(1e-6, time.time() - prev_t)
        rates = {k: round((v - prev.get(k, 0)) / el, 2) for k, v in self.msg_counts.items()}
        st = {
            "updated_pt": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S PT"),
            "pid": os.getpid(),
            "uptime_s": int(time.time() - self.started),
            "ws_connected": self.ws_connected, "ws_url": self.ws_url, "ws_connects": self.ws_connects,
            "last_msg_pt": dt.datetime.fromtimestamp(self.last_msg_ms / 1000).strftime("%Y-%m-%d %H:%M:%S PT") if self.last_msg_ms else None,
            "last_msg_age_s": round(time.time() - self.last_msg_ms / 1000, 1) if self.last_msg_ms else None,
            "rss_mb": rss_mb(),
            "sports_series": len(self.sports_series),
            "universe_markets": len(self.universe), "universe_series": len(self.universe_series),
            "orderbook_target": len(self.ob_markets), "orderbook_subscribed": len(self.ob_subscribed),
            "orderbook_books": len(self.books),
            "rfq_index_size": len(self.rfq_index),
            "orderbook_last_top": len(self.ob_last_top),
            "closed_markets": len(self.closed_markets),
            "writer_buffered_bytes": self.writer.buffered_bytes,
            "malloc": allocator_stats(),
            "rss_limit_mb": getattr(self.args, "max_rss_mb", 250),
            "rss_restart": self.rss_restart,
            "last_maintenance_error": self.last_maintenance_error,
            "msg_counts": dict(self.msg_counts), "msg_rate_per_s": rates,
            "counts": dict(self.counts),
            "rows_written": dict(self.writer.rows_written), "rows_dropped": dict(self.writer.rows_dropped),
            "bytes_written": self.writer.bytes_written, "lake_bytes": self.writer.total_bytes(),
            "writes_paused": self.writer.paused, "writes_paused_since": self.writer.paused_since,
            "seq_gaps": self.seq_gaps,
            "errors": dict(self.errors), "writer_errors": self.writer.errors,
            "rest_calls": self.rest.calls, "rest_status": {str(k): v for k, v in self.rest.status_counts.items()},
        }
        try:
            tmp = os.path.join(RUN_DIR, "status.json.tmp")
            with open(tmp, "w") as f:
                json.dump(st, f, indent=1)
            os.replace(tmp, os.path.join(RUN_DIR, "status.json"))
        except Exception:
            pass

    async def run(self):
        os.makedirs(RUN_DIR, exist_ok=True)
        loop = asyncio.get_running_loop()
        for sg in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sg, self._sig)
        self.log("listener start pid %d" % os.getpid())
        done = threading.Event()
        watchdog = threading.Thread(target=self._memory_watchdog, args=(done,), name="memory-watchdog", daemon=True)
        watchdog.start()
        await asyncio.to_thread(self.load_sports_series)
        await asyncio.to_thread(self.refresh_universe)
        tasks = [asyncio.create_task(self.ws_loop()), asyncio.create_task(self.universe_loop()),
                 asyncio.create_task(self.poll_fallback_loop()), asyncio.create_task(self.maintenance_loop())]
        while not self.stop:
            await asyncio.sleep(1)
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        done.set()
        self.cleanup_ws_state()
        self.writer.close()
        self.write_status(Counter(), time.time())
        self.log("listener stop pid %d" % os.getpid())

    def _sig(self):
        self.stop = True


def main():
    configure_allocator()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lake-dir", default=LAKE_DIR)
    ap.add_argument("--snapshot-sec", type=int, default=300)
    ap.add_argument("--poll-sec", type=int, default=30)
    ap.add_argument("--horizon-hours", type=float, default=72)
    ap.add_argument("--orderbook-max", type=int, default=1000)
    ap.add_argument("--max-gb", type=float, default=3.0)
    ap.add_argument("--retention-days", type=float, default=7)
    ap.add_argument("--min-free-gb", type=float, default=6.0)
    ap.add_argument("--rest-interval", type=float, default=0.15)
    ap.add_argument("--rfq-index-ttl-min", type=float, default=10)
    ap.add_argument("--max-rss-mb", type=float, default=250, help="clean restart when RSS reaches this value")
    ap.add_argument("--run-seconds", type=int, default=0, help="stop after N seconds (testing)")
    args = ap.parse_args()
    os.makedirs(RUN_DIR, exist_ok=True)
    lockf = open(os.path.join(RUN_DIR, "listener.lock"), "w")
    try:
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("kalshi_readonly_listener already running", file=sys.stderr)
        return 0
    try:
        lst = Listener(args)
    except GuardError as e:
        print(str(e), file=sys.stderr)
        return 3
    with open(os.path.join(RUN_DIR, "listener.pid"), "w") as f:
        f.write(str(os.getpid()))
    asyncio.run(lst.run())
    return RSS_RESTART_EXIT if lst.rss_restart else 0


if __name__ == "__main__":
    sys.exit(main())
