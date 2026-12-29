import json,math,collections
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
import importlib.util,sys
src=open('pick2.py').read().split("keep.sort(")[0]
exec(src)   # rebuilds `keep` with screens (prints stats)
keep.sort(key=lambda x:-x['p_est'])
CAP=2
def tsk(x): return (x['league'],x['team'],x['stat'])
slips=[];used=set()
for s in range(2):
    pick=[];cnt=collections.Counter();pl=set();gc=collections.Counter()
    for x in keep:
        if len(pick)==16: break
        if x['player'] in pl or x['player'] in used or cnt[tsk(x)]>=CAP or gc[(x['short'],x['stat'])]>=3: continue
        pick.append(x);cnt[tsk(x)]+=1;pl.add(x['player']);gc[(x['short'],x['stat'])]+=1
    used|=pl; slips.append(pick)
def order(p): return sorted(p,key=lambda x:({'nhl':0,'nba':1,'nfl':2}[x['league']],x['start_ts'],x['short'],x['player']))
SN={'shots':'shots on goal','points':'points','assists':'assists','three-made':'3-pointers made','assists_points':'points+assists','assists_rebounds':'rebounds+assists','rebounds':'rebounds','points_rebounds':'points+rebounds','assists_points_rebounds':'points+rebounds+assists'}
def line(x):
    g=x['short'].replace(' VS ',' @ ')
    return f"{x['player']} ({x['team']}) {SN.get(x['raw_type'],x['raw_type'])} {'More' if x['side']=='over' else 'Less'} {x['line']:g} · {g}, {x['start_pt']}"
for tag,pick in zip('AB',slips):
    legs=order(pick); j=math.prod(x['p_est'] for x in legs)
    sid=f"2026-12-11_dabble16_{now:%H%M}_{tag}"
    sl=dict(slip_id=sid,date='2026-12-11',title=f'Dec 11 Dabble 16 slip {tag} (NHL + NBA; feed-only, not verified in app)',size=16,mode='hedge',cohort='delivered_to_grok_bot',sport='nba+nhl',speculative=True,placed_status='NOT placed (Blaine enters Dabble himself)',board_fetched_at=now.isoformat(timespec='minutes')+' (api.dabble.com public feed)',joint_p_est_independent=j,earliest_start_pt='4:00 PM PT',
      legs=[dict(player=x['player'],team=x['team'],league=x['league'],game=x['game'],start_pt=x['start_pt'],stat=x['raw_type'],side='more' if x['side']=='over' else 'less',line=x['line'],p_est=x['p_est'],novig=x['novig'],model_p=x['model_p'],dabble_decimal=x['dabble_decimal'],injury=x['injury'],screen=x['screen'],espn_event=x['espn_event']) for x in legs],
      screens='FINDINGS.md role/minutes screen on NBA; NHL points shrunk halfway to 50%; no NHL D on points More; no cold-last5 More 0.5; points Less 0.5 dropped (app offering unverified)')
    json.dump(sl,open(f'../../slips/{sid}.json','w'),indent=1,default=str)
    M=[f'# Dabble 16 slip {tag} — Fri Dec 11 2026 (built {now:%-I:%M %p} PT) — NOT placed',f'Feed-only (api.dabble.com), ESPN injuries checked {now:%-I:%M %p} PT; none of the legs on the ESPN report. Joint (independent) {j*100:.4f}%.','']
    last=None
    for x in legs:
        M.append(f"- {line(x)} · est {x['p_est']*100:.1f}% (no-vig {x['novig']*100:.1f}%, dec {x['dabble_decimal']})")
    open(f'../../slips/{sid}.md','w').write('\n'.join(M)+'\n')
    print(sid,'joint %.5f'%j,'min p',min(x['p_est'] for x in legs))
    for x in legs: print('  ',line(x),'| p %.3f'%x['p_est'],x['screen'][:1])
