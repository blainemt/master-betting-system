#!/usr/bin/env python3
import csv, glob, json, math, re, subprocess, time, unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/backtest05_prot_pairs"
OUT.mkdir(parents=True, exist_ok=True)
ET = ZoneInfo("America/New_York")
PT = ZoneInfo("America/Los_Angeles")

def curl_json(url):
    r = subprocess.run(
        ["curl", "-fsSL", "-A", "Mozilla/5.0", "--max-time", "15", url],
        capture_output=True, text=True
    )
    if r.returncode != 0:
        raise RuntimeError(f"curl failed {r.returncode}: {url} :: {r.stderr[:120]}")
    return json.loads(r.stdout)

# 1. Fetch public ESPN NBA schedule for Dec 21-26, 2026
# Also fetch actual opening tip wallclock from ESPN summary play-by-play for Dec 21-25 completed games
ABBR_MAP = {
    "GS": "GSW", "SA": "SAS", "NO": "NOP", "UTAH": "UTA",
    "WSH": "WAS", "PHX": "PHX", "NY": "NYK", "CHA": "CHA",
}
def norm_abbr(a):
    a = (a or "").upper().strip()
    return ABBR_MAP.get(a, a)

sched_rows = []
seen_ids = set()
for d in ["20261221", "20261222", "20261223", "20261224", "20261225", "20261226"]:
    data = curl_json(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={d}")
    for ev in data.get("events", []):
        eid = str(ev["id"])
        if eid in seen_ids:
            continue
        seen_ids.add(eid)
        comp = ev["competitions"][0]
        comps = comp["competitors"]
        home = next(c for c in comps if c["homeAway"] == "home")
        away = next(c for c in comps if c["homeAway"] == "away")
        h_ab = norm_abbr(home["team"]["abbreviation"])
        a_ab = norm_abbr(away["team"]["abbreviation"])
        sched_utc = ev["date"]
        dt_sched = datetime.fromisoformat(sched_utc.replace("Z", "+00:00"))
        et_date = dt_sched.astimezone(ET)
        kalshi_code = et_date.strftime("%y%b%d").upper() + a_ab + h_ab
        status_name = ev.get("status", {}).get("type", {}).get("name", "")
        completed = bool(ev.get("status", {}).get("type", {}).get("completed", False))

        # Check local summary first, else fetch ESPN summary for completed Dec 21-25 games to get actual tip wallclock
        actual_tip_utc = ""
        actual_tip_source = ""
        if d <= "20261225" and completed:
            sdata = None
            local_p = ROOT / "data/raw/nba_v2/summary" / f"{eid}.json"
            if local_p.exists():
                try:
                    sdata = json.loads(local_p.read_text())
                    actual_tip_source = "local_nba_v2_summary"
                except Exception:
                    sdata = None
            if sdata is None:
                try:
                    sdata = curl_json(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}")
                    actual_tip_source = "espn_public_summary_api"
                    time.sleep(0.12)
                except Exception as ex:
                    actual_tip_source = f"fetch_err:{type(ex).__name__}"
            if sdata:
                plays = sdata.get("plays", []) or []
                for pl in plays[:10]:
                    wc = pl.get("wallclock")
                    txt = str(pl.get("text", "")).lower()
                    if wc and ("jump ball" in txt or pl.get("period", {}).get("number") == 1):
                        actual_tip_utc = wc
                        if "jump ball" in txt:
                            break
                if not actual_tip_utc and plays:
                    for pl in plays[:20]:
                        if pl.get("wallclock"):
                            actual_tip_utc = pl["wallclock"]
                            break

        tip_delay_min = None
        if actual_tip_utc:
            dt_act = datetime.fromisoformat(actual_tip_utc.replace("Z", "+00:00"))
            tip_delay_min = round((dt_act - dt_sched).total_seconds() / 60.0, 2)

        sched_rows.append({
            "espn_event_id": eid,
            "slate_date_et": et_date.strftime("%Y-%m-%d"),
            "kalshi_game_code": kalshi_code,
            "away": a_ab,
            "home": h_ab,
            "matchup": f"{a_ab}@{h_ab}",
            "status": status_name,
            "completed": completed,
            "scheduled_start_utc": dt_sched.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "scheduled_start_pt": dt_sched.astimezone(PT).strftime("%Y-%m-%d %H:%M %Z"),
            "actual_tip_utc": actual_tip_utc,
            "actual_tip_pt": datetime.fromisoformat(actual_tip_utc.replace("Z", "+00:00")).astimezone(PT).strftime("%Y-%m-%d %H:%M:%S %Z") if actual_tip_utc else "",
            "tip_delay_min": tip_delay_min,
            "actual_tip_source": actual_tip_source,
        })

sched_rows.sort(key=lambda r: (r["scheduled_start_utc"], r["matchup"]))
sched_csv = OUT / "nba_schedule_dec21_26_actual_starts.csv"
with open(sched_csv, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(sched_rows[0].keys()))
    w.writeheader()
    w.writerows(sched_rows)
print(f"Wrote {len(sched_rows)} games to {sched_csv}")
dec21_25 = [r for r in sched_rows if r["slate_date_et"] <= "2026-12-25"]
with_actual = [r for r in dec21_25 if r["actual_tip_utc"]]
delays = [r["tip_delay_min"] for r in with_actual if r["tip_delay_min"] is not None]
print(f"Dec 21-25 games: {len(dec21_25)}, with actual tip wallclock: {len(with_actual)}")
if delays:
    print(f"Tip delay vs scheduled (min): min={min(delays)}, median={sorted(delays)[len(delays)//2]}, max={max(delays)}")

# Index by kalshi_game_code
sched_by_code = {r["kalshi_game_code"]: r for r in sched_rows}

# 2. Rebuild the Dec 21-25 paired *PROT vs STD exploratory dataset (matching fbq742 logic)
# and attach BOTH scheduled_start_utc AND actual_tip_utc!
def load_fbq742_prot_legs():
    # Read placed NBA *PROT legs from data/real_kalshi_combos.jsonl (same source as fbq742)
    NBA_PROT_SERIES = {"KXNBAPTSPROT", "KXNBAREBPROT", "KXNBAASTPROT", "KXNBA3PTPROT", "KXNBAPRAPROT"}
    STD_MAP = {
        "KXNBAPTSPROT": "KXNBAPTS",
        "KXNBAREBPROT": "KXNBAREB",
        "KXNBAASTPROT": "KXNBAAST",
        "KXNBA3PTPROT": "KXNBA3PT",
        "KXNBAPRAPROT": "KXNBAPRA",
    }
    legs = {}
    with open(ROOT / "data/real_kalshi_combos.jsonl") as f:
        for line in f:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("event") == "settlement" or o.get("row_type") == "leg_grades":
                continue
            placed = o.get("placed_at") or o.get("ts_pt") or o.get("ts_utc") or ""
            for lg in (o.get("legs") or []):
                if not isinstance(lg, dict):
                    continue
                tk = str(lg.get("ticker") or lg.get("market_ticker") or "")
                ser = tk.split("-")[0] if "-" in tk else ""
                if ser not in NBA_PROT_SERIES:
                    continue
                # Extract game code from ticker e.g. KXNBAREBPROT-26DEC21CHIMIA-CHI...-4
                parts = tk.split("-")
                if len(parts) < 3:
                    continue
                gcode = parts[1]
                if not ("26DEC21" <= gcode[:7] <= "26DEC25" or gcode[:7] in ("26DEC21", "26DEC22", "26DEC23", "26DEC24", "26DEC25")):
                    continue
                side = str(lg.get("side") or "yes").lower()
                if side != "yes":
                    continue
                ask = lg.get("ask") or lg.get("yes_ask") or lg.get("price")
                bid = lg.get("bid") or lg.get("yes_bid")
                if ask is None:
                    continue
                try:
                    ask = float(ask)
                except Exception:
                    continue
                if ask > 1.0:
                    ask /= 100.0
                if bid is not None:
                    try:
                        bid = float(bid)
                        if bid > 1.0:
                            bid /= 100.0
                    except Exception:
                        bid = None
                std_tk = STD_MAP[ser] + "-" + "-".join(parts[1:])
                key = (tk, placed)
                if key not in legs:
                    legs[key] = {
                        "prot_ticker": tk,
                        "std_ticker": std_tk,
                        "prot_series": ser,
                        "std_series": STD_MAP[ser],
                        "kalshi_game_code": gcode,
                        "placed_ts": placed,
                        "prot_yes_bid": bid,
                        "prot_yes_ask": ask,
                        "tag": o.get("tag") or "",
                    }
    return list(legs.values())

prot_legs = load_fbq742_prot_legs()
print(f"\nLoaded {len(prot_legs)} placed NBA *PROT YES legs from real_kalshi_combos.jsonl (Dec 21-25)")

# Load regular twin quotes from quote_time_log/log/snap_2026122[1-6]*.parquet
snap_files = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_2026122[1-6]*.parquet")))
needed_std = {x["std_ticker"] for x in prot_legs}
print(f"Unique STD twin tickers needed: {len(needed_std)} across {len(snap_files)} snap files")

std_quotes = {}
for p in snap_files:
    df = pd.read_parquet(p, columns=["ticker", "side", "snapshot_ts_utc", "bid", "ask", "game_start_utc"])
    df = df[(df["side"] == "yes") & (df["ticker"].isin(needed_std))]
    if df.empty:
        continue
    for _, row in df.iterrows():
        tk = str(row["ticker"])
        ts = str(row["snapshot_ts_utc"])
        std_quotes.setdefault(tk, []).append((ts, row["bid"], row["ask"], str(row["game_start_utc"])))

print(f"Matched STD twin tickers in quote_time_log: {len(std_quotes)}")

# Pair each PROT leg with causal STD quote (latest <= placed_ts, else earliest after)
paired_rows = []
for pl in prot_legs:
    cands = std_quotes.get(pl["std_ticker"])
    if not cands:
        continue
    try:
        dt_p = datetime.fromisoformat(pl["placed_ts"].replace("Z", "+00:00")).astimezone(timezone.utc)
    except Exception:
        continue
    best_before = None
    best_after = None
    for ts, bid, ask, gs in cands:
        dt_s = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)
        diff = (dt_p - dt_s).total_seconds() / 60.0  # positive if snap before placement
        if diff >= 0:
            if best_before is None or diff < best_before[0]:
                best_before = (diff, ts, bid, ask, gs)
        else:
            if best_after is None or abs(diff) < abs(best_after[0]):
                best_after = (diff, ts, bid, ask, gs)
    chosen = best_before if best_before is not None else best_after
    if chosen is None:
        continue
    lag_min, snap_ts, s_bid, s_ask, gs = chosen
    sr = sched_by_code.get(pl["kalshi_game_code"], {})
    sched_utc = sr.get("scheduled_start_utc") or gs
    act_utc = sr.get("actual_tip_utc") or ""
    prot_min_to_sched = None
    prot_min_to_actual = None
    snap_min_to_actual = None
    try:
        dt_sch = datetime.fromisoformat(sched_utc.replace("Z", "+00:00")).astimezone(timezone.utc)
        prot_min_to_sched = round((dt_sch - dt_p).total_seconds() / 60.0, 2)
    except Exception:
        pass
    if act_utc:
        dt_act = datetime.fromisoformat(act_utc.replace("Z", "+00:00")).astimezone(timezone.utc)
        dt_snap = datetime.fromisoformat(snap_ts.replace("Z", "+00:00")).astimezone(timezone.utc)
        prot_min_to_actual = round((dt_act - dt_p).total_seconds() / 60.0, 2)
        snap_min_to_actual = round((dt_act - dt_snap).total_seconds() / 60.0, 2)

    paired_rows.append({
        "slate_date_et": sr.get("slate_date_et", ""),
        "kalshi_game_code": pl["kalshi_game_code"],
        "espn_event_id": sr.get("espn_event_id", ""),
        "matchup": sr.get("matchup", ""),
        "prot_series": pl["prot_series"],
        "prot_ticker": pl["prot_ticker"],
        "std_ticker": pl["std_ticker"],
        "tag": pl["tag"],
        "prot_quote_ts_utc": dt_p.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "std_quote_ts_utc": snap_ts,
        "quote_lag_min": round(abs(lag_min), 2),
        "std_is_before_prot": lag_min >= 0,
        "prot_yes_bid": pl["prot_yes_bid"],
        "prot_yes_ask": pl["prot_yes_ask"],
        "std_yes_bid": None if pd.isna(s_bid) else round(float(s_bid), 4),
        "std_yes_ask": None if pd.isna(s_ask) else round(float(s_ask), 4),
        "ask_basis_prot_minus_std": round(pl["prot_yes_ask"] - float(s_ask), 4) if not pd.isna(s_ask) else None,
        "scheduled_start_utc": sched_utc,
        "actual_tip_utc": act_utc,
        "tip_delay_min": sr.get("tip_delay_min"),
        "prot_min_to_sched": prot_min_to_sched,
        "prot_min_to_actual": prot_min_to_actual,
        "std_min_to_actual": snap_min_to_actual,
        "post_tip_leak_flag": bool((prot_min_to_actual is not None and prot_min_to_actual < 0) or (snap_min_to_actual is not None and snap_min_to_actual < 0)),
        "ge_60m_pretip_flag": bool(prot_min_to_actual is not None and prot_min_to_actual >= 60 and snap_min_to_actual is not None and snap_min_to_actual >= 60),
    })

pairs_csv = OUT / "bt05_exploratory_pairs_with_starts_dec21_25.csv"
if paired_rows:
    with open(pairs_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(paired_rows[0].keys()))
        w.writeheader()
        w.writerows(paired_rows)
    lags = sorted(r["quote_lag_min"] for r in paired_rows)
    n_post = sum(1 for r in paired_rows if r["post_tip_leak_flag"])
    n_ge60 = sum(1 for r in paired_rows if r["ge_60m_pretip_flag"])
    n_with_act = sum(1 for r in paired_rows if r["actual_tip_utc"])
    dates = sorted({r["slate_date_et"] for r in paired_rows})
    games_n = len({r["kalshi_game_code"] for r in paired_rows})
    print(f"Wrote {len(paired_rows)} exploratory pairs to {pairs_csv}")
    print(f"  dates={dates}, games={games_n}, with_actual_tip={n_with_act}")
    print(f"  median_quote_lag_min={lags[len(lags)//2]}, p90={lags[int(len(lags)*0.9)]}")
    print(f"  post_tip_leak_flag={n_post}, ge_60m_pretip_flag={n_ge60}")
else:
    print("WARNING: 0 paired rows matched! Checking sample prot_leg keys...")
    for x in prot_legs[:3]:
        print(" ", x)
