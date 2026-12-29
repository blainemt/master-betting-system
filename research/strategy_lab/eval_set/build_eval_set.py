"""CoS-024 eval set builder. Rule frozen in SELECTION_SPEC.md. Paper only, read-only on inputs."""
import sys, json, collections
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; SL = HERE.parent; sys.path.insert(0, str(SL))
import exp197_lib as L, exp202_tilt as T
SEED = 20261208
df, aud, unm, nrg = L.load(); df['leg'] = df.ticker + ':' + df.side
rep, G, n = T.build('report_2026-12-08.json'); trk = {r['leg']: r for r in G}
forced = [('KXNHLPTS-26DEC03WSHEDM-EDMCMCDAVID97-3:no', 'McDavid PTS 3+ NO'), ('KXNHLPTS-26DEC03CHINSH-NSHROREILLY90-2:no', "O'Reilly PTS 2+ NO"), ('KXNBAPTS-26DEC03UTAPOR-PORSCISSOKO91-5:yes', 'Cissoko PTS 5+ YES'),
          ('KXNBAREB-26DEC03CLECHI-CHIPWILLIAMS44-2:yes', 'P. Williams REB 2+ YES'), ('KXNBAREB-26DEC03CLECHI-CHIIOKORO35-2:yes', 'Okoro REB 2+ YES'), ('KXNBAAST-26DEC03UTAPOR-UTAKGEORGE3-4:yes', 'K. George AST 4+ YES')]
def sport_of(t): return 'nba' if t.startswith('KXNBA') else 'nhl' if t.startswith('KXNHL') else 'ncaab' if 'NCAAMB' in t else 'other'
tags = df.groupby('leg').tag.apply(lambda s: sorted(set(s))).to_dict()
y = df.groupby('leg').y.first().to_dict(); yconf = df.groupby('leg').y.nunique()
assert (yconf <= 1).all(), 'conflicting outcomes'
ld = df.groupby('leg').legdate.min().to_dict()
pool = []
for lg in sorted(tags):
    t = trk.get(lg)
    if t is None or t.get('spread') is None or t.get('bid') is None or t.get('cal_p') is None: continue
    tk = lg.rsplit(':', 1)[0]
    pool.append(dict(leg=lg, ticker=tk, side=lg.rsplit(':', 1)[1], ticket_id=tags[lg][0], n_tickets_carrying=len(tags[lg]), tickets_carrying=tags[lg], leg_date=ld[lg], sport=sport_of(tk), family=tk.split('-')[0],
                     ask=float(t['ask']), cal_p=float(t['cal_p']), model_p=float(t['model_p']), spread=round(float(t['ask'] - t['bid']), 4), gap8=bool(t['model_p'] - t['ask'] >= 0.08), _y=int(y[lg])))
P = {p['leg']: p for p in pool}
flegs = [f[0] for f in forced]
for f in flegs: assert f in P and P[f]['_y'] == 0, f
rest = [p for p in pool if p['leg'] not in flegs]
rng = np.random.default_rng(SEED); drawn = []; notes = []
plan = [('nba', 0, 2), ('nhl', 0, 1), ('ncaab', 0, 1), ('nba', 1, 4), ('nhl', 1, 4), ('ncaab', 1, 3)]
used = set()
for sp, yy, k in plan:
    cand = sorted([p['leg'] for p in rest if p['sport'] == sp and p['_y'] == yy and p['leg'] not in used])
    if len(cand) < k:
        notes.append(f'stratum {sp} y={yy} short: {len(cand)} < {k}'); k = len(cand)
    pick = [cand[i] for i in sorted(rng.choice(len(cand), k, replace=False))] if k else []
    used.update(pick); drawn += pick
cases = []; outcomes = {}
order = flegs + drawn
labels = dict(forced)
for i, lg in enumerate(order, 1):
    p = P[lg]; cid = f'E{i:02d}'
    c = {k: v for k, v in p.items() if k != '_y'}; c = dict(case_id=cid, forced_shared_dec3=lg in flegs, label=labels.get(lg), **c)
    cases.append(c); outcomes[cid] = 'hit' if p['_y'] == 1 else 'miss'
json.dump(dict(name='CoS-024 eval set', selection_spec='SELECTION_SPEC.md', seed=SEED, n_cases=len(cases), pool_legs_with_tracker=len(pool), notes=notes, cases=cases), open(HERE / 'cases.json', 'w'), indent=1)
json.dump(dict(name='CoS-024 eval set outcomes (do not read from a rule under test)', outcomes=outcomes), open(HERE / 'outcomes.json', 'w'), indent=1)
print(len(cases), collections.Counter(outcomes.values()), notes)
