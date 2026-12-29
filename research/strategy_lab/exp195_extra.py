"""Exp 195 extra descriptive (not in spec, labelled post-hoc): V-253c backward (Dec 2, frozen per-sport c) and game-date range of the IDEA-256 share rows."""
import sys, os, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import exp195_lib as L
P = json.load(open('exp195_FROZEN_PARAMS_V253c.json')); c = {'NBA': P['c_NBA'], 'NHL': P['c_NHL']}
df = L.load_legs(0.90); b = df[df.sport.isin(['NBA', 'NHL']) & df.wide & (df.gdate == '2026-12-02')].sort_values('sport', key=lambda x: x.map({'NBA': 0, 'NHL': 1}))
p = np.concatenate([L.p_cap(b[b.sport == s], c[s]) for s in ('NBA', 'NHL')]); out = dict(V253c_backward_Dec2_per_sport_c=L.gap(b, p), NBA=L.gap(b[b.sport == 'NBA'], L.p_cap(b[b.sport == 'NBA'], c['NBA'])), NHL=L.gap(b[b.sport == 'NHL'], L.p_cap(b[b.sport == 'NHL'], c['NHL'])), mid=L.gap(b, ((b.ask + b.bid) / 2).values))
sn = L.read_snaps(); cnt = collections.Counter(L.gdate(r['event']) for r in sn if r['sport'] in ('NBA', 'NHL', 'CBB') and int(r['hours_to_occ']) in (5, 3, 1)); out['IDEA256_rows_by_game_date_buckets_5_3_1'] = dict(cnt)
json.dump(out, open('exp195_extra_results.json', 'w'), indent=1, default=str); print(json.dumps(out)[:2500])
