#!/usr/bin/env python3
"""Independent hand-built good/bad packages; no child process is permitted."""
from contextlib import ExitStack, redirect_stdout
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import verify_restore as tool


def sha(data):
    return hashlib.sha256(data).hexdigest()


class SupplementTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        for name in ('Popen', 'run', 'call', 'check_call', 'check_output'):
            self.stack.enter_context(patch.object(subprocess, name, side_effect=AssertionError('no child')))
        self.stack.enter_context(patch.object(os, 'system', side_effect=AssertionError('no native')))
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.package = self.root / 'package'
        self.package.mkdir()
        self.contents = {'validation/RETENTION.json': b'{"retained":true}\n',
                         'results/with space.txt': b'PASS\x00saved\xff\n', 'empty': b''}
        self.rows = [dict(path=name, size=len(data), sha256=sha(data), mode=0o640,
                         mtime_ns=1700000000123456789) for name,data in self.contents.items()]
        self.manifest = dict(schema='spot-supplement-v1', files=self.rows,
                             file_count=len(self.rows), total_bytes=sum(len(x) for x in self.contents.values()))
        self.write_archive()
        self.write_manifest()
        shutil.copyfile(Path(tool.__file__), self.package/'verify_restore.py')

    def write_archive(self, members=None, trailing=b''):
        raw = io.BytesIO()
        with tarfile.open(fileobj=raw, mode='w', format=tarfile.PAX_FORMAT) as archive:
            for name,data,kind,link in members or [(n,d,tarfile.REGTYPE,'') for n,d in self.contents.items()]:
                info=tarfile.TarInfo(name); info.type=kind; info.linkname=link
                info.size=len(data) if kind in (tarfile.REGTYPE,tarfile.AREGTYPE) else 0
                archive.addfile(info, io.BytesIO(data) if info.size else None)
        payload=gzip.compress(raw.getvalue()+trailing,mtime=0)
        (self.package/'payload.tar.gz').write_bytes(payload)
        self.manifest['payload']=dict(name='payload.tar.gz',size=len(payload),sha256=sha(payload))

    def write_manifest(self):
        (self.package/'MANIFEST.json').write_text(json.dumps(self.manifest)+'\n')

    def write_sums(self, names=None):
        names=names or ['MANIFEST.json','payload.tar.gz','verify_restore.py']
        (self.package/'SHA256SUMS').write_text(''.join(sha((self.package/n).read_bytes())+'  '+n+'\n' for n in names))

    def refused(self, pattern, restore=False):
        with self.assertRaisesRegex((tool.Refusal, OSError, EOFError, tarfile.TarError),pattern):
            tool.verify_package(str(self.package),str(self.root/'restored') if restore else None)

    def test_verify_and_restore_full_tree_mode_nanoseconds(self):
        self.write_sums()
        result=tool.verify_package(self.package)
        self.assertEqual((result['file_count'],result['total_bytes']),
                         (len(self.contents),sum(map(len,self.contents.values()))))
        result=tool.verify_package(self.package,str(self.root/'restored'))
        self.assertTrue(result['restored_tree_full_sha256_verified'])
        for row in self.rows:
            p=self.root/'restored'/row['path'];s=p.stat()
            self.assertEqual(p.read_bytes(),self.contents[row['path']])
            self.assertEqual(stat.S_IMODE(s.st_mode),row['mode'])
            self.assertEqual(s.st_mtime_ns,row['mtime_ns'])

    def test_restore_mode_zero_uses_open_fd(self):
        self.rows[-1]['mode']=0; self.write_manifest()
        result=tool.verify_package(self.package,str(self.root/'restored'))
        self.assertTrue(result['restored_mode_mtime_verified'])
        self.assertEqual(stat.S_IMODE((self.root/'restored/empty').stat().st_mode),0)

    def test_extra_checksummed_bundle(self):
        (self.package/'code.bundle').write_bytes(b'opaque Git bytes, never executed')
        self.write_sums(['MANIFEST.json','payload.tar.gz','verify_restore.py','code.bundle'])
        self.assertEqual(tool.verify_package(self.package)['checksum_file_count'],4)

    def test_existing_restore_directory_is_not_modified(self):
        out=self.root/'restored';out.mkdir();(out/'keep').write_bytes(b'keep')
        self.refused('already exists',restore=True)
        self.assertEqual((out/'keep').read_bytes(),b'keep')

    def test_symlink_destination_and_package_file_are_refused(self):
        (self.root/'restored').symlink_to(self.root/'other')
        self.refused('already exists',restore=True)
        p=self.package/'payload.tar.gz';data=p.read_bytes();p.unlink()
        target=self.root/'payload';target.write_bytes(data);p.symlink_to(target)
        self.refused('Too many levels|symlink|link')

    def test_destination_must_be_absolute_and_outside_package(self):
        for value in ['relative',str(self.package/'restored')]:
            with self.assertRaises(tool.Refusal):tool.verify_package(self.package,value)

    def test_manifest_path_traversal_absolute_and_noncanonical(self):
        for path in ['../escape','/escape','a/../b','./a','a//b','a\\b','a\nq']:
            with self.subTest(path=path):
                self.rows[0]['path']=path;self.write_manifest();self.refused('path')
        self.assertFalse((self.root/'escape').exists())

    def test_manifest_duplicate_and_ancestor_conflict(self):
        self.rows[1]['path']=self.rows[0]['path'];self.write_manifest();self.refused('duplicate manifest')
        self.rows[1]['path']='validation';self.write_manifest();self.refused('ancestor')

    def test_manifest_bad_count_size_mode_and_boolean(self):
        original=json.loads(json.dumps(self.manifest))
        changes=[('file_count',9),('total_bytes',1),('file_count',True)]
        for key,value in changes:
            self.manifest=json.loads(json.dumps(original));self.manifest[key]=value
            self.write_manifest();self.refused('count|bytes|integer')
        self.manifest=original;self.manifest['files'][0]['mode']=stat.S_IFREG|0o600
        self.write_manifest();self.refused('permission bits')

    def test_duplicate_json_key_refused(self):
        p=self.package/'MANIFEST.json';p.write_text(p.read_text().replace('"schema":','"schema":"wrong","schema":',1))
        self.refused('duplicate JSON key')

    def test_payload_digest_and_size_checked_before_restore(self):
        p=self.package/'payload.tar.gz';p.write_bytes(p.read_bytes()+b'x')
        self.refused('payload SHA/size',restore=True)
        self.assertFalse((self.root/'restored').exists())

    def test_member_sha_is_checked_independently(self):
        self.rows[0]['sha256']='0'*64;self.write_manifest()
        self.refused('member SHA')

    def test_member_size_is_checked_independently(self):
        self.rows[0]['size']+=1;self.manifest['total_bytes']+=1;self.write_manifest()
        self.refused('member size')

    def test_missing_duplicate_and_unknown_members(self):
        normal=[(n,d,tarfile.REGTYPE,'') for n,d in self.contents.items()]
        for members,pattern in [(normal[:-1],'missing'),(normal+[normal[0]],'duplicate'),
                                 (normal+[('unknown',b'xx',tarfile.REGTYPE,'')],'unknown')]:
            self.write_archive(members);self.write_manifest();self.refused(pattern)

    def test_tar_symlink_hardlink_and_directory_refused(self):
        name=next(iter(self.contents))
        for kind in [tarfile.SYMTYPE,tarfile.LNKTYPE,tarfile.DIRTYPE]:
            with self.subTest(kind=kind):
                self.write_archive([(name,b'',kind,'../../escape')]);self.write_manifest()
                self.refused('non-regular',restore=True)
                # A failed restore is deliberately retained; use a fresh name.
                if (self.root/'restored').exists(): (self.root/'restored').rmdir()
        self.assertFalse((self.root/'escape').exists())

    def test_tar_path_traversal_and_trailing_data_refused(self):
        self.write_archive([('../escape',b'x',tarfile.REGTYPE,'')]);self.write_manifest();self.refused('path')
        self.write_archive(trailing=b'hidden second archive');self.write_manifest();self.refused('trailing')

    def test_truncated_gzip_is_refused_even_with_updated_payload_pin(self):
        p=self.package/'payload.tar.gz';payload=p.read_bytes()[:-5];p.write_bytes(payload)
        self.manifest['payload'].update(size=len(payload),sha256=sha(payload));self.write_manifest()
        self.refused('end-of-stream|Compressed file')

    def test_sums_missing_required_duplicate_changed_and_traversal(self):
        self.write_sums(['MANIFEST.json']);self.refused('omits')
        self.write_sums();p=self.package/'SHA256SUMS';p.write_text(p.read_text()+p.read_text().splitlines()[0]+'\n');self.refused('duplicate SHA')
        self.write_sums();(self.package/'verify_restore.py').write_bytes(b'changed');self.refused('SHA256SUMS mismatch')
        p.write_text('0'*64+'  ../escape\n');self.refused('path')

    def test_restored_content_and_inventory_checker_detect_changes(self):
        out=self.root/'restored';tool.verify_package(self.package,str(out))
        (out/'empty').write_bytes(b'bad')
        with self.assertRaisesRegex(tool.Refusal,'content differs'):tool.final_restore_check(out,{r['path']:r for r in self.rows})
        (out/'extra').write_bytes(b'x')
        with self.assertRaisesRegex(tool.Refusal,'inventory'):tool.final_restore_check(out,{r['path']:r for r in self.rows})

    def test_cli_reports_json_success_and_failure(self):
        with redirect_stdout(io.StringIO()) as capture:self.assertEqual(tool.main([str(self.package)]),0)
        self.assertEqual(json.loads(capture.getvalue())['status'],'PASS')
        self.manifest['schema']='wrong';self.write_manifest()
        with redirect_stdout(io.StringIO()) as capture:self.assertEqual(tool.main([str(self.package)]),1)
        self.assertEqual(json.loads(capture.getvalue())['status'],'FAIL')


if __name__=='__main__': unittest.main()
