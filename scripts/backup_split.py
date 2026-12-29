#!/usr/bin/env python3
"""Stream stdin to 95MiB (or given) parts and write sha256 sidecars, without
keeping a second unsplitted copy on disk.

usage: backup_split.py PREFIX PART_BYTES
  reads stdin
  writes PREFIX.part-XX (zero-padded; width is at least 2, or more if needed)
  writes PREFIX.sha256        (hash of the logical whole file, named basename(PREFIX))
  writes PREFIX.parts.sha256  (hash of each part)
  prints: parts=N bytes=B suffix_len=W
"""
import hashlib, os, sys

def main():
    if len(sys.argv) != 3:
        print("usage: backup_split.py PREFIX PART_BYTES", file=sys.stderr)
        return 2
    prefix, part_bytes = sys.argv[1], int(sys.argv[2])
    if part_bytes <= 0:
        print("PART_BYTES must be > 0", file=sys.stderr)
        return 2
    # First pass: we don't know total size, so start with width 2 and rename
    # if we ever exceed 100/1000/... parts. Easier: write to temp names, then
    # rename once we know the count. To avoid holding data, write final names
    # with a conservative width once the first part fills, or use width 3+ by
    # default when input is a stream. We start at 2 and, if idx would overflow,
    # rename all existing parts to a wider pad (cheap; just readdir + rename).
    width = 2
    parts = []  # (path, sha256 hex, size)
    whole = hashlib.sha256()
    idx = 0
    written_in_part = 0
    part_h = hashlib.sha256()
    total = 0
    path = f"{prefix}.part-{idx:0{width}d}"
    f = open(path, "wb")

    def widen(new_width):
        nonlocal width, path, f, parts, idx
        f.close()
        new_parts = []
        for i, (old, hx, sz) in enumerate(parts):
            new = f"{prefix}.part-{i:0{new_width}d}"
            if old != new:
                os.rename(old, new)
            new_parts.append((new, hx, sz))
        parts[:] = new_parts
        path = f"{prefix}.part-{idx:0{new_width}d}"
        if os.path.exists(f"{prefix}.part-{idx:0{width}d}") and path != f"{prefix}.part-{idx:0{width}d}":
            os.rename(f"{prefix}.part-{idx:0{width}d}", path)
        f = open(path, "ab")
        width = new_width

    try:
        while True:
            want = min(1 << 20, part_bytes - written_in_part)
            if want <= 0:
                # close current full part and open next
                f.close()
                parts.append((path, part_h.hexdigest(), written_in_part))
                idx += 1
                if idx >= 10 ** width:
                    widen(width + 1)
                    # widen already opened the new path for idx
                    # but written_in_part/hash need reset; file should be empty new
                    if f.tell() != 0:
                        f.close()
                        path = f"{prefix}.part-{idx:0{width}d}"
                        f = open(path, "wb")
                else:
                    path = f"{prefix}.part-{idx:0{width}d}"
                    f = open(path, "wb")
                part_h = hashlib.sha256()
                written_in_part = 0
                want = min(1 << 20, part_bytes)
            data = sys.stdin.buffer.read(want)
            if not data:
                break
            f.write(data)
            part_h.update(data)
            whole.update(data)
            n = len(data)
            written_in_part += n
            total += n
        f.close()
        if written_in_part > 0 or idx == 0:
            parts.append((path, part_h.hexdigest(), written_in_part))
        elif os.path.exists(path) and os.path.getsize(path) == 0:
            os.remove(path)
        # empty input: keep a single empty part-00 so callers can glob
    except Exception:
        try:
            f.close()
        except Exception:
            pass
        raise

    base = os.path.basename(prefix)
    sha_path = f"{prefix}.sha256"
    parts_path = f"{prefix}.parts.sha256"
    with open(sha_path, "w") as out:
        out.write(f"{whole.hexdigest()}  {base}\n")
    with open(parts_path, "w") as out:
        for p, hx, _sz in parts:
            out.write(f"{hx}  {os.path.basename(p)}\n")
    print(f"parts={len(parts)} bytes={total} suffix_len={width}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
