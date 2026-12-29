import json, math, sys
C=json.load(open('cands.json'))
AVOID={'Nic Claxton','Walker Kessler','Pascal Siakam','Zion Williamson','Brandon Miller','Donovan Mitchell','James Harden','Michael Porter Jr.','Fred VanVleet','Marcus Smart','Anthony Black','Ziaire Williams','Jaxson Hayes','Kelly Oubre Jr.',
 'Jalen Smith','Peyton Watson','Andrew Nembhard','Braden Smith','Ronald Holland II','Steven Adams','Alperen Sengun','Alex Caruso',"De'Andre Hunter",'Precious Achiuwa','Kingston Flemings','Cade Cunningham'}
G={'A':['Charlotte Hornets @ Atlanta Hawks','Orlando Magic @ Brooklyn Nets','Indiana Pacers @ Cleveland Cavaliers'],
   'B':['Toronto Raptors @ Detroit Pistons','Washington Wizards @ Chicago Bulls','New Orleans Pelicans @ Oklahoma City Thunder'],
   'C':['Phoenix Suns @ Utah Jazz','Houston Rockets @ Denver Nuggets','Sacramento Kings @ Los Angeles Lakers']}
def ok(c):
    return (c['status']=='active' and c['ask']>=0.75 and c['hit_prob']>=0.75 and c['gap']<0.08 and c['ask']-c['bid']<=0.06
            and c['player'] not in AVOID and not c['inj'] and c['core'] is not False and c['ask']<=0.97)
TARGET=float(sys.argv[1]) if len(sys.argv)>1 else 90
res={}
for T,games in G.items():
    el=[c for c in C if c['game'] in games and ok(c)]
    el.sort(key=lambda c: math.log(c['hit_prob'])/math.log(c['ask']))
    chosen=[];pl=set();post=1;pj=1
    for c in el:
        if c['player'] in pl: continue
        if post>=TARGET: break
        chosen.append(c);pl.add(c['player']);post/=c['ask'];pj*=c['hit_prob']
    allpost=1
    seen=set()
    for c in el:
        if c['player'] not in seen: seen.add(c['player']); allpost/=c['ask']
    print(T,'eligible',len(el),'players',len(seen),'max posted (1/player best-eff)',round(allpost,1),'chosen',len(chosen),'posted',round(post,1),'mkt',f'{1/post:.4f}','model',f'{pj:.4f}')
    for c in chosen: print('   ',c['game'][:22],c['who'],c['strike'],c['ask'],round(c['hit_prob'],3),'blow' if c['blowout_high'] else '')
    res[T]=chosen
json.dump(res,open('chosen.json','w'),default=str)
