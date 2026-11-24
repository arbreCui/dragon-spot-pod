#!/usr/bin/env python3
"""Content-addressed recent-results backup; never executes restored code.

Each CLI command is limited to 300 s, 512 MiB, and one Python thread.
The explicit selection/scope, not a date or mtime heuristic, defines the backup.
Historical source identities are evidence; extraction restores bytes, not inodes.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import resource
import signal
import stat
import sys
import tarfile
import threading
import time
import zlib

BLOCK = 1024 * 1024
SECONDS = 300
RSS_BYTES = 512 * 2**20
HEX = re.compile(r"[0-9a-f]{64}\Z")
SCHEMA = "A1B2A3_CONTENT_SNAPSHOT_V1"


class Refusal(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise Refusal(message)


def identity(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns]


class Budget:
    def __enter__(self):
        self.started = time.monotonic()
        self.previous = signal.getsignal(signal.SIGALRM)
        signal.signal(signal.SIGALRM, self.expired)
        signal.setitimer(signal.ITIMER_REAL, SECONDS)
        self.check()
        return self

    @staticmethod
    def expired(*_):
        raise Refusal("300-second operation deadline exceeded")

    def check(self):
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        self.peak = int(peak if sys.platform == "darwin" else peak * 1024)
        need(time.monotonic() - self.started < SECONDS, "operation deadline")
        need(self.peak < RSS_BYTES, "512-MiB process RSS limit")
        need(threading.active_count() == 1, "single-thread operation required")

    def facts(self):
        self.check()
        return dict(elapsed_seconds=time.monotonic() - self.started,
                    peak_bytes=self.peak, wall_limit_seconds=SECONDS,
                    rss_limit_bytes=RSS_BYTES, threads=1, native_started=False)

    def __exit__(self, *_):
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, self.previous)


def relative(value):
    need(type(value) is str and value and "\\" not in value, "invalid relative path")
    need(not any(ord(c) < 32 or ord(c) == 127 for c in value), "control in path")
    p = PurePosixPath(value)
    need(not p.is_absolute() and all(x not in ("", ".", "..") for x in value.split("/")),
         "unsafe path: " + value)
    need(str(p) == value, "noncanonical path")
    return value


def parents(path):
    need(path.is_absolute(), "absolute filesystem path required")
    need(str(path) == os.path.normpath(str(path)) and ".." not in path.parts,
         "noncanonical filesystem path")
    for p in reversed(path.parents):
        need(stat.S_ISDIR(p.lstat().st_mode), "symlink/non-directory parent: " + str(p))


@contextmanager
def regular(path, expected=None):
    path = Path(path).absolute()
    parents(path)
    need(stat.S_ISREG(path.lstat().st_mode), "ordinary file required: " + str(path))
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        before = identity(os.fstat(f.fileno()))
        need(stat.S_ISREG(before[2]), "ordinary file required")
        need(identity(path.lstat()) == before, "path/open identity mismatch")
        if expected is not None:
            need(before == expected, "source identity changed: " + str(path))
        yield f, before
        need(identity(os.fstat(f.fileno())) == before and identity(path.lstat()) == before,
             "file changed while reading: " + str(path))


def digest(path, check, expected=None):
    h, size = hashlib.sha256(), 0
    with regular(path, expected) as (f, current):
        while block := f.read(BLOCK):
            check(); h.update(block); size += len(block)
    need(size == current[4], "file size changed")
    return dict(identity=current, size_bytes=size, sha256=h.hexdigest())


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":"), sort_keys=True).encode("utf-8") + b"\n"


def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def load_json(path, check):
    with regular(path) as (f, before):
        need(before[4] <= 64 * 2**20, "metadata exceeds 64 MiB")
        data = f.read(before[4] + 1)
        need(len(data) == before[4], "metadata length changed")
    check()
    return json.loads(data, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(Refusal("nonfinite JSON")))


def exclusive_bytes(path, data):
    path = Path(path).absolute(); parents(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())


def excluded(name, exclusions):
    return any(name == x or name.startswith(x + "/") for x in exclusions)


def walk_failure(error):
    raise Refusal("directory traversal failed: " + str(error)) from error


def selected_inventory(root, selection_paths, exclusions, check):
    parents(root / "placeholder")
    names, directory_names = set(), set()
    for item in selection_paths:
        check()
        item = relative(item)
        if excluded(item, exclusions):
            continue
        p = root / item
        try: mode = p.lstat().st_mode
        except OSError as error: walk_failure(error)
        need(not stat.S_ISLNK(mode), "selected link rejected")
        if stat.S_ISREG(mode):
            names.add(item)
        else:
            need(stat.S_ISDIR(mode), "selected special file")
            for dp, directories, files in os.walk(p, followlinks=False, onerror=walk_failure):
                check()
                directory_names.add(str(Path(dp).relative_to(root)))
                directories[:] = sorted(d for d in directories
                                        if not excluded(str((Path(dp) / d).relative_to(root)), exclusions))
                for d in directories:
                    need(stat.S_ISDIR((Path(dp) / d).lstat().st_mode), "directory link rejected")
                for name in files:
                    rel = str((Path(dp) / name).relative_to(root))
                    if not excluded(rel, exclusions): names.add(rel)
    return names, directory_names


def prepare_scope(selection, check):
    need(selection.get("schema") == SCHEMA + "_SELECTION", "selection schema")
    root = Path(selection["source_root"])
    exclusions = sorted(set(relative(x) for x in selection["exclude_prefixes"]))
    selection_paths = sorted(set(relative(x) for x in selection["paths"]))
    need(exclusions and selection_paths, "explicit selection and backup/restore exclusions required")
    names, directories = selected_inventory(root, selection_paths, exclusions, check)
    rows = []
    for name in sorted(names):
        pin = digest(root / name, check)
        rows.append(dict(path=name, mode=stat.S_IMODE(pin["identity"][2]),
                         mtime_ns=pin["identity"][5], **pin))
    need(rows, "empty selection")
    scope = dict(schema=SCHEMA + "_SCOPE", source_root=str(root), files=rows,
                selection_paths=selection_paths, selected_directories=sorted(directories),
                exclude_prefixes=exclusions, selection_metadata=selection.get("metadata", {}),
                file_count=len(rows), logical_bytes=sum(x["size_bytes"] for x in rows))
    verify_selected_inventory(scope, check)
    return scope


def verify_selected_inventory(scope, check):
    actual = selected_inventory(Path(scope["source_root"]), scope["selection_paths"],
                                scope["exclude_prefixes"], check)
    expected = ({row["path"] for row in scope["files"]}, set(scope["selected_directories"]))
    need(actual == expected, "selected file/directory set changed")


def validate_rows(scope):
    need(type(scope) is dict and type(scope.get("files")) is list, "file manifest required")
    for key in ("selection_paths", "selected_directories", "exclude_prefixes"):
        values = scope.get(key)
        need(type(values) is list and values == sorted(set(values)), "invalid selection metadata: " + key)
        for value in values: relative(value)
    need(scope["selection_paths"] and scope["exclude_prefixes"], "empty selection metadata")
    paths, objects = {}, {}
    for row in scope["files"]:
        name = relative(row["path"])
        need(name not in paths, "duplicate path")
        need(type(row["size_bytes"]) is int and row["size_bytes"] >= 0, "invalid size")
        need(type(row["sha256"]) is str and HEX.fullmatch(row["sha256"]), "invalid SHA")
        need(type(row["mode"]) is int and 0 <= row["mode"] <= 0o777, "unsafe mode")
        need(type(row["mtime_ns"]) is int and row["mtime_ns"] >= 0, "invalid mtime")
        ident = row["identity"]
        need(type(ident) is list and len(ident) == 7 and all(type(x) is int for x in ident), "invalid identity")
        need(stat.S_ISREG(ident[2]) and ident[4] == row["size_bytes"], "identity metadata mismatch")
        need(stat.S_IMODE(ident[2]) == row["mode"] and ident[5] == row["mtime_ns"], "mode/time mismatch")
        paths[name] = row
        prior = objects.setdefault(row["sha256"], [])
        need(not prior or prior[0]["size_bytes"] == row["size_bytes"], "same SHA/different size")
        prior.append(row)
    for name in paths:
        need(not any(str(p) in paths for p in PurePosixPath(name).parents if str(p) != "."),
             "file/directory path collision")
    for name in scope["selected_directories"]:
        need(name not in paths and not any(str(p) in paths for p in PurePosixPath(name).parents),
             "selected directory/file collision")
    need(scope["file_count"] == len(paths) and type(scope["file_count"]) is int, "file count")
    need(scope["logical_bytes"] == sum(x["size_bytes"] for x in paths.values()), "logical bytes")
    return paths, objects


class HashingReader:
    def __init__(self, f, check):
        self.f, self.check, self.hash, self.count = f, check, hashlib.sha256(), 0

    def read(self, n):
        self.check(); data = self.f.read(n)
        self.hash.update(data); self.count += len(data)
        return data


def create(scope, package, check):
    need(scope.get("schema") == SCHEMA + "_SCOPE", "scope schema")
    _, objects = validate_rows(scope)
    root, package = Path(scope["source_root"]), Path(package).absolute()
    parents(package)
    need(not os.path.lexists(package), "package destination already exists")
    if package.is_relative_to(root):
        need(excluded(str(package.relative_to(root)), scope["exclude_prefixes"]), "package not excluded from snapshot")
    verify_selected_inventory(scope, check)
    package.mkdir(mode=0o700)
    payload = package / "objects.tar.gz"
    with payload.open("xb") as output:
        with gzip.GzipFile(filename="", fileobj=output, mode="wb", compresslevel=1, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w|", format=tarfile.USTAR_FORMAT) as archive:
                for sha, rows in sorted(objects.items()):
                    row = rows[0]; info = tarfile.TarInfo("objects/" + sha)
                    info.size = row["size_bytes"]; info.mode = 0o600
                    with regular(root / row["path"], row["identity"]) as (source, _):
                        reader = HashingReader(source, check); archive.addfile(info, reader)
                        need(reader.count == row["size_bytes"] and reader.hash.hexdigest() == sha, "source content changed")
        output.flush(); os.fsync(output.fileno())
    # All aliases are independently re-read; a cached identical SHA is not a source identity proof.
    for row in scope["files"]:
        actual = digest(root / row["path"], check, row["identity"])
        need(actual["size_bytes"] == row["size_bytes"] and actual["sha256"] == row["sha256"], "source alias changed")
    payload_pin = digest(payload, check)
    manifest = dict(scope, schema=SCHEMA, unique_objects=len(objects),
                    unique_bytes=sum(rows[0]["size_bytes"] for rows in objects.values()),
                    payload=dict(name=payload.name, **payload_pin),
                    restore_boundary="Recent-result and full code snapshot; not the 49-GB scientific baseline. Restored identities are new; no execution or admission is authorized.")
    exclusive_bytes(package / "MANIFEST.json", json_bytes(manifest))
    with regular(Path(__file__).absolute()) as (f, _): tool = f.read()
    exclusive_bytes(package / "verify_restore.py", tool)
    sums = []
    for name in ("MANIFEST.json", "objects.tar.gz", "verify_restore.py"):
        sums.append(digest(package / name, check)["sha256"] + "  " + name)
    exclusive_bytes(package / "SHA256SUMS", ("\n".join(sums) + "\n").encode())
    verify_selected_inventory(scope, check)
    return dict(status="PASS_SNAPSHOT_CREATED", package=str(package), file_count=len(scope["files"]),
                logical_bytes=scope["logical_bytes"], unique_objects=len(objects),
                payload_pin=dict(path=str(payload), **payload_pin))


class SingleGzip(io.RawIOBase):
    """Bounded streaming decoder: one member, exact EOF, no unused trailing bytes."""
    def __init__(self, source, limit, check):
        self.source, self.limit, self.check = source, limit, check
        self.decoder, self.pending, self.total, self.done = zlib.decompressobj(31), b"", 0, False

    def readable(self): return True

    def readinto(self, target):
        if self.done: return 0
        while True:
            self.check()
            data = self.pending or self.source.read(BLOCK)
            need(data, "truncated gzip")
            result = self.decoder.decompress(data, len(target))
            self.pending = self.decoder.unconsumed_tail
            self.total += len(result); need(self.total <= self.limit, "gzip expansion bound")
            if self.decoder.eof:
                need(not self.decoder.unused_data and not self.pending and not self.source.read(1),
                     "multiple gzip members or trailing bytes")
                self.done = True
            target[:len(result)] = result
            if result or self.done: return len(result)


def verify_sums(package, check):
    with regular(package / "SHA256SUMS") as (f, pin):
        need(pin[4] < 4096, "checksum metadata too large")
        lines = f.read().decode("ascii").splitlines()
    names = set()
    for line in lines:
        match = re.fullmatch(r"([0-9a-f]{64})  (MANIFEST.json|objects.tar.gz|verify_restore.py)", line)
        need(match is not None and match[2] not in names, "invalid checksum list")
        names.add(match[2]); need(digest(package / match[2], check)["sha256"] == match[1], "package checksum mismatch")
    need(names == {"MANIFEST.json", "objects.tar.gz", "verify_restore.py"}, "checksum set incomplete")


def new_file(destination, name):
    target = destination / relative(name)
    for p in reversed(target.parents):
        if p == destination or destination in p.parents:
            try: p.mkdir(mode=0o700)
            except FileExistsError: need(stat.S_ISDIR(p.lstat().st_mode), "unsafe extraction parent")
    parents(target)
    return os.fdopen(os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb")


def restored_inventory(destination):
    result, directories = set(), set()
    for dp, ds, fs in os.walk(destination, followlinks=False, onerror=walk_failure):
        for d in ds: need(stat.S_ISDIR((Path(dp) / d).lstat().st_mode), "restored directory link")
        directories.update(str((Path(dp) / d).relative_to(destination)) for d in ds)
        for f in fs:
            p = Path(dp) / f
            need(stat.S_ISREG(p.lstat().st_mode) and p.lstat().st_nlink == 1, "restored nonordinary file")
            result.add(str(p.relative_to(destination)))
    return result, directories


def verify(package, check, destination=None):
    package = Path(package).absolute(); parents(package / "placeholder")
    need({p.name for p in package.iterdir()} ==
         {"MANIFEST.json", "objects.tar.gz", "verify_restore.py", "SHA256SUMS"},
         "unexpected package member")
    verify_sums(package, check)
    manifest = load_json(package / "MANIFEST.json", check)
    need(manifest.get("schema") == SCHEMA, "package schema")
    paths, objects = validate_rows(manifest)
    expected_dirs = set(manifest["selected_directories"])
    for name in set(paths) | expected_dirs.copy():
        expected_dirs.update(str(p) for p in PurePosixPath(name).parents if str(p) != ".")
    payload = manifest["payload"]
    need(payload["name"] == "objects.tar.gz", "payload path")
    need(manifest["unique_objects"] == len(objects) and manifest["unique_bytes"] ==
         sum(x[0]["size_bytes"] for x in objects.values()), "object totals")
    if destination is not None:
        destination = Path(destination).absolute(); parents(destination)
        need(not os.path.lexists(destination), "restore destination must not exist")
        need(not destination.is_relative_to(package) and not package.is_relative_to(destination), "overlapping restore/package")
        destination.mkdir(mode=0o700)
        for name in sorted(expected_dirs, key=lambda x: (x.count("/"), x)):
            target = destination / name; parents(target)
            target.mkdir(mode=0o700)
    seen = set()
    maximum = sum(512 + ((rows[0]["size_bytes"] + 511) // 512) * 512 for rows in objects.values()) + 10240
    with regular(package / payload["name"]) as (f, current):
        need(current[4] == payload["size_bytes"], "payload size")
        h = hashlib.sha256()
        while block := f.read(BLOCK): check(); h.update(block)
        need(h.hexdigest() == payload["sha256"], "payload SHA")
        f.seek(0)
        decoded = io.BufferedReader(SingleGzip(f, maximum, check), BLOCK)
        with tarfile.open(fileobj=decoded, mode="r|") as archive:
            for member in archive:
                check(); name = relative(member.name)
                sha = name.removeprefix("objects/")
                need(name == "objects/" + sha and sha in objects and sha not in seen, "unexpected/duplicate object")
                need(member.type == tarfile.REGTYPE and not member.sparse and not member.pax_headers, "nonregular tar object")
                rows = objects[sha]; need(member.size == rows[0]["size_bytes"], "object size")
                h, count = hashlib.sha256(), 0
                out = new_file(destination, rows[0]["path"]) if destination else None
                try:
                    with archive.extractfile(member) as source:
                        while block := source.read(BLOCK):
                            check(); h.update(block); count += len(block)
                            if out: out.write(block)
                    need(count == member.size and h.hexdigest() == sha, "object SHA mismatch")
                    if out: out.flush(); os.fsync(out.fileno())
                finally:
                    if out: out.close()
                if destination:
                    for row in rows[1:]:
                        with regular(destination / rows[0]["path"]) as (source, _), new_file(destination, row["path"]) as target:
                            while block := source.read(BLOCK): check(); target.write(block)
                            target.flush(); os.fsync(target.fileno())
                seen.add(sha)
            # Include tarfile's buffer, so hidden nonzero trailing records cannot be skipped.
            while block := archive.fileobj.read(BLOCK):
                check(); need(not any(block), "nonzero tar tail")
        need(decoded.raw.done, "gzip EOF not consumed")
    need(seen == set(objects), "missing objects")
    if destination:
        need(restored_inventory(destination) == (set(paths), expected_dirs), "restored path set differs")
        for name, row in paths.items():
            actual = digest(destination / name, check)
            need(actual["size_bytes"] == row["size_bytes"] and actual["sha256"] == row["sha256"], "restored bytes differ")
            os.chmod(destination / name, row["mode"], follow_symlinks=False)
            os.utime(destination / name, ns=(row["mtime_ns"], row["mtime_ns"]), follow_symlinks=False)
            after = (destination / name).lstat()
            need(stat.S_IMODE(after.st_mode) == row["mode"] and after.st_mtime_ns == row["mtime_ns"],
                 "restored mode/time differs")
        need(restored_inventory(destination) == (set(paths), expected_dirs), "final restored set differs")
    need(load_json(package / "MANIFEST.json", check) == manifest, "manifest changed")
    verify_sums(package, check)
    return dict(status="PASS_FULL_RESTORE" if destination else "PASS_ALL_ARCHIVE_MEMBERS",
                file_count=len(paths), unique_objects=len(objects), logical_bytes=manifest["logical_bytes"],
                every_member_sha_verified=True, extracted_every_path=destination is not None,
                every_extracted_file_sha_verified=destination is not None,
                restored_identity_is_original=False, destination=str(destination) if destination else None)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    plan = sub.add_parser("scope"); plan.add_argument("selection"); plan.add_argument("output")
    c = sub.add_parser("create"); c.add_argument("scope"); c.add_argument("package")
    v = sub.add_parser("verify"); v.add_argument("package")
    r = sub.add_parser("restore"); r.add_argument("package"); r.add_argument("destination")
    args = p.parse_args()
    def ban(event, _):
        need(not event.startswith(("subprocess.", "os.exec", "os.spawn", "os.posix_spawn", "os.fork"))
             and event not in ("os.system",), "process execution prohibited")
    sys.addaudithook(ban)
    with Budget() as budget:
        if args.command == "scope":
            result = prepare_scope(load_json(args.selection, budget.check), budget.check)
            exclusive_bytes(Path(args.output), json_bytes(result))
            result = dict(status="PASS_SCOPE_FROZEN", file_count=result["file_count"],
                          logical_bytes=result["logical_bytes"], scope_pin=digest(args.output, budget.check))
        elif args.command == "create": result = create(load_json(args.scope, budget.check), args.package, budget.check)
        else: result = verify(args.package, budget.check, getattr(args, "destination", None))
        result["budget"] = budget.facts()
        print(json_bytes(result).decode(), end="")


if __name__ == "__main__":
    try: main()
    except Exception as error:
        print(json_bytes(dict(status="REFUSED", error=type(error).__name__, detail=str(error), native_started=False)).decode(), end="")
        raise SystemExit(1)
