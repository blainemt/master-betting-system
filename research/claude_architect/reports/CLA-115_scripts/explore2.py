"""CLA-115 exploration 2: receipt <-> fill linkage on the Dec 26 late tickets; fill-row field coverage over all combo_fill rows."""
import json, hashlib, os
from collections import Counter

ROOT = "/workspace/master-betting/"


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)


fills = []
with open(ROOT + "data/real_kalshi_combos.jsonl") as fh:
    for i, line in enumerate(fh):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("event") == "combo_fill":
            fills.append((i + 1, d))

print("combo_fill rows:", len(fills))
cov = Counter()
for i, d in fills:
    for k in ("requested_stake", "stake", "all_in", "protected_picks", "prot_legs", "prebet_receipt_path",
              "prebet_audit_verdict", "api_check", "legs", "target_multiple", "fill_multiple", "filled_mult",
              "slate_date", "ts_pt", "rfq_id", "order_id", "under_target", "placement_audit_flags",
              "receipt_schema_valid", "live", "balance_before"):
        if d.get(k) is not None:
            cov[k] += 1
print("field coverage:", dict(cov))
legkeys = Counter()
nlegs = 0
for i, d in fills:
    for l in d.get("legs") or []:
        nlegs += 1
        for k in l:
            legkeys[k] += 1
print("fill legs:", nlegs)
print("leg key coverage:", legkeys.most_common(70))

print("=== receipt-bound fills ===")
for i, d in fills:
    p = d.get("prebet_receipt_path")
    if not p:
        continue
    rec = json.load(open(p))
    rlegs = rec["ticket_snapshot"]["legs"]
    rset = {(l.get("ticker"), l.get("side")) for l in rlegs}
    fset = {(l.get("ticker"), l.get("side")) for l in d.get("legs") or []}
    rmap = {(l.get("ticker"), l.get("side")): l for l in rlegs}
    drift = []
    for l in d.get("legs") or []:
        k = (l.get("ticker"), l.get("side"))
        if k in rmap:
            a, b = rmap[k].get("side_ask"), l.get("side_ask")
            if a != b:
                drift.append((k[0], a, b))
    hdr = {k: rec.get(k) for k in ("audited_at_pt", "verdict", "stage", "placement_dry_run")}
    recalculated = hashlib.sha256(canon({k: v for k, v in rec.items() if k not in (
        "content_sha256", "receipt_write", "prev_receipt_sha256", "chain_sha256", "elapsed_s")}).encode()).hexdigest()
    print(d["ticket_id"], "fill ts", d.get("ts_pt"), "| receipt", hdr)
    print("   receipt legs", len(rset), "fill legs", len(fset), "api combo_legs", (d.get("api_check") or {}).get("combo_legs"),
          "| in fill not receipt", len(fset - rset), "| in receipt not fill", len(rset - fset), "| ask drift", len(drift))
    print("   hash ok", recalculated == rec.get("content_sha256"), "mode", oct(os.stat(p).st_mode & 0o777),
          "| snapshot stake", rec["ticket_snapshot"].get("stake"), "requested", d.get("requested_stake"), "all_in", d.get("all_in"),
          "| target", d.get("target_multiple"), "posted", d.get("posted_mult"), "filled", d.get("filled_mult"),
          "| prot_legs", d.get("prot_legs"), "api prot", (d.get("api_check") or {}).get("combo_prot"))
    # leg-level facts for the fill
    yes_props = no_legs = yes_prop_prot = 0
    sports = Counter()
    live_ct = 0
    for l in d.get("legs") or []:
        t = l.get("ticker") or ""
        sports[l.get("sport")] += 1
    print("   sports", dict(sports), "leg keys", sorted((d.get("legs") or [{}])[0].keys())[:40])
    rl0 = rec["legs"][0]
    print("   receipt leg record keys", sorted(rl0.keys()))
    print("   receipt leg[0]", json.dumps(rl0, default=str)[:900])
    break

print("=== all receipt-bound fills summary ===")
for i, d in fills:
    p = d.get("prebet_receipt_path")
    if not p:
        continue
    rec = json.load(open(p))
    rlegs = rec["ticket_snapshot"]["legs"]
    rset = {(l.get("ticker"), l.get("side")) for l in rlegs}
    fset = {(l.get("ticker"), l.get("side")) for l in d.get("legs") or []}
    started = Counter()
    for rl in rec["legs"]:
        started[str((rl.get("checks") or {}).get("open_market"))] += 1
    sb = Counter()
    for rl in rec["legs"]:
        s = rl.get("scoreboard") or {}
        sb[str(s.get("state") or s.get("status"))] += 1
    print(d["ticket_id"], rec["audited_at_pt"][11:19], "->", d["ts_pt"][11:19], "legs r/f", len(rset), len(fset),
          "f-r", len(fset - rset), "r-f", len(rset - fset), "open_market", dict(started), "sb", dict(sb),
          "stake", d.get("requested_stake"), d.get("all_in"), "mult", d.get("target_multiple"), d.get("filled_mult"),
          "flags", d.get("placement_audit_flags"))
