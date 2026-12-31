#!/usr/bin/env python3
"""GB-210 Round 3: LLM-persona senators fed UNSTRUCTURED pregame injury-report text (ESPN shortComment/longComment).
Snapshots are ESPN injury feeds captured Dec 4-22 2026 (pre-holdout). For each NBA game, use the latest snapshot
captured before 00:00 UTC on the game date? No: use latest snapshot strictly before the game's scheduled tip (game_date_time),
so the text is point-in-time pregame. Small descriptive test on NBA spread OOS games. Checkpoint: responses cached to jsonl.
"""
import json, os, time, glob, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import numpy as np
import pandas as pd
import duckdb

ROOT = Path("/workspace/master-betting")
R3 = ROOT / "research/bettor_society/round3"
CACHE = R3 / "llm_text_senate_cache.jsonl"
HOLDOUT = pd.Timestamp("2026-12-28")
KEY = os.environ.get("DEEPSEEK_API_KEY", "")

NBA = {"ATL":"Atlanta Hawks","BOS":"Boston Celtics","BKN":"Brooklyn Nets","CHA":"Charlotte Hornets","CHI":"Chicago Bulls",
 "CLE":"Cleveland Cavaliers","DAL":"Dallas Mavericks","DEN":"Denver Nuggets","DET":"Detroit Pistons","GS":"Golden State Warriors",
 "GSW":"Golden State Warriors","HOU":"Houston Rockets","IND":"Indiana Pacers","LAC":"LA Clippers","LAL":"Los Angeles Lakers",
 "MEM":"Memphis Grizzlies","MIA":"Miami Heat","MIL":"Milwaukee Bucks","MIN":"Minnesota Timberwolves","NO":"New Orleans Pelicans",
 "NOP":"New Orleans Pelicans","NY":"New York Knicks","NYK":"New York Knicks","OKC":"Oklahoma City Thunder","ORL":"Orlando Magic",
 "PHI":"Philadelphia 76ers","PHX":"Phoenix Suns","POR":"Portland Trail Blazers","SAC":"Sacramento Kings","SA":"San Antonio Spurs",
 "SAS":"San Antonio Spurs","TOR":"Toronto Raptors","UTA":"Utah Jazz","UTAH":"Utah Jazz","WAS":"Washington Wizards","WSH":"Washington Wizards"}

def load_snapshots():
    snaps = []
    files = glob.glob(str(ROOT / "data/_guardian_injury_archive/**/*.json"), recursive=True) + \
            glob.glob(str(ROOT / "data/_guardian_backfill/*/injuries/*.json"))
    for f in files:
        try:
            j = json.load(open(f))
        except Exception:
            continue
        ts = j.get("timestamp")
        if not ts or not j.get("injuries"):
            continue
        t = pd.Timestamp(ts)
        if t.tzinfo is not None:
            t = t.tz_convert("UTC").tz_localize(None)
        snaps.append((t, j))
    snaps.sort(key=lambda x: x[0])
    return snaps

def team_text(j, team_name, limit=7):
    for t in j["injuries"]:
        if t.get("displayName") == team_name:
            lines = []
            for inj in t.get("injuries", [])[:limit]:
                nm = inj.get("athlete", {}).get("displayName", "?")
                txt = (inj.get("longComment") or inj.get("shortComment") or "").strip()
                lines.append(f"- {nm} [{inj.get('status','?')}]: {txt[:320]}")
            return "\n".join(lines) if lines else "- (no listed injuries)"
    return "- (team not in report)"

SYS = ("You are a 3-member NBA betting advisory senate reading pregame injury-report text. "
       "Senators: InjuryImpactSenator (who is out and who gains minutes), BeatReportSenator (reads reporter tone, return timelines, rest), "
       "ContrarianSenator (checks whether the spread already prices the news). "
       "Return strict JSON only: {\"senate_p\": 0.50} = probability in [0.35, 0.65] that the HOME team covers the closing spread.")

def call(prompt):
    payload = {"model": "deepseek-chat", "temperature": 0.1, "max_tokens": 40, "response_format": {"type": "json_object"},
               "messages": [{"role": "system", "content": SYS}, {"role": "user", "content": prompt}]}
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {KEY}"})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                obj = json.loads(json.loads(r.read())["choices"][0]["message"]["content"])
                return float(np.clip(float(obj["senate_p"]), 0.35, 0.65))
        except Exception:
            time.sleep(1.0)
    return None

def main():
    snaps = load_snapshots()
    print("snapshots:", len(snaps), snaps[0][0] if snaps else None, snaps[-1][0] if snaps else None)
    con = duckdb.connect(str(ROOT / "data/lake/lake.duckdb"), read_only=True)
    sched = con.execute("""SELECT CAST(game_id AS VARCHAR) game_id, game_date_time, home_abbreviation, away_abbreviation
                           FROM nba_schedule WHERE game_date >= '2026-12-01' AND game_date < '2026-12-28'""").df()
    oos = pd.read_parquet(ROOT / "research/bettor_society/out_r2/oos_NBA_SPREAD_R2.parquet")
    oos["game_id"] = oos["game_id"].astype(str)
    dat = pd.read_parquet(ROOT / "research/bettor_society/data_r2/NBA_SPREAD_R2.parquet")
    dat["game_id"] = dat["game_id"].astype(str)
    sp_col = "home_spread" if "home_spread" in dat.columns else None
    m = oos.merge(sched, on="game_id", how="inner")
    if sp_col:
        m = m.merge(dat[["game_id", sp_col]].drop_duplicates("game_id"), on="game_id", how="left")
    m["tip"] = pd.to_datetime(m["game_date_time"], utc=True).dt.tz_localize(None)
    rows = []
    for _, r in m.iterrows():
        prior = [s for s in snaps if s[0] < r["tip"]]
        if not prior:
            continue
        ts, j = prior[-1]
        if (r["tip"] - ts) > pd.Timedelta(hours=36):
            continue
        h = NBA.get(str(r["home_team"]).upper(), str(r["home_team"]))
        a = NBA.get(str(r["away_team"]).upper(), str(r["away_team"]))
        prompt = (f"Game {r['tip']} UTC. HOME {h} vs AWAY {a}. Home closing spread: {r.get(sp_col, 'n/a')}. "
                  f"Injury report captured {ts} UTC.\nHOME {h} injuries:\n{team_text(j, h)}\nAWAY {a} injuries:\n{team_text(j, a)}")
        rows.append({"game_id": r["game_id"], "tip": str(r["tip"]), "snap": str(ts), "home": h, "away": a,
                     "y": float(r["y"]), "p_parl": float(r["p_parl"]), "prompt": prompt})
    print("eligible games with point-in-time injury text:", len(rows))
    cache = {}
    if CACHE.exists():
        for ln in CACHE.read_text().splitlines():
            if ln.strip():
                o = json.loads(ln); cache[o["game_id"]] = o["senate_p"]
    todo = [r for r in rows if r["game_id"] not in cache]
    if KEY and todo:
        with ThreadPoolExecutor(max_workers=8) as ex, open(CACHE, "a") as fh:
            futs = {ex.submit(call, r["prompt"]): r for r in todo}
            for fu in as_completed(futs):
                r = futs[fu]; p = fu.result()
                if p is not None:
                    cache[r["game_id"]] = p
                    fh.write(json.dumps({"game_id": r["game_id"], "senate_p": p}) + "\n"); fh.flush()
    ev = [r for r in rows if r["game_id"] in cache]
    res = {"n": len(ev), "eligible": len(rows), "model": "deepseek-chat", "input": "ESPN injury report text, latest snapshot before tip"}
    if ev:
        y = np.array([r["y"] for r in ev]); pp = np.array([r["p_parl"] for r in ev]); ps = np.array([cache[r["game_id"]] for r in ev])
        pb = 0.8 * pp + 0.2 * ps
        res.update({"parl_acc": float(np.mean((pp >= .5) == y)), "senate_acc": float(np.mean((ps >= .5) == y)),
                    "blend_acc": float(np.mean((pb >= .5) == y)),
                    "parl_brier": float(np.mean((pp - y) ** 2)), "blend_brier": float(np.mean((pb - y) ** 2)),
                    "senate_brier": float(np.mean((ps - y) ** 2)),
                    "senate_home_cover_rate_pred": float(np.mean(ps >= .5)), "actual_home_cover": float(np.mean(y)),
                    "agreement_rate": float(np.mean((ps >= .5) == (pp >= .5)))})
        # disagreements: when senate disagrees with parliament, who is right?
        dis = (ps >= .5) != (pp >= .5)
        if dis.any():
            res["n_disagree"] = int(dis.sum())
            res["senate_right_when_disagree"] = float(np.mean((ps[dis] >= .5) == y[dis]))
    (R3 / "llm_text_senate_results.json").write_text(json.dumps(res, indent=2))
    if rows:
        (R3 / "llm_text_senate_example_prompt.txt").write_text(rows[0]["prompt"])
    print(json.dumps(res, indent=2))

if __name__ == "__main__":
    main()
