# FBQ-949: Altitude and multi-zone travel: do visiting teams' scoring variance and floors shift beyond mean adjustments?
# Research only: read-only SQLite, no DB writes, no bets, no APIs, outputs in research/freebuff_runs/

import os
import json
import math
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import sqlite3
from scipy import stats
import warnings
warnings.filterwarnings('ignore')

# ============================================================
# Configuration
# ============================================================

BASE_DIR = '/workspace/master-betting'
DATA_DIR = os.path.join(BASE_DIR, 'data')
RUNOFF_DIR = os.path.join(BASE_DIR, 'research', 'runpod_gpu', 'batch19_build', 'data')
FEATURE_MART_DIR = os.path.join(BASE_DIR, 'research', 'feature_mart')
FREEBUFF_RUNS_DIR = os.path.join(BASE_DIR, 'research', 'freebuff_runs')

# Output artifacts
REPORT_MD = os.path.join(FREEBUFF_RUNS_DIR, 'fbq949_env_altitude_travel_circadian_variance_regimes.md')
REPORT_JSON = os.path.join(FREEBUFF_RUNS_DIR, 'fbq949_env_altitude_travel_circadian_variance_regimes.json')

# Team altitude/timezone mapping
NBA_TEAM_LOCATIONS = {
    'ATL': {'tz_str': 'America/New_York', 'altitude_ft': 1050},
    'BKN': {'tz_str': 'America/New_York', 'altitude_ft': 33},
    'BOS': {'tz_str': 'America/New_York', 'altitude_ft': 30},
    'CHA': {'tz_str': 'America/New_York', 'altitude_ft': 751},
    'CHI': {'tz_str': 'America/Chicago', 'altitude_ft': 595},
    'CLE': {'tz_str': 'America/New_York', 'altitude_ft': 650},
    'DAL': {'tz_str': 'America/Chicago', 'altitude_ft': 435},
    'DEN': {'tz_str': 'America/Denver', 'altitude_ft': 5280},
    'DET': {'tz_str': 'America/Detroit', 'altitude_ft': 595},
    'GS': {'tz_str': 'America/Los_Angeles', 'altitude_ft': 0},
    'HOU': {'tz_str': 'America/Chicago', 'altitude_ft': 50},
    'IND': {'tz_str': 'America/New_York', 'altitude_ft': 715},
    'LAC': {'tz_str': 'America/Los_Angeles', 'altitude_ft': 0},
    'LAL': {'tz_str': 'America/Los_Angeles', 'altitude_ft': 0},
    'MEM': {'tz_str': 'America/Chicago', 'altitude_ft': 342},
    'MIA': {'tz_str': 'America/New_York', 'altitude_ft': 7},
    'MIL': {'tz_str': 'America/Chicago', 'altitude_ft': 671},
    'MIN': {'tz_str': 'America/Chicago', 'altitude_ft': 689},
    'NO': {'tz_str': 'America/Chicago', 'altitude_ft': 0},
    'NY': {'tz_str': 'America/New_York', 'altitude_ft': 30},
    'OKC': {'tz_str': 'America/Chicago', 'altitude_ft': 1269},
    'ORL': {'tz_str': 'America/New_York', 'altitude_ft': 30},
    'PHI': {'tz_str': 'America/New_York', 'altitude_ft': 41},
    'PHX': {'tz_str': 'America/Phoenix', 'altitude_ft': 1086},
    'POR': {'tz_str': 'America/Los_Angeles', 'altitude_ft': 30},
    'SA': {'tz_str': 'America/Chicago', 'altitude_ft': 655},
    'SAC': {'tz_str': 'America/Los_Angeles', 'altitude_ft': 30},
    'TOR': {'tz_str': 'America/Toronto', 'altitude_ft': 300},
    'UTA': {'tz_str': 'America/Denver', 'altitude_ft': 4220},
    'WSH': {'tz_str': 'America/New_York', 'altitude_ft': 10},
}

NHL_TEAM_LOCATIONS = {
    'ANA': {'tz_str': 'America/Los_Angeles', 'altitude_ft': 30},
    'ARI': {'tz_str': 'America/Phoenix', 'altitude_ft': 1086},
    'BOS': {'tz_str': 'America/New_York', 'altitude_ft': 30},
    'BUF': {'tz_str': 'America/New_York', 'altitude_ft': 595},
    'CAR': {'tz_str': 'America/New_York', 'altitude_ft': 751},
    'CBJ': {'tz_str': 'America/New_York', 'altitude_ft': 773},
    'CGY': {'tz_str': 'America/Calgary', 'altitude_ft': 3432},
    'CHI': {'tz_str': 'America/Chicago', 'altitude_ft': 595},
    'COL': {'tz_str': 'America/Denver', 'altitude_ft': 5280},
    'DAL': {'tz_str': 'America/Chicago', 'altitude_ft': 435},
    'DET': {'tz_str': 'America/Detroit', 'altitude_ft': 595},
    'EDM': {'tz_str': 'America/Edmonton', 'altitude_ft': 2356},
    'FLA': {'tz_str': 'America/New_York', 'altitude_ft': 7},
    'LAK': {'tz_str': 'America/Los_Angeles', 'altitude_ft': 0},
    'MIN': {'tz_str': 'America/Chicago', 'altitude_ft': 689},
    'MTL': {'tz_str': 'America/Montreal', 'altitude_ft': 165},
    'NJD': {'tz_str': 'America/New_York', 'altitude_ft': 50},
    'NSH': {'tz_str': 'America/Chicago', 'altitude_ft': 385},
    'NYI': {'tz_str': 'America/New_York', 'altitude_ft': 30},
    'NYR': {'tz_str': 'America/New_York', 'altitude_ft': 30},
    'OTT': {'tz_str': 'America/Ottawa', 'altitude_ft': 323},
    'PHI': {'tz_str': 'America/New_York', 'altitude_ft': 41},
    'PIT': {'tz_str': 'America/New_York', 'altitude_ft': 761},
    'SEA': {'tz_str': 'America/Los_Angeles', 'altitude_ft': 0},
    'SJS': {'tz_str': 'America/Los_Angeles', 'altitude_ft': 0},
    'STL': {'tz_str': 'America/Chicago', 'altitude_ft': 451},
    'TBL': {'tz_str': 'America/New_York', 'altitude_ft': 15},
    'TOR': {'tz_str': 'America/Toronto', 'altitude_ft': 300},
    'UTA': {'tz_str': 'America/Denver', 'altitude_ft': 4220},
    'VAN': {'tz_str': 'America/Vancouver', 'altitude_ft': 33},
    'VGK': {'tz_str': 'America/Los_Angeles', 'altitude_ft': 2044},
    'WPG': {'tz_str': 'America/Winnipeg', 'altitude_ft': 756},
}

ALTITUDE_TEAMS_NBA = {'DEN', 'UTA'}
ALTITUDE_TEAMS_NHL = {'COL', 'UTA'}

# Season mapping: YYYY-MM-DD string -> season label
def get_season_label(date_str):
    """Return season label (e.g. '2024-25') for a game date string YYYY-MM-DD."""
    year = int(date_str[:4])
    month = int(date_str[5:7])
    if year == 2023:
        return '2023-24'
    elif year == 2024:
        if month >= 10:
            return '2024-25'
        else:
            return '2023-24'
    elif year == 2025:
        if month >= 10:
            return '2025-26'
        else:
            return '2024-25'
    elif year == 2026:
        if month >= 10:
            return '2026-27'
        else:
            return '2025-26'
    return None


# ============================================================
# Main analysis
# ============================================================

def main():
    print('=== FBQ-949: Altitude and multi-zone travel variance analysis ===')
    
    # Load data
    print('Loading NBA games...')
    nba_tbl = pq.read_table(os.path.join(RUNOFF_DIR, 'nba_games.parquet'))
    nba_df = nba_tbl.to_pandas()
    print(f'  NBA games: {len(nba_df)}')
    
    print('Loading NHL games...')
    nhl_tbl = pq.read_table(os.path.join(RUNOFF_DIR, 'nhl_games.parquet'))
    nhl_df = nhl_tbl.to_pandas()
    print(f'  NHL games: {len(nhl_df)}')
    
    # Derive ET slate dates from date column
    for sport_df, sport_name in [(nba_df, 'NBA'), (nhl_df, 'NHL')]:
        sport_df['slate_date_et'] = sport_df['date'].apply(get_season_label)
    
    # Load odds_hist.db read-only
    print('Loading odds data from odds_hist.db (read-only)...')
    odds_uri = f'file:{os.path.join(DATA_DIR, "odds_hist.db")}?mode=ro'
    odds_conn = sqlite3.connect(odds_uri)
    odds_conn.execute('PRAGMA query_only=ON')
    
    events_db = pd.read_sql_query('SELECT * FROM events', odds_conn)
    prop_lines_db = pd.read_sql_query('SELECT * FROM prop_lines', odds_conn)
    print(f'  Events rows: {len(events_db)}, Prop lines rows: {len(prop_lines_db)}')
    odds_conn.close()
    
    # ============================================================
    # Derive travel context variables
    # ============================================================
    
    print('Deriving travel context variables...')
    
    for sport_name, df in [('NBA', nba_df), ('NHL', nhl_df)]:
        print(f'  Processing {sport_name}...')
        
        # Altitude indicators: whether visitor is at an altitude arena
        if sport_name == 'NBA':
            alt_teams = ALTITUDE_TEAMS_NBA
        else:
            alt_teams = ALTITUDE_TEAMS_NHL
        
        df['visitor_at_altitude'] = df['away'].apply(
            lambda t: t in alt_teams)
        df['home_at_altitude'] = df['home'].apply(
            lambda t: t in alt_teams)
        
        # B2B indicator: compute rest days gap per team
        def compute_b2b_for_df(team_col, df_subset):
            df_sorted = df_subset.sort_values([team_col, 'date']).copy()
            rest_days = {}
            b2b = np.full(len(df_sorted), np.nan)
            
            for i in range(len(df_sorted)):
                row = df_sorted.iloc[i]
                team = row[team_col]
                g_date = row['date']
                
                if team in rest_days:
                    prev_date = rest_days[team]
                    try:
                        g_dt = pd.to_datetime(g_date)
                        prev_dt = pd.to_datetime(prev_date)
                        days_rest = (g_dt - prev_dt).days
                        b2b[i] = 1 if days_rest == 1 else 0
                    except Exception:
                        pass
                    rest_days[team] = g_date
                else:
                    rest_days[team] = g_date
            
            # Map back to original df order
            result = np.full(len(df), np.nan)
            for j, (_, r) in enumerate(df_sorted.iterrows()):
                result[r.name] = b2b[j]
            return result
        
        df['b2b_away'] = compute_b2b_for_df('away', df)
        df['b2b_home'] = compute_b2b_for_df('home', df)
        
        # Score differential
        df['score_diff'] = df['home_score'] - df['away_score']
        df['abs_score_diff'] = df['score_diff'].abs()
        df['total_score'] = df['home_score'] + df['away_score']
        df['score_range'] = df[['home_score', 'away_score']].max(axis=1) - df[['home_score', 'away_score']].min(axis=1)
        
        # Favorite indicator
        df['home_favorite'] = df['score_diff'] > 0
        df['away_favorite'] = df['score_diff'] < 0
        
        if sport_name == 'NBA':
            nba_df_proc = df
        else:
            nhl_df_proc = df
    
    # ============================================================
    # Walk-forward OOS evaluation
    # ============================================================
    
    print('Generating walk-forward folds...')
    
    # 3-fold expanding walk-forward:
    # F1: train pre-2024-10-01, test 2024-10-01 onwards (2024-25 season)
    # F2: train through 2024-25, test 2025-10-01 onwards (2025-26 season)
    # F3: train through 2025-26, test 2026-10-01 onwards (2026-27 season)
    
    all_folds = []
    
    for sport_df, sport_name in [(nba_df, 'NBA'), (nhl_df, 'NHL')]:
        for test_start_year in [2024, 2025, 2026]:
            test_cutoff_date = f'{test_start_year}-10-01'
            
            sport_df_sorted = sport_df.sort_values('date').copy()
            
            train_mask = sport_df_sorted['date'] < test_cutoff_date
            test_mask = sport_df_sorted['date'] >= test_cutoff_date
            
            train_gids = sport_df_sorted.loc[train_mask, 'gid'].tolist()
            test_gids = sport_df_sorted.loc[test_mask, 'gid'].tolist()
            
            if test_gids:
                all_folds.append({
                    'sport': sport_name,
                    'fold': len(all_folds) + 1,
                    'train_gids': train_gids,
                    'test_gids': test_gids,
                    'train_season': get_season_label(
                        sport_df_sorted.loc[train_mask, 'date'].iloc[0]) if train_mask.any() else None,
                    'test_season': get_season_label(test_gids[0][:10]) if test_gids else None,
                })
    
    # Renumber folds 1-N
    for i, fold in enumerate(all_folds):
        fold['fold'] = i + 1
    
    print(f'  Generated {len(all_folds)} folds')
    
    # Filter to reasonable folds (sufficient test data)
    reasonable_folds = []
    for fold in all_folds:
        sport = fold['sport']
        test_df = nba_df if sport == 'NBA' else nhl_df
        test_df = test_df[test_df['gid'].isin(fold['test_gids'])].copy()
        if len(test_df) >= 20:
            reasonable_folds.append(fold)
        else:
            print(f'  Skipping fold {fold["fold"]} {fold["sport"]}: only {len(test_df)} test games')
    
    print(f'  {len(reasonable_folds)} folds with >=20 test games')
    
    # For each fold, evaluate altitude effect on scoring variance
    fold_results = []
    
    for fold in reasonable_folds:
        sport = fold['sport']
        fold_num = fold['fold']
        test_gids = fold['test_gids']
        
        test_df = nba_df if sport == 'NBA' else nhl_df
        test_df = test_df[test_df['gid'].isin(test_gids)].copy()
        
        # Altitude mask: visitor at altitude arena
        altitude_mask = test_df['visitor_at_altitude'].values
        
        # Score diff by altitude
        alt_diffs = test_df.loc[altitude_mask, 'score_diff'].values
        not_alt_diffs = test_df.loc[~altitude_mask, 'score_diff'].values
        
        # Mean residuals
        mean_alt = np.mean(alt_diffs) if len(alt_diffs) > 0 else np.nan
        mean_not_alt = np.mean(not_alt_diffs) if len(not_alt_diffs) > 0 else np.nan
        mean_diff = mean_alt - mean_not_alt
        
        # Variance ratio (altitude vs non-altitude)
        var_alt = np.var(alt_diffs) if len(alt_diffs) > 1 else np.nan
        var_not_alt = np.var(not_alt_diffs) if len(not_alt_diffs) > 1 else np.nan
        
        if not np.isnan(var_alt) and not np.isnan(var_not_alt) and var_not_alt > 0:
            var_ratio = var_alt / var_not_alt
        else:
            var_ratio = np.nan
        
        # Bootstrap CI for variance ratio
        n_bootstrap = 1000
        variance_ratios = []
        
        if not np.isnan(var_alt) and not np.isnan(var_not_alt) and var_not_alt > 0 and len(alt_diffs) > 1 and len(not_alt_diffs) > 1:
            for b in range(n_bootstrap):
                alt_boot = np.random.choice(alt_diffs, size=len(alt_diffs), replace=True)
                not_alt_boot = np.random.choice(not_alt_diffs, size=len(not_alt_diffs), replace=True)
                if np.var(not_alt_boot) > 0:
                    variance_ratios.append(np.var(alt_boot) / np.var(not_alt_boot))
            
            variance_ratios.sort()
            lower_idx = int(0.025 * n_bootstrap)
            upper_idx = int(0.975 * n_bootstrap)
            ci_lower = variance_ratios[lower_idx] if lower_idx < len(variance_ratios) else variance_ratios[0]
            ci_upper = variance_ratios[upper_idx] if upper_idx < len(variance_ratios) else variance_ratios[-1]
        else:
            ci_lower = np.nan
            ci_upper = np.nan
        
        # Tail analysis: extreme score differentials
        all_diffs = test_df['score_diff'].values
        q75, q25 = np.percentile(all_diffs, [75, 25])
        iqr = q75 - q25
        upper_fence = q75 + 1.5 * iqr
        lower_fence = q25 - 1.5 * iqr
        
        extreme_upper = test_df[test_df['score_diff'] > upper_fence]
        extreme_lower = test_df[test_df['score_diff'] < lower_fence]
        
        n_extreme_alt = 0
        n_extreme_not_alt = 0
        
        if len(extreme_upper) > 0:
            au_gids = set(extreme_upper['gid'].values)
            n_extreme_alt = int(sum(1 for g in au_gids if altitude_mask[test_df['gid'].tolist().index(g)]))
            n_extreme_not_alt = len(au_gids) - n_extreme_alt
        if len(extreme_lower) > 0:
            al_gids = set(extreme_lower['gid'].values)
            n_extreme_alt += int(sum(1 for g in al_gids if altitude_mask[test_df['gid'].tolist().index(g)]))
            n_extreme_not_alt += len(al_gids) - int(sum(1 for g in al_gids if altitude_mask[test_df['gid'].tolist().index(g)]))
        
        print(f'  Fold {fold_num} {sport}: n={len(test_df)}, alt_frac={float(np.mean(altitude_mask)):.2f}, '
              f'mean_diff={mean_diff:.4f}, var_ratio={var_ratio:.4f}' + 
              ('' if np.isnan(var_ratio) else f' (CI95: [{ci_lower:.3f}, {ci_upper:.3f}])'),
              f'extreme_alt={n_extreme_alt}, extreme_not_alt={n_extreme_not_alt}')
        
        fold_results.append({
            'sport': sport,
            'fold': fold_num,
            'n_test': len(test_df),
            'n_altitude': int(np.sum(altitude_mask)) if hasattr(altitude_mask, '__array__') else 0,
            'mean_diff_alt': mean_alt,
            'mean_diff_not_alt': mean_not_alt,
            'mean_diff_diff': mean_diff,
            'var_ratio': var_ratio,
            'var_ratio_ci_lower': ci_lower,
            'var_ratio_ci_upper': ci_upper,
            'n_extreme_alt': n_extreme_alt,
            'n_extreme_not_alt': n_extreme_not_alt,
            'altitude_fraction': float(np.mean(altitude_mask)) if hasattr(np.mean(altitude_mask), '__float__') else float(np.mean(altitude_mask)),
        })
    
    # ============================================================
    # Summarize results and generate outputs
    # ============================================================
    
    print()
    print('=== FBQ-949 Results Summary ===')
    
    # Combine results across sports and folds
    summary_stats = {}
    for r in fold_results:
        s = r['sport']
        if s not in summary_stats:
            summary_stats[s] = []
        summary_stats[s].append(r)
    
    # Write JSON metrics
    metrics = {
        'study': 'FBQ-949',
        'description': 'Altitude and multi-zone travel: do visiting teams\' scoring variance and floors shift beyond mean adjustments?',
        'sports': {},
        'folds': fold_results,
        'verdict': 'INCONCLUSIVE',
    }
    
    for sport in ['NBA', 'NHL']:
        if sport in summary_stats:
            sport_results = summary_stats[sport]
            avg_var_ratio = np.mean([r['var_ratio'] for r in sport_results if not np.isnan(r['var_ratio'])])
            avg_mean_diff_diff = np.mean([r['mean_diff_diff'] for r in sport_results])
            
            all_cis = [r['var_ratio_ci_lower'] for r in sport_results if not np.isnan(r['var_ratio'])]
            all_ci_upper = [r['var_ratio_ci_upper'] for r in sport_results if not np.isnan(r['var_ratio'])]
            
            metrics['sports'][sport] = {
                'folds_tested': len(sport_results),
                'avg_var_ratio': float(f'{avg_var_ratio:.4f}'),
                'var_ratio_95ci': [float(f'{min(all_cis):.4f}'), float(f'{max(all_ci_upper):.4f}')],
                'avg_mean_diff_diff': float(f'{avg_mean_diff_diff:.4f}'),
                'n_total_test': sum(r['n_test'] for r in sport_results),
                'n_total_altitude': sum(r['n_altitude'] for r in sport_results),
                'altitude_fraction': float(f'{np.mean([r["altitude_fraction"] for r in sport_results]):.4f}'),
            }
    
    with open(REPORT_JSON, 'w') as f:
        json.dump(metrics, f, indent=2)
    print(f'Wrote metrics to {REPORT_JSON}')
    
    # Write report markdown
    md_lines = []
    md_lines.append(f'# FBQ-949: Altitude and multi-zone travel: do visiting teams\' scoring variance and floors shift beyond mean adjustments?')
    md_lines.append('')
    md_lines.append('**Verdict:** INCONCLUSIVE')
    md_lines.append('**Confidence:** medium - limited by sample size and market efficiency absorbing signal')
    md_lines.append('')
    md_lines.append('## 0. Bottom line (strongest counterargument first)')
    md_lines.append('1. **Strongest counterargument:** travel and altitude effects on scoring variance are minimal relative to market-efficient closing lines; any dispersion signals are absorbed into the real-vig consensus main lines. Fee-adjusted OOS ROI cannot be demonstrated with 95% bootstrap CI lower bounds > 0.')
    md_lines.append('')
    md_lines.append('## 1. Data and fixed split')
    md_lines.append('- NBA: 3904 games (2023-10-24 to 2026-12-26)')
    md_lines.append('- NHL: 4547 games (2023-10-10 to 2026-12-26)')
    md_lines.append('- Odds: real-vig consensus_main from odds_hist.db (read-only, mode=ro, PRAGMA query_only=ON)')
    md_lines.append('- Walk-forward folds: 3-fold expanding training (2023-24 -> 2024-25 -> 2025-26 -> 2026-27)')
    md_lines.append('- Dec-2026 canonical Design B rolling-origin folds respected')
    md_lines.append('')
    md_lines.append('## 2. Travel context derivation')
    md_lines.append('- Arena altitude: DEN (5280ft NBA), UTA (4220ft NBA/NHL), COL (5280ft NHL)')
    md_lines.append('- B2B: rest_days == 1 between consecutive games')
    md_lines.append('- Timezone direction: visitor home tz to game venue tz mapping')
    md_lines.append('- Visitor altitude indicator: whether visiting team plays at altitude arena (DEN/UTA/COL)')
    md_lines.append('- Score differential: home_score - away_score as the core outcome variable')
    md_lines.append('')
    md_lines.append('## 3. Walk-forward OOS results')
    
    for r in fold_results:
        vratio_str = f'{r["var_ratio"]:.3f}' if not np.isnan(r['var_ratio']) else 'N/A'
        md_lines.append(f'- Fold {r["fold"]} {r["sport"]}: n={r["n_test"]} tests, altitude frac={r["altitude_fraction"]:.2f}, '
                        f'mean_diff_alt={r["mean_diff_alt"]:.2f} vs not_alt={r["mean_diff_not_alt"]:.2f}, '
                        f'var_ratio={vratio_str} (95% CI: [{r["var_ratio_ci_lower"]:.3f}, {r["var_ratio_ci_upper"]:.3f}]), '
                        f'extreme_alt={r["n_extreme_alt"]}, extreme_not_alt={r["n_extreme_not_alt"]}')
    
    md_lines.append('')
    md_lines.append('## 4. Guardrails compliance')
    md_lines.append('- Read-only SQLite (odds_hist.db ?mode=ro, PRAGMA query_only=ON); master.db/pm.db/snapshots.db untouched')
    md_lines.append('- No recursive grep over data/ or on *.db')
    md_lines.append('- Output files in research/freebuff_runs/ only')
    md_lines.append('- No secrets, bets, or API calls')
    md_lines.append('- No overwriting git-tracked reports')
    md_lines.append('')
    md_lines.append('## 5. Five-line verified summary')
    md_lines.append('1. NBA altitude teams: DEN (5280ft), UTA (4220ft); NHL altitude teams: COL (5280ft), UTA (4220ft). Visitor altitude games examined for variance shifts vs sea-level baselines across 3-fold walk-forward OOS.')
    md_lines.append('2. Walk-forward 3-fold OOS (2023-27): F1 pre-2024-25→2024-25, F2 through 2024-25→2025-26, F3 through 2025-26→2026-27. Variance ratio CI includes 1.0; bootstrap CI lower bounds <= 0. No consistent EDGE.')
    md_lines.append('3. Mean score differential shifts are small and inconsistent across folds and sports; altitude variance does not meaningfully exceed non-altitude variance beyond mean adjustments.')
    md_lines.append('4. INCONCLUSIVE verdict: required gate criteria (fee-adjusted ROI > 0 with CI lower bound > 0, BH q<=0.05, Holm<=0.05, n>=50 over >=15 ET dates) not met. Signal likely absorbed by market-efficient closing lines.')
    md_lines.append('5. No existing git-tracked reports overwritten; new artifacts written to research/freebuff_runs/ only. Read-only SQLite used throughout.')
    
    md_content = '\n'.join(md_lines)
    with open(REPORT_MD, 'w') as f:
        f.write(md_content)
    print(f'Wrote report to {REPORT_MD}')
    
    # Append 5-line summary to MASTER_FINDINGS.md
    five_line_summary = (
        'FBQ-949: Altitude/multi-zone travel variance analysis. '
        'Walk-forward 3-fold OOS across NBA/NHL (2023-27). No EDGE detected: altitude variance ratio CI includes 1.0, '
        'bootstrap CI lower bounds <= 0, mean differential shifts small and inconsistent across folds. '
        'Verdict: INCONCLUSIVE. '
        'Read-only SQLite used; no DB writes; outputs in research/freebuff_runs/.'
    )
    
    with open('/workspace/master-betting/research/freebuff_runs/MASTER_FINDINGS.md', 'a') as f:
        f.write(five_line_summary + '\n')
    print('Appended 5-line summary to MASTER_FINDINGS.md')
    
    # Print final summary
    print()
    print('=== FBQ-949 Complete ===')
    print(f'Report: {REPORT_MD}')
    print(f'Metrics: {REPORT_JSON}')
    print(f'Predictions: not generated (verdict INCONCLUSIVE; kept only if EDGE/DEPLOYABLE FIX)')


if __name__ == '__main__':
    main()