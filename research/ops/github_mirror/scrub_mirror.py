#!/usr/bin/env python3
"""Scrub personal data from the GitHub mirror working tree (never touches the source system).

- Blaine's email -> <redacted-email>
- Kalshi user_id value -> "<redacted>"
- Account cash-balance fields in JSON/JSONL -> "<redacted>" (text-level, formatting preserved)
- Deposit / withdrawal figures and cash-balance amounts in prose -> <redacted>
Bet-level P&L (stake, payout, pnl, fees, cash-out proceeds) is kept.
Usage: scrub_mirror.py [REPO] [--dry]
"""
import os, re, json, subprocess, sys
from pathlib import Path

args = [a for a in sys.argv[1:] if not a.startswith("--")]
REPO = Path(args[0] if args else "/home/box/master-betting-mirror/repo")
DRY = "--dry" in sys.argv
EMAIL = re.compile("blaine" + "mtanner" + "@" + "gmail" + r"\.com", re.I)
UIDRE = re.compile("8a38" + "929e-c66c" + "-4c06-ad70-" + "daf26e91418b", re.I)
R = "<redacted>"

stats = {"email": 0, "user_id": 0, "json_cash_fields": 0, "deposit_amounts": 0,
         "cash_amounts": 0, "files_changed": 0}

SENS_KEY = (r'(?:balance_after[A-Za-z0-9_]*|balance_before[A-Za-z0-9_]*|cash_before[A-Za-z0-9_]*|cash_after[A-Za-z0-9_]*|'
            r'balance_dollars|balance_live|live_cash[A-Za-z0-9_]*|balance_at_inventory[A-Za-z0-9_]*|portfolio_value[A-Za-z0-9_]*|'
            r'cash_reconciliation|ending_balance[A-Za-z0-9_]*|balance_snapshot|older_raw_balance[A-Za-z0-9_]*|balance_usd[A-Za-z0-9_]*|'
            r'balance_breakdown|subaccount_balances)')
SCALAR = r'(?:"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|null|true|false)'
J_SCALAR = re.compile(r'("' + SENS_KEY + r'"\s*:\s*)(' + SCALAR + r')', re.I)
J_CONTAINER_START = re.compile(r'"' + SENS_KEY + r'"\s*:\s*[\[{]', re.I)

def find_container_end(s, i):
    depth = 0; instr = False; esc = False
    for j in range(i, len(s)):
        ch = s[j]
        if instr:
            if esc: esc = False
            elif ch == "\\": esc = True
            elif ch == '"': instr = False
            continue
        if ch == '"': instr = True
        elif ch in "[{": depth += 1
        elif ch in "]}":
            depth -= 1
            if depth == 0: return j + 1
    return len(s)

def replace_containers(text, pat):
    res = []; pos = 0
    while True:
        m = pat.search(text, pos)
        if not m: break
        start = m.end() - 1
        end = find_container_end(text, start)
        res.append(text[pos:start]); res.append('"' + R + '"')
        stats["json_cash_fields"] += 1
        pos = end
    res.append(text[pos:])
    return "".join(res)

def scrub_json_text(text, rel):
    text = replace_containers(text, J_CONTAINER_START)
    def rs(m):
        if m.group(2) in ("null", '"' + R + '"'): return m.group(0)
        stats["json_cash_fields"] += 1
        return m.group(1) + '"' + R + '"'
    text = J_SCALAR.sub(rs, text)
    base = os.path.basename(rel).lower()
    if "balance" in base or "raw_live" in rel or "portfolio" in base:
        text = re.sub(r'("(?:balance|cash)"\s*:\s*)(' + SCALAR + r')', rs, text)
    if "transfer" in base:
        text = replace_containers(text, re.compile(r'("(?:before|after)"\s*:\s*)\{'))
    return text

MONEY = r'[-−+]?\$\s?\d[\d,]*(?:\.\d+)?'
MONEYRE = re.compile(MONEY)
DEPW = re.compile(r'(deposit|withdraw)', re.I)
GENERIC = re.compile(r'(minimum deposit|deposit match|deposit bonus|bonus|promo|new customer|sign up|signup|first deposit|deposit wheel|referral|withdrawal minimum|min\.? deposit|t&c|terms|hypothetical|simulat|scenario|seed)', re.I)
DEP_AMT_A = re.compile(r'(?P<pre>\b(?:deposit(?:s|ed)?|withdraw(?:s|n|al|als|ew)?|net deposits?)\b(?:\s+(?:of|was|were|is|a|an|the|another|applied|fees?|total|totall?ing)){0,3}\s*(?:\(\d+\)\s*)?[:=]?\s*\**\s*)(?P<amt>' + MONEY + r')', re.I)
DEP_AMT_B = re.compile(r'(?P<amt>' + MONEY + r')(?P<post>\s*\**(?:\s+\w+){0,2}\s+(?:debit[- ]card\s+|bank\s+|ach\s+)?(?:deposit|withdrawal)s?\b)', re.I)
DEP_PUT = re.compile(r'(?P<pre>(?:put|add|added|transfer(?:red)?)\s+\**)(?P<amt>' + MONEY + r')(?P<post>\s*\**\s+in\b)', re.I)

CASH = re.compile(
    r'(?P<pre>\b(?:live\s+cash|cash\s+balance|cash\s+check|account\s+cash|available\s+cash|ledger\s+cash|cash|balance|bankroll|portfolio(?:\s+value)?)\b'
    r'(?:\*\*)?\s*(?:\([^)\n]{0,40}\))?\s*(?:\*\*)?\s*(?:[:=|]|is|was|of|at|to|went\s+from|from)?\s*(?:\*\*)?\s*)'
    r'(?P<amt>' + MONEY + r')', re.I)
CASHOUT = re.compile(r'cash[\s-]?out', re.I)
TABLE_ROW = re.compile(r'^\s*\|\s*\**\s*(cash|balance|true bankroll|bankroll|portfolio(?: value)?|net deposits?|deposits?(?: / withdrawals?)?|withdrawals?(?: applied)?|cash balance|lifetime realized \(cash[^|]*\))\b[^|]*\|', re.I)
SHARD = re.compile(r'(?P<pre>(?:\bmain\b|\bcombos\b|\bex[0-3]\b|exchange index\s*[0-3]|index\s*[0-3]|shard\s*[0-3])[\x60]?\s*(?:[:=])?\s*\**\s*)(?P<amt>' + MONEY + r')', re.I)
CASHWORD = re.compile(r'\b(cash|balance|bankroll|portfolio)\b', re.I)

def scrub_line(body, rel):
    if DEPW.search(body) and MONEYRE.search(body):
        generic = bool(GENERIC.search(body)) and not re.search(r'blaine|net deposit', body, re.I)
        if not generic:
            def rd2(m):
                stats["deposit_amounts"] += 1
                gd = m.groupdict(); return (gd.get("pre") or "") + R + (gd.get("post") or "")
            body = DEP_AMT_A.sub(rd2, body)
            body = DEP_AMT_B.sub(rd2, body)
            if re.search(r'deposit', body, re.I):
                body = DEP_PUT.sub(rd2, body)
    def rep(m):
        if CASHOUT.search(m.group("pre")):
            return m.group(0)
        stats["cash_amounts"] += 1
        return m.group("pre") + R
    body = CASH.sub(rep, body)
    if TABLE_ROW.search(body):
        cells = body.split("|")
        for i in range(2, len(cells)):
            if MONEYRE.search(cells[i]):
                stats["cash_amounts"] += len(MONEYRE.findall(cells[i]))
                cells[i] = MONEYRE.sub(R, cells[i])
        body = "|".join(cells)
    if CASHWORD.search(body):
        def rs(m):
            stats["cash_amounts"] += 1
            return m.group("pre") + R
        body = SHARD.sub(rs, body)
    return body

def scrub_text_lines(text, rel):
    out = []
    for ln in text.splitlines(keepends=True):
        body = ln.rstrip("\r\n"); end = ln[len(body):]
        out.append(scrub_line(body, rel) + end)
    return "".join(out)

def process(rel):
    p = REPO / rel
    if rel.endswith(".zst") or p.is_symlink() or not p.is_file():
        return
    raw = p.read_bytes()
    if b"\0" in raw[:8000]:
        return
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return
    orig = text
    stats["email"] += len(EMAIL.findall(text)); text = EMAIL.sub("<redacted-email>", text)
    stats["user_id"] += len(UIDRE.findall(text)); text = UIDRE.sub(R, text)
    if rel.endswith((".json", ".jsonl")):
        text = scrub_json_text(text, rel)
    text = scrub_text_lines(text, rel)
    if text != orig:
        stats["files_changed"] += 1
        if not DRY:
            p.write_text(text, encoding="utf-8")


# ---- extra pass ----
BT = chr(96)
M2 = r'[-−+]?\$\s?\d[\d,]*(?:\.\d+)?'
CASHPHRASE = re.compile(r'\b(cash|balance|bankroll)\b', re.I)
BETWORD = re.compile(r'(stake|staked|payout|pays|paid|p&l|pnl|profit|loss|lost|won|fee|all-in|proceeds|cost|return|net|floor|minimum|min\b|ticket|fills?|settlements?|totaling|total)', re.I)
def extra_line(body):
    if not CASHPHRASE.search(body):
        return body
    def rbt(m):
        stats["cash_amounts"] += 1
        return m.group("pre") + R + BT
    body = re.sub(r'(?P<pre>\b(?:cash|balance|bankroll)\b[^' + BT + r'\n$]{0,40}' + BT + r')(?P<amt>' + M2 + r')' + BT, rbt, body, flags=re.I)
    pat = re.compile(r'\b(?:live\s+)?cash\b(?:\s+(?:before|after|balance|check|identity))?\b(?P<mid>(?:[^$.\n]|\.\d){0,70}?)(?P<amt>' + M2 + r')', re.I)
    def rc(m):
        mid = m.group("mid")
        if BETWORD.search(mid):
            return m.group(0)
        if CASHOUT.search(m.group(0)):
            return m.group(0)
        if not re.search(r'(before|after|was|is|at|of|to|from|:|=|\||ledgered|left|remaining)', m.group(0), re.I):
            return m.group(0)
        stats["cash_amounts"] += 1
        return m.group(0)[:len(m.group(0)) - len(m.group("amt"))] + R
    body = pat.sub(rc, body)
    body = re.sub(r'(<redacted>\s+to\s+\**)' + M2, lambda m: m.group(1) + R, body)
    def rp(m):
        stats["cash_amounts"] += 1
        return m.group(1) + R
    body = re.sub(r'(' + BT + r'?portfolio_value' + BT + r'?\**\s*(?:[:=]|\|)?\s*\**\s*)' + M2, rp, body)
    if DEPW.search(body):
        def rdd(m):
            stats["deposit_amounts"] += 1
            return m.group(1) + R
        body = re.sub(r'(deposit(?:ed|s)?\b[^.\n]{0,40}?\band\s+\**)' + M2, rdd, body, flags=re.I)
    return body

def scrub_text_lines(text, rel):
    out = []
    for ln in text.splitlines(keepends=True):
        body = ln.rstrip("\r\n"); end = ln[len(body):]
        out.append(extra_line(scrub_line(body, rel)) + end)
    return "".join(out)

_orig_process = process
CREATOR = re.compile("(?<![0-9a-f])" + "9951" + "6d7e" + "(?:e7a9e589f0a977f24ce35a5b7e66f1cb23b68439f3142a29d0124923)?(?![0-9a-f])")
stats["creator_id"] = 0
def process(rel):
    p = REPO / rel
    if p.is_file() and not p.is_symlink() and not rel.endswith(".zst"):
        try:
            t = p.read_bytes().decode("utf-8")
        except Exception:
            t = None
        if t is not None and CREATOR.search(t):
            stats["creator_id"] += len(CREATOR.findall(t))
            if not DRY:
                p.write_text(CREATOR.sub(R, t), encoding="utf-8")
    return _orig_process(rel)


def main():
    files = subprocess.check_output(["git", "-C", str(REPO), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]).decode().split("\0")
    for rel in files:
        if rel:
            process(rel)
    print(json.dumps(stats))

main()

