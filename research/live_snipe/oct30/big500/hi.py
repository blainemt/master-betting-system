import sys,json
sys.argv=['x','0.04']
src=open('build_500.py').read().split('# Frontier')[0]
src=src.replace("for lo,hi in [(450,600),(500,650)]:","for lo,hi in []:")
exec(src)
exec('# Frontier'+open('build_500.py').read().split('# Frontier')[1].split('F={}')[0])
F={}
for K in (7,10,15):
    F[K]=summarize(f'K{K}_600_700',solve_k(CALL,600,700,K))
json.dump(F,open('frontier_600_700_tol0.04.json','w'),indent=1)
