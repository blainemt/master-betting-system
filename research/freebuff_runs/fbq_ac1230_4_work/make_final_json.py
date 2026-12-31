#!/usr/bin/env python3
"""Assemble final report JSON from Agent37 study output (lightweight local formatting)."""
import json
from pathlib import Path

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/fbq_ac1230_4_work'
SRC = WORK / 'agent37_out_v5/000/output/study_results.json'
OUT = ROOT / 'research/freebuff_runs/fbq_ac1230_4_settlement_rule_asymmetry.json'

d = json.loads(SRC.read_text())

rule_diff_table = [
    {
        "cell_id": "R1", "series": "KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT",
        "event": "Player inactive / DNP / active but never takes the court",
        "kalshi_rule": "If a player is inactive, or active but never takes the court, the market settles to a fair price (scalar). Once a player enters the game the market settles based on the player's recorded stat.",
        "kalshi_source": "rules_secondary cached in research/live_snipe/nov10_retry/markets_raw.json (KXNBAPTS/KXNBAREB/KXNBAAST/KXNBA3PT, 2026-11) and leg_grades_market_cache",
        "book_rule": "Void / refund stake on DNP (no action).",
        "direction": "Kalshi RESOLVES at scalar fair price where book VOIDS; NO does NOT automatically win. For a high-YES-ask prop (80-95c NO), DNP hurts NO (NO settles ~1-p0).",
        "panel_n": 0, "oos_n": 0, "verdict": "EMPTY POPULATION"
    },
    {
        "cell_id": "R2", "series": "KXNBA*PROT (protected props)",
        "event": "Enters 1H, does not enter 2H/OT, misses threshold",
        "kalshi_rule": "Settles scalar at pre-tip fair p0; YES gains p0, NO loses p0; NO can never benefit.",
        "kalshi_source": "research/freebuff_runs/fbq742_podcast_alpha_4_early_injury_exits_protected_vs_standard_settlement.md (verified rule + FBQ-742 NO EDGE)",
        "book_rule": "Grades recorded stats; no scalar protection for YES.",
        "direction": "YES-only benefit; NO strictly dominated.",
        "panel_n": 0, "oos_n": 0, "verdict": "EMPTY POPULATION (no *PROT series in Dec-2026 settled panel)"
    },
    {
        "cell_id": "R3", "series": "KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT",
        "event": "Player plays then exits early (in-game injury / benching)",
        "kalshi_rule": "Settles on recorded stats once player enters game.",
        "kalshi_source": "rules_secondary (same as R1)",
        "book_rule": "Grades recorded stats.",
        "direction": "NO RULE DIFF. Hypothesis claim 'leaves injured -> NO wins' is false.",
        "panel_n": 390, "oos_n": 355, "verdict": "NO DIFF (descriptive box early-exit proxy)"
    },
    {
        "cell_id": "R4", "series": "KXNBASPREAD/TOTAL/GAME, KXNCAAMBSPREAD/TOTAL/GAME, KXNFLSPREAD/TOTAL/GAME",
        "event": "Full-game overtime",
        "kalshi_rule": "Statistics recorded during regulation time and overtime periods count toward the Underlying unless time period specifies otherwise.",
        "kalshi_source": "BASKETBALLSPREADS contract terms quoted in research/nba_specialist/2026-12-22_cos050_cos051_nba_inputs.md:106; rules_secondary KXNBA1HSPREAD '2nd half markets are inclusive of overtime'",
        "book_rule": "Full-game spread/total/ML include OT.",
        "direction": "NO RULE DIFF for full-game series traded.",
        "panel_n": 2623, "oos_n": 1900, "verdict": "NO DIFF"
    },
    {
        "cell_id": "R5", "series": "KXNHLSPREAD, KXNHLTOTAL, KXNHLGAME",
        "event": "Full-game OT + shootout",
        "kalshi_rule": "Full duration comprises regulation, any overtime period, and any shootout; shootout winner credited +1 goal, consistent with NHL official final score.",
        "kalshi_source": "NHLSPREADS.pdf quoted in research/nhl/cos050_cos051_nhl_inputs_2026-12-22.md:85-88",
        "book_rule": "Full-game spread/total/ML include OT + shootout.",
        "direction": "NO RULE DIFF for full-game series traded.",
        "panel_n": 1408, "oos_n": 1069, "verdict": "NO DIFF"
    },
    {
        "cell_id": "R6", "series": "All traded series",
        "event": "Postponed / cancelled; not started within 48h of scheduled start",
        "kalshi_rule": "If postponed but begins within 48h, remains open and resolves on official final result; if cancelled or not started within 48h, resolves to a fair price (scalar), NOT NO.",
        "kalshi_source": "rules_secondary (KXNBA props, KXNHL1P, KXNCAAF1H)",
        "book_rule": "Void / refund stake.",
        "direction": "Kalshi resolves scalar rather than void; symmetric around ~50c, no automatic NO benefit.",
        "panel_n": 0, "oos_n": 0, "verdict": "EMPTY POPULATION (all settled legs have final results)"
    },
    {
        "cell_id": "R7", "series": "KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT",
        "event": "Official stat correction after game end but before Expiration",
        "kalshi_rule": "Statistics are final as of Expiration; corrections after game end but before Expiration settle on corrected figures.",
        "kalshi_source": "rules_secondary (1230-1947 markets per series, late-2026 cache)",
        "book_rule": "Grades official final stats at book grading cutoff (timing may differ).",
        "direction": "Possible small timing asymmetry; no correction timestamps on disk.",
        "panel_n": 0, "oos_n": 0, "verdict": "UNOBSERVABLE"
    },
    {
        "cell_id": "R8", "series": "KXNBA1HSPREAD/1HTOTAL, KXNCAAMB1HSPREAD/1HTOTAL",
        "event": "2nd-half market in an OT game",
        "kalshi_rule": "2nd half markets are inclusive of overtime.",
        "kalshi_source": "rules_secondary (KXNBA1HSPREAD/1HTOTAL, KXNCAAMB1HSPREAD/1HTOTAL)",
        "book_rule": "2nd-half lines generally exclude OT.",
        "direction": "YES on 2H over / team-spread benefits in OT.",
        "panel_n": 0, "oos_n": 0, "verdict": "NOT IN DEC-2026 PANEL (no 1H/2H series in settled legs)"
    },
    {
        "cell_id": "R9", "series": "KXNBA1QSPREAD/1QTOTAL, KXNHL1PSPREAD/1PTOTAL",
        "event": "4th-quarter / 3rd-period market in an OT game",
        "kalshi_rule": "4th quarter / 3rd period markets do not include overtime.",
        "kalshi_source": "rules_secondary (KXNBA1QSPREAD/1QTOTAL, KXNHL1PSPREAD/1PTOTAL)",
        "book_rule": "Quarter/period lines exclude OT.",
        "direction": "NO RULE DIFF.",
        "panel_n": 0, "oos_n": 0, "verdict": "NOT IN DEC-2026 PANEL"
    }
]

primary = [c for c in d['cells_oos'] if c['family'] == 'primary_pretip']
sig_pos = [c for c in primary if c.get('sig_pos_both')]
min_date_cells = sum(1 for c in primary if c.get('dates', 0) < 14)
min_game_cells = sum(1 for c in primary if c.get('games', 0) < 15)

final = {
    "study_id": "FBQ-AC1230-4",
    "title": "Settlement-rule asymmetry locks (CoS-058 Hidden Lock Detector)",
    "verdict": "NO EDGE",
    "secondary_verdict": "INCONCLUSIVE for Q/D/GTD prop YES 35-70c directional sub-cell (10 game clusters, 7 ET dates in held-out)",
    "deployable_fix": False,
    "bet_placer_change": None,
    "forward_shadow_plan": None,
    "rule_premise_check": "REFUTED: cached Kalshi rules_secondary settle DNP / inactive / never-takes-court props to a fair price (scalar), not NO; once a player enters the game Kalshi settles on recorded stats; *PROT 1H-only exit protection settles scalar p0 (hurts NO). The hypothesized 'book voids, Kalshi resolves NO -> NO underpriced' mechanism does not exist.",
    "rule_diff_table": rule_diff_table,
    "audit": d['audit'],
    "event_population": d['event_population'],
    "scalar_audit": d['scalar_audit'],
    "primary_family_size": d['primary_family_size'],
    "contrast_family_size": d['contrast_family_size'],
    "sig_positive_primary_cells": len(sig_pos),
    "primary_cells_below_14_dates": min_date_cells,
    "primary_cells_below_15_games": min_game_cells,
    "cells_oos": d['cells_oos'],
    "cells_warmup": d['cells_warmup'],
    "contrasts_oos": d['contrasts_oos'],
    "cost_model": {
        "taker_fee": "ceil(0.07*p*(1-p)*100)/100",
        "rfq_haircut": 0.01,
        "net_edge": "hit - ask - fee - 0.01",
        "roi": "sum(hit - ask - fee - 0.01) / sum(ask + fee + 0.01)",
        "real_asks_only": True,
        "translated_main_fair_used": 0,
        "maker_roi_claims": 0,
        "bootstrap_draws": 2000
    }
}
OUT.write_text(json.dumps(final, indent=2))
print('wrote', OUT, OUT.stat().st_size, 'bytes', 'cells', len(d['cells_oos']), 'primary', d['primary_family_size'])
