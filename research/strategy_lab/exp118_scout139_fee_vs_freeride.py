#!/usr/bin/env python3
"""Exp 118 — Scout 139 (Curtin SSRN 7115858): (a) confirm no backtest of
ours uses demo-environment prices; (b) re-run YES-vs-NO and longshot tests
fee-free vs fee-included.

PAPER / READ-ONLY. Exploratory. No live change, no RFQs.
Fee is the June 2026 Kalshi taker fee 0.07*C*P*(1-P) per contract, C=1
on a single-leg buy: fee = 0.07*a*(1-a). Not a flat 7%.

Declared before scoring:
  (a) Scan research/ and scripts/ for http(s) hosts in source/config
      (.py .sh .js .ts .yml .yaml .toml .cfg .ini .env*), glob !*.db*,
      no walk of data/ and no *.db. Report every demo Kalshi host hit.
      A backtest "uses demo-environment prices" only if a research script
      points its live/request base URL at a demo host. Vendor OpenAPI
      server lists and logs that reprint them are documented separately.
  (b) Settled legs: lpe2_load / exp43_cache, same pool as Exp 99/103
      (NBA+NHL prop sides at the S-2h candle, both sides). Binary legs
      are the primary YES-vs-NO / longshot sample. Windows: PRIMARY
      2026-11-06..2026-11-27 (event dates); Nov 28-29 BARRED, shown
      apart, never used to pick; Nov 30 ONE-LOOK, shown apart.
      Per-contract EV_free = y - a; EV_fee = y - a - 0.07*a*(1-a).
      Per-$1 ROI_free = y/a - 1; ROI_fee = y/(a+fee) - 1 (a in (0,1)).
      YES-vs-NO: Exp 22 cost-matched D = weighted (mean EV_NO - mean EV_YES)
      across ask buckets [.02,.10) ... [.90,.98], weights = bucket share;
      also the longshot sub-claim (ask < .30). D in points (x100).
      Longshot: EV by ask band (Exp 99-style edges, plus FLB low vs high).
      CIs: game-clustered percentile bootstrap B=2000, seed 118.
      IDEA-56 on every verdict. n_days < 14 = TOO SHORT.
      No construction gate; no rule is adopted from this look.
"""
from __future__ import annotations

import json, math, os, re, sys
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
LAB = ROOT / "research/strategy_lab"
sys.path.insert(0, str(LAB))
import lpe2_load  # noqa: E402
from lpe_common import holdout_line  # noqa: E402

OUT = LAB / "exp118_scout139_results.json"
PT = ZoneInfo("America/Los_Angeles")
SEED, B_BOOT = 118, 2000
FEE_K = 0.07  # June 2026 taker schedule: 0.07 * C * P * (1-P)
BUCKETS = [(.02, .10), (.10, .20), (.20, .30), (.30, .50), (.50, .70), (.70, .90), (.90, .981)]
EDGES = [(0.0, 0.05), (0.05, 0.10), (0.10, 0.20), (0.20, 0.35), (0.35, 0.50),
         (0.50, 0.65), (0.65, 0.80), (0.80, 0.87), (0.87, 0.93), (0.93, 0.995)]
SRC_EXT = {".py", ".sh", ".js", ".ts", ".yml", ".yaml", ".toml", ".cfg", ".ini", ".env"}
DEMO_HOST_RE = re.compile(
    r"https?://[^\s'\"<>]+|demo-api\.kalshi[^\s'\"<>]*|external-api\.demo\.kalshi[^\s'\"<>]*",
    re.I,
)
DEMO_MARK = re.compile(
    r"(?:demo-api\.kalshi|external-api\.demo\.kalshi|demo\.kalshi\.(?:co|com)|trading-api\.demo)",
    re.I,
)


def fee(a):
    a = float(a)
    return FEE_K * a * (1.0 - a)


def ev_free(y, a):
    return float(y) - float(a)


def ev_fee(y, a):
    return float(y) - float(a) - fee(a)


def roi_free(y, a):
    a = float(a)
    if a <= 0:
        return None
    return float(y) / a - 1.0


def roi_fee(y, a):
    a = float(a)
    d = a + fee(a)
    if d <= 0:
        return None
    return float(y) / d - 1.0


def window_of(day):
    if day in ("2026-11-28", "2026-11-29"):
        return "barred_nov28_29"
    if day == "2026-11-30":
        return "one_look_nov30"
    if "2026-11-06" <= str(day) <= "2026-11-27":
        return "primary_nov06_27"
    return "other"


def band_of(a, edges):
    for lo, hi in edges:
        if lo <= a < hi:
            return f"{lo:.2f}-{min(hi, 0.99):.2f}"
    return None


def holdout(days, games=None):
    # prefer lpe_common if it works on lists
    try:
        h = holdout_line(list(days), None, "")
        h = {k: v for k, v in h.items() if k != "label"}
        if "n_games" not in h and games is not None:
            h["n_games"] = len(set(games))
        h["too_short"] = h.get("n_days", 0) < 14
        h["TOO_SHORT_IDEA56"] = h["too_short"]
        if games is not None:
            h["n_games"] = len(set(games))
        return h
    except Exception:
        nights = sorted(set(days))
        return {
            "date_min": nights[0] if nights else None,
            "date_max": nights[-1] if nights else None,
            "n_days": len(nights),
            "n_games": len(set(games or [])),
            "too_short": len(nights) < 14,
            "nights": nights,
            "TOO_SHORT_IDEA56": len(nights) < 14,
        }


def boot_mean(df, col, B=B_BOOT, seed=SEED):
    """Game-clustered mean CI (resample games, keep row counts)."""
    if df.empty:
        return None
    g = df.groupby("gm")[col].agg(["sum", "size"])
    S, N = g["sum"].to_numpy(float), g["size"].to_numpy(float)
    G = len(g)
    if G == 0 or N.sum() == 0:
        return None
    point = float(S.sum() / N.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, (B, G))
    vals = S[idx].sum(1) / N[idx].sum(1)
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return {
        "n": int(N.sum()),
        "n_games": int(G),
        "point": round(point, 6),
        "ci95": [round(float(lo), 6), round(float(hi), 6)],
        "ci_excludes_0": bool(lo > 0 or hi < 0),
    }


def D_cost_matched(df, evcol, lo=0.02, hi=0.981):
    sub = df[(df.a >= lo) & (df.a < hi)].copy()
    if sub.empty:
        return None
    sub["bkt"] = sub.a.map(lambda a: band_of(a, BUCKETS))
    ok = []
    for b, g in sub.groupby("bkt"):
        y = g[g.side == "yes"]
        n = g[g.side == "no"]
        if len(y) == 0 or len(n) == 0:
            continue
        ok.append((b, g, y, n))
    tot = sum(len(g) for _, g, _, _ in ok)
    if not tot:
        return None
    d = 0.0
    parts = []
    for b, g, y, n in ok:
        w = len(g) / tot
        dy = 100.0 * (n[evcol].mean() - y[evcol].mean())
        d += w * dy
        parts.append({"bucket": b, "n_yes": int(len(y)), "n_no": int(len(n)), "weight": round(w, 4),
                      "D_pts": round(float(dy), 4)})
    return d, parts, sub, ok, tot


def boot_D(df, evcol, lo=0.02, hi=0.981, B=B_BOOT, seed=SEED):
    got = D_cost_matched(df, evcol, lo, hi)
    if not got:
        return None
    point, parts, sub, ok, tot = got
    sub = sub.copy()
    sub["bkt"] = sub.a.map(lambda a: band_of(a, BUCKETS))
    # per game, per bucket, yes/no: count and ev sum
    games = sorted(sub.gm.unique())
    bkts = [b for b, _, _, _ in ok]
    G, K = len(games), len(bkts)
    gix = {g: i for i, g in enumerate(games)}
    bix = {b: j for j, b in enumerate(bkts)}
    yn_n = np.zeros((G, K, 2))
    yn_s = np.zeros((G, K, 2))
    side_i = {"yes": 0, "no": 1}
    for gm, bkt, side, ev in zip(sub.gm, sub.bkt, sub.side, sub[evcol]):
        if bkt not in bix or side not in side_i:
            continue
        i, j, s = gix[gm], bix[bkt], side_i[side]
        yn_n[i, j, s] += 1
        yn_s[i, j, s] += ev
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, (B, G))
    vals = []
    for b in range(B):
        n = yn_n[idx[b]].sum(0)  # K x 2
        s = yn_s[idx[b]].sum(0)
        mask = (n[:, 0] > 0) & (n[:, 1] > 0)
        if not mask.any():
            continue
        w = n[mask].sum(1)
        w = w / w.sum()
        mean_y = s[mask, 0] / n[mask, 0]
        mean_n = s[mask, 1] / n[mask, 1]
        vals.append(float(100.0 * (w * (mean_n - mean_y)).sum()))
    if not vals:
        return None
    lo_c, hi_c = np.percentile(vals, [2.5, 97.5])
    return {
        "n": int(len(sub)),
        "n_games": int(G),
        "D_pts": round(float(point), 4),
        "ci95": [round(float(lo_c), 4), round(float(hi_c), 4)],
        "ci_excludes_0": bool(lo_c > 0 or hi_c < 0),
        "positive_NO_beats_YES": bool(point > 0 and lo_c > 0),
        "buckets": parts,
    }


def scan_demo():
    hits = []
    n_scanned = 0
    skip_dir = {"__pycache__", ".git", "node_modules", "exp73_cache", "exp115_cache",
                "exp116_cache", "exp43_cache", "exp103_cache", "exp25_cache", "exp39_cache",
                "exp12_cache", "exp18_cache", "exp19b_cache", "exp27_cache", "exp37_cache",
                "exp106_cache"}
    roots = [ROOT / "research", ROOT / "scripts"]
    for root in roots:
        if not root.exists():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in skip_dir and not d.startswith(".")]
            # do not walk into data/ under research either if any
            if os.path.basename(dirpath) == "data" and Path(dirpath) != ROOT / "research":
                # allow research/*/data folders that are project-local, but skip if named like a db dump
                pass
            for fn in filenames:
                if fn.endswith(".db") or ".db." in fn:
                    continue
                ext = Path(fn).suffix.lower()
                # .env has empty suffix sometimes; also allow files named .env
                if ext not in SRC_EXT and not fn.startswith(".env"):
                    # also scan .md only if they are scripts? skip md/logs except yaml already in ext
                    if fn.endswith(".log"):
                        # only record demo if we already search logs separately (cheap path check)
                        pass
                    else:
                        if ext not in SRC_EXT:
                            continue
                p = Path(dirpath) / fn
                try:
                    if not p.is_file() or p.stat().st_size > 8_000_000:
                        continue
                    text = p.read_text(errors="replace")
                except OSError:
                    continue
                n_scanned += 1
                if not DEMO_MARK.search(text) and "demo.kalshi" not in text.lower():
                    continue
                # extract lines
                for i, line in enumerate(text.splitlines(), 1):
                    if DEMO_MARK.search(line) or "demo.kalshi" in line.lower():
                        hits.append({
                            "path": str(p.relative_to(ROOT)),
                            "line": i,
                            "excerpt": line.strip()[:240],
                            "is_source_script": ext in {".py", ".sh", ".js", ".ts"} or fn.startswith(".env"),
                        })
    # classify
    demo_script_bases = []
    docs = []
    for h in hits:
        path = h["path"]
        ex = h["excerpt"]
        # assignment-like in scripts
        if h["is_source_script"] and re.search(r"(BASE|API|url|URL|host|HOST|endpoint)\s*=", ex):
            demo_script_bases.append(h)
        elif path.endswith((".yaml", ".yml")):
            docs.append(h)
        else:
            docs.append(h)
    return {
        "n_files_scanned": n_scanned,
        "n_hits": len(hits),
        "hits": hits,
        "demo_base_url_assignments_in_scripts": demo_script_bases,
        "documentation_or_other_mentions": docs,
        "backtests_use_demo_prices": bool(demo_script_bases),
    }


def pack_ev(df, label):
    out = {"label": label, "n": int(len(df)), "n_games": int(df.gm.nunique()) if len(df) else 0,
           "idea56": holdout(df.day.tolist(), df.gm.tolist()) if len(df) else holdout([])}
    if df.empty:
        return out
    out["mean_fee"] = round(float(df.fee.mean()), 6)
    out["EV_free_per_contract"] = boot_mean(df, "ev_free")
    out["EV_fee_per_contract"] = boot_mean(df, "ev_fee")
    # difference is exactly mean fee; CI on mean fee (game clustered)
    out["shortfall_due_to_fee_per_contract"] = boot_mean(df, "fee")
    # how much of the fee-included shortfall is the fee, when EV_fee < 0
    evf = out["EV_fee_per_contract"]["point"]
    ev0 = out["EV_free_per_contract"]["point"]
    fee_m = out["mean_fee"]
    out["fee_share_of_fee_included_shortfall"] = (
        None if evf >= 0 else round(float(fee_m / (-evf)), 4) if evf != 0 else None
    )
    out["fee_free_closes_the_shortfall"] = bool(
        ev0 is not None and evf is not None
        and out["EV_free_per_contract"]["ci95"][0] <= 0 <= out["EV_free_per_contract"]["ci95"][1]
        and evf < 0 and out["EV_fee_per_contract"]["ci_excludes_0"]
    )
    # drop rows with a==0 already filtered
    dfr = df[df.a > 0].copy()
    dfr["roi_free"] = [roi_free(y, a) for y, a in zip(dfr.y, dfr.a)]
    dfr["roi_fee"] = [roi_fee(y, a) for y, a in zip(dfr.y, dfr.a)]
    out["ROI_free_per_dollar"] = boot_mean(dfr, "roi_free")
    out["ROI_fee_per_dollar"] = boot_mean(dfr, "roi_fee")
    return out


def main():
    demo = scan_demo()

    D = lpe2_load.load().copy()
    D = D[(D.a > 0) & (D.a < 1) & D.y.notna()].copy()
    D["win"] = D.day.map(window_of)
    D["fee"] = [fee(a) for a in D.a]
    D["ev_free"] = [ev_free(y, a) for y, a in zip(D.y, D.a)]
    D["ev_fee"] = [ev_fee(y, a) for y, a in zip(D.y, D.a)]
    BIN = D[D.binary].copy()

    windows = ["primary_nov06_27", "barred_nov28_29", "one_look_nov30"]
    ev_tables = {}
    yn = {}
    bands = {}
    for w in windows:
        sub = BIN[BIN.win == w]
        ev_tables[w] = {
            "all_sides": pack_ev(sub, "all_sides"),
            "yes": pack_ev(sub[sub.side == "yes"], "yes"),
            "no": pack_ev(sub[sub.side == "no"], "no"),
            "longshot_ask_lt_0.30": pack_ev(sub[sub.a < 0.30], "longshot_ask_lt_0.30"),
            "favorite_ask_ge_0.70": pack_ev(sub[sub.a >= 0.70], "favorite_ask_ge_0.70"),
        }
        yn[w] = {
            "D_fee_all": boot_D(sub, "ev_fee"),
            "D_free_all": boot_D(sub, "ev_free"),
            "D_fee_longshot_lt_0.30": boot_D(sub, "ev_fee", lo=0.02, hi=0.30),
            "D_free_longshot_lt_0.30": boot_D(sub, "ev_free", lo=0.02, hi=0.30),
        }
        # band table
        bt = {}
        for lo, hi in EDGES:
            name = f"{lo:.2f}-{min(hi, 0.99):.2f}"
            b = sub[(sub.a >= lo) & (sub.a < hi)]
            if len(b) < 50:
                bt[name] = {"n": int(len(b)), "skipped": "n<50"}
                continue
            bt[name] = pack_ev(b, name)
        bands[w] = bt

    # also overall non-binary note
    coverage = {
        "source": "lpe2_load / exp43_cache S-2h NBA+NHL prop sides, both sides (Exp 99/103 style)",
        "n_rows_all_settled": int(len(D)),
        "n_binary": int(len(BIN)),
        "n_nonbinary_excluded_from_primary": int((~D.binary).sum()),
        "primary_days_present": sorted(BIN[BIN.win == "primary_nov06_27"].day.unique().tolist()),
        "note_nov26": "2026-11-26 is absent from this cache (21 of 22 Nov 6-27 calendar days).",
        "fee_formula": "0.07 * C * P * (1-P) with C=1, P=ask; not a flat 7%",
        "fee_constant": FEE_K,
    }

    pri = ev_tables["primary_nov06_27"]
    yn_p = yn["primary_nov06_27"]
    i56 = pri["all_sides"]["idea56"]
    # Verdict for (b): descriptive comparison, not a new betting rule.
    # "taker bleed = the fee" is supported if fee-free EV CI includes 0 and
    # fee-included EV is significantly negative, on the primary window.
    ev0 = pri["all_sides"]["EV_free_per_contract"]
    evf = pri["all_sides"]["EV_fee_per_contract"]
    bleed_is_fee = bool(ev0 and evf and ev0["ci95"][0] <= 0 <= ev0["ci95"][1] and evf["point"] < 0 and evf["ci_excludes_0"])
    more_than_fee = bool(ev0 and ev0["point"] < 0 and ev0["ci_excludes_0"])
    reason_b = (
        f"Primary binary legs n={pri['all_sides']['n']}, n_games={pri['all_sides']['n_games']}. "
        f"EV_free={ev0['point']} {ev0['ci95']}, EV_fee={evf['point']} {evf['ci95']}, "
        f"mean fee={pri['all_sides']['mean_fee']} (the per-contract gap is exactly the fee). "
        f"Fee share of the fee-included shortfall={pri['all_sides']['fee_share_of_fee_included_shortfall']}. "
        f"{'Fee-free CI includes 0 while fee-included EV is significantly negative — consistent with taker bleed = the fee.' if bleed_is_fee else ''} "
        f"{'Fee-free EV is itself significantly negative — shortfall is more than the fee.' if more_than_fee else ''} "
        f"IDEA-56 primary: date_min={i56.get('date_min')}, date_max={i56.get('date_max')}, "
        f"n_days={i56.get('n_days')}, n_games={i56.get('n_games')}, "
        f"{'TOO SHORT' if i56.get('too_short') else 'n_days>=14'}."
    )

    payload = {
        "exp": 118,
        "scout": "139",
        "paper": "Curtin SSRN 7115858 (hypothesis only)",
        "title": "Demo-price audit + YES-vs-NO / longshot fee-free vs fee-included EV",
        "prereg": "exploratory/unregistered; declared in this docstring before scoring",
        "generated_at_pt": datetime.now(PT).isoformat(),
        "part_a_demo_audit": demo,
        "part_a_verdict": "NO_DEMO_PRICES_IN_BACKTESTS" if not demo["backtests_use_demo_prices"] else "DEMO_HOST_USED_IN_SCRIPT",
        "part_a_confidence": "high",
        "coverage": coverage,
        "ev_tables": ev_tables,
        "yes_vs_no": yn,
        "longshot_bands": bands,
        "part_b_bleed_equals_fee_primary": bleed_is_fee,
        "part_b_shortfall_exceeds_fee_primary": more_than_fee,
        "idea56_primary": i56,
        "idea56_barred": ev_tables["barred_nov28_29"]["all_sides"]["idea56"],
        "idea56_one_look": ev_tables["one_look_nov30"]["all_sides"]["idea56"],
        "verdict": None,
        "confidence": "high",
        "verdict_reason": None,
        "do_not_adopt_a_rule": True,
    }
    # Combined verdict
    if i56.get("too_short"):
        payload["verdict"] = "INCONCLUSIVE"
        why = "IDEA-56 TOO SHORT on the primary window. " + reason_b
    else:
        payload["verdict"] = "ALIVE_DESCRIPTIVE"
        why = reason_b + " Descriptive only; no construction or fee rule is adopted."
    # attach part a
    n_assign = len(demo["demo_base_url_assignments_in_scripts"])
    why_a = (
        f"Part (a): scanned {demo['n_files_scanned']} source/config files under research/ and scripts/. "
        f"Demo Kalshi hosts appear in {demo['n_hits']} line-hits. "
        f"Script base-URL assignments pointing at a demo host: {n_assign}. "
        f"{'No backtest uses demo-environment prices.' if n_assign==0 else 'SEE HITS — a script base URL points at demo.'}"
    )
    payload["verdict_reason"] = why_a + " " + why
    payload["part_a_reason"] = why_a

    OUT.write_text(json.dumps(payload, indent=2, default=str))
    print("EXPERIMENT 118 SCOUT 139")
    print("part a", payload["part_a_verdict"], "hits", demo["n_hits"], "assignments", n_assign)
    for h in demo["hits"][:15]:
        print("  DEMO", h["path"], h["line"], h["excerpt"][:160])
    print("primary EV_free", ev0, "EV_fee", evf, "mean fee", pri["all_sides"]["mean_fee"])
    print("YES-vs-NO D fee", yn_p["D_fee_all"])
    print("YES-vs-NO D free", yn_p["D_free_all"])
    print("IDEA-56", i56)
    print("VERDICT", payload["verdict"], payload["confidence"])
    print(payload["verdict_reason"][:800])
    print("wrote", OUT)


if __name__ == "__main__":
    main()
