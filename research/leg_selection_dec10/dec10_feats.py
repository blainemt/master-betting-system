import espn,json,re,unicodedata
G=json.load(open('dec10_graded.json')); B=json.load(open('dec10_box.json'))
def norm(s):
    s=unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().upper()
    s=re.sub(r'\b(JR|SR|II|III|IV)\b\.?','',s); return re.sub(r'[^A-Z]','',s)
def fnum(x):
    try: return float(x)
    except: return None
def mins(s):
    if s in(None,'','--'): return None
    s=str(s)
    if ':' in s:
        m,sec=s.split(':'); return int(m)+int(sec)/60
    return fnum(s)
def hist(aid,before='2026-12-11'):
    d=espn.get(f'https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{aid}/gamelog') or {}
    names=d.get('names') or []; evs=d.get('events') or {}; out=[]
    for st in d.get('seasonTypes',[]):
        if 'Regular' not in st.get('displayName','') and 'Cup' not in st.get('displayName',''): continue
        for c in st.get('categories',[]):
            for e in c.get('events',[]) or []:
                gd=(evs.get(e['eventId']) or {}).get('gameDate','')[:10]
                s=dict(zip(names,e['stats'])); th=s.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted','')
                out.append(dict(date=gd,eid=e['eventId'],min=mins(s.get('minutes')),pts=fnum(s.get('points')),reb=fnum(s.get('totalRebounds')),ast=fnum(s.get('assists')),tpm=fnum(th.split('-')[0]) if '-' in th else None))
    return out
STAT={'KXNBAPTS':'pts','KXNBAREB':'reb','KXNBAAST':'ast','KXNBA3PT':'tpm'}
cache={}
for tag,rows in G.items():
    for r in rows:
        stat=STAT.get(r['series'])
        if not stat: continue
        name=(r['leg'] or '').split(':')[0]
        pk=[k for k in B['players'] if k.split('|')[0]==norm(name)]
        if not pk: continue
        v=B['players'][pk[0]]; aid=v['id']
        if aid not in cache:
            h=hist(aid)
            # exclude today's game (by eid)
            tg=v['game']; h=[x for x in h if x['eid']!=tg and x['date']<='2026-12-10' and x['min'] not in(None,0)]
            h.sort(key=lambda x:x['date']); cache[aid]=h
        h=cache[aid]; l10=h[-10:]; l5=h[-5:]
        vals=[x[stat] for x in l10 if x.get(stat) is not None]
        r['n_prior']=len(h); r['l5_min']=round(sum(x['min'] for x in l5)/len(l5),1) if l5 else None
        r['season_min']=round(sum(x['min'] for x in h)/len(h),1) if h else None
        if vals:
            reach=sum(1 for x in vals if x>=r['thr'])/len(vals)
            r['l10_reach']=round(reach,2); r['l10_side_rate']=round(reach if r['side']=='yes' else 1-reach,2); r['l10_mean']=round(sum(vals)/len(vals),2)
            r['l10_zero_or_one']=sum(1 for x in vals if x<=1)/len(vals)
        r['min_today']=v['min']
json.dump(G,open('dec10_graded_feats.json','w'))
print(len(cache),'players')
