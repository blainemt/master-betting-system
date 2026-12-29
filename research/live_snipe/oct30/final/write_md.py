import json,math
r=json.load(open('final.json'))
def pb(ps):
    d=[1.0]
    for p in ps:
        n=[0.0]*(len(d)+1)
        for k,v in enumerate(d): n[k]+=v*(1-p); n[k+1]+=v*p
        d=n
    return d
SN={'threes':'threes','points':'points','points_rebounds_assists':'PRA','assists':'assists','rebounds':'rebounds'}
fl=r['flex']['picks'][:5]+[dict(player='Tari Eason',game='HOU@DAL',start_pt='5:00 PM PT',pick='Less',line=1.5,stat='threes',cal=0.681)]
d=pb([p['cal'] for p in fl])
# DK alt: swap KAT (Day-To-Day, fails injury gate) -> Maxey YES 2+ ast (94.2% @ 94c live)
alt=[l for l in r['dk_alt']['legs'] if l['player']!='Karl-Anthony Towns']
alt.insert(1,dict(player='Tyrese Maxey',game='NY@PHI',start_pt='4:30 PM PT',side='yes',leg='2+ Assists',model=0.9423,price_now=0.94))
am=1/math.prod(l['price_now'] for l in alt); ap=math.prod(l['model'] for l in alt)
reg=r['dk_regular']['legs']; px=[l['no_ask'] or l['book_nv'] for l in reg]; rm=1/math.prod(px); rp=math.prod(l['cal'] for l in reg)
s2=r['slip2']['picks']; s2=s2[:7]+[dict(player='Jarace Walker',game='IND@MIA',start_pt='5:00 PM PT',pick='Less',line=18.5,stat='points_rebounds_assists',cal=0.634,note='line moved 17.5→18.5 (easier Less); score shown is the 17.5 value, floor')]+s2[7:19]
for i,p in enumerate(s2): p['rank']=i+1
L=[]
L.append('# Oct 30 FINAL — what to place (built %s UTC; Dabble board 2:08–2:09 PM PT; injury sweep 2:05 PM PT; Kalshi live 2:14 PM PT)\n'%r['built_at'][:19])
L.append('Blaine places all of these himself; nothing here is placed by the bot. Model % = our calibrated score; hit chances treat legs as independent. Pregame only.\n')
L.append('## 1) PrizePicks 6-pick Flex — Protected Play, $22 (Dabble lines; confirm in PrizePicks)\n')
L.append('| # | Game | Start | Pick | Model |\n|---|---|---|---|---:|')
for i,p in enumerate(fl): L.append('| %d | %s | %s | %s %s %s %s%s | %.1f%% |'%(i+1,p['game'],p['start_pt'],p['player'],p['pick'],p['line'],SN[p['stat']],' **(enter first, locks 3:00 PM PT)**' if p['game']=='NJ@VGK' else '',p['cal']*100))
L.append('\nBackup for Eason if PrizePicks lacks it: LeBron James Less 1.5 threes (65.7%%). P(6/6) %.1f%% → $550; P(5/6) %.1f%% → $44; P(4/6) %.1f%% → $8.80.\n'%(d[6]*100,d[5]*100,d[4]*100))
L.append('## 2a) DraftKings Predictions — higher-paying alt parlay, $2.50 (≈10x option, re-quoted live)\n')
L.append('| Game | Start | DK leg | Model | Price |\n|---|---|---|---:|---:|')
for l in alt:
    leg=('%s No on %d+ %s'%(l['player'],l['k'],l['stat'])) if l['side']=='no' else '%s Yes on %s'%(l['player'],l['leg'])
    L.append('| %s | %s | %s | %.1f%% | %d¢ |'%(l['game'],l['start_pt'],leg,l['model']*100,round(l['price_now']*100)))
L.append('\nKalshi-equivalent multiplier %.2fx → $2.50 pays ~$%.2f; Model hit %.1f%%. KAT No 5+ threes swapped out (KAT now Day-To-Day → fails injury gate) for Maxey Yes 2+ assists. Overlap: Trae, Barnes, Randle, VanVleet, Bridges, Dosunmu are also in placed Kalshi combos (5x / 213x / 455x) — one hot-shooting night hits several bets.\n'%(am,2.5*am,ap*100))
L.append('## 2b) DraftKings Predictions — mispriced regular lines, $2.50\n')
L.append('| Game | Start | DK leg | Model | Book no-vig | Kalshi NO ask |\n|---|---|---|---:|---:|---:|')
for l in reg: L.append('| %s | %s | %s No on %d+ %s (Under %s) | %.1f%% | %.1f%% | %s |'%(l['game'],l['start_pt'],l['player'],l['k'],l['stat'],l['line'],l['cal']*100,l['book_nv']*100,('%d¢'%round(l['no_ask']*100)) if l['no_ask'] else 'no market'))
L.append('\nEst. multiplier ~%.1fx (Kalshi asks, book no-vig where no Kalshi market) → $2.50 pays ~$%.0f; Model hit %.1f%%. Giannis IS playing tonight (IND@MIA, not on injury report). KAT Under 1.5 threes dropped (Day-To-Day) → Derrick White Under 5.5 assists.\n'%(rm,2.5*rm,rp*100))
for k,s in (('Dabble slip 1',r['slip1']['picks']),('Dabble slip 2',s2)):
    L.append('## 3) %s — 16 legs (fill 1–16; 17–20 are backups in order)\n'%k)
    L.append('| # | Game | Start | Pick | Model |\n|---|---|---|---|---:|')
    for p in s: L.append('| %d | %s | %s | %s %s %s %s%s | %.1f%% |'%(p['rank'],p['game'],p['start_pt'],p['player'],p['pick'],p['line'],SN[p['stat']],' **NJ@VGK – enter first (3:00 PM PT)**' if p['game']=='NJ@VGK' else '',p['cal']*100))
    L.append('\nP(16/16) %.3f%%. No NHL SOG unders.\n'%(math.prod(p['cal'] for p in s[:16])*100))
L.append('## Changes from this morning\n- Horford Less 1.5 threes gone from Dabble → Flex uses Tari Eason Less 1.5 threes; slip 1 moves Queta up, adds Amen Thompson Less 5.5 assists.\n- KAT now Day-To-Day → removed from DK alt and DK regular parlays (Maxey Yes 2+ ast / Derrick White Under 5.5 ast in).\n- Jarace Walker PRA 17.5→18.5 (Less easier): kept in slip 2 at #8.\n- Sasser threes gone (was a backup). Live Kalshi prices moved: alt parlay ≈8.5x vs 9.75x this morning.\n')
open('../SLIPS_2026-10-30_final.md','w').write('\n'.join(L))
print('\n'.join(L))
