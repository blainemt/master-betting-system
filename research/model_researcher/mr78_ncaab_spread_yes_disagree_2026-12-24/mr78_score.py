#!/usr/bin/env python3
"""MR-78 scoring per PREREG.md. Paper only; reads repo data read-only, writes only into this folder."""
import json, sys
import numpy as np, pandas as pd
sys.path.insert(0, '/workspace/mr_overnight_20261224/qtl')
import score_quote_log as S
B, SEED = 2000, 20261224

def fee(a):
    return np.ceil(np.round(0.07 * a * (1 - a) * 100, 6)) / 100

def boot_ci(df, col, cluster, B=B, seed=SEED):
    g = df.groupby(cluster)[col].agg(['sum', 'count'])
    s, n = g['sum'].values, g['count'].values
    G = len(g)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    est = s[idx].sum(1) / n[idx].sum(1)
    lo, hi = np.percentile(est, [2.5, 97.5])
    # two-sided bootstrap p for mean != 0
    p = 2 * min((est <= 0).mean(), (est >= 0).mean())
    return float(lo), float(hi), float(min(1.0, p)), int(G)

def summarize(df, label):
    if len(df) == 0:
        return dict(cell=label, n=0)
    d = df.copy()
    d['pnl'] = d.y - d.ask - d.fee
    d['cost'] = d.ask + d.fee
    d['h_a'] = d.y - d.ask
    roi = d.pnl.sum() / d.cost.sum()
    # ROI bootstrap via cluster sums
    def roi_ci(cluster):
        g = d.groupby(cluster)[['pnl', 'cost']].sum()
        P, C = g.pnl.values, g.cost.values; G = len(g)
        rng = np.random.default_rng(SEED); idx = rng.integers(0, G, size=(B, G))
        est = P[idx].sum(1) / C[idx].sum(1)
        lo, hi = np.percentile(est, [2.5, 97.5]); p = 2 * min((est <= 0).mean(), (est >= 0).mean())
        return float(lo), float(hi), float(min(1, p))
    glo, ghi, gp, G = boot_ci(d, 'h_a', 'game')
    dlo, dhi, dp, D = boot_ci(d, 'h_a', 'date')
    rg = roi_ci('game'); rd = roi_ci('date')
    return dict(cell=label, n=int(len(d)), games=G, dates=D, hit=round(float(d.y.mean()), 4), ask=round(float(d.ask.mean()), 4),
                model=round(float(d.model_p.mean()), 4) if d.model_p.notna().any() else None,
                hit_minus_ask_pp=round(float(d.h_a.mean()) * 100, 3), game_ci_pp=[round(glo * 100, 3), round(ghi * 100, 3)], date_ci_pp=[round(dlo * 100, 3), round(dhi * 100, 3)],
                p_game=gp, p_date=dp, roi_pct=round(float(roi) * 100, 3), roi_game_ci_pct=[round(rg[0] * 100, 3), round(rg[1] * 100, 3)],
                roi_date_ci_pct=[round(rd[0] * 100, 3), round(rd[1] * 100, 3)], p_roi_game=rg[2], p_roi_date=rd[2])

# ---------- primary panel: quote-time log ----------
sel = pd.read_parquet('/workspace/mr_overnight_20261224/qtl/selected.parquet')
res = S.load_results('/workspace/mr_overnight_20261224/qtl/results_cache.jsonl')
q = S.attach_outcomes(sel, res)
q = q[(q.outcome_state == 'graded') & (q.ask_valid == True) & (q.sport == 'NCAAB') & (q.series == 'KXNCAAMBSPREAD') & (q.side == 'yes')].copy()
q['fee'] = fee(q.ask.values)
q['date'] = q.game_date_pt
q['game'] = q.game_key
q['split'] = np.where(q.date <= '2026-12-13', 'early', np.where(q.date >= '2026-12-16', 'late', 'other'))
band = q[(q.ask >= 0.75) & (q.ask < 0.90)].copy()
band['disagree'] = (band.ask - band.model_p) >= 0.15
out = {'primary_panel': 'quote_time_log', 'spread_yes_all_rows': int(len(q)), 'band_rows': int(len(band)),
       'band_model_missing': int(band.model_p.isna().sum()), 'split_counts': band.split.value_counts().to_dict()}
cells = []
for sp in ['all', 'early', 'late']:
    b = band if sp == 'all' else band[band.split == sp]
    cells.append(summarize(b, f'PRIMARY band .75-.90 | {sp}'))
    cells.append(summarize(b[b.disagree], f'SECONDARY band .75-.90 & ask-model>=0.15 | {sp}'))
    cells.append(summarize(b[~b.disagree & b.model_p.notna()], f'complement band .75-.90 & ask-model<0.15 (model present) | {sp}'))
    cells.append(summarize(b[b.model_p.isna()], f'band .75-.90 & model missing | {sp}'))
# liquidity check: drop wide books (yes_ask + no_ask > 1.10) -- descriptive
no = sel[(sel.series == 'KXNCAAMBSPREAD') & (sel.side == 'no')][['ticker', 'ask']].rename(columns={'ask': 'ask_no'})
bw = band.merge(no, on='ticker', how='left')
cells.append(summarize(bw[(bw.ask + bw.ask_no) <= 1.10], 'PRIMARY band .75-.90 | all | tight book (yes_ask+no_ask<=1.10)'))
cells.append(summarize(bw[bw.disagree & ((bw.ask + bw.ask_no) <= 1.10)], 'SECONDARY disagree | all | tight book'))
# sub-bands descriptive
for lo, hi in [(0.75, 0.80), (0.80, 0.85), (0.85, 0.90)]:
    cells.append(summarize(band[(band.ask >= lo) & (band.ask < hi)], f'descriptive band [{lo},{hi}) | all'))
out['quote_log_cells'] = cells

# ---------- replication: ask-gap contracts ----------
c = pd.read_parquet('/workspace/master-betting/research/ncaab/ask_gap_diagnosis/contracts.parquet')
c = c[(c.series == 'KXNCAAMBSPREAD')].copy()
c['side_lbl'] = np.where(c.side == 1.0, 'yes', 'no')
c['ask'] = np.where(c.side == 1.0, c.ya, c.na)
c['y'] = c.outcome.astype(float)
cy = c[(c.side_lbl == 'yes') & c.ask.notna() & (c.ask > 0) & (c.ask < 1) & c.y.isin([0, 1])].copy()
cy['fee'] = fee(cy.ask.values); cy['date'] = cy.pt_date; cy['game'] = cy.game_id.astype(str)
cy['split'] = np.where(cy.date <= '2026-12-13', 'early', np.where(cy.date >= '2026-12-16', 'late', 'other'))
cb = cy[(cy.ask >= 0.75) & (cy.ask < 0.90)].copy()
cb['disagree'] = (cb.ask - cb.p_model) >= 0.15
rc = []
for sp in ['all', 'early', 'late']:
    b = cb if sp == 'all' else cb[cb.split == sp]
    rc.append(summarize(b.rename(columns={'p_model': 'model_p'}), f'REPL band .75-.90 | {sp}'))
    rc.append(summarize(b[b.disagree].rename(columns={'p_model': 'model_p'}), f'REPL band .75-.90 & ask-model>=0.15 | {sp}'))
out['replication_panel'] = 'ask_gap_diagnosis/contracts.parquet'
out['replication_spread_yes_rows'] = int(len(cy)); out['replication_band_rows'] = int(len(cb))
out['replication_dates'] = sorted(cb.date.unique().tolist())
out['replication_cells'] = rc
# overlap between panels
out['overlap_band_tickers'] = int(len(set(band.ticker) & set(cb.ticker)))

# Holm on preregistered tests: primary late, secondary late (quote log), plus replication late
def holm(ps):
    order = np.argsort(ps); m = len(ps); adj = [0] * m; run = 0
    for r, i in enumerate(order):
        run = max(run, (m - r) * ps[i]); adj[i] = min(1.0, run)
    return adj
tests = {}
for cc in cells + rc:
    if cc['n'] and (cc['cell'].endswith('| late')) and (cc['cell'].startswith('PRIMARY') or cc['cell'].startswith('SECONDARY') or cc['cell'].startswith('REPL')):
        tests[cc['cell']] = max(cc['p_roi_game'], cc['p_roi_date'])
ks = list(tests); adj = holm([tests[k] for k in ks])
out['holm'] = {k: dict(p_conservative=tests[k], holm=round(a, 4)) for k, a in zip(ks, adj)}
json.dump(out, open('results.json', 'w'), indent=1, default=str)
pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 80)
for k in ['quote_log_cells', 'replication_cells']:
    print('==', k)
    for cc in out[k]:
        if cc['n'] == 0: print(cc['cell'], 'n=0'); continue
        print(f"{cc['cell']:78s} n={cc['n']:4d} g={cc['games']:3d} d={cc['dates']:2d} hit={cc['hit']:.4f} ask={cc['ask']:.4f} model={cc['model']} h-a={cc['hit_minus_ask_pp']:+.2f} gCI={cc['game_ci_pp']} dCI={cc['date_ci_pp']} ROI={cc['roi_pct']:+.2f}% gCI={cc['roi_game_ci_pct']} dCI={cc['roi_date_ci_pct']}")
print(json.dumps({k: out[k] for k in out if k not in ('quote_log_cells', 'replication_cells')}, indent=1, default=str))
