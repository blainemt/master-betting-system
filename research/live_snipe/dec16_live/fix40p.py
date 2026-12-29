L=open('place.py').read().split('\n'); i=[k for k,l in enumerate(L) if l.startswith('gate=dict(')][0]
k=L[i].index(',market_mid_joint')
L[i]="gate=dict(gate=('Blaine request t2360u (8:05 PM PT, 40+ picks for a bigger payout): LIVE_IN_GAME_BY_BLAINE_REQUEST / UNMODELED_BY_BLAINE_REQUEST; ladder_override; 42 legs asks 0.72-0.88, one leg per player; accept best quote (>=50x sanity)' if NAME.endswith('40P') else 'Blaine override t2344u t2345u t2349u t2350u + 7:57 PM PT Ok just place them: LIVE_IN_GAME_BY_BLAINE_REQUEST / UNMODELED_BY_BLAINE_REQUEST; ladder_override')"+L[i][k:]
open('place.py','w').write('\n'.join(L))
