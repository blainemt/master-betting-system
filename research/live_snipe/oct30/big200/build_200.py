# Oct 30 ~2:15 PM PT: DRAFT ONLY (not placed) ~200x Kalshi combo, ~$4.50-5 to win ~$1k (Blaine [pt426u]/[pt427u]).
# Reuses big500/build_500.py filters; overlap counted vs A_big(213x), B_5x(4.5x) AND the 14-leg 500x draft (C).
import sys,json,math
ARGV=list(sys.argv); sys.argv=['x',ARGV[1] if len(ARGV)>1 else '0.04']
B5='/workspace/master-betting/research/live_snipe/oct30/big500/build_500.py'
src=open(B5).read()
head=src.split('# Frontier')[0].replace("for lo,hi in [(450,600),(500,650)]:","for lo,hi in []:").replace("open(f'variants_tol{TOL}.json','w')","open('/dev/null','w')")
exec(head)
C=json.load(open(ROOT+'/research/live_snipe/oct30/combo_500x_draft.json'))['chosen']['legs']
PC={x['player'] for x in C}; TK|={(x['ticker'],x['side']) for x in C}
PA0=set(PA); PA=PA|PC  # treat 500x draft players as "already used" for K counting (summarize reports A/B separately; we add C below)
fr=src.split('# Frontier')[1].split('F={}')[0]; exec('#'+fr)
LO,HI=(float(ARGV[2]) if len(ARGV)>2 else 225),(float(ARGV[3]) if len(ARGV)>3 else 265)
F={}
for K in range(0,16):
    o=summarize(f'K{K}_{LO:.0f}_{HI:.0f}',solve_k(CALL,LO,HI,K))
    if o: o['overlap_C']=sorted({l['player'] for l in o['legs']}&PC); o['overlap_A']=sorted({l['player'] for l in o['legs']}&PA0) ; print('   ovC',o['overlap_C'],'sameleg',len(o['same_leg_as_placed']))
    F[K]=o
json.dump(F,open(f'frontier_{LO:.0f}_{HI:.0f}_tol{TOL}.json','w'),indent=1)
