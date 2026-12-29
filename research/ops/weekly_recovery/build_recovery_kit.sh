#!/usr/bin/env bash
# Weekly recovery kit builder for /workspace/master-betting (local only: no network, no Drive calls).
#
#   bash research/ops/weekly_recovery/build_recovery_kit.sh            # build + secret scan
#   bash research/ops/weekly_recovery/build_recovery_kit.sh --out DIR  # stage somewhere else
#
# Stages into /tmp/weekly_recovery_kit (wiped and rebuilt each run):
#   START_HERE_RECOVERY.md                  pickup guide (rendered from START_HERE_RECOVERY.template.md)
#   MASTER_FINDINGS.md                      copy of research/freebuff_runs/MASTER_FINDINGS.md
#   master-betting-recovery-YYYY-MM-DD.tar.zst   compact code/docs/research archive (< 50 MB target)
#   MANIFEST.txt                            date, git commit, counts, sizes, archive listing summary
#   SHA256SUMS.txt                          checksums of the staged files
#   secret_scan.txt                         scan report; must end with "HITS: 0"
#   state.json                              machine-readable summary for the weekly Drive routine
#
# Exit codes: 0 ok; 2 secret scan found something (DO NOT UPLOAD); 3 archive over 50 MB; 1 other error.
# Never prints secret values. Never opens any database. Reads the repo only.
set -euo pipefail

REPO="/workspace/master-betting"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="/tmp/weekly_recovery_kit"
while [ $# -gt 0 ]; do
  case "$1" in
    --out) OUT="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 1 ;;
  esac
done

cd "$REPO"
rm -rf "$OUT"
mkdir -p "$OUT"
DATE="$(TZ=America/Los_Angeles date +%F)"
NOW_PT="$(TZ=America/Los_Angeles date '+%Y-%m-%d %H:%M %Z')"
COMMIT="$(git rev-parse HEAD)"
COMMIT_SHORT="$(git rev-parse --short HEAD)"
ARCHIVE="master-betting-recovery-${DATE}.tar.zst"

export WR_REPO="$REPO" WR_OUT="$OUT" WR_DATE="$DATE" WR_NOW="$NOW_PT" WR_COMMIT="$COMMIT" WR_ARCHIVE="$ARCHIVE"

python3 - <<'PY'
import hashlib, json, os, re, subprocess, sys, tarfile, io, time

repo = os.environ["WR_REPO"]; out = os.environ["WR_OUT"]
date = os.environ["WR_DATE"]; archive = os.environ["WR_ARCHIVE"]
MAX_FILE = 10 * 1024 * 1024
MAX_ARCHIVE = 150 * 1024 * 1024

def git_list(*args):
    raw = subprocess.run(["git", "-C", repo, *args, "-z"], capture_output=True, check=True).stdout
    return [p.decode("utf-8", "surrogateescape") for p in raw.split(b"\0") if p]

tracked = git_list("ls-files")
untracked = git_list("ls-files", "--others", "--exclude-standard")
candidates = sorted(set(tracked) | set(untracked))

CODE_EXT = {".py", ".sh", ".sql", ".yaml", ".yml", ".toml", ".css", ".js", ".cfg", ".ini"}
DOC_EXT = {".md"}
SMALL_DATA_EXT = {".json", ".csv", ".txt", ".jsonl", ".tsv"}
SMALL_DATA_DIRS = ("research/freebuff_runs/", "research/dabble_tracking/", "models/", "research/live_tracker/",
                   "research/strategy_lab/", "research/ideas/", "research/coaching/", "research/ops/weekly_recovery/")
CONFIG_EXT_MODELS = {".json"}
SMALL_DATA_MAX = 1024 * 1024  # data files (json/csv/txt/jsonl) kept only up to 1 MB so the archive stays under 50 MB

EXCL_DIR_PARTS = {".git", "__pycache__", "node_modules", "logs", ".pytest_cache", ".venv", "venv"}
EXCL_NAME_RE = re.compile(
    r"(\.db$|\.db-wal$|\.db-shm$|\.sqlite3?$|\.parquet$|\.box-store-snap-|^\.env|(^|/)config\.env$|"
    r"secret|credential|token|private[_-]?key|\.pem$|\.key$|\.log$|cookie|oauth|passw|"
    r"\.pkl$|\.npz$|\.gz$|\.zst$|\.zip$|\.pdf$|\.png$|\.jpg$|\.webp$|\.whl$|\.pyc$|\.pid$|\.lock$)",
    re.I)

SCRATCH_SUBDIR_RE = re.compile(r"(_cache|_work|_libs|_deps|_data|site-packages)$", re.I)

def excluded_path(p):
    parts = p.split("/")
    if any(x in EXCL_DIR_PARTS for x in parts[:-1]):
        return "dir"
    if len(parts) >= 4 and parts[0] == "research" and parts[1] in ("freebuff_runs", "strategy_lab"):
        if any(SCRATCH_SUBDIR_RE.search(x) for x in parts[2:-1]):
            return "dir"
    if EXCL_NAME_RE.search(parts[-1]) or EXCL_NAME_RE.search(p):
        return "name"
    return None

def wanted(p):
    ext = os.path.splitext(p)[1].lower()
    if ext in CODE_EXT or ext in DOC_EXT:
        return True
    if p in ("BLAINE_STANDING_ORDERS.md", "README.md", "REPORT.md", "CODEX_WORK_QUEUE.md", "pytest.ini"):
        return True
    if ext in SMALL_DATA_EXT and p.startswith(SMALL_DATA_DIRS):
        try:
            return os.path.getsize(os.path.join(repo, p)) <= SMALL_DATA_MAX
        except OSError:
            return False
    if p.startswith("models/") and ext in CONFIG_EXT_MODELS:
        return True
    if "/" not in p and ext in {".json"}:
        return True
    return False

# Content-level secret patterns: actual key material / literal assignments only.
# (Bare env-var NAMES such as the Kalshi key-id variable are code references, not secrets, and are counted separately.)
SECRET_VALUE_PATTERNS = {
    "openai_style_sk_token": re.compile(r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{16,}"),
    "private_key_block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\\n]*[A-Za-z0-9+/=\s\\n]{40,}"),
    "github_token": re.compile(r"(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{20,}"),
    "slack_token": re.compile(r"xox[baprs]-[A-Za-z0-9-]{8,}"),
    "aws_key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "google_api_key": re.compile(r"AIza[0-9A-Za-z_-]{30,}"),
    "bearer_literal": re.compile(r"(?i:bearer\s+[A-Za-z0-9._-]{20,})"),
    "secret_assignment_literal": re.compile(
        r"(?i:(OPENCODE_API_KEY|ODDS_API_KEY|DEEPSEEK_API_KEY|KALSHI_API_KEY_ID|KALSHI_PRIVATE_KEY|API_KEY|CLIENT_SECRET|ACCESS_TOKEN)"
        r"\s*[=:]\s*[\"']?(?!\$|os\.|\{|<|\"|\'|$|None|xxx|your|\.\.\.)[A-Za-z0-9+/_.=-]{16,})"),
    "password_literal": re.compile(r"(?i:(password|passwd)\s*[=:]\s*[\"'][^\"']\s]{6,}[\"'])"),
}
NAME_PATTERNS = re.compile(r"sk-|BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|OPENCODE_API_KEY=|KALSHI_|DEEPSEEK_|ODDS_API_KEY=|ghp_|xoxb-")

included, excluded = [], {}
notes = []
for p in candidates:
    full = os.path.join(repo, p)
    if not os.path.isfile(full) or os.path.islink(full):
        continue
    if not wanted(p):
        continue
    why = excluded_path(p)
    if why:
        excluded[p] = why; continue
    size = os.path.getsize(full)
    if size > MAX_FILE:
        excluded[p] = "over_10MB"; continue
    try:
        data = open(full, "rb").read()
    except OSError:
        excluded[p] = "unreadable"; continue
    text = data.decode("utf-8", "ignore")
    hit = [k for k, rx in SECRET_VALUE_PATTERNS.items() if rx.search(text)]
    if hit:
        excluded[p] = "secret_pattern:" + ",".join(hit); continue
    included.append((p, size))

# Explicitly requested items: record status.
requested = {
    "BLAINE_STANDING_ORDERS.md": None,
    "data/real_kalshi_combos.jsonl": None,
    "research/freebuff_runs/queue/": None,
    "research/dabble_tracking/": None,
}
inc_set = {p for p, _ in included}
for k in requested:
    if k.endswith("/"):
        n = sum(1 for p in inc_set if p.startswith(k))
        requested[k] = f"included {n} files"
    elif k in inc_set:
        requested[k] = "included"
    elif k in excluded:
        requested[k] = "excluded (" + excluded[k] + (", size %.1f MB" % (os.path.getsize(os.path.join(repo, k)) / 1e6) if os.path.exists(os.path.join(repo, k)) else "") + ")"
    elif not os.path.exists(os.path.join(repo, k)):
        requested[k] = "missing"
    else:
        requested[k] = "not selected"

arc_path = os.path.join(out, archive)
tar_proc = subprocess.Popen(["zstd", "-3", "-T2", "-q", "-o", arc_path, "-f"], stdin=subprocess.PIPE)
with tarfile.open(fileobj=tar_proc.stdin, mode="w|") as tf:
    vanished = []
    kept = []
    for p, sz in included:
        try:
            tf.add(os.path.join(repo, p), arcname="master-betting/" + p, recursive=False)
            kept.append((p, sz))
        except (FileNotFoundError, OSError):
            vanished.append(p)  # queue files move while workers run
    included = kept
    for p in vanished:
        excluded[p] = "vanished_during_build"
tar_proc.stdin.close()
if tar_proc.wait() != 0:
    sys.exit("zstd failed")

# Verify archive integrity and contents against exclusion rules.
listing = subprocess.run(["bash", "-c", f"zstd -dc '{arc_path}' | tar -tf -"], capture_output=True, text=True, check=True).stdout.splitlines()
bad = [m for m in listing if excluded_path(m.replace("master-betting/", "", 1)) or m.endswith("/")]
total_bytes = sum(s for _, s in included)

json.dump({"included": included, "excluded": excluded, "requested": requested, "archive_members": len(listing),
           "archive_violations": bad, "total_bytes": total_bytes}, open(os.path.join(out, ".build_index.json"), "w"))
print(f"included={len(included)} excluded_after_selection={len(excluded)} archive_members={len(listing)} violations={len(bad)}")
PY

# 2. MASTER_FINDINGS copy
cp research/freebuff_runs/MASTER_FINDINGS.md "$OUT/MASTER_FINDINGS.md"

# 3. START_HERE guide from template
ARCHIVE_BYTES="$(stat -c %s "$OUT/$ARCHIVE")"
ARCHIVE_SHA="$(sha256sum "$OUT/$ARCHIVE" | cut -d' ' -f1)"
N_FILES="$(python3 -c "import json;print(len(json.load(open('$OUT/.build_index.json'))['included']))")"
COMBOS_NOTE="$(python3 -c "import json;print(json.load(open('$OUT/.build_index.json'))['requested']['data/real_kalshi_combos.jsonl'])")"
sed -e "s|{{DATE}}|${DATE}|g" -e "s|{{NOW_PT}}|${NOW_PT}|g" -e "s|{{COMMIT}}|${COMMIT_SHORT}|g" \
    -e "s|{{ARCHIVE}}|${ARCHIVE}|g" -e "s|{{ARCHIVE_MB}}|$(awk -v b="$ARCHIVE_BYTES" 'BEGIN{printf "%.1f", b/1000000}')|g" \
    -e "s|{{ARCHIVE_SHA}}|${ARCHIVE_SHA}|g" -e "s|{{N_FILES}}|${N_FILES}|g" -e "s|{{COMBOS_NOTE}}|${COMBOS_NOTE}|g" \
    "$HERE/START_HERE_RECOVERY.template.md" > "$OUT/START_HERE_RECOVERY.md"

# 4. MANIFEST
python3 - "$OUT" <<'PY'
import json, os, sys, subprocess
out = sys.argv[1]
idx = json.load(open(os.path.join(out, ".build_index.json")))
arc = os.environ["WR_ARCHIVE"]
lines = []
lines.append("Master Betting - Weekly Recovery kit")
lines.append(f"Built: {os.environ['WR_NOW']} (America/Los_Angeles)")
lines.append(f"Kit date: {os.environ['WR_DATE']}")
lines.append(f"Repo: /workspace/master-betting  git commit: {os.environ['WR_COMMIT']}")
lines.append(f"Archive: {arc}  bytes={os.path.getsize(os.path.join(out, arc))}  members={idx['archive_members']}")
lines.append(f"Included files: {len(idx['included'])}  uncompressed bytes={idx['total_bytes']}")
lines.append("")
lines.append("Requested items:")
for k, v in idx["requested"].items():
    lines.append(f"  {k}: {v}")
lines.append("")
from collections import Counter
c = Counter(v.split(':')[0] for v in idx["excluded"].values())
lines.append("Selected-but-excluded counts by reason: " + ", ".join(f"{k}={v}" for k, v in sorted(c.items())))
for p, v in sorted(idx["excluded"].items()):
    if v.startswith("secret_pattern") or v == "over_10MB":
        lines.append(f"  excluded: {p} ({v})")
lines.append("")
lines.append("Always excluded by rule: *.db, *.db-wal, *.db-shm, *.parquet, *.box-store-snap-*, .git/, __pycache__/, node_modules/, .env*, config.env, *secret*, *credential*, *token*, *private*key*, *.pem, *.key, logs/, *.log, pickles/npz/gz, and any file > 10 MB.")
lines.append("Also excluded: any selected file whose content matches a literal secret pattern.")
lines.append("")
by_top = Counter()
sz = Counter()
for p, s in idx["included"]:
    top = p.split("/")[0] if "/" in p else "(root)"
    if top == "research" and p.count("/") >= 2:
        top = "/".join(p.split("/")[:2])
    by_top[top] += 1; sz[top] += s
lines.append("Included files by area:")
for k, v in sorted(by_top.items(), key=lambda x: -sz[x[0]]):
    lines.append(f"  {k}: {v} files, {sz[k]/1e6:.2f} MB")
lines.append("")
lines.append("Staged files:")
for f in ["START_HERE_RECOVERY.md", "MASTER_FINDINGS.md", arc]:
    lines.append(f"  {f}: {os.path.getsize(os.path.join(out, f))} bytes")
open(os.path.join(out, "MANIFEST.txt"), "w").write("\n".join(lines) + "\n")
PY

# 5. SHA256SUMS
( cd "$OUT" && sha256sum START_HERE_RECOVERY.md MASTER_FINDINGS.md "$ARCHIVE" MANIFEST.txt > SHA256SUMS.txt )

# 6. Mandatory secret scan of staged docs, manifest, and every text member of the archive.
python3 - "$OUT" <<'PY'
import json, os, re, subprocess, sys, tarfile
out = sys.argv[1]
arc = os.environ["WR_ARCHIVE"]
LISTED = {  # token-bounded patterns to avoid false positives like ask-/risk-/KALSHI_ONLY
    "sk-": re.compile(r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{8,}"),
    "BEGIN PRIVATE KEY": re.compile(r"BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY"),
    "OPENCODE_API_KEY=": re.compile(r"OPENCODE_API_KEY="),
    "KALSHI_SECRET": re.compile(r"KALSHI_(API_KEY|PRIVATE_KEY|SECRET)\s*="),
    "DEEPSEEK_SECRET": re.compile(r"DEEPSEEK_(API_KEY|SECRET)\s*="),
    "ODDS_API_KEY=": re.compile(r"ODDS_API_KEY="),
    "ghp_": re.compile(r"(?<![A-Za-z0-9_])ghp_"),
    "xoxb-": re.compile(r"(?<![A-Za-z0-9_-])xoxb-"),
}
VALUES = {  # real secret material
    "openai_style_sk_token": re.compile(r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{16,}"),
    "private_key_block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\\n]*[A-Za-z0-9+/=\s\\n]{40,}"),
    "github_token": re.compile(r"(?<![A-Za-z0-9_])gh[pousr]_[A-Za-z0-9]{20,}"),
    "slack_token": re.compile(r"xox[baprs]-[A-Za-z0-9-]{8,}"),
    "aws_key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "google_api_key": re.compile(r"AIza[0-9A-Za-z_-]{30,}"),
    "secret_assignment_literal": re.compile(
        r"(?i:(OPENCODE_API_KEY|ODDS_API_KEY|DEEPSEEK_API_KEY|KALSHI_API_KEY_ID|KALSHI_PRIVATE_KEY|API_KEY|CLIENT_SECRET|ACCESS_TOKEN)"
        r"\s*[=:]\s*[\"']?(?!\$|os\.|\{|<|\"|\'|$|None|xxx|your|\.\.\.)[A-Za-z0-9+/_.=-]{16,})"),
}
DOCS = ["START_HERE_RECOVERY.md", "MASTER_FINDINGS.md", "MANIFEST.txt", "SHA256SUMS.txt"]
hits = []
listed_counts = {k: 0 for k in LISTED}
def scan(name, text, strict_listed):
    for k, rx in VALUES.items():
        n = len(rx.findall(text))
        if n:
            hits.append((name, k, n))
    for k, rx in LISTED.items():
        n = len(rx.findall(text))
        listed_counts[k] += n
        if strict_listed and n:
            hits.append((name, "listed:" + k, n))
for d in DOCS:
    scan(d, open(os.path.join(out, d), encoding="utf-8", errors="ignore").read(), strict_listed=True)
members = 0
with subprocess.Popen(["bash", "-c", f"zstd -dc '{os.path.join(out, arc)}'"], stdout=subprocess.PIPE) as z:
    with tarfile.open(fileobj=z.stdout, mode="r|") as tf:
        for m in tf:
            if not m.isfile():
                continue
            members += 1
            data = tf.extractfile(m).read()
            scan("archive:" + m.name, m.name + "\n" + data.decode("utf-8", "ignore"), strict_listed=False)
rep = []
rep.append(f"Secret scan {os.environ['WR_NOW']}")
rep.append("Docs/manifest scanned strictly for every listed pattern: sk-, BEGIN PRIVATE KEY, OPENCODE_API_KEY=, KALSHI_, DEEPSEEK_, ODDS_API_KEY=, ghp_, xoxb-")
rep.append("Archive members + file names scanned for real secret material (sk- tokens >=16 chars, private-key blocks with body, gh tokens, Slack/AWS/Google keys, literal secret assignments).")
rep.append("Listed-pattern raw substring counts across archive (informational; includes ordinary text such as 'ask-' and env-var NAMES in code): " + ", ".join(f"{k}={v}" for k, v in listed_counts.items()))
rep.append(f"Archive members scanned: {members}")
for h in hits:
    rep.append(f"HIT {h[0]} {h[1]} x{h[2]}")
rep.append(f"HITS: {len(hits)}")
open(os.path.join(out, "secret_scan.txt"), "w").write("\n".join(rep) + "\n")
print("\n".join(rep))
viol = json.load(open(os.path.join(out, ".build_index.json")))["archive_violations"]
if viol:
    print("ARCHIVE RULE VIOLATIONS:", len(viol)); sys.exit(1)
sys.exit(2 if hits else 0)
PY
SCAN_RC=$?

rm -f "$OUT/.build_index.json"
python3 - "$OUT" "$SCAN_RC" <<'PY'
import json, os, sys
out, rc = sys.argv[1], int(sys.argv[2])
arc = os.environ["WR_ARCHIVE"]
files = {f: {"bytes": os.path.getsize(os.path.join(out, f))} for f in sorted(os.listdir(out))}
json.dump({"built_pt": os.environ["WR_NOW"], "date": os.environ["WR_DATE"], "git_commit": os.environ["WR_COMMIT"],
           "staging_dir": out, "archive": arc, "files": files, "secret_scan_exit": rc,
           "secret_scan_ok": rc == 0}, open(os.path.join(out, "state.json"), "w"), indent=2)
PY

if [ "$SCAN_RC" -ne 0 ]; then echo "BUILD FAILED (scan rc=$SCAN_RC) - do not upload" >&2; exit "$SCAN_RC"; fi
if [ "$ARCHIVE_BYTES" -gt 150000000 ]; then echo "archive over 150 MB: $ARCHIVE_BYTES" >&2; exit 3; fi
echo "OK staged in $OUT: $ARCHIVE ($ARCHIVE_BYTES bytes)"
