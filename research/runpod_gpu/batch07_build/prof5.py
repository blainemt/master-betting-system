import sys, time
import importlib.util
spec = importlib.util.spec_from_file_location('b7', 'run_gpu_batch07.py'); b7 = importlib.util.module_from_spec(spec); spec.loader.exec_module(b7)
import torch, scipy.stats
tk, lg, excl = b7.load_real_tickets('batch07_build/data')
agg, u, legs_u, hl, legs_graded = b7.build_ticket_tables(tk, lg)
legs = legs_u.copy(); legs['p_cal']=legs.ask
dep = b7.estimate_pair_dependence(legs[legs.ticker.isin(list(u.index[:80]))], 'ask')
g = legs[legs.ticker == u.index[120]]
print('n', len(g), 'threads', torch.get_num_threads())
C = b7.corr_from_types(b7.pair_type_codes(g), dep, 'full')
for tr in [1, 8]:
    torch.set_num_threads(tr)
    for trials in [3000, 40000]:
        t=time.time(); b7.sim_joint_copula(C, g.ask.values, trials, 'cpu', 1, 't', df=3.0); a=time.time()-t
        t=time.time(); b7.sim_joint_copula(C, g.ask.values, trials, 'cpu', 1, 'gauss'); b=time.time()-t
        print('threads', tr, 'trials', trials, 't', round(a,3), 'gauss', round(b,3))
# breakdown t
torch.set_num_threads(8)
tc = b7.TCdf(3.0, 'cpu')
x = torch.randn(40000, len(g))
t=time.time(); tc(x); print('tcdf call', time.time()-t)
t=time.time(); torch.distributions.Chi2(3.0).sample((40000,)); print('chi2', time.time()-t)
L = torch.tensor(b7.nearest_pd_chol(C), dtype=torch.float32)
t=time.time(); x @ L.T; print('matmul', time.time()-t)
