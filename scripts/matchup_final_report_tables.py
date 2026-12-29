"""Build per-sport three-tier audit tables for matchup_2026-10-30 FINAL_REPORT (read-only aggregation)."""
import json, re, collections, sys
D = 'research/loop_runs/matchup_2026-10-30/'
MAP = {'present-live': 'present', 'present-research-only': 'built', 'tested-failed': 'tested-failed',
       'absent': 'absent', 'blocked-no-data': 'absent'}
def rows(w):
    d = json.load(open(D + w + '_AUDIT.json')); return d if isinstance(d, list) else d['rows']
def cell(s, n):
    s = re.sub(r'\s+', ' ', str(s or '')).replace('|', '/'); return s if len(s) <= n else s[:n - 1] + '…'
def norm(s): return re.sub(r'[^a-z0-9]+', ' ', s.lower()).strip()
src = {'nba': [('N', 'status', 'test_result', 'matchup N')], 'nhl': [('O2', 'O2_status', 'O2_test_result', 'matchup O/O2')],
       'nfl': [('P2', 'P2_status', 'P2_test_result', 'matchup P/P2')], 'cfb': [('Q', 'status', 'test_result', 'matchup Q')]}
out, counts = [], {}
for sport in ['nba', 'nhl', 'nfl', 'cfb']:
    seen, table = set(), []
    def add(r, sk, tk, wave):
        k = norm(r['input'])
        if k in seen: return
        seen.add(k)
        raw = r.get(sk) or r.get('status')
        table.append((r['input'], r.get('level', ''), MAP.get(raw, raw), raw, r.get('evidence', ''), r.get(tk) or r.get('test_result', ''), wave))
    for w, sk, tk, wave in src[sport]:
        for r in rows(w): add(r, sk, tk, wave)
    for r in rows('G'):
        if r['origin'] == 'G intensity audit' and r['sport'].lower() == sport: add(r, 'status', 'test_result', 'G intensity')
    for r in rows('E'):
        if r['sport'] == sport: add(r, 'status', 'test_result', 'E early-clinch')
    for r in rows('C'):
        if r['sport'] == sport: add(r, 'status', 'test_result', 'C calibration')
    lv = {'basic': 0, 'advanced': 1, 'super-advanced': 2}
    table.sort(key=lambda t: (lv.get(t[1], 3), t[6]))
    c = collections.Counter(t[2] for t in table); c['promoted'] = 0; counts[sport] = dict(c, total=len(table))
    byl = collections.Counter((t[1], t[2]) for t in table)
    out.append(f'\n### {sport.upper()} — {len(table)} distinct inputs\n')
    out.append('Counts: ' + ', '.join(f'{k} {c.get(k,0)}' for k in ['present', 'built', 'tested-failed', 'absent', 'promoted']) + '\n')
    out.append('By tier: ' + '; '.join(f"{l}: " + '/'.join(f"{k} {byl.get((l,k),0)}" for k in ['present','built','tested-failed','absent']) for l in ['basic','advanced','super-advanced']) + '\n')
    out.append('| Input | Tier | Status | Raw status | Evidence | OOS result / test | Wave |\n|---|---|---|---|---|---|---|')
    for t in table:
        out.append(f'| {cell(t[0],90)} | {t[1]} | {t[2]} | {t[3]} | {cell(t[4],70)} | {cell(t[5],170)} | {t[6]} |')
open(D + 'FINAL_AUDIT_TABLES.md', 'w').write('\n'.join(out) + '\n')
json.dump(counts, open(D + 'FINAL_COUNTS.json', 'w'), indent=1)
print(json.dumps(counts))
