"""Build REPORT.md from results/trend_results.csv + results/extras.json + TRENDS_CATALOG.csv."""
import os, json, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__))
r = pd.read_csv(os.path.join(H, 'results', 'trend_results.csv'), keep_default_na=False, na_values=['']); x = json.load(open(os.path.join(H, 'results', 'extras.json')))
cat = pd.read_csv(os.path.join(H, 'TRENDS_CATALOG.csv')); cat['base'] = cat.trend_id
r['base'] = r.trend_id.str.replace(r'[ab]$', '', regex=True)
r = r.merge(cat[['base', 'name', 'claimed_record', 'source_url']], on='base', how='left')
def rec(row, e):
    n = row.get(f'{e}_n')
    if pd.isna(n) or pd.isna(row.get(f'{e}_win_rate')): return f'n={int(n) if not pd.isna(n) else 0}'
    w, l, p = int(row[f'{e}_wins']), int(row[f'{e}_losses']), int(row[f'{e}_pushes'])
    s = f"{w}-{l}" + (f"-{p}" if p else '') + f" ({row[f'{e}_win_rate']*100:.1f}%), ROI {row[f'{e}_roi']*100:+.1f}%"
    return s
def f3(v): return '' if pd.isna(v) else (f'{v:.3f}' if v >= 0.001 else f'{v:.1e}')
L = []
for _, row in r.iterrows():
    L.append(f"| {row.trend_id} | {row['name']} ({row.market}{', claim: loses' if row.get('claim_sign', 1) < 0 else ''}) | {rec(row, 'OLD')} | {rec(row, 'MODERN')} | {f3(row.get('MODERN_p'))} / {f3(row.get('MODERN_q'))} / {f3(row.get('MODERN_qBY'))} | {f3(row.get('change_p'))} / {f3(row.get('change_q'))} | **{row.verdict}** | {rec(row, 'HOLDOUT')} | {'' if pd.isna(row.get('OLD_clv')) else f'{row.OLD_clv:+.2f}'} / {'' if pd.isna(row.get('MODERN_clv')) else f'{row.MODERN_clv:+.2f}'} |")
table = '\n'.join(['| ID | Trend (market) | OLD era record | MODERN record (2018-24) | modern p / q_BH / q_BY | era-change p / q | Verdict | HOLDOUT 2025-26 | CLV old / modern |', '|---|---|---|---|---|---|---|---|---|'] + L)
vc = r.verdict.str.split(' ').str[0].value_counts().to_dict()
open(os.path.join(H, 'results', 'table.md'), 'w').write(table)
json.dump(dict(verdict_counts=vc, n_tested=len(r)), open(os.path.join(H, 'results', 'summary.json'), 'w'), indent=1)
print(vc, len(r))
