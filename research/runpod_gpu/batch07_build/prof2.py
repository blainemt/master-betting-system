import sys, time, cProfile, pstats
import importlib.util
spec = importlib.util.spec_from_file_location('b7', 'run_gpu_batch07.py'); b7 = importlib.util.module_from_spec(spec); spec.loader.exec_module(b7)
import torch
tk, lg, excl = b7.load_real_tickets('batch07_build/data')
agg, u, legs_u, hl, legs_graded = b7.build_ticket_tables(tk, lg)
legs = legs_u.copy(); legs['p_cal'] = legs.ask
tr_ids = list(u.index[:80]); legs_tr = legs[legs.ticker.isin(tr_ids)]
pr = cProfile.Profile(); pr.enable()
b7.fit_clayton_theta_tickets(u.loc[tr_ids], legs_tr, 'p_cal', 'cpu', 2000)
pr.disable(); pstats.Stats(pr).sort_stats('cumtime').print_stats(18)
g = legs[legs.ticker == u.index[100]]
dep = b7.estimate_pair_dependence(legs_tr, 'ask')
C = b7.corr_from_types(b7.pair_type_codes(g), dep, 'full')
pr = cProfile.Profile(); pr.enable()
b7.sim_joint_copula(C, g.ask.values, 3000, 'cpu', 1, 't', df=3.0)
pr.disable(); pstats.Stats(pr).sort_stats('cumtime').print_stats(15)
print(torch.__version__, hasattr(torch.distributions.StudentT(3.0), 'cdf'))
