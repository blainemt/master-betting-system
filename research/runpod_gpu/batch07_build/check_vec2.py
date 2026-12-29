import importlib.util, numpy as np
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
old = load('old', 'batch07_build/run_gpu_batch07.pre_vec.py'); new = load('new', 'run_gpu_batch07.py')
tk, lg, excl = new.load_real_tickets('batch07_build/data')
agg, u, legs_u, hl, legs_graded = new.build_ticket_tables(tk, lg)
bad=0
for t, g in legs_u.groupby('ticker'):
    a = old.pair_type_codes(g).copy(); b = new.pair_type_codes(g).copy()
    np.fill_diagonal(a, 0); np.fill_diagonal(b, 0)
    if not np.array_equal(a, b): bad += 1
print('offdiag mismatches', bad)
