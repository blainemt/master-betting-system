"""Exp 194 Part B (V-250c): served-p pipeline check. Spec exp194_SPEC_exploratory.md. Read-only. daily_plan is NOT re-run."""
import os, json, glob, re
import numpy as np, pandas as pd
ROOT = '/workspace/master-betting'; os.chdir(ROOT); OUT = {}
# (1) daily_plan output logs
pl = sorted(glob.glob('research/plans/plan_*.json')); OUT['plan_files'] = dict(n=len(pl), first=os.path.basename(pl[0]), last=os.path.basename(pl[-1]), dates_ge_2026_11_15=[os.path.basename(p) for p in pl if os.path.basename(p)[5:15] >= '2026-11-15'])
nflt = {}
for p in pl:
    s = open(p).read(); n = len(re.findall(r'KXNFL[A-Z]*-', s)); 
    if n: nflt[os.path.basename(p)] = n
OUT['plan_files_with_KXNFL_ticker_strings'] = nflt
K = pd.read_parquet('research/mass_search/data/k_legs.parquet'); K = K[K.league.str.upper() == 'NFL'] if 'league' in K.columns else K
OUT['k_legs_nfl'] = dict(n=int(len(K)), days=sorted(K.day.astype(str).unique().tolist()), date_min=str(K.day.min()), date_max=str(K.day.max()), n_games=int(K.game.nunique()), n_tickers=int(K.ticker.nunique()), model_p_notna=int(K.model_p.notna().sum()), series=K.ticker.str.split('-').str[0].value_counts().to_dict())
# receptions in k_legs (KXNFLREC) and whether any appears in any plan file
rec = K[K.ticker.str.startswith('KXNFLREC-')]; OUT['k_legs_KXNFLREC'] = dict(n=int(len(rec)), n_tickers=int(rec.ticker.nunique()), model_p_notna=int(rec.model_p.notna().sum()))
tick = set(K.ticker.unique()); hit = 0; hit_t = set()
for p in pl:
    s = open(p).read()
    for t in tick:
        pass
    found = set(re.findall(r'KXNFL[A-Z]*-[A-Z0-9\-]+', s)) & tick
    hit_t |= found
OUT['matched_k_legs_tickers_in_any_daily_plan_log'] = int(len(hit_t))
# (3) receipts vs k_legs, same ticker+side
R = []
for f in sorted(glob.glob('data/real_bets/*.json')):
    try: d = json.load(open(f))
    except Exception: continue
    for lg in d.get('legs', []) if isinstance(d, dict) else []:
        t = lg.get('ticker', '')
        if t.startswith('KXNFL') and lg.get('model_p') is not None: R.append(dict(file=os.path.basename(f), ticker=t, side=lg.get('side'), rp=float(lg['model_p'])))
R = pd.DataFrame(R); OUT['receipt_nfl_legs'] = dict(n_rows=int(len(R)), n_unique=int(R.drop_duplicates(['ticker', 'side']).shape[0]) if len(R) else 0, files=int(R.file.nunique()) if len(R) else 0)
if len(R):
    Ru = R.groupby(['ticker', 'side'], as_index=False).rp.agg(['mean', 'min', 'max']).reset_index()
    OUT['receipt_p_varies_across_files_for_same_ticker'] = int((Ru['max'] - Ru['min'] > 1e-9).sum())
    Kp = K[K.model_p.notna()].groupby(['ticker', 'side'], as_index=False).model_p.first()
    Kp['side'] = Kp.side.astype(str).str.lower(); Ru['side'] = Ru.side.astype(str).str.lower()
    M = Ru.merge(Kp, on=['ticker', 'side'], how='inner'); M['diff'] = M['mean'] - M.model_p; M['day'] = M.ticker.str.extract(r'-(\d\dNOV\d\d)')[0]
    def summ(m): return dict(n_matched=int(len(m)), mean_diff_receipt_minus_kleg=round(float(m['diff'].mean()), 5) if len(m) else None, max_abs_diff=round(float(m['diff'].abs().max()), 5) if len(m) else None, share_equal_1e9=round(float((m['diff'].abs() < 1e-9).mean()), 4) if len(m) else None,
                             share_equal_after_2pp_haircut=round(float(((m['mean'] - (m.model_p - 0.02)).abs() < 1e-6).mean()), 4) if len(m) else None, days=sorted(m.day.dropna().unique().tolist()))
    OUT['receipt_vs_k_legs'] = {'all_matched': summ(M), 'barred_Nov28_29': summ(M[M.day.isin(['26NOV28', '26NOV29'])]), 'other': summ(M[~M.day.isin(['26NOV28', '26NOV29'])])}
    # by series
    OUT['receipt_vs_k_legs_by_series'] = {s: summ(g) for s, g in M.groupby(M.ticker.str.split('-').str[0])}
    OUT['receipt_unmatched'] = dict(receipt_unique_pairs=int(len(Ru)), unmatched_no_kleg_p=int(len(Ru) - len(M)))
# (2) code facts (static, read-only)
facts = {}
bd = open('research/mass_search/build_data.py').read().splitlines(); facts['mass_search/build_data.py: lines with model_p'] = [(i + 1, l.strip()[:160]) for i, l in enumerate(bd) if 'model_p' in l][:6]
v = open('data/paper_trial_2026-11-06_to_2026-12-05/_build_day_v15.py').read().splitlines(); facts['_build_day_v15.py NFL p source lines'] = [(i + 1, l.strip()[:200]) for i, l in enumerate(v) if 'runtime.probabilities' in l or ('nfl' in l and 'NFL_FN' in l and 'exists' in l)][:5]
dp = open('scripts/daily_plan.py').read(); facts['daily_plan imports nfl_served_p'] = 'apply_nfl_haircut' in dp; facts['daily_plan list_a prices only PROP:player_receptions with NFL haircut'] = bool(re.search(r'player_receptions', dp))
OUT['code_facts'] = facts
json.dump(OUT, open('research/strategy_lab/exp194_partB_results.json', 'w'), indent=1, default=str)
print(json.dumps(OUT, indent=1, default=str)[:6000])
