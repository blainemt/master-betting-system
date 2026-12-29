import json,math,sys,collections,re,unicodedata,os
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting/research/dabble_tracking/board'); import slip_estimator as se
import opt
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
D=Path('/workspace/master-betting/research/dabble_tracking')
FETCH_START='2026-12-09T13:46:45-08:00'; FETCH_END='2026-12-09T13:46:48-08:00'
OLD='2026-12-09_dabble16_1216'
d=json.load(open('pick_1209.json')); pool=d['pool']; LT={o['leg_type']:o for o in json.load(open('legtype_cum.json'))} if os.path.exists('legtype_cum.json') else {}
if not LT: LT={o['leg_type']:o for o in json.load(open('/workspace/master-betting/research/dabble_tracking/builders/2026-12-09_dabble/legtype_cum.json'))}
strict=[x for x in pool if not x.get('skipped_gap')]
S=opt.solve(strict)
used={x['player'] for x in S}; slots={(x['team'],x['stat']) for x in S}
def tsk(x): return (x['team'],x['stat'])
# backups: next-best strict candidate in the same team-stat slot for the legs most likely to need a swap
want=[('Jonas Siegenthaler',None),('Dmitry Orlov',None),('William Nylander',None),('Will Smith',None)]
alts=[]
for nm,_ in want:
    leg=next(x for x in S if x['player']==nm)
    r=[x for x in sorted(strict,key=lambda x:(-x['rank_p'],-x['p_est'])) if tsk(x)==tsk(leg) and x['player'] not in used|{a['player'] for a in alts}]
    # prefer a backup not itself an unverified points-less-0.5 (verified-side fallback) unless nothing else
    r2=[x for x in r if not x['pts05_less'] or nm=='Dmitry Orlov'] or r
    a=dict(r2[0]); a['replaces']=[nm]; alts.append(a)
LBL={'points':'points','shots':'shots on goal','assists':'assists'}
QT=FETCH_END
def leg(x):
    m,k,c=se.leg_multiplier(x['dabble_decimal']); fl=['feed-only, unverified']
    if x['pts05_less']: fl.append('NHL points Less 0.5: unverified and likely missing in app; ranked -10 pts; use backup if absent')
    g=round((x['model_p']-x['novig'])*100,1) if x['model_p'] is not None else None
    if x['flag10']: fl.append(f"model/market gap >10 pts ({x['gap_check']}); kept because the TOI drop is in the model's direction (explained: recent TOI is lower, model leans {'under' if x['side']=='under' else 'over'} more than market)")
    updt=datetime.fromisoformat(x['updated'].replace('Z','+00:00')).astimezone(PT)
    return dict(player=x['player'],team=x['team'],league='nhl',stat=x['stat'],dabble_raw_type=x['raw_type'],market='PROP:player_'+x['stat'],stat_label=LBL[x['raw_type']],line=x['line'],side='less' if x['side']=='under' else 'more',selection=x['side'],period='full_game',
        game=x['game'],short=x['short'],event_id=x['espn_event'],start_pt=x['start_pt'],start_utc=x['start_utc'],start_ts=x['start_ts'],
        p_est=x['p_est'],blend_p=x['p_est'],p_basis='blend',probability_label='cal_blend_v1 (model + Dabble no-vig; params live=false)',model_p=x['model_p'],model_src=x['model_src'],market_novig_p=x['novig'],market_source='Dabble public feed no-vig (no Kalshi/book player-prop price; Odds API unavailable)',
        gap_model_minus_market_pts=g,dabble_decimal_at_delivery=x['dabble_decimal'],dabble_opp_decimal_at_delivery=x['opp_decimal'],est_multiplier=m,multiplier_tag=k,multiplier_confidence=c,
        app_availability='feed-only, unverified in app',app_offer_verified=False,injury_at_delivery=x['injury'],participation=x['part'],role=x['role'],flags=fl,
        dabble_board=dict(fixture_id=x['fixture_id'],market_id=x['market_id'],selection_id=x['selection_id'],price_id=x['price_id']),
        price_last_changed=x['updated'],price_last_changed_pt=updt.strftime('%Y-%m-%d %-I:%M:%S %p PT'),quote_ts=QT)
legs=sorted([leg(x) for x in S],key=lambda l:(l['start_ts'],l['short'],l['team'],l['stat']))
alt_legs=[]
for a in alts: l=leg(a); l['replaces']=a['replaces']; alt_legs.append(l)
old=json.load(open(D/'slips'/(OLD+'.json')))
def key(l): return (l['player'],l['stat'],l['side'],l['line'])
ok={key(l):l for l in old['legs']}; nk={key(l):l for l in legs}
out_legs=[l for k,l in ok.items() if k not in nk]; in_legs=[l for k,l in nk.items() if k not in ok]
def t(l): return f"{l['player']} ({l['team']}) {l['stat_label']} {l['side'].title()} {l['line']:g} {l['p_est']*100:.0f}%"
est=se.estimate_slip([l['est_multiplier'] for l in legs]); j=math.prod(l['p_est'] for l in legs); jold=math.prod(l['p_est'] for l in old['legs'])
# old slip re-priced on the fresh feed
allk={(x['player'],x['raw_type'],x['line'],x['side']):x for x in pool}
jold_now=math.prod(allk[(l['player'],l['dabble_raw_type'],l['line'],l['selection'])]['p_est'] for l in old['legs'])
types=collections.Counter(f"nhl {l['stat']} {l['side']} {l['line']:g}" for l in legs)
LTK={'shots_on_goal':'shots_on_goal'}
check=[]
for tkey,n in types.items():
    k2=tkey; o=LT.get(k2)
    check.append(dict(leg_type=tkey,legs_today=n,**({k:o[k] for k in ('graded','observed','mean_p_est','z','flagged')} if o else dict(graded=0,observed=None,mean_p_est=None,z=None,flagged=False))))
# feed timestamps
raw=json.load(open('raw_nhl.json'))['data']
fx=[]
for e in raw:
    ups=[p['updated'] for p in e['prices']]
    fx.append(dict(game=e['name'],start=e['advertisedStart'],fixture_updated=e['updated'],prices=len(ups),price_min_updated=min(ups),price_max_updated=max(ups)))
def topt(s): return datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(PT).strftime('%-I:%M:%S %p PT')
for f in fx: f['price_max_updated_pt']=topt(f['price_max_updated']); f['price_min_updated_pt']=topt(f['price_min_updated'])
# diagnostic list review
def nrm(s):
    s=''.join(ch for ch in unicodedata.normalize('NFKD',s or '') if not unicodedata.combining(ch)); return ' '.join(re.sub(r"[.'’-]"," ",s.lower()).split())
dr=[]
seen=set()
for f in ('props50_nhl_2026-12-09.md','all100_nhl_2026-12-09.md'):
    for line in open('/workspace/master-betting/data/lists/diagnostic/'+f):
        m=re.match(r'\| \d+ \| (.+?) · .+? \| (.+?) \| (Points|Shots On Goal|Assists) \| (under|over) ([\d.]+) \| (\w+) \| ([\d.]+)%',line)
        if not m: continue
        game,pl,mk,sd,ln,venue,mp=m.groups(); k=(pl,mk,sd,ln)
        if k in seen: continue
        seen.add(k)
        rt={'Points':'points','Shots On Goal':'shots','Assists':'assists'}[mk]
        x=next((y for y in pool if nrm(y['player'])==nrm(pl) and y['raw_type']==rt and y['side']==sd and float(y['line'])==float(ln)),None)
        row=dict(player=pl,market=mk,side=sd,line=float(ln),venue=venue,diag_model_pct=float(mp))
        if venue!='Dabble': row.update(status='not a Dabble row (Kalshi venue)'); dr.append(row); continue
        if not x: row.update(status='not in eligible pool (not on current feed at that side/line or filtered)'); dr.append(row); continue
        row.update(feed_decimal=x['dabble_decimal'],model_p=x['model_p'],market_novig_p=x['novig'],blend_p=x['p_est'],gap_pts=round((x['model_p']-x['novig'])*100,1))
        inS=next((l for l in legs if key(l)==(x['player'],x['stat'],'less' if x['side']=='under' else 'more',x['line'])),None)
        if inS: row['status']='ON SLIP'
        elif x.get('skipped_gap'):
            row['status']=f"rejected: model/market gap {row['gap_pts']:+.1f} pts, TOI does not explain it ({(x.get('role') or {}).get('last5_toi')} last5 vs {(x.get('role') or {}).get('season_toi')} season)" if not x.get('gap_explained') else f"rejected: gap {row['gap_pts']:+.1f} pts and model is against the side"
        elif x['player'] in used: row['status']='rejected: player already on slip in another stat (one leg per player)'
        else:
            occ=next((l for l in legs if (l['team'],l['stat'])==tsk(x)),None)
            row['status']=f"rejected: team-stat cap, {x['team']} {x['stat']} slot held by {occ['player']} ({occ['p_est']*100:.0f}% vs this {x['p_est']*100:.0f}% blend{'; this leg is an unverified points Less 0.5, ranked -10' if x['pts05_less'] else ''})" if occ else 'rejected: not selected (slot unused)'
        dr.append(row)
sid=f"2026-12-09_dabble16_{now:%H%M}"
changes=[f"OUT {t(a)}" for a in out_legs]+[f"IN {t(b)}" for b in in_legs]
slip=dict(slip_id=sid,date='2026-12-09',title='Dec 9 Dabble 16 (3-game NHL-only slate; feed-only, unverified in app)',size=16,mode='hedge',cohort='delivered',sport='nhl',speculative=True,placed_status='NOT placed',delivered_at=now.isoformat(),
  board_fetched_at=FETCH_END,board_fetch_started_at=FETCH_START,board_source='api.dabble.com public feed (builders copy /tmp/dab1346; repo builder caches untouched)',
  joint_p_est_independent=round(j,7),joint_p_old_1216_at_1216_quotes=round(jold,7),joint_p_old_1216_repriced_on_fresh_feed=round(jold_now,7),estimate=est,legs_ge80_model=sum((l['model_p'] or 0)>=0.8 for l in legs),legs_ge80_p_est=sum(l['p_est']>=0.8 for l in legs),earliest_start_pt=legs[0]['start_pt'],
  leg_type_check=dict(rule='flag for cap (max 4 legs) only if n>=30 graded and observed more than 1.5 SE below mean p_est',scope='delivered non-superseded slips Nov 28..Dec 8 (builders/2026-12-09_dabble/legtype_cum.json)',today=check,flagged=[c['leg_type'] for c in check if c['flagged']],cap_applied=False),
  concentration_note='All 16 legs are NHL props from 3 games (6 teams): treat this slip as ONE correlated bet, not 16 independent ones. No NBA/NFL/CFB games today.',
  alternates=alt_legs,excluded_counts=d['excluded'],games=list(dict.fromkeys(l['game'] for l in legs)),legs=legs,
  feed_timestamps=dict(fetch_started=FETCH_START,fetch_finished=FETCH_END,per_fixture=fx,note='price_last_changed is the feed price record `updated` field; freshness judged from these and the fetch time, not file mtimes'),
  diagnostic_list_review=dr,
  limitations=['Slate is 3 NHL games; app rule 1 leg per team per stat leaves 18 slots (6 teams x shots/points/assists), so 16 legs forces 4 weak assists-More legs; no points/shots swap can replace an assists leg.',
   'No leg verified in app; every leg feed-only, unverified. Multipliers are feed-inferred (log-linear fit), shields bracketed.',
   'Goals, saves and blocked shots excluded (UNMODELED / no app evidence for NHL sides; goals Less excluded by standing orders). NHL assists Less 0.5 excluded by type.',
   'cal_blend_v1 live=false; applied by formula as on Dec 8. NHL assists model is assist_model.py (shrunk Poisson/zero-rate), not the production pmf.',
   'Blaine Dec 8 rule applied: legs with |model-market| > 10 pts are kept only if TOI explains the gap in the model\'s favor. 1216 had overridden this for Jack Hughes and Kempe assists (model below market, unexplained); this rebuild does not.'],
  supersedes=OLD,provenance_label='provenance: blend not live',
  revision_note=f"{now:%-I:%M %p} PT rebuild from a fresh feed fetched 1:46 PM PT after the request to replace weak assists legs. "+'; '.join(changes),changes_from_1216=changes)
(D/'slips'/(sid+'.json')).write_text(json.dumps(slip,indent=1)+'\n')
def fmt(l): return f"- {l['player']} ({l['team']}) — {l['stat_label']} {l['side'].title()} {l['line']:g} · est {l['p_est']*100:.0f}% (model {l['model_p']*100:.0f}% vs market {l['market_novig_p']*100:.0f}%, gap {l['gap_model_minus_market_pts']:+.1f}) · est {l['est_multiplier']}x {l['multiplier_tag']} · price changed {l['price_last_changed_pt'].split(' ',1)[1]} · "+' | '.join(l['flags'])
M=[f'# Dabble 16 — Wed Dec 9 2026 ({now:%-I:%M %p} PT rebuild of 1216)','provenance: blend not live',f"Not placed. 3-game NHL-only slate. Earliest start {legs[0]['start_pt']}. Legs at/above 80% model: {slip['legs_ge80_model']}. Joint (independent) {j:.4%} (1216 was {jold:.4%} at its 12:15 PM quotes, {jold_now:.4%} re-priced on this feed); treat as one correlated bet. Est payout ~{est['estimate']:,.0f}x all-hit (bracket up to {est['high']:,.0f}x).",
 f'Ranked on cal_blend_v1 (model + Dabble no-vig). Feed fetched 1:46:45–1:46:48 PM PT (quote_ts on every leg); every leg shows its price_last_changed.','',
 'Superseded 1216 legs: '+'; '.join(changes),'']
g=None
for l in legs:
    if l['game']!=g: g=l['game']; M+=['',f"**{l['short']} · {l['start_pt']}**"]
    M.append(fmt(l))
M+=['','Backups (all on the fresh feed):']+[fmt(a)+f" · {a['short']} {a['start_pt']} · replaces {', '.join(a['replaces'])}" for a in alt_legs]
M+=['','Leg-type check (cumulative, delivered non-superseded slips):']+[f"- {c['leg_type']} ({c['legs_today']} today): n={c['graded']}, observed {c['observed']}, mean est {c['mean_p_est']}, z={c['z']}, flagged {'yes' if c['flagged'] else 'no'}" for c in check]
M+=['','Feed price update times (PT): '+'; '.join(f"{f['game']}: {f['price_min_updated_pt']} to {f['price_max_updated_pt']}" for f in fx)]
M+=['','Note: all 16 legs are NHL props from 3 games — one correlated bet.','Excluded: '+', '.join(f'{k} {v}' for k,v in d['excluded'].items())]
(D/'slips'/(sid+'.md')).write_text('\n'.join(M)+'\n')
json.dump(dict(sid=sid,legs=[l['player'] for l in legs],changes=changes,joint=j,jold=jold,jold_now=jold_now,est=est,diag=dr,fx=fx),open('result.json','w'),indent=1)
print(sid); print('\n'.join(M)); print(json.dumps(changes,indent=0)); print(j,jold,jold_now)
