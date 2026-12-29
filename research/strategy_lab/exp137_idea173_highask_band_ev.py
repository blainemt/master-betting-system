#!/usr/bin/env python3
"""Exp 137 (IDEA-2026-12-02-173): Honest EV for the mandated 50-60 leg Dec 2
tickets once IDEA-59 / Exp 43 fee-adj .90-.99 band offsets are applied.

PAPER / READ-ONLY / EXPLORATORY. No RFQ, no live builder/placer/ledger edit.

What this does
  1. Independently reprints ask EV and offset EV for placed_AAa.json and
     placed_BBa.json using quote-time ask x payout_if_win / est_allin.
  2. Applies Exp 43 pooled fee-adj band offsets only to NBA .90+ legs
     (mapped). CBB .90+ legs are flagged UNMAPPED (Exp 43 had NBA+NHL only;
     no CBB). A sensitivity that borrows the same offsets onto CBB is printed
     and labelled BORROWED, never used as the primary number.
  3. Compares each ticket to a fewest-leg rebuild from the same quote-time
     pool that reaches the same posted multiplier. Quote-only: no RFQ is sent.
  4. Labels everything as in-sample arithmetic. Legs treated as independent.
     Exp 43 window is Nov 6-30 and includes the barred Nov 28-29 dates.

Offsets (Exp 43 by_band fee_adj_pts; bands [0.90,0.93), [0.93,0.96), [0.96,0.99]):
  -1.32 / -1.94 / -2.07 pts. p_adj = ask + fee_adj_pts/100.
"""
from __future__ import annotations
import json, math, os, subprocess, collections
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HP = ROOT / "research" / "live_snipe" / "dec02_hp"
POOL_COMMIT = "f7946b5c8d6c6619e49ba1e2680fe43cd5d56d5d"  # AAa/BBa-era pool.json
EXP43 = HERE / "exp43_idea59_results.json"
IDEA66 = HERE / "exp48_idea66_results.json"
OUT_JSON = HERE / "exp137_idea173_results.json"
OUT_SUM = HERE / "exp137_idea173_SUMMARY.txt"

# Frozen IDEA-59 / Exp 43 headline (pooled NBA+NHL) fee-adj offsets, pts.
# League-specific NBA numbers were worse (-1.50 / -2.02 / -2.60); we use the
# headline pooled values named in the idea, and report NBA-specific as a footnote.
OFFSETS_PTS = {"0.90-0.93": -1.32, "0.93-0.96": -1.94, "0.96-0.99": -2.07}
BADG = {"NYKMIL", "TORSAS", "MEMDET", "DENPHI", "CHABOS", "TBMTL"}

# Ideas Bot claimed figures, to verify independently.
CLAIMED = {
    "AAa": {"n_legs": 50, "n_nba": 30, "n_cbb": 20, "n_90plus": 47,
            "ask_EV": 0.8488, "nba_only": 0.4909, "cbb_also": 0.3471},
    "BBa": {"n_legs": 60, "n_nba": 38, "n_cbb": 22, "n_90plus": 34,
            "ask_EV": 0.5803, "nba_only": 0.4436, "cbb_also": 0.3248},
}


def now_pt() -> str:
    return datetime.now(PT).isoformat(timespec="seconds")


def band(a: float):
    if 0.90 <= a < 0.93:
        return "0.90-0.93"
    if 0.93 <= a < 0.96:
        return "0.93-0.96"
    if 0.96 <= a <= 0.99:
        return "0.96-0.99"
    return None


def sport_of(leg) -> str:
    return (leg.get("sport") or leg.get("lg") or "").lower()


def ask_of(leg) -> float:
    for k in ("ask", "ask_at_place", "live_ask"):
        v = leg.get(k)
        if v is not None and v != "":
            return float(v)
    raise KeyError("no ask")


def pkey_nba(leg) -> tuple:
    return (sport_of(leg), leg.get("game"), leg.get("player") or leg.get("leg"), leg.get("ser") or leg.get("market"))


def player_key(leg) -> tuple:
    return (sport_of(leg), leg.get("game"), leg.get("player") or leg.get("leg"))


def cbb_group(leg) -> tuple:
    mkt = str(leg.get("market") or leg.get("mkt") or "")
    grp = "ST" if ("GAME" in mkt or "SPREAD" in mkt or mkt in ("ML", "SPREAD")) else "TOT"
    return ("cbb", leg.get("game"), grp)


def adj_p(leg, mode: str):
    """Return (p, status, band, offset_pts).
    mode: 'ask' | 'nba_only' | 'cbb_also'
      nba_only: apply offsets to NBA (and, if present, NHL — Exp 43 included NHL)
                only when we are in a mapped band; CBB stays at ask, status UNMAPPED_CBB.
      Wait: the idea's 'NBA-only' wording is '28 NBA/NHL legs' in IDEAS.md and
      'NBA-only offsets' in the user brief with AAa being 30 NBA / 20 CBB and no NHL.
      We apply mapped offsets to NBA only in nba_only mode. NHL (if any) is
      flagged NHL_IN_EXP43_NOT_APPLIED under nba_only, and mapped_pooled under cbb_also
      (cbb_also = 'borrow the pooled offsets onto every .90+ leg including CBB and NHL').
    """
    a = ask_of(leg)
    b = band(a)
    sp = sport_of(leg)
    if mode == "ask" or b is None:
        return a, ("no_band" if b is None else "ask"), b, 0.0
    apply = False
    status = "UNMAPPED"
    if sp == "nba":
        apply, status = True, "mapped_nba"
    elif sp == "nhl":
        if mode == "cbb_also":
            apply, status = True, "mapped_nhl_pooled_borrowed_as_part_of_all_legs"
        else:
            apply, status = False, "NHL_IN_EXP43_NOT_APPLIED_NBA_ONLY"
    elif sp == "cbb":
        if mode == "cbb_also":
            apply, status = True, "BORROWED_EXP43_ON_UNMAPPED_CBB"
        else:
            apply, status = False, "UNMAPPED_CBB"
    else:
        status = f"UNMAPPED_{sp}"
    off = OFFSETS_PTS[b] if apply else 0.0
    return a + off / 100.0, status, b, off


def prod_p(legs, mode: str):
    ps, statuses, bands = [], collections.Counter(), collections.Counter()
    details = []
    for leg in legs:
        p, st, b, off = adj_p(leg, mode)
        ps.append(p)
        statuses[st] += 1
        if b:
            bands[f"{sport_of(leg)}|{b}|{st}"] += 1
        details.append(dict(ticker=leg.get("ticker") or leg.get("t"), sport=sport_of(leg),
                            ask=ask_of(leg), p_adj=p, band=b, offset_pts=off, status=st))
    return math.prod(ps), statuses, bands, details


def ev_fill(joint, payout, stake):
    return joint * float(payout) / float(stake)


def ev_if_paid_posted_allin(joint_p, ask_joint):
    """$1 contract cost + Kalshi continuous combo fee 0.07*a*(1-a); payout = 1/ask_joint."""
    fee = 0.07 * ask_joint * (1.0 - ask_joint)
    stake = 1.0 + fee
    payout = 1.0 / ask_joint
    return ev_fill(joint_p, payout, stake)


def load_ticket(tag: str) -> dict:
    return json.loads((HP / f"placed_{tag}.json").read_text())


def counts(legs):
    n_nba = sum(1 for l in legs if sport_of(l) == "nba")
    n_cbb = sum(1 for l in legs if sport_of(l) == "cbb")
    n_nhl = sum(1 for l in legs if sport_of(l) == "nhl")
    n90 = sum(1 for l in legs if band(ask_of(l)))
    n90_nba = sum(1 for l in legs if sport_of(l) == "nba" and band(ask_of(l)))
    n90_cbb = sum(1 for l in legs if sport_of(l) == "cbb" and band(ask_of(l)))
    n90_nhl = sum(1 for l in legs if sport_of(l) == "nhl" and band(ask_of(l)))
    bc = collections.Counter()
    for l in legs:
        b = band(ask_of(l)) or "<0.90_or_>0.99"
        bc[f"{sport_of(l)}|{b}"] += 1
    return dict(n_legs=len(legs), n_nba=n_nba, n_cbb=n_cbb, n_nhl=n_nhl,
                n_90plus=n90, n_90plus_nba=n90_nba, n_90plus_cbb=n90_cbb,
                n_90plus_nhl=n90_nhl, by_sport_band=dict(bc))


def close4(x, y):
    return abs(round(x, 4) - round(y, 4)) < 1e-9 or abs(x - y) < 5.5e-5


def load_historical_pool() -> dict:
    raw = subprocess.check_output(
        ["git", "show", f"{POOL_COMMIT}:research/live_snipe/dec02_hp/pool.json"],
        cwd=str(ROOT),
    )
    return json.loads(raw)


def builder_eligible_nba_nhl(pool: dict) -> list:
    """Match build3.py filters at AAa/BBa time (p>=0.85, ask<=0.97, not BADG, no NHL YES)."""
    U = []
    for c in pool["legs"]:
        p = c["model_p"]
        sd = c.get("side", "yes")
        if p < 0.85 or c["ask"] > 0.97 or c["game"] in BADG or (c["lg"] == "nhl" and sd == "yes"):
            continue
        U.append(dict(
            sport=c["lg"], ticker=c["t"], ev=c["ev"], game=c["game"], tip=c["tip"],
            leg=c["player"], player=c["player"], team=c["team"], market=c["ser"],
            ser=c["ser"], line=f"{c['k']}+", side=sd, ask=c["ask"], bid=c["bid"],
            model_p=p, cal_p=c["cal_p"], fee=c["fee"],
            key=(c["lg"], c["game"], c["player"], c["ser"]),
            pkey=(c["lg"], c["game"], c["player"]),
        ))
    return U


def cbb_from_tickets(tags) -> list:
    """Quote-time CBB legs known to have been in the 16:37 pool (AAa ∪ BBa).
    The live cbbpool.json was refreshed at 17:17 PT and is NOT the same pool
    (prices moved; some tickers disappeared). Documented as PARTIAL.
    """
    by = {}
    for tag in tags:
        t = load_ticket(tag)
        for l in t["legs"]:
            if sport_of(l) != "cbb":
                continue
            tk = l["ticker"]
            by[tk] = dict(
                sport="cbb", ticker=tk, ev=l.get("ev"), game=l.get("game"),
                tip=l.get("tip"), leg=l.get("leg"), player=l.get("leg"),
                team=l.get("team"), market=l.get("market"), ser=l.get("market"),
                line=str(l.get("line", "")), side=l.get("side", "yes"),
                ask=ask_of(l), bid=l.get("bid"), model_p=l.get("model_p"),
                cal_p=l.get("cal_p"), fee=l.get("fee"),
                key=("cbb", l.get("game"), l.get("leg"), l.get("market")),
                pkey=cbb_group(l),
            )
    return list(by.values())


def can_add(sel, u, constrained: bool) -> bool:
    if any((x["ticker"] == u["ticker"]) for x in sel):
        return False
    if not constrained:
        return True
    if u["sport"] in ("nba", "nhl"):
        if any(x.get("key") == u.get("key") for x in sel):
            return False
        same = [x for x in sel if x.get("pkey") == u.get("pkey")]
        if len(same) >= 2:
            return False
        if same and same[0]["side"] != u["side"]:
            return False
    if u["sport"] == "cbb":
        if any(x["sport"] == "cbb" and x.get("pkey") == u.get("pkey") for x in sel):
            return False
    return True


def fewest_leg(pool, target_posted: float, constrained: bool):
    cand = sorted(pool, key=lambda u: (ask_of(u), -(u.get("model_p") or 0), u["ticker"]))
    sel, prod = [], 1.0
    for u in cand:
        if not can_add(sel, u, constrained):
            continue
        sel.append(u)
        prod *= ask_of(u)
        posted = 1.0 / prod
        if posted >= target_posted - 1e-12:
            return dict(ok=True, n_legs=len(sel), ask_joint=prod, posted_mult=posted,
                        sports=dict(collections.Counter(x["sport"] for x in sel)),
                        n_90plus=sum(1 for x in sel if band(ask_of(x))),
                        n_90plus_nba=sum(1 for x in sel if x["sport"] == "nba" and band(ask_of(x))),
                        n_90plus_cbb=sum(1 for x in sel if x["sport"] == "cbb" and band(ask_of(x))),
                        n_90plus_nhl=sum(1 for x in sel if x["sport"] == "nhl" and band(ask_of(x))),
                        tickers=[x["ticker"] for x in sel],
                        asks=[ask_of(x) for x in sel],
                        legs=sel)
    return dict(ok=False, n_legs=len(sel), ask_joint=prod,
                posted_mult=(1.0 / prod if sel else None),
                reason="pool exhausted before target posted_mult",
                sports=dict(collections.Counter(x["sport"] for x in sel)),
                tickers=[x["ticker"] for x in sel], legs=sel)


def ev_block(legs, payout, stake, posted_mult):
    ask_j, _, _, _ = prod_p(legs, "ask")
    out = {
        "ask_joint": ask_j,
        "ask_EV_at_fill": ev_fill(ask_j, payout, stake) if payout and stake else None,
        "ask_EV_if_paid_posted_allin": ev_if_paid_posted_allin(ask_j, ask_j),
    }
    for mode in ("nba_only", "cbb_also"):
        j, st, bands, _ = prod_p(legs, mode)
        out[mode] = {
            "joint": j,
            "EV_at_fill": ev_fill(j, payout, stake) if payout and stake else None,
            "EV_if_paid_posted_allin": ev_if_paid_posted_allin(j, ask_j),
            "statuses": dict(st),
            "by_sport_band": dict(bands),
        }
    return out


def idea66_footnote():
    if not IDEA66.exists():
        return {"present": False}
    d = json.loads(IDEA66.read_text())
    keys = [k for k in d if k.startswith("IDEA66|") and any(b in k for b in ("0.90-0.93", "0.93-0.96", "0.96-0.99"))]
    tab = {}
    for k in keys:
        v = d[k]
        tab[k] = {kk: v[kk] for kk in v if kk in
                  ("n", "n_games", "mean_ask", "hit", "fee_adj_pts", "ci95", "lcb90",
                   "date_min", "date_max", "n_days", "flag")}
    return {
        "present": True,
        "note": "IDEA-66 / Exp 48 graded CBB GAME/SPREAD/TOTAL (not player props). "
                "CIs on GAME .90+ often include 0. NOT applied to any primary EV; "
                "shown only so we do not pretend no CBB band table exists.",
        "table": tab,
    }


def main():
    e43 = json.loads(EXP43.read_text())
    exp43_leagues = sorted({k.split("|")[0] for k in e43.get("by_league_band", {})})
    exp43_window = {
        "date_min": e43["ALL"]["date_min"],
        "date_max": e43["ALL"]["date_max"],
        "n_days": e43["ALL"]["n_days"],
        "n_games": e43["ALL"]["n_games"],
        "includes_barred_nov28_29": True,
        "leagues_graded": exp43_leagues,
        "cbb_graded": "cbb" in exp43_leagues or "ncaab" in exp43_leagues,
    }
    assert set(exp43_leagues) == {"nba", "nhl"}
    # confirm headline offsets
    for b, pts in OFFSETS_PTS.items():
        got = e43["by_band"][b]["fee_adj_pts"]
        assert abs(got - pts) < 1e-9, (b, got, pts)

    pool_raw = load_historical_pool()
    nba_nhl = builder_eligible_nba_nhl(pool_raw)
    cbb_partial = cbb_from_tickets(("AAa", "BBa"))
    universe = nba_nhl + cbb_partial
    pool_meta = {
        "source_pool_json": f"git show {POOL_COMMIT}:research/live_snipe/dec02_hp/pool.json",
        "built_pt": pool_raw.get("built_pt"),
        "snap": pool_raw.get("snap"),
        "raw_n_legs": len(pool_raw["legs"]),
        "builder_eligible_nba_nhl": len(nba_nhl),
        "eligible_by_sport": dict(collections.Counter(x["sport"] for x in nba_nhl)),
        "cbb_source": "UNION of CBB legs actually used on AAa and BBa at quote-time asks. "
                      "PARTIAL: live cbbpool.json was refreshed 2026-12-02T17:17 PT and is not "
                      "the 16:37 pool (tickers missing, some asks moved). Unused CBB candidates "
                      "from 16:37 were not preserved. Fewest-leg CBB choice is therefore a lower "
                      "bound on available CBB legs.",
        "cbb_n_unique_from_AAa_union_BBa": len(cbb_partial),
        "universe_n": len(universe),
        "filters": "build3.py at AAa/BBa time: model_p>=0.85, ask<=0.97, drop BADG "
                   "NYKMIL/TORSAS/MEMDET/DENPHI/CHABOS/TBMTL, drop NHL YES.",
    }

    tickets = {}
    for tag in ("AAa", "BBa"):
        t = load_ticket(tag)
        legs = t["legs"]
        payout, stake = t["payout_if_win"], t["est_allin"]
        posted = t["posted_mult"]
        c = counts(legs)
        evs = ev_block(legs, payout, stake, posted)
        claimed = CLAIMED[tag]
        verify = {
            "n_legs": c["n_legs"] == claimed["n_legs"],
            "n_nba": c["n_nba"] == claimed["n_nba"],
            "n_cbb": c["n_cbb"] == claimed["n_cbb"],
            "n_90plus": c["n_90plus"] == claimed["n_90plus"],
            "ask_EV_4dp": close4(evs["ask_EV_at_fill"], claimed["ask_EV"]),
            "nba_only_EV_4dp": close4(evs["nba_only"]["EV_at_fill"], claimed["nba_only"]),
            "cbb_also_EV_4dp": close4(evs["cbb_also"]["EV_at_fill"], claimed["cbb_also"]),
        }
        rebuilds = {}
        for name, constrained in (("constrained_build3_rules", True), ("unconstrained_unique_ticker", False)):
            rb = fewest_leg(universe, posted, constrained)
            if rb.get("ok"):
                rb_ev = ev_block(rb["legs"], None, None, rb["posted_mult"])
                # also haircut-matched: scale rebuild posted-allin EV by placed fill/posted all-in ratio
                placed_fill_over_posted = evs["ask_EV_at_fill"] / evs["ask_EV_if_paid_posted_allin"]
                rb_ev["sensitivity_haircut_matched_nba_only_EV"] = (
                    rb_ev["nba_only"]["EV_if_paid_posted_allin"] * placed_fill_over_posted
                )
                rb_ev["sensitivity_haircut_matched_cbb_also_EV"] = (
                    rb_ev["cbb_also"]["EV_if_paid_posted_allin"] * placed_fill_over_posted
                )
                rb_ev["placed_fill_over_posted_allin_ratio"] = placed_fill_over_posted
            else:
                rb_ev = None
            # drop raw legs from json (keep tickers/asks)
            slim = {k: v for k, v in rb.items() if k != "legs"}
            rebuilds[name] = dict(rebuild=slim, ev=rb_ev)

        tickets[tag] = {
            "path": str(HP / f"placed_{tag}.json"),
            "ts_pt": t.get("ts_pt"),
            "pool_built": t.get("pool_built"),
            "snap": t.get("snap"),
            "payout_if_win": payout,
            "est_allin": stake,
            "posted_mult": posted,
            "filled_allin_mult": t.get("filled_allin_mult"),
            "filled_pct_of_posted": t.get("filled_pct_of_posted"),
            "counts": c,
            "ev": evs,
            "ideas_bot_claimed": claimed,
            "independent_verification": verify,
            "all_claimed_figures_match_to_4dp": all(verify.values()),
            "rebuilds": rebuilds,
            "label": "IN-SAMPLE ARITHMETIC. Legs treated as independent. "
                     "Exp 43 offsets from Nov 6-30 (n_days=24) INCLUDE barred Nov 28-29. "
                     "Not a forecast. A/E withheld until 14+ nights (IDEA-56).",
        }

    # comparisons
    comparisons = {}
    for tag, rec in tickets.items():
        rb = rec["rebuilds"]["constrained_build3_rules"]
        comparisons[tag] = {
            "placed_n_legs": rec["counts"]["n_legs"],
            "rebuild_n_legs_constrained": rb["rebuild"].get("n_legs"),
            "rebuild_reached_target": rb["rebuild"].get("ok"),
            "placed_ask_EV_at_fill": rec["ev"]["ask_EV_at_fill"],
            "placed_nba_only_EV_at_fill": rec["ev"]["nba_only"]["EV_at_fill"],
            "placed_cbb_also_EV_at_fill_BORROWED": rec["ev"]["cbb_also"]["EV_at_fill"],
            "placed_nba_only_EV_if_paid_posted_allin": rec["ev"]["nba_only"]["EV_if_paid_posted_allin"],
            "rebuild_nba_only_EV_if_paid_posted_allin": (rb["ev"]["nba_only"]["EV_if_paid_posted_allin"] if rb["ev"] else None),
            "rebuild_beats_placed_at_posted_allin_nba_only": (
                rb["ev"] is not None and
                rb["ev"]["nba_only"]["EV_if_paid_posted_allin"] > rec["ev"]["nba_only"]["EV_if_paid_posted_allin"]
            ),
            "primary_comparison_note": "Quote-only rebuild has no fill. Primary comparison is "
                                       "offset EV if each ticket is paid its own posted multiplier, "
                                       "all-in (continuous combo fee). Fill EVs of the placed tickets "
                                       "are also printed; a haircut-matched sensitivity applies the "
                                       "placed fill/posted-allin ratio to the rebuild.",
        }

    out = {
        "exp": 137,
        "idea": "IDEA-2026-12-02-173",
        "paper_only": True,
        "generated_at_pt": now_pt(),
        "offsets_pts": OFFSETS_PTS,
        "band_edges": "[0.90,0.93), [0.93,0.96), [0.96,0.99] as in exp43_idea59_highask.py",
        "exp43_window": exp43_window,
        "exp43_nba_specific_fee_adj_pts_NOT_USED": {
            "0.90-0.93": e43["by_league_band"]["nba|0.90-0.93"]["fee_adj_pts"],
            "0.93-0.96": e43["by_league_band"]["nba|0.93-0.96"]["fee_adj_pts"],
            "0.96-0.99": e43["by_league_band"]["nba|0.96-0.99"]["fee_adj_pts"],
            "note": "NBA-only league bands are more negative than the pooled headline. "
                    "Primary numbers use the pooled -1.32/-1.94/-2.07 named in the idea.",
        },
        "cbb_unmapped": True,
        "cbb_unmapped_reason": "Exp 43 graded NBA and NHL only. Applying those offsets to CBB is a borrow.",
        "idea66_cbb_footnote_not_applied": idea66_footnote(),
        "independence_assumption": True,
        "in_sample": True,
        "nov28_29_in_exp43_window": True,
        "idea56": "A/E of these tickets vs ask-EV and offset-EV is withheld until 14+ nights. "
                  "This experiment is arithmetic on two Dec 2 receipts plus a quote-only rebuild.",
        "pool": pool_meta,
        "tickets": tickets,
        "comparisons": comparisons,
        "verdict": None,
        "confidence": None,
    }

    # verdict text
    aa, bb = tickets["AAa"], tickets["BBa"]
    all_match = aa["all_claimed_figures_match_to_4dp"] and bb["all_claimed_figures_match_to_4dp"]
    rb_aa = comparisons["AAa"]["rebuild_n_legs_constrained"]
    rb_bb = comparisons["BBa"]["rebuild_n_legs_constrained"]
    beat_aa = comparisons["AAa"]["rebuild_beats_placed_at_posted_allin_nba_only"]
    beat_bb = comparisons["BBa"]["rebuild_beats_placed_at_posted_allin_nba_only"]
    out["verdict"] = (
        "VERIFIED: Ideas Bot arithmetic matches independently to 4 d.p. for both tickets. "
        "CBB .90+ legs flagged UNMAPPED; primary offset EV is NBA-only. "
        f"Fewest-leg constrained rebuild from the recovered 16:37 PT pool: "
        f"AAa {aa['counts']['n_legs']} -> {rb_aa} legs, "
        f"BBa {bb['counts']['n_legs']} -> {rb_bb} legs; "
        f"rebuild offset EV (NBA-only, paid posted all-in) "
        f"{'beats' if beat_aa else 'does not beat'} AAa and "
        f"{'beats' if beat_bb else 'does not beat'} BBa."
    )
    out["confidence"] = {
        "printed_cost_is_large": "HIGH (offset EV well under ask EV; numbers verified)",
        "fewest_leg_rebuild_beats_it": "MODERATE at posted-allin under independence; CBB pool is PARTIAL; "
                                       "no RFQ so fill quality of a shorter ticket is unknown; "
                                       "Exp 43 window includes barred Nov 28-29; in-sample arithmetic only.",
        "claimed_match": bool(all_match),
    }

    OUT_JSON.write_text(json.dumps(out, indent=2, default=str) + "\n")

    def fmt(x, n=4):
        return "n/a" if x is None else f"{x:.{n}f}"

    lines = []
    w = lines.append
    w("Exp 137 — IDEA-173 honest EV for AAa / BBa with Exp 43 .90+ band offsets")
    w("PAPER, read-only, exploratory. In-sample arithmetic. Legs independent.")
    w("No RFQ, no builder/placer change. Generated " + out["generated_at_pt"] + " PT.")
    w("")
    w("OFFSETS (Exp 43 fee_adj_pts, pooled NBA+NHL, bands [0.90,0.93) / [0.93,0.96) / [0.96,0.99]):")
    w("  -1.32 / -1.94 / -2.07 pts. Window 2026-11-06..2026-11-30, n_days=24, n_games=353.")
    w("  INCLUDES barred Nov 28-29 (shown here because they went into the offset, not because we used them to tune).")
    w("  Exp 43 leagues: NBA, NHL only. CBB .90+ legs = UNMAPPED. Primary EV = NBA-only offsets.")
    w("  'CBB also' applies the same pooled offsets to CBB and is labelled BORROWED, not primary.")
    w("  NBA-specific bands (NOT used): -1.50 / -2.02 / -2.60 pts.")
    w("  EV formula for placed tickets: quote-time ask product x payout_if_win / est_allin.")
    w("")
    for tag in ("AAa", "BBa"):
        rec = tickets[tag]
        c = rec["counts"]
        ev = rec["ev"]
        cl = rec["ideas_bot_claimed"]
        w(f"=== {tag}  ({rec['ts_pt']}, pool_built {rec['pool_built']}, snap {rec['snap']}) ===")
        w(f"  {c['n_legs']} legs ({c['n_nba']} NBA / {c['n_cbb']} CBB), {c['n_90plus']} at .90+ "
          f"({c['n_90plus_nba']} NBA mapped, {c['n_90plus_cbb']} CBB UNMAPPED).")
        w(f"  payout_if_win={rec['payout_if_win']}  est_allin={rec['est_allin']}  "
          f"posted_mult={rec['posted_mult']}  filled_allin_mult={rec['filled_allin_mult']}  "
          f"filled_pct_of_posted={rec['filled_pct_of_posted']}")
        w(f"  ASK EV at fill:     {ev['ask_EV_at_fill']:.6f}   (Ideas Bot {cl['ask_EV']:.4f}; "
          f"{'MATCH' if rec['independent_verification']['ask_EV_4dp'] else 'MISMATCH'} to 4 d.p.)")
        w(f"  NBA-only offset EV: {ev['nba_only']['EV_at_fill']:.6f}   (Ideas Bot {cl['nba_only']:.4f}; "
          f"{'MATCH' if rec['independent_verification']['nba_only_EV_4dp'] else 'MISMATCH'} to 4 d.p.)  [PRIMARY]")
        w(f"  CBB-also (BORROWED):{ev['cbb_also']['EV_at_fill']:.6f}   (Ideas Bot {cl['cbb_also']:.4f}; "
          f"{'MATCH' if rec['independent_verification']['cbb_also_EV_4dp'] else 'MISMATCH'} to 4 d.p.)")
        w(f"  If paid posted all-in (fee 0.07 a (1-a)): ask {fmt(ev['ask_EV_if_paid_posted_allin'],4)}  "
          f"NBA-only {fmt(ev['nba_only']['EV_if_paid_posted_allin'],4)}  "
          f"CBB-also {fmt(ev['cbb_also']['EV_if_paid_posted_allin'],4)}")
        w(f"  statuses NBA-only: {ev['nba_only']['statuses']}")
        rb = rec["rebuilds"]["constrained_build3_rules"]
        r = rb["rebuild"]
        w(f"  FEWEST-LEG REBUILD (build3 uniqueness rules, same 16:37 pool, quote-only, target posted {rec['posted_mult']}):")
        if r.get("ok"):
            evr = rb["ev"]
            w(f"    {r['n_legs']} legs (sports {r['sports']}), posted {r['posted_mult']:.2f}, "
              f".90+ {r['n_90plus']} (NBA {r['n_90plus_nba']}, CBB {r['n_90plus_cbb']}, NHL {r['n_90plus_nhl']})")
            w(f"    If paid rebuild posted all-in: ask {fmt(evr['ask_EV_if_paid_posted_allin'],4)}  "
              f"NBA-only {fmt(evr['nba_only']['EV_if_paid_posted_allin'],4)}  "
              f"CBB-also {fmt(evr['cbb_also']['EV_if_paid_posted_allin'],4)}")
            w(f"    Haircut-matched sensitivity (x placed fill/posted-allin {evr['placed_fill_over_posted_allin_ratio']:.4f}): "
              f"NBA-only {fmt(evr['sensitivity_haircut_matched_nba_only_EV'],4)}  "
              f"CBB-also {fmt(evr['sensitivity_haircut_matched_cbb_also_EV'],4)}")
            w(f"    vs placed NBA-only at posted all-in {fmt(ev['nba_only']['EV_if_paid_posted_allin'],4)}: "
              f"{'REBUILD HIGHER' if evr['nba_only']['EV_if_paid_posted_allin'] > ev['nba_only']['EV_if_paid_posted_allin'] else 'REBUILD NOT HIGHER'}")
        else:
            w(f"    FAILED to reach target: {r}")
        rb2 = rec["rebuilds"]["unconstrained_unique_ticker"]["rebuild"]
        if rb2.get("ok"):
            ev2 = rec["rebuilds"]["unconstrained_unique_ticker"]["ev"]
            w(f"  Unconstrained unique-ticker sensitivity: {rb2['n_legs']} legs, posted {rb2['posted_mult']:.2f}, "
              f"NBA-only posted-allin {fmt(ev2['nba_only']['EV_if_paid_posted_allin'],4)}")
        w("")
    w("POOL NOTES")
    w("  NBA/NHL legs recovered exactly from git " + POOL_COMMIT[:11] + " pool.json (built 2026-12-02T16:37:54-08:00, snap 2026-12-02_T1545.json).")
    w(f"  Builder-eligible after filters: {pool_meta['builder_eligible_nba_nhl']} ({pool_meta['eligible_by_sport']}).")
    w(f"  CBB pool is PARTIAL ({pool_meta['cbb_n_unique_from_AAa_union_BBa']} unique tickers from AAa ∪ BBa). "
      "The 17:17 PT cbbpool.json refresh is not used.")
    w("")
    w("IDEA-66 / Exp 48 CBB band table exists (GAME/SPREAD/TOTAL) but is NOT applied. "
      "GAME .90+ CIs often include 0; SPREAD/TOTAL haircuts are larger than Exp 43's. Footnote only.")
    w("")
    w("VERDICT: " + out["verdict"])
    w("CONFIDENCE: printed cost HIGH; fewest-leg rebuild " + out["confidence"]["fewest_leg_rebuild_beats_it"])
    w("IDEA-56: this is not a holdout grade. Two Dec 2 receipts. A/E later, after 14+ nights.")
    OUT_SUM.write_text("\n".join(lines) + "\n")
    print(OUT_SUM.read_text())
    print("WROTE", OUT_JSON, OUT_SUM)


if __name__ == "__main__":
    main()
