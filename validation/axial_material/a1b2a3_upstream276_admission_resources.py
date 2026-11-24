"""Independent saved-evidence accounting; never imports or admits an old Host.

All 153 historical roots remain charged. Recovery and admission add two roots.
Historical identities are provenance, not current identities. Only two exact,
explicit byte recoveries may replace absent external paths; no inode/SHA dedup.
"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import sys
import time
import zlib

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / 'validation/artifacts'
OLD = ART / 'a1b2a3-axial-upstream276-plan-20261024'
RECOVERY = ART / 'a1b2a3-identity-recovery-20261026'
CONTROL = ART / 'a1b2a3-upstream276-admission-20261026'
FUTURE = ART / 'a1b2a3-axial-upstream276-test-20261024'
RUNTIME = ART / 'a1b2a3-axial-upstream276-runtime-20261024'
ESTIMATE = OLD / 'RESOURCE_ESTIMATE_METADATA_LAYOUT_FINAL.json.gz'
ESTIMATE_SHA = 'ee405f3c3187f349c870aa2a187e3de01b6d544cc9af19cd39e6f58231d1a207'
RECOVERY_BINDING = RECOVERY / 'bindings/BINDINGS.json.gz'
RECOVERY_BINDING_SHA = '1a9ac09ed0a1a42468967c5fc80cca5327bdfd2af488915c8d980574ea1e12fe'
MIB = 2**20
CONTROL_BOUND, OUTPUT_BOUND, SOURCE_BOUND = 2*MIB, 128*MIB, 8*MIB
RECEIPT, CLOSING, COLD, METADATA = MIB, 128*1024, 20971764748, 64*MIB
HISTORY_BOUND, FREE_FLOOR = 96*2**30, 8*2**30
SHARED = {'a1b2a3_synthetic_liveness.py', 'run_a1b2a3_synthetic_memory.py',
          'test_a1b2a3_saved_readback_liveness.py', 'test_a1b2a3_synthetic_liveness.py',
          'test_a1b2a3_synthetic_memory.py'}
RECOVERABLE = {
 'a1b2a3_saved_readback_liveness.py': (5060, '4bfa1f09d53a9fdf4672b9d005470581f6f51d9e20b037305cf11cf94b8bf0e9'),
 'a1b2a3_upstream279_saved_recovery.py': (21285, '53f8bed3dea6de4917d380b76905533f21fe15020dc42e3ceea87f18296cd00a')}
NEW_CODE = ('validation/backup/a1b2a3_snapshot.py', 'validation/backup/test_a1b2a3_snapshot.py',
 'validation/axial_material/a1b2a3_identity_recertification.py',
 'validation/axial_material/rebind_a1b2a3_saved.py',
 'validation/axial_material/test_a1b2a3_identity_recertification.py',
 'validation/axial_material/test_rebind_a1b2a3_saved.py')
EXPECTED_ADMISSION_CODE = tuple(prefix + suffix + '.py'
 for prefix in ('a1b2a3_upstream276_admission', 'test_a1b2a3_upstream276_admission')
 for suffix in ('', '_checks', '_history', '_resources'))
THREAD_ENV = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
              'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')

class Refusal(RuntimeError):
    pass


def need(ok, message):
    if not ok:
        raise Refusal(message)


def identity(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def within(path, roots):
    return any(path == root or root in path.parents for root in roots)


def no_symlinks(path):
    need(path.is_absolute() and '..' not in path.parts, 'absolute normalized path required')
    for p in reversed((path, *path.parents)):
        try:
            need(not stat.S_ISLNK(p.lstat().st_mode), 'symlink component: ' + str(p))
        except FileNotFoundError:
            pass


def unique_roots(roots):
    roots = [Path(p) for p in roots]
    need(len(roots) == len(set(roots)), 'duplicate root')
    need(not any(a != b and a in b.parents for a in roots for b in roots), 'overlapping roots')
    for p in roots:
        no_symlinks(p)
    return roots


def scan(roots, checkpoint, *, allowed_missing=(), exclude=()):
    """Original path-occurrence byte rule; symlink leaves are not traversed."""
    pending = list(dict.fromkeys(map(Path, roots)))
    allowed_missing, exclude = set(map(Path, allowed_missing)), tuple(map(Path, exclude))
    for p in pending:
        no_symlinks(p)
    total = count = links = 0
    missing = []
    while pending:
        checkpoint()
        p = pending.pop()
        if within(p, exclude):
            continue
        try:
            s = p.lstat()
        except FileNotFoundError:
            need(p in allowed_missing, 'unmapped missing path: ' + str(p))
            missing.append(str(p))
            continue
        if stat.S_ISREG(s.st_mode):
            total += s.st_size
            count += 1
        elif stat.S_ISDIR(s.st_mode):
            fd = os.open(p, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                need(identity(os.fstat(fd)) == identity(s), 'directory changed before scan')
                with os.scandir(fd) as entries:
                    pending.extend(p / entry.name for entry in entries)
                need(identity(os.fstat(fd)) == identity(s), 'directory changed during scan')
            finally:
                os.close(fd)
        elif stat.S_ISLNK(s.st_mode):
            links += 1
        else:
            raise Refusal('unsupported filesystem object: ' + str(p))
    return dict(bytes=total, regular_files=count, ignored_symlinks=links, missing=sorted(missing))


def read_pin(path, checkpoint, *, expected=None, materialize=True, limit=16*MIB):
    path = Path(path)
    no_symlinks(path)
    s = path.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, 'single regular file required')
    need(not materialize or s.st_size <= limit, 'bounded metadata required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    digest, chunks, size = hashlib.sha256(), [], 0
    try:
        need(identity(os.fstat(fd)) == identity(s), 'file changed before read')
        while True:
            checkpoint()
            data = os.read(fd, 256*1024)
            if not data:
                break
            digest.update(data); size += len(data)
            if materialize:
                chunks.append(data)
        need(size == s.st_size and identity(os.fstat(fd)) == identity(s) == identity(path.lstat()),
             'file changed during read')
    finally:
        os.close(fd)
    pin = dict(path=str(path), identity=identity(s), size_bytes=size, sha256=digest.hexdigest())
    if expected:
        need(pin['size_bytes'] == expected['size_bytes'] and pin['sha256'] == expected['sha256'],
             'historical bytes changed: ' + str(path))
    return (b''.join(chunks) if materialize else None), pin


def document(path, checkpoint, *, sha=None, expected=None):
    raw, pin = read_pin(path, checkpoint, expected=expected)
    if sha:
        need(pin['sha256'] == sha, 'metadata anchor SHA mismatch')
    if str(path).endswith('.gz'):
        d = zlib.decompressobj(31)
        raw = d.decompress(raw, 16*MIB+1)
        need(len(raw) <= 16*MIB and d.eof and not d.unused_data and not d.unconsumed_tail,
             'single bounded gzip member required')
    return json.loads(raw), pin


def external_mapping(paths, recovery, checkpoint):
    rows = {r['original_pin']['path']: r for r in recovery['historical_temporary_recovery']['rows']}
    present, mapped = [], []
    for value in paths:
        path = Path(value)
        if os.path.lexists(path):
            present.append(path)
            continue
        expected_path = Path('/private/tmp/spot-upstream279-saved-recovery-20261024') / path.name
        need(path == expected_path and path.name in RECOVERABLE, 'unknown missing external: ' + str(path))
        row = rows.get(str(path))
        need(row and row['status'] == 'EXACT_BYTES_RECOVERED_NEW_IDENTITY' and
             row['old_path_remains_absent'] is True, 'missing explicit recovery record')
        size, sha = RECOVERABLE[path.name]
        need(row['original_pin']['size_bytes'] == size and row['original_pin']['sha256'] == sha,
             'unexpected recovered original')
        target = RECOVERY / 'recovered/tmp-evidence/spot-upstream279-saved-recovery-20261024' / path.name
        need(row['recovered_pin']['path'] == str(target), 'recovery escaped exact destination')
        _, pin = read_pin(target, checkpoint, expected=row['original_pin'], materialize=False)
        need(pin == row['recovered_pin'], 'current recovery pin changed')
        mapped.append(dict(original_pin=row['original_pin'], current_pin=pin,
                           charged_in=str(RECOVERY), duplicate_external_charge=False))
    return present, mapped


def compute(scans, *, unlinked, fresh_cap, source_cap):
    """No authorization is inferred from caps. Every original reserve survives."""
    old_remaining = CONTROL_BOUND-scans['old_control']['bytes']
    new_remaining = CONTROL_BOUND-scans['new_control']['bytes']
    need(old_remaining >= 0 and new_remaining >= 0, 'control directory exceeds 2 MiB')
    raw = sum(scans[k]['bytes'] for k in ('joint', 'extras', 'external')) + unlinked
    physical = old_remaining+new_remaining+OUTPUT_BOUND+scans['old_additional_code']['bytes']+scans['new_external_code']['bytes']+CLOSING
    # Increasing the source gate also reserves the complete requested source
    # envelope on disk: original 8 MiB plus the explicit additional allowance.
    fresh = raw+OUTPUT_BOUND+source_cap+RECEIPT+physical
    source = (scans['old_source']['bytes']+scans['old_outside_source']['bytes']+RECEIPT+
              old_remaining+scans['old_additional_own_source']['bytes']+CLOSING+
              CONTROL_BOUND+scans['new_own_source']['bytes']+scans['current_binding_metadata']['bytes'])
    history = scans['history']['bytes']+physical+COLD+METADATA+fresh_cap+RECEIPT
    free = scans['filesystem']['free_bytes']-physical-COLD-fresh_cap-RECEIPT
    values = dict(projected_fresh_bytes=fresh, projected_source_bytes=source,
                  projected_history_bytes=history, projected_free_after_reserves_bytes=free,
                  old_control_remaining_bytes=old_remaining, new_control_remaining_bytes=new_remaining,
                  new_control_full_source_bytes=CONTROL_BOUND, current_raw_fresh_bytes=raw,
                  current_binding_metadata_source_bytes=scans['current_binding_metadata']['bytes'],
                  additional_future_physical_bytes=physical,
                  source_disk_reserve_bytes=source_cap,
                  additional_source_disk_reserve_bytes=source_cap-SOURCE_BOUND)
    gates = dict(fresh=fresh<fresh_cap, source=source<source_cap, history=history<HISTORY_BOUND,
                 free=free>=FREE_FLOOR, output=scans['future_output']['bytes']<OUTPUT_BOUND)
    return values, gates


def collect_evidence(checkpoint=lambda: None, *, extra_sources=(), fresh_cap_bytes=2**31,
                     source_cap_bytes=SOURCE_BOUND):
    """Collect only: invalid evidence refuses; insufficient budget is reported."""
    started = time.monotonic()
    def check():
        checkpoint()
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
        need(time.monotonic()-started < 300 and peak < 512*MIB, 'audit 300 s / 512 MiB exceeded')
    for cap, minimum in ((fresh_cap_bytes,2**31),(source_cap_bytes,SOURCE_BOUND)):
        need(type(cap) is int and cap >= minimum, 'explicit integer cap at least original cap required')
    check()
    estimate, estimate_pin = document(ESTIMATE, check, sha=ESTIMATE_SHA)
    old_roots = unique_roots(estimate['root_paths'])
    need(len(old_roots)==153 and OLD in old_roots and FUTURE in old_roots and RUNTIME in old_roots,
         'entire original 153-root contract required')
    roots = unique_roots([*old_roots,RECOVERY,CONTROL])
    need(len(roots)==155 and not os.path.lexists(FUTURE), '155 roots and absent original future output required')
    old_plan, old_plan_pin = document(estimate['old_plan_pin']['path'],check,expected=estimate['old_plan_pin'])
    binding_ref=old_plan['binding_manifest_pin']
    binding, binding_pin=document(binding_ref['path'],check,expected=binding_ref)
    old_bundle=Path(binding_ref['path']).parent
    recovery, recovery_pin=document(RECOVERY_BINDING,check,sha=RECOVERY_BINDING_SHA)
    external, mappings=external_mapping(estimate['external_paths'],recovery,check)
    need(not any(within(p,roots) for p in external), 'external path charged again inside roots')
    old_sources={Path(p['path']) for p in [*estimate['source_pins'].values(),*binding['successor_source'].values()]}
    old_extra=[Path(p) for p in estimate['additional_code_paths']]
    need(not any(within(p,roots) or p in external or p in old_sources for p in old_extra), 'duplicate old code accounting')
    shared=estimate['shared_dependency_pins']
    need({Path(p).name for p in shared}==SHARED and sum(q['size_bytes'] for q in shared.values())==49165,
         'exact historical shared dependency category')
    shared_current={p:read_pin(p,check,expected=q,materialize=False)[1] for p,q in shared.items()}
    new_code={ROOT/p for p in NEW_CODE}
    module_dir=ROOT/'validation/axial_material'
    expected={module_dir/p for p in EXPECTED_ADMISSION_CODE}
    new_code.update(p for p in expected if os.path.lexists(p))
    new_code.update(module_dir.glob('*a1b2a3_upstream276_admission*.py'))
    new_code.update(Path(p) for p in extra_sources)
    new_pins={str(p):read_pin(p,check,materialize=False)[1] for p in sorted(new_code)}
    # New C is fully reserved below. New recovery is retained data/evidence;
    # executed code inside it, if requested, remains own-source but not external.
    old_own_covered=set(old_sources)|{p for p in old_extra if str(p) not in shared}
    new_own=[p for p in new_code if not within(p,(CONTROL,old_bundle,OLD)) and p not in old_own_covered]
    new_external=[p for p in new_code if not within(p,roots) and p not in external and p not in old_extra]
    history_roots=set(ART.glob('axial-material-*'))|set(roots[87:])
    scans=dict(joint=scan(roots[:87],check),extras=scan(roots[87:],check,allowed_missing=[FUTURE]),
      external=scan(external,check),identity_recovery=scan([RECOVERY],check),
      included_backup=scan([RECOVERY/'backup'],check),old_control=scan([OLD],check),new_control=scan([CONTROL],check),
      current_binding_metadata=scan([RECOVERY_BINDING.parent],check),
      candidate=scan([RUNTIME],check),future_output=scan([FUTURE],check,allowed_missing=[FUTURE]),
      old_source=scan([old_bundle,OLD],check,exclude=[old_bundle/'runtime',old_bundle/'prepared_inputs',OLD/'smoke',OLD/'smoke_guard_controls']),
      old_outside_source=scan([p for p in old_sources if not within(p,(old_bundle,OLD))],check),
      old_additional_code=scan(old_extra,check),old_additional_own_source=scan([p for p in old_extra if str(p) not in shared],check),
      new_external_code=scan(new_external,check),new_own_source=scan(new_own,check),history=scan(history_roots,check,allowed_missing=[FUTURE]),
      filesystem=dict(free_bytes=shutil.disk_usage(ART).free))
    need(history_roots==set(ART.glob('axial-material-*'))|set(roots[87:]), 'dynamic history root inventory changed')
    need(scans['candidate']['regular_files']==133, 'complete original runtime count required')
    unlinked={}
    for name in os.listdir('/dev/fd'):
        try:
            s=os.fstat(int(name))
        except (OSError,ValueError):
            continue
        if stat.S_ISREG(s.st_mode) and s.st_nlink==0:unlinked[s.st_dev,s.st_ino]=s.st_size
    values,gates=compute(scans,unlinked=sum(unlinked.values()),fresh_cap=fresh_cap_bytes,source_cap=source_cap_bytes)
    missing=sorted(str(p) for p in expected if not os.path.lexists(p))
    check()
    return dict(schema='A1B2A3_UPSTREAM276_ADMISSION_RESOURCE_AUDIT_V1',status='MEASURED_NOT_ADMITTED',
      policy=dict(original_root_count=153,charged_root_count=155,original_joint_roots=87,
        fresh_cap_bytes=fresh_cap_bytes,source_cap_bytes=source_cap_bytes,authorization_checked=False,
        original_fresh_bytes=2**31,original_source_bytes=SOURCE_BOUND,
        source_disk_reserve_bytes=source_cap_bytes,control_bytes=CONTROL_BOUND,
        output_bytes=OUTPUT_BOUND,receipt_bytes=RECEIPT,closing_bytes=CLOSING,cold_bytes=COLD,
        metadata_bytes=METADATA,history_bytes=HISTORY_BOUND,free_floor_bytes=FREE_FLOOR,
        whole_seconds=300,rss_bytes=512*MIB,threads=1,attempts_authorized=0,
        both_original_and_new_control_full_source_envelopes_retained=True,
        entire_current_identity_binding_directory_charged_as_own_source=True,
        full_backup_physically_charged=True,original_unconditional_reserves_retained=True,
        path_occurrences_not_content_or_inode_deduplicated=True),
      root_paths=list(map(str,roots)),scans=scans,values=values,gates=gates,
      budget_blocks=[k for k,v in gates.items() if not v],pending_expected_source_paths=missing,
      implementation_source_inventory_complete=not missing,new_source_pins=new_pins,
      mapped_old_missing_external=mappings,external_paths=list(map(str,sorted(external))),
      old_additional_code_paths=list(map(str,old_extra)),new_external_code_paths=list(map(str,sorted(new_external))),
      new_own_source_paths=list(map(str,sorted(new_own))),historical_shared_current_pins=shared_current,
      evidence_pins=dict(original_estimate=estimate_pin,old_plan=old_plan_pin,old_bindings=binding_pin,recovery_bindings=recovery_pin),
      original_identity_reused=False,native_started=False,prepare_called=False,ps_probe_called=False,
      open_unlinked_bytes=sum(unlinked.values()),elapsed_seconds=time.monotonic()-started,
      peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extra-source',action='append',default=[])
    parser.add_argument('--fresh-cap-bytes',type=int,default=2**31)
    parser.add_argument('--source-cap-bytes',type=int,default=SOURCE_BOUND)
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    for name in THREAD_ENV:os.environ[name]='1'
    def ban(event,unused):
        if event.startswith(('subprocess.','os.exec','os.spawn','os.system')) or event in {'os.fork','os.forkpty','os.posix_spawn'}:
            raise Refusal('process launch forbidden')
    sys.addaudithook(ban)
    started=time.monotonic()
    def guard(*unused):
        peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
        need(time.monotonic()-started<300 and peak<512*MIB,'CLI 300 s / 512 MiB exceeded')
    signal.signal(signal.SIGALRM,guard);signal.setitimer(signal.ITIMER_REAL,.1,.1)
    try:
        report=collect_evidence(guard,extra_sources=args.extra_source,fresh_cap_bytes=args.fresh_cap_bytes,source_cap_bytes=args.source_cap_bytes)
        output=Path(args.output)
        need(output.parent==CONTROL/'independent','only new independent receipt directory')
        no_symlinks(output)
        report['audit_source_pin']=read_pin(Path(__file__),guard,materialize=False)[1]
        raw=(json.dumps(report,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
        need(scan([CONTROL],guard)['bytes']+len(raw)<=CONTROL_BOUND,
             'resource receipt would exceed the complete control bound')
        guard()
        with output.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        need(scan([CONTROL],guard)['bytes']<=CONTROL_BOUND,'control grew beyond its bound')
        guard()
        print(json.dumps(dict(status=report['status'],output_pin=read_pin(output,guard,materialize=False)[1],
          values=report['values'],gates=report['gates'],pending_source_count=len(report['pending_expected_source_paths']),
          elapsed_seconds=time.monotonic()-started,peak_rss_bytes=report['peak_rss_bytes']),sort_keys=True))
        return 0
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)

if __name__=='__main__':
    raise SystemExit(main())
