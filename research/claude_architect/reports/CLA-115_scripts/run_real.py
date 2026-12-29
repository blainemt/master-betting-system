"""CLA-115: replay real production receipts and fills through the prototype (read-only on production files).
Writes only under CLA-115_scripts/out/."""
import glob
import hashlib
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import prebet_chain as pc  # noqa: E402

ROOT = "/workspace/master-betting/"
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
summary = {}


def v1_canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)


V1_EXCL = ("content_sha256", "receipt_write", "prev_receipt_sha256", "chain_sha256", "elapsed_s")

# ---------------------------------------------------------------- (a) production v1 chain
base = ROOT + "research/preflight/receipts"
log = base + "/PREBET_RECEIPTS.jsonl"
prev, n, bad, missing, ro, hash_ok = None, 0, [], 0, 0, 0
entries = []
for line in open(log, encoding="utf-8"):
    if not line.strip():
        continue
    n += 1
    e = json.loads(line)
    entries.append(dict(e))
    chain = e.pop("chain_sha256", None)
    if e.get("prev_receipt_sha256") != prev or hashlib.sha256(((prev or "") + v1_canon(e)).encode()).hexdigest() != chain:
        bad.append(n)
    prev = chain
    sp = e.get("snapshot_path") or ""
    if not os.path.exists(sp):
        missing += 1
        continue
    rec = json.load(open(sp, encoding="utf-8"))
    calc = hashlib.sha256(v1_canon({k: v for k, v in rec.items() if k not in V1_EXCL}).encode()).hexdigest()
    hash_ok += calc == rec.get("content_sha256") == e.get("content_sha256")
    ro += not (os.stat(sp).st_mode & 0o222)
files = glob.glob(base + "/*/*.json")
summary["v1_chain"] = {"entries": n, "bad_links": bad, "snapshot_files_missing": missing, "content_hash_ok": hash_ok,
                       "read_only": ro, "snapshot_files_on_disk": len(files),
                       "files_not_in_log": len(set(files) - {e["snapshot_path"] for e in entries}),
                       "first": entries[0]["audited_at_pt"], "last": entries[-1]["audited_at_pt"],
                       "verdicts": dict(Counter(e["verdict"] for e in entries))}
print("V1 CHAIN", json.dumps(summary["v1_chain"]))

# ---------------------------------------------------------------- (b) field coverage on the 22 receipts
cov = Counter()
per = []
for e in entries:
    rec = json.load(open(e["snapshot_path"], encoding="utf-8"))
    aud = pc.parse_ts(rec["audited_at_utc"])
    tl = rec["ticket_snapshot"]["legs"]
    rl = {x["leg_index"]: x for x in rec["legs"]}
    row = Counter()
    for i, l in enumerate(tl):
        row["legs"] += 1
        row["model_p"] += any(l.get(k) is not None for k in ("model_p", "p_cal", "cal_p", "model_p_cal"))
        row["ask_and_bid"] += l.get("side_ask") is not None and l.get("side_bid") is not None
        row["quote_ts"] += any(l.get(k) for k in ("quote_ts", "quote_ts_utc", "side_ask_ts_pt"))
        r = rl.get(i) or {}
        st = pc.parse_ts(r.get("start_utc"))
        row["start_time"] += st is not None
        row["started_at_audit"] += st is not None and st <= aud
        sb = r.get("scoreboard") or {}
        sbt = pc.parse_ts(sb.get("as_of"))
        row["scoreboard"] += sbt is not None
        if sbt is not None:
            row["scoreboard_age_gt_10min"] += (aud - sbt).total_seconds() > 600
            row["scoreboard_says_pre_but_started"] += (sb.get("state") == "pre" and st is not None and st <= aud)
        row["rules_checked"] += bool(r.get("checks"))
        row["prot_series"] += pc.is_prot_series(pc.leg_ticker(l))
        row["prot_text"] += "designated as protected" in str(l.get("rules_secondary") or "").lower()
        yp = l.get("side") == "yes" and pc.is_player_prop(l)
        row["yes_player_prop"] += yp
        row["yes_player_prop_prot"] += yp and pc.is_prot_series(pc.leg_ticker(l))
        row["spread_ge_5c"] += (l.get("spread") or 0) >= 0.05 - 1e-9
        row["sport_" + pc.sport_of(l)] += 1
        row["live_flag_on_leg"] += bool(l.get("live") or l.get("is_live") or l.get("phase") == "live")
    cov.update(row)
    per.append((e["seq"], e["ticket_id"], dict(row)))
summary["v1_receipt_field_coverage"] = dict(cov)
print("COVERAGE", json.dumps(dict(cov)))

# ---------------------------------------------------------------- fills
fills, other = [], Counter()
with open(ROOT + "data/real_kalshi_combos.jsonl", encoding="utf-8") as fh:
    for i, line in enumerate(fh):
        if not line.strip():
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        other[d.get("event")] += 1
        if d.get("event") == "combo_fill":
            d["_line"] = i + 1
            fills.append(d)

# ---------------------------------------------------------------- (c) replay the receipt-bound fills
chain = os.path.join(OUT, "prebet_chain_2026-12-26_replay.jsonl")
for p in (chain, chain + ".head"):
    if os.path.exists(p):
        os.remove(p)
replay = []
for d in fills:
    rp = d.get("prebet_receipt_path")
    if not rp:
        continue
    rec = json.load(open(rp, encoding="utf-8"))
    tk = json.loads(json.dumps(rec["ticket_snapshot"]))
    tips = {}
    for x in rec["legs"]:
        l = tk["legs"][x["leg_index"]]
        l["start_utc"] = x.get("start_utc")
    req = {"request_id": "REQ-%s" % d["ticket_id"], "requested_by": "owner", "slate_date": d["slate_date"],
           "venue": "kalshi", "stake_usd": 5.0, "target_multiple": d.get("target_multiple"),
           "live_policy": "live_allowed", "min_live_games": 0, "sports_allowed": list(pc.CORE_SPORTS),
           "sports_required": [], "protected_picks": True,
           "source": ["BLAINE_STANDING_ORDERS.md:490-491 ($5.00 per ticket on Dec 26)",
                      "BLAINE_STANDING_ORDERS.md:473 (live games permitted, today only)",
                      "BLAINE_STANDING_ORDERS.md:517 (Protected Picks default)",
                      "fill row under_target_override_reason (live tickets requested)"],
           "note": "reconstructed by CLA-115 from the standing orders; no machine-readable request existed"}
    r = pc.append(chain, "REQUEST", req, ticket_id=d["ticket_id"], slate_date=d["slate_date"],
                  ts_utc=rec["audited_at_utc"])
    snap = pc.build_snapshot(tk, request_hash=r["record_hash"], request=req, now=rec["audited_at_utc"])
    snap["v1_receipt"] = {"content_sha256": rec["content_sha256"], "verdict": rec["verdict"],
                          "pillars": {k: v.get("status") for k, v in rec["pillars"].items()}}
    s = pc.append(chain, "SNAPSHOT", snap, ticket_id=d["ticket_id"], slate_date=d["slate_date"],
                  ts_utc=rec["audited_at_utc"])
    fill = {k: v for k, v in d.items() if k not in ("_line", "chosen_quote", "order", "fills")}
    fts = pc.iso(pc.parse_ts(d["ts_pt"]))
    f = pc.append(chain, "FILL", {"snapshot_hash": s["record_hash"], "request_hash": r["record_hash"],
                                  "ledger_line": d["_line"], "fill": fill},
                  ticket_id=d["ticket_id"], slate_date=d["slate_date"], ts_utc=fts)
    v = pc.verify_fill(req, snap, fill)
    pc.append(chain, "VERIFY", {"fill_hash": f["record_hash"], "verification": v}, ticket_id=d["ticket_id"],
              slate_date=d["slate_date"], ts_utc=fts)
    lr = Counter()
    for l in snap["legs"]:
        for x in l["rules"]:
            if x["status"] != "PASS":
                lr["%s:%s" % (x["id"], x["status"])] += 1
    replay.append({"ticket_id": d["ticket_id"], "result": v["result"], "checks": v["checks"],
                   "snapshot_verdict": snap["verdict"], "counts": snap["counts"],
                   "protected_picks": snap["protected_picks"], "posted_multiple": snap["posted_multiple"],
                   "joint_p_true_independent": snap["joint_p_true_independent"],
                   "ticket_rules": {x["id"]: [x["status"], x["detail"]] for x in snap["rules"]},
                   "leg_rule_counts": dict(lr),
                   "p_true_tiers": dict(Counter(l["p_true"]["tier"] for l in snap["legs"])),
                   "mean_ask": round(sum(l["quote"]["ask"] for l in snap["legs"]) / len(snap["legs"]), 4),
                   "mean_mid": round(sum(l["quote"]["mid"] for l in snap["legs"] if l["quote"]["mid"]) / max(1, sum(1 for l in snap["legs"] if l["quote"]["mid"])), 4),
                   "all_in": d.get("all_in"), "filled_mult": d.get("filled_mult"), "target": d.get("target_multiple")})
cv = pc.verify_chain(chain)
summary["replay_chain"] = cv
summary["replay"] = replay
print("REPLAY CHAIN", json.dumps(cv))
for r in replay:
    print("==", r["ticket_id"], r["result"], "| verdict", r["snapshot_verdict"], "| counts", json.dumps(r["counts"]),
          "| PP", json.dumps(r["protected_picks"]), "| posted", r["posted_multiple"], "joint p_true", r["joint_p_true_independent"],
          "| tiers", r["p_true_tiers"], "| mean ask/mid", r["mean_ask"], r["mean_mid"])
    for c in r["checks"]:
        print("     ", c["id"], c["status"], "|", c["detail"][:230])
    for k, v in r["ticket_rules"].items():
        if v[0] != "PASS":
            print("     T:", k, v[0], "|", v[1][:200])
    print("     leg rules:", json.dumps(r["leg_rule_counts"]))

# ---------------------------------------------------------------- (d) ledger-wide audit of all combo_fill rows
by_date = defaultdict(Counter)
tick_all_in = defaultdict(float)
stake_vals = defaultdict(Counter)
for d in fills:
    day = str(d.get("slate_date") or "none")[:10]
    c = by_date[day]
    c["tickets"] += 1
    legs = d.get("legs") or []
    c["tickets_with_legs"] += bool(legs)
    c["receipt_bound"] += bool(d.get("prebet_receipt_path"))
    c["requested_stake_recorded"] += d.get("requested_stake") is not None
    c["protected_picks_true"] += d.get("protected_picks") is True
    c["protected_picks_recorded"] += d.get("protected_picks") is not None
    c["api_check"] += bool(d.get("api_check"))
    c["under_target"] += bool(d.get("under_target"))
    c["target_recorded"] += d.get("target_multiple") is not None
    ai = pc._num(d.get("all_in") if d.get("all_in") is not None else d.get("stake"))
    if ai is not None:
        tick_all_in[(day, str(d.get("ticket_id") or d.get("ticket") or d.get("tag")))] += ai
        stake_vals[day][round(ai)] += 1
        c["all_in_sum_cents"] += int(round(ai * 100))
    yes_prop_missing = False
    for l in legs:
        c["legs"] += 1
        t = pc.leg_ticker(l)
        sp = pc.sport_of(l)
        c["noncore_legs"] += sp not in pc.CORE_SPORTS
        c["sport_" + sp] += 1
        yp = str(l.get("side")).lower() == "yes" and pc.is_player_prop(l)
        c["yes_player_props"] += yp
        c["yes_player_props_prot"] += yp and pc.is_prot_series(t)
        yes_prop_missing |= yp and not pc.is_prot_series(t)
        c["leg_model_p"] += any(l.get(k) is not None for k in ("model_p", "p_cal", "cal_p", "model_p_cal", "alt_ladder_cal_p"))
        c["leg_ask"] += any(l.get(k) is not None for k in ("side_ask", "ask"))
        c["leg_bid"] += any(l.get(k) is not None for k in ("side_bid", "bid"))
        c["leg_quote_ts"] += any(l.get(k) for k in ("quote_ts", "side_ask_ts_pt", "quote_ts_utc"))
        c["leg_tip"] += any(l.get(k) for k in ("tip", "start_time", "game_time_pt", "start_utc"))
        c["leg_live_flag"] += bool(l.get("is_live") or l.get("live"))
        dt = pc.date_token(t)
        c["leg_other_date"] += dt is not None and dt != day
        c["leg_no_ticker"] += not t
    c["tickets_with_nonprot_yes_prop"] += yes_prop_missing
dup = {k: round(v, 2) for k, v in tick_all_in.items()}
multi = Counter((day, tid) for day, tid in [(str(d.get("slate_date") or "none")[:10], str(d.get("ticket_id") or d.get("ticket") or d.get("tag"))) for d in fills])
summary["ledger"] = {"events": {str(k): v for k, v in other.items()}, "by_date": {k: dict(v) for k, v in by_date.items()},
                     "all_in_rounded_dollars": {k: dict(v) for k, v in stake_vals.items()},
                     "ticket_ids_with_more_than_one_fill_row": {"%s|%s" % k: [v, dup[k]] for k, v in multi.items() if v > 1}}
print("LEDGER")
for day in sorted(by_date):
    print(day, json.dumps(dict(by_date[day])))
    print("    all-in by rounded dollars", dict(stake_vals[day]))
print("multi-row ticket ids", summary["ledger"]["ticket_ids_with_more_than_one_fill_row"])

# ---------------------------------------------------------------- (e) Dabble slips: exactly 16
slips = sorted(glob.glob(ROOT + "research/dabble_tracking/slips/*.json"))
dc, odd = Counter(), []
for p in slips:
    try:
        j = json.load(open(p, encoding="utf-8"))
    except Exception:
        dc["unreadable"] += 1
        continue
    legs = None
    if isinstance(j, dict):
        for k in ("legs", "picks", "slip", "selections"):
            if isinstance(j.get(k), list):
                legs = j[k]
                break
    elif isinstance(j, list):
        legs = j
    if legs is None:
        dc["no_leg_list"] += 1
        continue
    dc["with_legs"] += 1
    dc["n_%d" % len(legs)] += 1
    if len(legs) != 16:
        odd.append([os.path.basename(p), len(legs)])
    for l in legs:
        if isinstance(l, dict):
            dc["legs"] += 1
            sp = str(l.get("sport") or l.get("league") or "").lower()
            dc["sport_" + sp] += 1
            dc["leg_quote_ts"] += any(l.get(k) for k in ("quote_ts", "price_ts", "odds_ts", "fetched_at", "quote_time"))
            dc["leg_model_p"] += any(l.get(k) is not None for k in ("model_p", "blend_p", "p_model"))
summary["dabble_slips"] = {"files": len(slips), "counts": dict(dc), "not_16": odd[:40]}
print("DABBLE", json.dumps(summary["dabble_slips"])[:1500])
json.dump(summary, open(os.path.join(OUT, "run_real_summary.json"), "w"), indent=1, default=str)
