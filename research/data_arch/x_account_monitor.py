#!/usr/bin/env python3
"""File-based monitor & digest builder for sharp sports-betting X accounts & public research hubs."""
import datetime as dt, json, os, re, urllib.request

ROOT = "/workspace/master-betting"
ALERT_DIR = f"{ROOT}/research/data_arch/alerts"
os.makedirs(ALERT_DIR, exist_ok=True)
INBOX = f"{ALERT_DIR}/x_mcp_inbox.jsonl"
DIGEST = f"{ALERT_DIR}/x_monitor_digest.md"

WATCHLIST = [
    {"handle": "jaredrblock",   "focus": "NBA player prop hit/miss streaks & daily injury context"},
    {"handle": "ParlayScience", "focus": "NBA Shot Science (defenses getting torched by zone + attackers)"},
    {"handle": "baselinehoops", "focus": "NCAAB seasonality playbooks, tempo decay, spreads/totals"},
    {"handle": "IntelliPickz",  "focus": "Multi-book EV, correlation sims, Kalshi/sportsbook gaps"},
    {"handle": "PropGeekZeke",  "focus": "Multi-year odds backtesting & formula ideas"},
    {"handle": "AntoChi90",     "focus": "Leg-by-leg pricing discipline & AI betting workflows"},
    {"handle": "zostaff",       "focus": "NBA ML pipelines + prediction market fusion"},
]

def check_baseline():
    try:
        req = urllib.request.Request("https://www.baselinehoops.ai/research", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r: html = r.read().decode("utf-8", errors="ignore")
        m = re.search(r"<title>(.*?)</title>", html, re.S)
        return ("ok", m.group(1).strip() if m else "ok")
    except Exception as e:
        return (f"err: {e}", "")

def main():
    now_pt = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S PT")
    st, title = check_baseline()
    items = []
    if os.path.exists(INBOX):
        with open(INBOX) as f:
            for line in f:
                if line.strip(): items.append(json.loads(line))
    lines = [f"# Sharp Account & Research Monitor Digest ({now_pt})", "", "## Watched Accounts", "| Handle | Signal Focus |", "|---|---|"]
    for w in WATCHLIST: lines.append(f"| @{w['handle']} | {w['focus']} |")
    lines += ["", "## Public Research Hub Check", f"- https://www.baselinehoops.ai/research: **{st}** ({title})", "", f"## Captured X-MCP Posts ({len(items)} items)"]
    if items:
        for it in items[-20:]: lines.append(f"- **@{it.get('handle','?')}** ({it.get('created_at','')}): {it.get('text','')[:240]}")
    else:
        lines.append("- No X-MCP inbox items yet; pair with a daily Grok Bot routine calling x.get_users_posts for the 7 handles above.")
    with open(DIGEST, "w") as f: f.write("\n".join(lines) + "\n")
    print(f"Wrote {DIGEST} ({len(WATCHLIST)} accounts monitored)")

if __name__ == "__main__":
    main()