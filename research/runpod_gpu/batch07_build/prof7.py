import sys, time
import importlib.util
spec = importlib.util.spec_from_file_location('b7', 'run_gpu_batch07.py'); b7 = importlib.util.module_from_spec(spec); spec.loader.exec_module(b7)
import numpy as np, pandas as pd
tk, lg, excl = b7.load_real_tickets('batch07_build/data')
agg, u, legs_u, hl, legs_graded = b7.build_ticket_tables(tk, lg)
fwd = b7.load_forward_pool('batch07_build/data')
legs_s1 = legs_graded[legs_graded.outcome.isin(['hit','miss']) & legs_graded.ask.notna()].copy()
legs_s1['hit'] = (legs_s1.outcome=='hit').astype(int)
d = b7.leg_feature_frame(legs_s1)
fm = {'cal': b7.AskBinCal().fit(d), 'xgb': None, 'cat': None, 'torch': None}
pool = b7.build_leg_pool(legs_graded, fwd, fm, 'cpu')
print('pool', len(pool), pool.groupby('src').size().to_dict())
rng = np.random.default_rng(1)
cfg = {'mix':'all_core','max_per_game':3,'leg_cap':25,'min_ask':0.8,'bust_veto':None,'one_per_entity':True}
t=time.time(); tks = b7.construct_tickets(pool, cfg, rng, 6); print('construct', time.time()-t, len(tks))
dep = b7.estimate_pair_dependence(legs_u.assign(hit=(legs_u.outcome=='hit').astype(int)), 'ask')
t=time.time()
for tk_ in tks[:20]:
    g = pool.loc[tk_['legs']]
    gg = pd.DataFrame({'event': g.game.values, 'sport': g.sport.values, 'team': g.team.values, 'kind': g.kind.values})
    T = b7.pair_type_codes(gg); C = b7.corr_from_types(T, dep, 'full')
    b7.sim_joint_copula(C, b7.clip(g.p_cal_bin.values), 2000, 'cpu', 1)
print('sim20', time.time()-t)
