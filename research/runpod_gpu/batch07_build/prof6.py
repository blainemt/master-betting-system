import sys, time
import importlib.util
spec = importlib.util.spec_from_file_location('b7', 'run_gpu_batch07.py'); b7 = importlib.util.module_from_spec(spec); spec.loader.exec_module(b7)
import torch
from scipy.stats import t as tdist
torch.set_num_threads(1)
tk, lg, excl = b7.load_real_tickets('batch07_build/data')
agg, u, legs_u, hl, legs_graded = b7.build_ticket_tables(tk, lg)
legs = legs_u.copy()
dep = b7.estimate_pair_dependence(legs[legs.ticker.isin(list(u.index[:80]))], 'ask')
for t_ in list(u.index[100:140]):
    g = legs[legs.ticker == t_]
    C = b7.corr_from_types(b7.pair_type_codes(g), dep, 'full')
    t=time.time(); tc = b7.TCdf(3.0, 'cpu'); init=time.time()-t
    t=time.time(); b7.sim_joint_copula(C, g.ask.values, 3000, 'cpu', 1, 't', df=3.0); a=time.time()-t
    print(len(g), 'init', round(init,3), 't-sim', round(a,3))
