import sys, time
import importlib.util
spec = importlib.util.spec_from_file_location('b7', 'run_gpu_batch07.py'); b7 = importlib.util.module_from_spec(spec); spec.loader.exec_module(b7)
import torch, scipy.stats
tk, lg, excl = b7.load_real_tickets('batch07_build/data')
agg, u, legs_u, hl, legs_graded = b7.build_ticket_tables(tk, lg)
legs = legs_u.copy(); legs['p_cal']=legs.ask
tr_ids = list(u.index[:80]); legs_tr = legs[legs.ticker.isin(tr_ids)]
dep = b7.estimate_pair_dependence(legs_tr, 'ask')
print('threads', torch.get_num_threads())
for t_ in list(u.index[80:86]):
    g = legs[legs.ticker == t_]
    C = b7.corr_from_types(b7.pair_type_codes(g), dep, 'full')
    t=time.time(); b7.sim_joint_copula(C, g.ask.values, 3000, 'cpu', 1, 't', df=3.0); a=time.time()-t
    t=time.time(); b7.sim_joint_copula(C, g.ask.values, 3000, 'cpu', 1, 'gauss'); b=time.time()-t
    t=time.time(); b7.sim_joint_clayton_bust(0.3, g.ask.values, 3000, 'cpu', 1); c=time.time()-t
    print(len(g), 't', round(a,3), 'gauss', round(b,3), 'clay', round(c,3))
# stage 4 timing estimate
