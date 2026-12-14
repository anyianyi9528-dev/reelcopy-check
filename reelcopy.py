"""Verify a copy against its source without writing to either tree."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

CHUNK = 1024 * 1024


def signature(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def is_link(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def scan(root):
    """Record relative file paths without following links or junctions."""
    files = {}
    pending = [root]
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                path = Path(entry.path)
                info = entry.stat(follow_symlinks=False)
                if is_link(info):
                    raise ValueError(f"Link or reparse point at {path}")
                if stat.S_ISDIR(info.st_mode):
                    pending.append(path)
                elif stat.S_ISREG(info.st_mode):
                    files[path.relative_to(root).as_posix()] = signature(info)
                else:
                    raise ValueError(f"Unsupported file type at {path}")
    return files


def digest(path, expected):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        if signature(os.fstat(stream.fileno())) != expected:
            raise ValueError(f"File changed before reading {path}")
        for block in iter(lambda: stream.read(CHUNK), b""):
            h.update(block)
        if signature(os.fstat(stream.fileno())) != expected:
            raise ValueError(f"File changed while reading {path}")
    return h.hexdigest()


def verify(source, copy, exact=False):
    for root in (source, copy):
        if is_link(root.lstat()) or not root.is_dir():
            raise ValueError(f"Expected a directory without a link at {root}")
    source, copy = source.resolve(), copy.resolve()
    if source.samefile(copy) or source in copy.parents or copy in source.parents:
        raise ValueError("Choose separate, non-nested folders")
    left, right = scan(source), scan(copy)
    if not left:
        raise ValueError("Source contains no regular files")
    missing = sorted(left.keys() - right.keys())
    extra = sorted(right.keys() - left.keys())
    changed = []
    matched = 0
    checked_bytes = 0
    for name in sorted(left.keys() & right.keys()):
        a, b = left[name], right[name]
        if a[1] and a[:2] == b[:2]:
            raise ValueError(f"Both paths refer to the same file at {name}")
        if a[2] != b[2]:
            changed.append({"path": name, "reason": "size"})
        elif digest(source / name, a) != digest(copy / name, b):
            changed.append({"path": name, "reason": "sha256"})
        else:
            matched += 1
            checked_bytes += a[2]
    if left != scan(source) or right != scan(copy):
        raise ValueError("Folder contents changed during verification")
    return {
        "status": "different" if missing or changed or (exact and extra) else "match",
        "exact": exact, "source_files": len(left), "matched": matched,
        "matched_bytes": checked_bytes, "missing": missing,
        "changed": changed, "extra": extra,
    }


def display(value, stream):
    """Show printable names and escape characters the terminal cannot encode."""
    text = repr(value)
    encoding = getattr(stream, "encoding", None)
    if encoding:
        return text.encode(encoding, errors="backslashreplace").decode(encoding)
    return text


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("copy", type=Path)
    parser.add_argument("--exact", action="store_true", help="Fail on extra files in the copy")
    parser.add_argument("--json", action="store_true", help="Emit a single JSON object")
    args = parser.parse_args(argv)
    try:
        report = verify(args.source, args.copy, args.exact)
    except (OSError, ValueError, RuntimeError) as exc:
        report = {"status": "error", "message": str(exc)}
    if args.json:
        print(json.dumps(report, sort_keys=True))
    elif report["status"] == "error":
        print("ERROR", display(report["message"], sys.stderr), file=sys.stderr)
    else:
        for name in report["missing"]:
            print("MISSING", display(name, sys.stdout))
        for item in report["changed"]:
            print("CHANGED", item["reason"], display(item["path"], sys.stdout))
        for name in report["extra"]:
            print("EXTRA", display(name, sys.stdout))
        print(f"{report['status'].upper()}  {report['matched']}/{report['source_files']} "
              f"source files verified  {report['matched_bytes']} bytes  "
              f"{len(report['extra'])} extra")
    return {"match": 0, "different": 1, "error": 2}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
