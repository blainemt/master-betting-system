#!/usr/bin/env python3
"""
GB-210 Round 2: Cheap LLM-Persona Advisory Senators (DeepSeek Chat via DEEPSEEK_API_KEY).
3 distinct Senator personas evaluate structured strictly-pregame context on unseen OOS spread games
(vacated minutes, sharp-vs-soft divergence, opening-to-closing steam, referee, rest/matchup)
and cast calibrated p_home votes to test whether an LLM Advisory Senate lifts GPU Parliament OOS.
"""
import json
import os
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
DATA_R2 = ROOT / "research/bettor_society/data_r2"
OUT_R2 = ROOT / "research/bettor_society/out_r2"

API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
API_URL = "https://api.deepseek.com/chat/completions"

SYSTEM_PROMPT = (
    "You are a 3-member Sports Betting Advisory Senate evaluating one pregame matchup against the closing spread. "
    "The 3 Senators are: (1) SharpSteamSenator (focuses on sharp-vs-soft book divergence & opening-to-closing steam), "
    "(2) MatchupMinutesSenator (focuses on vacated/missing rotation minutes, rest/B2B, pace, net rating & officials), "
    "(3) ContrarianTrapSenator (spots overheated recent form & public trap spreads). "
    "Given ONLY the pregame numbers below, return strict JSON ONLY with no markdown: "
    '{"sharp_p": 0.50, "matchup_p": 0.50, "contrarian_p": 0.50, "senate_p": 0.50} '
    "where each value is probability in [0.35, 0.65] that HOME covers the spread."
)

def call_senate(prompt_text: str) -> dict | None:
    if not API_KEY:
        return None
    payload = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt_text},
        ],
        "temperature": 0.1,
        "max_tokens": 90,
        "response_format": {"type": "json_object"},
    }
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {API_KEY}"},
    )
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                txt = data["choices"][0]["message"]["content"]
                obj = json.loads(txt)
                sp = float(np.clip(float(obj.get("senate_p", 0.5)), 0.35, 0.65))
                return {
                    "sharp_p": float(np.clip(float(obj.get("sharp_p", sp)), 0.35, 0.65)),
                    "matchup_p": float(np.clip(float(obj.get("matchup_p", sp)), 0.35, 0.65)),
                    "contrarian_p": float(np.clip(float(obj.get("contrarian_p", sp)), 0.35, 0.65)),
                    "senate_p": sp,
                }
        except Exception:
            time.sleep(0.5)
    return None

def format_game_context(sport: str, row: pd.Series) -> str:
    def g(k, default="N/A"):
        v = row.get(k, None)
        if v is None or (isinstance(v, float) and np.isnan(v)):
            return default
        return f"{v:.3f}" if isinstance(v, (float, np.floating)) else str(v)

    return (
        f"Sport={sport} | Date={str(row['game_date'])[:10]} | Home={row.get('home_team','H')} vs Away={row.get('away_team','A')}\n"
        f"HomeSpread={g('home_spread')} | TotalLine={g('total_line')} | SpreadSteam={g('f_oa_spread_steam', g('spread_move'))} | "
        f"SharpMinusSoftSpread={g('f_oa_sharp_minus_soft_spread', g('sharp_spread_diff'))} | CrossBookSkew={g('f_oa_sp_p_skew')} | "
        f"RestDiff={g('rest_diff')} | NetDiffL10={g('net_diff_l10', g('adj_em_diff', g('diff_l8_margin')))} | "
        f"MomentumDiff={g('momentum_diff', g('f_epa_accel_d'))} | VacatedMinDiff={g('f_vacated_diff', g('f_d_rot'))} | "
        f"CrewZ_or_Ref={g('f_crew_z', g('ref_over_rate'))} | GPU_Parliament_p={row['p_parl']:.3f}"
    )

def main():
    if not API_KEY:
        print("DEEPSEEK_API_KEY not set; skipping LLM Senate.")
        return
    results = {}
    for soc, sp in [("NBA_SPREAD_R2", "NBA"), ("NFL_SPREAD_R2", "NFL"), ("NCAAB_SPREAD_R2", "NCAAB")]:
        oos_p = OUT_R2 / f"oos_{soc}.parquet"
        dat_p = DATA_R2 / f"{soc}.parquet"
        if not oos_p.exists() or not dat_p.exists():
            continue
        oos = pd.read_parquet(oos_p)
        dat = pd.read_parquet(dat_p)
        oos["game_id"] = oos["game_id"].astype(str)
        dat["game_id"] = dat["game_id"].astype(str)
        m = oos.merge(dat.drop(columns=[c for c in ["era","game_date","y","market_p","alt_hit_pos","alt_hit_neg","oa_event_id","home_team","away_team"] if c in dat.columns]), on="game_id", how="inner")
        # Sample 50 most recent unseen OOS games that have OddsAPI steam/sharp context
        has_oa = m["f_oa_spread_steam"].notna() if "f_oa_spread_steam" in m.columns else pd.Series(True, index=m.index)
        sub = m[has_oa].sort_values("game_date").tail(50).reset_index(drop=True)
        if len(sub) < 20:
            sub = m.sort_values("game_date").tail(50).reset_index(drop=True)

        prompts = [(i, format_game_context(sp, sub.iloc[i])) for i in range(len(sub))]
        sen_out = [None] * len(sub)
        with ThreadPoolExecutor(max_workers=8) as ex:
            futs = {ex.submit(call_senate, p): i for i, p in prompts}
            for fut in as_completed(futs):
                sen_out[futs[fut]] = fut.result()

        ok = [i for i, r in enumerate(sen_out) if r is not None]
        if len(ok) < 15:
            continue
        y = sub.loc[ok, "y"].to_numpy()
        p_parl = sub.loc[ok, "p_parl"].to_numpy()
        p_sen = np.array([sen_out[i]["senate_p"] for i in ok], dtype=np.float32)
        p_blend = 0.80 * p_parl + 0.20 * p_sen

        acc_parl = float(np.mean((p_parl >= 0.5) == y))
        acc_sen = float(np.mean((p_sen >= 0.5) == y))
        acc_blend = float(np.mean((p_blend >= 0.5) == y))
        brier_parl = float(np.mean((p_parl - y) ** 2))
        brier_blend = float(np.mean((p_blend - y) ** 2))
        results[soc] = {
            "n_evaluated": len(ok),
            "parl_acc": acc_parl,
            "senate_only_acc": acc_sen,
            "blend_80_20_acc": acc_blend,
            "delta_acc": acc_blend - acc_parl,
            "parl_brier": brier_parl,
            "blend_brier": brier_blend,
            "model": "deepseek-chat (3-Senator persona panel)",
        }
        print(f"[LLM_SENATE] {soc:16s} N={len(ok):2d} | Parl={acc_parl*100:5.2f}% | Senate={acc_sen*100:5.2f}% | 80/20 Blend={acc_blend*100:5.2f}% (Δ={((acc_blend-acc_parl)*100):+.2f}%)", flush=True)

    with open(OUT_R2 / "llm_senate_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print("LLM Advisory Senate evaluation complete!", flush=True)

if __name__ == "__main__":
    main()
