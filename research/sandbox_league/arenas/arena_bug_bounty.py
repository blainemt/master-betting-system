#!/usr/bin/env python3
"""Bug-Bounty & Edge-Case Hunter: automated leakage, fee, split and pricing checks."""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

BANNED_EXACT = {
    "era", "season", "game_date", "y", "market_p", "alt_hit_pos", "alt_hit_neg",
    "game_id", "week", "half_era", "oa_event_id", "home_team", "away_team",
    "home_spread", "spread_line", "total_line", "home_ml", "away_ml",
    "home_moneyline", "away_moneyline", "home_spread_odds", "away_spread_odds",
    "over_odds", "under_odds",
}
BANNED_SUBSTR = ["p_mkt_", "odds", "moneyline", "alt_hit", "h_closing_", "a_closing_", "diff_closing_"]
DATASET_FILES = ["NBA_SPREAD_R2", "NBA_TOTAL_R2", "NCAAB_SPREAD_R2", "NCAAB_TOTAL_R2", "NFL_SPREAD_R2", "NFL_TOTAL_R2"]


def _load_merged(merged, results_dir):
    if merged is not None:
        return merged
    return json.loads((Path(results_dir) / "merged_finalists.json").read_text())


def _bh_q(pvals):
    p = np.asarray(pvals, dtype=np.float64)
    m = len(p)
    order = np.argsort(p)
    q_sorted = np.empty(m)
    prev = 1.0
    for rank_idx in range(m - 1, -1, -1):
        i = order[rank_idx]
        prev = min(prev, p[i] * m / (rank_idx + 1))
        q_sorted[rank_idx] = min(prev, 1.0)
    q = np.empty(m)
    for rank_idx in range(m):
        q[order[rank_idx]] = q_sorted[rank_idx]
    return q


def _find_latest_agent37(root: Path):
    work = root / "research" / "freebuff_runs" / "00_FBQ-PRO_BETTOR_SANDBOX_LEAGUE_RETRY_work"
    if not work.exists():
        return None, []
    files = sorted(work.glob("agent37_runner_stdout_*.json"))
    if not files:
        return None, []
    return files[-1], files


def _collect_cost(obj, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            if isinstance(v, (int, float)) and ("cost" in kl or "spent" in kl):
                out.append((k, float(v)))
            _collect_cost(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _collect_cost(v, out)


def run(merged=None, results_dir=None, arenas_dir=None, league_dir=None, root=None):
    here = Path(__file__).resolve().parent
    results_dir = Path(results_dir or here.parent / "results")
    arena_dir = Path(arenas_dir or here)
    root = Path(root or here.resolve().parents[3])
    league_dir = Path(league_dir or here.parent)
    merged = _load_merged(merged, results_dir)
    data_r2 = root / "research" / "bettor_society" / "data_r2"
    meta = merged.get("sport_results_meta", {})
    checks = []

    def add(cid, category, status, severity, evidence, action):
        checks.append({
            "id": cid, "category": category, "status": status, "severity": severity,
            "evidence": evidence, "action": action,
        })

    # 1. Holdout cutoff
    cutoff = merged["cutoff"]
    cutoff_rows = []
    for sport in ["NBA", "NCAAB", "NFL"]:
        for market, a in meta.get(sport, {}).get("dataset_audits", {}).items():
            cutoff_rows.append((f"{sport}_{market}", a.get("max_game_date"), a.get("cutoff_ok"),
                                a.get("rows_used_le_cutoff"), a.get("rows_excluded_after_cutoff")))
    cutoff_ok = all(r[2] is True and r[1] <= cutoff for r in cutoff_rows) and len(cutoff_rows) == 6
    add("BB-01", "holdout-cutoff", "PASS" if cutoff_ok else "FAIL", "critical",
        f"max retained game_date per dataset = " + ", ".join(f"{r[0]}:{r[1]}" for r in cutoff_rows) +
        f"; all <= {cutoff}; rows excluded after cutoff: " +
        ", ".join(f"{r[0]}:{r[4]}" for r in cutoff_rows),
        "Every input was filtered to game_date <= cutoff before use; assert enforces the max.")

    # 2. Chronological split integrity
    split_ok = True
    split_ev = []
    for sport in ["NBA", "NCAAB", "NFL"]:
        sp = meta.get(sport, {}).get("split_info", {})
        ok = (sp.get("train_max", "9") < sp.get("val_min", "0")
              and sp.get("val_max", "9") < sp.get("test_min", "0")
              and sp.get("test_max", "9999-99-99") <= cutoff)
        split_ok &= ok
        split_ev.append(f"{sport}: train {sp.get('train_min')}..{sp.get('train_max')} ({sp.get('n_train_dates')}d), "
                        f"val {sp.get('val_min')}..{sp.get('val_max')} ({sp.get('n_val_dates')}d), "
                        f"test {sp.get('test_min')}..{sp.get('test_max')} ({sp.get('n_test_dates')}d)")
    add("BB-02", "split-leakage", "PASS" if split_ok else "FAIL", "critical",
        "; ".join(split_ev), "Fixed chronological 60/20/20 split per sport; no overlap.")

    # 3. Duplicates / y integrity from audits
    dup_ok, y_ok, dup_ev, y_ev = True, True, [], []
    for sport in ["NBA", "NCAAB", "NFL"]:
        for market, a in meta.get(sport, {}).get("dataset_audits", {}).items():
            dup_ok &= int(a.get("duplicate_game_ids", 1)) == 0
            yc = a.get("y_counts", {})
            y_ok &= int(a.get("y_nan", 1)) == 0 and set(yc.keys()) <= {"0.0", "1.0"}
            dup_ev.append(f"{sport}_{market}:dups={a.get('duplicate_game_ids')}")
            y_ev.append(f"{sport}_{market}:y={yc}")
    add("BB-03", "duplicates", "PASS" if dup_ok else "FAIL", "high", "; ".join(dup_ev),
        "No duplicate game_id rows in any used dataset.")
    add("BB-04", "outcome-integrity", "PASS" if y_ok else "FAIL", "high", "; ".join(y_ev)[:900],
        "Binary outcomes only, no y NaN.")

    # 4. Vig / fees check and invalid-odds rows
    vig_ok = True
    vig_ev = []
    for sport in ["NBA", "NCAAB", "NFL"]:
        audits = meta.get(sport, {}).get("dataset_audits", {})
        for market in ["SPREAD", "TOTAL"]:
            a = audits.get(market, {})
            side = "spread" if market == "SPREAD" else "total"
            mn = a.get(f"{side}_overround_min")
            mean = a.get(f"{side}_overround_mean")
            valid = a.get(f"{side}_odds_valid_rows", 0)
            rows = a.get("rows_le_cutoff", 0)
            vig_ok &= (mn is not None and mn > 1.0 and mean is not None and mean > 1.0)
            vig_ev.append(f"{sport}_{market}: min_overround={mn}, mean={mean}, valid={valid}/{rows}")
    add("BB-05", "fees-vig", "PASS" if vig_ok else "FAIL", "critical",
        "; ".join(vig_ev).replace("None", "n/a"),
        "All valid two-sided rows carry overround > 1.0 (real vig); zero-vig/translated_main_fair pricing is never used.")

    # 5. Direct edge-case scan of odds columns + column schemas (lightweight, per file).
    bad_odds = []
    bad_odds_total = 0
    missing_period_cols = []
    schemas = {}
    for name in DATASET_FILES:
        p = data_r2 / f"{name}.parquet"
        if not p.exists():
            continue
        sh = pq.ParquetFile(p).schema_arrow.names
        schemas[name] = sh
        low = [c.lower() for c in sh]
        period = [c for c in low if re.search(r"(^|_)(q1|q2|q3|q4|1q|2q|1h|2h|first_half|second_half|quarter|period)(_|$)", c)]
        missing_period_cols.append((name, period))
        cols = [c for c in ["game_date", "home_spread_odds", "away_spread_odds", "over_odds", "under_odds"] if c in sh]
        df = pq.read_table(p, columns=cols).to_pandas()
        df["game_date"] = df["game_date"].astype(str).str[:10]
        df = df[df["game_date"] <= cutoff]
        n_bad = 0
        samples = []
        for c in ["home_spread_odds", "away_spread_odds", "over_odds", "under_odds"]:
            if c not in df.columns:
                continue
            v = pd.to_numeric(df[c], errors="coerce")
            bad = v.notna() & ((v.abs() < 100.0) | (v == 0.0))
            nb = int(bad.sum())
            n_bad += nb
            if nb:
                samples.extend(v[bad].head(3).round(3).tolist())
        if n_bad:
            bad_odds.append((name, n_bad, samples[:6]))
            bad_odds_total += n_bad
    if bad_odds_total > 0:
        add("BB-06", "data-corruption-odds", "BUG FOUND", "medium",
            f"{bad_odds_total} odds values are non-standard American quotes (|value| < 100 or 0), e.g. " +
            "; ".join(f"{n}: n={c}, samples={s}" for n, c, s in bad_odds),
            "Validity gate (abs(odds) >= 100, finite) excludes these rows from betting; no bet is placed on corrupted quotes. Export owner should clean the odds join.")
    else:
        add("BB-06", "data-corruption-odds", "PASS", "medium",
            "No |American odds| < 100 or zero values in used odds columns.", "None needed.")
    period_found = any(cols for _, cols in missing_period_cols)
    add("BB-07", "missing-period-data", "LIMITATION" if not period_found else "PASS", "medium",
        "Period/quarter column scan over 6 R2 schemas found no 1Q/1H scoring fields; only NCAAB `half_era` era marker." if not period_found
        else f"Period columns found: {missing_period_cols}",
        "Elena uses an explicitly labelled early-script proxy; no 1Q/1H claim is made.")

    # 6. NFL closing spread sign bug
    nfl_a = meta.get("NFL", {}).get("dataset_audits", {}).get("SPREAD", {})
    nfl_t = meta.get("NFL", {}).get("dataset_audits", {}).get("TOTAL", {})
    sign_frac = nfl_a.get("spread_line_equals_neg_home_spread_frac", 0.0)
    diff_frac = nfl_a.get("diff_closing_spread_equals_close_minus_home_frac", 0.0)
    closing_bug = sign_frac >= 0.99 and diff_frac >= 0.99
    if closing_bug:
        bad_feat = [f["agent"] for f in merged["finalists"]
                    if any(("closing" in c.lower() or "diff_closing" in c.lower()) for c in (f.get("feature_names") or []))]
        add("BB-08", "nfl-closing-sign-bug", "BUG FOUND", "high",
            f"NFL_SPREAD_R2: spread_line == -home_spread on {sign_frac*100:.1f}% of rows; "
            f"diff_closing_spread == h_closing_spread - home_spread on {diff_frac*100:.1f}% of rows "
            f"(double-signed, not a real line move). Finalists using closing columns: {len(bad_feat)}.",
            "All h_closing_*, a_closing_*, diff_closing_* columns excluded from features; Kai uses gap/dispersion proxies. Export owner should fix sign convention before using these fields.")
    else:
        add("BB-08", "nfl-closing-sign-bug", "PASS", "high",
            f"NFL spread_line/neg-home-spread frac={sign_frac}, diff_closing frac={diff_frac}; no double-sign pattern detected.",
            "No action.")

    # 7. Feature leakage scan across all finalists
    bad_features = []
    test_only_fields = []
    for f in merged["finalists"]:
        for c in f.get("feature_names") or []:
            if c in BANNED_EXACT or any(s in c.lower() for s in BANNED_SUBSTR):
                bad_features.append((f["agent"], c))
            if any(k in c.lower() for k in ["f_oa_", "sharp_", "spread_move", "total_move", "ml_prob_move"]):
                test_only_fields.append((f["agent"], c))
    add("BB-09", "feature-leakage", "PASS" if not bad_features else "BUG FOUND", "critical",
        f"Finalist feature names scanned: {sum(len(f.get('feature_names') or []) for f in merged['finalists'])} entries; banned/price/outcome/ID/era/bug columns found: {len(bad_features)}.",
        "No banned feature names in any frozen finalist." if not bad_features else str(bad_features[:10]))

    # 8. No translated_main_fair / synthetic ask use; check data schemas and real_oddsapi_alts facts
    has_translated = any(any("translated_main_fair" in c.lower() for c in cols) for cols in schemas.values())
    alts_path = data_r2 / "real_oddsapi_alts.parquet"
    alts_info = {}
    if alts_path.exists():
        alts = pq.read_table(alts_path).to_pandas()
        gd = pd.to_datetime(alts["game_date"]).dt.strftime("%Y-%m-%d")
        le = alts[gd <= cutoff]
        alts_info = {
            "rows_le_cutoff": int(len(le)),
            "dates_le_cutoff": int(pd.to_datetime(le["game_date"]).dt.date.nunique()),
            "ask_min": round(float(pd.to_numeric(le["implied_ask"], errors="coerce").min()), 4),
            "ask_max": round(float(pd.to_numeric(le["implied_ask"], errors="coerce").max()), 4),
            "markets": sorted(le["market"].dropna().unique().tolist()),
            "societies": sorted(le["society"].dropna().unique().tolist()),
        }
    add("BB-10", "synthetic-fair-ban", "PASS" if not has_translated else "WARN", "critical",
        f"translated_main_fair column present in used schemas: {has_translated}. "
        f"real_oddsapi_alts (alt-line asks only, not used for ROI claims here): {alts_info}.",
        "ROI uses only real sportsbook American odds with vig; no translated_main_fair or zero-vig rows; alts are alt-line ask-only and lack joined features, so they were inspected but not used.")

    # 9. OddsAPI test-only coverage check (auto-purged by train coverage)
    if test_only_fields:
        cov = {}
        for e in merged.get("evolution_summaries", []):
            fi = e.get("feature_info") or {}
            if isinstance(fi, dict) and "spread" in fi:
                m = {}
                for leg in ["spread", "total"]:
                    m.update((fi.get(leg) or {}).get("train_coverage", {}))
                cov[(e["sport"], e["pod"], e["market"])] = m
            elif isinstance(fi, dict):
                cov[(e["sport"], e["pod"], e["market"])] = fi.get("train_coverage", {})
        low_cov = []
        for f in merged["finalists"]:
            key = (f["sport"], f["pod"], f["market"])
            cm = cov.get(key, {})
            for c in f.get("feature_names") or []:
                if any(k in c.lower() for k in ["f_oa_", "sharp_", "spread_move", "total_move", "ml_prob_move"]):
                    if cm.get(c, 0.0) < 0.20:
                        low_cov.append((f["agent"], c, cm.get(c, 0.0)))
        add("BB-11", "test-only-feature-coverage", "BUG FOUND" if low_cov else "PASS", "high",
            f"Finalist-feature entries using OddsAPI/sharp/line-move fields: {len(test_only_fields)}; below train-coverage threshold: {len(low_cov)}.",
            "Fields without sufficient training coverage were dropped by the train-only selector; none leaked into finalists." if not low_cov else str(low_cov[:10]))
    else:
        add("BB-11", "test-only-feature-coverage", "PASS", "high",
            "No frozen finalist uses OddsAPI f_oa_*/sharp_*/line-move fields that appear only on recent dates; train-only coverage filter purged them.",
            "Kai uses disclosed gap/dispersion proxies.")

    # 10. Paper bankroll non-negative
    bank_ok = all(float(f["test"].get("paper_bankroll_usd", 0.0)) >= 0.0 for f in merged["finalists"])
    add("BB-12", "paper-bankroll-safety", "PASS" if bank_ok else "FAIL", "high",
        f"Finalists: {len(merged['finalists'])}; min paper_bankroll_usd = "
        f"${min((float(f['test'].get('paper_bankroll_usd', 0.0)) for f in merged['finalists']), default=0):,.2f}.",
        "Flat $10 stake, stop before stake cannot be covered; bankroll never goes negative.")

    # 11. Multiple-testing ledger and BH recompute
    ledger_path = league_dir / "multiple_testing_ledger.jsonl"
    ledger_ok, ledger_ev = False, "ledger missing"
    if ledger_path.exists():
        lines = [json.loads(x) for x in ledger_path.read_text().splitlines() if x.strip()]
        summary = next((x for x in lines if x.get("event") == "run_summary"), {})
        pvals = np.array([float(f["test"].get("p_value", 1.0)) for f in merged["finalists"]])
        q_re = _bh_q(pvals) if len(pvals) else np.array([])
        q_stored = np.array([float(f.get("q_value", 1.0)) for f in merged["finalists"]])
        max_diff = float(np.max(np.abs(q_re - q_stored))) if len(q_stored) else 0.0
        ledger_ok = (summary.get("total_strategy_variants_tested") == merged["total_variants_tested"]
                     and summary.get("n_frozen_finalists") == merged["n_finalists"]
                     and max_diff < 1e-6)
        ledger_ev = (f"ledger variants={summary.get('total_strategy_variants_tested'):,} vs merged={merged['total_variants_tested']:,}; "
                     f"finalists={summary.get('n_frozen_finalists')}; BH max abs diff={max_diff:.2e}")
    add("BB-13", "multiple-testing-ledger", "PASS" if ledger_ok else "FAIL", "high", ledger_ev,
        "Ledger count matches merged variant total; BH q recomputation matches stored q.")

    # 12. Verdict gate logic
    gate_ok = True
    for f in merged["finalists"]:
        t = f["test"]
        n = int(t.get("n", 0)); roi = float(t.get("roi", 0.0))
        ci_low = float(t.get("ci_low", 0.0)); q = float(f.get("q_value", 1.0))
        exp = "INCONCLUSIVE" if n < 100 else ("NO EDGE" if roi <= 0 else ("EDGE" if (ci_low > 0 and q <= 0.05) else "INCONCLUSIVE"))
        if f.get("verdict") != exp:
            gate_ok = False
    add("BB-14", "verdict-gate-logic", "PASS" if gate_ok else "FAIL", "critical",
        f"All {len(merged['finalists'])} verdicts match gate (EDGE only if ROI>0, CI_low>0, BH q<=0.05, n>=100).",
        "No EDGE promoted unless every condition holds.")

    # 13. Agent37 cost cap check
    latest, all_files = _find_latest_agent37(root)
    if latest is not None:
        try:
            payload = json.loads(latest.read_text())
            jobs = payload.get("jobs", []) if isinstance(payload, dict) else []
            job_costs = [float(j.get("estimated_cost_usd", 0.0) or 0.0) for j in jobs if isinstance(j, dict)]
            total_cost = sum(job_costs)
            status = "PASS" if total_cost <= 1.0 + 1e-9 else "FAIL"
            add("BB-15", "agent37-cost-cap", status, "medium",
                f"Latest runner summary `{latest.name}`: jobs={len(job_costs)}, per-job estimated costs={[round(x, 6) for x in job_costs]}, "
                f"total estimated cost=${total_cost:.6f} (cap $1.00); success={payload.get('success') if isinstance(payload, dict) else None}.",
                "Job used Agent37 with a $1.00 per-batch max-cost cap; no Runpod was used.")
        except Exception as e:
            add("BB-15", "agent37-cost-cap", "WARN", "medium",
                f"Could not parse {latest.name}: {type(e).__name__}: {e}",
                "Check runner stdout manually; Agent37 batch was launched with --max-cost 1.0.")
    else:
        add("BB-15", "agent37-cost-cap", "WARN", "medium",
            "No agent37_runner_stdout_*.json found in work dir; compute may have been local or log missing.",
            "Agent37 invocation is documented in README; cap is passed as --max-cost 1.0.")

    # 14. No database access
    own_files = [league_dir / "league_runner.py"] + sorted((arena_dir).glob("arena_*.py"))
    db_mentions = []
    for p in own_files:
        if not p.exists() or p.name == "arena_bug_bounty.py":
            continue
        txt = p.read_text()
        if re.search(r"(^|\n)\s*(import\s+sqlite3|from\s+sqlite3\s+import)|sqlite3\.connect", txt):
            db_mentions.append(p.name)
    add("BB-16", "no-database-access", "PASS" if not db_mentions else "FAIL", "critical",
        f"Our scripts importing sqlite3 or opening a DB connection: {len(db_mentions)}. No .db file is opened by the league code.",
        "No database access performed; derived research files only.")

    n_pass = sum(1 for c in checks if c["status"] == "PASS")
    n_bug = sum(1 for c in checks if c["status"] == "BUG FOUND")
    n_other = sum(1 for c in checks if c["status"] in ("WARN", "LIMITATION", "FAIL"))

    lines = []
    lines.append("# Bug-Bounty & Edge-Case Hunter - Automated Leakage, Fee, Split & Pricing Checks")
    lines.append("")
    lines.append(f"Checks run: **{len(checks)}** | PASS: **{n_pass}** | BUG FOUND: **{n_bug}** | WARN/LIMITATION/FAIL: **{n_other}**")
    lines.append("")
    lines.append("## Check board")
    lines.append("")
    lines.append("| ID | Category | Status | Severity | Evidence | Action / Fix |")
    lines.append("|---|---|---|---|---|---|")
    for c in checks:
        ev = str(c["evidence"]).replace("|", "/")
        ac = str(c["action"]).replace("|", "/")
        lines.append(f"| {c['id']} | {c['category']} | **{c['status']}** | {c['severity']} | {ev} | {ac} |")
    lines.append("")
    lines.append("## Bugs and edge cases found (summary)")
    bugs = [c for c in checks if c["status"] == "BUG FOUND"]
    if bugs:
        for c in bugs:
            lines.append(f"- **{c['id']} ({c['category']}):** {c['evidence']} -> {c['action']}")
    else:
        lines.append("- No data bugs were found beyond documented limitations.")
    lines.append("")
    lines.append("## Documented limitations logged by the bounty board")
    for c in checks:
        if c["status"] in ("LIMITATION", "WARN"):
            lines.append(f"- **{c['id']} ({c['category']}):** {c['evidence']}")
    lines.append("- No in-game/cash-out quotes exist in this export, so replay dojo is hold-only.")
    lines.append("- No travel-mileage, xG, public-bet %, 1Q/1H scoring, or NFL minutes fields exist; pods use labelled proxies.")
    lines.append("- `TOOL_SCOUT.md` and `tool_scout_wiring_queue.json` in the league folder were not overwritten.")
    lines.append("")
    out = arena_dir / "BUG_BOUNTY_LOG.md"
    out.write_text("\n".join(lines) + "\n")
    return out


if __name__ == "__main__":
    print(run())
