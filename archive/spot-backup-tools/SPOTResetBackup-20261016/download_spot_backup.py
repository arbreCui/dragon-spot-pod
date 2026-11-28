#!/usr/bin/env python3
"""Download the private SPOT recovery assets and verify GitHub/server/local SHA256."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess

REPO='arbreCui/dragon-reset-backup-20261014'
TAG='spot-snapshot-20261016'
BLOCK=4*1024*1024

def api(path):
    return json.loads(subprocess.check_output(['gh','api',path],text=True))

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(BLOCK),b''):h.update(b)
    return h.hexdigest()

def safe(base,name):
    p=PurePosixPath(name)
    if not name or p.is_absolute() or any(x in ('','.','..') for x in name.split('/')) or '\\' in name:
        raise ValueError('Unsafe backup path')
    path=base
    for part in p.parts:
        path=path/part
        if path.is_symlink():raise ValueError('Symlink in backup destination')
    return path

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination',default='.',help='Backup download directory; existing correct files are verified and reused')
    args=parser.parse_args();base=Path(args.destination).expanduser().absolute()
    if base.is_symlink():raise ValueError('Destination cannot be a symlink')
    base.mkdir(parents=True,exist_ok=True)
    assert api('repos/'+REPO)['private'], 'Backup repository must remain private'
    release=api(f'repos/{REPO}/releases/tags/{TAG}')
    assert not release['draft'], 'Backup has not been finalized yet'
    assets={};page=1
    while True:
        rows=api(f'repos/{REPO}/releases/{release["id"]}/assets?per_page=100&page={page}')
        for row in rows:
            assert row['name'] not in assets
            assets[row['name']]=row
        if len(rows)<100:break
        page+=1
    def download(relative,expected=None):
        target=safe(base,relative);name=target.name;server=assets[name]
        assert server['state']=='uploaded' and server.get('digest','').startswith('sha256:')
        if expected:
            assert server['size']==expected['size_bytes'] and server['digest']=='sha256:'+expected['sha256']
        if not target.exists():
            target.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['gh','release','download',TAG,'--repo',REPO,'--pattern',name,'--dir',str(target.parent)],check=True)
        if not target.is_file() or target.stat().st_size!=server['size'] or sha(target)!=''.join(server['digest'].split(':')[1:]):
            raise ValueError('Downloaded/existing file mismatches SHA256: '+relative)
        print(json.dumps({'downloaded_and_SHA256_verified':relative,'bytes':server['size']}),flush=True)
        return target
    manifest_path=download('DELIVERY_MANIFEST.json')
    manifest=json.loads(manifest_path.read_text())
    assert manifest['schema']=='SPOT_REINSTALL_DELIVERY_MANIFEST_V1'
    assert manifest['repository']==REPO and manifest['tag']==TAG
    for row in manifest['files']:
        assert Path(row['path']).name==row['asset_name']
        download(row['path'],row)
    for name in ['FINAL_VERIFICATION.json','REMOTE_VERIFICATION.json','RESET_READINESS.txt','ICLOUD_STATUS_AT_DELIVERY.json']:
        if name in assets:download(name)
    print('All listed recovery assets are locally present and SHA256 verified. Follow README.txt.')

if __name__=='__main__':main()
