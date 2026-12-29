"""Conservative empirical combo markup, excluding fees; no network access."""
import glob,json,math,os
ROOT=os.path.dirname(os.path.dirname(__file__))
MIN_TICK=0.0005  # conservative current MVE floor assumption; not single-leg linear_cent
HISTORICAL_TICK=0.0001  # observed four-decimal MVE price precision; metadata unavailable
PATH=os.path.join(ROOT,'data/iteration/kalshi_combo_haircut_v1.json')
def fit():
    records=[json.loads(x) for x in open(os.path.join(ROOT,'data/real_kalshi_combos.jsonl')) if x.strip()]
    records += [dict(json.load(open(p)), result_file=os.path.relpath(p,ROOT)) for p in glob.glob(os.path.join(ROOT,'data/real_bets/*_result.json'))]
    seen=set(); table=[]
    for r in records:
        key=r.get('market_ticker') or r.get('ticker') or r.get('market') or r.get('order_id') or r['id']
        if key in seen: continue
        seen.add(key); legs=r.get('legs',[])
        if r.get('legs_file'):
            d=json.load(open(os.path.join(ROOT,r['legs_file']))); legs=d.get('legs',[]) if isinstance(d,dict) else d
        asks=[]
        for l in legs:
            a=next((l[k] for k in ('ask_at_build','entry_ask','yes_ask','ask') if l.get(k) is not None),None)
            if a is not None: asks.append(float(a)/100 if float(a)>1 else float(a))
        prod=math.prod(asks) if len(asks)==len(legs) and legs else r.get('prod_ask')
        fill=r.get('yes_price') or (r.get('cost',0)/r.get('contracts',1))
        live=bool(r.get('kind') == 'in-game' or r.get('in_game') or r.get('in_game_legs') or r.get('just_started_ok') or any(l.get('placed_in_game') or l.get('in_game') for l in legs))
        table.append(dict(id=r.get('id',key),n_legs=len(legs) or r.get('size'),product=prod,reported_product=r.get('prod_ask'),fill=fill,ratio=fill/prod if prod and fill else None,log_product=math.log(prod) if prod else None,live=live,legs_file=r.get('legs_file')))
    for row in table:
        row['tick_assumed']=HISTORICAL_TICK
        row['tick_bound']=bool(row['product']<HISTORICAL_TICK or math.isclose(row['fill'],MIN_TICK,abs_tol=1e-10) or math.isclose(row['fill'],HISTORICAL_TICK,abs_tol=1e-10))
    clean=[r for r in table if r['ratio'] is not None and not r['tick_bound']]
    bands={}
    for name,large in [('le20',False),('gt20',True)]:
        observed=[r for r in clean if (r['n_legs']>20)==large]
        pregame=[r for r in observed if not r['live']]
        used=pregame or observed
        bands[name]=dict(ratio=max([1]+[r['ratio'] for r in used]),n=len(used),pregame_n=len(pregame),source='pregame' if pregame else 'live fallback: no clean pregame observations')
    out=dict(raw=table,n=len(table),bands=bands,min_tick=MIN_TICK,historical_tick_assumed=HISTORICAL_TICK,
             tick_evidence='Snapshot raw_json linear_cent price_ranges step=0.0100 (e.g. KXNFLTOTAL-26OCT29CARGB-69); raw MVE fills include 0.0011, 0.0013 and 0.0005 but no saved MVE price_ranges. Historical 0.0001 increment is assumed from observed precision, not verified minimum. Current planning floor 0.0005 per A2; historical 0.000447 product retained under historical assumption.',
             method='Clean maximum within leg-count band; pregame only where available. Exclude tick-bound fills. No statistical coverage; fees excluded.')
    json.dump(out,open(PATH,'w'),indent=1); return out
def haircut(product,n_legs):
    try: return max(1,json.load(open(PATH))['bands']['gt20' if n_legs>20 else 'le20']['ratio'])
    except OSError: return float('inf')
if __name__=='__main__': print(fit()['bands'])
