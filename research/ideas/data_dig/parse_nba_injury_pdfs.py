#!/usr/bin/env python3
"""Parse official NBA injury-report PDFs already stored under raw/nba_injury_pdf/.

Each row is tagged with the report's printed as-of timestamp (leak-free).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw" / "nba_injury_pdf"
CLEAN = ROOT / "clean"
LOGS = ROOT / "logs"

STATUS_RE = re.compile(
    r"\b(Available|Probable|Questionable|Doubtful|Out|Not With Team|Will Not Return|Did Not Return)\b",
    re.I,
)
HEADER_RE = re.compile(r"Injury Report:\s*(\d{1,2}/\d{1,2}/\d{2,4})\s+(\d{1,2}:\d{2}\s*[AP]M)", re.I)
DATE_RE = re.compile(r"^(\d{1,2}/\d{1,2}/\d{4})\s+")
MATCHUP_RE = re.compile(r"\b([A-Z]{2,3}@([A-Z]{2,3}))\b")
TEAM_HINTS = set()  # filled from rows as we see them; not required
PLAYER_RE = re.compile(r"([A-Za-z][A-Za-z\.\'\-]+,\s+[A-Za-z][A-Za-z\.\'\-]+(?:\s+[A-Za-z][A-Za-z\.\'\-]+)?)")


def pdf_text(path: Path) -> str:
    r = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=False)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[:300])
    return r.stdout


def parse_report_time(text: str, filename: str) -> dict:
    m = HEADER_RE.search(text)
    out = {"report_date_printed": None, "report_time_printed": None, "filename": filename}
    if m:
        out["report_date_printed"] = m.group(1)
        out["report_time_printed"] = m.group(2).strip()
    # filename Injury-Report_2026-10-21_01_00PM.pdf
    fm = re.search(r"Injury-Report_(\d{4}-\d{2}-\d{2})_(\d{2}_\d{2}(?:AM|PM))", filename)
    if fm:
        out["report_date"] = fm.group(1)
        out["report_time_et"] = fm.group(2)
        # construct as-of ISO in America/New_York then store ET label
        hhmm, ap = fm.group(2)[:-2], fm.group(2)[-2:]
        hh, mm = hhmm.split("_")
        hh = int(hh)
        if ap == "PM" and hh != 12:
            hh += 12
        if ap == "AM" and hh == 12:
            hh = 0
        out["report_asof_et"] = f"{fm.group(1)} {hh:02d}:{mm}:00 ET"
    return out


def parse_text(text: str, filename: str) -> list[dict]:
    meta = parse_report_time(text, filename)
    rows = []
    current_game_date = None
    current_game_time = None
    current_matchup = None
    current_team = None
    pending = None  # open player row waiting for wrapped reason

    def flush():
        nonlocal pending
        if pending:
            pending["reason"] = re.sub(r"\s+", " ", (pending.get("reason") or "")).strip()
            rows.append(pending)
            pending = None

    # drop form-feed page headers
    lines = []
    for ln in text.splitlines():
        if re.search(r"Page \d+ of \d+", ln):
            continue
        if ln.strip().startswith("Injury Report:") and HEADER_RE.search(ln):
            continue
        if "Game Date" in ln and "Current Status" in ln:
            continue
        lines.append(ln)

    # A typical row has: date? time? matchup? team? player status reason
    # Wrapped reason is indented leftover text without a status word.
    for ln in lines:
        raw = ln.rstrip()
        if not raw.strip():
            continue
        # new game date at start of line
        dm = re.match(r"\s*(\d{1,2}/\d{1,2}/\d{4})(\s+(\d{1,2}:\d{2}\s*\(ET\)))?", raw)
        if dm and STATUS_RE.search(raw) is None and "," not in raw.split()[0] if raw.split() else True:
            # could still be a player-less header line
            if re.match(r"\s*\d{1,2}/\d{1,2}/\d{4}", raw):
                current_game_date = dm.group(1)
                if dm.group(3):
                    current_game_time = dm.group(3).strip()
                mm = MATCHUP_RE.search(raw)
                if mm:
                    current_matchup = mm.group(1)

        mm = MATCHUP_RE.search(raw)
        if mm:
            current_matchup = mm.group(1)
            # team may follow matchup on same line
        sm = STATUS_RE.search(raw)
        pm = PLAYER_RE.search(raw)
        if sm and pm:
            flush()
            status = sm.group(1)
            player = pm.group(1).strip()
            # team: text between matchup and player, or before player
            before = raw[: pm.start()]
            # strip date/time/matchup
            before = re.sub(r"\d{1,2}/\d{1,2}/\d{4}", " ", before)
            before = re.sub(r"\d{1,2}:\d{2}\s*\(ET\)", " ", before)
            before = MATCHUP_RE.sub(" ", before)
            team = re.sub(r"\s+", " ", before).strip()
            if team:
                current_team = team
            reason = raw[sm.end():].strip()
            # also reason may sit between player and status? usually status then reason
            pending = {
                **meta,
                "game_date": current_game_date,
                "game_time_et": current_game_time,
                "matchup": current_matchup,
                "team": current_team,
                "player": player,
                "status": status.title() if status.lower() != "out" else "Out",
                "reason": reason,
                "source_file": filename,
            }
        elif pending and not sm and not re.match(r"\s*\d{1,2}/\d{1,2}/\d{4}", raw):
            # continuation of reason (or a team name only)
            chunk = raw.strip()
            # if this looks like a team name (no comma, title case, 2+ words, no injury words) update team for next
            if "," not in chunk and not re.search(r"Injury|Illness|G League|Not With|Rest|Personal|Suspension|Surgery|Sprain|Strain", chunk, re.I):
                # could be a team-only line
                if 2 <= len(chunk.split()) <= 4 and chunk[0].isupper():
                    current_team = chunk
                    continue
            pending["reason"] = (pending.get("reason") or "") + " " + chunk
        elif mm and not sm:
            # matchup / team header without a player
            after = raw[mm.end():].strip()
            if after and "," not in after:
                current_team = after
    flush()
    return rows


def main():
    all_rows = []
    problems = []
    files = sorted(RAW.glob("Injury-Report_*.pdf"))
    for fp in files:
        try:
            text = pdf_text(fp)
            rows = parse_text(text, fp.name)
            all_rows.extend(rows)
            print(f"OK {fp.name} n={len(rows)}", flush=True)
            if len(rows) < 10:
                problems.append({"file": fp.name, "n": len(rows), "note": "low row count"})
        except Exception as e:
            problems.append({"file": fp.name, "error": f"{type(e).__name__}: {e}"})
            print("FAIL", fp.name, e, flush=True)
    df = pd.DataFrame(all_rows)
    CLEAN.mkdir(parents=True, exist_ok=True)
    out = CLEAN / "nba_official_injury_reports_2026-10-21_2026-11-30.parquet"
    df.to_parquet(out, index=False)
    # also a latest-per-day (5pm if present else last)
    summary = {
        "n_files_parsed": len(files),
        "n_rows": int(len(df)),
        "n_problem_files": len(problems),
        "problems": problems,
        "date_min": str(df["report_date"].min()) if len(df) else None,
        "date_max": str(df["report_date"].max()) if len(df) else None,
        "n_days": int(df["report_date"].nunique()) if len(df) else 0,
        "n_players_unique": int(df["player"].nunique()) if len(df) else 0,
        "status_counts": df["status"].value_counts().to_dict() if len(df) else {},
        "path": str(out),
    }
    LOGS.mkdir(parents=True, exist_ok=True)
    (LOGS / "nba_injury_pdf_parse.json").write_text(json.dumps(summary, indent=2, default=str))
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
