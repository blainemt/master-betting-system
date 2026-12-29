"""CLA-115 detail pass on the fill ledger: stake deviations, non-PROT YES props by series, other-date legs,
placed-on-live evidence, and a time-ordered replay chain. Read-only on production files."""
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import prebet_chain as pc  # noqa: E402

ROOT = "/workspace/master-betting/"
OUT = os.path.join(HERE, "out")
fills = []
with open(ROOT + "data/real_kalshi_combos.jsonl", encoding="utf-8") as fh:
    for i, line in enumerate(fh):
        if not line.strip():
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("event") == "combo_fill":
            d["_line"] = i + 1
            fills.append(d)

RULE = {"2026-12-23": 1.0, "2026-12-25": 1.0, "2026-12-26": 5.0}   # standing orders lines 436, 490-491
print("STAKE DEVIATIONS (all-in outside rule-of-day band -10% / +4%)")
dev = Counter()
for d in fills:
    day = str(d.get("slate_date"))[:10]
    if day not in RULE:
        continue
    ai = pc._num(d.get("all_in") if d.get("all_in") is not None else d.get("stake"))
    if ai is None:
        dev[day + " no_all_in"] += 1
        continue
    r = RULE[day]
    rs = pc._num(d.get("requested_stake"))
    okrule = r * 0.9 - 1e-9 <= ai <= r * 1.04 + 1e-9
    okreq = rs is None or (rs * 0.9 - 1e-9 <= ai <= rs * 1.04 + 1e-9)
    dev[day + (" in_band" if okrule else " out_of_band")] += 1
    dev[day + (" req_none" if rs is None else (" req_ok" if okreq else " req_miss"))] += 1
    if not okrule or not okreq:
        print("  ", day, str(d.get("ticket_id") or d.get("ticket") or d.get("tag"))[:38], "all_in", ai, "requested", rs,
              "rule", r, "placer", str(d.get("placer"))[:40], "n_legs", len(d.get("legs") or []))
print(dict(dev))

print("NON-PROT YES PLAYER PROPS by date and base series")
np_ = defaultdict(Counter)
tot = defaultdict(Counter)
for d in fills:
    day = str(d.get("slate_date"))[:10]
    for l in d.get("legs") or []:
        t = pc.leg_ticker(l)
        if str(l.get("side")).lower() == "yes" and pc.is_player_prop(l):
            tot[day][pc.base_series(t)] += 1
            if not pc.is_prot_series(t):
                np_[day][pc.base_series(t)] += 1
for day in sorted(tot):
    print("  ", day, "YES props by series", dict(tot[day]))
    print("  ", day, "   not PROT", dict(np_[day]))
# by time of day on Dec 25 / Dec 26 (directive at 4:50 PM PT Dec 25)
print("PROT SHARE BY TICKET (Dec 25 and 26)")
for d in fills:
    day = str(d.get("slate_date"))[:10]
    if day not in ("2026-12-25", "2026-12-26"):
        continue
    yp = [l for l in d.get("legs") or [] if str(l.get("side")).lower() == "yes" and pc.is_player_prop(l)]
    npn = [pc.base_series(pc.leg_ticker(l)) for l in yp if not pc.is_prot_series(pc.leg_ticker(l))]
    if npn:
        print("  ", str(d.get("ts_pt"))[:16], str(d.get("ticket_id") or d.get("tag"))[:34], "YES props", len(yp), "not PROT", len(npn),
              dict(Counter(npn)), "pp flag", d.get("protected_picks"))

print("OTHER-DATE LEGS (ticker date differs from slate date)")
od = Counter()
for d in fills:
    day = str(d.get("slate_date"))[:10]
    for l in d.get("legs") or []:
        dt = pc.date_token(pc.leg_ticker(l))
        if dt is not None and dt != day and day != "None":
            od[(day, dt, pc.sport_of(l), str(d.get("ticket_id") or d.get("tag"))[:30])] += 1
for k, v in sorted(od.items()):
    print("  ", k, v)

print("LIVE EVIDENCE ON FILL ROWS (tip before fill time)")
lv = defaultdict(Counter)
for d in fills:
    day = str(d.get("slate_date"))[:10]
    ft = pc.parse_ts(d.get("ts_pt"))
    for l in d.get("legs") or []:
        tip = pc.parse_ts(pc._first(l, ("tip", "start_time", "game_time_pt", "start_utc"))[1])
        c = lv[day]
        c["legs"] += 1
        if tip is None or ft is None:
            c["no_tip_or_fill_ts"] += 1
        elif tip <= ft:
            c["tip_before_fill"] += 1
            c["of_which_flagged_live"] += bool(l.get("is_live") or l.get("live"))
        else:
            c["pregame"] += 1
for day in sorted(lv):
    print("  ", day, dict(lv[day]))

# time-ordered replay chain
chain = os.path.join(OUT, "prebet_chain_2026-12-26_replay.jsonl")
for p in (chain, chain + ".head"):
    if os.path.exists(p):
        os.remove(p)
events = []
for d in fills:
    rp = d.get("prebet_receipt_path")
    if not rp:
        continue
    rec = json.load(open(rp, encoding="utf-8"))
    events.append((pc.parse_ts(rec["audited_at_utc"]), 0, d, rec))
    events.append((pc.parse_ts(d["ts_pt"]), 1, d, rec))
events.sort(key=lambda e: (e[0], e[1], e[2]["ticket_id"]))
state = {}
for ts, kind, d, rec in events:
    tid = d["ticket_id"]
    if kind == 0:
        tk = json.loads(json.dumps(rec["ticket_snapshot"]))
        for x in rec["legs"]:
            tk["legs"][x["leg_index"]]["start_utc"] = x.get("start_utc")
        req = {"request_id": "REQ-%s" % tid, "requested_by": "owner", "slate_date": d["slate_date"], "venue": "kalshi",
               "stake_usd": 5.0, "target_multiple": d.get("target_multiple"), "live_policy": "live_allowed",
               "min_live_games": 0, "sports_allowed": list(pc.CORE_SPORTS), "sports_required": [],
               "protected_picks": True, "note": "reconstructed from BLAINE_STANDING_ORDERS.md:473,490-491,517"}
        r = pc.append(chain, "REQUEST", req, ticket_id=tid, slate_date=d["slate_date"], ts_utc=pc.iso(ts))
        snap = pc.build_snapshot(tk, request_hash=r["record_hash"], request=req, now=rec["audited_at_utc"])
        snap["v1_receipt_content_sha256"] = rec["content_sha256"]
        s = pc.append(chain, "SNAPSHOT", snap, ticket_id=tid, slate_date=d["slate_date"], ts_utc=pc.iso(ts))
        state[tid] = (req, r, snap, s)
    else:
        req, r, snap, s = state[tid]
        fill = {k: v for k, v in d.items() if k not in ("_line", "chosen_quote", "order", "fills")}
        f = pc.append(chain, "FILL", {"snapshot_hash": s["record_hash"], "request_hash": r["record_hash"],
                                      "ledger_line": d["_line"], "fill": fill}, ticket_id=tid,
                      slate_date=d["slate_date"], ts_utc=pc.iso(ts))
        v = pc.verify_fill(req, snap, fill)
        pc.append(chain, "VERIFY", {"fill_hash": f["record_hash"], "verification": v}, ticket_id=tid,
                  slate_date=d["slate_date"], ts_utc=pc.iso(ts))
cv = pc.verify_chain(chain)
print("TIME-ORDERED REPLAY CHAIN", json.dumps(cv), "bytes", os.path.getsize(chain))
