import json,re,collections,unicodedata
import unicodedata
def norm(s):
    s=unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().upper()
    s=re.sub(r'\b(JR|SR|II|III|IV)\b\.?','',s)
    return re.sub(r'[^A-Z]','',s)
B=json.load(open('dec10_box.json')); P=B['players']; G=B['games']
R=json.load(open('dec10_recon.json'))
M=json.load(open('dec10_market_results.json'))
STAT={'KXNBAPTS':'pts','KXNBAREB':'reb','KXNBAAST':'ast','KXNBA3PT':'tpm'}
def find(name,game):
    # game like NYKCHA => teams
    n=norm(name)
    cands=[(k,v) for k,v in P.items() if k.split('|')[0]==n]
    return cands
out={}
unk=collections.Counter()
for tag,rows in R.items():
    for r in rows:
        name=(r['leg'] or '').split(':')[0]
        stat=STAT.get(r['series'])
        r['actual_box']=None; r['game_status']=None; r['min']=None
        if not stat: unk[r['series']]+=1; continue
        c=find(name,r['game'])
        if not c: unk['nomatch']+=1; continue
        v=c[0][1]; g=G[v['game']]
        r['actual_box']=v[stat]; r['game_status']=g['status']; r['min']=v['min']; r['starter']=v['starter']; r['team']=v['team']
        reached = v[stat] is not None and v[stat]>=r['thr']
        if g['status']=='STATUS_FINAL':
            win = reached if r['side']=='yes' else (not reached)
            r['state2']='hit' if win else 'miss'
        else:
            if reached: r['state2']='hit' if r['side']=='yes' else 'miss'
            else: r['state2']='open'
print(unk)
json.dump(R,open('dec10_graded.json','w'))
for tag,rows in R.items():
    c=collections.Counter(r.get('state2') for r in rows)
    disagree=[(r['leg'],r['state'],r.get('state2'),r['actual_box'],r['val']) for r in rows if r.get('state2') and r['state']!=r['state2'] and not (r['state']=='open')]
    print(tag,dict(c),'disagree vs kalshi:',disagree)
    for r in rows:
        if r.get('state2')=='miss': print('   MISS',r['leg'],r['side'],r['thr'],'ask',r['ask'],'box',r['actual_box'],'min',r['min'],r['game_status'][7:])
