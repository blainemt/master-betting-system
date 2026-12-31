"""Capture every dropped prewarm leg for telemetry without changing the published pool."""
from __future__ import annotations

import re
from collections import defaultdict

from .games import market_info
from .pregame_full import first, num
from .schema import sport_from_ticker

FIELDS = (
 "ticker","market_ticker","event_ticker","side","kind","sport","series","game_key",
 "player","player_name","team","player_team","line","floor_strike","rung","main_line",
 "model_p","p_cal","p_recal","best_p","sharp_p","side_ask","ask","side_bid","bid","spread",
 "volume","open_interest","prob_source","model_source","model_market","model_generated",
 "start_utc","game_tip_utc","tip","tip_ts","tip_pt","commence_time","sharp_commence_utc",
 "occurrence_utc","start_source","phase","protected","minutes_forecast","projected_minutes",
 "projected_minutes_adjusted","proj_min","proj_minutes","pmf_at_n","pmf",
 "yes_sub_title","title","market_title","espn_event_id","start_iso","start_time","game_time_pt",
 "reason","reasons","drop_reason","stage","injury_status","agent","maker_agent","maker","bot","owner_bot",
 "attributed_agent","agent_attribution","side_first","skip_agent",
)
MARKET_FIELDS=(
 "ticker","event_ticker","yes_ask_dollars","yes_bid_dollars","no_ask_dollars","no_bid_dollars",
 "floor_strike","occurrence_datetime","status","yes_sub_title","title","volume_fp","volume",
 "open_interest_fp","open_interest",
)

def compact(l):
    return {k:l[k] for k in FIELDS if k in l and l[k] is not None}

def reason_of(l, stage):
    r=l.get("reason")
    if r is None or r=="":
        r=l.get("reasons")
    if r is None or r=="" or r==[]:
        r=l.get("drop_reason") or stage
    if isinstance(r,(list,tuple)):
        return "; ".join(str(x) for x in r) or str(stage)
    return str(r)

def _side(l):
    return str(l.get("side") or "unknown").lower()

def kind_of(series, tk=""):
    s=str(series or tk.split("-")[0]).upper()
    if "PROT" in s:
        return "prot_prop"
    if s.endswith("TEAMTOTAL"):
        return "team_total"
    if s.endswith("TOTAL"):
        return "game_total"
    if s.endswith("SPREAD"):
        return "spread"
    if s.endswith("GAME"):
        return "moneyline"
    return None

def from_market(m, side, series=None):
    tk=str(m.get("ticker") or "")
    kind=kind_of(series,tk)
    ask=num(m.get("yes_ask_dollars" if side=="yes" else "no_ask_dollars")) if side in ("yes","no") else None
    bid=num(m.get("yes_bid_dollars" if side=="yes" else "no_bid_dollars")) if side in ("yes","no") else None
    d={"ticker":tk,"market_ticker":tk,"event_ticker":m.get("event_ticker"),"side":side,
       "sport":sport_from_ticker(tk),"series":series or tk.split("-")[0],"kind":kind,
       "side_ask":ask,"side_bid":bid,
       "spread":round(ask-bid,4) if ask is not None and bid is not None else None,
       "floor_strike":m.get("floor_strike"),"start_utc":m.get("occurrence_datetime"),
       "start_source":"kalshi_occurrence_datetime(unreliable)",
       "volume":num(first(m.get("volume_fp"),m.get("volume"))),
       "open_interest":num(first(m.get("open_interest_fp"),m.get("open_interest")))}
    if kind=="prot_prop":
        title=str(m.get("yes_sub_title") or m.get("title") or "")
        d["player"]=title.split(":")[0].strip() or None
        mm=re.search(r"(\d+(?:\.\d+)?)\+",title)
        fs=num(m.get("floor_strike"))
        if mm:
            d["rung"]=float(mm.group(1))
        elif fs is not None:
            import math
            d["rung"]=float(math.floor(fs)+1)
    elif kind in ("spread","game_total","team_total"):
        fs=num(m.get("floor_strike"))
        if fs is None:
            th=market_info(tk).get("threshold")
            fs=float(th)-0.5 if th is not None else None
        d["line"]=fs
    return {k:v for k,v in d.items() if v is not None}

def capture(latest, markets_by_series, cands, rejected, drop_collapse, inj_drop=(), include_ncaab=True):
    """Freeze the decision-time inputs. This performs no database reads or model calls."""
    dd=latest.get("dropped_detail") or {}
    drops={k:[compact(x) if isinstance(x,dict) else x for x in v]
           for k,v in dd.items() if isinstance(v,list)}
    drops["price_or_rules"]=[dict(x) for x in rejected or []]
    drops["collapse"]=[dict(x) for x in drop_collapse or []]
    drops["injury_out"]=[dict(compact(x),reason="player injury status: "+str(x.get("injury_status")),
                             stage="injury_out") for x in inj_drop or []]

    markets=[]
    for series,ms in (markets_by_series or {}).items():
        for m in ms or []:
            if isinstance(m,dict) and m.get("ticker"):
                row={k:m[k] for k in MARKET_FIELDS if k in m and m[k] is not None}
                row["_series"]=series
                markets.append(row)
    pool={k:v for k,v in latest.items() if k not in (
        "legs","dropped_detail","no_high_tiebreak_legs","watch_items","placer_command")}
    pool["legs"]=[compact(x) for x in latest.get("legs") or [] if isinstance(x,dict)]
    pool["dropped_detail"]=drops
    pool["_capture"]={
        "candidates":[compact(x) for x in cands or [] if isinstance(x,dict)],
        "markets":markets,
        "include_ncaab":bool(include_ncaab),
    }
    return pool

def _game(tk):
    p=str(tk or "").split("-")
    return (sport_from_ticker(tk),p[1]) if len(p)>1 else None

def expand(latest):
    """Join dropped records with the full candidate or market as captured at decision time."""
    cap=latest.get("_capture")
    result=dict(latest)
    result.pop("_capture",None)
    dd={k:list(v) for k,v in (latest.get("dropped_detail") or {}).items() if isinstance(v,list)}
    kept=[dict(x) for x in latest.get("legs") or [] if isinstance(x,dict)]

    candidates={}
    markets={}
    if isinstance(cap,dict):
        for m in cap.get("markets") or []:
            markets[str(m.get("ticker"))]=m
        for c in cap.get("candidates") or []:
            candidates[(str(c.get("ticker") or c.get("market_ticker")),_side(c))]=dict(c)

    # Reconstruct prices/players for price-rejected markets in the background worker.
    for stage,items in dd.items():
        new=[]
        for x in items:
            if not isinstance(x,dict):
                continue
            tk=str(x.get("ticker") or x.get("market_ticker") or "")
            side=_side(x)
            base={}
            m=markets.get(tk)
            if m:
                base=from_market(m,side,m.get("_series"))
            c=candidates.get((tk,side)) or candidates.get((tk,"unknown"))
            if c is None and side=="unknown":
                hits=[v for (t,_),v in candidates.items() if t==tk]
                if len(hits)==1:
                    c=hits[0]
            if c:
                base.update({k:v for k,v in c.items() if v is not None})
            base.update({k:v for k,v in x.items() if v is not None})
            r=reason_of(base,stage)
            base["reason"]=r
            base.setdefault("stage",stage)
            new.append(base)
        dd[stage]=new

    # Account for additional exclusions that the pool builder did not previously count.
    if isinstance(cap,dict):
        accounted={(str(x.get("ticker") or x.get("market_ticker")),_side(x)) for x in kept}
        for items in dd.values():
            for x in items:
                accounted.add((str(x.get("ticker") or x.get("market_ticker")),_side(x)))
        extra=[]
        for (tk,side),c in candidates.items():
            if (tk,side) not in accounted:
                stage="alternate_conflict"
                reason="candidate removed during alternate-rung filtering"
                if latest.get("_all_rungs"):
                    reason="candidate not retained by all-rungs selection"
                extra.append(dict(c,reason=reason,stage=stage))
                accounted.add((tk,side))
        if extra:
            dd.setdefault("alternate_conflict",[]).extend(extra)

        unscored=[]
        for tk,m in markets.items():
            series=m.get("_series") or tk.split("-")[0]
            kind=kind_of(series,tk)
            sp=sport_from_ticker(tk)
            if not kind or sp=="other":
                continue
            sides=("no","yes") if kind=="team_total" else (("yes",) if kind in ("prot_prop","moneyline") else ("no",))
            for side in sides:
                if (tk,side) in accounted:
                    continue
                if m.get("status") not in ("active","open"):
                    reason="market status: "+str(m.get("status"))
                elif sp=="NCAAB" and kind=="prot_prop":
                    reason="NCAAB player props are not built by prewarm_pool"
                elif sp=="NCAAB" and not cap.get("include_ncaab",True):
                    reason="NCAAB disabled for this pool"
                else:
                    reason="market not converted into a pool candidate"
                unscored.append(dict(from_market(m,side,series),reason=reason,stage="market_excluded"))
                accounted.add((tk,side))
        if unscored:
            dd.setdefault("market_excluded",[]).extend(unscored)

    # Share verified game start times already captured by the same pool.
    game_times={}
    for x in list(kept)+list(candidates.values()):
        gk=_game(x.get("ticker") or x.get("market_ticker"))
        if not gk:
            continue
        for k in ("game_tip_utc","sharp_commence_utc"):
            if x.get(k):
                game_times.setdefault(gk,(k,x[k]))
                break
    for items in dd.values():
        for x in items:
            gk=_game(x.get("ticker") or x.get("market_ticker"))
            shared=game_times.get(gk)
            if shared and not x.get("game_tip_utc"):
                k,v=shared
                if not x.get(k):
                    x[k]=v
    result["legs"]=kept
    result["dropped_detail"]=dd
    return result
