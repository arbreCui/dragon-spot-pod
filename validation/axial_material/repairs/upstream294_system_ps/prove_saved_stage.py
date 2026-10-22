"""Read-only forensic proof plus an explicitly OFFLINE adapted stage check.

No launch, exec, probe, child, output file or execution claim is created. The
only identity fixture is the historical claim PID supplied to the pure claim
validator; it is explicitly not asserted to be this auditor's real parent.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback

ROOT=Path(__file__).resolve().parents[4]
T=Path(__file__).resolve().parent
C=ROOT/'validation/artifacts/a1b2a3-axial-upstream294-permission-plan-20261023'
O=ROOT/'validation/artifacts/a1b2a3-axial-upstream294-permission-test-20261023'
if sys.flags.optimize:
    raise RuntimeError('offline proof requires ordinary assertions; do not use -O')
def banned(*args,**kwargs):raise AssertionError('NO_PROCESS_OR_NATIVE_ALLOWED')
subprocess.Popen=banned
for name in ('system','execve','execv','execvp','execvpe','execl','execlp','execlpe','posix_spawn','posix_spawnp','fork'):
    if hasattr(os,name):setattr(os,name,banned)
sys.path.insert(0,str(ROOT/'validation/axial_material'))
import a1b2a3_axial_upstream294_permission_fd as original
import contract as candidate
import candidate_sources


def fullpin(path):
    p=Path(path);before=p.lstat();raw=p.read_bytes();after=p.lstat()
    assert original.identity(before)==original.identity(after)
    return dict(path=str(p),identity=original.identity(after),size_bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def run():
    plan=json.loads((C/'PLAN.json').read_text())
    result=json.loads((O/'RESULT.json').read_text())
    claim=json.loads((O/'EXECUTION_CLAIM.json').read_text())
    protected=[C/'PLAN.json',O/'RESULT.json',O/'EXECUTION_CLAIM.json',O/'context/axial.FD_manifest.json',
               Path(original.__file__),ROOT/'validation/axial_material/a1b2a3_axial_upstream294_permission.py',
               ROOT/'validation/axial_material/test_a1b2a3_axial_upstream294_permission.py']
    before=[fullpin(x) for x in protected]
    report=dict(schema='UPSTREAM294_PERMISSION_ROOT_OWNED_TOOL_REPAIR_PROOF_V1',
        scientific_success=False,native_started=False,execution_authorized=False,
        process_creation_banned_before_project_imports=True,
        sealed_input_pins=before,actual_uid=os.getuid(),actual_parent_pid=os.getppid(),
        old_result_status=result['status'],old_log=(O/'context/axial.log').read_text(),
        old_probe_status=result['rss_permission_preflight']['status'])
    info=os.lstat('/bin/ps')
    report['actual_system_ps']=dict(uid=info.st_uid,gid=info.st_gid,mode=oct(info.st_mode),nlink=info.st_nlink,
                                  pin=plan['support_pins']['rss_ps'])
    try:original.verify(plan['support_pins']['rss_ps'])
    except original.FDRefusal as error:
        assert str(error)=='OWNED_REGULAR_FILE_REQUIRED'
        report['original_reproduced_failure']=dict(reason=str(error),traceback=traceback.format_exc())
    else:raise AssertionError('original verifier unexpectedly accepted root-owned ps')
    report['non_owned_support']=[dict(role=role,path=pin['path'],uid=os.lstat(pin['path']).st_uid)
        for role,pin in plan['support_pins'].items() if os.lstat(pin['path']).st_uid!=os.getuid()]
    assert [x['role'] for x in report['non_owned_support']]==['rss_ps']
    for pin in plan['source_pins'].values():original.verify(pin)
    for role,pin in plan['support_pins'].items():candidate.verify_support(role,pin)
    for pin in plan['source_pins'].values():original.check_current(pin)
    for role,pin in plan['support_pins'].items():candidate.check_support(role,pin)
    report['actual_support_full_sha_and_last_current7_pass']=True
    report['support_count']=len(plan['support_pins'])
    # Candidate keeps the entire original validate_stage; only the support-role
    # dispatch is fixed. The offline parent argument is explicit in this report.
    generated=candidate_sources.sources()
    tree=ast.parse(generated['fd'])
    fn=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='validate_stage')
    replacements=0
    for node in ast.walk(fn):
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='validate_claim':
            for keyword in node.keywords:
                if keyword.arg=='parent_pid':
                    assert ast.unparse(keyword.value)=='os.getppid()'
                    keyword.value=ast.Constant(claim['PID']);replacements+=1
    assert replacements==1
    namespace=dict(vars(original))
    namespace.update(verify_support=candidate.verify_support,check_support=candidate.check_support)
    adapted=ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[]))
    exec(compile(adapted,'<OFFLINE_PERMISSION_STAGE_SYSTEM_TOOL_REPAIR>','exec'),namespace)
    # Exact launch environment fields are local process configuration only.
    # No child or exec is allowed by the process ban above.
    for key,value in original.ENVIRONMENT.items():os.environ[key]=value
    manifest,checked_plan,bindings=namespace['validate_stage'](fullpin(O/'context/axial.FD_manifest.json'))
    assert original.same(checked_plan,plan)
    report['offline_stage_validation']=dict(status='PASS_OFFLINE_ADAPTED_STAGE_VALIDATION',
        mathematical_admission_changed=False,support_dispatch_fixed=True,
        parent_identity_fixture=claim['PID'],actual_parent_pid=os.getppid(),
        actual_parent_identity_asserted=False,launch_invoked=False,
        substitutions=['role-specific system-ps support verification','historical claim PID as explicit offline parent fixture'],
        all_other_original_stage_gates_evaluated=True,manifest_pin=fullpin(O/'context/axial.FD_manifest.json'))
    assert [fullpin(x) for x in protected]==before
    assert not (O/'context/axial.FD_before_exec.json').exists()
    assert not (O/'context/ax_current.xsm').exists()
    report.update(status='PASS_READONLY_REPRODUCTION_AND_UNAPPLIED_REPAIR',sealed_inputs_unchanged=True,
                  candidate_helper_pin=fullpin(T/'contract.py'),
                  candidate_generator_pin=fullpin(T/'candidate_sources.py'),
                  unapplied_patch_pin=fullpin(T/'UNAPPLIED.patch'),
                  candidate_fd_source_sha256=hashlib.sha256(generated['fd'].encode()).hexdigest(),
                  candidate_host_source_sha256=hashlib.sha256(generated['host'].encode()).hexdigest(),
                  candidate_generated_in_memory_only=True)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--report',required=True)
    args=parser.parse_args()
    destination=Path(args.report)
    temporary_root=Path('/private/tmp')
    assert destination.is_absolute() and '..' not in destination.parts
    assert destination.is_relative_to(temporary_root) and destination.suffix=='.json'
    assert not any(x.is_symlink() for x in (destination,*destination.parents))
    assert not os.path.lexists(destination), 'report must be new; never overwrite historical proof'
    assert destination.parent.is_dir()
    report=run()
    with os.fdopen(os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'w') as f:
        json.dump(report,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps(dict(status=report['status'],report_pin=fullpin(destination),native_started=False)))
