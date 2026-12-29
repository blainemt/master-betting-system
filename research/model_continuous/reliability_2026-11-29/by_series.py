#!/usr/bin/env python3
"""Unique T0 held-out reliability by Kalshi series prefix. Pregame only."""
import json, math
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, timezone

base = Path("/workspace/master-betting/research/model_continuous")
T0 = datetime(2026, 11, 29, 8, 25, 44, tzinfo=timezone.utc)

def P(s):
    return datetime.fromisoformat(str(s).replace("Z", "+00:00")) if s else None

def y_of(r):
    if r.get("result") in (0, 1, 0.0, 1.0):
        return int(r["result"])
    mr = str(r.get("market_result", "")).lower()
    side = str(r.get("side", "")).lower()
    if mr in ("yes", "no") and side in ("yes", "no"):
        return 1 if mr == side else 0
    return None

def buck(p):
    if p < 0.50:
        return "lt50"
    if p < 0.60:
        return "50-60"
    if p < 0.70:
        return "60-70"
    if p < 0.80:
        return "70-80"
    if p < 0.90:
        return "80-90"
    if p < 0.95:
        return "90-95"
    return "95+"

def wil(k, n, z=1.96):
    ph = k / n
    den = 1 + z * z / n
    c = ph + z * z / (2 * n)
    m = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n))
    return (c - m) / den, (c + m) / den

seen = {}
rows = []
for i in range(48, 104):
    d = base / f"round_{i}"
    if not d.is_dir():
        continue
    for p in sorted(d.glob("results*.json")):
        coh = json.loads(p.read_text()).get("cohort")
        if not isinstance(coh, list):
            continue
        for r in coh:
            key = (r.get("ticker"), r.get("side"))
            start = P(r.get("start_utc") or r.get("scheduled_start"))
            pobs = P(r.get("model_p_observed_at"))
            aobs = P(r.get("ask_observed_at"))
            sett = P(r.get("settlement_ts") or r.get("settlement_utc"))
            y = y_of(r)
            if not (start and start > T0 and pobs and T0 <= pobs < start and aobs and T0 <= aobs < start and sett and sett > T0 and y is not None and r.get("model_p") is not None):
                continue
            if key in seen:
                continue
            seen[key] = 1
            tk = r["ticker"]
            rows.append({
                "series": tk.split("-")[0],
                "p": float(r["model_p"]),
                "ask": float(r["ask"]),
                "y": y,
                "g": r.get("event_id") or r.get("game"),
                "basis": r.get("model_p_observation_basis"),
                "sport": "NBA" if tk.startswith("KXNBA") else "NFL" if tk.startswith("KXNFL") else "NHL" if tk.startswith("KXNHL") else "OTH",
            })

def table(rs, label):
    lines = [label + " n=" + str(len(rs)) + " games=" + str(len({r["g"] for r in rs}))]
    if not rs:
        return lines
    for b in ["lt50", "50-60", "60-70", "70-80", "80-90", "90-95", "95+"]:
        grp = [r for r in rs if buck(r["p"]) == b]
        if not grp:
            continue
        n = len(grp)
        k = sum(r["y"] for r in grp)
        lo, hi = wil(k, n)
        mp = sum(r["p"] for r in grp) / n
        ma = sum(r["ask"] for r in grp) / n
        a = None
        if abs(mp - 0.5) > 1e-9:
            a = (k / n - 0.5) / (mp - 0.5)
        lines.append(
            f"  {b} n={n} games={len({r['g'] for r in grp})} mean_p={mp:.4f} hit={k}/{n}={k/n:.4f} wilson=[{lo:.4f},{hi:.4f}] ask={ma:.4f}"
            + (f" a={a:.3f}" if a is not None else "")
        )
    return lines

out = []
out.append("unique=" + str(len(rows)))
out.append("series=" + str(dict(Counter(r["series"] for r in rows))))
out.append("basis=" + str(dict(Counter(r["basis"] for r in rows))))
out.append("live=" + str(sum(1 for r in rows if "live" in str(r["basis"]).lower())))
out.extend(table(rows, "ALL"))
for sp in ["NBA", "NFL", "NHL"]:
    out.extend(table([r for r in rows if r["sport"] == sp], sp))
for s in sorted({r["series"] for r in rows}):
    out.extend(table([r for r in rows if r["series"] == s], s))

# NFL 80-90 by series
out.append("NFL 80-90 by series")
for s in sorted({r["series"] for r in rows if r["sport"] == "NFL"}):
    grp = [r for r in rows if r["series"] == s and buck(r["p"]) == "80-90"]
    if grp:
        n = len(grp)
        k = sum(r["y"] for r in grp)
        out.append(f"  {s} n={n} hits={k} mean_p={sum(r['p'] for r in grp)/n:.4f} ask={sum(r['ask'] for r in grp)/n:.4f}")

text = "\n".join(out) + "\n"
assert " ind" not in text
Path(__file__).with_name("by_series.txt").write_text(text)
print(text)
