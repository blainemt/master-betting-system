import json, glob
from research.live_snipe import leg_policy_v2 as lp

# Load volume & open_interest from research/creative/work/dec30/*.json (and shadow_markets fallback)
vol_map = {}
for pat in ("research/creative/work/dec30/*.json", "research/creative/work/shadow_markets/*.json"):
    for p in sorted(glob.glob(pat)):
        try:
            ms = json.load(open(p))
            for m in ms:
                tk = m.get("ticker")
                if tk:
                    v = m.get("volume_fp") if m.get("volume_fp") is not None else m.get("volume")
                    oi = m.get("open_interest_fp") if m.get("open_interest_fp") is not None else m.get("open_interest")
                    vol_map[tk] = (float(v or 0), float(oi or 0))
        except Exception:
            pass

pool = json.load(open("data/prewarm_pool/latest_pool.json"))
legs = pool.get("legs", [])
cands = []
for l in legs:
    d = dict(l)
    ask = d.get("side_ask")
    mp = d.get("model_p") or d.get("best_p")
    sp = d.get("spread")
    if ask is None or mp is None: continue
    if not (0.85 <= float(ask) <= 0.98): continue
    if float(mp) < 0.85: continue
    if sp is not None and float(sp) > 0.04 + 1e-9: continue
    d["model_p"] = float(mp)
    d["side_ask"] = float(ask)
    if d["ticker"] in vol_map:
        d["volume"], d["open_interest"] = vol_map[d["ticker"]]
    cands.append(d)

n_with_vol = sum(1 for c in cands if c.get("volume") is not None)
n_zero_liq = sum(1 for c in cands if lp._is_zero_liquidity(c))
print(f"Dec 30 eligible candidates (>=0.85, spread<=0.04): {len(cands)} | matched vol/OI: {n_with_vol} | zero-liquidity ghost books: {n_zero_liq}")

ladder = [50, 100, 250, 500, 1000]
cfg_off = lp.load_cfg(); cfg_off["liquidity_preference"] = False
cfg_on  = lp.load_cfg(); cfg_on["liquidity_preference"] = True

rungs_off, info_off = lp.build_ladder(cands, ladder, cfg_off)
rungs_on,  info_on  = lp.build_ladder(cands, ladder, cfg_on)

diffs = {}
for t in ladder:
    t_off = [(l["ticker"], l["side"], l["side_ask"], l.get("volume")) for l in rungs_off[t]]
    t_on  = [(l["ticker"], l["side"], l["side_ask"], l.get("volume")) for l in rungs_on[t]]
    set_off = {(x[0], x[1]) for x in t_off}
    set_on  = {(x[0], x[1]) for x in t_on}
    z_off = sum(1 for l in rungs_off[t] if lp._is_zero_liquidity(l))
    z_on  = sum(1 for l in rungs_on[t] if lp._is_zero_liquidity(l))
    changed = sorted(set_off ^ set_on)
    diffs[t] = {
        "n_off": len(t_off), "n_on": len(t_on),
        "zero_liq_off": z_off, "zero_liq_on": z_on,
        "dropped_ghosts": sorted(set_off - set_on),
        "added_traded": sorted(set_on - set_off),
        "est_win_p_off": info_off[t]["est_win_p"],
        "est_win_p_on": info_on[t]["est_win_p"],
    }
    print(f"  Tier {t:4d}x: legs {len(t_off)}->{len(t_on)} | zero_liq {z_off}->{z_on} | swapped={len(set_off - set_on)} | est_win_p {info_off[t]['est_win_p']}->{info_on[t]['est_win_p']}")

json.dump(diffs, open("research/creative/thin_markets/dryrun_diff_dec30.json", "w"), indent=2)
