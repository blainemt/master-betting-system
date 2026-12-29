#!/usr/bin/env python3
"""CLA-297: drift monitor replay at 7-, 14- and 21-day windows (CLA-271 tested 7 days only).

Usage: python3 -I drift_windows.py <CLA-185 panel.jsonl> [out.json]
For each sport and build date the state uses legs dated strictly before that date (3-hour quotes,
cal_p >= 0.90). Reports how often the monitor is ready, how often each alert fires, and the
realised gap on the build date itself, split by alert on / off.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cla297_gap_context_v2 as v2      # noqa: E402

g = v2.g


def gap(rows, key):
    return None if not rows else sum(r["y"] - r[key] for r in rows) / len(rows)


def run(panel_path):
    rows = g.panel_rows(list(g.read_jsonl(panel_path)), "c3", min_cal_p=g.SCREEN)
    out = {}
    for sp in ("nba", "ncaab", "nhl"):
        rs = [r for r in rows if r["sport"] == sp]
        dates = sorted({r["d"] for r in rs})
        for w in (7, 14, 21):
            ready, on_m, on_u, on_dates = 0, [], [], []
            off = []
            for d in dates:
                st = g.drift_state([r for r in rs if r["d"] < d], d, sp, window_days=w)
                if not st.get("enough_data"):
                    continue
                ready += 1
                cur = [r for r in rs if r["d"] == d]
                if "MODEL_OVERCONFIDENT_90" in st["alerts"]:
                    on_m.extend(cur)
                    on_dates.append(d)
                else:
                    off.extend(cur)
                if "P_USED_OVERCONFIDENT_90" in st["alerts"]:
                    on_u.append(d)
            out["%s|%dd" % (sp, w)] = {
                "legs": len(rs), "build_dates": len(dates), "ready": ready,
                "model_alert_dates": len(on_dates), "model_alert_on": on_dates,
                "next_gap_model_on": gap(on_m, "cal_p"), "n_on": len(on_m),
                "next_gap_model_off": gap(off, "cal_p"), "n_off": len(off),
                "capped_alert_dates": on_u}
    return out


if __name__ == "__main__":
    res = run(sys.argv[1])
    if len(sys.argv) > 2:
        with open(sys.argv[2], "w") as fh:
            json.dump(res, fh, indent=1, sort_keys=True)
    print(json.dumps(res, sort_keys=True))
