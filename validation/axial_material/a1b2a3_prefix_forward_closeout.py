"""Read-only recertification and a losslessly restorable candidate supplement.

No native process or transport is launched. Gzip payloads are decoded before
solid XZ compression and are reconstructed byte-for-byte during verification.
"""
from __future__ import annotations
import time
STARTED=time.monotonic()
import gzip
import hashlib
import io
import json
import lzma
import os
from pathlib import Path
import resource
import signal
import sys
import tarfile

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1]/'runtime/a1b2a3')]
import a1b2a3_prefix_forward_validation as validation
from a1b2a3_prefix_forward_validation import host,design,resources

OUT=host.OUT
REPORT=OUT/'PREFIX_FORWARD_NATIVE_20261031_VALIDATE02/REPORT.json.gz'
REPORT_SHA='1f5205e7575d90cb8844d4fa7e77eb629286beba80c2a06cf20168d457afb2ad'
BACKUP=OUT/'PREFIX_FORWARD_CANDIDATE_BACKUP_20261031.tar.xz'
RETENTION=OUT/'PREFIX_FORWARD_CANDIDATE_RETENTION_20261031.json.gz'
SCOPES=('PREFIX_FORWARD_NATIVE_20261031_PREFLIGHT01',
        'PREFIX_FORWARD_NATIVE_20261031_VALIDATE01','PREFIX_FORWARD_NATIVE_20261031_VALIDATE02')

RESTORER='''"""Verify by default; --restore-to NEW_DIRECTORY restores the supplement."""
import argparse,gzip,hashlib,json,tarfile
from pathlib import Path,PurePosixPath
def restore(archive,destination=None,check=lambda:None):
    with tarfile.open(archive,mode='r:xz') as t:
        members=t.getmembers()
        if len({m.name for m in members})!=len(members) or any(not m.isfile() for m in members):
            raise ValueError('ordinary unique archive members required')
        manifest=json.load(t.extractfile('MANIFEST.json'))
        if {m.name for m in members}!={'MANIFEST.json','RESTORE.py',*(r['member'] for r in manifest['files'])}:
            raise ValueError('complete archive inventory required')
        dest=Path(destination) if destination is not None else None
        if dest is not None:dest.mkdir(parents=True,exist_ok=False)
        verified=[]
        for row in manifest['files']:
            check();relative=PurePosixPath(row['relative_path'])
            if relative.is_absolute() or '..' in relative.parts:raise ValueError('unsafe restoration path')
            m=t.getmember(row['member'])
            if m.size>24*2**20:raise ValueError('oversized encoded member')
            raw=t.extractfile(m).read()
            if row['transform']=='gzip_mtime0':raw=gzip.compress(raw,mtime=0)
            elif row['transform']!='identity':raise ValueError('unknown restoration transform')
            if len(raw)!=row['pin']['size_bytes'] or hashlib.sha256(raw).hexdigest()!=row['pin']['sha256']:
                raise ValueError('reconstructed original bytes differ: '+str(relative))
            if dest is not None:
                target=dest/relative;target.parent.mkdir(parents=True,exist_ok=True)
                with target.open('xb') as stream:stream.write(raw)
            verified.append(row['pin']);check()
        return {'schema':'PF_SUPPLEMENT_RESTORE_V1','files':len(verified),
                'all_original_bytes_verified':True,'restored_to':None if dest is None else str(dest),
                'document_sha256':manifest['document_sha256'],'verified_pins':verified}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive');p.add_argument('--restore-to')
    a=p.parse_args();print(json.dumps(restore(a.archive,a.restore_to),sort_keys=True))
'''


def encoded_json(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def publish(path,data,check):
    check();usage=resources.envelope_usage()
    host.need(sum(usage.values())+len(data)<resources.SOURCE_EVIDENCE_BOUND,
              'complete shared source/evidence pool before publication')
    host.need(host.tree_bytes(OUT)+len(data)<host.LIMITS['output_bytes'],'full output before publication')
    with path.open('xb') as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    resources.envelope_usage();host.need(host.tree_bytes(OUT)<host.LIMITS['output_bytes'],'full output after publication')
    return host.pin(path,check)


def collect(check):
    return resources.collect(check,owner_started=STARTED,
        python_sources=(*validation.PYTHON_SOURCES,Path(__file__).absolute()),
        native_sources=validation.NATIVE_SOURCES)


def main():
    sys.addaudithook(host.ban_process)
    check=host.Budget(started=STARTED)
    host.need(sys.dont_write_bytecode and sys.flags.no_user_site and sys.flags.no_site,'Python -B -s -S required')
    host.need(not BACKUP.exists() and not RETENTION.exists(),'exclusive closeout artifacts')
    def expired(*_):raise TimeoutError('290s shared closeout work budget')
    host.need(signal.getitimer(signal.ITIMER_REAL)==(0.0,0.0),'no existing timer')
    old_handler=signal.signal(signal.SIGALRM,expired)
    signal.setitimer(signal.ITIMER_REAL,max(.001,290-(time.monotonic()-STARTED)))
    try:
        rp=host.pin(REPORT,check);host.need(rp['sha256']==REPORT_SHA,'frozen final native report')
        r=host.load(rp,check,cap=24*2**20)
        host.need(r['status']=='PASS_NATIVE_MANUFACTURED_ONLY' and r['work_removed']
            and not r['active_child_unresolved'] and not r['transport_started'],'closed successful manufactured report')
        host.need(sum(x['count'] for x in r['tests'])==611 and all(not x[k] for x in r['tests']
            for k in ('errors','failures','skipped')),'all 611 checks actually passed')
        host.need(all(c['cleanup']['cleanup_complete'] and c['exit_status_observed'] for c in r['commands']),
            'every native child independently closed')
        tool=json.loads((REPORT.parent/'TOOL_RETURN.json').read_text())
        host.need(tool['terminal']['exit_code']==0 and REPORT_SHA in tool['terminal']['output'],
            'actual terminal exit tied to final report')
        for pin in r['source_pins'].values():host.verify(pin,check)
        for path in OUT.iterdir():
            host.need(not(path.name.startswith(resources.EVIDENCE_PREFIXES) and path.name.endswith('_WORK')),
                'all candidate work scopes must be removed before backup')
        binding=design.offline_binding(host,check)
        before=collect(check)
        document=host.ROOT/'INPUTS_AND_RESULTS.md';doc_pin=host.pin(document,check)
        paths={document,Path(__file__).absolute(),OUT/'PREFIX_FORWARD_CANDIDATE_REVISION01_SOURCES.json.gz'}
        for path in r['source_pins']:
            name=Path(path).name
            if 'prefix_forward' in name and name not in ('a1b2a3_prefix_forward_design.py',
                'a1b2a3_prefix_forward_model.py','test_a1b2a3_prefix_forward_model.py'):
                paths.add(Path(path))
        for name in SCOPES:
            paths.update(p for p in (OUT/name).rglob('*') if p.is_file())
        paths.update(OUT.glob('PREFIX_FORWARD_CANDIDATE_CLOSEOUT_FAILURE*.json.gz'))
        for command in r['commands']:
            if 'saved_stdout_pin' in command:
                p=command['saved_stdout_pin'];path=Path(p['path'])
                actual=validation.runner_module.strict_pin(path,full='identity' in p)
                host.need(actual==p,'complete recorded stdout pin and content must agree')
                check();paths.add(path)
        pins={str(p):host.pin(p,check) for p in sorted(paths)}
        buffer=io.BytesIO();rows=[]
        with lzma.LZMAFile(buffer,'w',preset=6) as compressed:
            with tarfile.open(fileobj=compressed,mode='w|') as archive:
                def add(name,data):
                    check();item=tarfile.TarInfo(name);item.size=len(data);item.mtime=0;item.mode=0o600
                    archive.addfile(item,io.BytesIO(data));check()
                for index,path in enumerate(sorted(paths)):
                    check();raw=path.read_bytes();p=pins[str(path)]
                    host.need(len(raw)==p['size_bytes'] and hashlib.sha256(raw).hexdigest()==p['sha256'],
                              'backup input bytes changed')
                    transform='identity'
                    if path.suffix=='.gz':
                        decoded=gzip.decompress(raw)
                        host.need(len(decoded)<24*2**20 and gzip.compress(decoded,mtime=0)==raw,
                                  'gzip payload must be exactly reconstructable')
                        raw=decoded;transform='gzip_mtime0'
                    member='payload/'+str(index).zfill(4)
                    rows.append(dict(member=member,relative_path=str(path.relative_to(host.ROOT)),
                        transform=transform,pin=p,encoded_size=len(raw)))
                    add(member,raw);host.verify(p,check)
                manifest=dict(schema='PF_LOSSLESS_SUPPLEMENT_V1',root=str(host.ROOT),files=rows,
                    original_gzip_bytes_reconstructed_and_checked=True,document_sha256=doc_pin['sha256'],
                    old_inputs_and_runtimes_referenced_not_copied=True,transport_authorized=False)
                add('MANIFEST.json',encoded_json(manifest));add('RESTORE.py',RESTORER.encode())
        data=buffer.getvalue();backup_pin=publish(BACKUP,data,check)
        namespace={'__name__':'pf_restore_readonly'}
        exec(compile(RESTORER,'<backed-up-RESTORE.py>','exec'),namespace)
        restored=namespace['restore'](BACKUP,check=check)
        host.need(restored['files']==len(paths) and restored['all_original_bytes_verified'],
                  'complete lossless byte restoration')
        for p in pins.values():host.verify(p,check)
        after=collect(check)
        receipt=dict(schema='SPOT_PREFIX_FORWARD_RETENTION_V1',status='PASS_ALL_BYTES_RESTORED_READONLY',
            final_report_pin=rp,backup_pin=backup_pin,document_pin=doc_pin,
            all_backup_source_pins=pins,restore=restored,offline_binding=binding,
            resources=dict(root_paths=after['root_paths'],source_pins=after['source_pins'],
                values=after['values'],gates=after['gates'],
                complete_collector_evidence_sha256=hashlib.sha256(encoded_json(after)).hexdigest(),
                source_evidence_pool_bytes=resources.SOURCE_EVIDENCE_BOUND,
                before_values=before['values'],current_shared_usage=resources.envelope_usage(),
                complete_runtime_build_admitted=False),
            owner=check.facts(),transport_started=False,initialization_started=False,
            production_runtime_built=False,formal_plan_created=False,execution_admitted=False,
            current_transport_host_binding_verified=False,cloud_sync=False,
            verification_scope='decoded archive members reconstructed in memory to original file bytes and SHA256; no extraction over workspace')
        receipt_pin=publish(RETENTION,gzip.compress(encoded_json(receipt),mtime=0),check)
        host.need(time.monotonic()-STARTED<299,'final publication margin')
        print(json.dumps(dict(status=receipt['status'],retention_pin=receipt_pin,backup_pin=backup_pin,
            restored_files=len(paths),source_count=len(after['source_pins']),root_count=len(after['root_paths']),
            disk_bytes=after['values']['projected_fresh_bytes'],source_bytes=after['values']['projected_source_bytes'],
            shared_usage=resources.envelope_usage(),output_bytes=host.tree_bytes(OUT),
            elapsed_seconds=time.monotonic()-STARTED,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            transport_started=False)))
        return 0
    finally:
        signal.setitimer(signal.ITIMER_REAL,0);signal.signal(signal.SIGALRM,old_handler)


if __name__=='__main__':raise SystemExit(main())
