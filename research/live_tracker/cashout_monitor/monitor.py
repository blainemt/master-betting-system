#!/usr/bin/env python3
"""CoS-093C: zero-AI-credit local auto-cash-out monitor for open Kalshi combo tickets.

Polls research/live_tracker/latest.json, asks the CoS-093A sell adapter for a live cash-out quote,
asks the CoS-093B trigger rule whether to cash out, and (live mode only) executes the sale, writes
an atomic receipt + ledger row and queues a locked-in payout alert for Main Grok Bot.

SAFETY
- Default mode is --dry-run. Dry-run writes ONLY under this directory (dry_run_events.jsonl,
  state.json, pending_notifications.jsonl, monitor.lock) and never calls execute_cashout on a
  non-stub adapter.
- --live is refused unless ALL hold: explicit --live, the kill-switch file LIVE_ENABLED exists in
  this directory, a non-stub CoS-093A sell adapter AND a non-stub CoS-093B trigger rule are loaded,
  and the DRY_RUN environment variable is explicitly "false"/"0"/"no".
- Every data problem fails closed: the ticket is skipped (never sold) and the reason is logged.

Usage:
  python3 monitor.py --dry-run --once
  python3 monitor.py --dry-run --loop --interval 30
  python3 monitor.py --ack <notification_id>        # mark a queued alert delivered
  python3 monitor.py --list-pending                 # show undelivered alerts
"""
from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import hashlib
import json
import math
import os
import sys
import time
import traceback
import urllib.request
from typing import Any, Optional
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from interfaces import (  # noqa: E402
    CashoutExecution, CashoutQuote, LoadedPlugin, TicketSnapshot, TriggerDecision,
    load_sell_adapter, load_trigger_rule, to_dict,
)

PT = ZoneInfo("America/Los_Angeles")
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DEFAULT_SNAPSHOT = os.path.join(ROOT, "research", "live_tracker", "latest.json")
REAL_LEDGER = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")
REAL_RECEIPTS_DIR = os.path.join(ROOT, "data", "real_bets")
LIVE_KILL_SWITCH = os.path.join(HERE, "LIVE_ENABLED")
MAIN_GROK_BOT_ID = "041a0dab-dbbb-4af6-927e-23848804a48a"
WEBHOOK_URL_ENV = "CASHOUT_NOTIFY_WEBHOOK_URL"
WEBHOOK_AUTH_ENV = "CASHOUT_NOTIFY_WEBHOOK_AUTH"   # optional Authorization header value; never logged

TERMINAL_STATUSES = {"lost", "won", "settled", "settled_won", "settled_lost", "sold", "closed",
                     "even", "push", "void", "busted"}
TERMINAL_BUCKETS = {"busted", "won", "lost", "even", "sold", "closed", "unknown"}
FINAL_COMBO = {"finalized", "settled", "closed", "determined"}


def now_pt() -> dt.datetime:
    return dt.datetime.now(PT)


def iso_pt(t: Optional[dt.datetime] = None) -> str:
    return (t or now_pt()).isoformat(timespec="seconds")


def parse_ts(s: Any) -> Optional[dt.datetime]:
    if not s or not isinstance(s, str):
        return None
    try:
        t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=PT)
    return t


def _num(x: Any) -> Optional[float]:
    try:
        if x is None or isinstance(x, bool):
            return None
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


# ----------------------------------------------------------------------------------------------
# File helpers
# ----------------------------------------------------------------------------------------------

def atomic_write_json(path: str, obj: Any) -> None:
    """Write JSON via temp file + fsync + os.replace (atomic on the same filesystem)."""
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)
    dfd = os.open(d, os.O_RDONLY)
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)


def locked_append_jsonl(path: str, obj: Any) -> None:
    """Append one JSON line under an exclusive flock, then fsync."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    line = json.dumps(obj, sort_keys=True) + "\n"
    with open(path, "a") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            fh.write(line)
            fh.flush()
            os.fsync(fh.fileno())
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def read_json(path: str, default: Any) -> Any:
    try:
        with open(path) as fh:
            return json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return default


class SingleInstanceLock:
    def __init__(self, path: str):
        self.path = path
        self.fh = None

    def __enter__(self):
        self.fh = open(self.path, "a+")
        try:
            fcntl.flock(self.fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.fh.close()
            self.fh = None
            raise RuntimeError(f"another cash-out monitor holds {self.path}")
        self.fh.seek(0)
        self.fh.truncate()
        self.fh.write(str(os.getpid()))
        self.fh.flush()
        return self

    def __exit__(self, *exc):
        if self.fh:
            fcntl.flock(self.fh.fileno(), fcntl.LOCK_UN)
            self.fh.close()
        return False


# ----------------------------------------------------------------------------------------------
# Snapshot parsing
# ----------------------------------------------------------------------------------------------

def hit_prob_from_row(row: dict) -> Optional[float]:
    """latest.json hit_pct is a percentage (compute.pct = round(100*x, 4))."""
    hp = _num(row.get("hit_pct"))
    if hp is None:
        return None
    return hp / 100.0


def ticket_from_row(row: dict, generated_at: Optional[str]) -> TicketSnapshot:
    ticker = str(row.get("ticker") or "")
    order_id = row.get("order_id")
    name = str(row.get("name") or "")
    total = _num(row.get("contracts"))
    sold = _num(row.get("sold_contracts")) or 0.0
    held = None if total is None else max(total - sold, 0.0)
    unknown = int(_num(row.get("unknown")) or 0)
    unknown_legs = row.get("unknown_legs") or []
    unpriced = max(unknown, len(unknown_legs) if isinstance(unknown_legs, list) else 0)
    if row.get("unpriced_legs") is not None:
        unpriced = max(unpriced, int(_num(row.get("unpriced_legs")) or 0))
    return TicketSnapshot(
        ticket_id=ticker or str(order_id or name),
        name=name, ticker=ticker, order_id=order_id,
        platform=str(row.get("platform") or ""),
        status=str(row.get("status") or "").lower(),
        bucket=(str(row["bucket"]).lower() if row.get("bucket") is not None else None),
        closed=bool(row.get("closed")),
        combo_status=(str(row["combo_status"]).lower() if row.get("combo_status") is not None else None),
        stake_usd=_num(row.get("stake")),
        payout_usd=_num(row.get("payout")),
        contracts=held, contracts_total=total, sold_contracts=sold,
        hit_prob=hit_prob_from_row(row),
        n_legs=row.get("n_legs"), legs_won=row.get("won"), legs_lost=row.get("lost"),
        legs_open=row.get("open"),
        unpriced_legs=unpriced, partial=bool(row.get("partial")),
        snapshot_generated_at=generated_at, raw=row,
        open_legs=([l for l in row["open_legs"] if isinstance(l, dict)]
                   if isinstance(row.get("open_legs"), list) else None),
    )


def snapshot_problem(snap: Any, max_age_s: float, now: Optional[dt.datetime] = None,
                     today: Optional[str] = None) -> Optional[str]:
    """Return a reason string if the whole snapshot is unusable, else None."""
    if not isinstance(snap, dict) or not isinstance(snap.get("rows"), list):
        return "snapshot unreadable or missing rows"
    gen = parse_ts(snap.get("generated_at"))
    if gen is None:
        return "snapshot has no valid generated_at"
    now = now or now_pt()
    age = (now - gen).total_seconds()
    if age > max_age_s:
        return f"snapshot stale: {age:.0f}s old > {max_age_s:.0f}s"
    if age < -120:
        return f"snapshot generated_at is {-age:.0f}s in the future"
    today = today or now.astimezone(PT).strftime("%Y-%m-%d")
    if snap.get("date") and snap.get("date") != today:
        return f"snapshot date {snap.get('date')} is not today ({today})"
    return None


def ticket_skip_reason(t: TicketSnapshot) -> Optional[str]:
    if t.platform != "Kalshi":
        return "not a Kalshi ticket"
    if not t.ticker:
        return "no ticker"
    if t.closed:
        return "closed"
    if t.status in TERMINAL_STATUSES:
        return f"status {t.status}"
    if t.bucket is not None and t.bucket in TERMINAL_BUCKETS:
        return f"bucket {t.bucket}"
    if t.combo_status in FINAL_COMBO:
        return f"combo_status {t.combo_status}"
    if (t.legs_lost or 0) > 0:
        return "a leg already lost"
    if t.sold_contracts and t.sold_contracts > 0:
        return f"already sold {t.sold_contracts:g} contracts"
    if t.unpriced_legs > 0 or t.partial:
        return f"{t.unpriced_legs} unpriced leg(s)"
    if t.hit_prob is None or not (0.0 < t.hit_prob < 1.0):
        return f"hit_prob {t.hit_prob} not in (0, 1)"
    if t.contracts is None or t.contracts <= 0:
        return "no contracts held"
    if t.payout_usd is None or t.payout_usd <= 0:
        return "no payout"
    if t.stake_usd is None or t.stake_usd < 0:
        return "no stake"
    return None


def quote_problem(t: TicketSnapshot, q: Optional[CashoutQuote], *, max_spread: float,
                  max_quote_age_s: float, now: Optional[dt.datetime] = None) -> Optional[str]:
    if q is None:
        return "no cash-out quote"
    if q.ticker and t.ticker and q.ticker != t.ticker:
        return "quote ticker mismatch"
    net = _num(q.net_proceeds_usd)
    if net is None or not (0.0 < net < float(t.payout_usd)):
        return f"net proceeds {q.net_proceeds_usd} not in (0, payout {t.payout_usd})"
    fee = _num(q.fee_usd)
    if fee is None or fee < 0:
        return "fee missing or negative"
    gross = _num(q.gross_proceeds_usd)
    if gross is not None and net > gross + 1e-9:
        return "net proceeds exceed gross"
    bid = _num(q.bid_price)
    if bid is None or not (0.0 < bid < 1.0):
        return f"bid {q.bid_price} not in (0, 1)"
    if _num(q.contracts) is None or abs(float(q.contracts) - float(t.contracts)) > 1e-6:
        return f"quote is for {q.contracts} contracts, ticket holds {t.contracts}"
    if q.ask_price is not None:
        ask = _num(q.ask_price)
        if ask is None or ask < bid:
            return "ask below bid or invalid"
        if ask - bid > max_spread + 1e-12:
            return f"spread {ask - bid:.3f} > {max_spread:.3f}"
    if q.depth_contracts is not None:
        depth = _num(q.depth_contracts)
        if depth is None or depth + 1e-9 < float(t.contracts):
            return f"depth {q.depth_contracts} < contracts {t.contracts}"
    if q.quoted_at:
        qt = parse_ts(q.quoted_at)
        if qt is None:
            return "quote timestamp invalid"
        age = ((now or now_pt()) - qt).total_seconds()
        if age > max_quote_age_s:
            return f"quote stale: {age:.0f}s"
    return None


# ----------------------------------------------------------------------------------------------
# Idempotency state
# ----------------------------------------------------------------------------------------------

class State:
    """state.json: tickets already cashed out (or attempted) so a ticket is never sold twice."""

    BLOCKING = ("pending", "sold", "partial", "unknown")

    def __init__(self, path: str):
        self.path = path
        data = read_json(path, {})
        self.data = data if isinstance(data, dict) else {}
        if not isinstance(self.data.get("tickets"), dict):
            self.data["tickets"] = {}

    def status(self, ticket_id: str) -> Optional[str]:
        rec = self.data["tickets"].get(ticket_id)
        return rec.get("status") if isinstance(rec, dict) else None

    def blocked(self, ticket_id: str) -> Optional[str]:
        st = self.status(ticket_id)
        if st in self.BLOCKING:
            return f"idempotency: ticket already {st}"
        return None

    def mark(self, ticket_id: str, status: str, **info: Any) -> None:
        rec = self.data["tickets"].setdefault(ticket_id, {})
        rec.update(info)
        rec["status"] = status
        rec["updated_at"] = iso_pt()
        atomic_write_json(self.path, self.data)


def client_order_id_for(t: TicketSnapshot) -> str:
    h = hashlib.sha256(f"cos093c|{t.ticket_id}|{t.order_id}|{t.contracts}".encode()).hexdigest()
    return f"cos093c-{h[:24]}"


# ----------------------------------------------------------------------------------------------
# Receipts + ledger
# ----------------------------------------------------------------------------------------------

def ticket_label(t: TicketSnapshot) -> str:
    return (t.name.split("\u00b7")[0].strip() or t.ticket_id)


def build_cashout_records(t: TicketSnapshot, q: CashoutQuote, d: TriggerDecision, x: CashoutExecution,
                          mode: str) -> tuple:
    net = _num(x.net_proceeds_usd)
    stake = t.stake_usd
    pnl = None if net is None or stake is None else round(net - stake, 4)
    ts = iso_pt()
    suffix = t.ticker.rsplit("-", 1)[-1] if t.ticker else t.ticket_id
    receipt = {
        "event": "cashout", "mode": mode, "dry_run": mode != "live",
        "ticket_id": ticket_label(t), "name": t.name,
        "ticker": t.ticker, "entry_order_id": t.order_id,
        "client_order_id": x.client_order_id, "close_order_id": x.order_id,
        "ts_pt": ts, "executed_at": x.executed_at,
        "contracts_requested": x.contracts_requested, "contracts_filled": x.contracts_filled,
        "yes_price": x.avg_price, "gross_proceeds_usd": x.gross_proceeds_usd,
        "fees": x.fee_usd, "net_proceeds_usd": net,
        "stake": stake, "payout_if_won": t.payout_usd, "pnl": pnl,
        "hit_prob_at_cashout": t.hit_prob,
        "legs": {"n": t.n_legs, "won": t.legs_won, "lost": t.legs_lost, "open": t.legs_open},
        "quote": to_dict(q), "trigger": {"reason": d.reason, "rule": d.rule_name, "metrics": d.metrics},
        "execution_status": x.status, "snapshot_generated_at": t.snapshot_generated_at,
        "source": "CoS-093C cashout_monitor",
    }
    # Ledger row mirrors the existing "close"/"sold" rows in data/real_kalshi_combos.jsonl.
    ledger = {
        "event": "close", "result": "sold", "side": "yes",
        "ref_id": f"cos093c_{suffix}_cashout", "tag": receipt["ticket_id"], "ticker": t.ticker,
        "revenue": net, "payout": net, "pnl": pnl, "stake": stake,
        "contracts": x.contracts_filled, "max_payout": t.payout_usd, "yes_price": x.avg_price,
        "fees": x.fee_usd, "closed_pt": ts, "close_order_id": x.order_id,
        "client_order_id": x.client_order_id,
        "legs_hit_at_close": t.legs_won, "legs_open_at_close": t.legs_open,
        "legs_missed_at_close": t.legs_lost,
        "mode": mode, "source": "CoS-093C cashout_monitor",
    }
    return receipt, ledger


def receipt_filename(t: TicketSnapshot, mode: str) -> str:
    base = ticket_label(t).replace("/", "_").replace(" ", "_")
    stamp = now_pt().strftime("%Y%m%d_%H%M%S")
    return f"{base}_cashout_{stamp}{'' if mode == 'live' else '_dryrun'}.json"


# ----------------------------------------------------------------------------------------------
# Notifications
# ----------------------------------------------------------------------------------------------

class Notifier:
    """Durable alert queue (pending_notifications.jsonl) + optional webhook POST.

    Every alert is appended to the queue first, so nothing is lost if the webhook is unset or fails.
    Unacked alerts are retried on each cycle. Ack with --ack <id> once Main Grok Bot has it.
    The webhook URL and auth header come from env vars and are never logged.
    """

    def __init__(self, queue_path: str, ack_path: str, allow_webhook: bool, log=print,
                 post: Optional[Any] = None):
        self.queue_path = queue_path
        self.ack_path = ack_path
        self.allow_webhook = allow_webhook
        self.log = log
        self.post = post or self._post

    def _acked(self) -> set:
        data = read_json(self.ack_path, [])
        return set(data) if isinstance(data, list) else set()

    def _queued_ids(self) -> set:
        ids = set()
        try:
            with open(self.queue_path) as fh:
                for line in fh:
                    try:
                        ids.add(json.loads(line).get("id"))
                    except json.JSONDecodeError:
                        continue
        except FileNotFoundError:
            pass
        return ids

    def enqueue(self, payload: dict) -> None:
        if payload["id"] in self._queued_ids():
            return
        locked_append_jsonl(self.queue_path, payload)

    def ack(self, nid: str) -> None:
        acked = self._acked()
        acked.add(nid)
        atomic_write_json(self.ack_path, sorted(acked))

    def pending(self) -> list:
        acked = self._acked()
        out, seen = [], set()
        try:
            with open(self.queue_path) as fh:
                for line in fh:
                    try:
                        p = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if p.get("id") in acked or p.get("id") in seen:
                        continue
                    seen.add(p.get("id"))
                    out.append(p)
        except FileNotFoundError:
            pass
        return out

    @staticmethod
    def _post(url: str, payload: dict, auth: Optional[str]) -> bool:
        body = json.dumps(payload).encode()
        headers = {"Content-Type": "application/json"}
        if auth:
            headers["Authorization"] = auth
        req = urllib.request.Request(url, data=body, method="POST", headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            return 200 <= resp.status < 300

    def deliver_pending(self) -> dict:
        pend = self.pending()
        res = {"pending": len(pend), "delivered": 0, "webhook": "disabled"}
        url = os.environ.get(WEBHOOK_URL_ENV)
        if not self.allow_webhook or not url:
            res["webhook"] = "disabled" if not self.allow_webhook else "not configured"
            return res
        res["webhook"] = "configured"
        auth = os.environ.get(WEBHOOK_AUTH_ENV)
        for p in pend:
            try:
                if self.post(url, p, auth):
                    self.ack(p["id"])
                    res["delivered"] += 1
            except Exception as e:  # keep queued; retry next cycle
                self.log(f"notify: webhook delivery failed ({type(e).__name__}); alert stays queued")
        return res


def locked_in_alert(t: TicketSnapshot, receipt: dict, mode: str) -> dict:
    net = receipt.get("net_proceeds_usd")
    pnl = receipt.get("pnl")
    label = "CASHED OUT" if mode == "live" else "DRY RUN (no sale) would cash out"
    net_s = "?" if net is None else "$%.2f" % net
    pnl_s = "" if pnl is None else " (P&L %+.2f)" % pnl
    text = (f"{label}: {receipt['ticket_id']} locked in {net_s} net{pnl_s}; "
            f"{receipt.get('contracts_filled')} contracts at ${receipt.get('yes_price')}.")
    nid = hashlib.sha256(f"{receipt['client_order_id']}|{mode}".encode()).hexdigest()[:16]
    return {
        "id": nid, "to_agent_id": MAIN_GROK_BOT_ID, "to": "Main Grok Bot", "for": "Blaine",
        "kind": "cashout_locked_in", "mode": mode, "created_at": iso_pt(), "text": text,
        "ticket": receipt["ticket_id"], "ticker": t.ticker,
        "net_proceeds_usd": net, "pnl_usd": pnl, "stake_usd": receipt.get("stake"),
    }


# ----------------------------------------------------------------------------------------------
# Live-mode guard
# ----------------------------------------------------------------------------------------------

def live_guard(live_flag: bool, sell: Optional[LoadedPlugin], rule: Optional[LoadedPlugin],
               kill_switch: str = LIVE_KILL_SWITCH) -> list:
    """Return the list of reasons --live must be refused (empty list == allowed)."""
    reasons = []
    if not live_flag:
        reasons.append("no explicit --live flag")
    if not os.path.isfile(kill_switch):
        reasons.append(f"kill-switch file missing: {kill_switch}")
    if sell is None or sell.is_stub:
        reasons.append("CoS-093A sell adapter not loaded (stub)")
    if rule is None or rule.is_stub:
        reasons.append("CoS-093B trigger rule not loaded (stub)")
    if os.environ.get("DRY_RUN", "").strip().lower() not in ("false", "0", "no"):
        reasons.append("DRY_RUN env is not explicitly false")
    return reasons


# ----------------------------------------------------------------------------------------------
# Monitor
# ----------------------------------------------------------------------------------------------

class Monitor:
    def __init__(self, *, workdir: str = HERE, snapshot_path: str = DEFAULT_SNAPSHOT,
                 sell: LoadedPlugin, rule: LoadedPlugin, mode: str = "dry_run",
                 max_snapshot_age_s: float = 900, max_quote_age_s: float = 120,
                 max_spread: float = 0.05, bankroll_usd: Optional[float] = None,
                 receipts_dir: Optional[str] = None, ledger_path: Optional[str] = None,
                 allow_webhook: bool = False, log=print, clock=now_pt):
        if mode not in ("dry_run", "live"):
            raise ValueError(mode)
        self.workdir = workdir
        self.snapshot_path = snapshot_path
        self.sell = sell
        self.rule = rule
        self.mode = mode
        self.max_snapshot_age_s = max_snapshot_age_s
        self.max_quote_age_s = max_quote_age_s
        self.max_spread = max_spread
        self.bankroll_usd = bankroll_usd
        self.log = log
        self.clock = clock
        if mode == "dry_run":
            self.events_path = os.path.join(workdir, "dry_run_events.jsonl")
            self.state_path = os.path.join(workdir, "state.json")
            self.receipts_dir = None
            self.ledger_path = None
        else:
            self.events_path = os.path.join(workdir, "live_events.jsonl")
            self.state_path = os.path.join(workdir, "state_live.json")
            self.receipts_dir = receipts_dir or REAL_RECEIPTS_DIR
            self.ledger_path = ledger_path or REAL_LEDGER
        self.notifier = Notifier(os.path.join(workdir, "pending_notifications.jsonl"),
                                 os.path.join(workdir, "notifications_acked.json"),
                                 allow_webhook=allow_webhook and mode == "live", log=log)

    def event(self, kind: str, **kw: Any) -> None:
        rec = {"ts": iso_pt(self.clock()), "mode": self.mode, "event": kind}
        rec.update(kw)
        locked_append_jsonl(self.events_path, rec)

    def run_once(self) -> dict:
        summary = {"mode": self.mode, "tickets": 0, "eligible": 0, "triggered": 0, "cashed_out": 0,
                   "skipped": {}, "snapshot_problem": None}
        try:
            with open(self.snapshot_path) as fh:
                snap = json.load(fh)
        except Exception as e:
            snap = None
            summary["snapshot_problem"] = f"snapshot unreadable: {type(e).__name__}"
        if summary["snapshot_problem"] is None:
            summary["snapshot_problem"] = snapshot_problem(snap, self.max_snapshot_age_s, self.clock())
        if summary["snapshot_problem"]:
            self.event("snapshot_skip", reason=summary["snapshot_problem"])
            self.log(f"[{self.mode}] skip cycle: {summary['snapshot_problem']}")
            summary["notify"] = self.notifier.deliver_pending()
            return summary

        state = State(self.state_path)
        gen = snap.get("generated_at")
        for row in snap["rows"]:
            if not isinstance(row, dict) or row.get("platform") != "Kalshi":
                continue
            summary["tickets"] += 1
            t = ticket_from_row(row, gen)
            try:
                self._handle(t, state, summary)
            except Exception as e:
                reason = f"error {type(e).__name__}"
                summary["skipped"][t.ticket_id] = reason
                self.event("ticket_error", ticket=t.ticket_id, error=reason,
                           trace=traceback.format_exc(limit=3)[-800:])
        summary["notify"] = self.notifier.deliver_pending()
        self.event("cycle", **{k: v for k, v in summary.items() if k != "notify"}, notify=summary["notify"])
        self.log(f"[{self.mode}] kalshi rows={summary['tickets']} eligible={summary['eligible']} "
                 f"triggered={summary['triggered']} cashed_out={summary['cashed_out']} "
                 f"pending_alerts={summary['notify']['pending']}")
        for k, v in summary["skipped"].items():
            self.log(f"    skip {k}: {v}")
        return summary

    def _skip(self, t: TicketSnapshot, summary: dict, reason: str) -> None:
        summary["skipped"][t.ticket_id] = reason
        self.event("ticket_skip", ticket=t.ticket_id, name=t.name, reason=reason)

    def _handle(self, t: TicketSnapshot, state: State, summary: dict) -> None:
        reason = ticket_skip_reason(t) or state.blocked(t.ticket_id)
        if reason:
            return self._skip(t, summary, reason)
        try:
            q = self.sell.obj.get_cashout_quote(t.ticker, float(t.contracts))
        except Exception as e:
            return self._skip(t, summary, f"quote error {type(e).__name__}")
        reason = quote_problem(t, q, max_spread=self.max_spread, max_quote_age_s=self.max_quote_age_s,
                               now=self.clock())
        if reason:
            return self._skip(t, summary, reason)
        summary["eligible"] += 1
        try:
            d = self.rule.obj.evaluate(t, q, self.bankroll_usd)
        except Exception as e:
            return self._skip(t, summary, f"trigger error {type(e).__name__}")
        if not isinstance(d, TriggerDecision) or d.cash_out is not True:
            why = d.reason if isinstance(d, TriggerDecision) else "trigger returned non-TriggerDecision"
            self.event("hold", ticket=t.ticket_id, name=t.name, net_proceeds_usd=q.net_proceeds_usd,
                       hit_prob=t.hit_prob, reason=why)
            return
        summary["triggered"] += 1
        self._cash_out(t, q, d, state, summary)

    @staticmethod
    def _proceeds_floor(t: TicketSnapshot, q: CashoutQuote, d: TriggerDecision) -> tuple:
        """min_proceeds_usd for execute_cashout.

        Default: the quoted net proceeds. If the trigger supplies min_proceeds_usd (CoS-093B hands
        off ce_hold_usd), use exactly that floor. Fail closed if it is invalid or above the quote.
        """
        quoted = float(q.net_proceeds_usd)
        floor = getattr(d, "min_proceeds_usd", None)
        if floor is None:
            return None, quoted
        floor = _num(floor)
        if floor is None or floor <= 0.0:
            return f"trigger min_proceeds_usd {getattr(d, 'min_proceeds_usd', None)} invalid; no sale", quoted
        if t.payout_usd is not None and floor >= float(t.payout_usd):
            return f"trigger min_proceeds_usd {floor} >= payout; no sale", quoted
        if floor > quoted + 1e-9:
            return f"trigger min_proceeds_usd {floor:.4f} > quoted net {quoted:.4f}; no sale", quoted
        return None, floor

    def _cash_out(self, t: TicketSnapshot, q: CashoutQuote, d: TriggerDecision, state: State,
                  summary: dict) -> None:
        coid = client_order_id_for(t)
        if state.blocked(t.ticket_id):
            return self._skip(t, summary, state.blocked(t.ticket_id))
        # Record the intent BEFORE any sell so a crash mid-sell can never lead to a second sell.
        state.mark(t.ticket_id, "pending", client_order_id=coid, mode=self.mode, ticker=t.ticker)
        floor_problem, min_proceeds = self._proceeds_floor(t, q, d)
        if floor_problem:
            state.mark(t.ticket_id, "rejected", error=floor_problem)
            return self._skip(t, summary, floor_problem)
        if self.mode == "dry_run" and not self.sell.is_stub:
            # Never send a sell through a real adapter in dry-run: simulate locally instead.
            x = CashoutExecution(t.ticker, coid, "dry_run", float(t.contracts), float(t.contracts),
                                 q.bid_price, q.gross_proceeds_usd, q.fee_usd, q.net_proceeds_usd,
                                 executed_at=q.quoted_at, dry_run=True)
        else:
            try:
                x = self.sell.obj.execute_cashout(t.ticker, float(t.contracts), min_proceeds, coid)
            except Exception as e:
                # Outcome unknown: block the ticket until reconciled (never retry blindly).
                state.mark(t.ticket_id, "unknown", error=type(e).__name__)
                self.event("execute_error", ticket=t.ticket_id, error=type(e).__name__)
                return self._skip(t, summary, f"execute error {type(e).__name__}; ticket blocked")
        if not isinstance(x, CashoutExecution):
            state.mark(t.ticket_id, "unknown", error="non-CashoutExecution result")
            return self._skip(t, summary, "execute returned non-CashoutExecution; ticket blocked")
        filled = _num(x.contracts_filled) or 0.0
        if x.status in ("rejected", "error") or filled <= 0:
            state.mark(t.ticket_id, "rejected", error=x.error)  # nothing sold: re-evaluate next cycle
            self.event("execute_rejected", ticket=t.ticket_id, status=x.status, error=x.error)
            return
        if self.mode == "live" and x.dry_run:
            state.mark(t.ticket_id, "unknown", error="adapter reported dry_run in live mode")
            return self._skip(t, summary, "adapter reported dry_run execution in live mode; blocked")
        full = filled + 1e-9 >= float(t.contracts)
        receipt, ledger = build_cashout_records(t, q, d, x, self.mode)
        if self.mode == "live":
            atomic_write_json(os.path.join(self.receipts_dir, receipt_filename(t, self.mode)), receipt)
            locked_append_jsonl(self.ledger_path, ledger)
        else:
            self.event("dry_run_cashout", receipt=receipt, ledger_row=ledger)
        state.mark(t.ticket_id, "sold" if full else "partial", contracts_filled=filled,
                   net_proceeds_usd=x.net_proceeds_usd)
        if not full:
            self.event("partial_fill", ticket=t.ticket_id, filled=filled, held=t.contracts)
        self.notifier.enqueue(locked_in_alert(t, receipt, self.mode))
        summary["cashed_out"] += 1
        self.log(f"    {'CASHED OUT' if self.mode == 'live' else 'DRY RUN would cash out'} "
                 f"{t.name}: net ${x.net_proceeds_usd}")


# ----------------------------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="CoS-093C auto-cash-out monitor (dry-run by default)")
    m = p.add_mutually_exclusive_group()
    m.add_argument("--dry-run", action="store_true", help="default; never sells, writes only here")
    m.add_argument("--live", action="store_true", help="refused unless every live guard passes")
    r = p.add_mutually_exclusive_group()
    r.add_argument("--once", action="store_true", help="one cycle (default)")
    r.add_argument("--loop", action="store_true", help="poll forever")
    p.add_argument("--interval", type=float, default=30.0, help="loop interval seconds (default 30)")
    p.add_argument("--snapshot", default=DEFAULT_SNAPSHOT)
    p.add_argument("--sell-adapter", default=None, help="CoS-093A module path or import path[:factory]")
    p.add_argument("--trigger-rule", default=None, help="CoS-093B module path or import path[:factory]")
    p.add_argument("--quotes", default=None, help="dry-run quotes JSON for the stub sell adapter")
    p.add_argument("--bankroll", type=float, default=None)
    p.add_argument("--max-snapshot-age", type=float, default=900.0)
    p.add_argument("--max-quote-age", type=float, default=120.0)
    p.add_argument("--max-spread", type=float, default=0.05)
    p.add_argument("--workdir", default=HERE, help="where monitor state/logs go (default: this dir)")
    p.add_argument("--ack", default=None, help="mark a queued notification id as delivered and exit")
    p.add_argument("--list-pending", action="store_true", help="print unacked notifications and exit")
    return p


def main(argv: Optional[list] = None) -> int:
    args = build_parser().parse_args(argv)
    os.makedirs(args.workdir, exist_ok=True)
    notifier = Notifier(os.path.join(args.workdir, "pending_notifications.jsonl"),
                        os.path.join(args.workdir, "notifications_acked.json"), allow_webhook=False)
    if args.ack:
        notifier.ack(args.ack)
        print(f"acked {args.ack}")
        return 0
    if args.list_pending:
        for p in notifier.pending():
            print(json.dumps(p))
        return 0

    try:
        sell = load_sell_adapter(args.sell_adapter, args.quotes)
        rule = load_trigger_rule(args.trigger_rule)
    except Exception as e:
        print(f"plugin load failed ({type(e).__name__}: {e}); refusing to run", file=sys.stderr)
        return 3

    mode = "dry_run"
    if args.live:
        reasons = live_guard(True, sell, rule)
        if reasons:
            print("REFUSED --live (fail-closed): " + "; ".join(reasons), file=sys.stderr)
            return 2
        mode = "live"

    mon = Monitor(workdir=args.workdir, snapshot_path=args.snapshot, sell=sell, rule=rule, mode=mode,
                  max_snapshot_age_s=args.max_snapshot_age, max_quote_age_s=args.max_quote_age,
                  max_spread=args.max_spread, bankroll_usd=args.bankroll,
                  allow_webhook=(mode == "live"))
    try:
        with SingleInstanceLock(os.path.join(args.workdir, "monitor.lock")):
            if args.loop:
                while True:
                    t0 = time.time()
                    try:
                        mon.run_once()
                    except Exception as e:
                        mon.event("cycle_error", error=type(e).__name__)
                        print(f"cycle error {type(e).__name__}", file=sys.stderr)
                    time.sleep(max(1.0, args.interval - (time.time() - t0)))
            else:
                mon.run_once()
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 4
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
