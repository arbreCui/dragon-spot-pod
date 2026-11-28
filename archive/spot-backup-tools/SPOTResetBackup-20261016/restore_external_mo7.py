#!/usr/bin/env python3
"""Restore the seven additional original Mo GENDF files into a NEW directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import tarfile

BLOCK=4*1024*1024

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(BLOCK),b''):h.update(block)
    return h.hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',required=True,help='EXTERNAL_MO7_VERIFICATION.json')
    parser.add_argument('--destination',required=True,help='New, nonexistent directory')
    args=parser.parse_args();manifest=Path(args.manifest).absolute();base=manifest.parent
    destination=Path(args.destination).expanduser().absolute()
    if os.path.lexists(destination) or not destination.parent.is_dir():raise ValueError('New destination required')
    data=json.loads(manifest.read_text());assert data['passed'] and len(data['files'])==7
    record=data['archive'];archive=base/record['path']
    assert archive.resolve().is_relative_to(base.resolve()) and not archive.is_symlink()
    assert archive.stat().st_size==record['size_bytes'] and sha(archive)==record['sha256']
    expected={r['restore_relative']:r for r in data['files']};assert len(expected)==7
    for relative in expected:
        p=PurePosixPath(relative)
        if p.is_absolute() or any(x in ('','.','..') for x in relative.split('/')) or not relative.startswith('draglib_output/shem370_endfb8r1_v5p1/'):
            raise ValueError('Unexpected external input path')
    destination.mkdir();seen=set()
    with tarfile.open(archive,'r:gz') as tar:
        for entry in tar:
            assert entry.isfile() and entry.name in expected and entry.name not in seen
            row=expected[entry.name];assert entry.size==row['current_identity'][4]
            target=destination/entry.name;target.parent.mkdir(parents=True,exist_ok=True)
            h=hashlib.sha256()
            with tar.extractfile(entry) as src,target.open('xb') as out:
                for block in iter(lambda:src.read(BLOCK),b''):h.update(block);out.write(block)
            assert h.hexdigest()==row['sha256'] and sha(target)==row['sha256']
            os.chmod(target,stat.S_IMODE(row['current_identity'][2]))
            os.utime(target,ns=(row['current_identity'][5],row['current_identity'][5]))
            seen.add(entry.name)
    assert seen==set(expected)
    print(json.dumps({'passed':True,'files_restored_and_individually_rehashed':len(seen),'destination':str(destination)}))

if __name__=='__main__':main()
