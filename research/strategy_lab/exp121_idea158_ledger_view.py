#!/usr/bin/env python3
"""Exp 121 — IDEA-158: corrected ledger VIEW in research/strategy_lab only.

PAPER / READ-ONLY on data/real_kalshi_combos.jsonl and data/real_bets receipts.
Does NOT write or edit the live ledger file.

Fixes:
  1) Addon allin bug: some experiment tables stored allin_mult = parent receipt
     payout_if_win / addon stake. Correct allin = this order's max_payout (or
     contracts) / this order's stake. Jsonl `multiplier` already uses the
     correct identity; the bug lives in receipt-joined experiment rows
     (Exp 107/113/115 documented it).
  2) Family settlement pnl counted once: jsonl already writes one combined
     settlement row per parent+addon family (stake and contracts summed).
     Experiment joins that attached the same combined pnl to every family
     member double-counted it. The VIEW attributes that row to the family
     once.

Outputs a VIEW json (not a live-ledger rewrite) with every ticket, corrected
fields, before-vs-after lifetime stake / pnl / wins, and every changed ref_id.
Includes nov28 altgames800 and GLonly60 addons and eve_BIG 2058ct/882ct, plus
any other addon family found (PYTEL2FZM).

IDEA-56 is reported on the changed-ref set (descriptive; this is a ledger
correction, not a betting rule). Nov 28-29 (where these addons live) are
shown apart. No rule is adopted. Owner of the ledger rows is Blaine.
"""
from __future__ import annotations

import json
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
LAB = ROOT / "research/strategy_lab"
JSONL = ROOT / "data/real_kalshi_combos.jsonl"
RECEIPTS = ROOT / "data/real_bets"
OUT = LAB / "exp121_idea158_ledger_view.json"
PT = ZoneInfo("America/Los_Angeles")

# Parent receipt files (known paths; no recursive data/ grep)
PARENT_RECEIPT_MAP = {
    "kalshi_nov28_altgames800_52leg_20261128": RECEIPTS / "kalshi_nov28_altgames800_52leg_receipt_2026-11-28.json",
    "kalshi_nov28_GLonly60_63leg_20261128": RECEIPTS / "kalshi_nov28_GLonly60_63leg_receipt_2026-11-28.json",
    "kalshi_nov28_eve_BIG_47leg_20261128": RECEIPTS / "kalshi_nov28_eve_BIG_47leg_receipt_2026-11-28.json",
}


def _f(x):
    if x is None or x is False:
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def night_of(ts):
    if not ts:
        return None
    try:
        if ts.endswith("Z"):
            ts = ts[:-1] + "+00:00"
        d = datetime.fromisoformat(ts)
        if d.tzinfo is None:
            d = d.replace(tzinfo=PT)
        return d.astimezone(PT).date().isoformat()
    except Exception:
        return str(ts)[:10]


def load_jsonl():
    rows = [json.loads(l) for l in JSONL.open() if l.strip()]
    orders, settlements, other = [], [], []
    for r in rows:
        ev = r.get("event")
        if ev == "settlement":
            settlements.append(r)
        elif ev in ("close", "accept_fill"):
            other.append(r)
        elif r.get("id"):
            orders.append(r)
        else:
            other.append(r)
    return rows, orders, settlements, other


def load_receipts():
    recs = {}
    for pid, path in PARENT_RECEIPT_MAP.items():
        if path.exists():
            recs[pid] = json.loads(path.read_text())
    return recs


def family_id(order, orders_by_id):
    """Parent id if this is an addon; else this order's id."""
    if order.get("ref_id") and "addon" in str(order.get("id") or ""):
        return order["ref_id"]
    oid = order.get("id")
    # also: if someone else's ref_id points here, we are a parent
    return oid


def main():
    rows, orders, settlements, other = load_jsonl()
    n_rows = len(rows)
    receipts = load_receipts()
    orders_by_id = {o["id"]: o for o in orders if o.get("id")}

    # family members
    members = defaultdict(list)
    for o in orders:
        fid = family_id(o, orders_by_id)
        members[fid].append(o)

    # settlements by ref
    sett_by = defaultdict(list)
    for s in settlements:
        sett_by[s.get("ref_id")].append(s)

    # pick a canonical settlement per family: prefer the combined row
    # (largest |stake| if dups), first in file order as tiebreak
    def canon_setts(fid, fam_orders):
        cands = list(sett_by.get(fid) or [])
        # some settlements might have been written under an addon id (none
        # observed, but check)
        for o in fam_orders:
            if o["id"] != fid:
                cands.extend(sett_by.get(o["id"]) or [])
        if not cands:
            return []
        # dedup by identity of (ref, settled_time, pnl, stake)
        seen, uniq = set(), []
        for s in cands:
            key = (s.get("ref_id"), s.get("settled_time"), s.get("pnl"), s.get("stake"), s.get("graded_at"))
            if key in seen:
                continue
            seen.add(key)
            uniq.append(s)
        # if still >1 distinct, keep all but tag; for pnl-once use the one
        # with max contracts or max stake (the combined family row)
        return uniq

    tickets = []
    changed = []
    # lifetime accumulators
    stake_orders = 0.0
    # BEFORE: attach family settlement pnl to every member
    pnl_before = 0.0
    wins_before = 0
    settled_tickets_before = 0
    # AFTER: one pnl per family
    families_done = set()
    pnl_after = 0.0
    wins_after = 0
    settled_families_after = 0
    stake_settled_after = 0.0

    for fid, fam in members.items():
        setts = canon_setts(fid, fam)
        # combined settlement = max stake (parent+addon already summed in jsonl)
        combined = None
        if setts:
            combined = max(setts, key=lambda s: (_f(s.get("stake")) or 0, _f(s.get("contracts")) or 0))
        family_pnl = _f(combined.get("pnl")) if combined else None
        family_won = bool(combined.get("won")) if combined else None
        family_stake_settled = _f(combined.get("stake")) if combined else None
        n_sett_distinct = len(setts)
        is_multi = len(fam) > 1 or any("addon" in str(o.get("id") or "") for o in fam)

        parent_rec = receipts.get(fid)
        parent_payout = _f(parent_rec.get("payout_if_win") or parent_rec.get("contracts")) if parent_rec else None

        for o in fam:
            oid = o["id"]
            is_addon = "addon" in str(oid) and o.get("ref_id")
            stake = _f(o.get("stake"))
            payout = _f(o.get("max_payout") if o.get("max_payout") is not None else o.get("contracts"))
            jsonl_mult = _f(o.get("multiplier") or o.get("allin_mult") or o.get("filled_allin_mult"))
            allin_correct = (payout / stake) if (payout is not None and stake and stake != 0) else jsonl_mult

            # BEFORE allin: if addon and we have a parent receipt payout, use
            # the buggy identity; else jsonl/receipt self allin.
            allin_before = allin_correct
            bug_applied = False
            if is_addon and parent_payout is not None and stake:
                allin_before = parent_payout / stake
                bug_applied = True
            # also flag if stored experiment-style would differ even when
            # jsonl multiplier is already correct
            allin_delta = None
            if allin_before is not None and allin_correct is not None:
                allin_delta = allin_before - allin_correct

            night = night_of(o.get("placed_at"))
            window = (
                "barred_nov28_29" if night in ("2026-11-28", "2026-11-29")
                else "primary_or_other" if night and night <= "2026-11-27"
                else "later" if night else "unk"
            )

            # BEFORE pnl: every member gets the combined family pnl
            pnl_b = family_pnl
            won_b = family_won
            # AFTER pnl: only the family once (recorded on the parent row;
            # addons have pnl_after=None and is_family_pnl_carrier=False)
            is_carrier = (oid == fid)
            pnl_a = family_pnl if is_carrier else None
            won_a = family_won if is_carrier else None

            if stake:
                stake_orders += stake
            if family_pnl is not None:
                pnl_before += family_pnl
                settled_tickets_before += 1
                if family_won:
                    wins_before += 1

            chg = {
                "allin_bug": bool(bug_applied and allin_delta is not None and abs(allin_delta) > 0.01),
                "pnl_was_double_counted": bool(is_multi and family_pnl is not None),
            }
            if chg["allin_bug"] or chg["pnl_was_double_counted"] or (n_sett_distinct > 1):
                changed.append({
                    "ref_id": oid,
                    "family_id": fid,
                    "is_addon": bool(is_addon),
                    "night": night,
                    "window": window,
                    "stake": stake,
                    "contracts_or_max_payout": payout,
                    "allin_before_parent_payout_over_stake": allin_before,
                    "allin_after_own_payout_over_stake": allin_correct,
                    "jsonl_multiplier": jsonl_mult,
                    "allin_delta": allin_delta,
                    "parent_receipt_payout_if_win": parent_payout,
                    "family_settlement_pnl": family_pnl,
                    "family_won": family_won,
                    "n_family_members": len(fam),
                    "n_distinct_settlement_rows": n_sett_distinct,
                    **chg,
                    "note": (
                        "allin = parent receipt payout_if_win / addon stake (bug)"
                        if chg["allin_bug"] else
                        "family settlement pnl was joinable onto every member"
                    ),
                })

            tickets.append({
                "ref_id": oid,
                "family_id": fid,
                "is_addon": bool(is_addon),
                "is_family_pnl_carrier": is_carrier,
                "owner": o.get("owner"),
                "night": night,
                "window": window,
                "stake": stake,
                "fees": _f(o.get("fees")),
                "contracts_or_max_payout": payout,
                "allin_before": allin_before,
                "allin_after": allin_correct,
                "jsonl_multiplier": jsonl_mult,
                "allin_bug_applied": bug_applied,
                "pnl_before_if_joined_to_each_member": pnl_b,
                "pnl_after_family_once": pnl_a,
                "won_before_if_joined_to_each_member": won_b,
                "won_after_family_once": won_a,
                "n_family_members": len(fam),
                "n_distinct_settlement_rows": n_sett_distinct,
                "tag": o.get("tag"),
                "source": o.get("source"),
            })

        if fid not in families_done:
            families_done.add(fid)
            if family_pnl is not None:
                pnl_after += family_pnl
                settled_families_after += 1
                if family_stake_settled:
                    stake_settled_after += family_stake_settled
                if family_won:
                    wins_after += 1

    # Also: settlements whose ref_id is not any family (orphans). Count them
    # once in both before and after so lifetime is complete.
    known = set(members) | {o["id"] for o in orders}
    orphan_setts = []
    seen_orphan = set()
    for s in settlements:
        rid = s.get("ref_id")
        if rid in known:
            continue
        key = (rid, s.get("settled_time"), s.get("pnl"), s.get("stake"))
        if key in seen_orphan:
            # true duplicate row — include in before if we summed all rows,
            # exclude after
            orphan_setts.append(("dup", s))
            continue
        seen_orphan.add(key)
        orphan_setts.append(("uniq", s))

    n_orphan_uniq = 0
    stake_orphan = 0.0
    pnl_orphan = 0.0
    wins_orphan = 0
    pnl_orphan_if_all_rows = 0.0
    for kind, s in orphan_setts:
        pnl = _f(s.get("pnl")) or 0.0
        st = _f(s.get("stake")) or 0.0
        pnl_orphan_if_all_rows += pnl
        if kind == "uniq":
            n_orphan_uniq += 1
            stake_orphan += st
            pnl_orphan += pnl
            if s.get("won"):
                wins_orphan += 1

    # p5 early duplicate is a known settlement-row dup on a known ref —
    # already handled by canon_setts (counted once after). Before, if someone
    # summed every settlement row *and* also joined onto tickets, we only
    # modeled the ticket-join (once per member), not a raw sum of 293 rows.

    lifetime = {
        "n_jsonl_rows": n_rows,
        "n_orders": len(orders),
        "n_settlement_rows": len(settlements),
        "n_families": len(members),
        "n_addon_orders": sum(1 for o in orders if "addon" in str(o.get("id") or "")),
        "n_changed_ref_ids": len(changed),
        "stake": {
            "sum_of_order_stakes_unchanged": round(stake_orders, 4),
            "sum_of_canonical_settlement_stakes_after": round(stake_settled_after + stake_orphan, 4),
            "note": (
                "Order stakes already include parent and addon separately (money actually "
                "spent). The bug does not invent order stake. Settlement rows for addon "
                "families already store the combined family stake."
            ),
        },
        "tickets_only": {
            "before": {
                "n_settled_ticket_rows_if_family_pnl_joined_to_each": settled_tickets_before,
                "pnl": round(pnl_before, 4),
                "wins": wins_before,
            },
            "after": {
                "n_settled_families": settled_families_after,
                "pnl": round(pnl_after, 4),
                "wins": wins_after,
            },
            "delta_pnl_before_minus_after": round(pnl_before - pnl_after, 4),
            "delta_wins_before_minus_after": wins_before - wins_after,
        },
        "tickets_plus_orphan_settlements": {
            "before_ticket_join_plus_unique_orphans": {
                "pnl": round(pnl_before + pnl_orphan, 4),
                "wins": wins_before + wins_orphan,
                "n_settled": settled_tickets_before + n_orphan_uniq,
            },
            "after_family_once_plus_unique_orphans": {
                "pnl": round(pnl_after + pnl_orphan, 4),
                "wins": wins_after + wins_orphan,
                "n_settled": settled_families_after + n_orphan_uniq,
            },
        },
        "orphan_settlements": {
            "n_unique_ref": n_orphan_uniq,
            "pnl": round(pnl_orphan, 4),
            "wins": wins_orphan,
            "stake": round(stake_orphan, 4),
            "note": "Settlements whose ref_id is not an order id in this jsonl (mostly single-leg API backfill). Counted once in both views.",
        },
    }

    # named addons check
    wanted = [
        "kalshi_nov28_altgames800_52leg_addon_5000ct_20261128",
        "kalshi_nov28_GLonly60_63leg_addon_5555ct_20261128",
        "kalshi_nov28_eve_BIG_47leg_addon_2058ct_20261128",
        "kalshi_nov28_eve_BIG_47leg_addon_882ct_20261128",
        "kalshi_nov28_52leg_PYTEL2FZM_addon_10000ct_20261128",
    ]
    wanted_found = {k: any(c["ref_id"] == k for c in changed) for k in wanted}

    nights_changed = sorted({c["night"] for c in changed if c.get("night")})
    idea56 = {
        "date_min": nights_changed[0] if nights_changed else None,
        "date_max": nights_changed[-1] if nights_changed else None,
        "n_days": len(nights_changed),
        "n_games": 0,
        "too_short": True,
        "TOO_SHORT_IDEA56": True,
        "nights": nights_changed,
        "note": "Changed refs are a ledger correction, not a betting sample. n_games is not meaningful here.",
    }

    reason = (
        f"Live ledger {JSONL.relative_to(ROOT)} was not edited. VIEW has {len(tickets)} order tickets "
        f"in {len(members)} families, {lifetime['n_addon_orders']} addons, {len(changed)} changed ref_ids. "
        f"Ticket-join lifetime pnl before={lifetime['tickets_only']['before']['pnl']} "
        f"(wins {wins_before} on {settled_tickets_before} settled ticket rows) vs after="
        f"{lifetime['tickets_only']['after']['pnl']} (wins {wins_after} on {settled_families_after} families). "
        f"Delta (double-counted family pnl) = {lifetime['tickets_only']['delta_pnl_before_minus_after']}. "
        f"Order-stake sum ${lifetime['stake']['sum_of_order_stakes_unchanged']} is unchanged by the allin fix. "
        "Named addons (altgames800 5000ct, GLonly60 5555ct, eve_BIG 2058ct and 882ct, and PYTEL2FZM 10000ct) "
        f"found_in_changed={wanted_found}. Jsonl multipliers on those addons were already own-payout/stake; "
        "the allin bug is the receipt-join (parent payout / addon stake) used in experiment tables. "
        "IDEA-56 on the changed set is TOO SHORT and lives on barred Nov 28. No betting rule is adopted."
    )

    payload = {
        "exp": 121,
        "idea": "IDEA-158",
        "title": "Corrected ledger VIEW: addon allin and family settlement pnl once",
        "prereg": "exploratory/unregistered; correction of a documented data bug, not a betting rule",
        "generated_at_pt": datetime.now(PT).isoformat(),
        "live_ledger": str(JSONL.relative_to(ROOT)),
        "live_ledger_written": False,
        "view_only_in": str(OUT.relative_to(ROOT)),
        "owner": "Blaine",
        "allin_correct_identity": "this order max_payout_or_contracts / this order stake",
        "allin_bug_identity": "parent receipt payout_if_win / addon stake",
        "lifetime": lifetime,
        "named_addons_in_changed": wanted_found,
        "changed_ref_ids": changed,
        "n_tickets_in_view": len(tickets),
        "tickets": tickets,
        "idea56_changed_set": idea56,
        "barred_nov28_29_shown_apart": True,
        "verdict": "LEDGER_VIEW_BUILT",
        "confidence": "high",
        "verdict_reason": reason,
        "do_not_adopt_a_rule": True,
    }
    OUT.write_text(json.dumps(payload, indent=2, default=str))
    print("EXPERIMENT 121 IDEA-158")
    print("orders", len(orders), "families", len(members), "addons", lifetime["n_addon_orders"],
          "changed", len(changed))
    print("LIFETIME tickets_only", json.dumps(lifetime["tickets_only"]))
    print("stake", lifetime["stake"])
    print("plus orphans", json.dumps(lifetime["tickets_plus_orphan_settlements"]))
    print("wanted", wanted_found)
    for c in changed:
        if c["is_addon"] or c["allin_bug"]:
            print("CHG", c["ref_id"], "allin_before", c["allin_before_parent_payout_over_stake"],
                  "after", c["allin_after_own_payout_over_stake"], "pnl_fam", c["family_settlement_pnl"],
                  "members", c["n_family_members"])
    print("IDEA-56", idea56)
    print("VERDICT LEDGER_VIEW_BUILT high")
    print(reason)
    print("wrote", OUT, "bytes", OUT.stat().st_size)


if __name__ == "__main__":
    main()
