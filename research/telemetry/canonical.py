"""Derived, deduplicated reporting layer. The JSONL event store remains append-only.

Rebuilds only telemetry.db-owned canonical tables. Source databases are read-only.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from .attribution import (UNATTRIBUTED, explicit_agent, leg_agent, normalize_agent,
                          path_agent, ticket_agent)
from .emit import REPO_ROOT
from .games import GameIndex, game_key, iso, leg_tips, load, market_info, num, parse_ts, source_time
from .index import DEFAULT_DB_PATH, open_rw
from .schema import PT, deterministic_id, market_group_from_ticker, now_pt_iso, slate_date_from_ticker, sport_from_ticker

COMBO_FILLS = ("combo_fill", "accept_fill", "accept_fill_reconstructed", "kalshi_api_fill", "combo")
BANDS = ("0.85-0.95", "below_0.85", "above_0.95", "no_ask")


def ask_band(ask):
    a = num(ask)
    if a is None or a <= 0 or a > 1:
        return "no_ask"
    if a < 0.85 - 1e-9:
        return "below_0.85"
    if a <= 0.95 + 1e-9:
        return "0.85-0.95"
    return "above_0.95"


def js(v, default=None):
    if isinstance(v, (dict, list)):
        return v
    try:
        x = json.loads(v) if v else default
        return default if x is None else x
    except (TypeError, ValueError):
        return default


def pt(d):
    return d.astimezone(PT).isoformat(timespec="seconds") if d else None


def first(*vals):
    for v in vals:
        if v is not None and v != "":
            return v
    return None


def ident(v):
    if v is None or isinstance(v, (dict, list, bool)):
        return None
    s = str(v).strip()
    return s if s and s.lower() not in ("none", "null", "unknown") else None


def pool_files(root):
    r = Path(root)
    out = []
    if (r / "data/prewarm_pool").exists():
        out += sorted((r / "data/prewarm_pool").glob("pool_*.json"))
    if (r / "research/accel/grader/pool_snapshots").exists():
        out += sorted((r / "research/accel/grader/pool_snapshots").glob("*/*.json"))
    return out


def pool_legs(d):
    for l in d.get("legs") or []:
        if isinstance(l, dict):
            yield "kept", l
    dd = d.get("dropped_detail")
    if isinstance(dd, dict):
        for items in dd.values():
            if isinstance(items, list):
                for l in items:
                    if isinstance(l, dict):
                        yield "drop", l
    if isinstance(d.get("dropped"), list):
        for l in d["dropped"]:
            if isinstance(l, dict):
                yield "drop", l


class Sources:
    def __init__(self, root, gi):
        self.root = Path(root)
        self.gi = gi
        self.event = {}       # ticket/fill event id -> source record
        self.cand = {}        # candidate event id -> compact metadata
        self.extra = defaultdict(list)  # additional pool observations
        self.decisions_owner = {}
        self._read()

    def _bind(self, kind, eid, rec):
        self.event[eid] = rec

    def _cand(self, eid, l, t, reliable, owner=None, owner_key=None):
        tips = [(iso(x), k) for x, k in leg_tips(l)]
        m = {
            "ts": iso(t), "reliable": bool(reliable and t),
            "phase": str(l.get("phase") or "").lower(),
            "tips": tips, "owner": owner, "owner_key": owner_key,
        }
        a, b = explicit_agent(l)
        if a:
            m["agent"] = [a, b]
        self.cand[eid] = m

    def _read(self):
        r = self.root
        gi = self.gi
        for p in sorted((r / "data/real_bets").glob("*.json")):
            d = load(p)
            if not isinstance(d, dict):
                continue
            t, k = source_time(d)
            te = deterministic_id("ticket", "real_bets", p.name)
            rfq = d.get("rfq_id") or (d.get("rfq") if isinstance(d.get("rfq"), str) else None)
            fe = deterministic_id("fill", "real_bets", p.name, d.get("rfq_id") or d.get("order_id"))
            rec = self._record(d, t, k, te)
            rec["file"] = p.name
            for nested_key in ("placed", "receipt"):
                nd = d.get(nested_key)
                if isinstance(nd, list) and len(nd) == 1:
                    nd = nd[0]
                if isinstance(nd, dict) and ident(nd.get("tag")):
                    rec["nested_tag"] = ident(nd.get("tag"))
                    break
            rec["rfq_id"] = ident(rfq)
            self.event[te] = rec
            self.event[fe] = rec
            legs = d.get("legs") if isinstance(d.get("legs"), list) else []
            for l in legs:
                if not isinstance(l, dict):
                    continue
                tk = l.get("ticker") or l.get("market_ticker")
                side = str(l.get("side") or "").lower()
                if not tk or not side:
                    continue
                gi.add_hint(str(tk), l)
                self._cand(deterministic_id("candidate_leg", "real_bets", p.name, tk, side), l, t, True, rec, te)
                self.decisions_owner[deterministic_id("leg_decision", "real_bets", p.name, tk, side)] = rec

        cp = r / "data/real_kalshi_combos.jsonl"
        if cp.exists():
            with open(cp, errors="replace") as f:
                for idx, line in enumerate(f, 1):
                    try:
                        x = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(x, dict):
                        continue
                    ev = str(x.get("event") or x.get("source") or x.get("mode") or "")
                    if ev not in COMBO_FILLS:
                        continue
                    tid = str(x.get("ticket_id") or x.get("ticket") or x.get("id") or x.get("tag") or f"row_{idx}")
                    t, k = source_time(x)
                    te = deterministic_id("ticket", "combos", idx, tid)
                    fe = deterministic_id("fill", "combos", idx, x.get("rfq_id") or tid)
                    rec = self._record(x, t, k, te)
                    self.event[te] = rec
                    self.event[fe] = rec
                    for l in x.get("legs") or [] if isinstance(x.get("legs"), list) else []:
                        if isinstance(l, dict):
                            tk = l.get("ticker") or l.get("market_ticker")
                            if tk:
                                gi.add_hint(str(tk), l)

        seen = set()
        for p in pool_files(r):
            d = load(p)
            if not isinstance(d, dict):
                continue
            t = parse_ts(d.get("generated_pt"))
            for kind, l in pool_legs(d):
                tk = l.get("ticker") or l.get("market_ticker")
                side = str(l.get("side") or "").lower()
                if not tk or not side:
                    continue
                gi.add_hint(str(tk), l)
                sd = slate_date_from_ticker(tk) or (d.get("slate_dates") or [None])[0]
                eid = deterministic_id("candidate_leg", "pool_" + kind, sd, tk, side)
                if kind == "drop" or eid not in seen:
                    self._cand(eid, l, t, True)
                    seen.add(eid)
                # Retain later/earlier priced observations that the first-only backfill omitted.
                ask = num(first(l.get("side_ask"), l.get("ask")))
                if t and ask is not None and 0 < ask <= 1:
                    self.extra[(str(tk), side)].append({
                        "event_id": None, "ts_pt": pt(t), "slate_date": sd,
                        "ticker": str(tk), "side": side,
                        "sport": sport_from_ticker(tk, l.get("sport")),
                        "market_group": market_group_from_ticker(tk, l.get("kind")),
                        "line": num(first(l.get("line"), l.get("floor_strike"))),
                        "main_line": num(l.get("main_line")),
                        "model_p": num(l.get("model_p")),
                        "p_cal": num(first(l.get("p_cal"), l.get("p_recal"))),
                        "ask": ask, "model_source": l.get("prob_source") or l.get("model_source"),
                        "source": "pool_file:" + str(p.relative_to(r)),
                        "_meta": {"ts": iso(t), "reliable": True, "phase": str(l.get("phase") or "").lower(),
                                  "tips": [(iso(x), k) for x, k in leg_tips(l)]},
                    })

    def _record(self, d, t, k, te):
        # Older receipts store the purchase inside receipt/placed wrappers.
        nested = []
        if isinstance(d.get("receipt"), dict):
            nested.append(d["receipt"])
        if isinstance(d.get("placed"), dict):
            nested.append(d["placed"])
        if isinstance(d.get("placed"), list) and len(d["placed"]) == 1 and isinstance(d["placed"][0], dict):
            nested.append(d["placed"][0])
        if isinstance(d.get("rfq"), dict):
            nested.append(d["rfq"])
        for key, v in d.items():
            if key.startswith("correction_") and isinstance(v, dict) and v.get("order"):
                nested.append({**v, "order_id": v["order"]})
        if nested:
            flat = dict(d)
            for nd in nested:
                for key, v in nd.items():
                    target = {"rfq": "rfq_id", "market": "market_ticker", "order": "order_id"}.get(key, key)
                    if key == "legs":
                        continue
                    if flat.get(target) in (None, "", [], {}) or (target == "rfq_id" and isinstance(flat.get(target), dict)):
                        flat[target] = v
            d = flat
            if t is None:
                for key in ("filled_at_pt", "filled_at", "ts_pt", "placed_at", "ts", "created_time"):
                    for nd in nested:
                        tt = parse_ts(nd.get(key))
                        if tt:
                            t, k = tt, "nested." + key
                            break
                    if t:
                        break
        if isinstance(d.get("rfq"), str) and not d.get("rfq_id"):
            d = dict(d)
            d["rfq_id"] = d["rfq"]
        stake = None
        for key in ("all_in", "allin", "stake", "stake_allin", "actual_allin_cost"):
            stake = num(d.get(key))
            if stake is not None:
                break
        if stake is None:
            stake = num(d.get("cost_dollars"))
        if stake is None and num(d.get("cost")) is not None:
            stake = num(d.get("cost")) + (num(first(d.get("fee"), d.get("fees"))) or 0)
        legs = d.get("legs") if isinstance(d.get("legs"), list) else []
        ld = Counter(slate_date_from_ticker(l.get("ticker") or l.get("market_ticker"))
                     for l in legs if isinstance(l, dict) and (l.get("ticker") or l.get("market_ticker")))
        ld.pop(None, None)
        market = first(d.get("market_ticker"), d.get("ticker"), d.get("mve"), d.get("market"))
        return {
            "key": te, "ts": t, "time_source": k,
            "slate_date": d.get("slate_date") if isinstance(d.get("slate_date"), str) else None,
            "order_id": ident(d.get("order_id")),
            "rfq_id": ident(d.get("rfq_id")),
            "market": ident(market),
            "stake": stake, "fee": num(first(d.get("fee"), d.get("fees"))),
            "contracts": num(d.get("contracts")),
            "leg_days": [x for x, _ in ld.most_common()],
            "agent": ticket_agent(d),
            "paper": bool(d.get("paper") is True or d.get("dry_run") is True),
        }


def _base(fn):
    if not fn:
        return None
    s = fn[:-5] if fn.endswith(".json") else fn
    return re.sub(r"_(legs|receipt_orders|receipts|receipt)$", "", s)


def dedupe_tickets(events, src):
    """Group ticket and fill observations into purchases, never merging distinct orders."""
    nodes = {}
    fills = []
    for e in events:
        p = js(e["payload_json"], {})
        rec = src.event.get(e["event_id"]) if src else None
        if e["event_type"] == "ticket":
            t = parse_ts(e["ts_pt"])
            reliable = True
            if rec:
                t = rec["ts"]
                reliable = t is not None
            elif str(e.get("source") or "").startswith("backfill:"):
                reliable = False
            key = ("t", e["event_id"])
            nodes[key] = {
                "key": e["event_id"], "ticket_event": e["event_id"], "fills": [],
                "ticket_id": str(p.get("ticket_id") or e["event_id"]),
                "ts": t, "fallback_ts": parse_ts(e["ts_pt"]), "reliable": reliable,
                "time_source": rec["time_source"] if rec else ("live" if reliable else None),
                "slate": e.get("slate_date"), "source": e.get("source"),
                "payload": p, "rec": rec,
            }
            n = nodes[key]
            n["orders"] = {x for x in [rec.get("order_id") if rec else ident(p.get("order_id"))] if x}
            n["rfqs"] = {x for x in [rec.get("rfq_id") if rec else ident(p.get("rfq_id"))] if x}
            n["markets"] = {x for x in [rec.get("market") if rec else ident(p.get("market_ticker"))] if x}
        else:
            fills.append((e, p, rec))

    by_te = {n["ticket_event"]: k for k, n in nodes.items()}
    live = defaultdict(list)
    for k, n in nodes.items():
        ekeys = (n["source"], n["ticket_id"])
        live[ekeys].append(k)
    for e, p, rec in fills:
        k = by_te.get(rec["key"]) if rec else None
        if k is None and not rec:
            cands = live.get((e.get("source"), str(p.get("ticket_id"))), [])
            exact = []
            for ck in cands:
                n = nodes[ck]
                if n["fallback_ts"] == parse_ts(e["ts_pt"]):
                    exact.append(ck)
            if len(exact) == 1:
                k = exact[0]
            elif len(cands) == 1:
                k = cands[0]
        if k is None:
            t = rec["ts"] if rec else parse_ts(e["ts_pt"])
            k = ("f", e["event_id"])
            nodes[k] = {
                "key": e["event_id"], "ticket_event": None, "fills": [],
                "ticket_id": str(p.get("ticket_id") or e["event_id"]),
                "ts": t, "fallback_ts": parse_ts(e["ts_pt"]),
                "reliable": bool(t) and (bool(rec) or not str(e.get("source") or "").startswith("backfill:")),
                "time_source": rec["time_source"] if rec else None,
                "slate": e.get("slate_date"), "source": e.get("source"),
                "payload": {"ticket_id": p.get("ticket_id"), "placed": True}, "rec": rec,
                "orders": set(), "rfqs": set(), "markets": set(),
            }
        n = nodes[k]
        n["fills"].append((e, p))
        for field, dest in (("order_id", "orders"), ("rfq_id", "rfqs"), ("market_ticker", "markets")):
            v = ident(p.get(field))
            if v:
                n[dest].add(v)

    keys = list(nodes)
    parent = {k: k for k in keys}
    sets = {k: {"orders": set(nodes[k]["orders"]), "rfqs": set(nodes[k]["rfqs"])} for k in keys}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    def union(a, b, by_order=False):
        a, b = find(a), find(b)
        if a == b:
            return
        sa, sb = sets[a], sets[b]
        if sa["orders"] and sb["orders"] and not (sa["orders"] & sb["orders"]):
            return
        same_order = bool(sa["orders"] & sb["orders"])
        if not same_order and sa["rfqs"] and sb["rfqs"] and not (sa["rfqs"] & sb["rfqs"]):
            return
        parent[b] = a
        sa["orders"] |= sb["orders"]
        sa["rfqs"] |= sb["rfqs"]

    def date_of(n):
        rec = n["rec"] or {}
        if rec.get("slate_date"):
            return rec["slate_date"]
        if n["reliable"] and n["ts"]:
            return n["ts"].astimezone(PT).date().isoformat()
        if rec.get("leg_days"):
            return rec["leg_days"][0]
        fn = rec.get("file") or ""
        m = re.search(r"20\d\d-\d\d-\d\d", fn)
        if m:
            return m.group(0)
        m = re.search(r"_(20\d{6})(?:_|\.)", fn)
        if m:
            s = m.group(1)
            return f"{s[:4]}-{s[4:6]}-{s[6:]}"
        return n["slate"]

    for field in ("orders", "rfqs"):
        groups = defaultdict(list)
        for k in keys:
            for v in nodes[k][field]:
                groups[v].append(k)
        for ks in groups.values():
            for k in ks[1:]:
                union(ks[0], k, by_order=(field == "orders"))

    files = defaultdict(list)
    for k in keys:
        rec = nodes[k]["rec"] or {}
        b = _base(rec.get("file"))
        if b:
            files[b].append(k)
    for ks in files.values():
        for k in ks[1:]:
            union(ks[0], k)

    generic = {"unknown", "none", "real:kalshi", "real:kalshi_single", ""}
    byid = defaultdict(list)
    for k in keys:
        tid = nodes[k]["ticket_id"]
        aliases = {tid}
        nested_tag = (nodes[k]["rec"] or {}).get("nested_tag")
        if nested_tag:
            aliases.add(nested_tag)
        for tid in aliases:
            if tid.lower() not in generic and (not re.fullmatch(r"T\d+b?", tid, re.I) or nested_tag):
                byid[tid].append(k)
    for tid, ks in byid.items():
        for i in range(len(ks)):
            for j in range(i + 1, len(ks)):
                a, b = nodes[ks[i]], nodes[ks[j]]
                da, db = date_of(a), date_of(b)
                same_day = da is not None and da == db
                same_market = bool(a["markets"] & b["markets"])
                if same_day or same_market:
                    union(ks[i], ks[j])

    # Older _legs files can be companions to a single purchase in the same market.
    # Merge only if the companion has no financial identity and exactly one purchase matches.
    preliminary = defaultdict(list)
    for k in keys:
        preliminary[find(k)].append(k)

    def bare(ks):
        for k in ks:
            n = nodes[k]
            rec = n["rec"] or {}
            fn = rec.get("file") or ""
            p = n["payload"]
            if not fn.endswith("_legs.json") or n["orders"] or n["rfqs"] or n["fills"]:
                return False
            if num(p.get("stake")) is not None or rec.get("stake") is not None:
                return False
        return True

    groups_before = dict(preliminary)
    for ga, ka in groups_before.items():
        if not bare(ka):
            continue
        ma = {m for k in ka for m in nodes[k]["markets"]}
        if len(ma) != 1:
            continue
        matches = []
        for gb, kb in groups_before.items():
            if ga == gb or bare(kb):
                continue
            mb = {m for k in kb for m in nodes[k]["markets"]}
            if ma & mb:
                matches.append(kb[0])
        if len(matches) == 1:
            union(matches[0], ka[0])

    grouped = defaultdict(list)
    for k in keys:
        grouped[find(k)].append(nodes[k])

    priority = {"backfill:real_bets": 0, "hook:fast_parlay_placer": 1, "backfill:real_kalshi_combos": 2}
    out = []
    for ns in grouped.values():
        def rank(n):
            p = n["payload"]
            return (0 if n["reliable"] else 1, 0 if p.get("legs") else 1,
                    priority.get(n["source"], 3), n["key"])
        ns.sort(key=rank)
        top = ns[0]
        timed = [n for n in ns if n["reliable"] and n["ts"]]
        tn = min(timed, key=lambda n: n["ts"]) if timed else top
        day = None
        # Keep an explicitly recorded slate; otherwise use corrected placement day.
        explicit = [n["rec"]["slate_date"] for n in ns if n["rec"] and n["rec"].get("slate_date")]
        if explicit:
            day = explicit[0]
        elif timed:
            day = tn["ts"].astimezone(PT).date().isoformat()
        else:
            day = date_of(top)

        fill_amounts = [num(p.get("all_in")) for n in ns for _, p in n["fills"]]
        ticket_amounts = [num(n["payload"].get("stake")) for n in ns]
        source_amounts = [n["rec"].get("stake") for n in ns if n["rec"]]
        amount = first(*fill_amounts, *ticket_amounts, *source_amounts)
        fills = [(e, p) for n in ns for e, p in n["fills"]]
        legs = []
        legseen = set()
        for n in ns:
            for l in n["payload"].get("legs") or []:
                if isinstance(l, dict) and l.get("ticker"):
                    lk = (str(l["ticker"]), str(l.get("side") or "").lower())
                    if lk not in legseen:
                        legseen.add(lk)
                        legs.append(l)
        orders = sorted({o for n in ns for o in n["orders"]})
        rfqs = sorted({o for n in ns for o in n["rfqs"]})
        markets = sorted({o for n in ns for o in n["markets"]})
        contracts = first(*[num(n["payload"].get("contracts")) for n in ns],
                          *[num(p.get("contracts")) for _, p in fills])
        fnames = [n["rec"]["file"] for n in ns if n["rec"] and n["rec"].get("file")]
        status = "placed"
        placed_flags = [bool(n["payload"].get("placed", True)) for n in ns if n["ticket_event"]]
        if any(n["rec"] and n["rec"].get("paper") for n in ns):
            status = "paper"
        elif placed_flags and not any(placed_flags):
            status = "not_placed"
        elif fnames and all(re.search(r"blocked|declined|preplace_inventory|summary|cashout.*attempt", f, re.I) for f in fnames) \
                and not fills and amount is None:
            status = "non_ticket"
        elif not legs and not fills and amount is None and not orders and not rfqs and not contracts and not markets:
            status = "non_ticket"

        agents = []
        for n in ns:
            ai = n["rec"]["agent"] if n["rec"] else ticket_agent(n["payload"], n["source"])
            if ai[0] != UNATTRIBUTED:
                agents.append(ai)
        agents.sort(key=lambda a: 0 if a[1].startswith("explicit") else 1)
        agent = agents[0] if agents else (UNATTRIBUTED, "unattributed")
        eids = sorted([n["ticket_event"] for n in ns if n["ticket_event"]] + [e["event_id"] for e, _ in fills])
        cid = orders[0] if len(orders) == 1 else hashlib.sha1(
            "|".join(sorted(n["key"] for n in ns)).encode()).hexdigest()[:24]
        out.append({
            "canonical_id": cid, "ticket_id": top["ticket_id"], "slate_date": day,
            "ts_pt": pt(tn["ts"] if tn["ts"] else tn["fallback_ts"]),
            "time_verified": int(bool(timed)), "status": status,
            "stake": amount, "fee": first(*[num(n["payload"].get("fee")) for n in ns],
                                          *[num(p.get("fee")) for _, p in fills],
                                          *[n["rec"].get("fee") for n in ns if n["rec"]]),
            "contracts": contracts,
            "has_fill": int(bool(fills) or bool(orders)),
            "order_id": orders[0] if orders else None,
            "rfq_id": rfqs[0] if rfqs else None,
            "market_ticker": markets[0] if markets else None,
            "tier": first(*[n["payload"].get("tier") for n in ns]),
            "agent": agent[0], "agent_attribution": agent[1],
            "legs_json": json.dumps(legs, separators=(",", ":")),
            "event_ids_json": json.dumps(eids),
            "ticket_records": sum(1 for n in ns if n["ticket_event"]),
            "fill_records": len(fills),
            "aliases_json": json.dumps(sorted({n["ticket_id"] for n in ns})),
        })
    return out


DDL = """
CREATE TABLE IF NOT EXISTS canonical_tickets (
 canonical_id TEXT PRIMARY KEY, ticket_id TEXT, slate_date TEXT, ts_pt TEXT, time_verified INTEGER,
 status TEXT, stake REAL, fee REAL, contracts REAL, has_fill INTEGER, order_id TEXT, rfq_id TEXT,
 market_ticker TEXT, tier TEXT, agent TEXT, agent_attribution TEXT, legs_json TEXT, event_ids_json TEXT,
 ticket_records INTEGER, fill_records INTEGER, aliases_json TEXT,
 result TEXT, pnl REAL
);
CREATE TABLE IF NOT EXISTS canonical_legs (
 ticker TEXT NOT NULL, side TEXT NOT NULL, slate_date TEXT, sport TEXT, market_group TEXT,
 line REAL, main_line REAL, model_p REAL, p_cal REAL, ask REAL, ask_band TEXT,
 model_source TEXT, probability_kind TEXT, snapshot_event_id TEXT, snapshot_ts TEXT,
 snapshot_source TEXT, tip_utc TEXT, tip_source TEXT, minutes_to_start REAL, pregame_status TEXT,
 snapshot_count INTEGER, pregame_snapshots INTEGER, post_tip_snapshots INTEGER, unknown_time_snapshots INTEGER,
 decision TEXT, ticket_id TEXT, ticket_ids_json TEXT, skip_gate TEXT, skip_reason TEXT,
 result TEXT, kalshi_result TEXT, outcome_conflict INTEGER, box_score_json TEXT, box_agrees INTEGER,
 game_key TEXT, agent TEXT, agent_attribution TEXT, placed_by TEXT,
 PRIMARY KEY(ticker, side)
);
CREATE INDEX IF NOT EXISTS idx_canon_legs_day ON canonical_legs(slate_date);
CREATE INDEX IF NOT EXISTS idx_canon_tickets_day ON canonical_tickets(slate_date);
CREATE TABLE IF NOT EXISTS canonical_meta (key TEXT PRIMARY KEY, value TEXT);
"""


def market_probability(source):
    s = str(source or "").lower()
    if not s:
        return "unknown"
    if s in ("sharp", "market_fallback", "kalshi_mid_market_implied", "live_market_price") or "no_admitted" in s:
        return "market"
    if s == "no_model_p":
        return "none"
    return "model"


def resolve_outcomes(conn):
    grouped = defaultdict(list)
    for r in conn.execute("SELECT rowid,* FROM outcomes WHERE entity_type='leg' AND ticker IS NOT NULL AND side IS NOT NULL"):
        grouped[(r["ticker"], str(r["side"]).lower())].append(r)
    out = {}
    for k, rows in grouped.items():
        final = [r for r in rows if r["result"] in ("hit", "miss", "void", "scalar")]
        kalshi = [r for r in final if r["kalshi_result"] in ("yes", "no", "void", "scalar")]
        # Official Kalshi settlements outrank derived grades; latest official settlement wins.
        pool = kalshi or final
        original = [r for r in pool if r["grade_source"] != "telemetry:box_enrichment"] or pool
        best = max(original, key=lambda r: (parse_ts(r["graded_at"]) or dt.datetime.min.replace(tzinfo=dt.timezone.utc),
                                            r["rowid"])) if original else None
        boxes = [r for r in rows if r["box_score_json"]]
        boxrow = max(boxes, key=lambda r: (1 if r["grade_source"] == "telemetry:box_enrichment" else 0, r["rowid"])) if boxes else None
        out[k] = {
            "result": best["result"] if best else "pending",
            "kalshi_result": first(*[r["kalshi_result"] for r in reversed(kalshi)]) if kalshi else None,
            "conflict": int(len({r["result"] for r in final}) > 1),
            "box": js(boxrow["box_score_json"], None) if boxrow else None,
        }
    return out


def ticket_settlements(conn, tickets):
    by_alias = defaultdict(list)
    for t in tickets:
        for a in js(t["aliases_json"], []):
            by_alias[a].append(t)
    result = {}
    ambiguous = 0
    for r in conn.execute("SELECT rowid,* FROM outcomes WHERE entity_type='ticket' ORDER BY rowid"):
        cs = by_alias.get(r["ticket_id"], [])
        if len(cs) != 1:
            same = [t for t in cs if t["slate_date"] == r["slate_date"]]
            if len(same) == 1:
                cs = same
            else:
                if len(cs) > 1:
                    ambiguous += 1
                continue
        t = cs[0]
        result[t["canonical_id"]] = (r["result"], r["pnl"])
    return result, ambiguous


def classify(t, tip, reliable=True, phase=""):
    if phase == "live":
        return "post_tip"
    if not t or not reliable:
        return "unknown_time"
    if not tip:
        return "unknown_tip"
    return "pregame" if t < tip else "post_tip"


def rebuild(root=REPO_ROOT, db_path=DEFAULT_DB_PATH, gi=None, sources=None):
    import sqlite3
    root = Path(root)
    gi = gi or GameIndex(root)
    src = sources or Sources(root, gi)
    ro = sqlite3.connect(f"file:{Path(db_path).resolve()}?mode=ro", uri=True, timeout=30)
    ro.row_factory = sqlite3.Row
    try:
        tf = [dict(r) for r in ro.execute(
            "SELECT event_id,event_type,ts_pt,slate_date,source,payload_json FROM events WHERE event_type IN ('ticket','fill')")]
        tickets = dedupe_tickets(tf, src)
        del tf
        event_ticket = {}
        name_tickets = defaultdict(list)
        for t in tickets:
            for eid in js(t["event_ids_json"], []):
                event_ticket[eid] = t
            for a in js(t["aliases_json"], []):
                name_tickets[a].append(t)
        settlements, ambiguous_settlements = ticket_settlements(ro, tickets)
        for t in tickets:
            t["result"], t["pnl"] = settlements.get(t["canonical_id"], (None, None))

        candidates = defaultdict(list)
        raw_candidate_count = 0
        old_keys = set()
        for r in ro.execute("SELECT * FROM candidate_legs"):
            raw_candidate_count += 1
            c = dict(r)
            c["side"] = str(c["side"]).lower()
            candidates[(c["ticker"], c["side"])].append(c)
            old_keys.add((c["ticker"], c["side"], c["slate_date"]))
        live_agents = {}
        for r in ro.execute(
            "SELECT event_id,json_extract(payload_json,'$.agent'),json_extract(payload_json,'$.agent_attribution') "
            "FROM events WHERE event_type='candidate_leg' AND source LIKE 'hook:%' "
            "AND json_extract(payload_json,'$.agent') IS NOT NULL"
        ):
            if r[1] and r[1] != UNATTRIBUTED:
                live_agents[r[0]] = [r[1], r[2] or "explicit:agent"]
        decisions = defaultdict(list)
        for r in ro.execute("SELECT * FROM leg_decisions"):
            d = dict(r)
            decisions[(d["ticker"], str(d["side"]).lower())].append(d)
        skip_agents = {}
        for r in ro.execute(
            "SELECT event_id,json_extract(payload_json,'$.agent'),json_extract(payload_json,'$.agent_attribution') "
            "FROM events WHERE event_type='leg_decision' AND json_extract(payload_json,'$.decision')='skipped'"
        ):
            if r[1] and r[1] != UNATTRIBUTED:
                skip_agents[r[0]] = [r[1], r[2] or "process:skip_decision"]
        outcomes = resolve_outcomes(ro)
    finally:
        ro.close()

    audit = Counter()
    legs = []
    for key in sorted(set(candidates) | set(decisions)):
        tk, side = key
        cs = candidates.get(key, [])
        ds = decisions.get(key, [])
        if not cs:
            audit["decision_only_legs"] += 1
        g = gi.match(tk)
        tip, tip_source = gi.tip(tk, g) if g else (None, None)

        def meta(c):
            if "_meta" in c:
                return c["_meta"]
            m = src.cand.get(c["event_id"])
            if m:
                return m
            f = js(c.get("features_json"), {})
            f = f if isinstance(f, dict) else {}
            t = parse_ts(c["ts_pt"])
            snap = parse_ts(f.get("snapshot_ts"))
            # Use the later timestamp if the event and its recorded snapshot disagree.
            if snap and t and snap > t:
                t = snap
            reliable = not str(c.get("source") or "").startswith("backfill:")
            tt = parse_ts(f.get("recorded_tip_utc") or f.get("tip_ts"))
            name = f.get("recorded_tip_source") or "recorded_tip"
            out = {"ts": iso(t), "reliable": reliable and t is not None,
                   "phase": str(f.get("phase") or "").lower(),
                   "tips": [(iso(tt), name)] if tt else []}
            if c["event_id"] in live_agents:
                out["agent"] = live_agents[c["event_id"]]
            return out

        allobs = list(cs)
        extras = src.extra.get(key, [])
        if not tip:
            explicit = []
            fallback = []
            for c in cs + extras[:20]:
                for tv, name in meta(c).get("tips", []):
                    tt = parse_ts(tv)
                    if tt:
                        (explicit if name in ("game_tip_utc", "tip", "tip_pt") else fallback).append((tt, name))
            if explicit:
                tip, tip_source = min(explicit)
            elif fallback:
                tip, tip_source = min(fallback)

        def state(c):
            m = meta(c)
            t = parse_ts(m.get("ts"))
            local_tip = tip
            for tv, name in m.get("tips", []):
                if name in ("game_tip_utc", "tip", "tip_pt"):
                    tt = parse_ts(tv)
                    if tt and (local_tip is None or tt < local_tip):
                        local_tip = tt
            return classify(t, local_tip, m.get("reliable", False), m.get("phase", "")), t, local_tip

        evaluated = []
        for c in allobs:
            st, t, lt = state(c)
            evaluated.append((c, st, t, lt, False))
        counts = Counter(st for _, st, _, _, _ in evaluated)
        audit["candidate_snapshots"] += len(evaluated)
        for st, n in counts.items():
            audit["candidate_snapshots_" + st] += n

        taken_tickets = []
        taken = False
        for d in ds:
            if d["decision"] != "taken":
                continue
            t = None
            rec = src.decisions_owner.get(d["event_id"])
            if rec:
                t = event_ticket.get(rec["key"])
            if t is None and d.get("ticket_id"):
                possible = [x for x in name_tickets.get(str(d["ticket_id"]), []) if x["status"] == "placed"]
                exact = [x for x in possible if x["slate_date"] == d["slate_date"]]
                if len(exact) == 1:
                    t = exact[0]
                elif len(possible) == 1:
                    t = possible[0]
            if t is not None and t["status"] != "placed":
                audit["taken_decisions_on_nonplaced_tickets"] += 1
                continue
            taken = True
            if t is not None and t not in taken_tickets:
                taken_tickets.append(t)

        # A ticket recorded only in the combos ledger still makes its legs taken.
        if not cs and not ds:
            continue

        def choice_rank(x):
            c, st, t, lt, extra = x
            priced = ask_band(c.get("ask")) != "no_ask"
            receipt = str(c.get("source") or "") in ("backfill:real_bets", "hook:fast_parlay_placer")
            return (
                1 if st == "pregame" else 0,
                1 if priced else 0,
                1 if taken and receipt else 0,
                t.timestamp() if t else 0,
                0 if extra else 1,
                str(c.get("event_id") or ""),
            )

        stored_pre = [x for x in evaluated if x[1] == "pregame"]
        # Recover a pregame price only when stored telemetry has none.
        if extras and not any(ask_band(x[0].get("ask")) != "no_ask" for x in stored_pre):
            recovered = []
            for c in extras:
                st, t, lt = state(c)
                if st == "pregame":
                    recovered.append((c, st, t, lt, True))
            if recovered:
                evaluated.append(max(recovered, key=choice_rank))
                audit["legs_recovered_from_other_pool_snapshots"] += 1

        chosen = max(evaluated, key=choice_rank) if evaluated else None
        c = chosen[0] if chosen else {}
        st = chosen[1] if chosen else "unknown_time"
        snap_t = chosen[2] if chosen else None
        used_tip = chosen[3] if chosen and chosen[3] else tip

        # If the priced decision snapshot has no model value, use an earlier/pregame
        # model observation, kept auditable by recording its source is unnecessary:
        # keep snapshots atomic instead.
        decision = "taken" if taken else ("passed_gate" if any(d["decision"] == "passed_gate" for d in ds) else "skipped")
        skips = [d for d in ds if d["decision"] == "skipped"]
        skips.sort(key=lambda d: (parse_ts(d["ts_pt"]) or dt.datetime.min.replace(tzinfo=dt.timezone.utc)))
        skip = skips[-1] if skips else {}
        o = outcomes.get(key, {})
        box = o.get("box")
        result = o.get("result", "pending")
        agrees = None
        if isinstance(box, dict) and box.get("box_result") and result in ("hit", "miss"):
            agrees = int(box["box_result"] == result)

        m = meta(c) if c else {}
        agent = (UNATTRIBUTED, "unattributed")
        if m.get("agent"):
            agent = tuple(m["agent"])
        elif decision == "taken":
            tas = [(t["agent"], t["agent_attribution"]) for t in taken_tickets if t["agent"] != UNATTRIBUTED]
            uniq = {a for a, _ in tas}
            if len(uniq) == 1:
                agent = min(tas, key=lambda a: 0 if a[1].startswith("explicit") else 1)
            elif len(uniq) > 1:
                agent = (UNATTRIBUTED, "multiple_agents")
        # Process fallback records who wrote an event; a taken leg still prefers
        # the agent responsible for placing its ticket.
        if decision == "taken" and str(agent[1] or "").startswith("process:"):
            tas = [(t["agent"], t["agent_attribution"]) for t in taken_tickets if t["agent"] != UNATTRIBUTED]
            explicit_tas = [x for x in tas if not str(x[1] or "").startswith("process:")]
            if len({x[0] for x in explicit_tas}) == 1:
                agent = min(explicit_tas, key=lambda x: 0 if x[1].startswith("explicit") else 1)
        if agent[0] == UNATTRIBUTED and decision == "skipped" and skip:
            skip_agent = skip_agents.get(skip.get("event_id"))
            if skip_agent:
                agent = tuple(skip_agent)
        if agent[0] == UNATTRIBUTED and agent[1] != "multiple_agents":
            agent = leg_agent(c)
        placed_by = sorted({t["agent"] for t in taken_tickets if t["agent"] != UNATTRIBUTED})

        sp = str(c.get("sport") or sport_from_ticker(tk) or "other").upper()
        sp = {"CFB": "NCAAF", "CBB": "NCAAB"}.get(sp, sp)
        mg = c.get("market_group") or market_group_from_ticker(tk)
        info = market_info(tk)
        if info["kind"] == "prop":
            mg = "player_prop" if "PROT" in tk.split("-")[0] else "player_prop_unprotected"
        ask = num(c.get("ask"))
        if ask_band(ask) == "no_ask":
            ask = None
        mp, pc = num(c.get("model_p")), num(c.get("p_cal"))
        pk = market_probability(c.get("model_source")) if (mp is not None or pc is not None) else "none"
        sd = slate_date_from_ticker(tk) or c.get("slate_date") or next((d["slate_date"] for d in ds if d["slate_date"]), None)
        nonpre_latest = None
        if cs:
            latest = max(cs, key=lambda x: (parse_ts(x["ts_pt"]) or dt.datetime.min.replace(tzinfo=dt.timezone.utc)))
            if state(latest)[0] != "pregame":
                audit["legs_whose_latest_snapshot_is_not_verified_pregame"] += 1
                if st == "pregame":
                    audit["legs_replaced_nonpregame_latest_with_pregame"] += 1
        legs.append({
            "ticker": tk, "side": side, "slate_date": sd, "sport": sp, "market_group": mg,
            "line": c.get("line"), "main_line": c.get("main_line"), "model_p": mp, "p_cal": pc,
            "ask": ask, "ask_band": ask_band(ask), "model_source": c.get("model_source"),
            "probability_kind": pk,
            "snapshot_event_id": c.get("event_id"), "snapshot_ts": pt(snap_t),
            "snapshot_source": c.get("source"), "tip_utc": iso(used_tip), "tip_source": tip_source,
            "minutes_to_start": round((used_tip - snap_t).total_seconds() / 60, 2) if used_tip and snap_t else None,
            "pregame_status": st, "snapshot_count": len(cs), "pregame_snapshots": counts["pregame"],
            "post_tip_snapshots": counts["post_tip"],
            "unknown_time_snapshots": counts["unknown_time"] + counts["unknown_tip"],
            "decision": decision,
            "ticket_id": taken_tickets[0]["ticket_id"] if taken_tickets else None,
            "ticket_ids_json": json.dumps([t["ticket_id"] for t in taken_tickets]),
            "skip_gate": skip.get("skip_gate") or skip.get("gate"), "skip_reason": skip.get("reason"),
            "result": result, "kalshi_result": o.get("kalshi_result"),
            "outcome_conflict": o.get("conflict", 0),
            "box_score_json": json.dumps(box, separators=(",", ":"), default=str) if box else None,
            "box_agrees": agrees,
            "game_key": (f"{sp}:{g['game_id']}" if g else f"{sp}:{game_key(tk) or tk}"),
            "agent": agent[0], "agent_attribution": agent[1],
            "placed_by": ", ".join(placed_by) if placed_by else None,
        })

    # Include legs that exist only on canonical tickets (e.g. combos-only records).
    existing = {(l["ticker"], l["side"]) for l in legs}
    missing = {}
    for t in tickets:
        if t["status"] != "placed":
            continue
        for l in js(t["legs_json"], []):
            k = (str(l.get("ticker") or ""), str(l.get("side") or "").lower())
            if not k[0] or k[1] not in ("yes", "no"):
                continue
            if k not in existing:
                missing.setdefault(k, []).append((t, l))
    legmap = {(l["ticker"], l["side"]): l for l in legs}
    for t in tickets:
        if t["status"] != "placed":
            continue
        for l in js(t["legs_json"], []):
            k = (str(l.get("ticker") or ""), str(l.get("side") or "").lower())
            row = legmap.get(k)
            if row is not None:
                ids = js(row["ticket_ids_json"], [])
                if t["ticket_id"] not in ids:
                    ids.append(t["ticket_id"])
                    row["ticket_ids_json"] = json.dumps(ids)
                if row["decision"] != "taken":
                    row["decision"] = "taken"
                    row["ticket_id"] = t["ticket_id"]
                    audit["legs_marked_taken_from_ticket"] += 1
                    if row["agent"] == UNATTRIBUTED and t["agent"] != UNATTRIBUTED:
                        row["agent"], row["agent_attribution"] = t["agent"], t["agent_attribution"]
                if not row["ticket_id"]:
                    row["ticket_id"] = t["ticket_id"]
                if t["agent"] != UNATTRIBUTED:
                    pb = set((row["placed_by"] or "").split(", ")) - {""}
                    pb.add(t["agent"])
                    row["placed_by"] = ", ".join(sorted(pb))
    for k, vals in missing.items():
        t, l = vals[-1]
        tk, side = k
        g = gi.match(tk)
        tip, tipsrc = gi.tip(tk, g) if g else gi.tip(tk)
        snap = parse_ts(t["ts_pt"]) if t["time_verified"] else None
        o = outcomes.get(k, {})
        box = o.get("box")
        res = o.get("result", "pending")
        sp = sport_from_ticker(tk)
        ask = num(l.get("ask"))
        legs.append({
            "ticker": tk, "side": side, "slate_date": slate_date_from_ticker(tk) or t["slate_date"],
            "sport": sp, "market_group": market_group_from_ticker(tk), "line": None, "main_line": None,
            "model_p": num(l.get("model_p")), "p_cal": num(l.get("p_cal")),
            "ask": ask if ask_band(ask) != "no_ask" else None, "ask_band": ask_band(ask),
            "model_source": None, "probability_kind": "unknown" if first(l.get("model_p"), l.get("p_cal")) is not None else "none",
            "snapshot_event_id": None, "snapshot_ts": pt(snap), "snapshot_source": "canonical_ticket",
            "tip_utc": iso(tip), "tip_source": tipsrc,
            "minutes_to_start": round((tip - snap).total_seconds() / 60, 2) if tip and snap else None,
            "pregame_status": classify(snap, tip, bool(t["time_verified"])),
            "snapshot_count": 0, "pregame_snapshots": 0, "post_tip_snapshots": 0, "unknown_time_snapshots": 0,
            "decision": "taken", "ticket_id": t["ticket_id"],
            "ticket_ids_json": json.dumps(sorted({v[0]["ticket_id"] for v in vals})),
            "skip_gate": None, "skip_reason": None, "result": res, "kalshi_result": o.get("kalshi_result"),
            "outcome_conflict": o.get("conflict", 0),
            "box_score_json": json.dumps(box, separators=(",", ":"), default=str) if box else None,
            "box_agrees": int(box["box_result"] == res) if isinstance(box, dict) and box.get("box_result") and res in ("hit", "miss") else None,
            "game_key": f"{sp}:{g['game_id']}" if g else f"{sp}:{game_key(tk) or tk}",
            "agent": t["agent"], "agent_attribution": t["agent_attribution"],
            "placed_by": t["agent"] if t["agent"] != UNATTRIBUTED else None,
        })
    audit["legs_added_from_ticket_only"] = len(missing)

    equivalent = defaultdict(list)
    for l in legs:
        parts = l["ticker"].split("-")
        parts[0] = re.sub(r"PROT$", "", parts[0])
        equivalent[("-".join(parts), l["side"])].append(l)
    eq = [v for v in equivalent.values() if len(v) > 1]

    audit_out = {
        **dict(audit),
        "generated_pt": now_pt_iso(),
        "raw_candidate_events": raw_candidate_count,
        "previous_ticker_side_slate_keys": len(old_keys),
        "canonical_legs": len(legs),
        "legs_previously_split_across_slates": len(old_keys) - len({(a, b) for a, b, _ in old_keys}),
        "protected_unprotected_equivalent_groups": len(eq),
        "canonical_legs_by_pregame_status": dict(Counter(l["pregame_status"] for l in legs)),
        "raw_ticket_events": sum(t["ticket_records"] for t in tickets),
        "raw_fill_events": sum(t["fill_records"] for t in tickets),
        "canonical_ticket_status": dict(Counter(t["status"] for t in tickets)),
        "canonical_fills": sum(t["has_fill"] for t in tickets if t["status"] == "placed"),
        "placed_tickets_without_stake": sum(1 for t in tickets if t["status"] == "placed" and t["stake"] is None),
        "placed_tickets_without_verified_time": sum(1 for t in tickets if t["status"] == "placed" and not t["time_verified"]),
        "ambiguous_ticket_settlements": ambiguous_settlements,
        "conflicting_leg_outcomes": sum(l["outcome_conflict"] for l in legs),
        "box_score_disagreements": sum(1 for l in legs if l["box_agrees"] == 0),
    }

    conn = open_rw(db_path)
    try:
        conn.executescript(DDL)
        with conn:
            conn.execute("DELETE FROM canonical_tickets")
            conn.execute("DELETE FROM canonical_legs")
            for table, rows in (("canonical_tickets", tickets), ("canonical_legs", legs)):
                if rows:
                    cols = list(rows[0])
                    sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})"
                    conn.executemany(sql, [
                        tuple(json.dumps(r[c]) if isinstance(r[c], (dict, list)) else r[c] for c in cols)
                        for r in rows
                    ])
            conn.execute("INSERT OR REPLACE INTO canonical_meta VALUES ('audit',?)", (json.dumps(audit_out),))
    finally:
        conn.close()
    return audit_out


if __name__ == "__main__":
    print(json.dumps(rebuild(), indent=2))
