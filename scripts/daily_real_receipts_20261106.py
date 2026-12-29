"""Summarize the sealed Nov 5 Kalshi native settlement audit; no venue requests."""
import hashlib,json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
SOURCE=ROOT/'research/overnight_nov3/queue/nov5_real_legs_grade_20261105_2009/nov5_kalshi_legs_graded.json'
OUT=ROOT/'data/iteration/real_receipt_results_2026-11-06.json'
def main():
    d=json.loads(SOURCE.read_text())
    from scripts import fit_cal_blend as fc
    history=fc.load()
    prior=fc.fit([r for r in history if r['slate']<'2026-11-05'])
    tickets=[]
    for t in d['tickets']:
        tickets.append({k:t.get(k) for k in ('tag','market','order_id','placed_at','n_legs','stake','cost','fees','settled_payout_dollars','net_profit_dollars','outcome','leg_counts','miss_tickers','pending_tickers','receipt_path','legs_path','native_combo')})
    misses=[]
    for leg in d['legs']:
        if leg.get('outcome')!='miss':continue
        selection=next((x for x in leg.get('ticket_selections',[]) if x.get('probability_group')=='model_backed_uncertified'),None)
        selection=selection or next(iter(leg.get('ticket_selections',[])),None)
        src=selection.get('original_leg',{}) if selection else {}
        model=next((src.get(k) for k in ('model_prob','raw_model_p','raw_p','model_p','model') if src.get(k) is not None),None)
        side='over' if src.get('side','yes')=='yes' else 'under'
        market=leg.get('market_family','')
        calibrated=None
        if model is not None and leg.get('leg_type')=='prop':
            book=next((src.get(k) for k in ('book_prob','book_nv','market_nv') if src.get(k) is not None),None)
            calibrated=fc.apply(prior,dict(p=float(model),m=book,side=side,league=str(leg.get('sport','')).lower()))
        misses.append({'ticker':leg.get('ticker'),'title':leg.get('title'),'sport':leg.get('sport'),'market':leg.get('market_family'),
                       'matchup':leg.get('matchup'),'direction':leg.get('direction'),'start_pt':leg.get('start_pt'),
                       'model_prob':model,'calibrated_prob':calibrated,'book_prob':next((src.get(k) for k in ('book_prob','book_nv','market_nv') if src.get(k) is not None),None),
                       'kalshi_ask':next((src.get(k) for k in ('ask','ask_now','price') if src.get(k) is not None),None),
                       'actual_native':leg.get('native_expiration_value'),'official_result':leg.get('native_result'),
                       'root_cause':'market qualification' if model is None else 'noise',
                       'cause_note':'Exact native Kalshi ticker settlement; saved miss has no causal diagnosis. Market-mid probability is not admitted as Model. Calibrated probability is null when no independent raw model was saved.',
                       'tickets':leg.get('tickets'),'probability_groups':leg.get('probability_groups'),'grade_method':leg.get('grade_method')})
    # Source manifest and field-level result are copied from existing audit evidence.
    native_path=SOURCE.parent/'native_refresh.json'
    doc={'date':'2026-11-06','settlement_slate':'2026-11-05 PT','source':str(SOURCE.relative_to(ROOT)),
         'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'native_evidence_sha256':hashlib.sha256(native_path.read_bytes()).hexdigest(),
         'evidence_cutoff_pt':d.get('evidence_cutoff_pt'),'official_native_results':True,'tickets':tickets,'misses':misses,
         'summary':d['summary'],'pending':d.get('pending',[]),
         'note':'Derived only from the existing exact-ticker receipt/native settlement audit. No real_bets file was written; no order, RFQ, or network request was made.'}
    OUT.write_text(json.dumps(doc,indent=2)+'\n')
    print(json.dumps({'tickets':len(tickets),'outcomes':d['summary'].get('tickets'),'stake_all_in':d['summary'].get('stake_all_in_dollars'),
                      'net':d['summary'].get('settled_net_profit_dollars'),'pending_legs':len(d.get('pending',[])),'misses':len(misses)},indent=2))
if __name__=='__main__':main()
