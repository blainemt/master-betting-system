
import os, re, json, math, duckdb
import numpy as np
import pandas as pd
from collections import Counter, defaultdict

ROOT = "/workspace/master-betting"
os.chdir(ROOT)
OUT = "research/creative/work/gb206"
os.makedirs(OUT, exist_ok=True)

MON_MAP = {"JAN":1,"FEB":2,"MAR":3,"APR":4,"MAY":5,"JUN":6,"JUL":7,"AUG":8,"SEP":9,"OCT":10,"NOV":11,"DEC":12}

def parse_ticker(t):
    t = str(t or "")
    parts = t.split("-")
    series = parts[0].upper() if len(parts) > 0 else ""
    gk = parts[1].upper() if len(parts) > 1 else ""
    sub = parts[2].upper() if len(parts) > 2 else ""
    line_s = parts[3] if len(parts) > 3 else ""
    # Sport
    if "NCAAWB" in series: sport = "NCAAWB"
    elif "NCAAMB" in series or "NCAAB" in series or "CBB" in series: sport = "NCAAB"
    elif "NCAAF" in series: sport = "NCAAF"
    elif "NBA" in series: sport = "NBA"
    elif "NHL" in series: sport = "NHL"
    elif "NFL" in series: sport = "NFL"
    elif "MLB" in series: sport = "MLB"
    else: sport = "OTHER"
    is_prot = "PROT" in series
    # Market type
    s_clean = series.replace("PROT", "")
    if "TEAMTOTAL" in s_clean: mtype = "TEAMTOTAL"
    elif "TOTAL" in s_clean: mtype = "TOTAL"
    elif "SPREAD" in s_clean: mtype = "SPREAD"
    elif "GAME" in s_clean: mtype = "ML"
    elif "PTS" in s_clean: mtype = "PTS"
    elif "REB" in s_clean: mtype = "REB"
    elif "AST" in s_clean: mtype = "AST"
    elif "3PT" in s_clean: mtype = "3PT"
    elif "PRA" in s_clean: mtype = "PRA"
    elif "SOG" in s_clean: mtype = "SOG"
    elif "GOAL" in s_clean: mtype = "GOAL"
    elif "RECYDS" in s_clean: mtype = "RECYDS"
    elif "RSHYDS" in s_clean: mtype = "RSHYDS"
    elif "PASSYDS" in s_clean: mtype = "PASSYDS"
    elif "REC" in s_clean: mtype = "REC"
    elif "TD" in s_clean: mtype = "TD"
    else: mtype = s_clean
    # Date from game_key e.g. 26DEC01ATLMIA
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})([A-Z]+)$", gk)
    gdate, teams_str = None, ""
    if m:
        yy, mon, dd, teams_str = int(m.group(1)), MON_MAP.get(m.group(2), 1), int(m.group(3)), m.group(4)
        gdate = f"20{yy:02d}-{mon:02d}-{dd:02d}"
    # Line
    line = None
    if line_s:
        try: line = float(line_s)
        except:
            m2 = re.search(r"([0-9]+(?:\.[0-9]+)?)$", line_s)
            if m2: line = float(m2.group(1))
    elif sub:
        m2 = re.search(r"([0-9]+(?:\.[0-9]+)?)$", sub)
        if m2 and mtype in ("SPREAD", "TOTAL", "TEAMTOTAL"):
            line = float(m2.group(1))
    return dict(series=series, sport=sport, is_prot=is_prot, mtype=mtype, game_key=gk, game_date=gdate, teams_str=teams_str, sub=sub, line=line)

# 1. Read real_kalshi_combos.jsonl
orders_by_ticker = {}
settlements_by_ticker = {}
regrades_by_ticker = {}
leg_updates_by_ticker = {}

with open("data/real_kalshi_combos.jsonl") as f:
    for line in f:
        if not line.strip(): continue
        r = json.loads(line)
        ev = r.get("event", r.get("type", "order"))
        tk = r.get("ticker") or r.get("combo_ticker") or ""
        if ev in ("order", "combo_fill", "accept_fill", "accept_fill_reconstructed", "combo_placed"):
            if tk:
                prev = orders_by_ticker.get(tk, {})
                # Keep richest record (with legs)
                if r.get("legs") or not prev.get("legs"):
                    orders_by_ticker[tk] = {**prev, **r}
        elif ev == "settlement":
            if tk: settlements_by_ticker[tk] = r
        elif ev == "missed_legs_final_regrade":
            if tk: regrades_by_ticker[tk] = r
        elif ev == "leg_grades_update":
            if tk: leg_updates_by_ticker[tk] = r

print(f"Unique tickers: orders={len(orders_by_ticker)}, settlements={len(settlements_by_ticker)}, regrades={len(regrades_by_ticker)}, leg_updates={len(leg_updates_by_ticker)}")

# Reconcile tickets & extract all graded legs
ticket_rows = []
leg_rows = []

all_settled_tks = sorted(set(settlements_by_ticker.keys()) | set(regrades_by_ticker.keys()) | set(leg_updates_by_ticker.keys()))
for tk in all_settled_tks:
    s = settlements_by_ticker.get(tk, {})
    rg = regrades_by_ticker.get(tk, {})
    lu = leg_updates_by_ticker.get(tk, {})
    ord_r = orders_by_ticker.get(tk, {})

    won = rg.get("won", s.get("won"))
    stake = rg.get("stake") or lu.get("stake") or s.get("stake") or ord_r.get("stake") or 0.0
    try: stake = float(stake)
    except: stake = 0.0
    pnl = rg.get("pnl") if rg.get("pnl") is not None else (lu.get("pnl") if lu.get("pnl") is not None else s.get("pnl"))
    try: pnl = float(pnl) if pnl is not None else (0.0 if won is None else (-stake if not won else 0.0))
    except: pnl = 0.0
    slate_date = rg.get("slate_date") or lu.get("slate_date") or s.get("slate_date") or ord_r.get("slate_date") or ""
    tag = rg.get("tag") or lu.get("tag") or s.get("tag") or ord_r.get("tag") or ""

    # Determine legs list from order or settlement or regrade
    ord_legs = ord_r.get("legs") or s.get("legs") or []
    # Normalize missed legs from regrade (most authoritative) > leg_update > settlement
    missed_set = set()
    missed_meta = {}
    if rg and isinstance(rg.get("missed_legs_final"), list):
        for ml in rg["missed_legs_final"]:
            if isinstance(ml, dict) and ml.get("ticker"):
                key = (ml["ticker"], str(ml.get("side","yes")).lower())
                missed_set.add(key)
                missed_meta[key] = ml
    elif s and isinstance(s.get("missed_legs"), list):
        for ml in s["missed_legs"]:
            if isinstance(ml, dict) and ml.get("ticker"):
                key = (ml["ticker"], str(ml.get("side","yes")).lower())
                missed_set.add(key)
                missed_meta[key] = ml

    # Also parse string missed_legs from leg_grades_update if no structured missed_legs
    lu_missed_strs = lu.get("missed_legs", []) if isinstance(lu.get("missed_legs"), list) else []

    n_legs = rg.get("n_legs") or lu.get("n_legs") or s.get("n_legs") or len(ord_legs)
    n_missed = rg.get("n_missed_final") if rg.get("n_missed_final") is not None else (
               lu.get("n_missed") if lu.get("n_missed") is not None else (
               len(missed_set) if missed_set else (0 if won else None)))

    ticket_rows.append(dict(
        ticket_ticker=tk, slate_date=slate_date, tag=tag, won=won, stake=stake, pnl=pnl,
        n_legs=n_legs, n_missed=n_missed, has_ord_legs=len(ord_legs), has_regrade=bool(rg), has_lu=bool(lu)
    ))

    # Build leg-level records if we have structured order legs AND authoritative grading (either won=True, or rg present, or s has missed_legs)
    if ord_legs and (won is True or rg or (s and isinstance(s.get("missed_legs"), list))):
        # Count game/player multiplicity on this ticket
        gk_counts = Counter()
        pl_counts = Counter()
        parsed_ord = []
        for lg in ord_legs:
            if not isinstance(lg, dict): continue
            ltk = lg.get("ticker") or lg.get("market_ticker") or ""
            if not ltk: continue
            p = parse_ticker(ltk)
            gk_counts[p["game_key"]] += 1
            if p["is_prot"] or p["mtype"] in ("PTS","REB","AST","3PT","PRA","SOG","GOAL","RECYDS","RSHYDS","PASSYDS","REC"):
                pl_counts[(p["game_key"], p["sub"])] += 1
            parsed_ord.append((lg, ltk, p))

        n_m = max(1, len(missed_set))
        for lg, ltk, p in parsed_ord:
            side = str(lg.get("side") or "yes").lower()
            is_miss = (ltk, side) in missed_set
            # If won is True, all legs hit
            leg_won = True if won is True else (not is_miss)
            ask = lg.get("side_ask") or lg.get("ask") or lg.get("price")
            try: ask = float(ask) if ask is not None else None
            except: ask = None
            if ask is not None and ask > 1.0: ask = ask / 100.0
            mp = lg.get("model_p") or lg.get("cal_p") or lg.get("raw_model_p")
            try: mp = float(mp) if mp is not None else None
            except: mp = None
            leg_rows.append(dict(
                ticket_ticker=tk, slate_date=slate_date or p["game_date"] or "", tag=tag,
                ticket_won=won, ticket_stake=stake, ticket_n_legs=len(parsed_ord),
                ticket_n_missed=len(missed_set),
                dollar_loss_attr=(stake / n_m) if (not leg_won and not won) else 0.0,
                leg_ticker=ltk, side=side, leg_won=leg_won,
                ask=ask, model_p=mp,
                same_game_legs=gk_counts[p["game_key"]],
                same_player_legs=pl_counts[(p["game_key"], p["sub"])],
                **p
            ))
    elif rg and missed_set:
        # Even if order legs missing, still record missed legs for case review!
        n_m = len(missed_set)
        for (ltk, side), ml in missed_meta.items():
            p = parse_ticker(ltk)
            ask = ml.get("side_ask")
            try: ask = float(ask) if ask is not None else None
            except: ask = None
            leg_rows.append(dict(
                ticket_ticker=tk, slate_date=slate_date or p["game_date"] or "", tag=tag,
                ticket_won=False, ticket_stake=stake, ticket_n_legs=n_legs or 0,
                ticket_n_missed=n_m,
                dollar_loss_attr=(stake / n_m),
                leg_ticker=ltk, side=side, leg_won=False,
                ask=ask, model_p=None,
                same_game_legs=1, same_player_legs=1,
                **p
            ))

tdf = pd.DataFrame(ticket_rows)
ldf = pd.DataFrame(leg_rows)
print(f"\nTickets settled: {len(tdf)}, won={tdf['won'].sum()}, total_stake=${tdf['stake'].sum():.2f}, total_pnl=${tdf['pnl'].sum():.2f}")
print(f"Leg-level rows extracted: {len(ldf)} (won={ldf['leg_won'].sum()}, lost={(~ldf['leg_won']).sum()})")
print(f"Unique (leg_ticker, side) pairs: {ldf[['leg_ticker','side']].drop_duplicates().shape[0]} (unique lost={ldf[~ldf['leg_won']][['leg_ticker','side']].drop_duplicates().shape[0]})")
print("\nLeg hit rate by sport (all real tickets):")
print(ldf.groupby("sport").agg(n=("leg_won","size"), wins=("leg_won","sum"), hit=("leg_won","mean"), lost_dollars=("dollar_loss_attr","sum")).to_string())
print("\nLeg hit rate by sport x mtype (n>=10):")
g2 = ldf.groupby(["sport","mtype","side"]).agg(n=("leg_won","size"), losses=("leg_won", lambda s: (~s).sum()), hit=("leg_won","mean"), mean_ask=("ask","mean"), lost_dollars=("dollar_loss_attr","sum"))
print(g2[g2["n"]>=10].sort_values("lost_dollars", ascending=False).head(25).to_string())

tdf.to_parquet(f"{OUT}/stage1_real_tickets.parquet", index=False)
ldf.to_parquet(f"{OUT}/stage1_real_legs.parquet", index=False)
