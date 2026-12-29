"""Write/replace the 'Floor-test grid status' section at the end of research/slate_planner/2026-12-08.md from placed_*.json + cells_blocked.json."""
import json,glob,datetime,re
from zoneinfo import ZoneInfo
R='/workspace/master-betting'; MD=R+'/research/slate_planner/2026-12-08.md'
filled={}
for f in sorted(glob.glob(R+'/research/live_snipe/dec08_hp/placed_*.json')):
    p=json.load(open(f))
    if p['tag']=='QDa': continue
    k=(int(p['target_multiple']),int(round(p['model_floor']*100)))
    filled.setdefault(k,[]).append(p)
blocked=json.load(open(R+'/research/live_snipe/dec08_hp/cells_blocked.json'))
now=datetime.datetime.now(ZoneInfo('America/Los_Angeles')).strftime('%Y-%m-%d %I:%M %p PT')
out=[f"\n## Floor-test grid status (Bet Placer, updated {now})\n","Grid: targets 50/100/250/500/1000x x floors 70/75/80/85% (750x is not part of it). QDa (2-leg 1.35x) counts for no cell. Floor gates: NBA/NHL on p_adj (floor_rule=p_adj_ge_floor); CBB on cal_use (floor_rule=cal_use_ge_floor). Dec 3 fills were written as floor_rule=cal_ge_floor; only GAa, HCa and QDa are clean on cal_use (see research/live_snipe/dec08_hp/floor_rule_label_note.md). CBB cal_use=min(ask,p_cal_regular) for ML and min(ask,p_cal_regular)-0.02 for spread/total on new builds. Rule: place only if posted >= 80% of target, quote >= 40% of posted, all-in >= 70% of target.\n","| Cell (target/floor) | Status | Detail |","|---|---|---|"]
for T in (50,100,250,500,1000):
    for F in (70,75,80,85):
        if (T,F) in filled:
            d='; '.join(f"{p['tag']} {p['order_id'][:13]} {len(p['legs'])} legs, ${p['stake_allin']}, {p['filled_allin_mult']}x (posted {p.get('posted_mult')}), pays ${p['contracts']}" for p in filled[(T,F)])
            best=max(p['filled_allin_mult'] for p in filled[(T,F)])
            st='FILLED' + (' (short of target)' if best<0.8*T else '')
            if best<0.7*T:
                b=blocked.get(f"{T}/{F}",{}); out.append(f"| {T}x/{F}% | UNDER-TARGET fill, cell NOT counted | "+'; '.join(f"{p['tag']} {p['order_id'][:13]} {len(p['legs'])} legs, ${p['stake_allin']}, {p['filled_allin_mult']}x (posted {p.get('posted_mult')}, {100*p['filled_allin_mult']/T:.0f}% of target), pays ${p['contracts']}" for p in filled[(T,F)])+f"; open-cell best posted now {b.get('best_posted','n/a')}x: {b.get('reason','')} |"); continue
            if F==85 and any(any('KXNHLPTS' in str(l.get('ticker')) and l.get('side')=='no' and float(l.get('side_ask') or l['ask'])>=0.90 for l in p['legs']) for p in filled[(T,F)]): st='FILLED but outside NHL 0.90 rule (count separately)'
            out.append(f"| {T}x/{F}% | {st} | {d} |")
        else:
            b=blocked.get(f"{T}/{F}",{})
            out.append(f"| {T}x/{F}% | BLOCKED | best posted {b.get('best_posted','n/a')}x; {b.get('reason','not yet attempted')} |")
txt=open(MD).read()
txt=re.sub(r"\n## Floor-test grid status.*",'',txt,flags=re.S).rstrip('\n')+'\n'+'\n'.join(out)+'\n'
open(MD,'w').write(txt); print('\n'.join(out))
