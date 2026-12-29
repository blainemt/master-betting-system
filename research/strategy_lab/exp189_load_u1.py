"""Exp 189 data prep (not analysis): load_u1() via exec of the leg_selection_grid prefix (no grid re-run), cached to /workspace/exp189_work/u1_D.pkl."""
import sys, time; t0 = time.time(); sys.argv = ['x']
src = open('/workspace/master-betting/research/strategy_lab/leg_selection_grid.py').read(); cut = src.index('# ---------------- U2: k_legs')
ns = {'__name__': 'gridprefix', '__file__': '/workspace/master-betting/research/strategy_lab/leg_selection_grid.py'}
exec(compile(src[:cut], 'gridprefix', 'exec'), ns)
D, fp = ns['load_u1'](); D.to_pickle('/workspace/exp189_work/u1_D.pkl'); print('rows', len(D), D.day.min(), D.day.max(), round(time.time() - t0), 's')
