#!/usr/bin/env python3
"""Exp 224 freeze self-test (scratch dir only, no live file written). Checks: (1) a fresh freeze is deterministic; (2) twins are game-disjoint from their H leg, same stratum, never H, never the leg itself, tip after cutoff;
(3) a no_twins H entry is revised exactly once with the same twins the first draw would give, frozen entries are never rewritten, a rerun adds nothing."""
import os, sys, json, shutil, datetime
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
SCR = '/tmp/exp224_selftest'; shutil.rmtree(SCR, ignore_errors=True); os.makedirs(SCR)
import exp224_tworegime as X
X.H = SCR; DATE = '2026-12-09'
def run(tag, seed_rows=None):
    X.FROZEN = os.path.join(SCR, f'frozen_{tag}.jsonl')
    if seed_rows is not None: open(X.FROZEN, 'w').write(''.join(json.dumps(r) + '\n' for r in seed_rows))
    X.freeze(DATE); return [json.loads(l) for l in open(X.FROZEN)]
a = run('a'); b = run('b'); strip = lambda d: {k: v for k, v in d.items() if k not in ('frozen_at', 'entry_sha256')}
res = dict(n_a=len(a), n_b=len(b), deterministic=[strip(x) for x in a] == [strip(x) for x in b])
rows = X.load_log(); E = X.early(rows); bykey = {(r['ticker'], r['side']): r for r in E.values()}; now = datetime.datetime.now(X.F.PT).timestamp() + 600
bad = dict(game=0, stratum=0, isH=0, self_=0, tip=0, n_twins=0, n_H_frozen=0)
for e in a:
    if e['kind'] != 'H' or e['status'] != 'frozen': continue
    bad['n_H_frozen'] += 1
    for key in ('R', 'R_we'):
        for c in e[key]:
            r = bykey[(c[0], c[1])]; bad['n_twins'] += 1
            bad['game'] += r['game'] == e['game']; bad['stratum'] += r['stratum'] != e['stratum']; bad['isH'] += bool(r['H']); bad['self_'] += (c[0], c[1]) == (e['ticker'], e['side']); bad['tip'] += r['tip'] <= now - 1200
        if key == 'R_we': bad['stratum'] += sum(1 for c in e[key] if not bykey[(c[0], c[1])]['wide'])
res['violations'] = bad
# revision test
tgt = next(e for e in a if e['kind'] == 'H' and e['status'] == 'frozen'); seeded = []
for e in a:
    d = dict(e)
    if (e['ticker'], e['side']) == (tgt['ticker'], tgt['side']): d['status'] = 'no_twins'; d['R'] = []; d['R_we'] = []
    seeded.append(d)
c = run('c', seeded); n_rev = [x for x in c if x.get('revision')]
res['revision'] = dict(n_entries_after=len(c), n_revisions=len(n_rev), same_twins=bool(n_rev and n_rev[0]['R'] == tgt['R'] and n_rev[0]['R_we'] == tgt['R_we']), revision_no=n_rev[0].get('revision') if n_rev else None, others_untouched=len(c) == len(a) + 1)
d_ = run('c')   # rerun on the same file: nothing added
res['rerun_adds_nothing'] = len(d_) == len(c)
dd = {}
for x in c: dd[(x['ticker'], x['side'])] = x
res['latest_per_leg_status_of_target'] = dd[(tgt['ticker'], tgt['side'])]['status']
res['PASS'] = bool(res['deterministic'] and all(v == 0 for k, v in bad.items() if k not in ('n_twins', 'n_H_frozen')) and bad['n_twins'] > 0 and res['revision']['n_revisions'] == 1 and res['revision']['same_twins'] and res['revision']['others_untouched'] and res['rerun_adds_nothing'] and res['latest_per_leg_status_of_target'] == 'frozen')
json.dump(res, open(os.path.join(SCR, 'exp224_freeze_selftest_result.json'), 'w'), indent=1); print(json.dumps(res, indent=1))
