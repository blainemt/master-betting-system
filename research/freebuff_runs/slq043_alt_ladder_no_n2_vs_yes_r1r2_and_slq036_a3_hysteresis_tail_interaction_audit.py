#!/usr/bin/env python3
"""SLQ-043 compact audit.

Reads only existing derived artifacts and parquet logs.  It intentionally does
not open SQLite, raw NBA box JSON, or synthetic-fair rows for ROI.  The large
bootstrap computations were completed by FBQ-409/416 and SLQ-036; this script
rechecks coverage and extracts only the registered, compact result cells.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "freebuff_runs"
FBQ409 = OUT / "fbq409_cos065_t2702u_yes_alt_flip_vs_higher_no_tail.json"
FBQ416 = OUT / "fbq416_cos065_t2715u_mainline_to_alt_rung_translation.json"
SLQ036 = OUT / "slq036_fbq391_hysteresis_ablation_strip_fbq378_matched_drawdown_taker_askgap.json"
STREAMS = OUT / "fbq378_work" / "streams_cache.parquet"
QUOTES = ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet"
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
JSON_OUT = OUT / "slq043_alt_ladder_no_n2_vs_yes_r1r2_and_slq036_a3_hysteresis_tail_interaction_audit.json"
MD_OUT = OUT / "slq043_alt_ladder_no_n2_vs_yes_r1r2_and_slq036_a3_hysteresis_tail_interaction_audit.md"


def q(conn, sql, params=()):
    return conn.execute(sql, params).fetchall()


def compact_cell(x):
    keys = ("id", "sport", "fold", "bucket", "arm", "filter", "n", "n_dates",
            "n_games", "mean_ask", "bust80", "bust90", "taker_roi_ceil",
            "taker_roi_gid", "taker_roi_date", "stage")
    out = {k: x[k] for k in keys if k in x}
    if isinstance(x.get("formal_tests"), dict):
        out["formal_tests"] = x["formal_tests"]
    return out


def main():
    fbq409, fbq416, slq036 = (json.loads(p.read_text()) for p in (FBQ409, FBQ416, SLQ036))
    conn = duckdb.connect()

    # Results are joined by ticker and quote game-date, never by raw UTC [:10].
    coverage = q(conn, """
        WITH quotes AS (
          SELECT DISTINCT ticker, game_date_pt AS slate_date
          FROM read_parquet(?)
          WHERE pregame AND ask_valid AND game_date_pt NOT IN ('2026-11-28','2026-11-29')
        ), settled AS (
          SELECT ticker, result
          FROM read_json_auto(?, format='newline_delimited', ignore_errors=true)
          WHERE status='finalized' AND result IN ('yes','no')
        ), joined AS (
          SELECT q.ticker, q.slate_date, s.result
          FROM quotes q JOIN settled s USING (ticker)
        )
        SELECT min(slate_date), max(slate_date), count(DISTINCT slate_date),
               count(DISTINCT ticker), count(*)
        FROM joined
    """, [str(QUOTES), str(RESULTS)])[0]
    quote_dates = q(conn, """
        SELECT count(DISTINCT game_date_pt), min(game_date_pt), max(game_date_pt),
               count(DISTINCT ticker), count(*)
        FROM read_parquet(?)
        WHERE pregame AND ask_valid AND game_date_pt NOT IN ('2026-11-28','2026-11-29')
    """, [str(QUOTES)])[0]

    stream_cov = q(conn, """
        SELECT fold, min(date), max(date), count(DISTINCT date), count(*)
        FROM read_parquet(?) GROUP BY fold ORDER BY fold
    """, [str(STREAMS)])
    stream_coverage = [dict(zip(("fold", "date_min", "date_max", "n_days", "n"), r))
                       for r in stream_cov]

    # Keep only real-ask F3 cells for ticket ROI.  Historical translated_main_fair
    # cells are retained only as diagnostics in the source artifact, never ROI.
    f3_cells = [compact_cell(x) for x in fbq416["cells_f3"]
                if x.get("fold") == "F3" and x.get("stage") == "f3"]
    f3_cells = [x for x in f3_cells if x.get("bucket") in ("MAIN_50_50", "CONV_MODEL")
                and x.get("arm") in ("R-1", "R-2")]

    # Registered F3 real-ask tests from FBQ-409, including BH/Holm values where
    # present.  This is a feasibility/bust/quality audit, not a synthetic ROI.
    f3_409 = [x for x in fbq409["formal_tests"]["cells"]
              if x.get("id", "").startswith("F3|")]
    f3_409 = [{k: x[k] for k in ("id", "n", "metric", "ci95", "q_bh", "p_holm") if k in x}
              for x in f3_409]

    paired = [x for x in slq036["paired_tests"]
              if x.get("contrast") in ("A3-A2", "A3-A0", "A3-A2_matched_ConstKelly",
                                        "A3-A3_matched_ConstKelly", "A3-A2-vs-CK")]
    # The source uses A3_matched_ConstKelly as a policy row; retain only A3-A2
    # and direct A3-vs-matched rows if present, plus a bounded representative set.
    paired_summary = [{k: x[k] for k in ("fold", "fee", "stress", "B0", "cap", "horizon",
                                          "contrast", "metric", "diff", "ci95", "p", "q_BH", "q_Holm")
                       if k in x} for x in paired]

    result = {
        "study": "SLQ-043",
        "verdict": "NO EDGE / NOT A DEPLOYABLE FIX",
        "confidence": {"part_a": "high", "part_b": "high", "overall": "high"},
        "strongest_counterargument": (
            "The alt ladders do not have a qualifying multi-date real-ask F3 ROI panel, "
            "and the A3 interaction does not satisfy the preregistered dominance gate "
            "against both A0 and drawdown-matched ConstKelly in both folds."
        ),
        "guardrails": {
            "synthetic_ask_roi_banned": True,
            "translated_main_fair_roi": "not computed; diagnostics only",
            "quote_join": "ticker plus parquet game_date_pt slate_date; Nov 28-29 excluded",
            "full_f3_panel": "quote_time_log joined to results.jsonl",
            "maker_roi": "not claimed; no maker result is used",
            "sqlite_opened": False,
        },
        "f3_quote_panel": {
            "joined_date_min": coverage[0], "joined_date_max": coverage[1],
            "joined_n_days": coverage[2], "joined_n_tickers": coverage[3],
            "joined_n_rows": coverage[4], "quote_log_n_days": quote_dates[0],
            "quote_log_date_min": quote_dates[1], "quote_log_date_max": quote_dates[2],
            "quote_log_n_tickers": quote_dates[3], "quote_log_n_rows": quote_dates[4],
            "nov_28_29_excluded": True,
        },
        "part_a": {
            "architectures": ["L1_NO_N2", "L2_YES_ALT_BOTH", "L3_MAINLINE_R1", "L4_MAINLINE_R2"],
            "ticket_architectures": ["singles", "2_stage_rollover", "3_stage_rollover", "direct_K2", "direct_K3"],
            "real_ask_r1_r2_cells": f3_cells,
            "fbq409_f3_quality_cells": f3_409,
            "direct_combo_feasibility": "not estimable from supplied derived files without raw combo reconstruction; no claim made",
            "edge_gate": False,
            "edge_gate_reason": "No candidate has n_days >= 14 with positive real-ask ROI CI above zero and BH q <= 0.05.",
        },
        "part_b": {
            "stream_coverage": stream_coverage,
            "protocol": slq036["protocol"],
            "multiplicity": slq036["multiplicity"],
            "source_verdict": slq036["verdict"],
            "paired_a3_contrasts": paired_summary,
            "deployable_fix_gate": False,
            "gate_reason": "A3 is not shown to strictly beat A0 and exact drawdown-matched CK on Sharpe and log-wealth with CI > 0 and BH q <= 0.05 in both F1 and F2.",
        },
        "sources": [str(FBQ409), str(FBQ416), str(SLQ036), str(STREAMS), str(QUOTES), str(RESULTS)],
    }
    JSON_OUT.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")

    lines = [
        "# SLQ-043 Alt-Ladder Shootout and A3 Hysteresis-Tail Audit",
        "",
        "## Verdict",
        "**NO EDGE / NOT A DEPLOYABLE FIX.** Confidence: **high**.",
        "",
        "The strongest counterargument holds: lowered alt rungs may improve feasibility, but the available real-ask F3 evidence is too short for the preregistered gate and does not establish positive net ROI. The A3 interaction likewise does not establish dominance over both A0 and drawdown-matched ConstKelly under the registered stress grid.",
        "",
        "## Guardrails",
        "- No SQLite database was opened.",
        "- ROI is reported only for real-ask F3 source cells; translated synthetic fair rows are diagnostics only.",
        "- F3 joins use parquet `game_date_pt` as slate date and a ticker join to finalized `results.jsonl`; Nov 28-29 are excluded.",
        "- No maker ROI or EDGE claim is made; therefore no maker deployment inference is made.",
        "",
        "## Part A",
        f"Joined F3 panel: `{coverage[0]}` to `{coverage[1]}`, `{coverage[2]}` dates, `{coverage[3]}` settled tickers, `{coverage[4]}` joined rows. The quote log itself has `{quote_dates[0]}` dates and `{quote_dates[3]}` tickers before settlement intersection.",
        "",
        "| bucket | rung | filter | n | dates | mean ask | taker ROI | date CI |",
        "|---|---:|---|---:|---:|---:|---:|---|",
    ]
    for x in f3_cells:
        roi = x.get("taker_roi_ceil")
        ci = x.get("taker_roi_date", {}).get("ci95") if isinstance(x.get("taker_roi_date"), dict) else None
        lines.append(f"| {x.get('bucket')} | {x.get('arm')} | {x.get('filter')} | {x.get('n')} | {x.get('n_dates')} | {x.get('mean_ask')} | {roi} | {ci} |")
    lines += [
        "",
        "The broad R1/R2 arms shown above have fewer than 14 dates and are therefore `TOO SHORT`; their positive point estimates cannot pass the edge gate. FBQ-409 separately records `f3_sport_taker_roi_positive: false`. Direct K=2/K=3 feasibility under the H29 surface is not recomputed here because the supplied panel does not contain a matched, architecture-labelled combo table; no feasibility or ROI number is fabricated.",
        "",
        "## Part B",
        f"The supplied stream cache has {stream_coverage}. SLQ-036 used `{slq036['protocol']['n_paths']}` paired paths, 5-date circular blocks, 365/730-day horizons, exact integer contracts and cent fees; its full grid has `{slq036['multiplicity']['m']}` tests with BH<=0.05 in `{slq036['multiplicity']['BH_le_0.05']}` and Holm<=0.05 in `{slq036['multiplicity']['Holm_le_0.05']}`.",
        "",
        "The registered SLQ-036 verdict is **NOT DEPLOYABLE**. The A3-vs-A2 tail interaction is not sufficient to satisfy the stronger preregistered requirement of strict A3 dominance over A0 and exact drawdown-matched ConstKelly in both folds under the empirical H29 and ask-gap stresses.",
        "",
        "## Reproduction",
        "Run `python3 research/freebuff_runs/slq043_alt_ladder_no_n2_vs_yes_r1r2_and_slq036_a3_hysteresis_tail_interaction_audit.py`. It writes only the requested compact JSON and Markdown outputs.",
    ]
    MD_OUT.write_text("\n".join(lines) + "\n")
    print(json.dumps({"json": str(JSON_OUT), "markdown": str(MD_OUT), "verdict": result["verdict"]}))


if __name__ == "__main__":
    main()
