"""First-forward process adapter; native permission remains a separate claim.

The frozen monitor owns independent waitpid/reaping, watcher identities and
complete-tree observations. This adapter adds the new scope and compiled mode;
it does not rewrite historical monitor results or manufacture native success.
"""
from __future__ import annotations

import os
from pathlib import Path

import a1b2a3_prefix_execution_process as retained
import a1b2a3_prefix_forward_execution_v2_fd as fd

MODE=fd.MODE
C,OUT,CONTEXT=fd.C,fd.OUT,fd.CONTEXT
RSS_CAP,HOST_SECONDS,NATIVE_SECONDS=retained.RSS_CAP,retained.HOST_SECONDS,retained.NATIVE_SECONDS
Refusal,ProbeRefusal,need=retained.Refusal,retained.ProbeRefusal,retained.need
IMMEDIATE_DEPENDENCY_NAMES=(*retained.IMMEDIATE_DEPENDENCY_NAMES,
    'a1b2a3_prefix_execution_process.py','test_a1b2a3_prefix_execution_process.py',
    'a1b2a3_prefix_forward_execution_v2_fd.py','test_a1b2a3_prefix_forward_execution_v2_fd.py')
LIVE_CASES,LIVE_PREFIX=retained.LIVE_CASES,retained.LIVE_PREFIX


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
        need(not any(str(x)==str(fd.SELF) or str(x).endswith(('/a1b2a3_prefix_execution_fd.py','/a1b2a3_prefix_forward_execution_fd.py'))
                     for x in argv),'FD launcher cannot run under a read-only role')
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
    return retained.preflight_probe(python_pin,ps_pin,cwd,host_started,checkpoint,env)


def run_live(python_pin,ps_pin,cwd,host_started,checkpoint,env):
    _probe_scope(python_pin,cwd,env)
    return retained.run_live(python_pin,ps_pin,cwd,host_started,checkpoint,env)


# These pure validators deliberately preserve unknown exit states and original
# refusals. Group absence is never substituted for a missing raw wait status.
validate_closed_monitor=retained.validate_closed_monitor
_validate_recovery=retained._validate_recovery
_validate_watcher_probe=retained._validate_watcher_probe
_raw_child=retained._raw_child
