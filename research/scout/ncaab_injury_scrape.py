#!/usr/bin/env python3
"""Prototype NCAAB injury/availability pull via Firecrawl (Nov 30 2026).

Best two sources from the source test (see NCAAB_INJURY_SOURCES.md):
  1. Action Network league-wide IR
     https://www.actionnetwork.com/ncaab/injury-report
  2. Tip-Off Status unofficial notes (plus official reports when posted)
     https://tipoffstatus.com/injury-notes/

Writes normalized JSONL: team, player, status, note, source, fetched_at
(plus pos, updated_at, url, game when available).

Credit policy: check live Firecrawl remaining credits first; abort if the
estimated spend would drop the balance to 15,000 or below. A normal daily
run is 2 credits (one basic scrape per source). Optional --games scrapes
today's Tip-Off game pages that have notes (~1 credit each; cap with
--max-game-pages). Never writes to research/firecrawl_sources/ live DBs,
never touches run_loop.sh, and never places bets.

Usage:
  python3 research/scout/ncaab_injury_scrape.py
  python3 research/scout/ncaab_injury_scrape.py --out /tmp/ncaab_inj.jsonl
  python3 research/scout/ncaab_injury_scrape.py --sources action,tipoff
"""
from __future__ import annotations

import argparse, json, os, re, sys, datetime as dt, urllib.request, urllib.error

API = "https://api.firecrawl.dev/v2"
UTC = dt.timezone.utc
PT = dt.timezone(dt.timedelta(hours=-8))  # America/Los_Angeles standard time through Mar 2027
CREDIT_FLOOR = 15000
DEFAULT_SOURCES = ("action", "tipoff")
URLS = {
    "action": "https://www.actionnetwork.com/ncaab/injury-report",
    "tipoff": "https://tipoffstatus.com/injury-notes/",
}
# Conservative credit estimates (basic scrape of these pages was 1 credit each
# in the Nov 30 2026 test, including markdown+html). Stealth was also 1 when tried
# on other sites; leave a little headroom anyway.
EST_PER_SCRAPE = 2


def _key() -> str:
    k = os.environ.get("FIRECRAWL_API_KEY")
    if k:
        return k
    path = os.path.expanduser("~/.config/firecrawl-cli/credentials.json")
    with open(path) as f:
        return json.load(f)["apiKey"]


def now_utc() -> dt.datetime:
    return dt.datetime.now(UTC)


def iso_utc(t: dt.datetime | None = None) -> str:
    t = t or now_utc()
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def remaining_credits() -> float:
    req = urllib.request.Request(
        API + "/team/credit-usage",
        headers={"Authorization": "Bearer " + _key()},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.loads(r.read())
    data = body.get("data") or body
    return float(data["remainingCredits"])


def firecrawl_scrape(url: str, wait_for: int = 5000) -> dict:
    body = {
        "url": url,
        "formats": ["markdown", "html"],
        "onlyMainContent": False,
        "maxAge": 0,
        "waitFor": wait_for,
    }
    req = urllib.request.Request(
        API + "/scrape",
        data=json.dumps(body).encode(),
        method="POST",
        headers={
            "Authorization": "Bearer " + _key(),
            "Content-Type": "application/json",
        },
    )
    def _fetch_fc():
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())
    import importlib.util as _fcu
    _fcs = _fcu.spec_from_file_location("_fcl", os.path.abspath(os.path.join(os.path.dirname(__file__), "../firecrawl_sources/fc_common.py")))
    _fcm = _fcu.module_from_spec(_fcs)
    _fcs.loader.exec_module(_fcm)
    fc = _fcm.direct_guard(__file__)
    out = fc.guarded_direct("ncaab_injury", 1, _fetch_fc)
    if not out.get("success", True):
        raise RuntimeError(f"Firecrawl scrape failed for {url}: {out}")
    return out


def _doc(out: dict) -> dict:
    """Normalize v2 scrape envelope to a document with markdown/html/metadata."""
    data = out.get("data") if isinstance(out.get("data"), dict) else out
    return {
        "markdown": data.get("markdown") or "",
        "html": data.get("html") or data.get("rawHtml") or "",
        "metadata": data.get("metadata") or {},
        "credits": (data.get("metadata") or {}).get("creditsUsed") or out.get("creditsUsed"),
    }


def _txt(html_frag: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html_frag or "")).strip()


def abs_url(href: str, base: str = "https://tipoffstatus.com") -> str:
    href = (href or "").strip()
    if href.startswith("http://") or href.startswith("https://"):
        return href
    if href.startswith("//"):
        return "https:" + href
    if href.startswith("/"):
        return base + href
    return href or base


def join_note(comment: str, desc: str) -> str:
    comment, desc = (comment or "").strip(), (desc or "").strip()
    if comment and desc and desc not in comment:
        if desc.lower().startswith("is "):
            return f"{comment} ({desc})"
        return f"{comment}. {desc}"
    return comment or desc


def parse_action(doc: dict, fetched_at: str, url: str) -> list[dict]:
    rows: list[dict] = []
    html = doc.get("html") or ""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    injuries = []
    if m:
        try:
            payload = json.loads(m.group(1))
            injuries = ((payload.get("props") or {}).get("pageProps") or {}).get("injuries") or []
        except json.JSONDecodeError:
            injuries = []
    for rec in injuries:
        team = rec.get("team") or {}
        player = rec.get("player") or {}
        team_name = team.get("full_name") or team.get("display_name") or ""
        player_name = player.get("full_name") or " ".join(
            p for p in (player.get("first_name"), player.get("last_name")) if p
        )
        comment = (rec.get("comment") or "").strip()
        desc = (rec.get("description") or "").strip()
        note = join_note(comment, desc)
        rows.append({
            "team": team_name,
            "player": player_name,
            "status": (rec.get("status") or "").replace("_", " ").strip(),
            "note": note,
            "source": "actionnetwork",
            "fetched_at": fetched_at,
            "pos": player.get("position") or "",
            "updated_at": rec.get("updated_at") or rec.get("started_at") or "",
            "url": url,
            "game": desc if desc else "",
        })
    if rows:
        return rows
    # Markdown fallback (table with Name | Pos | Status | Injury | Update | Updated)
    md = doc.get("markdown") or ""
    current_team = ""
    for ln in md.splitlines():
        tm = re.search(r"Team Icon\](?:\([^)]+\))?([^|]+?)\s*\|\s*\|\s*\|\s*\|\s*\|\s*\|", ln)
        if tm:
            current_team = tm.group(1).strip()
            continue
        pm = re.search(
            r"\|\s*([A-Z][^|]*)\|\s*([GFC])\s*\|\s*(Out|Questionable|Probable|Doubtful|GTD|Available|Out for season)[^|]*\|\s*([^|]*)\|\s*([^|]*)\|\s*([^|]*)\|",
            ln,
            re.I,
        )
        if pm:
            rows.append({
                "team": current_team,
                "player": pm.group(1).strip(),
                "status": pm.group(3).strip().lower(),
                "note": f"{pm.group(5).strip()}. {pm.group(4).strip()}".strip(". "),
                "source": "actionnetwork",
                "fetched_at": fetched_at,
                "pos": pm.group(2),
                "updated_at": pm.group(6).strip(),
                "url": url,
                "game": pm.group(4).strip(),
            })
    return rows


def parse_tipoff(doc: dict, fetched_at: str, url: str) -> list[dict]:
    rows: list[dict] = []
    html = doc.get("html") or ""
    parts = re.split(r'<h3 class="unoff-game" id="([^"]+)">', html)
    for i in range(1, len(parts), 2):
        gid = parts[i]
        chunk = parts[i + 1] if i + 1 < len(parts) else ""
        title_m = re.search(
            r'<a href="([^"]+)">([^<]+)</a>\s*<span class="small muted">([^<]*)</span>',
            chunk,
        )
        game = title_m.group(2).strip() if title_m else gid
        game_url = abs_url(title_m.group(1), "https://tipoffstatus.com") if title_m else url
        when = title_m.group(3).strip() if title_m else ""
        tm = re.search(r"<tbody>(.*?)</tbody>", chunk, re.S)
        if not tm:
            continue
        for tr in re.findall(r"<tr>(.*?)</tr>", tm.group(1), re.S):
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            if len(tds) < 4:
                continue
            pm = re.search(r'^(.*?)<div class="small muted">([^<]*)</div>', tds[0], re.S)
            if pm:
                player = _txt(pm.group(1))
                team = pm.group(2).strip()
            else:
                player, team = _txt(tds[0]), ""
            pos = _txt(tds[1])
            status = _txt(tds[2])
            note = _txt(tds[3])
            cite = ""; cite_date = ""; cite_url = ""
            if len(tds) > 4:
                sm = re.search(r'<a href="([^"]+)"[^>]*>([^<]+)</a>', tds[4])
                if sm:
                    cite_url, cite = sm.group(1), sm.group(2).strip()
                dm = re.search(r'<div class="muted">([^<]+)</div>', tds[4])
                if dm:
                    cite_date = dm.group(1).strip()
                if not cite:
                    cite = _txt(tds[4])
            extra = " · ".join(x for x in (cite, cite_date, when) if x)
            if extra:
                note = f"{note} ({extra})" if note else extra
            rows.append({
                "team": team,
                "player": player,
                "status": status,
                "note": note,
                "source": "tipoffstatus",
                "fetched_at": fetched_at,
                "pos": pos,
                "updated_at": cite_date,
                "url": game_url,
                "game": game,
            })
    if rows:
        return rows
    # Markdown fallback: game heading then a player table
    md = doc.get("markdown") or ""
    game = ""
    current_url = url
    for ln in md.splitlines():
        hm = re.search(r"\[([^\]]+)\]\((https://tipoffstatus.com/games/[^)]+)\)", ln)
        if hm and "at" in hm.group(1).lower():
            game, current_url = hm.group(1).strip(), hm.group(2)
        pm = re.search(
            r"\|\s*([^|]+?)<br>\s*([^|]+?)\s*\|\s*([GFC])\s*\|\s*([^|]+)\|\s*([^|]+)\|\s*([^|]*)\|",
            ln,
        )
        if pm:
            rows.append({
                "team": pm.group(2).strip(),
                "player": pm.group(1).strip(),
                "status": pm.group(4).strip(),
                "note": _txt(pm.group(5)),
                "source": "tipoffstatus",
                "fetched_at": fetched_at,
                "pos": pm.group(3).strip(),
                "updated_at": "",
                "url": current_url,
                "game": game,
            })
    return rows


PARSERS = {"action": parse_action, "tipoff": parse_tipoff}


def main(argv: list[str] | None = None) -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description="Pull NCAAB injury notes via Firecrawl")
    ap.add_argument("--out", default=os.path.join(here, "ncaab_injury_sample.jsonl"))
    ap.add_argument("--sources", default="action,tipoff",
                    help="Comma list: action, tipoff")
    args = ap.parse_args(argv)
    sources = [s.strip() for s in args.sources.split(",") if s.strip()]
    unknown = [s for s in sources if s not in URLS]
    if unknown:
        print("unknown sources:", ", ".join(unknown), file=sys.stderr)
        return 2
    est = EST_PER_SCRAPE * len(sources)
    try:
        rem = remaining_credits()
    except Exception as e:
        print("could not read Firecrawl credit balance; aborting:", e, file=sys.stderr)
        return 3
    print(f"Firecrawl remainingCredits={rem:.0f}; estimate={est}; floor={CREDIT_FLOOR}")
    if rem - est <= CREDIT_FLOOR:
        print("would breach credit floor; not scraping", file=sys.stderr)
        return 3

    fetched_at = iso_utc()
    all_rows: list[dict] = []
    spent = 0
    for src in sources:
        url = URLS[src]
        print(f"scraping {src}: {url}")
        try:
            out = firecrawl_scrape(url)
        except urllib.error.HTTPError as e:
            print(f"  HTTP {e.code}: {e.read()[:200]!r}", file=sys.stderr)
            return 4
        doc = _doc(out)
        used = doc.get("credits") or EST_PER_SCRAPE
        spent += float(used or 0)
        print(f"  creditsUsed={used} markdown={len(doc['markdown'])} html={len(doc['html'])}")
        rows = PARSERS[src](doc, fetched_at, url)
        print(f"  parsed {len(rows)} rows")
        all_rows.extend(rows)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
    with open(args.out, "w") as f:
        for row in all_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {len(all_rows)} rows to {args.out} (credits this run ~{spent})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
