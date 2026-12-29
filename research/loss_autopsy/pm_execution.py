"""Combo multiplier, fee and maker attribution audit."""
import collections, math, statistics, re
from pm_common import *

def positive(x):
    v=num(x)
    return v if v is not None and v>0 else None

def product(xs):
    if not xs or any(x is None or x<=0 for x in xs):return None
    p=1.0
    for x in xs:p*=x
    return p

def maker_index(tickets):
    """Map accepted quote IDs to makers. rfq_creator_id identifies our own RFQ and is ignored."""
    quotes={}
    for t in tickets:
        for s in t['_sources']:
            for x in walk(s):
                maker=first(x.get('maker'),x.get('maker_id'),x.get('maker_name'),x.get('counterparty_id'))
                if not maker and x.get('creator_id') and ('rfq_id' in x or 'no_bid_dollars' in x):
                    maker=x.get('creator_id')
                if isinstance(maker,str) and maker:
                    for k in ('id','quote_id','quote'):
                        if isinstance(x.get(k),str):quotes[x[k]]=maker
            # Quote dictionaries keyed by quote ID.
            for x in walk(s):
                for k,v in x.items():
                    if isinstance(v,dict) and isinstance(v.get('maker'),str) and re.fullmatch(r'[0-9a-fA-F-]{20,}',str(k)):
                        quotes[str(k)]=v['maker']
    return quotes

def makers_for(t,quotes):
    found={}
    def add(m,evidence):
        if isinstance(m,str) and m.strip():
            m=m.strip()
            # Receipts sometimes store an 8-character prefix of the same maker ID.
            for old in list(found):
                if old.startswith(m) or m.startswith(old):
                    if len(m)>len(old):
                        found[m]=found.pop(old)
                    return
            found[m]=evidence
    for s in t['_sources']:
        src=s.get('_file') or 'data/real_kalshi_combos.jsonl'
        for k in ('maker','maker_id','maker_name','counterparty_id'):
            add(s.get(k),f'{src}:{k}')
        for qk in ('chosen_quote','quote'):
            q=s.get(qk)
            if isinstance(q,dict):
                add(first(q.get('maker'),q.get('maker_id'),q.get('creator_id')),f'{src}:{qk}.creator_id')
                if isinstance(q.get('id'),str) and q['id'] in quotes:add(quotes[q['id']],f'{src}:{qk}.id')
            elif isinstance(q,str) and q in quotes:add(quotes[q],f'{src}:{qk}')
        if isinstance(s.get('quote_id'),str) and s['quote_id'] in quotes:
            add(quotes[s['quote_id']],f'{src}:quote_id')
    return found

def audit(tickets,legs):
    by=collections.defaultdict(list)
    for l in legs:by[l['ticket']].append(l)
    quotes=maker_index(tickets)
    out=[]
    for t in tickets:
        if not t['is_combo']:continue
        ls=by[t['ticket']]
        st=t['_settlement'];src=t['_sources'];ex=t['_execution']
        def pick(keys,seq=src):
            for s in seq:
                for k in keys:
                    v=positive(s.get(k))
                    if v is not None:return v,k
            return None,None

        askp=product([l.get('ask') for l in ls])
        calp=product([l.get('cal_use') for l in ls])
        modelp=product([l.get('model_p') for l in ls])
        fair=askp;basis='product_of_leg_side_ask' if fair else None
        if fair is None:
            posted,k=pick(['posted_mult'])
            prod,k2=pick(['prod_ask','ask_joint','market_joint_asks'])
            if prod and prod<=1:fair=prod;basis='logged_'+k2
            elif posted:fair=1/posted;basis='logged_posted_mult'
            elif ex and positive(ex[0].get('posted_mult')):
                fair=1/positive(ex[0]['posted_mult']);basis='execution_audit:posted_mult'
        if fair is None and calp:
            fair=calp;basis='product_of_leg_cal_use'

        stake=positive(t.get('stake'))
        contracts=None;contract_src=None
        # Settlement contracts represent the whole position, including top-ups.
        for seq,label in [([st],'settlement'),(src,'placement')]:
            for s in seq:
                for k in ('contracts','max_payout','payout_if_won','payout_if_win'):
                    v=positive(s.get(k))
                    if v is not None:
                        contracts=v;contract_src=f'{label}.{k}';break
                if contracts is not None:break
            if contracts is not None:break
        if contracts is None and ex:
            cs=[positive(x.get('contracts')) for x in ex]
            if all(cs):contracts=sum(cs);contract_src='execution_audit.contracts'

        realized=None;realized_src=None
        if contracts and stake:
            realized=contracts/stake;realized_src=contract_src+'/settlement.stake'
        else:
            realized,k=pick(['filled_allin_mult','fill_multiple_net','allin_mult'])
            if realized:realized_src=k
        if realized is None and ex and positive(ex[0].get('allin_mult')):
            realized=positive(ex[0]['allin_mult']);realized_src='execution_audit.allin_mult'

        fairmult=1/fair if fair else None
        ratio=realized/fairmult if realized and fairmult else None
        credible=True
        issue=None
        if ratio is not None and ratio>1.5 and basis!='product_of_leg_side_ask':
            credible=False;issue='fill/fair > 1.5 and fair value not re-derived from complete leg prices'
        if t.get('position_side')=='no':
            credible=False;issue='position was NO on the combo; leg product describes the YES combo'

        makers=makers_for(t,quotes)
        if len(makers)==1:
            maker=next(iter(makers));maker_label='maker:'+maker[:8]
        elif len(makers)>1:
            maker=','.join(sorted(makers));maker_label='multiple_makers:'+','.join(sorted(m[:8] for m in makers))
        else:maker=None;maker_label=None

        has_rfq=any(s.get('rfq') or s.get('rfq_id') or s.get('quote_id') or s.get('chosen_quote') for s in src)
        tag=str(t.get('tag') or '').lower()
        if has_rfq:channel='rfq'
        elif 'manual' in tag:channel='manual'
        elif 'untracked' in tag or tag.startswith('u_'):channel='untracked_api_fill'
        else:channel='unknown_channel'
        if maker_label is None:maker_label='unknown_maker|'+channel

        fee=None
        for s in src:
            fee=first(num(s.get('fee')),num(s.get('fees')))
            if fee is not None:break
        cost=None
        for s in src:
            cost=positive(s.get('cost'))
            if cost is not None:break
        prefee=contracts/cost if contracts and cost else None
        # Avoid mixing a partial first fill with a later combined settlement.
        if prefee and realized and (prefee<realized*.999 or (fee is not None and stake and abs(cost+fee-stake)>max(.02,.03*stake))):
            prefee=None

        sharp=product([l.get('_sharp_close_p') for l in ls])
        r=dict(ticket=t['ticket'],tag=t['tag'],date=t['date'],status=t['status'],n_legs=len(ls),
            stake=stake,contracts=contracts,pnl=t.get('pnl'),
            fair_combo_prob=fair,fair_combo_mult=fairmult,fair_basis=basis,
            fair_cal_prob=calp,fair_cal_mult=1/calp if calp else None,
            fair_model_prob=modelp,fair_model_mult=1/modelp if modelp else None,
            fair_sharp_close_prob=sharp,fair_sharp_close_mult=1/sharp if sharp else None,
            realized_fill_mult=realized,realized_fill_source=realized_src,
            realized_payout=t.get('revenue'),
            combo_haircut_pct=(1-ratio)*100 if ratio is not None else None,
            fill_over_fair=ratio,
            prefee_fill_mult=prefee,
            prefee_haircut_pct=(1-prefee/fairmult)*100 if prefee and fairmult else None,
            fill_over_cal=realized*calp if realized and calp else None,
            dollar_drag=stake*(1-ratio) if stake and ratio is not None else None,
            fee=fee,credible=credible,issue=issue,maker_id=maker,maker_group=maker_label,
            maker_evidence=makers,execution_channel=channel,receipts=t['receipts'],
            missing=[k for k,v in [('fair_combo_prob',fair),('realized_fill_mult',realized)] if v is None])
        out.append(r)
    return out

def summarize(rows):
    good=[r for r in rows if r['fill_over_fair'] is not None and r['credible']]
    stake=sum(r['stake'] or 0 for r in good)
    drag=sum(r['dollar_drag'] or 0 for r in good)
    return dict(tickets=len(rows),computed=len(good),coverage=cov(len(good),len(rows)),
        excluded_not_credible=sum(not r['credible'] for r in rows),
        mean_fair_combo_mult=mean([r['fair_combo_mult'] for r in good]),
        median_fair_combo_mult=statistics.median([r['fair_combo_mult'] for r in good]) if good else None,
        mean_realized_fill_mult=mean([r['realized_fill_mult'] for r in good]),
        median_realized_fill_mult=statistics.median([r['realized_fill_mult'] for r in good]) if good else None,
        mean_haircut_pct=mean([r['combo_haircut_pct'] for r in good]),
        median_haircut_pct=statistics.median([r['combo_haircut_pct'] for r in good]) if good else None,
        mean_prefee_haircut_pct=mean([r['prefee_haircut_pct'] for r in good]),
        stake=stake,dollar_drag=drag,stake_weighted_haircut_pct=100*drag/stake if stake else None)

def grouped(rows,key):
    gs=collections.defaultdict(list)
    for r in rows:gs[r[key]].append(r)
    return {k:summarize(v) for k,v in sorted(gs.items(),key=lambda kv:(-len(kv[1]),kv[0]))}

def report(rows,receipt_files):
    known=sum(r['maker_id'] is not None for r in rows)
    return dict(summary=summarize(rows),by_maker=grouped(rows,'maker_group'),
        by_execution_channel=grouped(rows,'execution_channel'),
        by_fair_basis=grouped(rows,'fair_basis'),
        maker_coverage=cov(known,len(rows)),receipt_files_scanned=receipt_files,
        definitions=dict(
            fair_combo_prob='Product of all leg side asks (independence baseline). Falls back to logged posted price or calibrated probabilities only when leg asks are incomplete; see fair_basis.',
            realized_fill_mult='Contracts (full winning payout) divided by all-in stake. This is the entry fill multiplier, not the cash returned after settlement.',
            combo_haircut_pct='100 * (1 - realized_fill_mult / fair_combo_mult); positive means worse execution.',
            dollar_drag='stake * (1 - fill_over_fair): expected dollar cost if each leg were fairly priced at its ask.',
            maker='Accepted quote creator_id or explicit receipt maker. rfq_creator_id is our own requesting account and is not used as the maker.'),
        missing_field_recommendation=dict(
            field='chosen_quote.creator_id',
            also_log=['maker_id','rfq_id','quote_id','quote created_ts','accepted quote price','fill_id','contracts','fee'],
            reason='Many receipts and API-backfilled fills omit the accepted quote creator. Save the accepted quote object on every fill; do not substitute rfq_creator_id.'))
