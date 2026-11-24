"""Execution accounting with conserved output/control envelopes; no launcher.

Importing this module installs no audit hook. The owning executor separately
authenticates its one-shot authorization, process ownership and frozen inputs.
This module measures resources and never authorizes a process.
"""
from __future__ import annotations

import ctypes
import errno
import os
from pathlib import Path
import shutil
import stat
import sys

import a1b2a3_equation_admission_resources as prior

ROOT, CONTROL, OUT = prior.ROOT, prior.CONTROL, prior.FUTURE
EXECUTION = CONTROL/'execution'
CAPS = dict(fresh_cap_bytes=7*2**29, source_cap_bytes=16*2**20)
PLAN = CONTROL/'PLAN.json.gz'
HOST_REPORT = CONTROL/'HOST_CHECK.json.gz'
PLAN_SHA = '3935b0512c0556546af806c4b69267205a1b232cec98157a4ec6f131235a4a4f'
HOST_SHA = 'aedd0743d4806b5a5fc199033c3b5532a2085e8d36cf7a08411470d88553e30d'
EXPECTED_NAMES = tuple(prefix+suffix+'.py'
    for prefix in ('a1b2a3_equation_execution', 'test_a1b2a3_equation_execution')
    for suffix in ('', '_fd', '_process', '_resources', '_analysis'))
PHASES = ('before-output', 'output-present')
OUTPUT_BOUND, CONTROL_BOUND = 128*2**20, 2*2**20
need = prior.need


def integer(value, name, *, maximum=None):
    need(type(value) is int and value >= 0, 'nonnegative integer required: '+name)
    if maximum is not None: need(value <= maximum, name+' exceeds bound')
    return value


def exact_caps(fresh_cap_bytes, source_cap_bytes):
    need(type(fresh_cap_bytes) is int and type(source_cap_bytes) is int and
         dict(fresh_cap_bytes=fresh_cap_bytes, source_cap_bytes=source_cap_bytes)==CAPS,
         'exact current 3.5 GiB / 16 MiB resource authorization required')


def extend_ledger(base, *, equation_root_bytes, equation_control_bytes,
                  admission_control_bytes, output_bytes, inside_source_bytes=0):
    """New OUT actual + remainder = 128 MiB; all earlier reserves survive."""
    for key,value in (('equation_root_bytes',equation_root_bytes),('inside_source_bytes',inside_source_bytes)):
        integer(value,key)
    integer(equation_control_bytes,'equation_control_bytes',maximum=CONTROL_BOUND)
    integer(admission_control_bytes,'admission_control_bytes',maximum=CONTROL_BOUND)
    integer(output_bytes,'output_bytes',maximum=OUTPUT_BOUND)
    need(equation_root_bytes >= equation_control_bytes+output_bytes, 'added root total omits physical output/control')
    equation_remaining=CONTROL_BOUND-equation_control_bytes
    admission_remaining=CONTROL_BOUND-admission_control_bytes
    output_remaining=OUTPUT_BOUND-output_bytes
    physical_remaining=equation_remaining+admission_remaining+output_remaining
    current=equation_root_bytes+admission_control_bytes
    value=dict(base)
    value.update(projected_fresh_bytes=base['projected_fresh_bytes']+current+physical_remaining,
        projected_source_bytes=base['projected_source_bytes']+2*CONTROL_BOUND+inside_source_bytes,
        projected_history_bytes=base['projected_history_bytes']+current+physical_remaining,
        projected_free_after_reserves_bytes=base['projected_free_after_reserves_bytes']-physical_remaining,
        additional_current_root_bytes=equation_root_bytes,
        additional_future_physical_bytes=equation_remaining+output_remaining,
        new_control_remaining_bytes=equation_remaining, new_control_full_source_bytes=CONTROL_BOUND,
        admission_control_current_bytes=admission_control_bytes,
        admission_control_remaining_bytes=admission_remaining,
        admission_control_full_source_bytes=CONTROL_BOUND,
        additional_inside_root_source_bytes=inside_source_bytes,
        additional_future_output_bytes=OUTPUT_BOUND,
        equation_future_output_reserve_bytes=OUTPUT_BOUND,
        equation_output_remaining_bytes=output_remaining,
        future_output_bytes=output_bytes, admission_added_future_output_bytes=0,
        execution_added_future_output_bytes=0, execution_added_control_reserve_bytes=0)
    return value


def gates_for(values, phase, *, fresh_cap_bytes=CAPS['fresh_cap_bytes'], source_cap_bytes=CAPS['source_cap_bytes']):
    need(phase in PHASES, 'known execution resource phase required')
    exact_caps(fresh_cap_bytes,source_cap_bytes)
    return dict(fresh=values['projected_fresh_bytes']<fresh_cap_bytes,
        source=values['projected_source_bytes']<source_cap_bytes,
        history=values['projected_history_bytes']<prior.original.HISTORY_BOUND,
        free=values['projected_free_after_reserves_bytes']>=prior.original.FREE_FLOOR,
        output=values['future_output_bytes']==0 if phase=='before-output' else values['future_output_bytes']<OUTPUT_BOUND)


def output_phase(phase):
    need(phase in PHASES, 'known execution resource phase required')
    prior.original.no_symlinks(OUT)
    if phase=='before-output': need(not os.path.lexists(OUT), 'output already exists before preparation')
    else: need(OUT.is_dir(), 'prepared output directory required')


def source_inventory(extra_sources):
    folder=ROOT/'validation/axial_material'
    expected={folder/name for name in EXPECTED_NAMES}
    paths=set(extra_sources)
    paths.update(p for p in expected if os.path.lexists(p))
    paths.update(folder.glob('*a1b2a3_equation_execution*.py'))
    sources,old_missing=prior.source_inventory(paths)
    missing=sorted(set(old_missing)|{str(p) for p in expected if not os.path.lexists(p)})
    return sources,missing


def collect_evidence(check=lambda:None, *, extra_sources=(), phase='before-output',
                     fresh_cap_bytes=CAPS['fresh_cap_bytes'], source_cap_bytes=CAPS['source_cap_bytes']):
    """Complete boundary scan; caller owns the shared 300 s / 512 MiB budget.

The frozen read-only PLAN remains unchanged. Its resource authorization is
checked here; the new execution authorization and one-shot claim remain a
separate mandatory responsibility of the executor.
"""
    check(); exact_caps(fresh_cap_bytes,source_cap_bytes); output_phase(phase)
    prior.original.no_symlinks(EXECUTION)
    plan,plan_pin=prior.original.document(PLAN,check,sha=PLAN_SHA)
    host,host_pin=prior.original.document(HOST_REPORT,check,sha=HOST_SHA)
    need(host['status']=='PASS_READONLY_HOST_ADMISSION' and host['read_only_host_admitted'] is True and
         host['authorization_checked'] is True and host['execution_admitted'] is False and
         host['plan_pin']==plan_pin and plan['resource_caps']==CAPS, 'frozen same-round read-only resource basis required')
    auth,auth_pin=prior.original.document(plan['authorization_pin']['path'],check,expected=plan['authorization_pin'])
    need(auth_pin==plan['authorization_pin'] and auth_pin['path']==str(CONTROL/'RESOURCE_AUTHORIZATION.json.gz') and
         auth['scope']==str(CONTROL) and auth['approved_caps']==CAPS and
         auth['unchanged_limits']==plan['limits'] and auth['transport_authorized'] is False,
         'same-round resource authorization changed')
    saved=host['resource_report']; inherited=saved['new_source_pins']
    need(len(inherited)==34 and len(saved['root_paths'])==162, 'entire admitted source/root scope required')
    extra_sources=tuple(Path(p) for p in extra_sources)
    sources,missing=source_inventory((*extra_sources,*map(Path,inherited)))
    pins={str(p):prior.original.read_pin(p,check,materialize=False)[1] for p in sources}
    need(all(pins[p]==pin for p,pin in inherited.items()), 'frozen previously admitted source changed')
    added=(*prior.EQUATION_ROOTS,CONTROL)
    outside,inside=prior.partition_sources(sources,added,(prior.equation.CONTROL,CONTROL))
    baseline=prior.original.collect_evidence(check,extra_sources=outside,
        fresh_cap_bytes=fresh_cap_bytes,source_cap_bytes=source_cap_bytes)
    need(baseline['root_paths']==saved['original_collector']['root_paths'], 'original 155 resource roots changed')
    roots=prior.original.unique_roots([*baseline['root_paths'],*added])
    need(list(map(str,roots))==saved['root_paths'], 'entire 162-root accounting scope changed')
    allowed=[prior.equation.EXPORT,prior.equation.BUILD]+([OUT] if phase=='before-output' else [])
    scans={str(p):prior.original.scan([p],check,allowed_missing=allowed) for p in added}
    need(scans[str(OUT)]['ignored_symlinks']==0 and scans[str(CONTROL)]['ignored_symlinks']==0,
         'linked output/control object cannot be omitted from accounting')
    need(scans[str(CONTROL)]['bytes']<CONTROL_BOUND, 'complete control directory 2 MiB cap')
    values=extend_ledger(baseline['values'],
        equation_root_bytes=sum(scans[str(p)]['bytes'] for p in prior.EQUATION_ROOTS),
        equation_control_bytes=scans[str(prior.equation.CONTROL)]['bytes'],
        admission_control_bytes=scans[str(CONTROL)]['bytes'], output_bytes=scans[str(OUT)]['bytes'],
        inside_source_bytes=sum(pins[str(p)]['size_bytes'] for p in inside))
    gates=gates_for(values,phase,fresh_cap_bytes=fresh_cap_bytes,source_cap_bytes=source_cap_bytes)
    for path,pin in pins.items():
        need(prior.original.read_pin(path,check,materialize=False)[1]==pin,'execution resource source changed')
    final_sources,final_missing=source_inventory((*extra_sources,*map(Path,inherited)))
    need(final_sources==sources and final_missing==missing,'execution source inventory changed')
    for path,expected in scans.items():
        need(prior.original.scan([path],check,allowed_missing=allowed)==expected,'resource boundary tree changed')
    for pin in (plan_pin,host_pin,auth_pin):
        need(prior.original.read_pin(pin['path'],check,materialize=False)[1]==pin,'admission anchor changed')
    output_phase(phase); check()
    pending=sorted(set(missing)|set(baseline['pending_expected_source_paths']))
    return dict(schema='A1B2A3_EQUATION_EXECUTION_RESOURCE_AUDIT_V1',status='MEASURED_NOT_ADMITTED',phase=phase,
        policy=dict(charged_root_count=162,original_roots=155,**CAPS,host_seconds=300,rss_bytes=512*2**20,
            threads=1,axial_wall_cpu_seconds=20,attempts=1,retries=0,output_bytes=OUTPUT_BOUND,
            control_bytes=CONTROL_BOUND,log_bytes=32*2**20,
            original_unconditional_reserves_retained=True,equation_output_actual_plus_remaining_bytes=OUTPUT_BOUND,
            complete_control_actual_plus_remaining_bytes=CONTROL_BOUND,
            same_round_formal_resource_authorization_verified=True,new_execution_authorization_verified=False,
            inherited_readonly_plan_does_not_authorize_execution=True,
            execution_added_output_reserve_bytes=0,execution_added_control_reserve_bytes=0,
            temporary_build_paths_required=False,path_occurrences_not_content_or_inode_deduplicated=True),
        root_paths=list(map(str,roots)),scans=scans,values=values,gates=gates,
        budget_blocks=sorted(k for k,v in gates.items() if not v),
        implementation_source_inventory_complete=not pending,pending_expected_source_paths=pending,
        new_source_pins=pins,expected_execution_sources=[str(ROOT/'validation/axial_material'/n) for n in EXPECTED_NAMES],
        inherited_source_paths=sorted(inherited),additional_external_source_paths=list(map(str,outside)),
        additional_inside_root_source_paths=list(map(str,inside)),original_collector=baseline,
        filesystem_free_bytes=baseline['scans']['filesystem']['free_bytes'],
        baseline_open_unlinked_bytes=baseline['open_unlinked_bytes'],open_unlinked_scope='collector_process_only_at_full_boundary',
        evidence_pins=dict(readonly_plan=plan_pin,readonly_host=host_pin,resource_authorization=auth_pin),
        execution_admitted=False,native_started=False)


def light_usage(full_report, *, output_bytes, control_bytes, filesystem_free_bytes,
                open_unlinked_bytes, log_bytes):
    """Current own envelopes/FD/free observations; no cached history live claim."""
    need(full_report['schema']=='A1B2A3_EQUATION_EXECUTION_RESOURCE_AUDIT_V1', 'full execution boundary required')
    for name,value in (('output_bytes',output_bytes),('control_bytes',control_bytes),
        ('filesystem_free_bytes',filesystem_free_bytes),('open_unlinked_bytes',open_unlinked_bytes),('log_bytes',log_bytes)):
        integer(value,name)
    old=full_report['values']; value=dict(old)
    output_growth=output_bytes-old['future_output_bytes']
    control_growth=control_bytes-old['admission_control_current_bytes']
    unlinked_growth=open_unlinked_bytes-full_report['baseline_open_unlinked_bytes']
    value.update(future_output_bytes=output_bytes,admission_control_current_bytes=control_bytes,
        equation_output_remaining_bytes=OUTPUT_BOUND-output_bytes,
        admission_control_remaining_bytes=CONTROL_BOUND-control_bytes,
        projected_fresh_bytes=old['projected_fresh_bytes']+unlinked_growth,
        projected_free_after_reserves_bytes=old['projected_free_after_reserves_bytes']+
            filesystem_free_bytes-full_report['filesystem_free_bytes']+output_growth+control_growth)
    gates=gates_for(value,'output-present')
    gates.update(control=control_bytes<CONTROL_BOUND,log=log_bytes<32*2**20)
    return dict(mode='LIVE_OWN_OUTPUT_CONTROL_FD_AND_FREE_ONLY',values=value,gates=gates,
        open_unlinked_bytes=open_unlinked_bytes,log_bytes=log_bytes,
        output_growth_since_full_bytes=output_growth,control_growth_since_full_bytes=control_growth,
        historical_roots_rescanned=False,source_pins_checked_here=False,execution_admitted=False)


# Darwin public ABI from the installed SDK sys/proc_info.h. No executable helper
# or cross-process descriptor duplication is involved. Loading is lazy.
class BSDInfo(ctypes.Structure):
    _fields_=[(n,ctypes.c_uint32) for n in ('flags','status','xstatus','pid','ppid','uid','gid','ruid','rgid','svuid','svgid','rfu')]+[
        ('comm',ctypes.c_char*16),('name',ctypes.c_char*32)]+[(n,ctypes.c_uint32) for n in ('nfiles','pgid','pjobc','tdev','tpgid')]+[
        ('nice',ctypes.c_int32),('start_sec',ctypes.c_uint64),('start_usec',ctypes.c_uint64)]


class FDInfo(ctypes.Structure):
    _fields_=[('fd',ctypes.c_int32),('kind',ctypes.c_uint32)]


class VStat(ctypes.Structure):
    _fields_=[('dev',ctypes.c_uint32),('mode',ctypes.c_uint16),('nlink',ctypes.c_uint16),('ino',ctypes.c_uint64),
        ('uid',ctypes.c_uint32),('gid',ctypes.c_uint32)]+[(n,ctypes.c_int64) for n in
        ('atime','atimensec','mtime','mtimensec','ctime','ctimensec','birthtime','birthtimensec','size','blocks')]+[
        ('blksize',ctypes.c_int32),('flags',ctypes.c_uint32),('gen',ctypes.c_uint32),('rdev',ctypes.c_uint32),('qspare',ctypes.c_int64*2)]


class VNodeFD(ctypes.Structure):
    _fields_=[('openflags',ctypes.c_uint32),('status',ctypes.c_uint32),('offset',ctypes.c_int64),
        ('filetype',ctypes.c_int32),('guardflags',ctypes.c_uint32),('vstat',VStat),
        ('vtype',ctypes.c_int32),('pad',ctypes.c_int32),('fsid',ctypes.c_int32*2)]


_LIBPROC=None


def libproc():
    global _LIBPROC
    need(sys.platform=='darwin','Darwin libproc required for owned descriptor accounting')
    need((ctypes.sizeof(BSDInfo),ctypes.sizeof(FDInfo),ctypes.sizeof(VStat),ctypes.sizeof(VNodeFD))==(136,8,136,176),
         'unexpected Darwin process/fd ABI')
    if _LIBPROC is None:
        _LIBPROC=ctypes.CDLL('/usr/lib/libproc.dylib',use_errno=True)
        _LIBPROC.proc_pidinfo.argtypes=(ctypes.c_int,ctypes.c_int,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_int)
        _LIBPROC.proc_pidinfo.restype=ctypes.c_int
        _LIBPROC.proc_pidfdinfo.argtypes=(ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_void_p,ctypes.c_int)
        _LIBPROC.proc_pidfdinfo.restype=ctypes.c_int
    return _LIBPROC


def _process(lib,pid):
    data=BSDInfo(); ctypes.set_errno(0)
    got=lib.proc_pidinfo(pid,3,0,ctypes.byref(data),ctypes.sizeof(data))
    need(got==ctypes.sizeof(data) and data.pid==pid,'owned PID identity unavailable: '+str(pid))
    need(data.uid==os.geteuid() and data.ruid==os.getuid(),'owned PID UID mismatch')
    return (int(data.pid),int(data.ppid),int(data.uid),int(data.ruid),int(data.start_sec),int(data.start_usec))


def _fds(lib,pid):
    data=(FDInfo*4096)(); ctypes.set_errno(0)
    got=lib.proc_pidinfo(pid,1,0,data,ctypes.sizeof(data)); error=ctypes.get_errno()
    need(got>=0 and got<ctypes.sizeof(data) and got%ctypes.sizeof(FDInfo)==0 and (got>0 or error==0),
         'complete owned FD table unavailable: '+str(pid))
    rows=[(int(row.fd),int(row.kind)) for row in data[:got//ctypes.sizeof(FDInfo)]]
    need(all(fd>=0 for fd,kind in rows) and len({fd for fd,kind in rows})==len(rows),'malformed FD table')
    return sorted(rows)


def owned_open_unlinked(pids,check):
    """Sample every caller-owned PID; unavailable PIDs/permissions never mean 0.

The caller must authenticate ownership/lineage. Same UID and start identities
are checked here. Up to three bounded FD-table observations handle normal
open/close activity; an unstable table fails closed. Shared unlinked inodes are
charged once at their largest observed size, matching original self-FD rules.
"""
    pids=tuple(pids)
    need(pids and len(pids)<=64 and all(type(pid) is int and pid>0 for pid in pids) and
         len(set(pids))==len(pids),'explicit unique owned PID set required')
    need(callable(check),'shared budget checkpoint required')
    lib=libproc(); files={}; processes={}; regular=0
    for pid in sorted(pids):
        check(); before=_process(lib,pid); stable=False
        for observation in range(3):
            check(); rows=_fds(lib,pid); vanished=set()
            for fd,kind in rows:
                if kind!=1: continue
                check(); data=VNodeFD(); ctypes.set_errno(0)
                got=lib.proc_pidfdinfo(pid,fd,1,ctypes.byref(data),ctypes.sizeof(data)); error=ctypes.get_errno()
                if got!=ctypes.sizeof(data):
                    need(got<=0 and error==errno.EBADF,'owned vnode descriptor unavailable')
                    vanished.add(fd); continue
                value=data.vstat
                if stat.S_ISREG(value.mode):
                    regular+=1; need(value.size>=0,'negative regular file size')
                    if value.nlink==0:
                        key=(int(value.dev),int(value.ino)); files[key]=max(files.get(key,0),int(value.size))
            after=_fds(lib,pid)
            need(_process(lib,pid)==before,'owned PID identity changed during FD scan')
            if rows==after and not vanished: stable=True; break
            # A closed descriptor number may already name a different open
            # file. Rescan instead of treating normal reuse as permission or
            # accounting success; every vnode must be readable on a stable
            # final observation, otherwise the bounded loop refuses.
        need(stable,'owned FD table did not stabilize within bounded observation')
        processes[str(pid)]=list(before)
    check()
    return dict(bytes=sum(files.values()),files=len(files),pids=list(sorted(pids)),process_identities=processes,
        unlinked=[dict(device=key[0],inode=key[1],bytes=size) for key,size in sorted(files.items())],
        regular_fd_observations=regular,permission_verified=True,ownership_verified_by_caller_required=True,
        observation_is_not_atomic=True,native_process_started=False)
