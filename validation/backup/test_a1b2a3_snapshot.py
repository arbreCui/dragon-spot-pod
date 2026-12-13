#!/usr/bin/env python3
"""Small real-file positive/negative tests; no project runtime is imported."""
import copy
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

if __name__ == "__main__":
    def ban(event, _):
        if event.startswith(("subprocess.", "os.exec", "os.spawn", "os.posix_spawn", "os.fork")) or event == "os.system":
            raise RuntimeError("process execution prohibited in tests")
    sys.addaudithook(ban)

PATH = Path(__file__).with_name("a1b2a3_snapshot.py")
spec = importlib.util.spec_from_file_location("snapshot", PATH)
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="spot-backup-test-", dir="/private/tmp")
        self.base = Path(self.tmp.name)
        self.root = self.base / "source"; self.root.mkdir()
        (self.root / "dir").mkdir()
        (self.root / "dir/a").write_bytes(b"identical bytes\x00\xff\n")
        (self.root / "dir/b").write_bytes((self.root / "dir/a").read_bytes())
        (self.root / "empty").write_bytes(b"")
        (self.root / "unicode-\u6c49\u5b57").write_text('"quoted \\ text"\n', encoding="utf-8")
        (self.root / "backup").mkdir()
        (self.root / "backup/excluded").write_bytes(b"not selected")
        self.selection = dict(schema=s.SCHEMA + "_SELECTION", source_root=str(self.root),
                              paths=["dir", "empty", "unicode-\u6c49\u5b57", "backup"],
                              exclude_prefixes=["backup"], metadata={"historical_identity": "not restored"})
        self.scope = s.prepare_scope(self.selection, lambda: None)
        self.package = self.root / "backup/package"
        self.restore = self.base / "restored"

    def tearDown(self): self.tmp.cleanup()

    def create(self): return s.create(self.scope, self.package, lambda: None)

    def rewrite_manifest(self, mutate):
        p = self.package / "MANIFEST.json"
        obj = json.loads(p.read_text()); mutate(obj); p.write_bytes(s.json_bytes(obj))
        self.sums()

    def sums(self):
        names = ["MANIFEST.json", "objects.tar.gz", "verify_restore.py"]
        (self.package / "SHA256SUMS").write_text("".join(hashlib.sha256((self.package / n).read_bytes()).hexdigest() + "  " + n + "\n" for n in names))

    def new_payload(self, content):
        (self.package / "objects.tar.gz").write_bytes(content)
        self.rewrite_manifest(lambda m: m["payload"].update(size_bytes=len(content), sha256=hashlib.sha256(content).hexdigest()))

    def test_full_roundtrip_dedup_and_metadata(self):
        result = self.create()
        self.assertEqual(result["file_count"], 4)
        self.assertEqual(result["unique_objects"], 3)
        self.assertEqual(s.verify(self.package, lambda: None)["status"], "PASS_ALL_ARCHIVE_MEMBERS")
        result = s.verify(self.package, lambda: None, self.restore)
        self.assertEqual(result["status"], "PASS_FULL_RESTORE")
        self.assertTrue(result["every_extracted_file_sha_verified"])
        for row in self.scope["files"]:
            p = self.restore / row["path"]
            self.assertEqual(p.read_bytes(), (self.root / row["path"]).read_bytes())
            self.assertEqual(p.stat().st_mtime_ns, row["mtime_ns"])
        self.assertNotEqual((self.restore / "dir/a").stat().st_ino, (self.restore / "dir/b").stat().st_ino)
        self.assertFalse((self.restore / "backup").exists())

    def test_source_changed_refused(self):
        (self.root / "dir/a").write_bytes(b"new content")
        with self.assertRaises(s.Refusal): self.create()

    def test_unreadable_subdirectory_is_not_silently_omitted(self):
        blocked = self.root / "dir/blocked"; blocked.mkdir()
        (blocked / "important").write_bytes(b"must not disappear")
        blocked.chmod(0)
        try:
            with self.assertRaisesRegex(s.Refusal, "directory traversal failed"):
                s.prepare_scope(self.selection, lambda: None)
        finally: blocked.chmod(0o700)

    def test_walk_error_callback_is_required(self):
        def failing_walk(path, **kwargs):
            kwargs["onerror"](PermissionError("simulated traversal error"))
            yield
        with mock.patch.object(s.os, "walk", failing_walk):
            with self.assertRaisesRegex(s.Refusal, "directory traversal failed"):
                s.prepare_scope(self.selection, lambda: None)

    def test_create_rejects_added_or_removed_selected_path_before_writing(self):
        extra = self.root / "dir/new"; extra.write_bytes(b"added")
        with self.assertRaisesRegex(s.Refusal, "set changed"): self.create()
        self.assertFalse(self.package.exists())
        extra.unlink(); (self.root / "dir/b").unlink()
        with self.assertRaisesRegex(s.Refusal, "set changed"): self.create()
        self.assertFalse(self.package.exists())

    def test_create_rejects_changes_at_final_inventory(self):
        for change in ("add", "remove", "empty_directory"):
            if self.package.exists(): shutil.rmtree(self.package)
            (self.root / "dir/b").write_bytes((self.root / "dir/a").read_bytes())
            extra = self.root / "dir/new"
            if extra.exists():
                extra.rmdir() if extra.is_dir() else extra.unlink()
            self.scope = s.prepare_scope(self.selection, lambda: None)
            changed = False
            def checkpoint():
                nonlocal changed
                if (self.package / "SHA256SUMS").exists() and not changed:
                    changed = True
                    if change == "add": extra.write_bytes(b"late addition")
                    elif change == "remove": (self.root / "dir/b").unlink()
                    else: extra.mkdir()
            with self.subTest(change=change), self.assertRaisesRegex(s.Refusal, "set changed"):
                s.create(self.scope, self.package, checkpoint)
            self.assertTrue(changed)

    def test_scope_keeps_selection_and_empty_directories(self):
        (self.root / "dir/empty-directory").mkdir()
        self.scope = s.prepare_scope(self.selection, lambda: None)
        self.assertEqual(self.scope["selection_paths"], sorted(self.selection["paths"]))
        self.assertEqual(self.scope["exclude_prefixes"], ["backup"])
        self.create(); s.verify(self.package, lambda: None, self.restore)
        self.assertTrue((self.restore / "dir/empty-directory").is_dir())

    def test_wrong_scope_sha_refused(self):
        self.scope["files"][0]["sha256"] = "0" * 64
        with self.assertRaises(s.Refusal): self.create()

    def test_existing_package_and_restore_refused(self):
        self.create()
        with self.assertRaises(s.Refusal): self.create()
        self.restore.mkdir()
        with self.assertRaises(s.Refusal): s.verify(self.package, lambda: None, self.restore)

    def test_links_in_source_or_destination_parent_refused(self):
        (self.root / "dir/link").symlink_to(self.root / "empty")
        with self.assertRaises(s.Refusal): s.prepare_scope(self.selection, lambda: None)
        (self.root / "dir/link").unlink(); self.create()
        (self.base / "linked").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(s.Refusal): s.verify(self.package, lambda: None, self.base / "linked/new")

    def test_archive_corruption_refused(self):
        self.create()
        p = self.package / "objects.tar.gz"; p.write_bytes(p.read_bytes() + b"garbage")
        with self.assertRaises(s.Refusal): s.verify(self.package, lambda: None)

    def test_path_traversal_and_duplicate_manifest_refused(self):
        for value in ("../escape", "/absolute", "a//b", "a/./b", "a\\b"):
            with self.subTest(value=value), self.assertRaises(s.Refusal): s.relative(value)
        self.create()
        self.rewrite_manifest(lambda m: m["files"].append(copy.deepcopy(m["files"][0])))
        with self.assertRaises(s.Refusal): s.verify(self.package, lambda: None)

    def test_second_gzip_member_and_truncation_refused(self):
        self.create(); original = (self.package / "objects.tar.gz").read_bytes()
        for changed in (original + gzip.compress(b"", mtime=0), original[:-3]):
            self.new_payload(changed)
            with self.assertRaises((s.Refusal, EOFError, tarfile.ReadError)): s.verify(self.package, lambda: None)

    def test_duplicate_extra_and_link_tar_members_refused(self):
        self.create(); original = (self.package / "objects.tar.gz").read_bytes()
        with tarfile.open(fileobj=io.BytesIO(original), mode="r:gz") as a:
            members = [(m.name, a.extractfile(m).read()) for m in a]
        for kind in ("duplicate", "unknown", "link", "badbytes"):
            raw = io.BytesIO()
            with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as archive:
                for name, data in members:
                    info = tarfile.TarInfo(name); info.size = len(data)
                    archive.addfile(info, io.BytesIO(data if kind != "badbytes" or not data else b"X" * len(data)))
                name = members[0][0] if kind == "duplicate" else "objects/" + "f" * 64
                info = tarfile.TarInfo(name)
                if kind == "link": info.type = tarfile.SYMTYPE; info.linkname = "/etc/passwd"
                if kind != "badbytes": archive.addfile(info)
            self.new_payload(gzip.compress(raw.getvalue(), mtime=0))
            with self.subTest(kind=kind), self.assertRaises(s.Refusal): s.verify(self.package, lambda: None)

    def test_tar_nonzero_trailing_data_refused(self):
        self.create(); raw = gzip.decompress((self.package / "objects.tar.gz").read_bytes())
        self.new_payload(gzip.compress(raw + b"hidden data", mtime=0))
        with self.assertRaises(s.Refusal): s.verify(self.package, lambda: None)

    def test_duplicate_json_key_refused(self):
        p = self.base / "bad.json"; p.write_text('{"x":1,"x":2}')
        with self.assertRaises(s.Refusal): s.load_json(p, lambda: None)

    def test_checkpoint_refusal_not_swallowed(self):
        def refuse(): raise s.Refusal("budget fixture")
        with self.assertRaisesRegex(s.Refusal, "budget fixture"): s.prepare_scope(self.selection, refuse)

    def test_scope_cannot_include_own_package(self):
        self.scope["exclude_prefixes"] = ["unrelated"]
        with self.assertRaises(s.Refusal): self.create()

    def test_empty_and_binary_preserved_without_execution(self):
        self.create(); s.verify(self.package, lambda: None, self.restore)
        self.assertEqual((self.restore / "empty").read_bytes(), b"")
        self.assertIn(b"\xff", (self.restore / "dir/a").read_bytes())


if __name__ == "__main__":
    with s.Budget() as budget:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(SnapshotTests)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        print(json.dumps(dict(test_count=result.testsRun, successful=result.wasSuccessful(), **budget.facts())))
        raise SystemExit(0 if result.wasSuccessful() and not result.skipped and not result.expectedFailures else 1)
