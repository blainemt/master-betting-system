#!/usr/bin/env python3
"""
Spool-style Two-Round Multi-Agent Swarm Forecaster (Shadow Research Only).
Fallback for matt-quant-heads-io/spool (requires Rust 1.88+ for let-chains & icu_*@2.4.0).
Implements Spool's two-round protocol:
  Round 1: 5 specialist agents independently forecast prob_yes from public pre-tip data.
  Round 2: Each agent sees anonymized Round 1 summary (probs, median, IQR, short reasons) and revises.
Zero stake, read-only public Kalshi market data + ESPN schedule, strict pre-tip gate, hard $15 soft-stop.
"""
import argparse
import concurrent.futures
import json
import math
import os
import re
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/workspace/master-betting")
OUT_DIR = ROOT / "research" / "spool_shadow"
FORECAST_DIR = OUT_DIR / "forecasts"
COST_LOG = OUT_DIR / "cost_log.jsonl"
CACHE_DIR = ROOT / "data" / "model_gate_cache"

DEEPSEEK_URL = "https://api.deepseek.com/v1/chat/completions"
DEEPSEEK_MODEL = "deepseek-chat"
PRICE_INPUT_PER_M = 0.28
PRICE_CACHE_HIT_PER_M = 0.028
PRICE_OUTPUT_PER_M = 1.10
HARD_STOP_USD = 15.00

AGENTS = [
    ("base_rate_analyst", "Focus on sports base rates, typical scoring/stat distributions, and strike distance."),
    ("matchup_pace_analyst", "Focus on team pace, offensive/defensive efficiency, game script, and role/period dynamics."),
    ("market_microstructure_analyst", "Evaluate the Kalshi bid/ask/mid, spread width, and favorite-longshot bias."),
    ("contrarian_skeptic", "Actively challenge consensus; hunt for blowout, foul-trouble, lineup, or tail-risk variance."),
    ("calibration_synthesizer", "Focus on strict probability calibration (especially 85-95%) and avoiding overconfidence."),
]

ARM_A_SERIES = [
    ("NBA", "period", "KXNBA1QSPREAD"),
    ("NBA", "period", "KXNBA1HSPREAD"),
    ("NBA", "period", "KXNBA1QTOTAL"),
    ("NBA", "period", "KXNBA1HTOTAL"),
    ("NBA", "period", "KXNBA1Q"),
    ("NBA", "period", "KXNBA1H"),
    ("NBA", "prop", "KXNBAPRA"),
    ("NBA", "prop", "KXNBAPTS"),
    ("NBA", "prop", "KXNBAREB"),
    ("NBA", "prop", "KXNBAAST"),
    ("NHL", "prop", "KXNHLPTS"),
    ("NHL", "prop", "KXNHLGOAL"),
]

ARM_B_SERIES = [
    ("NBA", "spread", "KXNBASPREAD"),
    ("NBA", "total", "KXNBATOTAL"),
    ("NHL", "spread", "KXNHLSPREAD"),
    ("NHL", "total", "KXNHLTOTAL"),
]

ESPN_TO_KALSHI = {
    "GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS",
    "LA": "LA", "LAK": "LA", "TB": "TB", "TBL": "TB", "NJ": "NJ", "NJD": "NJ",
    "SJ": "SJ", "SJS": "SJ",
}

cost_lock = threading.Lock()
cumulative_cost_usd = 0.0


def load_cumulative_cost() -> float:
    if not COST_LOG.exists():
        return 0.0
    total = 0.0
    with COST_LOG.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                total += float(json.loads(line).get("est_cost_usd", 0.0))
            except Exception:
                pass
    return total


def http_get_json(url: str, timeout: int = 12) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "spool-shadow/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def fetch_espn_pretip_games(slate_date: str, min_mins_to_tip: float) -> dict:
    dt_compact = slate_date.replace("-", "")
    now = datetime.now(timezone.utc)
    out = {}
    for sport, path in [("NBA", "basketball/nba"), ("NHL", "hockey/nhl")]:
        url = f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={dt_compact}"
        try:
            d = http_get_json(url)
        except Exception as e:
            print(f"[warn] ESPN {sport} {slate_date} failed: {e}", file=sys.stderr)
            continue
        for ev in d.get("events", []):
            comp = ev["competitions"][0]
            st = comp["status"]["type"]["name"]
            tip = datetime.fromisoformat(ev["date"].replace("Z", "+00:00"))
            mins = (tip - now).total_seconds() / 60.0
            if st != "STATUS_SCHEDULED" or mins < min_mins_to_tip:
                continue
            away_raw = next(c["team"]["abbreviation"] for c in comp["competitors"] if c["homeAway"] == "away")
            home_raw = next(c["team"]["abbreviation"] for c in comp["competitors"] if c["homeAway"] == "home")
            away = ESPN_TO_KALSHI.get(away_raw, away_raw)
            home = ESPN_TO_KALSHI.get(home_raw, home_raw)
            out[(sport, away, home)] = {
                "sport": sport,
                "away": away,
                "home": home,
                "away_name": next(c["team"]["displayName"] for c in comp["competitors"] if c["homeAway"] == "away"),
                "home_name": next(c["team"]["displayName"] for c in comp["competitors"] if c["homeAway"] == "home"),
                "tip_utc": tip.isoformat(),
                "mins_to_tip": round(mins, 1),
            }
    return out


def date_to_kalshi_tag(slate_date: str) -> str:
    dt = datetime.strptime(slate_date, "%Y-%m-%d")
    return dt.strftime("%y%b%d").upper()


def load_gamelines_cache(sport: str, slate_date: str) -> dict:
    p = CACHE_DIR / f"gamelines_{sport.lower()}_{slate_date}.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text()).get("games", {})


def compute_model_p_yes(series: str, m: dict, game_entry: dict):
    if not game_entry:
        return None
    samples = game_entry.get("samples") or []
    if not samples:
        return None
    strike = m.get("floor_strike")
    if strike is None:
        return None
    strike = float(strike)
    if series.endswith("TOTAL"):
        hits = sum(1 for h, a in samples if (h + a) > strike)
        return hits / len(samples)
    if series.endswith("SPREAD"):
        suffix = m["ticker"].split("-")[-1]
        team_match = re.match(r"^([A-Z]+)", suffix)
        if not team_match:
            return None
        team = team_match.group(1)
        home_k = game_entry["home"]["kalshi"]
        away_k = game_entry["away"]["kalshi"]
        norm = lambda t: ESPN_TO_KALSHI.get(t, t)
        if norm(team) == norm(home_k):
            hits = sum(1 for h, a in samples if (h - a) > strike)
            return hits / len(samples)
        if norm(team) == norm(away_k):
            hits = sum(1 for h, a in samples if (a - h) > strike)
            return hits / len(samples)
    return None


def match_game_for_event(sport: str, event_ticker: str, pretip_games: dict, date_tag: str):
    parts = event_ticker.split("-")
    if len(parts) < 2 or not parts[1].startswith(date_tag):
        return None
    code = parts[1][len(date_tag):]
    for (sp, away, home), info in pretip_games.items():
        if sp != sport:
            continue
        if code == f"{away}{home}":
            return info
        if away in code and home in code and len(code) in (4, 5, 6):
            return info
    return None


def match_cache_game(games_cache: dict, away: str, home: str):
    for k, g in games_cache.items():
        hk = ESPN_TO_KALSHI.get(g["home"]["kalshi"], g["home"]["kalshi"])
        ak = ESPN_TO_KALSHI.get(g["away"]["kalshi"], g["away"]["kalshi"])
        if ak == away and hk == home:
            return g
    return None


def fetch_series_markets(series: str, date_tag: str) -> list:
    out = []
    cursor = None
    for _ in range(5):
        url = f"https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker={series}&status=open&limit=200"
        if cursor:
            url += f"&cursor={cursor}"
        try:
            d = http_get_json(url, timeout=12)
        except Exception as e:
            print(f"[warn] Kalshi GET {series} failed: {e}", file=sys.stderr)
            break
        ms = d.get("markets", [])
        for m in ms:
            if date_tag in m.get("event_ticker", ""):
                out.append(m)
        cursor = d.get("cursor")
        if not cursor or not ms:
            break
    return out


def parse_quote(m: dict):
    try:
        yb = float(m.get("yes_bid_dollars") or 0)
        ya = float(m.get("yes_ask_dollars") or 0)
        nb = float(m.get("no_bid_dollars") or 0)
        na = float(m.get("no_ask_dollars") or 0)
    except Exception:
        return None
    if yb <= 0 or ya <= 0 or nb <= 0 or na <= 0:
        return None
    if ya > 0.96 and na > 0.96:
        return None
    spread = round(ya - yb, 4)
    if spread < 0 or spread > 0.08:
        return None
    mid_yes = round((yb + ya) / 2.0, 4)
    fav_ask = max(ya, na)
    in_85_95 = (0.85 <= ya <= 0.95) or (0.85 <= na <= 0.95)
    return {
        "yes_bid": yb, "yes_ask": ya, "no_bid": nb, "no_ask": na,
        "mid_yes": mid_yes, "spread": spread, "fav_ask": fav_ask, "in_85_95": in_85_95,
    }


def select_balanced_markets(candidates: list, limit: int) -> list:
    band = [c for c in candidates if c["quote"]["in_85_95"]]
    other = [c for c in candidates if not c["quote"]["in_85_95"] and 0.15 <= c["quote"]["mid_yes"] <= 0.85]
    band.sort(key=lambda c: (c["quote"]["spread"], c["series"], c["ticker"]))
    other.sort(key=lambda c: (c["quote"]["spread"], c["series"], c["ticker"]))

    def round_robin(items: list, cap: int) -> list:
        by_s = {}
        for x in items:
            by_s.setdefault(x["series"], []).append(x)
        picked = []
        keys = sorted(by_s.keys())
        while len(picked) < cap and any(by_s.values()):
            for k in keys:
                if by_s[k] and len(picked) < cap:
                    picked.append(by_s[k].pop(0))
        return picked

    target_band = min(len(band), int(math.ceil(limit * 0.65)))
    picked = round_robin(band, target_band)
    rem = limit - len(picked)
    if rem > 0:
        picked.extend(round_robin(other, rem))
    return picked[:limit]


def call_deepseek(api_key: str, system_prompt: str, user_prompt: str, ticker: str, agent: str, rnd: int):
    global cumulative_cost_usd
    with cost_lock:
        if cumulative_cost_usd >= HARD_STOP_USD:
            raise RuntimeError(f"Soft cost cap USD {HARD_STOP_USD:.2f} reached (USD {cumulative_cost_usd:.4f})")

    payload = {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.3,
        "max_tokens": 90,
        "response_format": {"type": "json_object"},
    }
    data = json.dumps(payload).encode()
    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                DEEPSEEK_URL,
                data=data,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=25) as r:
                resp = json.loads(r.read().decode())
            usage = resp.get("usage", {})
            pt = int(usage.get("prompt_tokens", 0))
            ch = int(usage.get("prompt_cache_hit_tokens", 0))
            cm = max(0, pt - ch)
            ct = int(usage.get("completion_tokens", 0))
            est_usd = (cm * PRICE_INPUT_PER_M + ch * PRICE_CACHE_HIT_PER_M + ct * PRICE_OUTPUT_PER_M) / 1_000_000.0
            with cost_lock:
                cumulative_cost_usd += est_usd
                with COST_LOG.open("a") as f:
                    f.write(json.dumps({
                        "ts_utc": datetime.now(timezone.utc).isoformat(),
                        "ticker": ticker,
                        "agent": agent,
                        "round": rnd,
                        "model": resp.get("model", DEEPSEEK_MODEL),
                        "prompt_tokens": pt,
                        "cache_hit_tokens": ch,
                        "completion_tokens": ct,
                        "est_cost_usd": round(est_usd, 8),
                    }) + "\n")
            txt = resp["choices"][0]["message"]["content"]
            parsed = json.loads(txt)
            p = float(parsed["prob_yes"])
            if p > 1.0:
                p = p / 100.0
            p = max(0.01, min(0.99, p))
            reason = str(parsed.get("reason", ""))[:120]
            return {"prob_yes": round(p, 4), "reason": reason, "tokens": pt + ct, "cost_usd": est_usd}
        except Exception as e:
            last_err = e
            time.sleep(0.8 * (attempt + 1))
    raise RuntimeError(f"DeepSeek failed for {ticker}/{agent}/r{rnd}: {last_err}")


def forecast_market(api_key: str, item: dict, slate_date: str) -> dict:
    q = item["quote"]
    g = item["game"]
    m = item["market"]
    context = (
        f"Sport: {g['sport']} | Matchup: {g['away_name']} @ {g['home_name']} | Tip UTC: {g['tip_utc']}\n"
        f"Market ticker: {item['ticker']} | Family: {item['market_family']}\n"
        f"Proposition (YES): {m.get('title')} ({m.get('yes_sub_title')})\n"
        f"Rules: {(m.get('rules_primary') or '')[:220]}\n"
        f"Pre-tip Kalshi quote: YES bid={q['yes_bid']:.2f}, YES ask={q['yes_ask']:.2f} (mid={q['mid_yes']:.3f}, spread={q['spread']:.2f}); "
        f"NO bid={q['no_bid']:.2f}, NO ask={q['no_ask']:.2f}."
    )

    r1_results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        futs = {}
        for name, role in AGENTS:
            sys_p = (
                f"You are {name}, an expert sports prediction market forecaster. {role} "
                'Reply ONLY with JSON: {"prob_yes": <float 0.01..0.99>, "reason": "<=16 words"}. '
                "Do not blindly copy the market mid; adjust if base rates, skew, or favorite-longshot bias warrant."
            )
            futs[ex.submit(call_deepseek, api_key, sys_p, context, item["ticker"], name, 1)] = name
        for fut in concurrent.futures.as_completed(futs):
            name = futs[fut]
            r1_results[name] = fut.result()

    r1_probs = [r1_results[n]["prob_yes"] for n, _ in AGENTS]
    r1_med = statistics.median(r1_probs)
    r1_sorted = sorted(r1_probs)
    r1_iqr = round(r1_sorted[3] - r1_sorted[1], 4)
    peer_lines = "\n".join(
        f"- Agent {i+1}: prob_yes={r1_results[n]['prob_yes']:.3f} ({r1_results[n]['reason']})"
        for i, (n, _) in enumerate(AGENTS)
    )
    r2_context = (
        f"{context}\n\n"
        f"Round 1 anonymized peer estimates (median={r1_med:.3f}, IQR={r1_iqr:.3f}):\n{peer_lines}\n"
        "Revise your estimate if peers raised valid evidence; resist herding if you disagree."
    )

    r2_results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        futs = {}
        for name, role in AGENTS:
            sys_p = (
                f"You are {name} in Round 2 of a Spool forecasting swarm. {role} "
                'Reply ONLY with JSON: {"prob_yes": <float 0.01..0.99>, "reason": "<=16 words"}.'
            )
            futs[ex.submit(call_deepseek, api_key, sys_p, r2_context, item["ticker"], name, 2)] = name
        for fut in concurrent.futures.as_completed(futs):
            name = futs[fut]
            r2_results[name] = fut.result()

    r2_probs = [r2_results[n]["prob_yes"] for n, _ in AGENTS]
    swarm_p_yes = round(statistics.median(r2_probs), 4)
    swarm_p_mean = round(statistics.mean(r2_probs), 4)
    swarm_std = round(statistics.pstdev(r2_probs), 4)
    swarm_side = "yes" if swarm_p_yes >= 0.5 else "no"
    swarm_p_side = round(swarm_p_yes if swarm_side == "yes" else (1.0 - swarm_p_yes), 4)
    side_ask = q["yes_ask"] if swarm_side == "yes" else q["no_ask"]
    side_bid = q["yes_bid"] if swarm_side == "yes" else q["no_bid"]
    now_utc = datetime.now(timezone.utc)
    tip_dt = datetime.fromisoformat(g["tip_utc"])
    mins_at_forecast = round((tip_dt - now_utc).total_seconds() / 60.0, 2)

    total_tokens = sum(r["tokens"] for r in r1_results.values()) + sum(r["tokens"] for r in r2_results.values())
    total_cost = sum(r["cost_usd"] for r in r1_results.values()) + sum(r["cost_usd"] for r in r2_results.values())

    return {
        "slate_date": slate_date,
        "forecast_utc": now_utc.isoformat(),
        "tip_utc": g["tip_utc"],
        "mins_to_tip": mins_at_forecast,
        "arm": item["arm"],
        "sport": g["sport"],
        "market_family": item["market_family"],
        "series": item["series"],
        "event_ticker": m.get("event_ticker"),
        "ticker": item["ticker"],
        "title": m.get("title"),
        "floor_strike": m.get("floor_strike"),
        "yes_bid": q["yes_bid"],
        "yes_ask": q["yes_ask"],
        "no_bid": q["no_bid"],
        "no_ask": q["no_ask"],
        "mid_yes": q["mid_yes"],
        "spread": q["spread"],
        "uses_market_price": True,
        "model_p_yes": round(item["model_p_yes"], 4) if item.get("model_p_yes") is not None else None,
        "r1_probs": r1_probs,
        "r2_probs": r2_probs,
        "swarm_p_yes_r1": round(r1_med, 4),
        "swarm_p_yes": swarm_p_yes,
        "swarm_p_yes_mean": swarm_p_mean,
        "swarm_std_r2": swarm_std,
        "swarm_side": swarm_side,
        "swarm_p_side": swarm_p_side,
        "side_ask": side_ask,
        "side_bid": side_bid,
        "in_85_95_ask": 0.85 <= side_ask <= 0.95,
        "tokens_total": total_tokens,
        "est_cost_usd": round(total_cost, 6),
    }


def main():
    global cumulative_cost_usd
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True, help="ET slate date YYYY-MM-DD")
    ap.add_argument("--max-arm-a", type=int, default=40)
    ap.add_argument("--max-arm-b", type=int, default=30)
    ap.add_argument("--min-mins-to-tip", type=float, default=10.0)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    api_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        print("ERROR: DEEPSEEK_API_KEY not set", file=sys.stderr)
        sys.exit(2)

    FORECAST_DIR.mkdir(parents=True, exist_ok=True)
    cumulative_cost_usd = load_cumulative_cost()
    if cumulative_cost_usd >= HARD_STOP_USD:
        print(f"STOP: cumulative cost USD {cumulative_cost_usd:.4f} >= soft cap USD {HARD_STOP_USD:.2f}")
        sys.exit(0)

    out_path = FORECAST_DIR / f"{args.date}.jsonl"
    existing_tickers = set()
    if out_path.exists():
        with out_path.open() as f:
            for line in f:
                if line.strip():
                    existing_tickers.add(json.loads(line)["ticker"])

    pretip_games = fetch_espn_pretip_games(args.date, args.min_mins_to_tip)
    if not pretip_games:
        print(f"No pre-tip NBA/NHL games found for {args.date} with >= {args.min_mins_to_tip} min buffer.")
        return

    date_tag = date_to_kalshi_tag(args.date)
    print(f"Slate {args.date} ({date_tag}): {len(pretip_games)} pre-tip games found.")

    arm_a_cands = []
    for sport, family, series in ARM_A_SERIES:
        for m in fetch_series_markets(series, date_tag):
            if m["ticker"] in existing_tickers:
                continue
            g = match_game_for_event(sport, m.get("event_ticker", ""), pretip_games, date_tag)
            if not g:
                continue
            q = parse_quote(m)
            if not q:
                continue
            arm_a_cands.append({
                "arm": "A_unmodeled", "sport": sport, "market_family": family,
                "series": series, "ticker": m["ticker"], "market": m, "game": g, "quote": q,
                "model_p_yes": None,
            })

    caches = {
        "NBA": load_gamelines_cache("NBA", args.date),
        "NHL": load_gamelines_cache("NHL", args.date),
    }
    arm_b_cands = []
    for sport, family, series in ARM_B_SERIES:
        for m in fetch_series_markets(series, date_tag):
            if m["ticker"] in existing_tickers:
                continue
            g = match_game_for_event(sport, m.get("event_ticker", ""), pretip_games, date_tag)
            if not g:
                continue
            q = parse_quote(m)
            if not q:
                continue
            cg = match_cache_game(caches[sport], g["away"], g["home"])
            mp = compute_model_p_yes(series, m, cg)
            if mp is None:
                continue
            arm_b_cands.append({
                "arm": "B_modeled", "sport": sport, "market_family": family,
                "series": series, "ticker": m["ticker"], "market": m, "game": g, "quote": q,
                "model_p_yes": mp,
            })

    sel_a = select_balanced_markets(arm_a_cands, args.max_arm_a)
    sel_b = select_balanced_markets(arm_b_cands, args.max_arm_b)
    selected = sel_a + sel_b
    print(f"Candidates: Arm A={len(arm_a_cands)} (selected {len(sel_a)}), Arm B={len(arm_b_cands)} (selected {len(sel_b)})")
    if not selected:
        return

    done = 0
    errors = 0
    run_tokens = 0
    run_cost = 0.0
    t0 = time.time()

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(forecast_market, api_key, item, args.date): item for item in selected}
        for fut in concurrent.futures.as_completed(futs):
            item = futs[fut]
            try:
                rec = fut.result()
                if rec["mins_to_tip"] <= 0:
                    print(f"[skip] {rec['ticker']} finished after tip ({rec['mins_to_tip']}m)", file=sys.stderr)
                    continue
                with out_path.open("a") as f:
                    f.write(json.dumps(rec) + "\n")
                done += 1
                run_tokens += rec["tokens_total"]
                run_cost += rec["est_cost_usd"]
            except Exception as e:
                errors += 1
                print(f"[err] {item['ticker']}: {e}", file=sys.stderr)

    elapsed = time.time() - t0
    print(
        f"DONE slate={args.date}: written={done} errors={errors} elapsed={elapsed:.1f}s "
        f"tokens={run_tokens} run_cost=USD {run_cost:.4f} cum_cost=USD {cumulative_cost_usd:.4f}"
    )


if __name__ == "__main__":
    main()
