#!/usr/bin/env python3
"""Owning-gate adapter for the frozen prefix-control source and build recipe.

Only build tools are launched. Complete builds retain their original 300 s
Host envelope; 20 s is the metadata-probe limit, not a new limit on make.
Directory usage is sampled while native build tools run, not a filesystem
quota. Every Python-owned source/candidate write is reserved before mutation.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
import gc
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import shutil
import stat
import subprocess
import sys
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
VALIDATION = ROOT/'validation/axial_material'
sys.path[:0] = [str(HERE), str(VALIDATION)]
import prefix_control_build as frozen
import a1b2a3_prefix_control_validation as ownership

SCHEMA = 'SPOT_PREFIX_CONTROL_BUILD_ADAPTER_V2'
LIMITS = dict(host_seconds=300, rss_bytes=512*2**20, threads=1,
              compilation_jobs=1, metadata_probe_seconds=20,
              transport_wall_cpu_seconds=20, transport_attempts_authorized=0)
TOOLS = ('fc', 'cc', 'make', 'cpp', 'ar', 'otool', 'install_name_tool', 'codesign', 'xcrun')
PREVIOUS_GC = ('--param=ggc-min-expand=5', '--param=ggc-min-heapsize=4096')
COMPILER_GC = ('--param=ggc-min-expand=0', '--param=ggc-min-heapsize=1024')
need, pin, json_bytes = frozen.need, frozen.pin, frozen.json_bytes


def clean_path(value):
    path = Path(value)
    need(path.is_absolute() and '..' not in path.parts, 'canonical absolute path required')
    need(not any(p.is_symlink() for p in (path, *path.parents)), 'symlink path forbidden')
    need(path == path.resolve(strict=False), 'canonical path required')
    return path


def dependency_pins():
    paths = [Path(__file__), HERE/'test_prefix_control_build_v2.py',
             Path(ownership.__file__), frozen.REAPING]
    return {**frozen.dependency_pins(), **{str(p): pin(p) for p in paths}}


def tighter_compiler_argv(label, argv):
    """Only tighten the old recipe's GCC collection thresholds.

    The frozen adapter still determines optimization, floating-point options
    and base debug settings. Exact suffix checks prevent this layer from
    silently accepting missing, duplicate or unknown GC settings.
    """
    result=frozen.legacy().bounded_compiler_argv(label,argv)
    has_gc=lambda value:'--param' in value or 'ggc-' in value
    if label.startswith('base-'):
        positions=[]
        old_tail=' '+' '.join(PREVIOUS_GC)
        new_tail=' '+' '.join(COMPILER_GC)
        for field in ('FFLAGS=','FFLAG77='):
            matching=[i for i,value in enumerate(result) if value.startswith(field)]
            need(len(matching)==1,'unique legacy Fortran GC field required')
            i=matching[0];value=result[i]
            need(value.endswith(old_tail) and not has_gc(value[:-len(old_tail)]),
                 'exact single legacy GC pair required in '+field)
            positions.append(i)
        need([i for i,value in enumerate(result) if has_gc(value)]==sorted(positions),
             'unknown or misplaced base compiler GC settings')
        for i in positions:result[i]=result[i][:-len(old_tail)]+new_tail
    elif label.startswith(('overlay-','compile-')):
        need(result[-2:]==list(PREVIOUS_GC) and not any(has_gc(value) for value in result[:-2]),
             'exact single legacy command GC pair required')
        result[-2:]=COMPILER_GC
    return result


def tool_pin(value):
    """Pin installed executables, including legitimate package-manager links."""
    path=Path(value).resolve(strict=True)
    clean_path(path)
    before=path.stat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink>=1 and os.access(path,os.X_OK),
         'ordinary executable tool required')
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(2**20),b''):digest.update(block)
    after=path.stat()
    identity=lambda s:[s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
    need(identity(before)==identity(after),'build tool changed during hashing')
    return dict(path=str(path),size_bytes=before.st_size,sha256=digest.hexdigest(),identity=identity(before))


def require_gate(gate):
    for name in ('authorize', 'before_write', 'checkpoint', 'finish', 'observe_processes'):
        need(callable(getattr(gate, name, None)), 'owning resource gate missing '+name)


def checked_write(gate, path, data, category, *, exclusive=True):
    path = clean_path(path)
    need(isinstance(data, bytes), 'bytes payload required')
    existing = path.stat().st_size if path.exists() else 0
    need(not exclusive or not path.exists(), 'exclusive output already exists')
    gate.before_write(path, max(0, len(data)-existing), category)
    with path.open('xb' if exclusive else 'wb') as stream:
        stream.write(data)
    gate.checkpoint()


def checked_mkdir(gate, path, category, **kwargs):
    path = clean_path(path)
    gate.before_write(path, 0, category)
    path.mkdir(**kwargs)
    gate.checkpoint()


def checked_copy(gate, source, target, category):
    source, target = clean_path(source), clean_path(target)
    before = pin(source)
    gate.before_write(target, max(0, before['size_bytes']-(target.stat().st_size if target.exists() else 0)), category)
    shutil.copyfile(source, target)
    need(pin(source) == before and pin(target)['sha256'] == before['sha256'], 'copy source/content changed')
    gate.checkpoint()
    return str(target)


def export_source(output, manifest, changed, gate):
    output = clean_path(output)
    frozen.fresh_external(output)
    checked_mkdir(gate, output, 'export')
    for row in manifest['sources']:
        target = output/row['path']
        checked_mkdir(gate, target.parent, 'export', parents=True, exist_ok=True)
        data = changed.get(row['path'])
        if data is None: data = (ROOT/row['path']).read_bytes()
        need(len(data) == row['size_bytes'] and hashlib.sha256(data).hexdigest() == row['sha256'], 'source changed before export')
        if target.exists(): need(target.read_bytes() == data, 'duplicate exported source differs')
        else: checked_write(gate, target, data, 'export_source')
    builder = output/'runtime/a1b2a3/build.py'
    checked_mkdir(gate, builder.parent, 'export', parents=True, exist_ok=True)
    checked_write(gate, builder, frozen.BASE_BUILDER.read_bytes(), 'export_source')
    checked_write(gate, builder.parent/'source_manifest.json', json_bytes(manifest), 'export_source')
    frozen.legacy().base().check_sources(output, builder.parent/'source_manifest.json')
    return builder


def install_write_gate(module, gate, build_root):
    """Wrap only the newly imported recipe module, never global pathlib/shutil."""
    build_root = clean_path(build_root)
    def category(path):
        path = clean_path(path)
        need(path == build_root or path.is_relative_to(build_root), 'recipe write outside build root')
        # The frozen Python recipe only stages source bytes below source/.
        # Include Makefile and all extensionless inputs; native compiler
        # products are accounted by the separate sampled whole-tree gate.
        return 'build_source' if path.is_relative_to(build_root/'source') else 'build'
    class GuardedPath(type(Path())):
        def mkdir(self, mode=0o777, parents=False, exist_ok=False):
            kind = category(self);gate.before_write(Path(self), 0, kind)
            value = super().mkdir(mode=mode, parents=parents, exist_ok=exist_ok)
            gate.checkpoint();return value
        def write_bytes(self, data):
            checked_write(gate, Path(self), bytes(data), category(self), exclusive=False)
            return len(data)
        def write_text(self, data, encoding=None, errors=None, newline=None):
            need(newline in (None, '\n'), 'unexpected recipe text newline conversion')
            raw = data.encode(encoding or 'utf-8', errors or 'strict')
            checked_write(gate, Path(self), raw, category(self), exclusive=False)
            return len(data)
        def chmod(self, mode, *, follow_symlinks=True):
            need(follow_symlinks, 'unexpected symlink chmod')
            gate.before_write(Path(self), 0, category(self))
            value = super().chmod(mode, follow_symlinks=follow_symlinks)
            gate.checkpoint();return value
    module.Path = GuardedPath
    module.ROOT, module.HERE, module.MANIFEST = map(GuardedPath, (module.ROOT, module.HERE, module.MANIFEST))
    module.shutil = SimpleNamespace(which=shutil.which,
        copyfile=lambda src, dst: checked_copy(gate, src, dst, category(dst)))
    return GuardedPath


class CompileRunner(ownership.Runner):
    """Use the independently tested raw reaping implementation without a solver."""
    def __init__(self, build_root, gate, tools, started):
        # Deliberately avoid manufactured Runner.__init__ and its 8 MiB work cap.
        self.work = self.output = clean_path(build_root)
        self.gate = gate;self.started = started;self.deadline = started+300
        self.commands=[];self.history=[];self.peak=0
        self.active=None;self.pending_process=None;self.active_role=None;self.active_row=None
        self.cleanup_deadline=None
        self.gate.reap_owned_for_fd=self.reap_owned_for_fd
        need(type(getattr(gate,'tool_pins',None)) is dict and
             type(getattr(gate,'tool_aliases',None)) is dict, 'authorized tool identities and aliases required')
        self.tool_pins={}
        for role,path in tools.items():
            path=Path(path).absolute();observed=tool_pin(path)
            need(role in gate.tool_pins and observed==gate.tool_pins[role], 'tool differs from resource authorization: '+role)
            need(role in gate.tool_aliases and path==Path(gate.tool_aliases[role]), 'tool invocation alias differs: '+role)
            self.tool_pins[str(path)]=observed

    def reap_owned_for_fd(self,pid):
        """Expose only the exact active direct child's independent raw wait.

        A process can have exited while its PID still exists as an unreaped
        child. Only OwnedChild's terminal wait status proves its descriptors
        closed. RUNNING, ERROR and UNKNOWN remain unavailable observations.
        The owning child and group remain registered for normal closeout.
        """
        child=self.active
        if type(pid) is not int or child is None or pid!=child.pid:return None
        return child.poll('resource_fd_unavailable')

    def close_active(self,stage):
        outcome=super().close_active(stage)
        if self.active is None and self.pending_process is None:self.gate.active_pgid=None
        return outcome

    def check(self, *_):
        need(time.monotonic() < self.deadline-2, '300s preparation Host deadline including cleanup')
        factor = 1 if sys.platform == 'darwin' else 1024
        self.peak=max(self.peak, factor*(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss+
                                      resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss))
        need(self.peak < LIMITS['rss_bytes'], '512MiB conservative complete process RSS cap')
        self.gate.checkpoint()

    def sample(self):
        rows = self.table();owned={os.getpid()}
        while True:
            newer=owned|{pid for pid,ppid,_,_ in rows if ppid in owned}
            if newer==owned:break
            owned=newer
        self.peak=max(self.peak,sum(rss*1024 for pid,_,_,rss in rows if pid in owned))
        self.gate.observe_processes(rows)
        self.check()

    def run_command(self, label, argv, *, cwd, env, timeout=120, data=None, expected=None):
        need(self.active is None and self.pending_process is None, 'previous build child unresolved')
        need(data is None and expected is None, 'runtime stdin/refusal tests forbidden in compile adapter')
        gc.collect()
        requested=list(map(str,argv));command=tighter_compiler_argv(label,argv)
        frozen.runtime_forbidden(command)
        path=Path(command[0]).absolute();need(str(path) in self.tool_pins, 'build command tool not allowlisted')
        need(tool_pin(path)==self.tool_pins[str(path)], 'build tool identity changed before launch')
        cwd=clean_path(cwd);need(cwd==self.work or cwd.is_relative_to(self.work), 'build child cwd escaped')
        need(all(env.get(key)=='1' for key in ownership.THREADS), 'single-thread build environment required')
        need(env.get('TMPDIR')==str(self.work/'tmp'), 'build compiler TMPDIR must be charged')
        self.check()
        wall=min(float(timeout), self.deadline-2-time.monotonic())
        need(wall>0, 'no preparation time remains')
        # Metadata tools retain their historical 20 s cap. The original make
        # recipes use the remaining 300 s Host budget, not transport's 20 s.
        if not label.startswith(('base-', 'overlay-', 'compile-', 'link-')):wall=min(wall,20)
        log=self.work/'logs'/(label+'.log')
        need(not log.exists(), 'exclusive command log required')
        self.gate.before_write(log,0,'build')
        row=dict(label=label,argv=command,original_recipe_argv=requested,cwd=str(cwd),
            returncode=None,raw_status=None,exit_status_observed=False,cleanup=None,
            timed_out=False,timeout_seconds=wall,launch_attempts=0)
        self.commands.append(row);self.active_row=row;self.active_role='compiler'
        self.cleanup_deadline=None;started=time.monotonic();failure=None;child=None;cleanup=None
        child_sigmask=None
        def child_limits():
            if child_sigmask is not None:signal.pthread_sigmask(signal.SIG_SETMASK,child_sigmask)
            cpu=max(1,min(298,int(wall)+1))
            resource.setrlimit(resource.RLIMIT_CPU,(cpu,cpu))
            resource.setrlimit(resource.RLIMIT_CORE,(0,0))
            resource.setrlimit(resource.RLIMIT_FSIZE,(512*2**20,512*2**20))
        with log.open('xb') as stream:
            try:
                with ownership.blocked_alarm() as child_sigmask:
                    row['launch_attempts']=1
                    process=subprocess.Popen(command,cwd=cwd,env=env,stdin=subprocess.DEVNULL,
                        stdout=stream,stderr=subprocess.STDOUT,start_new_session=True,preexec_fn=child_limits)
                    self.pending_process=process;row['pid']=process.pid;self.gate.active_pgid=process.pid
                    try:child=ownership.reaping.OwnedChild(process,'compiler')
                    except BaseException as error:
                        failure=error;row['constructor_error']=ownership.error_record(error)
                        child=self.recover_wrapper(process,'compiler',error)
                    self.active=child
                if failure is not None:raise failure
                need(child.ownership_valid, 'new compiler isolation ownership unavailable')
                while True:
                    observed=child.poll('compiler_monitor')
                    if observed['reaped']:break
                    need(observed['state']=='RUNNING', 'raw compiler status unavailable: '+observed['state'])
                    self.sample()
                    if time.monotonic()-started>=wall:raise TimeoutError('compiler command wall deadline')
                    time.sleep(.05)
            except BaseException as error:failure=failure or error
            finally:
                try:cleanup=self.close_active('compiler_finally')
                except BaseException as error:failure=failure or error;row['closeout_error']=ownership.error_record(error)
                if cleanup is None and row.get('pid') is None and self.pending_process is None and self.active is None:
                    cleanup=dict(cleanup_complete=True,exit_status_observed=False,no_child_created=True)
                    row['cleanup']=cleanup
                if row.get('cleanup_helper_failed') and failure is None:
                    failure=RuntimeError('cleanup helper raised; independently reaped facts retained')
                row.update(seconds=time.monotonic()-started,timed_out=isinstance(failure,TimeoutError),
                    sampled_preparation_process_tree_peak_bytes=self.peak,
                    error=None if failure is None else type(failure).__name__+': '+str(failure))
        row['log']=pin(log)
        if failure is not None:raise failure
        need(cleanup is not None and cleanup['cleanup_complete'], 'compiler cleanup incomplete')
        need(child is not None and child.reaped and child.returncode==0, 'compiler raw exit status is not zero')
        self.check()
        return log.read_text(errors='replace')


def stage(output, destination, control, gate):
    output,destination=clean_path(output),clean_path(destination)
    need(not destination.exists(), 'fresh candidate required')
    report=json.loads((output/'build_report.json').read_bytes())
    manifest,changed,proof=frozen.source_plan(control)
    need(report['status']=='PASS_SOURCE_BUILD_NO_TRANSPORT' and report['transport_executed'] is False,
         'successful compile-only report required')
    need(report['source_manifest']['sha256']==frozen.sha_bytes(json_bytes(manifest)), 'built source manifest differs')
    need(set(report['runtime_files'])==set(frozen.RUNTIME_NAMES), 'complete seven-file runtime closure required')
    checked_mkdir(gate,destination,'candidate')
    for name,row in report['runtime_files'].items():
        source=output/'runtime'/name;need(pin(source)==row, 'built runtime changed before stage')
        target=destination/name
        checked_mkdir(gate,target.parent,'candidate',parents=True,exist_ok=True)
        checked_copy(gate,source,target,'candidate')
        gate.before_write(target,0,'candidate');target.chmod(0o755);gate.checkpoint()
    checked_write(gate,destination/'build_report.json',(output/'build_report.json').read_bytes(),'candidate')
    checked_write(gate,destination/'derived_manifest.json',json_bytes(manifest),'candidate_source')
    for name,data in changed.items():
        target=destination/'derived_sources'/Path(name).name
        checked_mkdir(gate,target.parent,'candidate',exist_ok=True)
        checked_write(gate,target,data,'candidate_source')
    for row in report['commands']:
        need(row['returncode']==0 and row['timed_out'] is False and row.get('error') is None and
             row['exit_status_observed'] is True and row['cleanup']['cleanup_complete'], 'unclosed compilation receipt')
        source=Path(row['log']['path']);need(pin(source)==row['log'], 'command log changed')
        target=destination/'logs'/source.name
        checked_mkdir(gate,target.parent,'candidate',exist_ok=True)
        need(not target.exists(), 'duplicate candidate log')
        checked_copy(gate,source,target,'candidate')
    inventory={str(p.relative_to(destination)):pin(p) for p in sorted(destination.rglob('*')) if p.is_file()}
    candidate=dict(schema=frozen.SCHEMA,status=frozen.STATUS,protocol=frozen.protocol(control),
        qualification=frozen.QUALIFICATION,inventory=inventory,source_derivation=proof,
        provenance_pins=frozen.dependency_pins(),build_report_temporary_paths_are_historical_only=True,
        temporary_build_tree_required=False)
    checked_write(gate,destination/'candidate_manifest.json',json_bytes(candidate),'candidate')
    frozen.validate_candidate(destination)


def run_build(args, *, gate, resource_receipt):
    require_gate(gate)
    need(type(args.jobs) is int and args.jobs==1, 'one compilation job required')
    need(sys.dont_write_bytecode and sys.flags.no_site and sys.flags.no_user_site, 'Python -B -s -S required')
    need(type(getattr(gate,'started',None)) in (int,float) and type(getattr(gate,'deadline',None)) in (int,float)
         and gate.deadline==gate.started+300,'owning gate must carry the original 300s clock')
    started=gate.started;runner=None;failure=None;result=None;main_cleanup=None
    remaining=started+298-time.monotonic()
    need(remaining>0,'owning preparation deadline already exhausted')
    need(signal.getitimer(signal.ITIMER_REAL)==(0.0,0.0), 'owner timer cannot be replaced')
    previous=signal.signal(signal.SIGALRM,lambda *_: (_ for _ in ()).throw(TimeoutError('300s preparation Host deadline')))
    signal.setitimer(signal.ITIMER_REAL,remaining)
    try:
        roots=frozen.validate_paths(args)
        manifest,changed,_=frozen.source_plan(args.control)
        authorized=gate.authorize(args,resource_receipt)
        need(json_bytes(authorized)==json_bytes(manifest), 'owning gate authorized another source plan')
        before=dependency_pins();gate.checkpoint()
        builder=export_source(roots[0],manifest,changed,gate)
        del manifest,changed,authorized
        gc.collect()
        module=frozen.load(builder,'prefix_control_exported_recipe_v2')
        install_write_gate(module,gate,roots[1])
        env=module.clean_environment(roots[1]);fc=module.executable(args.fc)
        env['PATH']=str(fc.parent)+os.pathsep+env.get('PATH','')
        tools={name:module.executable(value,env['PATH'] if name=='ar' else None) for name,value in
            dict(fc=args.fc,cc=args.cc,make='make',cpp=args.cpp,ar='ar',otool='otool',
                 install_name_tool='install_name_tool',codesign='codesign',xcrun='xcrun').items()}
        runner=CompileRunner(roots[1],gate,tools,started)
        class Commands:
            def __init__(self,output,env):self.output,self.env,self.rows=output,env,runner.commands
            def run(self,label,argv,cwd=None,timeout=120,data=None,expected=None):
                return runner.run_command(label,argv,cwd=cwd or self.output,env=self.env,
                                          timeout=timeout,data=data,expected=expected)
        module.Commands=Commands
        runner.sample()
        code=module.build(argparse.Namespace(output=str(roots[1]),fc=args.fc,cc=args.cc,cpp=args.cpp,jobs=1))
        need(code==0,'full compilation failed')
        need(before==dependency_pins(),'build adapter dependency changed')
        stage(roots[1],roots[2],args.control,gate)
        runner.check()
        result=dict(schema=SCHEMA,status=frozen.STATUS,limits=LIMITS,
            candidate_manifest=pin(roots[2]/'candidate_manifest.json'),source_pins=before,
            commands=runner.commands,qualification=frozen.QUALIFICATION)
    except BaseException as error:failure=error
    finally:
        with ownership.blocked_alarm():
            try:
                if runner is not None:
                    main_cleanup=runner.close_active('build_main_finally')
                    if main_cleanup is not None and not main_cleanup['cleanup_complete']:
                        failure=failure or RuntimeError('final independent compiler closeout incomplete')
            except BaseException as error:failure=failure or error
            finally:
                signal.setitimer(signal.ITIMER_REAL,0)
                if signal.SIGALRM in signal.sigpending():
                    signal.sigwait({signal.SIGALRM});failure=failure or TimeoutError('deadline during protected cleanup')
                signal.signal(signal.SIGALRM,previous)
    if time.monotonic()-started>=300:failure=failure or TimeoutError('300s full preparation deadline exceeded')
    result=result or dict(schema=SCHEMA,status='FAIL_BUILD_RETAINED_NO_TRANSPORT',limits=LIMITS,
        qualification=frozen.QUALIFICATION,commands=[] if runner is None else runner.commands)
    result.update(elapsed_seconds=time.monotonic()-started,
        peak_process_tree_bytes=0 if runner is None else runner.peak,
        cleanup_history=[] if runner is None else runner.history,main_finally_cleanup=main_cleanup,
        active_child_unresolved=runner is not None and (runner.active is not None or runner.pending_process is not None),
        failure=None if failure is None else ownership.error_record(failure))
    if failure is not None:result['status']='FAIL_BUILD_RETAINED_NO_TRANSPORT'
    gate.finish(result)
    if failure is not None:raise failure
    return result
