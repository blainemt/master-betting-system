"""Return DAEX reports from saved cloud transcripts.

Private DAEX Cloud computers refuse direct file pulls. Saved cloud transcript
reads do not wake a computer.
"""
import json
import os
import re
import tempfile
import time

DELIVERABLES = ("report.md", "variant_ledger.csv")
TASK_RE = re.compile(r"(?m)^New standalone research task (daex247_[A-Za-z0-9_-]+)\. This supersedes")
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
MAX_PAGES = 16
MAX_ATTEMPTS = 3
FETCH_SECONDS = 90


def truncated(text):
    return isinstance(text, str) and any(
        x in text for x in ("[DAEX] Large tool result was shortened", "[Truncated — full output"))


def task_start(event):
    v = event.get("event", {})
    if v.get("type") == "user_message" and isinstance(v.get("text"), str):
        m = TASK_RE.search(v["text"])
        if m:
            return m.group(1)
    return None


def select_task(events, task):
    starts = [i for i, e in enumerate(events) if task_start(e) == task]
    if not starts:
        return None
    start = starts[-1]
    end = next((i for i in range(start + 1, len(events)) if task_start(events[i])), len(events))
    return [e["event"] for e in events[start:end]]


def fetch(d, chat, task):
    """Page backwards through saved transcripts until this task begins."""
    parts = {}
    before = None
    deadline = time.monotonic() + FETCH_SECONDS
    for _ in range(MAX_PAGES):
        if time.monotonic() >= deadline:
            raise TimeoutError("saved transcript read exceeded time limit")
        args = ["cloud", "chats", "read", chat]
        if before is not None:
            args += ["--before", str(before)]
        page = d.get(*args, timeout=30)
        if not isinstance(page, dict) or not isinstance(page.get("parts"), list):
            raise ValueError("saved transcript response has no parts")
        owner = (page.get("chat") or {}).get("chatId")
        if owner and owner != chat:
            raise ValueError("saved transcript belongs to a different chat")
        for p in page["parts"]:
            if not isinstance(p, dict) or not isinstance(p.get("text"), str) or not isinstance(p.get("seq"), int):
                raise ValueError("invalid saved transcript part")
            parts[p["seq"]] = p["text"]
        joined = "".join(parts[k].rstrip("\n") + "\n" for k in sorted(parts))
        events = []
        seen = set()
        for line in joined.split("\n"):
            if not line.strip():
                continue
            e = json.loads(line)
            if not isinstance(e, dict) or not isinstance(e.get("event"), dict):
                continue
            if e.get("sessionId") and e["sessionId"] != chat:
                raise ValueError("saved transcript event belongs to a different chat")
            seq = e.get("sequence")
            if isinstance(seq, int):
                if seq in seen:
                    continue
                seen.add(seq)
            events.append(e)
        if all(isinstance(e.get("sequence"), int) for e in events):
            events.sort(key=lambda e: e["sequence"])
        selected = select_task(events, task)
        if selected is not None:
            return selected
        if not page.get("hasMore"):
            break
        nxt = page.get("nextBefore")
        if not isinstance(nxt, int) or (before is not None and nxt >= before):
            raise ValueError("saved transcript pagination did not advance")
        before = nxt
    raise ValueError(f"task {task} not found in saved cloud transcript")


def lines_of(text):
    if not text:
        return []
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    return lines


def join_lines(lines):
    return "\n".join(lines) + ("\n" if lines else "")


def apply_diff(old, diff, create=False):
    if not isinstance(diff, str) or truncated(diff):
        raise ValueError("missing or truncated diff")
    if old is None and not create:
        raise ValueError("original file content unknown")
    src = [] if create else lines_of(old)
    ls = lines_of(diff)
    out, pos, i, hunks = [], 0, 0, 0
    while i < len(ls):
        m = HUNK_RE.match(ls[i])
        i += 1
        if not m:
            continue
        hunks += 1
        a = int(m.group(1))
        ac = int(m.group(2)) if m.group(2) is not None else 1
        bc = int(m.group(4)) if m.group(4) is not None else 1
        start = a if ac == 0 else a - 1
        if create and hunks == 1:
            start = 0
        if start < pos or start > len(src):
            raise ValueError("diff position outside file")
        out.extend(src[pos:start])
        pos = start
        removed = added = 0
        while i < len(ls) and (removed < ac or added < bc):
            line = ls[i]
            i += 1
            if line.startswith("\\"):
                continue
            tag, body = (line[:1], line[1:]) if line else (" ", "")
            if tag not in (" ", "+", "-"):
                raise ValueError("invalid diff line")
            if tag in (" ", "-"):
                if pos >= len(src) or src[pos] != body:
                    raise ValueError("diff does not match previous content")
                pos += 1
                removed += 1
            if tag in (" ", "+"):
                out.append(body)
                added += 1
        if removed != ac or added != bc:
            raise ValueError("truncated or invalid diff hunk")
    if not hunks:
        raise ValueError("no diff hunks")
    out.extend(src[pos:])
    return join_lines(out)


def target(d, path, task):
    rel = d.relative_path(path)
    prefix = f"outputs/{task}/"
    if rel and rel.startswith(prefix):
        name = rel[len(prefix):]
        if name in DELIVERABLES:
            return name
    return None


def patch_sections(d, patch, task):
    if not isinstance(patch, str):
        return []
    out = []
    for section in re.split(r"(?m)^(?=\*\*\* (?:Add|Update|Delete) File: )", patch):
        head, _, body = section.partition("\n")
        m = re.match(r"\*\*\* (Add|Update|Delete) File: (.*)", head)
        if m:
            name = target(d, m.group(2).strip(), task)
            if name:
                ls = lines_of(body)
                complete = "*** End Patch" in patch and not truncated(section)
                if ls and ls[-1] == "*** End Patch":
                    ls.pop()
                out.append((name, m.group(1), ls, complete))
    return out


def apply_tool_patch(kind, ls, old, complete):
    if not complete:
        raise ValueError("truncated patch")
    if kind == "Add":
        if any(l and not l.startswith("+") for l in ls):
            raise ValueError("invalid added file")
        return "".join(l[1:] + "\n" for l in ls)
    if kind != "Update" or old is None:
        raise ValueError("file deleted or original unknown")
    current = lines_of(old)
    pos = 0
    for chunk in re.split(r"(?m)^@@.*(?:\n|$)", "\n".join(ls) + "\n"):
        cl = lines_of(chunk)
        if cl and cl[-1] == "*** End of File":
            cl.pop()
        if not cl:
            continue
        if any(l and l[0] not in " +-" for l in cl):
            raise ValueError("unsupported patch")
        before = [l[1:] for l in cl if not l.startswith("+")]
        after = [l[1:] for l in cl if not l.startswith("-")]
        found = None
        for j in range(pos, len(current) - len(before) + 1):
            if current[j:j + len(before)] == before and (before or j == len(current)):
                found = j
                break
        if found is None:
            raise ValueError("patch context not found")
        current[found:found + len(before)] = after
        pos = found + len(after)
    return join_lines(current)


def read_lines(call, result):
    """Return first line, content lines, and whether the read reached EOF."""
    if result.get("status") != "completed" or result.get("resultOmittedBytes"):
        return None
    a = call.get("args") or {}
    r = result.get("result")
    if not isinstance(a, dict):
        return None
    if isinstance(r, dict):
        text = r.get("output")
        meta = r.get("metadata") or {}
        if not isinstance(text, str) or truncated(text):
            return None
        head, _, body = text.partition("\n")
        m = re.match(r"Read file .*, lines (\d+)-(\d+)", head)
        if not m:
            return None
        first, last = int(m.group(1)), int(m.group(2))
        out = []
        for n, line in enumerate(lines_of(body)):
            mm = re.match(r"(\d+):(?: ?)(.*)", line)
            if not mm or int(mm.group(1)) != first + n:
                break
            out.append(mm.group(2))
        if not out or first + len(out) - 1 != last:
            return None
        limit = a.get("limit")
        eof = not meta.get("truncated") and (limit is None or (isinstance(limit, int) and len(out) < limit))
        return first, out, eof
    if isinstance(r, str) and r and not truncated(r):
        if set(a) - {"path", "filePath", "file_path", "view_range"}:
            return None
        ls = lines_of(r)
        vr = a.get("view_range")
        if vr is None:
            return 1, ls, True
        if isinstance(vr, list) and len(vr) == 2 and all(isinstance(x, int) for x in vr):
            first, last = vr
            # Bounded reads can be capped by the tool; require corroboration.
            return first, ls, False
    return None


def extract(d, events, task):
    files = {n: None for n in DELIVERABLES}
    reads = {n: {} for n in DELIVERABLES}
    calls = {}
    tool_written = set()
    errors = []
    done = None
    messages = {}
    last_change = -1

    def put(name, value):
        files[name] = value
        reads[name] = {}

    def changed(name, i):
        nonlocal last_change
        if name == "report.md":
            last_change = i

    for i, e in enumerate(events):
        t = e.get("type")
        if t == "error":
            errors.append(str(e.get("message") or e.get("detail") or "unknown cloud error"))
        elif t == "done":
            done = str(e.get("status") or "")
        elif t == "status":
            if e.get("turnStatus") == "started":
                done = None
            elif e.get("turnStatus") == "failed":
                done = "failed"
        elif t == "text" and isinstance(e.get("text"), str):
            key = e.get("messageId") or e.get("itemId") or f"anon-{i}"
            text, _ = messages.get(key, ("", i))
            messages[key] = (text + e["text"], i)
        elif t in ("tool_call", "command"):
            a = e.get("args")
            if t == "tool_call":
                calls[e.get("itemId")] = e
            command = e.get("command") if t == "command" else (a.get("command") if isinstance(a, dict) else None)
            if isinstance(command, str) and re.search(r"\bpython[0-9.]*\b.*?" + re.escape(f"{task}/analyze.py"), command) and not command.lstrip().startswith("git "):
                for name in DELIVERABLES:
                    put(name, None)
                    tool_written.discard(name)
                    changed(name, i)
        elif t == "tool_result":
            call = calls.get(e.get("itemId"))
            if not call or e.get("status") != "completed":
                continue
            tool = str(call.get("tool") or "").lower()
            a = call.get("args")
            if not isinstance(a, dict):
                continue
            name = target(d, a.get("path") or a.get("filePath") or a.get("file_path"), task)
            if not name:
                continue
            if tool == "read":
                parsed = read_lines(call, e)
                if parsed:
                    first, ls, eof = parsed
                    seg = reads[name]
                    seg.update({first + n: line for n, line in enumerate(ls)})
                    end = first + len(ls) - 1 if eof else None
                    # A new file's final git summary also establishes its line count.
                    for j in range(i + 1, len(events)):
                        later = events[j]
                        if later.get("type") == "file_change" and target(d, later.get("path"), task) == name:
                            break
                        if later.get("type") == "turn_diff_summary":
                            if end is None:
                                for f in later.get("files") or []:
                                    if target(d, f.get("path"), task) == name and f.get("status") == "A":
                                        end = f.get("additions")
                            break
                    if isinstance(end, int) and end > 0 and all(n in seg for n in range(1, end + 1)):
                        files[name] = join_lines([seg[n] for n in range(1, end + 1)])
            elif tool in ("write", "create", "edit"):
                value = None
                if tool in ("write", "create"):
                    content = a.get("content", a.get("file_text"))
                    if isinstance(content, str) and not truncated(content):
                        value = content
                else:
                    old = a.get("oldString", a.get("old_string", a.get("old_str")))
                    new = a.get("newString", a.get("new_string", a.get("new_str")))
                    cur = files[name]
                    if cur is not None and isinstance(old, str) and old and isinstance(new, str):
                        if a.get("replaceAll") or a.get("replace_all"):
                            if old in cur:
                                value = cur.replace(old, new)
                        elif cur.count(old) == 1:
                            value = cur.replace(old, new, 1)
                put(name, value)
                tool_written.add(name)
                changed(name, i)
        elif t == "file_change":
            name = target(d, e.get("path"), task)
            if not name or e.get("status") != "completed":
                continue
            changed(name, i)
            diff = e.get("diff")
            if isinstance(diff, str) and re.match(r"OpenCode (?:updated|created|wrote|deleted) ", diff):
                # OpenCode sends a notification without content after a write or script run.
                if name in tool_written and e.get("kind") != "delete":
                    tool_written.discard(name)
                else:
                    put(name, None)
                continue
            try:
                if e.get("kind") not in ("create", "add", "modify", "update"):
                    raise ValueError("unsupported file change")
                value = apply_diff(files[name], diff, create=e.get("kind") in ("create", "add"))
            except ValueError:
                value = None
                call = calls.get(e.get("itemId")) or {}
                if str(call.get("tool", "")).lower() == "apply_patch":
                    for n, kind, ls, complete in patch_sections(d, call.get("args"), task):
                        if n == name:
                            try:
                                value = apply_tool_patch(kind, ls, files[name], complete)
                            except ValueError:
                                value = None
            put(name, value)

    if done == "failed":
        reason = errors[-1] if errors else "unknown cloud error"
        return {}, f"cloud turn failed: {reason}", True

    pattern = re.compile(
        r"(?m)^BEGIN_DAEX_REPORT " + re.escape(task) + r"[ \t]*\n(.*?)^END_DAEX_REPORT "
        + re.escape(task) + r"[ \t]*$", re.S)
    returned = None
    for message, index in messages.values():
        if index > last_change:
            for m in pattern.finditer(message):
                content = m.group(1)
                if content.strip() and not truncated(content):
                    returned = content
    if returned is not None:
        files["report.md"] = returned

    if done is None:
        return {}, "saved transcript does not yet record the end of this task", False
    if done != "completed":
        return {}, f"cloud turn ended with status {done!r}", True

    if not isinstance(files["report.md"], str) or not files["report.md"].strip():
        return {}, "no complete report.md found in saved cloud transcript", False
    return {k: v for k, v in files.items() if isinstance(v, str) and v.strip()}, (
        "final_response" if returned is not None else "transcript"), False


def write_new(path, text):
    if path.is_symlink():
        raise ValueError(f"refusing symlink {path}")
    if path.exists():
        if path.is_file() and path.read_bytes() == text.encode("utf-8"):
            return
        raise FileExistsError(f"existing local file differs; not overwriting {path}")
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".harvest-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.link(tmp, path)
    finally:
        os.unlink(tmp)


def record(d, name, lane, cur, chat):
    task = cur["task"]
    attempts = int((cur.get("harvest") or {}).get("attempts", 0)) + 1
    terminal = False
    try:
        if not isinstance(task, str) or not re.fullmatch(r"daex247_[A-Za-z0-9_-]+", task):
            terminal = True
            raise ValueError(f"invalid task name: {task!r}")
        root = d.BASE / "outputs"
        dest = root / task
        report = dest / "report.md"
        if root.is_symlink() or dest.is_symlink() or report.is_symlink():
            terminal = True
            raise ValueError(f"refusing symlink output path {dest}")
        events = fetch(d, chat, task)
        files, detail, terminal = extract(d, events, task)
        if not files:
            raise ValueError(detail)
        dest.mkdir(parents=True, exist_ok=True)
        try:
            write_new(report, files["report.md"])
        except FileExistsError:
            terminal = True
            raise
        for filename, content in files.items():
            if filename != "report.md":
                try:
                    write_new(dest / filename, content)
                except (OSError, ValueError) as exc:
                    d.log.warning("%s could not save %s for %s: %s", name, filename, task, exc)
        cur["status"] = "completed"
        cur["report_path"] = str(report)
        cur["harvest"] = {"attempts": attempts, "chat": chat, "checked_at": time.time(), "source": detail}
        d.log.info("%s saved report for %s to %s (%s)", name, task, report, detail)
        return True
    except Exception as exc:
        error = str(exc)[:700]
    cur["status"] = "missing_report"
    cur["harvest"] = {"attempts": attempts, "chat": chat, "checked_at": time.time(), "error": error}
    retry = not terminal and attempts < MAX_ATTEMPTS
    d.log.error("%s REPORT MISSING for %s: %s; not completed (attempt %d/%d)%s",
                name, task, error, attempts, MAX_ATTEMPTS,
                "; will retry saved transcript" if retry else "")
    if retry:
        pending = lane.setdefault("pending_reports", [])
        if not any(p.get("task") == task for p in pending):
            pending.append(cur)
        if len(pending) > 10:
            dropped = pending.pop(0)
            d.log.error("%s REPORT MISSING for %s: retry queue full; no longer retrying", name, dropped.get("task"))
    return False


def retry_pending(d, state):
    changed = False
    for name, instance, _ in d.LANES:
        if not d.running:
            break
        lane = state.get("lanes", {}).get(instance)
        if not lane:
            continue
        cooldown = d.load_key_cooldowns().get(instance)
        if cooldown and time.time() < float(cooldown["until"]):
            continue
        last = lane.get("last_task")
        if last and "harvest" not in last:
            # Upgrade path: check the latest task finished before this version.
            lane.setdefault("pending_reports", []).append(last)
        pending = lane.get("pending_reports")
        if not pending:
            continue
        batch = pending[:1]
        rest = pending[1:]
        lane["pending_reports"] = rest
        cur = batch[0]
        chat = (cur.get("harvest") or {}).get("chat") or cur.get("chat") or lane["chat"]
        record(d, name, lane, cur, chat)
        # JSON state restores separate copies of the same task after a restart.
        latest = lane.get("last_task")
        if latest is not None and latest is not cur and latest.get("task") == cur.get("task"):
            latest.update(cur)
        # record() requeues a failed attempt at the end.
        if not lane.get("pending_reports"):
            lane.pop("pending_reports", None)
        changed = True
    if changed:
        d.save(state)
