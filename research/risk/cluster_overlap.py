#!/usr/bin/env python3
"""Read-only: cluster placed tickets for one slate date by leg overlap (> THRESH of the smaller
ticket's legs shared, connected components). Prints effective_n_bets and summed stake per cluster.
usage: cluster_overlap.py [YYYY-MM-DD] [thresh=0.5]

Core functions live in research/risk/overlap.py (shared with the placer).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from research.risk.overlap import load_filled_same_day, clusters_by_overlap, effective_n_bets, COMBOS_JSONL
date=sys.argv[1] if len(sys.argv)>1 else '2026-12-03'
th=float(sys.argv[2]) if len(sys.argv)>2 else 0.5
# jsonl only, same source as the original readout
Tlist=load_filled_same_day(slate_date=date, sources=('jsonl',), jsonl_path=COMBOS_JSONL, placed_dir=None, receipts_dir=None)
# drop tickets whose slate_date is not exactly `date` (loader unions ET/PT today)
Tlist=[t for t in Tlist if (t.get('slate_date') or str(t.get('ts_pt',''))[:10])==date]
# Supplement: the shared loader requires placed+fills, but some placers (e.g. Dec 8 FW1-FW3/FX1-FX3,
# dec08_hp/pp3.py) log only order_id + order_status. Union every non-paper jsonl row for this date
# (slate_date, else ts_pt date) that has legs and any placement marker, de-duplicated by order_id/tag.
import json
from research.risk.overlap import leg_set, game_set
_seen={t.get('order_id') for t in Tlist if t.get('order_id')}|{'tag:'+str(t.get('tag')) for t in Tlist if t.get('tag')}
for line in open(COMBOS_JSONL):
    try: d=json.loads(line)
    except Exception: continue
    if (d.get('slate_date') or str(d.get('ts_pt',''))[:10])!=date or d.get('paper') or d.get('event') or d.get('is_correction'): continue
    placed=d.get('placed') or d.get('fills') or (d.get('order_id') and str(d.get('order_status','')).lower() in ('executed','filled','')) 
    L=d.get('legs') or []
    if not placed or not L: continue
    oid=d.get('order_id'); tg=d.get('tag') or d.get('ticket_id')
    if (oid and oid in _seen) or ('tag:'+str(tg)) in _seen: continue
    ls=leg_set(L)
    if not ls: continue
    _seen.add(oid); _seen.add('tag:'+str(tg))
    Tlist.append({'tag':tg,'order_id':oid,'legs':ls,'games':game_set(L),'stake_allin':float(d.get('stake_allin') or d.get('cost') or 0),
                  'cal_joint':float(d.get('cal_joint_p') or d.get('cal_joint') or 0),'payout':float(d.get('payout_if_win') or d.get('contracts') or 0),
                  'slate_date':d.get('slate_date'),'ts_pt':d.get('ts_pt') or ''})
# Supplement 2 (Dec 10 2026, Risk & Bankroll): the jsonl holds some tickets only as event rows
# ('accept_fill_reconstructed', no legs; e.g. GB50-GB1000 whose placer wrote no jsonl row). The shared loader and the
# loop above skip them, so they were uncounted. Join each such row (TRUE all-in over every order on the ticker, from
# GET /portfolio/fills) to its legs in data/real_bets/dec??_<TAG>_receipt.json. Never use the receipt's own stake:
# receipts list only the first order (GB250 receipt $1.027 vs $3.5803 filled).
import glob
RB=os.path.join(os.path.dirname(COMBOS_JSONL),'real_bets')
def _public_combo_legs(ticker):
    """Legs of a combo market from the public (unauthenticated) GET /markets/{ticker}. Returns [] on failure."""
    if not ticker or 'MVE' not in ticker: return []
    try:
        import urllib.request
        req=urllib.request.Request('https://api.elections.kalshi.com/trade-api/v2/markets/'+ticker, headers={'User-Agent':'risk-bankroll-readonly'})
        with urllib.request.urlopen(req, timeout=15) as r:
            cs=(json.load(r).get('market') or {}).get('custom_strike') or {}
        mk=[x for x in (cs.get('Associated Markets') or '').split(',') if x]
        sd=(cs.get('Associated Market Sides') or '').split(',')
        return [{'ticker':m,'side':(sd[i] if i < len(sd) and sd[i] else 'yes')} for i,m in enumerate(mk)]
    except Exception:
        return []
def _pc(L):
    ps=[l.get('p_cal') for l in L]
    return None if any(x is None for x in ps) else __import__('math').prod(ps)
_seen2={t.get('order_id') for t in Tlist if t.get('order_id')}|{'tag:'+str(t.get('tag')) for t in Tlist if t.get('tag')}
_recon=0
for line in open(COMBOS_JSONL):
    try: d=json.loads(line)
    except Exception: continue
    if d.get('event')!='accept_fill_reconstructed' or d.get('paper') or str(d.get('slate_date') or d.get('ts_pt',''))[:10]!=date: continue
    tg=d.get('tag') or d.get('ticket_id')
    if ('tag:'+str(tg)) in _seen2 or (d.get('order_id') and d.get('order_id') in _seen2): continue
    # BUG-035: prefer this slate's receipt (dec10_GB50_...) so a later dec11_GB50 cannot be joined to the wrong day
    _pref=__import__('datetime').date.fromisoformat(date).strftime('%b%d').lower()
    hits=sorted(glob.glob(os.path.join(RB,'%s_%s_receipt.json'%(_pref,tg))))
    if not hits:
        _h=glob.glob(os.path.join(RB,'*_%s_receipt.json'%tg)); hits=_h if len(_h)==1 else []
    if hits:
        try: L=json.load(open(hits[0])).get('legs') or []
        except Exception: L=[]
    else:
        # Dec 16 2026 (Risk & Bankroll): Dec 14/15 untracked fills were reconstructed WITH their legs inline
        # (public combo-market legs) and have no receipt file, so the receipt join dropped all 6 of them
        # (Dec 14 and Dec 15 printed 0 tickets). Fall back to the row's own legs.
        L=d.get('legs') or []
    if not L:
        # Dec 16 2026 6 PM PT (Risk & Bankroll): Results & Grading reconstructed the untracked 5:38 PM VIVKZAHDM fill
        # WITHOUT legs (and no receipt exists), so the row was dropped and Dec 16 printed 16 rows instead of 17.
        # Fall back to the public combo market's leg list (unauthenticated GET, read-only).
        L=_public_combo_legs(d.get('ticker') or d.get('mve') or '')
    if not L: continue
    ls=leg_set(L)
    if not ls: continue
    _seen2.add('tag:'+str(tg)); _recon+=1
    cj=_pc(L)
    Tlist.append({'tag':tg,'order_id':d.get('order_id'),'legs':ls,'games':game_set(L),'stake_allin':float(d.get('stake_allin') or d.get('allin') or d.get('actual_allin_cost') or 0),
                  'cal_joint':float(cj or 0),'payout':float(d.get('payout') or d.get('contracts') or 0),
                  'slate_date':d.get('slate_date'),'ts_pt':d.get('ts_pt') or '','n_orders':d.get('n_orders')})
if _recon: print(f"[loader] +{_recon} ticket(s) joined from accept_fill_reconstructed rows (receipt legs, or inline legs when no receipt exists; stake = true all-in from fills)")
# BUG-035 (Bugs, Dec 10 2026): a row with no cal_joint_p was counted as cal_joint 0 -> policy EV $0.00.
# Rebuild from leg-level calibrated p when present; otherwise mark the ticket's EV unknown (raw-model EV shown separately).
from research.risk.ticket_ev import fill_cal_joint
_LEGS={}
for line in open(COMBOS_JSONL):
    try: d=json.loads(line)
    except Exception: continue
    if not d.get('legs'): continue
    for k in (d.get('order_id'), 'tag:'+str(d.get('tag') or d.get('ticket_id'))):
        if k and k not in _LEGS: _LEGS[k]=d['legs']
for t in Tlist:
    fill_cal_joint(t, _LEGS.get(t.get('order_id')) or _LEGS.get('tag:'+str(t.get('tag'))))
clusters=clusters_by_overlap(Tlist, thresh=th)
stake=sum(t['stake_allin'] for t in Tlist)
EV=sum(t['cal_joint']*t['payout'] for t in Tlist)
_unk=[t for t in Tlist if not t.get('cal_known')]
if _unk:
    _rw=[t for t in _unk if t.get('raw_joint') is not None]
    print("WARNING: %d/%d ticket(s) have NO calibrated joint p ($%.2f stake); policy_EV below covers only the %d calibrated ticket(s). RAW-model EV (not calibrated) for the unknown ones: $%.2f over %d ticket(s): %s" % (
        len(_unk), len(Tlist), sum(t['stake_allin'] for t in _unk), len(Tlist)-len(_unk), sum(t['raw_joint']*t['payout'] for t in _rw), len(_rw), ','.join(str(t.get('tag')) for t in _unk)))
print(f"date={date} thresh={th} tickets={len(Tlist)} stake=${stake:.2f} effective_n_bets={effective_n_bets(Tlist, thresh=th)}")
print(f"policy_EV (cal_joint x payout) ${EV:.2f} on ${stake:.2f} all-in = {EV/stake*100 if stake else 0:.0f}% of stake, policy P&L ${EV-stake:+.2f}{' [EXCLUDES %d uncalibrated ticket(s), EV UNKNOWN not 0; see WARNING]' % len(_unk) if _unk else ''}")
for v in sorted(clusters, key=lambda c: -len(c)):
    st=sum(t['stake_allin'] for t in v)
    ev=sum(t['cal_joint']*t['payout'] for t in v)
    allg=set().union(*[t['legs'] for t in v]) if v else set()
    shared=set.intersection(*[t['legs'] for t in v]) if v else set()
    tags=','.join(t['tag'] or '?' for t in v)
    print(f"  cluster n={len(v)} stake=${st:.2f} policy_EV=${ev:.2f}{' (EV UNKNOWN: uncalibrated)' if any(not t.get('cal_known') for t in v) else ''} distinct_legs={len(allg)} shared_by_all={len(shared)} tags={tags}")

# --- Game-level clustering (restored Dec 3 11:40 PM PT; Blindspots a49d280f9). Different lines on the same
# game die together, so ruin math uses clusters on game-set overlap (> th of the smaller ticket's games).
def _uf(items, linked):
    par=list(range(len(items)))
    def f(x):
        while par[x]!=x: par[x]=par[par[x]]; x=par[x]
        return x
    for i in range(len(items)):
        for j in range(i+1,len(items)):
            if linked(items[i],items[j]): par[f(i)]=f(j)
    C={}
    for i in range(len(items)): C.setdefault(f(i),[]).append(items[i])
    return list(C.values())
def _tg(v): return ','.join(t['tag'] or '?' for t in v)
GC=_uf([t for t in Tlist if t['games']], lambda a,b: len(a['games']&b['games'])/min(len(a['games']),len(b['games']))>th)
print(f"GAME-LEVEL: effective_n_bets_by_game={len(GC)} (game-set overlap > {th}); ruin math uses these")
for v in sorted(GC, key=lambda c:-len(c)):
    print(f"  game-cluster n={len(v)} stake=${sum(t['stake_allin'] for t in v):.2f} tags={_tg(v)}")
E2={}
for t in Tlist:
    for g in t['games']: E2.setdefault(g,[]).append(t)
print("PER-GAME KILL EXPOSURE (tickets and stake that die if this game goes against the slate), top 15:")
for g,v in sorted(E2.items(), key=lambda kv:-sum(t['stake_allin'] for t in kv[1]))[:15]:
    st=sum(t['stake_allin'] for t in v)
    print(f"  {g}: {len(v)}/{len(Tlist)} tickets ${st:.2f} ({st/stake*100 if stake else 0:.0f}% of stake)")

# --- Shared cores (Dec 3 11:40 PM PT; Blindspots 5c370756d). Any identical leg set of size >= 2 held by
# 2+ tickets is a shared core: those tickets can die together on it. Single-leg shares are not counted.
cores=set()
for i,a in enumerate(Tlist):
    for b in Tlist[i+1:]:
        sh=frozenset(a['legs']&b['legs'])
        if len(sh)>=2: cores.add(sh)
rows=[]
for c in cores:
    h=[t for t in Tlist if c<=t['legs']]
    rows.append((len(h),len(c),sum(t['stake_allin'] for t in h),h))
rows.sort(key=lambda r:(-r[0],-r[1]))
CC=_uf(Tlist, lambda a,b: len(a['legs']&b['legs'])>=2)
print(f"SHARED CORES (>=2 identical legs): {len(rows)} distinct cores; core-linked groups={len(CC)}")
seen=set()
for n,k,st,h in rows:
    key=tuple(t['tag'] for t in h)
    if key in seen: continue
    seen.add(key)
    print(f"  {n} tickets hold the same {k}-leg core, ${st:.2f}: {_tg(h)}")
    if len(seen)>=15: break
print("LARGEST SHARED CORES held by 3+ tickets (by core size), top 10:")
seen=set()
for n,k,st,h in sorted([r for r in rows if r[0]>=3], key=lambda r:(-r[1],-r[0])):
    key=tuple(t['tag'] for t in h)
    if key in seen: continue
    seen.add(key)
    print(f"  {k}-leg core held by {n} tickets, ${st:.2f}: {_tg(h)}")
    if len(seen)>=10: break
