"""Dabble inventory, placement classification and automatic box-score grading."""
import os, glob, re, collections, datetime as dt
from pm_common import *
from pm_sports import find_player

ALIASES={
 'shots':'shots_on_goal','sog':'shots_on_goal','three_made':'threes','3pm':'threes','3pt':'threes',
 'pra':'points_rebounds_assists','pts':'points','reb':'rebounds','ast':'assists',
 'assists_points':'points_assists','assists_rebounds':'rebounds_assists',
 'anytime_touchdown':'anytime_td','rushing_touchdowns':'rush_tds','receiving_touchdowns':'rec_tds',
 'passing_touchdowns':'pass_tds','receiving_yards':'reception_yds','rushing_yards':'rush_yds','passing_yards':'pass_yds'}

def market(x):
    s=str(x or '').strip().lower().removeprefix('prop:').removeprefix('player_')
    s=re.sub(r'[\s-]+','_',s)
    return ALIASES.get(s,s)

def dside(x):
    s=str(x or '').lower()
    return {'less':'less','under':'less','no':'less','more':'more','over':'more','yes':'more'}.get(s,s)

def archived():
    """Archived per-slip grades, keyed by slip and exact contract."""
    out={}
    def put(sid,r,src):
        player=r.get('player');mk=market(r.get('market') or r.get('stat'))
        side=dside(r.get('side'));line=num(r.get('line'))
        res=str(r.get('result') or '').lower()
        res={'win':'hit','won':'hit','loss':'miss','lost':'miss','lose':'miss'}.get(res,res)
        if res not in ('hit','miss','void','push'):return
        k=(sid,norm(player),mk,side,line)
        out[k]=dict(result=res,actual=num(r.get('actual')),source=src,event_id=r.get('event_id'),
                    minutes=num(r.get('minutes')),reason=r.get('reason'))
    for f in sorted(glob.glob(ROOT+'research/dabble_tracking/builders/**/dabble_ledger.csv',recursive=True)):
        for r in read_csv(f):put(r.get('slip_id'),r,rel(f))
    for f in sorted(glob.glob(ROOT+'research/dabble_tracking/reconciliations/*.json')):
        d=read_json(f,{}) or {}
        slips=d.get('slips') or {}
        if isinstance(slips,dict):
            for sid,s in slips.items():
                if not isinstance(s,dict):continue
                for field in ('legs','graded_legs','results','picks'):
                    for r in s.get(field) or []:
                        if isinstance(r,dict):put(sid,r,rel(f))
    return out

def game_match(g,text,tm=None):
    teams=[g.get('away') or {},g.get('home') or {}]
    if isinstance(text,str) and text:
        parts=re.split(r'\s*(?:@|\bvs\.?\b|\bat\b)\s*',text,flags=re.I)
        if len(parts)==2:
            def one(part,t):
                n=norm(part)
                if not n:return False
                if part.strip().upper() in team_variants(t.get('abbrev')):return True
                return n in {norm(t.get(k)) for k in ('name','short','location','nickname','abbrev') if t.get(k)}
            return (one(parts[0],teams[0]) and one(parts[1],teams[1])) or (one(parts[0],teams[1]) and one(parts[1],teams[0]))
    if tm:
        return any(str(tm).upper() in team_variants(t.get('abbrev')) or norm(tm)==norm(t.get('name')) for t in teams)
    return False

def classify(d,sid,entries,results):
    es=entries.get(sid,[])
    if es:return 'real','live_tracker/dabble_entries.json or archived entry registry'
    if sid in results:return 'real','results_ledger.csv'
    ps=str(d.get('placed_status') or '')
    if d.get('placed') is True or d.get('entered_by_blaine') is True:
        return 'real','slip explicitly marked placed'
    if ps.lower().startswith('placed'):
        if ps in ('placed_recorded','placed_confirmed_in_chat_notes'):
            return 'real',ps
        return 'reported_real',ps
    if d.get('placed') is False or ps.upper().startswith('NOT PLACED'):
        return 'paper',ps or 'placed=false'
    if d.get('delivered') is True or ps.startswith('delivered') or 'delivered' in str(d.get('status') or ''):
        return 'unknown_delivered','delivered; placement not recorded'
    return 'paper','no placement recorded'

def absence_evidence(sp,sport,eid,player):
    """Only void an absent player when ESPN explicitly lists that player as Out."""
    from pm_sports import ESPN,SPORTS
    import hashlib,time
    sport={'cfb':'ncaaf','cbb':'ncaab'}.get(sport,sport)
    if sport not in SPORTS:return None
    cp=CACHE+'absence/'+hashlib.sha1(f'{sport}:{eid}:{norm(player)}'.encode()).hexdigest()[:24]+'.json'
    c=read_json(cp)
    if c and (c.get('evidence') or time.time()-c.get('fetched',0)<21600 or not sp.online):
        return c.get('evidence')
    url=f'{ESPN}{SPORTS[sport]}/summary?event={eid}'
    d=sp._http(url)
    if d is None:return None
    evidence=None
    for group in d.get('injuries') or []:
        for inj in group.get('injuries') or []:
            ath=inj.get('athlete') or {}
            name=ath.get('displayName') or ath.get('fullName')
            if norm(name)==norm(player) and str(inj.get('status') or '').lower() in ('out','injured reserve','suspension'):
                when=ptdate(inj.get('date'))
                header=d.get('header') or {}
                comps=header.get('competitions') or []
                game_day=ptdate(comps[0].get('date')) if comps else None
                # Ignore injury records dated well after the game.
                if when and game_day and when<=game_day:
                    evidence=dict(didNotPlay=True,reason=f"ESPN injury status: {inj.get('status')}",source=url)
    write_json(cp,dict(fetched=time.time(),evidence=evidence))
    return evidence

def load(sp,asof=None):
    files=sorted(glob.glob(ROOT+'research/dabble_tracking/slips/*.json'))
    # Discover additional slip directories only by explicit slip manifests.
    entries=collections.defaultdict(list)
    registry={}
    for f in sorted(glob.glob(LA+'dabble_entries/*.json'))+[ROOT+'research/live_tracker/dabble_entries.json']:
        d=read_json(f,{}) or {}
        for e in d.get('entries') or []:
            e=dict(e);e['date']=e.get('date') or d.get('date')
            registry[str(e.get('id'))]=e
    for e in registry.values():
        if e.get('slip'):
            sid=os.path.basename(str(e['slip'])).removesuffix('.json')
            entries[sid].append(e)
    results=read_csv('research/dabble_tracking/results_ledger.csv')
    res_by_id={r['entry_id']:r for r in results}
    res_by_slip=collections.defaultdict(list)
    for r in results:
        sid=r['entry_id']
        e=registry.get(sid)
        if e and e.get('slip'):sid=os.path.basename(e['slip']).removesuffix('.json')
        res_by_slip[sid].append(r)
    picks=collections.defaultdict(dict)
    for r in read_jsonl('research/dabble_tracking/picks_log.jsonl'):
        picks[r.get('slip_id')][int(r.get('leg') or len(picks[r.get('slip_id')])+1)]=r
    old=archived()
    previous=read_json(LA+'dabble_audit.json',{}) or {}
    prev={}
    for s in previous.get('slips') or []:
        for l in s.get('legs') or []:
            if l.get('result') in ('hit','miss','void','push'):
                prev[(s['slip_id'],l.get('key'))]=l

    slips=[]
    for f in files:
        d=read_json(f)
        if isinstance(d,dict):slips.append((os.path.basename(f)[:-5],d,rel(f)))
    known={s[0] for s in slips}
    # Entry registries or pick logs can contain a slip whose manifest is absent.
    for sid in sorted((set(picks)|set(entries)|set(res_by_slip))-known):
        if sid in picks:
            ls=[picks[sid][i] for i in sorted(picks[sid])]
            slips.append((sid,dict(date=sid[:10],legs=ls), 'research/dabble_tracking/picks_log.jsonl'))
    superseded=set()
    for sid,d,_ in slips:
        v=d.get('supersedes')
        if isinstance(v,str):superseded.add(v)
        elif isinstance(v,list):superseded.update(x for x in v if isinstance(x,str))

    normalized=[]
    pairs=set()
    for sid,d,src in slips:
        date=first(d.get('date'),d.get('slate_date'),sid[:10] if re.match(r'\d{4}-\d{2}-\d{2}',sid) else None)
        if isinstance(date,str):date=date[:10]
        if asof and date and date>asof:continue
        placement,evidence=classify(d,sid,entries,res_by_slip)
        ls=[]
        for i,r in enumerate(d.get('legs') or [],1):
            if not isinstance(r,dict):continue
            pk=picks.get(sid,{}).get(i,{})
            player=first(r.get('player'),r.get('pl'))
            if pk and norm(pk.get('player'))!=norm(player):pk={}
            sport=sport_norm(first(r.get('league'),r.get('sport'),r.get('lg'),pk.get('sport')))
            mk=market(first(r.get('market'),r.get('stat'),pk.get('market')))
            side=dside(first(r.get('side'),r.get('selection')))
            line=num(r.get('line'))
            start=first(r.get('start_utc'),r.get('espn_start_utc'),r.get('dabble_start_utc'),pk.get('start_utc'))
            gd=ptdate(start) if isinstance(start,str) and ts(start) else date
            eid=first(r.get('event_id'),r.get('espn_event'))
            if isinstance(eid,dict):eid=eid.get('id')
            eid=str(eid) if eid is not None and str(eid).isdigit() else None
            arch=old.get((sid,norm(player),mk,side,line))
            if not eid and arch and arch.get('event_id'):eid=str(arch['event_id'])
            pe=first(prob(r.get('p_est')),prob(pk.get('p_est')))
            model=first(prob(r.get('model_p')),prob(r.get('p')),prob(pk.get('model_p')))
            cal=first(pe,prob(r.get('cal_blend_p')),prob(r.get('blend_p')),prob(r.get('cal_platt_p')))
            dec=first(num(r.get('dabble_decimal_at_delivery')),num(r.get('dabble_decimal')),num(r.get('dec')),num(r.get('decimal')))
            oppdec=first(num(r.get('dabble_opp_decimal_at_delivery')),num(r.get('dabble_opp_decimal')),num(r.get('opp_decimal')),num(r.get('dabble_opposite_decimal')))
            marketp=first(prob(r.get('dabble_novig_p')),prob(r.get('market_novig_p')),prob(r.get('market_fair_p')),
                          prob(r.get('market_p')),prob(pk.get('market_novig_p')))
            # Dabble's offered decimal price is the closest analogue to an entry price.
            ask=1/dec if dec and dec>1 else None
            period=r.get('period') or 'full_game'
            key=f'{gd}|{sport}|{norm(player)}|{mk}|{side}|{line}|{period}'
            l=dict(platform='dabble',ticket=sid,tag=sid,date=date,game_date=gd,sport=sport,
                market=DABBLE_TO_K.get(mk,mk.upper()),stat=mk,prot_status='non-PROT',ticker=None,key=key,
                side='yes' if side=='more' else 'no' if side=='less' else side,dabble_side=side,
                player=player,team=first(r.get('team'),r.get('tm')),label=f'{player} {mk} {side} {line}',
                line=line,game=first(r.get('short'),r.get('game')),game_text=first(r.get('game'),r.get('short')),
                event_id=eid,period=period,tip=start,ask=ask,ask_source='1/dabble_decimal' if ask else None,
                opposite_ask=1/oppdec if oppdec and oppdec>1 else None,market_p=marketp,
                model_p=model,cal_use=cal,cal_source='p_est' if pe is not None else ('calibrated' if cal is not None else None),
                p_est=pe,has_model=model is not None,result='pending',actual=None,margin=None,
                minutes=None,l5_min=None,projected_minutes=first(num(r.get('proj_min')),num(r.get('projected_minutes'))),
                game_margin_abs=None,prior_cause_tags=[],context_flags=[],context={},placement=placement,
                wave=f'{date}|dabble',pinnacle_entry=prob(r.get('pinnacle_fair_p')))
            inj=first(r.get('injury_at_delivery'),r.get('injury'),r.get('inj'))
            if isinstance(inj,str):l['injury_at_entry']=inj
            l['_archived']=arch
            ls.append(l)
            if gd and gd<=today():
                if sport in ('nba','nhl','nfl','ncaaf','ncaab'):pairs.add((sport,gd))
                elif sport=='other':
                    pairs.update((s,gd) for s in ('nba','nhl'))
        normalized.append((sid,d,src,date,placement,evidence,ls))

    # Scoreboards identify games and provide final scores; fetch only dates in scope.
    sp.prefetch_scoreboards(pairs)
    boxpairs=set()
    for sid,d,src,date,placement,evidence,ls in normalized:
        for l in ls:
            gd=l['game_date']
            if not gd or gd>today():continue
            sports=[l['sport']] if l['sport']!='other' else ['nba','nhl']
            found=None
            for sport in sports:
                board=sp.scoreboard(sport,gd)
                if l['event_id']:
                    found=next((g for g in board if g['id']==l['event_id']),None)
                if not found:
                    ms=[g for g in board if game_match(g,l.get('game_text'),l.get('team'))]
                    if not ms and l.get('game')!=l.get('game_text'):
                        ms=[g for g in board if game_match(g,l.get('game'),l.get('team'))]
                    if len(ms)==1:found=ms[0]
                if found:
                    l['sport']=sport;l['event_id']=found['id'];l['_game']=found
                    break
            if l['event_id'] and l['sport']!='other':
                g=l.get('_game')
                if g is None or g.get('final'):boxpairs.add((l['sport'],l['event_id']))
    sp.prefetch_boxes(boxpairs)
    # Some early slips omit the game entirely. Locate the player in that day's final games.
    search=[]
    for sid,d,src,date,placement,evidence,ls in normalized:
        for l in ls:
            gd=l['game_date']
            if l['event_id'] or not gd or gd>today():continue
            sports=[l['sport']] if l['sport']!='other' else ['nba','nhl']
            days=[gd]
            if l.get('game_text'):
                base=dt.date.fromisoformat(gd)
                days += [(base+dt.timedelta(days=1)).isoformat(),(base-dt.timedelta(days=1)).isoformat()]
            for day in days:
                if day>today():continue
                for sport in sports:
                    for g in sp.scoreboard(sport,day):
                        if not g.get('final'):continue
                        if day!=gd and not game_match(g,l.get('game_text')):continue
                        search.append((l,sport,day,g))
    sp.prefetch_boxes((sport,g['id']) for l,sport,day,g in search)
    matches=collections.defaultdict(list)
    for l,sport,day,g in search:
        b=sp.box(sport,g['id'])
        if b and find_player(b,l['player'],l.get('team')):
            matches[id(l)].append((sport,day,g))
    for sid,d,src,date,placement,evidence,ls in normalized:
        for l in ls:
            ms=matches.get(id(l),[])
            if len(ms)==1:
                sport,day,g=ms[0]
                l['sport']=sport;l['event_id']=g['id'];l['_game']=g
                if day!=l['game_date']:l['game_date']=day


    participation=read_json('research/dabble_tracking/evidence/participation.json',{}) or {}
    supplemental=read_json(LA+'dabble_participation_evidence.json',{}) or {}
    participation=dict(participation)
    participation.update(supplemental)
    out=[];alllegs=[]
    for sid,d,src,date,placement,evidence,ls in normalized:
        for l in ls:
            sport=l['sport'];eid=l['event_id'];gd=l['game_date']
            g=None
            if eid and gd and gd<=today() and (not l.get('_game') or l['_game'].get('final')):
                g=sp.box(sport,eid,need_q1=l['period']=='1q')
            arch=l.pop('_archived',None)
            reason=None
            if g and g.get('final'):
                a,h=g.get('away') or {},g.get('home') or {}
                if a.get('score') is not None and h.get('score') is not None:
                    l['game_margin_abs']=abs(a['score']-h['score'])
                    l['final']=f"{a.get('abbrev')} {a['score']:g} {h.get('abbrev')} {h['score']:g}"
                p=find_player(g,l['player'],l.get('team'))
                if p:
                    l['minutes']=p.get('minutes');l['dnp']=bool(p.get('dnp'))
                    l['fouls']=p.get('fouls');l['threes_attempted']=p.get('threes_attempted')
                    if p.get('dnp'):
                        l['result']='void';l['dnp_reason']=p.get('reason');reason='player did not play'
                    elif l['period']=='full_game':
                        l['actual']=p['stats'].get(l['stat'])
                        if l['actual'] is None:reason='statistic unavailable in final box score'
                    elif l['period']=='1q' and l['stat'] in ('points','rebounds') and g.get('q1') is not None:
                        l['actual']=g['q1'].get(p['id'],{}).get(l['stat'],0)
                    else:reason='period statistic unavailable'
                    if sport=='nhl':
                        l['goalies']=[dict(name=x['name'],team=x['team'],save_pct=x.get('save_pct'),goals_against=x.get('goals_against'))
                                      for x in g['players'] if x.get('goalie') and (x.get('minutes') or 0)>0]
                else:
                    reason='player absent from final box score'
                    pk=f"{sport}:{eid}:{str(l['player']).lower()}"
                    part=participation.get(pk)
                    if not part and not arch:
                        part=absence_evidence(sp,sport,eid,l['player'])
                    if part:
                        if part.get('didNotPlay') is True:
                            l['result']='void';l['dnp']=True;reason='player did not play'
                            l['dnp_reason']=part.get('reason');l['_dnp_source']=part.get('source')
                        elif (num(part.get('gamesPlayed')) or 0)>0 and l['period']=='full_game':
                            l['actual']=num((part.get('actuals') or {}).get(l['stat']))
                            if l['actual'] is not None:reason=None
                if l['actual'] is not None and l['line'] is not None:
                    a0,line=l['actual'],l['line']
                    if a0==line:l['result']='push';l['margin']=0
                    else:
                        delta=a0-line if l['side']=='yes' else line-a0
                        l['margin']=delta;l['result']='hit' if delta>0 else 'miss'
                if l['result']!='pending':l['result_source']=g.get('source') or 'ESPN final box score'
                if l.get('_dnp_source'):l['result_source']=l.pop('_dnp_source')
            else:
                reason='game not final' if gd and gd>=today() else 'final game not found'
            if l['result']=='pending':
                fallback=arch
                pv=prev.get((sid,l['key']))
                if not fallback and pv:
                    fallback=dict(result=pv['result'],actual=pv.get('actual'),source=pv.get('result_source'))
                if fallback:
                    l['result']=fallback['result'];l['actual']=fallback.get('actual')
                    l['result_source']=fallback.get('source')
                    if l['actual'] is not None and l['line'] is not None:
                        delta=l['actual']-l['line']
                        l['margin']=delta if l['side']=='yes' else -delta
                    reason=None
            if arch and l['result'] in ('hit','miss') and arch['result'] in ('hit','miss') and arch['result']!=l['result']:
                l['grade_conflict']=dict(archived=arch['result'],computed=l['result'],archived_source=arch['source'])
            if l['result']=='pending':
                game=l.get('_game') or {}
                if (gd and gd>today()) or (g and not g.get('final')) or (game and not game.get('final') and game.get('status') not in ('STATUS_POSTPONED','STATUS_CANCELED')):
                    l['result']='pending'
                else:l['result']='unresolved'
                l['ungraded_reason']=reason
            l.pop('_game',None)
            l['exact_half_hook']=l['result']=='miss' and l.get('margin') is not None and abs(l['margin']+.5)<1e-9
            # Calibration uses the recorded probability; price bucket for Dabble uses p_est.
            l['calibration_price']=first(l.get('p_est'),l.get('cal_use'),l.get('model_p'))
        c=collections.Counter(l['result'] for l in ls)
        if not ls:status='no_legs'
        elif c['pending']:status='pending'
        elif c['unresolved']:status='unresolved'
        else:status='graded'
        es=entries.get(sid,[])
        rr=res_by_slip.get(sid,[])
        S=dict(slip_id=sid,date=date,source=src,placement=placement,placement_evidence=evidence,
               status=status,n_legs=len(ls),counts={k:c.get(k,0) for k in ('hit','miss','void','push','pending','unresolved')},
               held=bool(d.get('held_for_review') or d.get('held') or d.get('status')=='held_for_review'),
               superseded=bool(d.get('superseded') or d.get('superseded_by') or sid in superseded),
               exclude_from_original_grading=bool(d.get('exclude_from_grading')),
               original_grading_exclusion_reason=('held/unplaced slip excluded by original Dabble grader' if d.get('exclude_from_grading') else None),
               had_archived_grades=any((sid,norm(l['player']),l['stat'],l['dabble_side'],l['line']) in old for l in ls),
               entries=[dict(id=e.get('id'),stake=e.get('stake'),mode=e.get('mode'),mult=e.get('mult')) for e in es],
               recorded_results=[dict(entry_id=r['entry_id'],stake=num(r.get('stake')),payout=num(r.get('payout')),
                                      profit=num(r.get('profit')),misses=num(r.get('misses'))) for r in rr],
               stake=first(sum(num(e.get('stake')) or 0 for e in es) if es else None,num(d.get('stake'))),
               legs=ls)
        out.append(S);alllegs.extend(ls)

    unmatched=[]
    for e in registry.values():
        if asof and e.get('date') and e['date']>asof:continue
        if not e.get('slip') or os.path.basename(str(e['slip'])).removesuffix('.json') not in known:
            r=res_by_id.get(str(e.get('id')))
            unmatched.append(dict(entry_id=e.get('id'),date=e.get('date'),name=e.get('name'),placement='real',
                stake=e.get('stake'),picks=e.get('picks'),status='recorded_result' if r else 'missing_leg_record',
                note=e.get('note'),visible_legs=e.get('visible') or [],recorded_result=r))
    out.sort(key=lambda s:(s['date'] or '',s['slip_id']))
    return dict(slips=out,legs=alllegs,unmapped_real_entries=unmatched,results_ledger=results)
