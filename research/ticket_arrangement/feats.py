import collections,re
from pool import load
def mkt_type(l):
    m=l['market'].upper()
    if 'SPREAD' in m: return 'spread'
    if 'TOTAL' in m and 'TEAM' not in m: return 'total'
    if 'TEAMTOTAL' in m or 'TEAMPTS' in m: return 'teamtotal'
    if m.endswith('GAME') or 'WINNER' in m or m.endswith('ML'): return 'ml'
    return 'prop'
def sport(l):
    s=(l.get('sport') or '').lower()
    if s: return s
    m=l['market'].upper()
    for k,v in (('NCAAMB','cbb'),('NCAAF','cfb'),('NBA','nba'),('NHL','nhl'),('NFL','nfl')):
        if k in m: return v
    return '?'
def pool_by_day(T=None):
    T=T or load(); P=collections.defaultdict(dict)
    for t in T:
        for l in t['legs']:
            k=(l['ticker'],l['side'])
            if k not in P[t['day']]:
                l=dict(l); l['mt']=mkt_type(l); l['sp']=sport(l); l['uses']=0; P[t['day']][k]=l
            P[t['day']][k]['uses']+=1
    return P
if __name__=='__main__':
    P=pool_by_day()
    for d,pool in P.items():
        g=[l for l in pool.values() if l['out'] in ('hit','miss')]
        print(d,'distinct',len(pool),'graded',len(g),'hit%',round(sum(l['out']=='hit' for l in g)/len(g),3))
    allg=[(d,l) for d,pool in P.items() for l in pool.values() if l['out'] in ('hit','miss')]
    def tab(f,name):
        c=collections.defaultdict(lambda:[0,0])
        for d,l in allg:
            k=(d,f(l)); c[k][0]+=l['out']=='hit'; c[k][1]+=1
        print('\n==',name)
        for k in sorted(c, key=str): 
            h,n=c[k]
            if n>=5: print(k,n,round(h/n,2))
    tab(lambda l:(l['sp'],l['mt'],l['side']),'sport/type/side')
    tab(lambda l:round(min(l['ask'],0.99)*20)/20,'ask bucket')
    tab(lambda l:None if l['p'] is None else round(min(l['p'],0.99)*20)/20,'p bucket')
    tab(lambda l:None if l['p'] is None else ('gap>5' if l['p']-l['ask']>0.05 else 'gap0-5' if l['p']-l['ask']>0 else 'gap<=0'),'p-ask gap')
    tab(lambda l:l['live'],'live')
    tab(lambda l:min(l['uses'],5),'uses')
