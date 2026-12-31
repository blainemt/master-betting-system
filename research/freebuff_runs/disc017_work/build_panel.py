#!/usr/bin/env python3
"""DISC-017 prep: build compact real-combo fill + matched leg-ask panel (read-only derived inputs)."""
import json, re, os
from collections import defaultdict
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
WORK = f"{ROOT}/research/freebuff_runs/disc017_work"
LEGS = f"{WORK}/data/kalshi_combo_legs.parquet"
COMBOS = f"{ROOT}/data/real_kalshi_combos.jsonl"
F3 = f"{ROOT}/research/freebuff_runs/disc016_work/f3_selected.parquet"
FSLEGS = f"{ROOT}/research/freebuff_runs/fs_parlay_legs.parquet"
OUT = f"{WORK}/disc017_panel.parquet"

def taker_fee(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def parse_leg_ticker(mt):
    parts = str(mt).split("-")
    series = parts[0]
    dc = game = entity = tail = ""
    if len(parts) >= 3:
        seg = parts[1]
        m = re.match(r"^(\d{2}[A-Z]{3}\d{2})(.*)$", seg)
        if m:
            dc, game = m.group(1), m.group(2)
        else:
            game = seg
        entity = parts[2]
        tail = "-".join(parts[3:]) if len(parts) > 3 else ""
    return series, dc, game, entity, tail

def parse_ts(v):
    if v is None:
        return None
    s = str(v)
    if not s or s == "None":
        return None
    try:
        t = pd.Timestamp(s)
        if t.tzinfo is None:
            t = t.tz_localize("UTC")
        return t.tz_convert("UTC")
    except Exception:
        return None

def rec_fill(r):
    ev = str(r.get("event") or "")
    if ev in ("close", "settlement", "missed_legs_final_regrade", "leg_grades_update",
              "leg_grades", "ev_correction", "correction", "fill_reconciliation",
              "ticket_dead_unsettled"):
        return None
    if r.get("row_type"):
        return None
    contracts = r.get("contracts")
    price = src = None
    if r.get("yes_price") is not None:
        price = float(r["yes_price"]); src = "yes_price"
    elif r.get("fill_yes_price") is not None:
        price = float(r["fill_yes_price"]); src = "fill_yes_price"
    elif r.get("cost") is not None and r.get("contracts"):
        try:
            price = float(r["cost"]) / float(r["contracts"]); src = "cost/contracts"
        except Exception:
            pass
    elif r.get("fills"):
        tot = c = fee = 0.0
        try:
            for f in r["fills"]:
                cnt = float(f.get("count_fp") or 0)
                if cnt <= 0:
                    continue
                side = f.get("outcome_side") or f.get("side")
                pr = float(f.get("no_price_dollars") or 0) if side == "no" else float(f.get("yes_price_dollars") or 0)
                tot += cnt * pr; c += cnt
                fee += float(f.get("fee_cost") or 0)
            if c > 0:
                price = tot / c; src = "fills"
                if contracts is None:
                    contracts = c
                r = dict(r); r["_fills_cost"] = tot; r["_fills_fee"] = fee
        except Exception:
            pass
    if price is None or price <= 0:
        return None
    if contracts is not None and float(contracts) <= 0:
        contracts = None
    ts = None
    for f in ["fill_ts_utc", "placed_at", "ts_pt", "executed_ts", "placed_pt", "fill_pt", "ledgered_at"]:
        ts = parse_ts(r.get(f))
        if ts is not None:
            break
    if ts is None and r.get("date"):
        ts = parse_ts(str(r.get("date")) + " 12:00:00")
    if ts is None and r.get("fills"):
        try:
            ts = parse_ts(r["fills"][0].get("created_time"))
        except Exception:
            pass
    fee = r.get("fee", r.get("fees"))
    if fee is None and r.get("_fills_fee") is not None:
        fee = r["_fills_fee"]
    cost = r.get("cost", r.get("_fills_cost"))
    stake = r.get("stake", r.get("stake_allin", r.get("total_cost")))
    return dict(src=src, price=price,
                contracts=(float(contracts) if contracts is not None else np.nan),
                cost=(float(cost) if cost is not None else np.nan),
                fee=(float(fee) if fee is not None else np.nan),
                stake=(float(stake) if stake is not None else np.nan),
                ts=ts, event=ev)

def load_legs():
    legs = pd.read_parquet(LEGS)
    parsed = legs["market_ticker"].map(parse_leg_ticker)
    legs[["p_series", "p_dc", "game", "entity", "line_tail"]] = pd.DataFrame(parsed.tolist(), index=legs.index)
    legs["game_date"] = pd.to_datetime(legs["p_dc"], format="%y%b%d", errors="coerce").dt.date.astype(str)
    legs["side"] = legs["side"].astype(str).str.lower()
    legs["outcome"] = legs["outcome"].astype(str)
    legs["hit"] = np.where(legs["outcome"] == "hit", 1.0, np.where(legs["outcome"] == "miss", 0.0, np.nan))
    legs["settled_leg"] = legs["outcome"].isin(["hit", "miss"])
    legs["ask"] = pd.to_numeric(legs["side_ask"], errors="coerce")
    return legs

def build_combo_meta(legs):
    rows = []
    for tk, g in legs.groupby("ticker", sort=False):
        g = g.reset_index(drop=True); n = len(g)
        ask = g["ask"].values.astype(float)
        hit = g["hit"].values.astype(float)
        all_settled = bool(g["settled_leg"].all())
        complete = bool(np.isfinite(ask).all())
        prod = float(np.prod(ask)) if complete else np.nan
        # same-game share: fraction of legs in modal (sport, game_date, game)
        gk = g["sport"].astype(str) + "|" + g["game_date"].astype(str) + "|" + g["game"].astype(str)
        vc = gk.value_counts()
        modal = int(vc.iloc[0]) if len(vc) else 0
        # pair shares
        iu, ju = np.triu_indices(n, 1) if n > 1 else (np.array([], int), np.array([], int))
        samegame = (g["sport"].astype(str).values[iu] == g["sport"].astype(str).values[ju]) & \
                   (g["game_date"].astype(str).values[iu] == g["game_date"].astype(str).values[ju]) & \
                   (g["game"].astype(str).values[iu] == g["game"].astype(str).values[ju])
        npairs = max(len(iu), 1)
        anchor = g.sort_values("leg_idx").iloc[0]
        rows.append(dict(
            ticker=tk, n_legs=n,
            n_games=int(gk.nunique()), n_sports=int(g["sport"].nunique()),
            sports="|".join(sorted(g["sport"].astype(str).unique())),
            modal_game_legs=modal, modal_game_share=modal / n,
            same_game_pair_share=float(samegame.sum()) / npairs,
            anchor_game=f"{anchor['sport']}|{anchor['game_date']}|{anchor['game']}",
            game_date_min=str(g["game_date"].min()), game_date_max=str(g["game_date"].max()),
            complete_ask=complete, settled=all_settled,
            all_hit=int((hit == 1.0).all()) if all_settled else np.nan,
            prod_ask=prod,
            mean_ask=float(np.nanmean(ask)) if np.isfinite(ask).any() else np.nan,
            n_null_ask=int((~np.isfinite(ask)).sum()),
        ))
    return pd.DataFrame(rows)

def build_fill_info(legs):
    tick = set(legs["ticker"].unique())
    per = defaultdict(list)
    n_lines = 0
    with open(COMBOS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            n_lines += 1
            r = json.loads(line)
            k = r.get("ticker") or r.get("market_ticker")
            if k in tick:
                per[k].append(r)
    out = []
    for k in sorted(tick):
        cands = [d for d in (rec_fill(r) for r in per.get(k, [])) if d is not None]
        good = [c for c in cands if np.isfinite(c["contracts"]) and c["contracts"] > 0]
        pool = good if good else cands
        chosen = None
        if pool:
            w = sum(c["contracts"] for c in pool if np.isfinite(c["contracts"]))
            if w > 0:
                price = sum(c["price"] * c["contracts"] for c in pool if np.isfinite(c["contracts"])) / w
                tss = [c["ts"] for c in pool if c["ts"] is not None]
                chosen = dict(price=price, contracts=w,
                              cost=sum((c["cost"] if np.isfinite(c["cost"]) else 0.0) for c in pool),
                              fee=sum((c["fee"] if np.isfinite(c["fee"]) else 0.0) for c in pool),
                              stake=sum((c["stake"] if np.isfinite(c["stake"]) else 0.0) for c in pool),
                              ts=min(tss) if tss else None,
                              src="+".join(sorted(set(c["src"] for c in pool))))
            else:
                c = pool[0]
                chosen = dict(price=c["price"], contracts=c["contracts"], cost=c["cost"], fee=c["fee"],
                              stake=c["stake"], ts=c["ts"], src=c["src"])
        ts_any = None
        for r in per.get(k, []):
            for f in ["fill_ts_utc", "placed_at", "ts_pt", "executed_ts", "placed_pt", "fill_pt", "settled_time"]:
                t = parse_ts(r.get(f))
                if t is not None:
                    ts_any = t; break
            if ts_any is not None:
                break
        out.append(dict(ticker=k,
                        fill_price=chosen["price"] if chosen else np.nan,
                        fill_src=chosen["src"] if chosen else None,
                        fill_contracts=chosen["contracts"] if chosen else np.nan,
                        fill_fee_actual=chosen["fee"] if chosen else np.nan,
                        fill_cost=chosen["cost"] if chosen else np.nan,
                        fill_stake=chosen["stake"] if chosen else np.nan,
                        fill_ts=(chosen["ts"] if (chosen and chosen["ts"] is not None) else ts_any)))
    fill = pd.DataFrame(out)
    fill["fill_ts_utc"] = pd.to_datetime(fill["fill_ts"], utc=True, errors="coerce")
    fill["fill_date_et"] = fill["fill_ts_utc"].dt.tz_convert("America/New_York").dt.date.astype(str)
    fill.loc[fill["fill_date_et"] == "NaT", "fill_date_et"] = np.nan
    return fill, n_lines

def main():
    legs = load_legs()
    combo = build_combo_meta(legs)
    fill, n_lines = build_fill_info(legs)
    panel = combo.merge(fill, on="ticker", how="left")
    panel["slate_date"] = panel["game_date_min"]
    panel.loc[panel["slate_date"].isin(["", "None", "nan"]), "slate_date"] = panel["fill_date_et"]
    panel["fee_mandated"] = taker_fee(panel["fill_price"].fillna(0).values)
    panel["fee_mandated"] = panel["fee_mandated"].where(panel["fill_price"].notna())
    panel["allin_mandated"] = panel["fill_price"] + panel["fee_mandated"]
    with np.errstate(divide="ignore", invalid="ignore"):
        panel["fee_share_actual"] = panel["fill_fee_actual"] / panel["fill_contracts"]
    panel["allin_actual"] = panel["fill_price"] + panel["fee_share_actual"]
    panel["markup"] = panel["fill_price"] / panel["prod_ask"]
    panel["log_markup"] = np.log(panel["markup"])
    panel["core"] = panel["fill_price"].notna() & panel["complete_ask"] & panel["settled"]
    panel.to_parquet(OUT, index=False)
    legs.to_parquet(f"{WORK}/disc017_legs.parquet", index=False)
    core = panel[panel["core"]].copy()
    print(json.dumps(dict(
        combo_rows=int(len(panel)), legs_rows=int(len(legs)), combos_jsonl_lines=n_lines,
        combos_with_fill=int(panel.fill_price.notna().sum()),
        combos_complete_ask=int(panel.complete_ask.sum()),
        combos_settled=int(panel.settled.sum()),
        core_combos=int(len(core)), core_dates=int(core.slate_date.nunique()),
        core_date_min=str(core.slate_date.min()), core_date_max=str(core.slate_date.max()),
        core_fill_date_et_dates=int(core.fill_date_et.nunique()),
        nov2829_core=int(core.slate_date.isin(["2026-11-28", "2026-11-29"]).sum()),
        n_legs_quantiles=core.n_legs.quantile([0, .1, .25, .5, .75, .9, 1]).round(1).to_dict(),
        markup_quantiles=core.markup.quantile([0, .1, .25, .5, .75, .9, 1]).round(3).to_dict(),
        date_counts=core.slate_date.value_counts().sort_index().to_dict(),
    ), indent=1, default=str))

if __name__ == "__main__":
    main()
