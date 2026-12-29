import json,collections,datetime as dt
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
rows=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if l.strip()]
st={}
for r in rows:
    if r.get('event')=='settlement' and r.get('settled_time'):
        st.setdefault(r['ticker'],r)  # first (original) settlement row
lg={}
for r in rows:
    if r.get('row_type')=='leg_grades': lg[r['ticker']]=r  # latest
def sdate(t):
    s=st[t]['settled_time']; return dt.datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(PT).date()
TODAY=dt.date(2026,12,17); Y=TODAY-dt.timedelta(1)
win={'yday':(Y,Y),'7d':(TODAY-dt.timedelta(7),Y),'30d':(TODAY-dt.timedelta(30),Y)}
def inwin(t,w):
    a,b=win[w]; return t in st and a<=sdate(t)<=b
print('== tickets')
for w in win:
    ts=[t for t in st if inwin(t,w)]
    stake=sum(st[t].get('stake') or 0 for t in ts); pnl=sum(st[t].get('pnl') or 0 for t in ts)
    won=sum(1 for t in ts if st[t].get('won'))
    print(w,'n',len(ts),'won',won,'stake %.4f pnl %.4f'%(stake,pnl))
print('== yday tickets')
for t in sorted([t for t in st if inwin(t,'yday')],key=lambda t:st[t]['settled_time']):
    s=st[t]; g=lg.get(t,{})
    print(s.get('tag'),t[-9:],'won',s.get('won'),'stake',s.get('stake'),'pnl',s.get('pnl'),'legs',g.get('n_legs'),'miss',g.get('n_miss'),'void',g.get('n_void'),'unfin',g.get('n_unfinalized'),'gate',g.get('builder_gate'),'floor',g.get('floor_tier'))
print('== missed legs yday grouped')
mg=collections.defaultdict(list)
for t in st:
    if not inwin(t,'yday') or t not in lg: continue
    for L in lg[t]['legs']:
        if L['outcome']=='miss': mg[(L['market_ticker'],L['side'])].append((st[t].get('tag'),L))
for (m,sd),v in sorted(mg.items(),key=lambda kv:-len(kv[1])):
    L=v[0][1]
    asks=sorted(set(x[1].get('side_ask') for x in v if x[1].get('side_ask') is not None))
    print(len(v),m,sd,'ask',asks,'model_p',L.get('model_p'),'p_cal',L.get('p_cal'),'src',L.get('model_source'),'exp',L.get('expiration_value'),'tags',[x[0] for x in v])
def band(p):
    if p is None: return 'none'
    for lo in (0.95,0.9,0.85,0.8,0.7,0.5):
        if p>=lo: return '%.2f+'%lo
    return '<0.50'
print('== leg calibration (distinct legs per window, dedup market+side)')
for w in win:
    D={}
    for t in st:
        if not inwin(t,w) or t not in lg: continue
        for L in lg[t]['legs']:
            if L['outcome'] not in ('hit','miss'): continue
            D[(L['market_ticker'],L['side'])]=L
    legs=list(D.values())
    def rep(key,name):
        g=collections.defaultdict(list)
        for L in legs: g[key(L)].append(L)
        for k,v in sorted(g.items(),key=lambda kv:str(kv[0])):
            n=len(v); h=sum(L['outcome']=='hit' for L in v)
            a=[L['side_ask'] for L in v if L.get('side_ask') is not None]
            pc=[L.get('p_cal') if L.get('p_cal') is not None else L.get('model_p') for L in v]; pc=[x for x in pc if x is not None]
            print(' ',w,name,k,'n',n,'hit %.1f%%'%(100*h/n),'ask %s'%('%.1f%%'%(100*sum(a)/len(a)) if a else '-'),'(n_ask %d)'%len(a),'model %s'%('%.1f%%'%(100*sum(pc)/len(pc)) if pc else '-'),'(n_model %d)'%len(pc))
    rep(lambda L:'all','all'); rep(lambda L:L.get('sport') or L.get('sport_from_series'),'sport')
    rep(lambda L:band(L.get('side_ask')),'askband')
    rep(lambda L:(L.get('model_source') or 'none').split('_20')[0][:30],'src')

print('== subgroups')
import re
def grp(L):
    s=L['series']; return s+'/'+L['side']
for w in win:
    D={}
    for t in st:
        if not inwin(t,w) or t not in lg: continue
        for L in lg[t]['legs']:
            if L['outcome'] in ('hit','miss'): D[(L['market_ticker'],L['side'])]=L
    g=collections.defaultdict(list)
    for L in D.values(): g[grp(L)].append(L)
    for k,v in sorted(g.items(),key=lambda kv:-len(kv[1]))[:8]:
        n=len(v); h=sum(L['outcome']=='hit' for L in v); a=[L['side_ask'] for L in v if L.get('side_ask') is not None]
        pc=[L.get('p_cal') for L in v if L.get('p_cal') is not None]
        print(' ',w,k,'n',n,'hit %.1f%%'%(100*h/n),'ask',('%.1f%%'%(100*sum(a)/len(a)) if a else '-'),'p_cal',('%.1f%% (n %d)'%(100*sum(pc)/len(pc),len(pc)) if pc else '-'))
print('== yday cbb totals by game: distinct games, line vs final')
gm=collections.defaultdict(list)
for t in st:
    if not inwin(t,'yday') or t not in lg: continue
    for L in lg[t]['legs']:
        if L['series']=='KXNCAAMBTOTAL':
            ev=L['market_ticker'].rsplit('-',1)[0]; gm[ev].append((int(L['market_ticker'].rsplit('-',1)[1]),L['side'],L['outcome'],L.get('expiration_value'),st[t]['tag']))
for ev,v in gm.items():
    tags_dead=sorted(set(x[4] for x in v if x[2]=='miss'))
    print(ev,'final',v[0][3],'lines',sorted(set((x[0],x[1]) for x in v)),'tickets_killed',tags_dead)

print('== realized pnl incl cash-out close rows')
for w in win:
    ts=[t for t in st if inwin(t,w)]
    pnl=sum((st[t].get('realized_pnl_on_close_row') if st[t].get('cashed_out_before_settlement') else st[t].get('pnl')) or 0 for t in ts)
    print(w,'n',len(ts),'won',sum(1 for t in ts if st[t].get('won')),'realized_pnl %.4f'%pnl,'cashouts',sum(1 for t in ts if st[t].get('cashed_out_before_settlement')))
print('== legs with model_p by window')
for w in win:
    D={}
    for t in st:
        if not inwin(t,w) or t not in lg: continue
        for L in lg[t]['legs']:
            if L['outcome'] in ('hit','miss'): D[(L['market_ticker'],L['side'])]=L
    v=list(D.values()); m=[L for L in v if (L.get('p_cal') or L.get('model_p')) is not None]
    print(w,'distinct decided',len(v),'with model',len(m),'floor_tier set',sum(1 for L in v if L.get('floor_tier') is not None))

