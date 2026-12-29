"""Reconstruct every settled Kalshi ticket from the append-only ledger, receipts and archived grades."""
import glob, os, re, collections
from pm_common import *

GRADE_EVENTS = {'settlement','close','leg_grades','leg_grades_update','missed_legs_final_regrade','ticket_dead_unsettled'}

def kind(r):
    return r.get('event') if isinstance(r.get('event'), str) else r.get('row_type')

def ids(r):
    out = []
    for k in ('mve','ticker','market_ticker','market'):
        v = r.get(k)
        if isinstance(v, str) and v.startswith('KX') and v not in out: out.append(v)
    return out

def legkey(l):
    t = first(l.get('market_ticker'), l.get('kalshi_ticker'), l.get('ticker'))
    if not isinstance(t, str) or not t.startswith('KX'): return None
    s = str(l.get('side') or l.get('selected_side') or 'yes').lower()
    if s not in ('yes','no'): return None
    return t, s

def extract_legs(d):
    if isinstance(d, list): return [x for x in d if isinstance(x, dict) and legkey(x)]
    if isinstance(d, dict):
        for k in ('legs','receipt_legs','selected_legs'):
            v = d.get(k)
            if isinstance(v, list):
                z = [x for x in v if isinstance(x, dict) and legkey(x)]
                if z: return z
    return []

def load_receipts():
    receipts = collections.defaultdict(list)
    files = sorted(glob.glob(ROOT + 'data/real_bets/*receipt*.json'))
    for f in files:
        d = read_json(f)
        if d is None: continue
        roots = d if isinstance(d, list) else [d]
        for root in roots:
            if not isinstance(root, dict): continue
            found = []
            for cand in [root] + [root.get(k) for k in ('receipt','placed','place_combo_result')]:
                if isinstance(cand, dict):
                    for t in ids(cand):
                        if t not in found: found.append(t)
            # Multi-ticket receipts: attach each nested receipt to its own ticker.
            if not found:
                for x in walk(root):
                    if x is root: continue
                    if any(k in x for k in ('order_id','contracts')):
                        for t in ids(x):
                            if t.startswith('KXMVE'):
                                receipts[t].append(dict(x, _file=rel(f)))
                continue
            for t in found:
                receipts[t].append(dict(root, _file=rel(f)))
    return receipts, len(files)

def market_outcomes(rows):
    out = {}
    def put(t, result, src, value=None):
        if not isinstance(t, str): return
        if result in ('yes','no'):
            old = out.get(t, {})
            out[t] = dict(result=result, source=src, value=first(value, old.get('value')))
        elif result in ('scalar','void') and t not in out:
            out[t] = dict(result='void', source=src, value=value)
    for t, v in (read_json('research/calibration/market_results_cache.json', {}) or {}).items():
        if isinstance(v, dict): put(t, v.get('result'), 'research/calibration/market_results_cache.json', v.get('expiration_value'))
    for p in ('research/results_grading/from_forward_tracker/results.jsonl','research/forward_tracker/results.jsonl'):
        for r in read_jsonl(p):
            put(r.get('ticker'), r.get('result'), p, r.get('expiration_value'))
    for r in read_jsonl('research/forward_tracker/results_scalar_sv.jsonl'):
        put(r.get('ticker'), 'scalar', 'research/forward_tracker/results_scalar_sv.jsonl', r.get('expiration_value'))
    for r in rows:
        if r.get('row_type') == 'leg_grades':
            for l in r.get('legs') or []:
                if not isinstance(l, dict): continue
                res = l.get('result')
                if res not in ('yes','no'):
                    if l.get('outcome') in ('hit','miss') and l.get('side') in ('yes','no'):
                        res = l['side'] if l['outcome'] == 'hit' else ('no' if l['side'] == 'yes' else 'yes')
                    elif l.get('outcome') == 'void': res = 'void'
                put(l.get('market_ticker'), res, 'data/real_kalshi_combos.jsonl:leg_grades', l.get('expiration_value'))
    return out

def side_result(market_result, side):
    if market_result in ('yes','no'): return 'hit' if market_result == side else 'miss'
    if market_result == 'void': return 'void'
    return 'pending'

def label_match(label, leg):
    """Match a textual settlement label to a placed leg."""
    if not isinstance(label, str): return False
    def strip(v):
        v = re.sub(r'\s*\((?:Protected|result\b.*|ask\b.*|NO PLAYER MATCH.*|\d+[^)]*)\)', ' ', str(v), flags=re.I)
        v = re.sub(r'\s*\([A-Z]{4,}\)\s*$', '', v)
        return v.strip()
    base = strip(label)
    m = re.search(r'\b(YES|NO)\b(?:\s+Protected)?\s*$', base, re.I)
    if not m: return False
    if m.group(1).lower() != leg['side']: return False
    body = base[:m.start()].strip()
    nb = norm(body)
    for c in (leg.get('label'), leg.get('title')):
        if c:
            cb = strip(c)
            cb = re.sub(r'\b(YES|NO)\b(?:\s+Protected)?\s*$', '', cb, flags=re.I).strip()
            if norm(cb) == nb: return True
    player = leg.get('player')
    if player and leg.get('line') is not None:
        mm = re.match(r'(.+?)[: ]+(\d+(?:\.\d+)?)\+?\s*(.*)', body)
        if mm and norm(mm.group(1)) == norm(player) and num(mm.group(2)) == leg['line']:
            stat = mm.group(3).lower().strip()
            aliases = {
              'PTS':('points','pts','point'), 'REB':('rebounds','reb','rebs'), 'AST':('assists','ast'),
              '3PM':('threes','3pt','3pm','three-pointers'), 'PRA':('pra','combined points, rebounds, and assists','pts+reb+ast'),
              'GOALS':('goals','goal'), 'SOG':('shots on goal','sog'), 'STL':('steals',), 'BLK':('blocks',),
              'PASSYDS':('passing yards',), 'RECYDS':('receiving yards',), 'RSHYDS':('rushing yards',),
              'REC':('receptions',), 'PASSTDS':('passing touchdowns',), 'TD':('touchdowns',)}
            if stat in aliases.get(leg['market'], ()): return True
    return False

def player_from(l, p):
    if isinstance(l.get('player'), str) and l['player'].strip(): return l['player'].strip()
    for k in ('title','leg','name','desc','label','who','yes_sub_title'):
        v = l.get(k)
        if isinstance(v, str) and v.strip():
            if ':' in v: return v.split(':', 1)[0].strip()
            if not is_game_market(p['market']):
                mm = re.match(r'(.+?)\s+\d+(?:\.\d+)?\+', v)
                if mm: return mm.group(1).strip()
                if k == 'who': return v.strip()
    return None

def entry_ask(l, side):
    for k in ('side_ask','live_ask','ask'):
        v = prob(l.get(k))
        if v is not None and v > 0: return v, k
    if side == 'yes':
        v = num(l.get('yes_ask'))
        if v is not None and v > 0:
            if v > 1 and v <= 100: v /= 100
            if 0 < v <= 1: return v, 'yes_ask'
    elif side == 'no':
        v = prob(l.get('no_ask'))
        if v: return v, 'no_ask'
        b = prob(l.get('yes_bid'))
        if b is not None and 0 < b < 1: return round(1-b, 6), '1-yes_bid'
    return None, None

def opposite_ask(l, side):
    v = prob(l.get('opposite_ask'))
    if v is not None: return v
    if side == 'yes':
        v = prob(l.get('no_ask'))
        if v is not None: return v
        b = prob(first(l.get('side_bid'), l.get('bid'), l.get('yes_bid')))
    else:
        v = prob(l.get('yes_ask'))
        if v is not None: return v
        b = prob(first(l.get('side_bid'), l.get('bid')))
    if b is not None and 0 < b < 1: return round(1-b, 6)
    return None

def load():
    rows = read_jsonl('data/real_kalshi_combos.jsonl')
    receipts, nreceipts = load_receipts()
    outcomes = market_outcomes(rows)
    settled = collections.defaultdict(list)
    for r in rows:
        if kind(r) in ('settlement','close') and isinstance(r.get('ticker'), str):
            settled[r['ticker']].append(r)
    linked = collections.defaultdict(list)
    for i, r in enumerate(rows):
        ks = [t for t in ids(r) if t in settled]
        # A row belongs to one combo; prefer mve.
        if ks: linked[ks[0]].append(r)

    autopsy = collections.defaultdict(dict)
    for a in read_jsonl(LA+'legs_all.jsonl'):
        autopsy[a.get('combo')][(a.get('ticker'), a.get('side'))] = a
    misses = {}
    for a in read_jsonl(LA+'leg_misses.jsonl'):
        misses[(a.get('combo'), a.get('ticker'), a.get('side'))] = a
    causal = {}
    for a in read_jsonl(LA+'legs_causal_tags.jsonl'):
        causal[(a.get('combo'), a.get('ticker'), a.get('side'))] = a
    context = {}
    for a in read_jsonl(LA+'legs_context.jsonl'):
        context[(a.get('ticker'), a.get('side'))] = a

    execution = {}
    for f in sorted(glob.glob(ROOT+'research/execution_audit/20??-??-??.json')):
        d = read_json(f, {}) or {}
        for x in d.get('fills') or []:
            if x.get('ticker'): execution.setdefault(x['ticker'], []).append(x)

    # Global pregame metadata from archived forward tracker is added later by the board module.
    tickets, legs = [], []
    for t, ss in settled.items():
        rr = linked[t]
        recs = receipts.get(t, [])
        placements = [r for r in rr if kind(r) not in GRADE_EVENTS and r.get('paper') is not True]
        recflat = []
        for r in recs:
            recflat.append(r)
            for k in ('receipt','placed','place_combo_result'):
                if isinstance(r.get(k), dict):
                    recflat.append(dict(r[k], _file=r['_file']))
        sources = placements + recflat
        st = {}
        for r in ss:
            if kind(r) == 'settlement':
                st.update({k:v for k,v in r.items() if v is not None})
        closes = [r for r in ss if kind(r) == 'close']
        close = closes[-1] if closes else None
        if close:
            for k,v in close.items():
                if v is not None and (k not in st or k in ('stake','pnl','revenue','contracts')):
                    st[k] = v

        def pick(*keys, seq=None):
            for r in (sources if seq is None else seq):
                for k in keys:
                    v = r.get(k)
                    if v is not None and v != '' and not isinstance(v, (dict,list)): return v
            return None

        # Collect leg definitions. Prefer the longest complete list; merge metadata across all sources.
        candidates = []
        for r in sources:
            z = extract_legs(r)
            if z: candidates.append(('ledger' if '_file' not in r else r['_file'], z))
            lf = r.get('legs_file')
            if isinstance(lf, str):
                fp = path(lf)
                if fp.endswith('.json') and os.path.isfile(fp):
                    d = read_json(fp)
                    z = extract_legs(d)
                    if z: candidates.append((rel(fp), z))
        grades = [r for r in rr if r.get('row_type') == 'leg_grades']
        for g in reversed(grades):
            z = extract_legs(g)
            if z: candidates.append(('leg_grades', z))
        au = autopsy.get(t, {})
        if au:
            candidates.append(('research/loss_autopsy/legs_all.jsonl',
                               [dict(ticker=k[0], side=k[1]) for k in au if k[0]]))
        if not candidates and not t.startswith('KXMVE'):
            candidates.append(('single_market', [dict(ticker=t, side=st.get('side') or 'yes')]))

        expected = first(st.get('n_legs'), pick('n_legs'))
        base = []
        base_src = None
        if candidates:
            # First source with the expected length, otherwise the longest.
            matching = [c for c in candidates if expected and len(c[1]) == expected]
            base_src, base = matching[0] if matching else max(candidates, key=lambda c: len(c[1]))

        merged = collections.OrderedDict()
        for l in base:
            merged[legkey(l)] = []
        for src, z in candidates:
            for l in z:
                k = legkey(l)
                if k in merged: merged[k].append((src,l))

        # Per-ticket explicit outcomes, applied in ledger order.
        explicit = {}
        details = collections.defaultdict(list)
        for r in rr:
            ev = kind(r)
            if ev not in GRADE_EVENTS: continue
            if ev == 'leg_grades':
                for l in r.get('legs') or []:
                    k = legkey(l)
                    if k and l.get('outcome') in ('hit','miss','void'):
                        explicit[k] = (l['outcome'], 'leg_grades')
                continue
            if ev == 'missed_legs_final_regrade' and isinstance(r.get('missed_legs_final'), list):
                miss = {legkey(x) for x in r['missed_legs_final'] if isinstance(x,dict)}
                void = {legkey(x) for x in r.get('voided_legs') or [] if isinstance(x,dict)}
                complete = r.get('graded_complete', True) and not r.get('n_unfinalized')
                for k in merged:
                    if k in miss: explicit[k] = ('miss','missed_legs_final_regrade')
                    elif k in void: explicit[k] = ('void','missed_legs_final_regrade')
                    elif complete: explicit[k] = ('hit','missed_legs_final_regrade')
            for field, result in [
                ('missed_legs','miss'),('missed_legs_detail','miss'),('newly_final_den_misses','miss'),
                ('hit_legs','hit'),('hit_legs_final','hit'),('void_legs','void'),('voided_legs','void')]:
                for x in r.get(field) or [] if isinstance(r.get(field),list) else []:
                    if isinstance(x,dict):
                        k = legkey(x)
                        if k:
                            explicit[k] = (result, f'{ev}:{field}')
                            details[k].append(x)

        tag = pick('tag', 'ticket_id', seq=[st]+sources) 
        # Settlement tags are useful, but prefer an informative placement tag.
        tags = [r.get('tag') for r in sources+[st] if isinstance(r.get('tag'),str)]
        tag = next((x for x in tags if x and not x.startswith('real:')), tags[0] if tags else t.split('-')[-1])
        placed = pick('ts_pt','placed_at','placed_pt','ts_rfq','fill_pt','fill_ts_utc','fill_time_utc','executed_ts','created_time','date')
        ex = execution.get(t, [])
        if not placed and ex: placed = ex[0].get('ts_pt')

        legdates = [parse(k[0])['date'] for k in merged if parse(k[0])['date']]
        slate = first(st.get('slate_date'), pick('slate_date'))
        if not (isinstance(slate,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',slate)):
            slate = collections.Counter(legdates).most_common(1)[0][0] if legdates else None
        if not slate:
            slate = ptdate(first(placed, st.get('settled_time'), st.get('closed_time')))

        wave = first(pick('wave_id'), ex[0].get('wave') if ex else None)
        if not wave:
            wm = re.match(r'D\d+W(\d+)', str(tag))
            wave = f'{slate}|W{wm.group(1)}' if wm else f'{slate}|unrecorded_wave'

        tl = []
        for k, vals in merged.items():
            ticker, side = k
            p = parse(ticker)
            a = au.get(k, {})
            placement_vals = [(s,l) for s,l in vals if s not in ('leg_grades','research/loss_autopsy/legs_all.jsonl')]
            grade_vals = [(s,l) for s,l in vals if s == 'leg_grades']
            ordered = placement_vals + grade_vals
            ask = ask_src = None
            for s,l in ordered:
                ask, field = entry_ask(l, side)
                if ask is not None:
                    ask_src = f'{s}:{field}'; break
            if ask is None and prob(a.get('ask')):
                ask, ask_src = prob(a.get('ask')), 'research/loss_autopsy/legs_all.jsonl:ask'

            def lp(*fields):
                for s,l in ordered:
                    for f in fields:
                        v = prob(l.get(f))
                        if v is not None: return v
                return None
            model = first(lp('model_p'), prob(a.get('model_p')))
            cal = first(lp('cal_use'), prob(a.get('cal_use')))
            cal_src = 'cal_use' if cal is not None else None
            if cal is None:
                cal = first(lp('cal_p','p_cal','calibrated'), prob(a.get('cal_p')))
                if cal is not None: cal_src = 'cal_p'
            if model is None:
                model = lp('model','live_est','hit_prob','est')
            player = next((v for v in (player_from(l,p) for s,l in ordered) if v), None)
            if not player and a.get('player'):
                player = player_from({'leg':a.get('player')},p) if not is_game_market(p['market']) else None
            label = next((str(l[f]) for s,l in ordered for f in ('title','leg','label','desc','yes_sub_title','name') if isinstance(l.get(f),str) and l.get(f)), None)
            title = next((l.get('title') for s,l in ordered if isinstance(l.get('title'),str)), None)
            if not label:
                label = f"{player or p['selection']} {p['line'] if p['line'] is not None else ''} {p['market']}".strip()

            res, rsrc = explicit.get(k, (None,None))
            mo = outcomes.get(ticker, {})
            if not t.startswith('KXMVE') and ticker == t:
                res, rsrc = side_result(st.get('result'),side), 'settlement'
            if res is None and mo:
                res, rsrc = side_result(mo.get('result'),side), mo.get('source')
            if res is None and a.get('result') in ('hit','miss','void'):
                res, rsrc = a['result'], 'research/loss_autopsy/legs_all.jsonl'
            if res is None: res = 'pending'

            dd = details.get(k, [])
            actual = num(a.get('actual'))
            actual_src = a.get('actual_src') or ('research/loss_autopsy/legs_all.jsonl' if actual is not None else None)
            if actual is None:
                for s,l in grade_vals:
                    actual = num(l.get('expiration_value'))
                    if actual is not None: actual_src='leg_grades:expiration_value'; break
            if actual is None:
                for x in dd:
                    actual = first(num(x.get('final_value')),num(x.get('expiration_value')),num(x.get('final')))
                    if actual is None and isinstance(x.get('final'),str):
                        fm=re.match(r'^\s*(-?\d+(?:\.\d+)?)\s+[A-Za-z]',x['final'])
                        if fm: actual=float(fm.group(1))
                    if actual is not None: actual_src='settlement detail';break
            if actual is None and num(mo.get('value')) is not None:
                actual=num(mo.get('value'));actual_src=mo.get('source')

            mg = margin(p['market'],side,p['line'],actual)
            if mg is None and num(a.get('margin')) is not None: mg=num(a.get('margin'))
            # Never report a margin whose sign contradicts the official outcome.
            if mg is not None and ((res=='hit' and mg<0) or (res=='miss' and mg>0)):
                mg=None

            opp=None
            for s,l in placement_vals:
                opp=opposite_ask(l,side)
                if opp is not None: break
            tip=next((l.get(f) for s,l in ordered for f in ('tip','start_utc','start_time') if isinstance(l.get(f),str) and ts(l.get(f)) and 'T' in l.get(f)),None)
            has_model=next((l.get('has_model') for s,l in ordered if isinstance(l.get('has_model'),bool)), model is not None)
            injury=next((l.get(f) for s,l in placement_vals for f in ('injury_at_entry','injury') if l.get(f)),a.get('injury_at_entry'))
            c=causal.get((t,ticker,side),{})
            m=misses.get((t,ticker,side),{})
            ctx=context.get((ticker,side),{})
            tags_l=list(dict.fromkeys([str(x) for x in (c.get('cause_tags') or [])+(m.get('cause_tags') or [])+([m['cause']] if m.get('cause') else [])]))
            teamv=next((l.get('team') for s,l in ordered if isinstance(l.get('team'),str)),a.get('team'))
            box=' '.join(str(x.get(f) or '') for x in dd for f in ('box','cause','final','expiration_value','final_value')).strip()
            minutes=num(a.get('minutes'))
            if minutes is None:
                mm=re.search(r'(\d+(?:\.\d+)?)\s*MIN\b|(\d+(?:\.\d+)?)\s+min\b',box,re.I)
                if mm: minutes=float(mm.group(1) or mm.group(2))
            gm=num(a.get('game_margin_abs'))
            if gm is None:
                gm=num(c.get('game_margin_abs'))
            if gm is None:
                sm=re.search(r'\((?:[A-Z]+\s+)?(\d+)[, ]+(?:[A-Z]+\s+)?(\d+)\)',box)
                if sm: gm=abs(float(sm.group(1))-float(sm.group(2)))
            lead=num(a.get('lead_h'))
            if lead is None and tip and placed and ts(placed):
                lead=(ts(tip)-ts(placed)).total_seconds()/3600
            live=any(l.get('is_live') is True or l.get('in_game') is True or l.get('live') is True for s,l in placement_vals)
            if lead is not None and lead<0: live=True
            leg=dict(platform='kalshi',ticket=t,tag=tag,date=slate,game_date=p['date'],sport=p['sport'],
                market=p['market'],series=p['series'],prot_status=p['prot_status'],ticker=ticker,side=side,
                player=player,label=label,title=title,team=teamv,line=p['line'],game=p['game'],
                ask=ask,ask_source=ask_src,opposite_ask=opp,model_p=model,cal_use=cal,cal_source=cal_src,
                has_model=bool(has_model),result=res,result_source=rsrc,actual=actual,actual_source=actual_src,margin=mg,
                minutes=minutes,l5_min=num(a.get('l5_min')),season_min=num(a.get('season_min')),
                l10_mean=num(a.get('l10_mean')),l10_side_rate=num(a.get('l10_side_rate')),
                dnp=bool(a.get('dnp')),dnp_reason=a.get('dnp_reason'),injury_at_entry=injury if isinstance(injury,(str,int,float,bool)) or injury is None else str(injury),
                game_margin_abs=gm,final=a.get('final') or c.get('final'),box=box or None,
                prior_cause_tags=tags_l,context_flags=[f for f,v in (ctx.get('flags') or {}).items() if v is True],
                context={f:v for f,v in (ctx.get('feat') or {}).items() if f in (
                    'opp','spread','game_total','opp_pace_ratio','opp_allow_ratio','team_b2b','team_rest','vol_ratio_l5',
                    'teammates_out','opp_late_out','teammate_cleared_by_tip','crew_fta_z','vs_n','vs_reach')},
                tip=tip,placed=placed,in_game=live,wave=wave,placement='real',
                reconstructed=bool(a.get('reconstructed')))
            tl.append(leg)

        # Resolve textual settlement labels.
        unmatched_labels=[]
        for r in rr:
            if kind(r) not in GRADE_EVENTS: continue
            for field,result in [('missed_legs','miss'),('hit_legs_final','hit'),('void_legs','void')]:
                vals=r.get(field)
                if not isinstance(vals,list):continue
                for x in vals:
                    if not isinstance(x,str):continue
                    matches=[l for l in tl if label_match(x,l)]
                    if len(matches)==1:
                        l=matches[0]
                        if l['result']=='pending':
                            l['result']=result;l['result_source']=f'{kind(r)}:{field}:label'
                    elif not matches:
                        unmatched_labels.append(x)
        if st.get('result')=='yes' and (st.get('side') or 'yes')=='yes' and not close:
            for l in tl:
                if l['result']=='pending':
                    l['result']='hit';l['result_source']='winning_combo_implies_all_nonvoid_legs_hit'
        # If settlement counts account for every miss and all misses are known, remaining legs hit.
        nmiss=first(st.get('n_missed'),st.get('n_miss'))
        if nmiss is not None and not st.get('n_unfinalized') and st.get('graded_complete') is True:
            knownmiss=sum(l['result']=='miss' for l in tl)
            if knownmiss==nmiss and not st.get('n_void'):
                for l in tl:
                    if l['result']=='pending':
                        l['result']='hit';l['result_source']='complete_settlement_counts'

        counts=collections.Counter(l['result'] for l in tl)
        stake=num(st.get('stake'))
        pnl=num(st.get('pnl'))
        revenue=num(st.get('revenue'))
        if pnl is None and revenue is not None and stake is not None: pnl=revenue-stake
        status='cashed_out' if close else ('won' if st.get('won') is True else 'lost' if st.get('won') is False else 'unknown')
        T=dict(ticket=t,tag=tag,date=slate,placed=placed,settled=first(st.get('closed_time') if close else None,st.get('settled_time')),
               status=status,market_result=st.get('result'),position_side=st.get('side') or 'yes',
               stake=stake,pnl=pnl,revenue=revenue,n_legs_recorded=expected,n_legs=len(tl),
               leg_counts={k:counts.get(k,0) for k in ('hit','miss','void','pending')},
               legs_source=base_src,wave=wave,is_combo=t.startswith('KXMVE') or len(tl)>1,
               receipts=sorted(set(r['_file'] for r in recs)),
               unmatched_settlement_labels=list(dict.fromkeys(unmatched_labels)))
        T['_settlement']=st;T['_sources']=sources;T['_execution']=ex
        tickets.append(T);legs.extend(tl)

    # All placed legs, including open tickets, are needed to avoid calling an open-ticket leg "passed".
    placed_all=set((l['ticker'],l['side']) for l in legs)
    open_tickets={}
    for r in rows:
        if kind(r) in GRADE_EVENTS: continue
        for t in ids(r)[:1]:
            z=extract_legs(r)
            for l in z: placed_all.add(legkey(l))
            if t not in settled and (z or r.get('contracts') is not None):
                open_tickets[t]=dict(ticket=t,tag=r.get('tag'),date=first(r.get('slate_date'),ptdate(first(r.get('ts_pt'),r.get('placed_at')))),n_legs=first(r.get('n_legs'),len(z)))
    for t,recs in receipts.items():
        for r in recs:
            for l in extract_legs(r): placed_all.add(legkey(l))
    tickets.sort(key=lambda x:(x['date'] or '',x['ticket']))
    return dict(tickets=tickets,legs=legs,outcomes=outcomes,placed_all=placed_all,
                open_tickets=list(open_tickets.values()),receipt_files=nreceipts,rows=rows)
