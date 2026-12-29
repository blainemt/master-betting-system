"""Phase 4 descriptive slices: mean(hit - p) for the raw model and for walk-forward B1 on props in each context slice (game-clustered 95% CI).
Not a gate; context for the factor tests. Main window only (<= 2026-12-07)."""
import json, numpy as np, pandas as pd
from p2_b2b import wf_b1, bias
D = '/workspace/master-betting/research/matchup_features'
data = pd.read_pickle(f'{D}/scratch_p4_datasets.pkl')
out = {}
for nm, trav in (('nba_props', 1.0), ('nhl_props', 1.5)):
    x = data[nm]; x = x[x.pt_date <= '2026-12-07'].reset_index(drop=True); x['p_wf'] = wf_b1(x)
    sl = {'own_3in4': x.o_g3in4 == 1, 'opp_3in4': x.p_g3in4 == 1, 'own_4in6': x.o_g4in6 == 1, 'own_5in8': x.o_g5in8 == 1, 'own_long_rest': x.o_longrest == 1,
          'own_visitor_at_altitude': x.o_alt_vis == 1, 'own_host_at_altitude': x.o_alt_home == 1, 'own_road_game_3plus': x.o_road_n >= 3,
          'own_tz_2plus': x.o_tz >= 2, f'own_travel_{trav}k_plus': x.o_travel >= trav, 'own_rest_adv_2plus': (x.o_rest - x.p_rest) >= 2, 'own_rest_dis_2plus': (x.o_rest - x.p_rest) <= -2,
          'all_rows': x.o_rest.notna()}
    res = {}; w = x[x.p_wf.notna()]
    for k, m in sl.items():
        for side in ('over', 'under'):
            mm = m & (x.selection == side)
            if mm.sum() < 40: continue
            h = x[mm]; hw = w[mm.reindex(w.index)]
            res[f'{k}|{side}'] = dict(raw=bias(h.y.values.astype(float), h.p0.values, h.event_id.values),
                                      b1_wf=bias(hw.y.values.astype(float), hw.p_wf.values, hw.event_id.values) if len(hw) >= 40 else None)
    out[nm] = res
json.dump(out, open(f'{D}/phase4_bias.json', 'w'), indent=1)
for nm, res in out.items():
    print(nm)
    for k, v in res.items():
        b = v['b1_wf'] or {}
        print(f"  {k:40s} n={v['raw']['n']:5d} games={v['raw']['games']:4d} raw bias {v['raw']['bias']:+.4f} [{v['raw']['ci'][0]:+.4f},{v['raw']['ci'][1]:+.4f}] | B1wf {b.get('bias','-')} {b.get('ci','')}")
