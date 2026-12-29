#!/usr/bin/env python3
"""MR-73 Part 1 dataset: per settled shadow-logger ticker, pre-tip early (~T-90m) and late (~T-15m) quotes.
Read-only on shadow_quotes.db (?mode=ro). Output: p1_dataset.csv in this folder."""
import csv, json, os, sqlite3, resource
ROOT = "/workspace/master-betting"
OUT = os.path.dirname(os.path.abspath(__file__))
SQ = os.path.join(ROOT, "research/line_movement/shadow_logger/shadow_quotes.db")
RES = os.path.join(ROOT, "research/forward_tracker/results.jsonl")

settled = {}
n_scalar = 0
for line in open(RES):
    try:
        r = json.loads(line)
    except Exception:
        continue
    t = r.get("ticker")
    if not t:
        continue
    res = r.get("kalshi_result") or r.get("result")
    if res == "scalar" or r.get("status") == "void_scalar":
        n_scalar += 1
        continue
    if res in ("yes", "no"):
        settled[t] = 1 if res == "yes" else 0

con = sqlite3.connect(f"file:{SQ}?mode=ro", uri=True)
meta = con.execute("SELECT tid, ticker, sport, series, kind, event_ticker, tip_ts, night FROM meta_ticker WHERE tip_ts IS NOT NULL").fetchall()
matched = [m for m in meta if m[1] in settled]

cols = ["tid", "ticker", "sport", "series", "kind", "event_ticker", "night", "y_yes",
        "early_lead_s", "early_yb", "early_ya", "late_lead_s", "late_yb", "late_ya", "late_ybs", "late_yas",
        "exp312_lead_s", "exp312_yb", "exp312_ya", "exp312_ybs", "exp312_yas", "exp312_early_spread", "exp312_late_spread",
        "n_quotes"]
n_written = 0
with open(os.path.join(OUT, "p1_dataset.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(cols)
    for tid, ticker, sport, series, kind, ev, tip, night in matched:
        qs = con.execute("SELECT ts, yes_bid, yes_ask, yes_bid_size, yes_ask_size FROM kalshi_quotes "
                         "WHERE tid=? AND ts < ? AND yes_bid > 0 AND yes_ask > 0 AND yes_ask > yes_bid ORDER BY ts ASC",
                         (tid, tip - 60)).fetchall()
        if not qs:
            continue
        # early: valid quote closest to T-90m with lead >= 90m and <= 6h
        early = None
        for q in qs:
            lead = tip - q[0]
            if 5400 <= lead <= 21600:
                if early is None or lead < tip - early[0]:
                    early = q
        # late: valid quote closest to T-15m with lead in [60s, 30m]
        late = None
        for q in qs:
            lead = tip - q[0]
            if 60 <= lead <= 1800:
                if late is None or abs(lead - 900) < abs((tip - late[0]) - 900):
                    late = q
        # Exp312 replication snapshot: entry closest to T-60m within [15m, 180m]
        e312 = None
        bd = 1e18
        for q in qs:
            lead = tip - q[0]
            if 900 <= lead <= 10800 and abs(q[0] - (tip - 3600)) < bd:
                bd = abs(q[0] - (tip - 3600))
                e312 = q
        # Exp312 H3 early/late spreads
        h3e = None
        for q in qs:
            if tip - q[0] >= 5400:
                h3e = q
                break
        h3l = None
        for q in reversed(qs):
            if 60 <= tip - q[0] <= 900:
                h3l = q
                break
        row = [tid, ticker, sport, series, kind, ev, night, settled[ticker]]
        row += [tip - early[0], early[1], early[2]] if early else ["", "", ""]
        row += [tip - late[0], late[1], late[2], late[3] or 0.0, late[4] or 0.0] if late else [""] * 5
        row += [tip - e312[0], e312[1], e312[2], e312[3] or 0.0, e312[4] or 0.0] if e312 else [""] * 5
        row += [round(h3e[2] - h3e[1], 4) if h3e else "", round(h3l[2] - h3l[1], 4) if h3l else "", len(qs)]
        w.writerow(row)
        n_written += 1
con.close()
print("settled", len(settled), "scalar", n_scalar, "matched", len(matched), "written", n_written)
print("peak RSS MB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
