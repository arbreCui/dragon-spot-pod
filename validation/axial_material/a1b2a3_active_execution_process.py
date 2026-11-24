"""Active-loop process adapter; native permission remains a separate claim.

The frozen monitor owns independent waitpid/reaping, watcher identities and
complete-tree observations. This adapter adds the new scope and compiled mode;
it does not rewrite historical monitor results or manufacture native success.
"""
from __future__ import annotations

import os
import signal
from pathlib import Path

import a1b2a3_prefix_execution_process as retained
import a1b2a3_active_execution_fd as fd

MODE=fd.MODE
C,OUT,CONTEXT=fd.C,fd.OUT,fd.CONTEXT
RSS_CAP,HOST_SECONDS,NATIVE_SECONDS=retained.RSS_CAP,retained.HOST_SECONDS,retained.NATIVE_SECONDS
Refusal,ProbeRefusal,need=retained.Refusal,retained.ProbeRefusal,retained.need
IMMEDIATE_DEPENDENCY_NAMES=(*retained.IMMEDIATE_DEPENDENCY_NAMES,
    'a1b2a3_prefix_execution_process.py','test_a1b2a3_prefix_execution_process.py',
    'a1b2a3_active_execution_fd.py','test_a1b2a3_active_execution_fd.py')
LIVE_CASES,LIVE_PREFIX=retained.LIVE_CASES,retained.LIVE_PREFIX
FD_LAUNCHER_NAMES=frozenset(('a1b2a3_equation_execution_fd.py',
    'a1b2a3_prefix_execution_fd.py','a1b2a3_prefix_forward_execution_fd.py',
    'a1b2a3_prefix_forward_execution_v2_fd.py','a1b2a3_active_execution_fd.py'))


def _environment(env):
    need(type(env) is dict and fd.exact(env,fd.environment()),
         'exact single-thread first-forward environment required; mode is compiled, not an environment switch')


def _pin_argument(text,expected,*,allow_empty=False):
    need(type(text) is str and len(text)<16*2**10,'bounded JSON pin argument required')
    value=fd.decode(text)
    if allow_empty and value=={}:return value
    need(type(value) is dict and value.get('path')==str(expected) and
         type(value.get('sha256')) is str and len(value['sha256'])==64 and
         all(c in '0123456789abcdef' for c in value['sha256']) and
         type(value.get('size_bytes')) is int and value['size_bytes']>0 and
         type(value.get('identity')) is list and bool(value['identity']),
         'new-scope complete pin argument required')
    return value


def _native_request(argv,cwd,stdin_path,log_path,*,allow_empty_claim):
    need(type(argv) is list and len(argv)==9 and argv[:5]==
         [fd.PYTHON,'-B','-s','-S',str(fd.SELF)] and argv[5]=='--plan-pin' and argv[7]=='--claim-pin',
         'only the new first-forward FD launcher is a native request')
    need(str(cwd)==str(CONTEXT) and stdin_path is None and str(log_path)==str(OUT/'axial.log'),
         'new first-forward context and exclusive axial log required')
    _pin_argument(argv[6],C/'EXECUTION_PLAN.json.gz')
    _pin_argument(argv[8],C/'EXECUTION_CLAIM.json',allow_empty=allow_empty_claim)


def validate_request(argv,cwd,stdin_path,log_path,host_started,wall_cap,
                     checkpoint,env,python_pin,ps_pin,role):
    retained._contract(role,wall_cap);_environment(env)
    need(python_pin.get('path')==fd.PYTHON,'fixed canonical Python required')
    if role=='native_once':
        # Preclaim, read-only admission validates the immutable argv with an
        # empty claim. monitor_bounded forbids that placeholder before launch.
        _native_request(argv,cwd,stdin_path,log_path,allow_empty_claim=True)
    else:
        need(not any(Path(str(x)).name in FD_LAUNCHER_NAMES for x in argv),
             'FD launcher cannot run under a read-only role')
    return retained.validate_request(argv,cwd,stdin_path,log_path,host_started,
        wall_cap,checkpoint,env,python_pin,ps_pin,role)


def monitor_bounded(argv,cwd,stdin_path,log_path,host_started,wall_cap,
                    checkpoint,env,*,python_pin,ps_pin,role):
    validate_request(argv,cwd,stdin_path,log_path,host_started,wall_cap,
                     checkpoint,env,python_pin,ps_pin,role)
    if role=='native_once':_native_request(argv,cwd,stdin_path,log_path,allow_empty_claim=False)
    return retained.monitor_bounded(argv,cwd,stdin_path,log_path,host_started,
        wall_cap,checkpoint,env,python_pin=python_pin,ps_pin=ps_pin,role=role)


def _probe_scope(python_pin,cwd,env):
    _environment(env)
    need(python_pin.get('path')==fd.PYTHON and str(cwd)==str(C),
         'new first-forward control scope and canonical Python required for nontransport probes')


def preflight_probe(python_pin,ps_pin,cwd,host_started,checkpoint,env):
    _probe_scope(python_pin,cwd,env)
    report=dict(retained.preflight_probe(python_pin,ps_pin,cwd,host_started,checkpoint,env),
        shared_host_started_monotonic=host_started,owner_pid=os.getpid())
    validate_preflight(report,host_started=host_started)
    return report


def validate_preflight(report,*,host_started):
    """Recheck the two independent raw recovery observations without processes."""
    need(type(report) is dict and
         report.get('schema')=='SPOT_PREFIX_COMPOUND_PERMISSION_PREFLIGHT_V1' and
         report.get('status')=='PASS_COMPOUND_SAME_HOST_PERMISSION_PREFLIGHT' and
         retained._finite(host_started) and host_started>0 and
         fd.exact(report.get('shared_host_started_monotonic'),host_started),
         'complete successful same-owner preparation permission proof required')
    need(all(report.get(k) is False for k in ('native_started','transport_started',
         'execution_claim_created','native_role_consumed','retry_performed',
         'historical_refusal_reclassified')) and not report.get('reason') and
         retained._finite(report.get('elapsed_seconds')) and
         0<=report['elapsed_seconds']<20,'permission proof cannot execute or retry transport')
    parent=report['parent_recovery_probe'];watcher=report['watcher_permission_probe']
    parent_result=retained._validate_recovery(parent,'readonly_check')
    watcher_result=retained._validate_watcher_probe(watcher)
    need(fd.exact(parent_result,report['parent_recovery_qualification']) and
         fd.exact(watcher_result,report['watcher_permission_qualification']),
         'raw permission observations and their qualifications differ')
    owner=report.get('owner_pid')
    need(type(owner) is int and owner>1 and
         parent['owner_pid']==watcher['owner_pid']==owner,
         'parent and watcher probes must share the preparation owner')
    need(parent['reason']=='WALL_CAP' and parent['wall_cap_seconds']==.35 and
         parent_result['returncode']==-int(signal.SIGKILL) and
         parent['samples']>0 and parent['elapsed_seconds']>=.35 and
         any(e.get('stage')=='cleanup.native_signal' and e.get('operation') in ('killpg','kill') and
             e.get('result')=='SENT' for e in parent['cleanup']['events']),
         'actual parent signal and raw recovery are mandatory')
    need(parent.get('argv')==[fd.PYTHON,'-B','-s','-S','-c',LIVE_PREFIX+'import time; time.sleep(10)'] and
         parent.get('cwd')==str(C) and
         parent.get('log_path')==str(C/('EXECUTION_PROBE_PARENT_KILL_'+str(owner)+'.log')),
         'fixed Python-only preparation probe and current control path required')
    for observed in (parent,watcher):
        start=observed.get('started_monotonic');elapsed=observed.get('elapsed_seconds')
        host_elapsed=observed.get('host_elapsed_seconds')
        need(all(retained._finite(x) for x in (start,elapsed,host_elapsed)) and
             host_started<=start and 0<=elapsed<=host_elapsed<HOST_SECONDS and
             start-host_started+elapsed<=host_elapsed+.01,
             'each probe must use the original shared Host clock')
    need(watcher['started_monotonic']>=parent['started_monotonic']+parent['elapsed_seconds'],
         'independent watcher probe must follow parent cleanup')
    return dict(parent=parent_result,watcher=watcher_result,owner_pid=owner,
        shared_host_started_monotonic=host_started,transport_started=False)


def run_live(python_pin,ps_pin,cwd,host_started,checkpoint,env):
    _probe_scope(python_pin,cwd,env)
    return retained.run_live(python_pin,ps_pin,cwd,host_started,checkpoint,env)


# These pure validators deliberately preserve unknown exit states and original
# refusals. Group absence is never substituted for a missing raw wait status.
validate_closed_monitor=retained.validate_closed_monitor
_validate_recovery=retained._validate_recovery
_validate_watcher_probe=retained._validate_watcher_probe
_raw_child=retained._raw_child
