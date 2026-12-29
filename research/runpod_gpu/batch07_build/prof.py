import sys, time, cProfile, pstats
sys.argv = ['x']
import importlib.util
spec = importlib.util.spec_from_file_location('b7', 'run_gpu_batch07.py'); b7 = importlib.util.module_from_spec(spec); spec.loader.exec_module(b7)
import torch
dd = 'batch07_build/data'
tk, lg, excl = b7.load_real_tickets(dd)
agg, u, legs_u, hl, legs_graded = b7.build_ticket_tables(tk, lg)
feat = b7.ticket_structure_features(legs_u)
legs = legs_u.copy()
for m in b7.LEG_MODELS: legs[f'p_{m}'] = legs.ask
legs['p_cal'] = legs.ask
tr_ids = list(u.index[:80])
legs_tr = legs[legs.ticker.isin(tr_ids)]
t=time.time(); dep = b7.estimate_pair_dependence(legs_tr, 'ask'); print('dep', time.time()-t)
t=time.time(); b7.fit_clayton_theta_tickets(u.loc[tr_ids], legs_tr, 'p_cal', 'cpu', 2000); print('clayton fit', time.time()-t)
g = legs[legs.ticker == u.index[100]]
print('legs', len(g))
T = b7.pair_type_codes(g); C = b7.corr_from_types(T, dep, 'full')
for name, fn in [('gauss', lambda: b7.sim_joint_copula(C, g.ask.values, 3000, 'cpu', 1)), ('t3', lambda: b7.sim_joint_copula(C, g.ask.values, 3000, 'cpu', 1, 't', df=3.0)), ('clay', lambda: b7.sim_joint_clayton_bust(0.3, g.ask.values, 3000, 'cpu', 1)), ('factor', lambda: b7.sim_joint_factor(g.ask.values, b7.factor_loads_for_ticket(g, b7.fit_factor_loadings(dep)), 'cpu' and 3000, 'cpu', 1))]:
    t=time.time(); fn(); print(name, time.time()-t)
t=time.time(); b7.pair_type_codes(g); print('pair types', time.time()-t)
