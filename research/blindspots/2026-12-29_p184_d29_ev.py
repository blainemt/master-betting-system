import json,math
# Pass 184: EV of D29 placed tickets under the placer's own leg_policy_v2 cal_p (independence), vs ask product and fill.
tot_s=tot_ask=tot_cal=tot_raw=0
with open("data/real_kalshi_combos.jsonl") as fh:
    for i,l in enumerate(fh,1):
        if i<2473: continue
        d=json.loads(l)
        if d.get("event")!="combo_fill" or not str(d.get("tag","")).startswith("D29_"): continue
        L=d["legs"]; s=d.get("all_in") or d.get("stake"); f=d.get("fill_multiple")
        pa=math.prod(g["side_ask"] for g in L)
        pc=math.prod(g["cal_p"] for g in L) if all(g.get("cal_p") is not None for g in L) else None
        prw=math.prod(g["raw_model_p"] for g in L) if all(g.get("raw_model_p") is not None for g in L) else None
        evc=(pc*f*s) if pc else None
        print(f"{d['tag']:26s} n={len(L):3d} stake={s:.4f} tgt={d.get('target_multiple')} posted={d.get('posted_mult')} fill={f} 1/askprod={1/pa:.1f} 1/calprod={(1/pc if pc else float('nan')):.1f} EV_ask={pa*f*s:.3f} EV_cal={(evc if evc else float('nan')):.3f} EVper$_cal={(pc*f if pc else float('nan')):.3f}")
        tot_s+=s; tot_ask+=pa*f*s; tot_cal+=(evc or 0)
print(f"TOTAL stake {tot_s:.4f} EV@ask {tot_ask:.3f} EV@cal_p {tot_cal:.3f}")
