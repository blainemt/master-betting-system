#!/usr/bin/env python3
"""Local Claude Duet inbox for Claude Bridge.

Claude Duet has no documented CLI or API reachable from this box.
research/docs_monitor/2026-12-26_four_platform_docs_audit.md records that Duet
has no CLI surface and that Google Drive is the handoff path. This tool only
creates a local mailbox. Queuing a brief does NOT deliver it to Duet.

Commands (run from /workspace/master-betting):
  python3 research/ops/duet_dispatch.py dispatch BRIEF.md [--dry-run]
  python3 research/ops/duet_dispatch.py list
  python3 research/ops/duet_dispatch.py claim DUET_ID
  python3 research/ops/duet_dispatch.py collect DUET_ID [--report LOCAL_REPORT.md]
  python3 research/ops/duet_dispatch.py send-direct DUET_ID

Claude Bridge claims queued briefs, obtains the result from Claude Duet through
an authorized handoff, and places the finished report at
research/ops/duet/returns/<id>.md or passes it to collect --report.
Nothing here uploads to Drive, posts to Jetpost, starts Claude Code, or changes
the paused Claude CLI. The Claude CLI is plan-billed and does not use Duet credit.

Unattended delivery would require either a supported Duet API/CLI available on
this box or a Duet agent able to read this local inbox directly. Until then,
Claude Bridge remains the manual bridge.
"""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import importlib.util
import json
import logging
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "research" / "ops" / "duet"
log = logging.getLogger("duet")


class DuetUnavailable(RuntimeError):
    pass


def load_daemon():
    path = ROOT / "research" / "daex_cloud" / "daex_247_daemon.py"
    spec = importlib.util.spec_from_file_location("duet_daex_helpers", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


d = load_daemon()


@contextmanager
def locked(base):
    base.mkdir(parents=True, exist_ok=True)
    with open(base / ".lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def check_id(task):
    if not isinstance(task, str) or not re.fullmatch(r"DUET_[0-9a-f]{16}", task):
        raise ValueError(f"invalid Duet task id: {task!r}")
    return task


def read_local(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"expected a regular local file: {path}")
    if path.suffix.lower() not in (".md", ".txt"):
        raise ValueError(f"expected a Markdown or text file: {path}")
    if re.search(r"(?i)(credential|secret|\.pem$|id_rsa)", path.name):
        raise ValueError(f"refusing sensitive input: {path}")
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError(f"file is empty: {path}")
    return text


def find(base, task):
    check_id(task)
    for folder in ("queue", "dispatched", "completed"):
        p = base / folder / f"{task}.md"
        if p.is_file() and not p.is_symlink():
            return folder, p
    raise FileNotFoundError(f"unknown Duet task: {task}")


def dispatch(brief, base=None, dry_run=False):
    """Mirror the DAEX queue with isolated, deduplicated local briefs."""
    base = Path(base or BASE)
    spec = read_local(Path(brief))
    task = "DUET_" + hashlib.sha256(spec.encode("utf-8")).hexdigest()[:16]
    cleaned = d.isolate_spec(task, spec)
    result = {
        "id": task,
        "status": "queued_local",
        "delivered_to_duet": False,
        "path": str(base / "queue" / f"{task}.md"),
        "return_path": str(base / "returns" / f"{task}.md"),
    }
    if dry_run:
        return {**result, "status": "dry_run"}
    with locked(base):
        try:
            folder, path = find(base, task)
        except FileNotFoundError:
            folder = None
        if folder:
            return {**result, "status": "duplicate", "location": folder, "path": str(path)}
        (base / "queue").mkdir(parents=True, exist_ok=True)
        text = (
            f"# Claude Duet research brief {task}\n\n"
            f"Claude Bridge: pull this brief locally and hand it to Claude Duet using Duet credit. "
            f"Return the finished report locally to research/ops/duet/returns/{task}.md.\n\n"
            "Research only. Nothing goes live without Blaine's approval. "
            "Do not use the plan-billed Claude Code CLI for this Duet work.\n\n"
            f"---\n\n{cleaned.strip()}\n"
        )
        d.atomic(base / "queue" / f"{task}.md", text)
    return result


def claim(task, base=None):
    base = Path(base or BASE)
    check_id(task)
    with locked(base):
        folder, path = find(base, task)
        if folder != "queue":
            raise ValueError(f"{task} is already in {folder}")
        dest = base / "dispatched" / path.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        path.replace(dest)
        return {"id": task, "status": "claimed_by_claude_bridge", "path": str(dest),
                "delivered_to_duet": False, "claimed_at": time.time()}


def collect(task, base=None, report=None):
    base = Path(base or BASE)
    check_id(task)
    with locked(base):
        folder, path = find(base, task)
        dest = base / "outputs" / task / "report.md"
        source = Path(report) if report else base / "returns" / f"{task}.md"
        if not source.exists():
            log.error("DUET REPORT MISSING for %s: no local report at %s; not completed", task, source)
            return {"id": task, "status": "missing_report", "location": folder}
        content = read_local(source)
        if folder == "queue":
            raise ValueError(f"{task} has not been claimed by Claude Bridge")
        for p in (base / "outputs", dest.parent, dest):
            if p.is_symlink():
                raise ValueError(f"refusing symlink {p}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        d.reports().write_new(dest, content)
        if folder != "completed":
            done = base / "completed" / path.name
            done.parent.mkdir(parents=True, exist_ok=True)
            path.replace(done)
        return {"id": task, "status": "completed", "report_path": str(dest)}


def listing(base=None):
    base = Path(base or BASE)
    return {folder: sorted(p.stem for p in (base / folder).glob("DUET_*.md"))
            for folder in ("queue", "dispatched", "completed")}


def send_direct(task):
    check_id(task)
    raise DuetUnavailable(
        f"Cannot send {task} directly: Claude Duet has no reachable API or CLI from this box. "
        "Use dispatch to place the brief in the local inbox for Claude Bridge. "
        "The local Claude CLI is not a Duet substitute."
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("dispatch")
    p.add_argument("brief", type=Path)
    p.add_argument("--dry-run", action="store_true")
    sub.add_parser("list")
    p = sub.add_parser("claim")
    p.add_argument("id")
    p = sub.add_parser("collect")
    p.add_argument("id")
    p.add_argument("--report", type=Path)
    p = sub.add_parser("send-direct")
    p.add_argument("id")
    args = ap.parse_args(argv)
    try:
        if args.command == "dispatch":
            out = dispatch(args.brief, dry_run=args.dry_run)
        elif args.command == "list":
            out = listing()
        elif args.command == "claim":
            out = claim(args.id)
        elif args.command == "collect":
            out = collect(args.id, report=args.report)
        else:
            out = send_direct(args.id)
    except DuetUnavailable as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(out, indent=2))
    return 1 if isinstance(out, dict) and out.get("status") == "missing_report" else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    sys.exit(main())
