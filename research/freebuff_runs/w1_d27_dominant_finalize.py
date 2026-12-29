#!/usr/bin/env python3
"""W1-D27 finalize: BH correction, append-only ledger, compact JSON, markdown report."""
import os, json, math, sys, datetime, shutil
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
WORK = RUNS / 'w1_d27_dominant_work'
AGENT_OUT = WORK / 'agent37_out' / '000' / 'output' / 'agent37_results.json'
OUTDIR = RUNS / 'outputs'
OUTDIR.mkdir(exist_ok=True)
sys.path.insert(0, str(RUNS))
import frozen_evaluator as fe

STUDY = 'W1-D27-DOMINANT'
o = json.load(open(AGENT_OUT))

def bh(pv):
    pv = np.asarray(pv, float)
    n = len(pv)
    if n == 0:
        return pv
    order = np.argsort(pv)
    r = pv[order]
    q = np.minimum.accumulate((r * n / np.arange(1, n + 1))[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.clip(q, 0, 1)
    return out

# ---------- build variants frame + p/q ----------
rows = []
for k, v in o['variants'].items():
    n = int(v.get('n', 0) or 0)
    t = v.get('t_roi_date')
    G = int(v.get('n_dates_cluster', 1) or 1)
    if n >= 2 and t is not None and G >= 2:
        pv = float(2 * stats.t.sf(abs(float(t)), df=max(G - 1, 1)))
    else:
        pv = 1.0
    rows.append({
        'variant': k,
        'sport': v.get('sport'), 'arm': v.get('arm'), 'band': v.get('band'),
        'filter': v.get('filter'), 'family': v.get('family'),
        'n': n, 'games': v.get('games'), 'dates': v.get('dates'),
        'hit': v.get('hit_rate'), 'ask': v.get('avg_ask'), 'p_model': v.get('avg_p_model'),
        'hit_minus_ask': v.get('hit_minus_ask'),
        'roi_pre_fee': v.get('roi_pre_fee'), 'roi_post_fee': v.get('roi_post_fee'),
        't_game': v.get('t_roi_game'), 't_date': t, 'n_dates_cluster': G,
        'p_date': pv,
        'brier_skill': v.get('brier_skill_vs_market'),
        'train_n': v.get('train_n'), 'train_hit': v.get('train_hit'), 'train_roi': v.get('train_roi'),
        'test_n': v.get('test_n'), 'test_hit': v.get('test_hit'), 'test_ask': v.get('test_ask'),
        'test_roi': v.get('test_roi'), 'test_t_date': v.get('test_t_date'),
        'test_dates': v.get('test_dates'), 'test_games': v.get('test_games')
    })
df = pd.DataFrame(rows)
df['q_date'] = bh(df['p_date'].values)
# certification gate: positive full-sample ROI, positive test ROI, enough sample & dates, BH q<=0.05
df['certified'] = ((df['q_date'] <= 0.05) & (df['n'] >= 50) & (df['n_dates_cluster'] >= 5) &
                   (df['roi_post_fee'] > 0) & (df['test_roi'] > 0))
df['tiny_allhit_q'] = ((df['q_date'] <= 0.05) & (df['n'] < 50))
df = df.sort_values('q_date').reset_index(drop=True)

# ---------- append ledger (all variants, append-only) ----------
ts_pt = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-8))).isoformat(timespec='seconds')
existing = set()
try:
    for line in open(RUNS / 'experiment_log.jsonl'):
        line = line.strip()
        if not line:
            continue
        try:
            rr = json.loads(line)
            if rr.get('study_id') == STUDY:
                existing.add(rr.get('variant_id'))
        except Exception:
            pass
except FileNotFoundError:
    pass

def clean_num(v, default=None):
    try:
        fv = float(v)
        return default if (math.isnan(fv) or math.isinf(fv)) else fv
    except Exception:
        return default

n_logged = 0
for r in df.itertuples():
    vid = r.variant
    if vid in existing:
        continue
    status = 'keep' if bool(r.certified) else 'discard'
    row = {
        'ts_pt': ts_pt,
        'study_id': STUDY,
        'variant_id': vid,
        'family': f"{r.family}__{r.sport}__{r.arm}__{r.band}__{r.filter}",
        'status': status,
        'n': int(r.n),
        'roi_post_fee': clean_num(r.roi_post_fee, None),
        'p_value': clean_num(r.p_date, 1.0),
        'harness_version': getattr(fe, 'HARNESS_VERSION', 'frozen_evaluator/1.0.1'),
        'description': (f"W1-D27 real-Kalshi dominant-side study sport={r.sport} arm={r.arm} band={r.band} "
                        f"filter={r.filter} n={int(r.n)} hit={clean_num(r.hit)} ask={clean_num(r.ask)} "
                        f"roi_post_fee={clean_num(r.roi_post_fee)} t_date={clean_num(r.t_date)} "
                        f"q_date={clean_num(r.q_date)} test_n={clean_num(r.test_n)} test_roi={clean_num(r.test_roi)}")
    }
    fe.append_log(row)
    n_logged += 1

# write our study CSV ledger copy (prefixed helper; not overwriting any existing file)
ledger_csv = WORK / 'w1_d27_dominant_multiple_testing_ledger.csv'
df.to_csv(ledger_csv, index=False)

# ---------- proxy data ----------
proxy = o.get('proxy_calibration', {})
tickets = o.get('ticket_simulation', {})
weights = o['model']['weights_final']

# ---------- compact JSON ----------
def fnum(x, nd=5):
    try:
        x = float(x)
        if math.isnan(x):
            return None
        return round(x, nd)
    except Exception:
        return None

compact = {
    'study': 'W1-D27-DOMINANT-SIDE-ALTS-ML',
    'generated_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
    'verdict': 'NO_DEPLOYABLE_EDGE',
    'summary': {
        'real_kalshi_game_legs': o['audit']['n_legs_unified'],
        'dates_range': o['audit']['dates_range'],
        'n_dates': o['audit']['n_dates'],
        'variants_total': int(len(df)),
        'variants_nonempty': int((df['n'] > 0).sum()),
        'q_le_0_05': int((df['q_date'] <= 0.05).sum()),
        'certified_positive': int(df['certified'].sum()),
        'certified_variants': df.loc[df['certified'], 'variant'].tolist(),
        'note': ('Only BH q<=0.05 positives are tiny all-hit cells (n=6-19, <=4-12 date clusters); '
                 'none passes n>=50 and stable train/test gates.')
    },
    'audit': o['audit'],
    'model': o['model'],
    'variants': df.to_dict(orient='records'),
    'proxy_calibration': proxy,
    'ticket_simulation': tickets,
    'guardrails': o['guardrails'],
    'ledger': {
        'experiment_log_jsonl': 'research/freebuff_runs/experiment_log.jsonl (append-only)',
        'study_id': STUDY,
        'rows_appended': n_logged,
        'csv_copy': str(ledger_csv.relative_to(ROOT))
    }
}
compact_path = RUNS / 'w1_d27_dominant_results.json'
base_path = RUNS / 'w1_d27_dominant_report.md'
with open(compact_path, 'w') as f:
    json.dump(compact, f, indent=1, default=str)

# ---------- report markdown ----------
def fmt(v, nd=4):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return '-'
    return f'{float(v):.{nd}f}'

def pct(v, nd=1):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return '-'
    return f'{100 * float(v):+.{nd}f}%'

def clean(v):
    if v is None or (isinstance(v, float) and math.isnan(v)) or str(v) == 'nan':
        return '-'
    return str(v)

def i0(v):
    try:
        if v is None:
            return 0
        fv = float(v)
        if math.isnan(fv):
            return 0
        return int(fv)
    except Exception:
        return 0

def md_table(cols, records):
    lines = ['| ' + ' | '.join(cols) + ' |', '|' + '|'.join(['---'] * len(cols)) + '|']
    for rec in records:
        lines.append('| ' + ' | '.join(str(rec.get(c, '-')) for c in cols) + ' |')
    return '\n'.join(lines)

baselines = df[(df['filter'] == 'all') &
               (df['arm'].isin(['A_ml', 'A_fav_alt', 'B_dog_cushion'])) &
               (df['family'].isin(['arm_grid', 'pooled_arm']))].copy()
base_order = [(s, a, b) for s in ['NBA', 'NFL', 'NHL'] for a in ['A_ml', 'A_fav_alt', 'B_dog_cushion'] for b in ['85_90', '90_95']]
base_recs = []
for s, a, b in base_order:
    r = baselines[(baselines['sport'] == s) & (baselines['arm'] == a) & (baselines['band'] == b)]
    if len(r) == 0:
        continue
    r = r.iloc[0]
    base_recs.append({
        'sport': s, 'arm': a, 'band': b, 'n': i0(r['n']), 'games': i0(r['games']),
        'dates': i0(r['dates']), 'hit': fmt(r['hit'], 3), 'ask': fmt(r['ask'], 3),
        'fee ROI': pct(r['roi_post_fee']), 't_game': fmt(r['t_game'], 2),
        't_date': fmt(r['t_date'], 2), 'p': ('%.3g' % r['p_date']) if r['n'] >= 2 else '-',
        'BH q': ('%.3g' % r['q_date']),
        'train ROI': pct(r['train_roi']), 'test n': i0(r['test_n']),
        'test hit': fmt(r['test_hit'], 3), 'test ROI': pct(r['test_roi'])
    })
base_table = md_table(['sport', 'arm', 'band', 'n', 'games', 'dates', 'hit', 'ask', 'fee ROI',
                       't_game', 't_date', 'p', 'BH q', 'train ROI', 'test n', 'test hit', 'test ROI'], base_recs)

# subtype table (all filter)
sub = df[(df['filter'] == 'all') & (df['arm'].isin(['A_fav_spread_minus', 'A_fav_spread_plus', 'B_dog_all', 'B_dog_exact']))].sort_values(['sport', 'arm', 'band'])
sub_recs = [{'sport': r.sport, 'arm': r.arm, 'band': r.band, 'n': i0(r.n), 'games': i0(r.games),
             'dates': i0(r.dates), 'hit': fmt(r.hit, 3), 'ask': fmt(r.ask, 3),
             'fee ROI': pct(r.roi_post_fee), 't_date': fmt(r.t_date, 2), 'BH q': '%.3g' % r.q_date,
             'test n': i0(r.test_n), 'test ROI': pct(r.test_roi)} for r in sub.itertuples()]
sub_table = md_table(['sport', 'arm', 'band', 'n', 'games', 'dates', 'hit', 'ask', 'fee ROI', 't_date', 'BH q', 'test n', 'test ROI'], sub_recs)

# blowout veto table for cushion arms + dominant arms with nonempty br filters
veto = df[(df['arm'].isin(['A_ml', 'A_fav_alt', 'B_dog_cushion'])) &
          (df['filter'].isin(['br_veto20', 'br_veto30'])) & (df['n'] > 0)].sort_values(['sport', 'arm', 'band', 'filter'])
veto_recs = [{'sport': r.sport, 'arm': r.arm, 'band': r.band, 'filter': r.filter, 'n': i0(r.n),
              'games': i0(r.games), 'dates': i0(r.dates), 'hit': fmt(r.hit, 3),
              'ask': fmt(r.ask, 3), 'p_model': fmt(r.p_model, 3), 'fee ROI': pct(r.roi_post_fee),
              't_date': fmt(r.t_date, 2), 'BH q': '%.3g' % r.q_date,
              'test n': i0(r.test_n), 'test hit': fmt(r.test_hit, 3), 'test ROI': pct(r.test_roi)} for r in veto.itertuples()]
veto_table = md_table(['sport', 'arm', 'band', 'filter', 'n', 'games', 'dates', 'hit', 'ask', 'p_model', 'fee ROI', 't_date', 'BH q', 'test n', 'test hit', 'test ROI'], veto_recs)

# tiny q<=0.05 table
tiny = df[df['q_date'] <= 0.05].sort_values('q_date')
tiny_recs = [{'variant': r.variant, 'n': i0(r.n), 'games': i0(r.games), 'dates': i0(r.dates),
              'hit': fmt(r.hit, 3), 'ask': fmt(r.ask, 3), 'fee ROI': pct(r.roi_post_fee),
              't_date': fmt(r.t_date, 2), 'BH q': '%.3g' % r.q_date,
              'test n': i0(r.test_n), 'test ROI': pct(r.test_roi), 'gate': 'reject (<50 n or all-hit small clusters)'} for r in tiny.itertuples()]
tiny_table = md_table(['variant', 'n', 'games', 'dates', 'hit', 'ask', 'fee ROI', 't_date', 'BH q', 'test n', 'test ROI', 'gate'], tiny_recs)

# weights table
w_recs = []
for s in ['NBA', 'NFL', 'NHL']:
    w = weights.get(s)
    if not w:
        continue
    for feat, beta in zip(w['features'], w['beta']):
        w_recs.append({'sport': s, 'feature': feat, 'beta': fmt(beta, 3)})
wdf = pd.DataFrame(w_recs)
piv = wdf.pivot(index='feature', columns='sport', values='beta').reset_index()
wt_recs = [{'feature': r['feature'], 'NBA': r.get('NBA', '-'), 'NFL': r.get('NFL', '-'), 'NHL': r.get('NHL', '-')} for _, r in piv.iterrows()]
wt_table = md_table(['feature', 'NBA', 'NFL', 'NHL'], wt_recs)

# proxy tables
proxy_season_recs = []
for r in proxy.get('by_sport_season', []):
    proxy_season_recs.append({'sport': r['sport'], 'season': r['season'], 'games': r['n'],
                              'fav win': fmt(r['fav_win_rate'], 3),
                              'fav -1.5': fmt(r['fav_minus_1.5_rate'], 3),
                              'fav +1.5': fmt(r['fav_plus_1.5_rate'], 3),
                              'dog exact cushion': fmt(r['dog_exact_cushion_rate'], 3),
                              'Brier fav win': fmt(r['model_brier_fav_win'], 3)})
proxy_season_table = md_table(['sport', 'season', 'games', 'fav win', 'fav -1.5', 'fav +1.5', 'dog exact cushion', 'Brier fav win'], proxy_season_recs)
proxy_syn_recs = [{'sport': r['sport'], 'arm': r['arm'], 'model p band': r['prob_band'], 'n': r['n'],
                   'mean model p': fmt(r['mean_model_p'], 3), 'actual hit': fmt(r['actual_hit'], 3)}
                  for r in proxy.get('synthetic_prob_band_hits', [])]
proxy_syn_table = md_table(['sport', 'arm', 'model p band', 'n', 'mean model p', 'actual hit'], proxy_syn_recs)

# ticket tables
ticket_lines = []
for pool, v in tickets.get('pools', {}).items():
    ticket_lines.append(f"\n**{pool}** (legs={v['n_legs']}, games={v['n_games']}, dates={v['n_dates']}, split={v['split_used']})\n")
    recs = []
    for k in ['3', '5', '8', '12']:
        kv = v['by_k'].get(k, {})
        if kv.get('n_tickets', 0) == 0:
            recs.append({'legs': k, 'n tickets': 0, 'dates elig': kv.get('n_dates_eligible', 0),
                         'avg prod ask': '-', 'ticket hit': '-', 'ROI no haircut': '-', 'ROI primary haircut': '-',
                         'ROI win85 haircut': '-', 't haircut': '-'})
        else:
            recs.append({'legs': k, 'n tickets': kv['n_tickets'], 'dates elig': kv['n_dates_eligible'],
                         'avg prod ask': fmt(kv['avg_prod_ask'], 3), 'ticket hit': fmt(kv['ticket_hit'], 3),
                         'ROI no haircut': pct(kv['roi_nohaircut_primary']),
                         'ROI primary haircut': pct(kv['roi_haircut_primary']),
                         'ROI win85 haircut': pct(kv['roi_haircut_win85']),
                         't haircut': fmt(kv['t_haircut_primary'], 2)})
    ticket_lines.append(md_table(['legs', 'n tickets', 'dates elig', 'avg prod ask', 'ticket hit',
                                 'ROI no haircut', 'ROI primary haircut', 'ROI win85 haircut', 't haircut'], recs))
ticket_md = '\n'.join(ticket_lines)

# sport specific verdict paragraph
by_key = {(r.sport, r.arm, r.band, r.filter): r for r in df.itertuples()}
def getm(s, a, b, f='all'):
    r = by_key.get((s, a, b, f))
    return r

L = []
A = L.append
A('# W1-D27 — Dominant-side alt spreads and moneylines (NBA / NFL / NHL)')
A('')
A('**Verdict: NO DEPLOYABLE EDGE. No sport-specific rule made money reliably out of sample after Kalshi fees and multiple-testing correction.**')
A('')
A('Research only. No bets, no trading APIs, no live code or model changes, no git commit/push. All new files are written inside `research/freebuff_runs/` with the `w1_d27_dominant_` prefix. Read-only use of derived parquets and one read-only audit of `data/odds_hist.db?mode=ro` (ends 2026-10-21; no Dec-2026 rows). Hard cutoff `et_date <= 2026-12-26`.')
A('')
A('Generated: ' + compact['generated_utc'])
A('')
A('## 1. Exact rules tested and out-of-sample result')
A('')
A('All ROI below uses **real executable Kalshi asks**, exact Kalshi taker fees, one snapshot per contract (last valid pregame quote within 2 hours of tip), and walk-forward dominance models. Bands are `85-90c = 0.85 <= ask < 0.90` and `90-95c = 0.90 <= ask < 0.95`. Date split: train `et_date <= 2026-12-12`; test `2026-12-13..2026-12-26`.')
A('')
A('**No sport has a rule that is positive in both full walk-forward and test periods with BH support.** The exact rule families tested per sport were:')
A('')
for s in ['NBA', 'NFL', 'NHL']:
    parts = []
    for arm, label in [('A_ml', 'dominant-side ML (favorite ML)'),
                       ('A_fav_alt', 'conservative favorite alt spread (favorite -1.5/-2.5 or favorite +1.5)'),
                       ('B_dog_cushion', 'underdog cushion (dog spread, handicap >= 10.5 NBA/NFL or >= 2.5 NHL)')]:
        vals = []
        for b in ['85_90', '90_95']:
            r = getm(s, arm, b, 'all')
            if r is not None and r.n > 0:
                vals.append(f"{b.replace('_','-')}c: n={int(r.n)}, hit={r.hit:.3f}, ask={r.ask:.3f}, ROI={pct(r.roi_post_fee)}, test n={i0(r.test_n)}, test ROI={pct(r.test_roi)}, q={'%.3g' % r.q_date}")
            else:
                vals.append(f"{b.replace('_','-')}c: n=0")
        parts.append(f"{label} — " + '; '.join(vals))
    A(f"- **{s}:** " + ' | '.join(parts) + '.')
A('')
A('The only BH q<=0.05 positives are tiny all-hit cells with n=6-19 (Section 5); they fail the n>=50 and >=5 date-cluster gate and are not actionable. The largest-n main rules (NBA and pooled underdog cushions) are negative. One NFL underdog-cushion cell at 85-90c is positive in full sample (+1.5%, n=46) and test (+9.8%, n=29) but its train ROI is -12.7%, it has only 8 date clusters, and BH q=1.0; it is not certified. The NHL favorite +1.5 alt at 85-90c is +7.8% full sample (n=36, q=0.48) but test ROI is -10.7% (n=9).')
A('')
A('## 2. Strongest counterargument first')
A('')
A('- **Multiple testing kills the small positives.** 108 variants were logged (56 non-empty); 7 have BH q<=0.05, every one of them is a small all-hit cell (n=6-19, 2-12 date clusters, zero-variance cluster t-statistics). No variant passes the predeclared certification gate (n>=50, >=5 date clusters, positive full and test ROI, q<=0.05).')
A('- **Alt-spread quotes are December-only for NBA and NFL.** Real Kalshi NBA/NFL spread quotes exist only Dec 3-26 in local data (18 dates for NBA spreads, 8-10 for NFL cushions). Pre-December real Kalshi quotes add ML legs and NHL 1.5 puck-line legs, but ML legs at 85-95c are few (NBA ML 85-90c n=24, NFL ML 85-90c n=8).')
A('- **The dominance rating barely beats the market.** Brier skill vs the Kalshi ask is near zero or negative for almost every variant; high-price legs already embed the market view. The model is not a new information edge.')
A('- **Tickets do not rescue it.** After empirical RFQ haircuts, all cross-game ticket pools are negative at k>=3 except tiny one/two-date pools with no date clusters. See Section 6.')
A('')
A('## 3. Data audit and guardrails')
A('')
A('- **Real Kalshi game-market panel built:** 5,541 game-market side-legs (GAME + SPREAD) across 88 ET dates, 2026-09-24..2026-12-26. Sources: (a) `matchup_rating_work/panel_legs.parquet` built from the Dec-2026 `quote_time_log` pregame snapshots (Dec 3-26, 2,643 GAME/SPREAD legs at ask>=0.80); (b) local public Kalshi candlestick caches `research/strategy_lab/exp37_cache`, `exp40_cache` and `research/nhl/cos050_cos051_2026-12-22/candles` for dates <= 2026-12-02 (2,898 settled legs after canonical dedupe).')
A('- **Additional Kalshi game-market sources checked:** `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` contains Dec 3-26 NBA/NFL/NHL GAME/SPREAD/TOTAL snapshots (same Dec window as the panel; already covered by quote_time_log). Public Kalshi candlestick caches provided the pre-December ML and NHL puck-line quotes. No Kalshi trading API was called; no external credentials touched.')
A('- **Matched bands:** 85-90c: 615 legs / 53 dates / 285 games; 90-95c: 698 legs / 35 dates / 206 games. By arm, 85-90c: dominant ML 32, favorite alt 48, dog cushion 232; 90-95c: dominant ML 13, favorite alt 19, dog cushion 295 (includes all sports; per-sport split in Section 4).')
A('- **Strictly pregame:** pregame last valid quote 0 < minutes_to_tip <= 120; UTC game timestamps converted to America/New_York ET slate dates; consensus close lines used only as pregame features; outcome settlement from final scores through 2026-12-26. No Dec 27+ or holdout rows were opened.')
A('- **No synthetic-ask ROI claims:** every ROI uses a real Kalshi ask (taker). `translated_main_fair` and zero-vig rows were not used. No maker claim; `maker_fill_simulator.py` was not invoked because no maker-priced ROI/EDGE claim is made.')
A('- **No forbidden files touched:** no `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, `:8787`, recorders, live models, or running processes. `odds_hist.db` opened only `?mode=ro` with `PRAGMA query_only=ON`. No git commit/push.')
A('')
A('## 4. Dominant-side dominance rating and matched 85-90c / 90-95c comparison')
A('')
A('Walk-forward expanding ridge margin model per sport, fitted only on games with `et_date < test_date`, using pregame features: sharp closing spread and devigged moneyline (`close_home_spread`, `close_p_home`), open-to-close line movement (`spread_move`, `p_move_home`), lagged team strength and home/away splits from prior games only (`net5/10/20_diff`, `off10_diff`, `def10_diff`, `win10_diff`, `home_split_diff`), rest/back-to-back (`rest_diff`, `b2b_diff`), and pregame availability (NBA injury-snapshot count differential Dec 3-26; NHL starting-goalie quality/backup pregame flags; NFL injury snapshots Dec 23-26 where present). Blowout risk is model P(favorite wins by more than 12.5 NBA / 10.5 NFL / 2.5 NHL).')
A('')
A('Final standardized ridge weights (last fit, all games before 2026-12-27):')
A('')
A(wt_table)
A('')
A('### 4.1 Matched-price arm comparison (baseline, no dominance filter)')
A('')
A(base_table)
A('')
A('**Read:** Dominant-side ML and conservative favorite alt spreads are too rare at 85-95c to form a reliable sample in NBA/NFL (and are zero for NHL ML at 85-90c). NBA dog cushions at 90-95c are clearly negative (-5.9%, n=261, t_date=-2.77, q=0.148). NFL dog cushions are slightly positive for 85-90c and 90-95c in full sample but have only 8-10 date clusters, poor train ROI, and q=1.0. NHL favorite +1.5 at 85-90c is +7.8% full sample (n=36, t=1.74, q=0.48) but reverses to -10.7% in the 9-leg test period.')
A('')
A('### 4.2 Arm subtypes (exact definitions)')
A('')
A(sub_table)
A('')
A('### 4.3 Blowout-risk veto')
A('')
A('Veto rules tested: exclude legs when model blowout risk >= 0.20 (`br_veto20`) or >= 0.30 (`br_veto30`).')
A('')
A(veto_table)
A('')
A('**Read:** The veto helps only on tiny NFL all-hit subsets (n=4-19, q significant because zero failures) and hurts the larger NBA cushion samples (NBA 85-90c baseline -1.8% -> veto30 -3.4%; NBA 90-95c baseline -5.9% -> veto30 -8.6%). It is not a reliable improvement.')
A('')
A('### 4.4 Proxy calibration across past seasons (NOT a ROI claim)')
A('')
A('PROXY ONLY: `consensus_games` closing lines and `team_games` outcomes across 2024-25, 2025-26 and 2026-27 (6,536 games). No Kalshi asks and no fee-adjusted ROI claim.')
A('')
A(proxy_season_table)
A('')
A('Synthetic probability-band hit rates (model probability bands, no prices):')
A('')
A(proxy_syn_table)
A('')
A('## 5. Multiple-testing correction and ledger')
A('')
A(f"- **Variants logged:** {len(df)} total attempts ({int((df['n'] > 0).sum())} non-empty). p-values from date-clustered t-stats (df = n_date_clusters - 1); BH q-values across all logged variants.")
A(f"- **BH q<=0.05:** {int((df['q_date'] <= 0.05).sum())} variants, all tiny all-hit (n<50). **Certified positives (n>=50, >=5 date clusters, positive full and test ROI, q<=0.05): {int(df['certified'].sum())}.**")
A('- All variants were appended to the append-only `research/freebuff_runs/experiment_log.jsonl` under study `W1-D27-DOMINANT` via `frozen_evaluator.append_log`; the study CSV copy is `research/freebuff_runs/w1_d27_dominant_work/w1_d27_dominant_multiple_testing_ledger.csv`.')
A('')
A(tiny_table)
A('')
A('## 6. Cross-game tickets after empirical RFQ haircut')
A('')
A('Pools use real Kalshi asks; one leg per game; ticket ask = product of leg asks; fee = ceil(7*prod_ask*(1-prod_ask)*100)/100; ticket wins only if all legs hit. Haircut tables: primary (earlier matchup/FBQ836): k=3 10% (estimate), k=5 14.32% (FBQ836 5-8 mean), k=8 32.24% (FBQ836 5-8 median), k=12 18.73% (FBQ836 9-12 mean); sensitivity win85: k=5 20%, k=12 17.27%. Tickets sampled B=400 per pool/k; test split used when it has >=12 distinct games, else full sample.')
A(ticket_md)
A('')
A('**Read:** All multi-leg pools with more than one eligible date lose after the RFQ haircut at k>=3; the few positive-looking cells come from one or two eligible dates (NFL only 1-2 test dates with enough games; NHL favorite alt 85-90c only one date with 3 games), so they have no date-cluster inference. Adding legs past k=3 multiplies a loss-making leg pool and adds haircut, making ROI worse. No ticket pool is deployable.')
A('')
A('## 7. Artifacts and cleanup')
A('')
A('- Scripts: `w1_d27_dominant_build_hist_quotes.py`, `w1_d27_dominant_prep_quotes.py`, `w1_d27_dominant_eval_agent37.py` (Agent37), `w1_d27_dominant_finalize.py`.')
A('- Compact outputs: `research/freebuff_runs/w1_d27_dominant_results.json`, `research/freebuff_runs/w1_d27_dominant_work/w1_d27_dominant_multiple_testing_ledger.csv`, `research/freebuff_runs/w1_d27_dominant_work/agent37_out/000/output/agent37_results.json`.')
A('- This report is mirrored identically at `research/freebuff_runs/outputs/w1_d27_dominant_report.md`.')
A('- Intermediate raw quote/leg parquet dumps are deleted after evaluation; no raw prediction dumps remain.')
A('')
A('## 8. Limitations and next step')
A('')
A('- NBA and NFL alt-spread history is only Dec 3-26 (20 dates of quote_time_log, 18 dates for NBA spreads, 8-10 date clusters for NFL cushions); pre-December real Kalshi data adds ML legs and NHL puck-line legs only.')
A('- Dominant-side ML at 85-95c is sparse (NBA n=24/9, NFL n=8/4, NHL n=0/0 at 85-90c/90-95c). Any rule built only on these legs cannot be certified from this sample.')
A('- Kalshi candlestick quotes are last valid pregame marks; execution size/liquidity is not modeled beyond the posted ask. No maker fills or queue position are claimed.')
A('- Next step: forward shadow only (no capital) on dates after 2026-12-26 for the predeclared large-n negative/positive baselines, and collect additional real Kalshi NBA/NFL alt-spread candles in 2027 to reach >=50 games / >=10 date clusters per sport-band before proposing any paper test.')

report = '\n'.join(L) + '\n'
with open(base_path, 'w') as f:
    f.write(report)
shutil.copyfile(base_path, OUTDIR / 'w1_d27_dominant_report.md')
print('WROTE', base_path, 'and copy')
print('rows logged', n_logged, 'total variants', len(df), 'certified', int(df['certified'].sum()))
print('q<=0.05:', df.loc[df['q_date'] <= 0.05, ['variant', 'n', 'dates', 'hit', 'roi_post_fee', 'q_date']].to_string(index=False))
