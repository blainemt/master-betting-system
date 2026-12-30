from pathlib import Path
p=Path('/workspace/master-betting/research/live_tracker/compute.py')
s=p.read_text()
old='''    prod, fallback_unpriced = 1.0, 0
    for l in rem:
        if l.get('model_p') is not None:
            prod *= l['model_p']
'''
new='''    prod, fallback_unpriced = 1.0, 0
    live_adjusted = 0
    for l in rem:
        if l.get('model_p') is not None:
            mp_leg = l['model_p']
            # GB-198: a leg whose game is in progress must not keep its placement-time model_p.
            # If the placer stored a live model probability, use it only when it is current; otherwise,
            # when the live market price shows the leg is essentially decided (<=2% or >=98%) and the
            # stored model disagrees by >30pp, the stored model is stale: use the live price.
            pn = l.get('p_now')
            if pn is not None and l.get('state') == 'open' and (pn <= 0.02 or pn >= 0.98) and abs(pn - mp_leg) > 0.30:
                mp_leg = pn
                live_adjusted += 1
            prod *= mp_leg
'''
assert s.count(old)==1, s.count(old)
s=s.replace(old,new)
old2='''    r['model_fallback_unpriced'] = fallback_unpriced
'''
new2='''    r['model_fallback_unpriced'] = fallback_unpriced
    r['model_live_adjusted_legs'] = live_adjusted
'''
assert s.count(old2)==1
s=s.replace(old2,new2,1)
p.write_text(s); print('tracker patched')
