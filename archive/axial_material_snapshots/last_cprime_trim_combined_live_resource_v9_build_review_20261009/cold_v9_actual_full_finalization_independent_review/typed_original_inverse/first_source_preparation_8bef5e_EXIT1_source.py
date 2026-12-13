from pathlib import Path
import ast,hashlib,json,os,stat,struct
O=Path('/private/tmp/axmat_v9_cold_actual_finalization_postterminal_scope_20261009');A=Path('${SPOT_ROOT}/validation/artifacts');V=Path('${SPOT_ROOT}/validation/axial_material')
S=A/'axial-material-qualified-AB-historical-input-owned-specs-physical-cache-memory-dedup-last-cprime-trim-file-snapshot-admission-scipy-env-physical-basis-own-pid-peak-v9-20261009'
W=A/'axial-material-production-qualified-AB-historical-input-owned-specs-physical-cache-memory-dedup-last-cprime-trim-file-snapshot-scipy-env-physical-basis-own-pid-peak-v9-20261009'
T=A/'axial-material-qualified-AB-historical-input-owned-specs-physical-cache-memory-dedup-last-cprime-trim-file-snapshot-terminal-scipy-env-physical-basis-own-pid-peak-v9-20261009'
CT=A/'axial-material-qualified-AB-historical-input-owned-specs-physical-cache-memory-dedup-last-cprime-trim-file-snapshot-own-rss-terminal-scipy-env-physical-basis-own-pid-peak-v9-20261009'
F=V/'prepare_historical_input_owned_specs_physical_last_cprime_trim_file_snapshot_cold_AAA_scipy_env_physical_basis_own_pid_peak.py';PREPLAN=Path('/private/tmp/axmat-v9-cold-root-actual-execution-20261009/finalization_original_launch_and_source_derived_handoff.json')
R9=V/'last_cprime_trim_combined_live_resource_v9_build_review_20261009';keys=('dev','ino','mode','size','mtime_ns','ctime_ns','nlink');pins={}
known={F:'59d0c9b0f0a3b9ca6764f628ade537ec9b09eaa6edfe69e734994a7323adbfc8',W/'prepared.json':'35f8100a753b149b6b100b8bc7154ca1b09f488a464a5068e0ffb826877d6ec7',W/'own_rss_binding.json':'4e8de93043fa08ac0c6e1f1702b69606a6bf0b155c30007c356ec4837919c930',W/'binding_controls/seal.json':'339f8385c45e4a196dba39cc4c6bf0753acbdc13953179456630bc6735a9f746',CT/'terminal_return.json':'04f61e9377d468730ffd06cd3b511240d48ee881c5177b548c3b86e754c1747e',T/'declaration_terminal_return.json':'d0ba07a475355ec69aefc933cdbde49ab88b71b689d6b8e8c796b18ad44cd73c',S/'declaration.json':'6d937be82fb66c21f110241bd2658a37b793bdaf098e19b7bb50b596c9cad00c',W/'runtime/production_runner.py':'67ae4ae465013fd7c7bd5ccb07c9d06c9b7e88dba9ba8481c7e4a506f15147bf',W/'runtime/combined_cold_own_rss_host.py':'dd2fad02343cb8ae9d4a4df428ddaf00885d6204d00cf8a2bdd5ac48e00ecaf7',W/'runtime/combined_cold_own_rss_controls.py':'d4da69dbf099f8527e50d837c27ec9fc94aa105e37530ccfe8c11d68a7767393'}
def sid(p):
 s=p.lstat();return [getattr(s,'st_'+k) for k in keys]
def read(p,w=None):
 before=sid(p);b=p.read_bytes();h=hashlib.sha256(b).hexdigest();assert sid(p)==before and (w is None or h==w),(str(p),h);pins[str(p)]=h;return b
for p,h in known.items():read(p,h)
oldbytes=read(W/'prepared.json');old=json.loads(oldbytes);assert 'own_child_supervision' not in old and old['classification']=='PREPARED_NO_TRANSPORT';assert (json.dumps(old,indent=2,allow_nan=False)+'\n').encode()==oldbytes
def typed(v):
 if v is None:return ['None']
 if type(v)is bool:return ['bool',v]
 if type(v)is int:return ['int',str(v)]
 if type(v)is float:return ['float64',struct.pack('!d',v).hex()]
 if type(v)is str:return ['str',v]
 if type(v)is list:return ['list',[typed(x) for x in v]]
 if type(v)is dict:return ['dict_ordered',[[typed(k),typed(x)] for k,x in v.items()]]
 raise ValueError('metadata type')
td=hashlib.sha256(json.dumps(typed(old),ensure_ascii=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
pre=json.loads(read(PREPLAN));assert pre['actual_finalization_tool'] is None and pre['prepared_cold_sha256'] is None
assert pre['factory']==dict(path=str(F),sha256=known[F]) and pre['actual_controls_terminal']==dict(path=str(CT/'terminal_return.json'),sha256=known[CT/'terminal_return.json'])
source=F.read_text();tree=ast.parse(source);fn={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)};lines=source.splitlines(keepends=True);spans={}
for name in ('write_new','normal_factory_command','final_cold_info','finalize_cold_in_clean_process','finalize_cold','cold_launch_in_clean_process','cold_terminal_admission'):
 n=fn[name];body=''.join(lines[n.lineno-1:n.end_lineno]);spans[name]=dict(line=n.lineno,end_line=n.end_lineno,sha256=hashlib.sha256(body.encode()).hexdigest(),source=body)
for name,h in pre['source_sha256s'].items():
 n=fn[name];assert hashlib.sha256(''.join(lines[n.lineno-1:n.end_lineno]).encode()).hexdigest()==h
supervision=dict(binding=dict(path=str(W/'own_rss_binding.json'),sha256=known[W/'own_rss_binding.json']),controls=dict(seal=dict(path=str(W/'binding_controls/seal.json'),sha256=known[W/'binding_controls/seal.json']),terminal_evidence=dict(path=str(CT/'terminal_return.json'),sha256=known[CT/'terminal_return.json'])))
assert not os.path.lexists(W/'prepared_cold.json'), 'Root actual finalize already advanced; do not invent an earlier baseline'
roots=dict(source=str(S),work=str(W),terminal=str(T),control_terminal=str(CT));namespaces={}
for key,root in roots.items():
 files={};dirs=[];links={}
 for folder,ds,ns in os.walk(root,followlinks=False):
  for name in ds+ns:
   p=Path(folder)/name;r=str(p.relative_to(root));s=p.lstat()
   if stat.S_ISREG(s.st_mode):files[r]=sid(p)
   elif stat.S_ISDIR(s.st_mode):dirs.append(r)
   elif stat.S_ISLNK(s.st_mode):links[r]=os.readlink(p)
   else:raise ValueError('unsupported file type')
 namespaces[key]=dict(files=files,directories=sorted(dirs),symlinks=links)
case=json.loads(read(Path(old['case_spec']['path']),old['case_spec']['sha256']));assert case['reference']['active_batches']==250
for name in ('analysis_environment.json','factory_seal.json','source_equivalence.json'):read(S/name)
for q,w in ((Path('/private/tmp/axmat_v9_cold_actual_controls_postterminal_reader_20261009/actual_readonly_REPORT.json'),'58b1d0061948b9d76b9d609114b9c8967b88d1b024f797eb78a2ebb8b12b458a'),(Path('/private/tmp/axmat_v9_cold_actual_controls_postterminal_reader_20261009/actual_readonly_postterminal_tool_receipt.json'),'415514b5ca5c6ff179c708e2f3055ef74bde31fc4fca4b0d0e976d574d6458ab')):read(q,w)
future={k:None for k in ('Root_actual_closed_EXIT0_observed','actual_tool_result','prepared_cold_sha256','finalization_Root_receipt','controls_whole_joint_admission','finalization_stdout_sha256','finalization_stderr_sha256')}
cfg=dict(status='SOURCE_ONLY_FINALIZATION_POSTTERMINAL_UNREADY',roots=roots,work=str(W),terminal=str(T),factory=pre['factory'],declaration_terminal=dict(path=str(T/'declaration_terminal_return.json'),sha256=known[T/'declaration_terminal_return.json']),original_prepared_sha256=known[W/'prepared.json'],original_prepared_typed_order_floatbits_sha256=td,original_namespaces=namespaces,known_files=pins,expected_supervision=supervision,launch_command=pre['launch_command'],source_derived_handoff_command=pre['source_derived_handoff_command'],future_actual=future,future_cold_RUN_tool=None,reader_not_executed=True)
reader=O/'audit_actual_finalization_readonly.py';rt=reader.read_text();ast.parse(rt);compile(rt,str(reader),'exec',dont_inherit=True,optimize=0)
assert not any(isinstance(n,ast.Call) and (isinstance(n.func,ast.Name) and n.func.id in ('exec','eval','__import__') or isinstance(n.func,ast.Attribute) and n.func.attr in ('execve','import_module','Popen','system')) for n in ast.walk(ast.parse(rt)))
def write(name,d):
 p=O/name;assert not p.exists();p.write_text(d if isinstance(d,str) else json.dumps(d,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n');return dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size)
cp=write('finalization_config_SOURCE_ONLY_UNREADY.json',cfg)
ep=write('source_only_scope_and_original_function_spans.json',dict(status='SOURCE_ONLY_FINALIZATION_READER_PREPARED_NOT_EXECUTED',factory=cfg['factory'],original_prepared=dict(path=str(W/'prepared.json'),sha256=known[W/'prepared.json']),whole_original_typed_order_floatbits_sha256=td,source_spans=spans,exact_required_supervision=supervision,root_namespace_baseline_counts={k:dict(regular_files=len(v['files']),directory_paths=len(v['directories']),symlinks=len(v['symlinks'])) for k,v in namespaces.items()},only_allowed_actual_increments={'work':['prepared_cold.json'],'terminal':['finalization.stdout','finalization.stderr','finalization_terminal_return.json'],'source':[],'control_terminal':[]},all_old_regular_seven_fields_exact_required=True,all_directory_paths_and_symlinks_exact_required=True,original_types_order_float64bits_and_serialized_byte_inverse_required=True,original_all_inputs_spec_math_budgets_config_mfiles_runtime_source_env_caps_unchanged=True,legacy_case_spec_active_batches=case['reference']['active_batches'],separate_original92_reference_contract_2000_and_eight_gates_unchanged=True,cli_handoff_prelaunch_TEMPLATE_not_execution=pre,all_future_actual_None=True,reader_AST_compile_only_not_executed=True,no_business_source_modified=True,prepared_cold_or_finalization_actual_not_read=True))
rp=write('REPORT.txt','''Real finalization post-check SOURCE-ONLY scope/reader template preparation complete; reader or business/helper/import/ctor/finalize/native not executed. The original F59d0 finalize 5 args and P14 ordinary-import CLI/handoff are fully referenced per the Root0ab source plan; the original template contains future tool/newpreparedcold None, and the source-derived command is not treated as a syscall trace or as executed.

The existing original prepared35f, binding4e, controlseal339f, CT04f, DTd0 exact absolute paths+SHA fixed. The only expected new metadata is own_child_supervision={binding,controls:{seal,terminal_evidence}}, with descriptor type/key order/paths/values all exact. Deleting this field must make the whole original prepared strictly type/order/list/value/float64-bit identical (full typed-tree traversal, bool/int not mixed, float compared using !d bits), and re-serialization with the original indent2 JSON must fully restore the original prepared bytes 35f. inputs/spec/math/budgets/config/localfiles/runtime/source/env/caps and legacy reference250 all kept; separately the original92 contract 2000active+0101..2100 and the eight gates kept, with no override or credit.

Full SOURCE/WORK/TERM/CT existing regular seven fields and dirs/links path baseline are in config: new WORK only prepared_cold.json, TERM only the three records finalization.stdout/.stderr/_terminal_return.json; all other old regular files strictly identical in seven fields, directory paths/link targets kept, with no false claim that the parent directory mtime of intentionally added files is unchanged. Only after Root's real builtin int0 CLOSED can preparedcold's actual SHA, the full distinct stdout/stderr and the Root finalization receipt (AXMAT_ROOT_ACTUAL_COLD_FINALIZATION_RETURN_V1) be bound; the whole stdout must fully match the original classification/oldnewpins/three False; transport_started still False. futureactual and futurecold all None; the source master cannot be taken as PASS.

The existing controls full-source post-check 58b1/real 4155 kept as known provenance; Root full joint must still actually supply the qualified pin; this template does not repeat the controls business. Read scope is only source/small metadata/existing control reports and identity baselines, no re-read of the 35GB content. All outputs in fixed TMP. A real finalize only forms the cold-run input, does not start the solver, and gives no native512 or AAA accuracy/ABA credit. Original budgets and the 2000 eight gates cannot change.

Exact original function lines/full-text references/expected schema/full root namespace scope in source_only_scope_and_original_function_spans.json; futureconfig and the unexecuted reader source are in the same directory, the real source-preparation tool receipt sealed separately.
''')
res=dict(status='SOURCE_ONLY_FINALIZATION_SCOPE_READER_UNREADY_NOT_EXECUTED',reader=dict(path=str(reader),sha256=hashlib.sha256(reader.read_bytes()).hexdigest(),bytes=reader.stat().st_size),config=cp,scope=ep,report=rp,reader_executed=False,business_executed=False,project_written=False,all_actual_future_None=True)
write('source_preparation_result.json',res);print(json.dumps(res,ensure_ascii=False,sort_keys=True))
