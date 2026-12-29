#!/usr/bin/env python3
"""MR-90 / CoS-106: cross-check the 110 NO_MODEL_P legs against placed Kalshi tickets.

Read-only. Reads the provenance exclude list, data/real_kalshi_combos.jsonl and
receipt files under data/real_bets. Writes audit_nomodelp_tickets.json next to itself.
"""
import json, glob, os, re, collections, sys

ROOT = "/workspace/master-betting"
OUT = os.path.dirname(os.path.abspath(__file__))
PROV = os.path.join(ROOT, "research/leg_provenance/2026-12-25_kalshi_w2.json")
LEDGER = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")

prov = json.load(open(PROV))
excl = prov["exclude"]
target = {}
for e in excl:
    target[e["leg_key"]] = e
target_tickers = {k.split("|")[0] for k in target}

TICK_RE = re.compile(r"^KX[A-Z0-9]+-")

def norm_side(s):
    if s is None:
        return None
    s = str(s).strip().lower()
    return s if s in ("yes", "no") else None

def legs_from_obj(o, out, depth=0):
    """Collect (ticker, side) pairs from arbitrary nested JSON."""
    if depth > 8:
        return
    if isinstance(o, dict):
        tk = o.get("market_ticker") or o.get("ticker") or o.get("leg_ticker")
        if isinstance(o.get("leg_key"), str) and "|" in o["leg_key"]:
            t, s = o["leg_key"].split("|", 1)
            out.append((t, norm_side(s)))
        elif isinstance(tk, str) and TICK_RE.match(tk) and not tk.startswith("KXMVE"):
            out.append((tk, norm_side(o.get("side"))))
        for k, v in o.items():
            if isinstance(v, (dict, list)):
                legs_from_obj(v, out, depth + 1)
    elif isinstance(o, list):
        if len(o) >= 2 and isinstance(o[0], str) and TICK_RE.match(o[0]) and isinstance(o[1], str):
            out.append((o[0], norm_side(o[1])))
            return
        for v in o:
            if isinstance(v, str) and TICK_RE.match(v) and not v.startswith("KXMVE"):
                out.append((v, None))
            elif isinstance(v, (dict, list)):
                legs_from_obj(v, out, depth + 1)

PLACED_EVENTS = {"combo_fill", "accept_fill", "accept_fill_reconstructed", "combo_placed"}

def classify(r):
    ev = r.get("event")
    if r.get("row_type") == "leg_grades" or ev in ("leg_grades_update",):
        return "placed_leg_grades"
    if ev in PLACED_EVENTS:
        if r.get("placed") is False or str(r.get("mode", "")).lower() in ("dry_run", "dry", "paper"):
            return "not_placed"
        return "placed_fill"
    if ev in ("settlement", "missed_legs_final_regrade", "close", "fill_reconciliation", "ticket_dead_unsettled"):
        return "placed_settlement"
    if ev in ("combo_group", "correction", "ev_correction"):
        return "other_record"
    # no event: older placement rows
    if r.get("order_id") or r.get("placed") is True:
        return "placed_legacy"
    return "unknown_no_event"

ledger_rows = []
with open(LEDGER) as f:
    for i, line in enumerate(f):
        if line.strip():
            ledger_rows.append((i, json.loads(line)))

# ticket identity -> legs
tickets = collections.OrderedDict()
row_classes = collections.Counter()
for i, r in ledger_rows:
    legs = []
    legs_from_obj({k: v for k, v in r.items() if k not in ("chosen_quote",)}, legs)
    legs = [(t, s) for t, s in legs]
    if not any("26DEC25" in t or "26DEC26" in t for t, _ in legs):
        continue
    cls = classify(r)
    row_classes[cls] += 1
    tid = r.get("ticker") if isinstance(r.get("ticker"), str) and str(r.get("ticker")).startswith("KXMVE") else None
    tid = tid or r.get("market_ticker") or r.get("tag") or r.get("ticket") or f"row{i}"
    key = tid
    ent = tickets.setdefault(key, {"ticket_ids": set(), "tags": set(), "rows": [], "classes": set(), "legs": set(), "legs_noside": set()})
    ent["rows"].append(i)
    ent["classes"].add(cls)
    for k in ("tag", "ticket", "ticket_id"):
        if r.get(k):
            ent["tags"].add(str(r[k]))
    for t, s in legs:
        if s is None:
            ent["legs_noside"].add(t)
        else:
            ent["legs"].add((t, s))

# receipt files
receipt_files = sorted(set(glob.glob(os.path.join(ROOT, "data/real_bets/*"))))
receipt_files = [p for p in receipt_files if os.path.isfile(p) and p.endswith((".json", ".jsonl"))]
receipt_summary = []
for p in receipt_files:
    try:
        if p.endswith(".jsonl"):
            objs = [json.loads(l) for l in open(p) if l.strip()]
        else:
            objs = [json.load(open(p))]
    except Exception as ex:
        receipt_summary.append({"file": p, "error": str(ex)[:120]})
        continue
    legs = []
    for o in objs:
        legs_from_obj(o, legs)
    if not any("26DEC25" in t or "26DEC26" in t for t, _ in legs):
        continue
    txt = json.dumps(objs)
    dry = bool(re.search(r'"dry_run":\s*true', txt))
    has_order = '"order_id"' in txt
    key = "receipt:" + os.path.relpath(p, ROOT)
    ent = tickets.setdefault(key, {"ticket_ids": set(), "tags": set(), "rows": [], "classes": set(), "legs": set(), "legs_noside": set()})
    ent["classes"].add("receipt_dry_run" if dry else ("receipt_with_order" if has_order else "receipt_no_order"))
    ent["tags"].add(os.path.basename(p))
    for t, s in legs:
        if s is None:
            ent["legs_noside"].add(t)
        else:
            ent["legs"].add((t, s))
    receipt_summary.append({"file": os.path.relpath(p, ROOT), "n_legs": len(set(legs)), "dry_run": dry, "has_order_id": has_order})

PLACED_CLASSES = {"placed_fill", "placed_leg_grades", "placed_settlement", "placed_legacy", "receipt_with_order"}

results = []
for key, ent in tickets.items():
    exact = sorted(k for k in target if tuple(k.split("|")) in ent["legs"])
    tick_only = sorted(k for k in target if k.split("|")[0] in ent["legs_noside"] and k not in exact)
    # side mismatch: same ticker placed on opposite side
    opp = sorted(k for k in target if any(t == k.split("|")[0] and s != k.split("|")[1] for t, s in ent["legs"]))
    if exact or tick_only:
        placed = bool(ent["classes"] & PLACED_CLASSES)
        results.append({"ticket": key, "tags": sorted(ent["tags"]), "rows": ent["rows"], "classes": sorted(ent["classes"]),
                        "classified_placed": placed, "n_legs_with_side": len(ent["legs"]),
                        "exact_matches": exact, "ticker_match_side_unknown": tick_only, "same_ticker_opposite_side": opp})

# coverage: which tickets have any leg detail
no_leg_detail = []
for key, ent in tickets.items():
    if not ent["legs"] and not ent["legs_noside"]:
        no_leg_detail.append({"ticket": key, "tags": sorted(ent["tags"]), "rows": ent["rows"], "classes": sorted(ent["classes"])})

placed_tickets = [k for k, e in tickets.items() if e["classes"] & PLACED_CLASSES]
placed_with_legs = [k for k in placed_tickets if tickets[k]["legs"] or tickets[k]["legs_noside"]]

# per-leg summary
leg_hits = collections.defaultdict(list)
for res in results:
    for k in res["exact_matches"]:
        leg_hits[k].append({"ticket": res["ticket"], "tags": res["tags"], "placed": res["classified_placed"]})

out = {
    "source_list": os.path.relpath(PROV, ROOT),
    "source_generated_at": prov.get("generated_at"),
    "n_excluded": len(excl),
    "n_unique_leg_keys": len(target),
    "counts": prov.get("counts"),
    "ledger": os.path.relpath(LEDGER, ROOT),
    "ledger_rows_total": len(ledger_rows),
    "ledger_row_classes_dec25_26": dict(row_classes),
    "n_ticket_groups_dec25_26": len(tickets),
    "n_ticket_groups_classified_placed": len(placed_tickets),
    "n_placed_ticket_groups_with_leg_detail": len(placed_with_legs),
    "ticket_groups_without_leg_detail": no_leg_detail,
    "matches": results,
    "legs_matched_any": sorted(leg_hits),
    "legs_matched_placed": sorted(k for k, v in leg_hits.items() if any(x["placed"] for x in v)),
    "receipt_files_dec25_26": receipt_summary,
}
json.dump(out, open(os.path.join(OUT, "audit_nomodelp_tickets.json"), "w"), indent=1, default=sorted)
print(json.dumps({k: out[k] for k in ("n_excluded", "n_unique_leg_keys", "ledger_rows_total", "ledger_row_classes_dec25_26", "n_ticket_groups_dec25_26", "n_ticket_groups_classified_placed", "n_placed_ticket_groups_with_leg_detail")}, indent=1))
print("no leg detail:", len(no_leg_detail))
for x in no_leg_detail:
    print("  ", x)
print("matches:", len(results))
for res in results:
    print("  ", res["ticket"], res["tags"], res["classes"], res["classified_placed"], len(res["exact_matches"]), res["exact_matches"][:5], res["ticker_match_side_unknown"][:5])
print("legs matched placed:", len(out["legs_matched_placed"]))
