#!/usr/bin/env python3
"""GH-024 bounded diagnostic using the available derived NCAAB PBP panel.

This intentionally does not claim that realized same-game PBP descriptors are
pregame features. The available PBP covers only Nov 1-28, 2026 and there is no
permitted F3 quote-time/results panel, so the output is a coverage-audited
diagnostic rather than a deployable walk-forward model study.
"""
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
PBP_PATH = ROOT / 'research/ideas/data_dig/clean/ncaab_espn_pbp_2026-11-01_2026-11-28.parquet'
LEGS_PATH = OUT / 'ncaab_legs.parquet'
EXCLUDE = {'2026-11-28', '2026-11-29'}
SEED = 24024


def ci_date(values, dates, b=2000):
    values = np.asarray(values, float)
    dates = pd.Series(dates).astype(str).to_numpy()
    uniq = np.unique(dates)
    if len(values) == 0 or len(uniq) < 2:
        return [None, None]
    sums = pd.Series(values).groupby(dates, sort=False).sum().reindex(uniq).to_numpy()
    counts = pd.Series(values).groupby(dates, sort=False).count().reindex(uniq).to_numpy()
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(uniq), size=(b, len(uniq)))
    boot = sums[idx].sum(1) / counts[idx].sum(1)
    return [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))]


def build_pbp_features(pbp):
    # Convert UTC event timestamps to ET before deriving slate dates.
    pbp['slate_date'] = (pd.to_datetime(pbp['date_utc'], utc=True)
                         .dt.tz_convert(ZoneInfo('America/New_York')).dt.strftime('%Y-%m-%d'))
    pbp = pbp[pbp.slate_date.isin(sorted(set(pbp.slate_date) - EXCLUDE))].copy()
    pbp['clock_secs'] = pd.to_numeric(pbp.clock_secs, errors='coerce')
    pbp['period'] = pd.to_numeric(pbp.period, errors='coerce')
    pbp['is_foul'] = pbp.is_foul.fillna(False).astype(bool)
    pbp['scoring_play'] = pbp.scoring_play.fillna(False).astype(bool)
    rows = []
    for gid, g in pbp.groupby('game_id', sort=False):
        first = g[g.period == 1]
        last5 = g[(g.period.isin([1, 2])) & (g.clock_secs <= 300)]
        early = g[(g.period == 1) & (g.clock_secs >= 600)]
        # These are realized-game diagnostics, not pregame covariates.
        half_event_rate = len(first) / 1200.0 * 60.0
        early_fouls = int(early.is_foul.sum())
        h1_lead = (first.home_score.fillna(0) - first.away_score.fillna(0)).abs()
        max_h1_lead = float(h1_lead.max()) if len(h1_lead) else np.nan
        late_event_rate = len(last5) / 300.0 * 60.0
        final_lead = (g.home_score.fillna(0) - g.away_score.fillna(0)).abs()
        final_abs_lead = float(final_lead.iloc[-1]) if len(final_lead) else np.nan
        rows.append(dict(game_id=str(gid), slate_date=str(g.slate_date.iloc[0]),
                         pbp_rows=int(len(g)), first_half_event_rate=float(half_event_rate),
                         early_fouls=early_fouls, max_h1_lead=max_h1_lead,
                         late_clock_event_rate=float(late_event_rate),
                         final_abs_lead=final_abs_lead,
                         garbage_proxy=bool(final_abs_lead >= 20)))
    return pd.DataFrame(rows)


def metric_row(d, name):
    d = d.dropna(subset=['p', 'a', 'y']).copy()
    if not len(d):
        return dict(name=name, n=0, dates=0)
    p = d.p.to_numpy(float); a = d.a.to_numpy(float); y = d.y.to_numpy(float)
    return dict(name=name, n=int(len(d)), games=int(d.game_id.nunique()),
                dates=int(d.date_str.nunique()), mean_p=float(p.mean()), hit=float(y.mean()),
                gap=float((y-p).mean()), gap_ci=ci_date(y-p, d.date_str),
                brier_p=float(np.mean((y-p)**2)), brier_ask=float(np.mean((y-a)**2)),
                brier_p_minus_ask=float(np.mean((y-p)**2)-np.mean((y-a)**2)),
                fee_return_cents=float(np.mean((y-a-0.07*a*(1-a))*100.0)),
                asks_available=int(d.a.notna().sum()))


def main():
    pbp = pd.read_parquet(PBP_PATH)
    feats = build_pbp_features(pbp)
    legs = pd.read_parquet(LEGS_PATH)
    legs['slate_date'] = pd.to_datetime(legs.date, errors='coerce').dt.strftime('%Y-%m-%d')
    legs = legs[(legs.split == 'NOV') & (~legs.slate_date.isin(EXCLUDE))].copy()
    legs['game_id'] = legs.game_id.astype(str)
    joined = legs.merge(feats, on=['game_id', 'slate_date'], how='inner', validate='many_to_one')
    high = joined[joined.p >= 0.90].copy()
    rows = [metric_row(high, 'all_nov_p_ge_0.90')]
    for col in ['first_half_event_rate', 'early_fouls', 'max_h1_lead', 'late_clock_event_rate']:
        joined[col + '_q'] = pd.qcut(joined[col], 3, labels=['low', 'mid', 'high'], duplicates='drop')
        for level, d in joined[joined.p >= 0.90].groupby(col + '_q', observed=True):
            rows.append(metric_row(d, f'p_ge_0.90|{col}|{level}'))
    meta = dict(
        study='GH-024', verdict='INCONCLUSIVE', seed=SEED,
        sources=[str(PBP_PATH.relative_to(ROOT)), str(LEGS_PATH.relative_to(ROOT))],
        pbp_rows=int(len(pbp)), pbp_games=int(feats.game_id.nunique()),
        pbp_et_dates=sorted(feats.slate_date.unique().tolist()),
        pbp_date_count=int(feats.slate_date.nunique()),
        legs_nov_rows=int(len(legs)), joined_rows=int(len(joined)),
        joined_games=int(joined.game_id.nunique()), joined_dates=int(joined.slate_date.nunique()),
        high_p_rows=int(len(high)), high_p_games=int(high.game_id.nunique()),
        f3_quote_time_log_found=False, f3_results_jsonl_found=False,
        f3_required_dates=15, f3_required_legs=23000,
        f3_coverage_satisfied=False,
        synthetic_ask_rows_excluded=True,
        feature_status='postgame diagnostic only; not eligible as pretip predictor',
        metrics=rows,
    )
    json_path = OUT / 'gh024_gh_ncaab_pbp_situational_calibration_90.json'
    report_path = OUT / 'gh024_gh_ncaab_pbp_situational_calibration_90.md'
    json_path.write_text(json.dumps(meta, indent=2))
    headline = rows[0]
    report = f'''# GH-024: NCAAB PBP situational calibration at 90%+\n\n## Verdict\n\n**INCONCLUSIVE**. The permitted derived inputs do not satisfy the mandatory F3 coverage gate, and the available PBP descriptors are realized same-game outcomes rather than pre-tip features. No edge, deployable fix, ROI claim, or `EDGE=True` claim is made.\n\n## Coverage\n\n- PBP source: `{PBP_PATH.relative_to(ROOT)}`; {meta['pbp_rows']:,} play rows, {meta['pbp_games']:,} games, {meta['pbp_date_count']} ET dates.\n- ET conversion used `America/New_York` from UTC event timestamps; no raw UTC `[:10]` join was used. Nov 28-29 were excluded.\n- Joined to `{LEGS_PATH.relative_to(ROOT)}`: {meta['joined_rows']:,} NOV legs across {meta['joined_games']:,} games and {meta['joined_dates']} dates.\n- Required F3 `quote_time_log` plus `results.jsonl` coverage was not present: required 15+ dates and 23k+ legs, observed 0 qualifying F3 panel.\n- Translated-main-fair/synthetic ask rows were not used; the ask comparison uses the real-ask columns already present in the derived legs file.\n\n## Diagnostic result\n\nFor the available NOV sample with raw model `p >= 0.90`, n={headline.get('n', 0):,}, the raw probability hit rate was {headline.get('hit', float('nan')):.4f} against mean p {headline.get('mean_p', float('nan')):.4f}; gap was {headline.get('gap', float('nan')):.4f} with date-clustered 95% CI [{headline['gap_ci'][0]:.4f}, {headline['gap_ci'][1]:.4f}]. Model Brier was {headline.get('brier_p', float('nan')):.6f}; real ask Brier was {headline.get('brier_ask', float('nan')):.6f}. Fee-adjusted ask return was {headline.get('fee_return_cents', float('nan')):.3f} cents per $1 payout.\n\nThe regime rows in the JSON are descriptive splits by first-half event rate, early fouls, maximum first-half lead, and late-clock event rate. They cannot establish predictive value because each descriptor is computed from the same game's PBP after play began. Using them to score that game's pre-tip leg would be leakage.\n\n## Reproducibility and limits\n\nThe analysis is implemented in `gh024_gh_ncaab_pbp_situational_calibration_90.py` and uses only derived parquet files. It does not open SQLite, call APIs, touch live processes, or use maker/synthetic-ask evidence. A valid follow-up requires historical pre-tip team/player PBP aggregates from prior games plus the complete F3 quote-time/results panel, then season/date walk-forward fits with isotonic and Venn-Abers calibration and date/game clustered bootstrap.\n'''


if __name__ == '__main__':
    main()
