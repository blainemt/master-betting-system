import importlib.util, time, numpy as np
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
old = load('old', 'batch07_build/run_gpu_batch07.pre_vec.py'); new = load('new', 'run_gpu_batch07.py')
tk, lg, excl = new.load_real_tickets('batch07_build/data')
agg, u, legs_u, hl, legs_graded = new.build_ticket_tables(tk, lg)
bad = 0
t0=time.time()
for t, g in legs_u.groupby('ticker'):
    a = old.pair_type_codes(g); b = new.pair_type_codes(g)
    if not np.array_equal(a, b): bad += 1
print('pair mismatch tickets', bad, 'time', time.time()-t0)
dep = new.estimate_pair_dependence(legs_u.assign(hit=(legs_u.outcome=='hit').astype(int)), 'ask')
print(dep)
g = legs_u[legs_u.ticker == u.index[50]]
for mode in ['full','same_game_only','cross_game_only']:
    print(mode, np.allclose(old.corr_from_types(old.pair_type_codes(g), dep, mode), new.corr_from_types(new.pair_type_codes(g), dep, mode)))
shown=0
for t, g in legs_u.groupby('ticker'):
    a = old.pair_type_codes(g); b = new.pair_type_codes(g)
    if not np.array_equal(a, b):
        d = np.argwhere(a != b)
        i,j = d[0]
        print(t, len(g), 'diff', len(d), 'old', a[i,j], 'new', b[i,j])
        print(g.iloc[[i,j]][['market_ticker','event','sport','team','kind']].to_string())
        shown+=1
        if shown>=3: break
print(legs_u.team.isna().mean(), legs_u.team.map(type).value_counts().to_dict())
