from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import argparse, contextlib, hashlib, importlib.util, json, math, os, stat, struct, sys, time
ROOT=Path(__file__).resolve().parents[3];start=time.monotonic()
cli=argparse.ArgumentParser(description='Read-only PACK/RCON header semantic check; no native execution',allow_abbrev=False)
cli.add_argument('--output',type=Path,required=True,help='A new report path; existing files are never overwritten')
OUT=cli.parse_args().output
FACTS=Path(__file__).with_name('input_hash_observations.json')
raw=FACTS.read_bytes();assert hashlib.sha256(raw).hexdigest()=='5249cfa8a4bed38c2d9c0977411345dbeebff2970bda0747f7669d3d7f8f2be4'
facts=json.loads(raw);roles={x['role']:x for x in facts['direct_roles']}
PLAN=Path(facts['original_plan_path']);plan=json.loads(PLAN.read_text())
def current(old):
 prefix='${SPOT_ROOT}/'
 assert old.startswith(prefix)
 return ROOT/old[len(prefix):]
def need(condition,message):
 if not condition:raise RuntimeError(message)
def ident(s):return[s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def prior_current(role):
 row=roles[role];path=Path(row['current_path'])
 need(row['sha256_matches'] and row['identity_stable'] and row['current_sha256']==row['historical_pin']['sha256'],'prior complete SHA observation')
 need(ident(path.lstat())==row['current_identity'],'current7 differs from complete SHA observation: '+role)
 return path
proof_roles=['PACK_full_pin','plane1_RCON','plane2_RCON','plane3_RCON']
for role in proof_roles:prior_current(role)
small={}
for role in ('PACK_Root_report_pin','PACK_Root_tools_pin','PACK_actual_post_pin','PACK_actual_post_tools_pin'):
 path=prior_current(role);body=path.read_bytes();need(hashlib.sha256(body).hexdigest()==roles[role]['historical_pin']['sha256'],'small historical report SHA');small[role]=json.loads(body)
r=small['PACK_Root_report_pin'];post=small['PACK_actual_post_pin']
need(plan['PACK_full_pin']==r['actual_complete_PACK_pin']==post['actual_complete_PACK_pin'],'PACK old pin relationship')
need(plan['ordered_three_plane_RCON_pins']==r['actual_ordered_three_RCON_pins']==post['actual_ordered_three_RCON_pins'],'RCON old pin relationship')
need(post['actual_Host_report_pin']==plan['PACK_Root_report_pin'] and post['actual_Root_tools_pin']==plan['PACK_Root_tools_pin'],'post report/tool pin relationship')
keys=('actual_independent_complete18_tree_proofs','actual_independent_three_RCON_tree_proofs','actual_independent_strict_plane_case_epoch_type4_keff_proofs')
for key in keys:need(r[key]==post[key],'Root/post scientific proof mismatch')
fields=['TRACK','MICROLIB2','SYSTEM','FLUX','RCONTRACT','BOOT_BIND']
need([(x['plane'],x['field']) for x in post[keys[0]]]==[(p,f) for p in (1,2,3) for f in fields],'ordered complete18 historical proofs')
need([x['plane'] for x in post[keys[1]]]==[1,2,3],'ordered three RCON historical proofs')
need([x['plane'] for x in post[keys[2]]]==[1,2,3],'ordered three strict historical proofs')
# These two modules contain definitions and imports only: no Host or native runner.
sys.path.insert(0,str(ROOT/'validation/axial_material'))
import snapshot_control_preflight as parser
READBACK=ROOT/'validation/axial_material/small_axial_engineering_context_marker_fix/complete_B_engineering_context_readback.UNREADY.py'
spec=importlib.util.spec_from_file_location('current_input_semantic_pure_readback',READBACK);rb=importlib.util.module_from_spec(spec);spec.loader.exec_module(rb)
need(Path(parser.__file__).resolve()==ROOT/'validation/axial_material/snapshot_control_preflight.py','pure parser resolved local source')
def budget():need(time.monotonic()-start<30,'read-only semantic budget exceeded')
rb.READ_CHECK=budget
metrics={}
class Counted(rb.BoundedFDBytes):
 def __init__(self,fd,size,key):super().__init__(fd,size);self.key=key
 def __getitem__(self,key):
  value=super().__getitem__(key);metrics[self.key]['bytes_read']+=len(value);metrics[self.key]['read_calls']+=1;metrics[self.key]['largest_read']=max(metrics[self.key]['largest_read'],len(value));return value
@contextlib.contextmanager
def opened(role):
 path=prior_current(role);before=ident(path.lstat());need(stat.S_ISREG(before[2]) and before[3]==1,'regular single-link input')
 metrics[role]={'bytes_read':0,'read_calls':0,'largest_read':0}
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
 try:
  need(ident(os.fstat(fd))==before,'opened same current7')
  yield parser._XSM(Counted(fd,before[4],role))
 finally:
  try:need(ident(os.fstat(fd))==ident(path.lstat())==before,'stable read-only input current7')
  finally:os.close(fd)
planes=[];rcons=[]
with opened('PACK_full_pin') as a:
 need(set(a.root)==set(fields+['SIGNATURE','LISTDIM']),'exact PACK root inventory')
 rb.chars(a,a.root,'SIGNATURE','L_ARCHIVE');need(rb.scalar(a,a.root,'LISTDIM',1)==3,'PACK LISTDIM3')
 need(all(a.root[name][1:]==(3,10) for name in fields),'all six fields list3')
 for p,row in enumerate(plan['producers'],1):
  route=rb.node(a,a.root,['RCONTRACT',p]);bind=rb.node(a,a.root,['BOOT_BIND',p]);flux=rb.node(a,a.root,['FLUX',p]);seal=rb.node(a,flux,['ROOT64-SEAL']);expected=row['expected_case'].rstrip()
  need(route['CASE-NAME'][1:]==seal['CASE'][1:]==(3,3),'type3 case12');rb.chars(a,route,'CASE-NAME',expected);rb.chars(a,seal,'CASE',expected)
  need(rb.scalar(a,bind,'PLANE',1)==rb.scalar(a,seal,'PLANE',1)==p and rb.scalar(a,bind,'EPOCH',1)==rb.scalar(a,seal,'EPOCH',1)==0,'plane/epoch0 binding')
  de=seal['DIMS'];need(de[1:]==(4,1),'four integer dimensions');dims=struct.unpack('<4i',a.read(de[0],de[1]));need(dims[:2]==(370,14),'370x14')
  native=flux['SPOT-KEFF64'];saved=seal['KEFF64'];mirror=flux['K-EFFECTIVE'];need(native[1:]==saved[1:]==(2,4) and mirror[1:]==(1,2),'keff record types')
  nb=a.read(native[0],native[1]);sb=a.read(saved[0],saved[1]);need(nb==sb,'keff64 seal exact words');keff=struct.unpack('<d',nb)[0];need(math.isfinite(keff) and keff>0 and struct.pack('<f',keff)==a.read(mirror[0],mirror[1]),'keff64 finite and exact32 mirror')
  typed=0
  for owner,name in ((flux,'ROOT-FLUX64'),(flux,'FLUX64'),(seal,'ROOT-REF64')):
   entry=owner[name];need(entry[1:]==(370,10),'370 group list')
   for group in range(370):
    ptr=struct.unpack('<i',a.read(entry[0]+group,1))[0];wrapper=a.directory(ptr);need(set(wrapper)=={'***HANDLE***'} and wrapper['***HANDLE***'][1:]==(28,4),'14-unknown type4 group header');typed+=1
  observed=dict(plane=p,material=row['material'],expected_case=row['expected_case'],epoch=0,groups=370,unknowns=14,verified_full_type4_group_records=typed,native_keff64_raw_bytes=nb.hex(),native64_seal64_equal=True,native32_mirror_equal=True)
  need(observed==post[keys[2]][p-1],'current strict headers/keff differ from historical proof')
  with opened('plane%d_RCON'%p) as b:proof=dict(plane=p,complete_RCON_tree=rb.exact_tree(a,route,b,b.root))
  need(proof==post[keys[1]][p-1],'current RCON small tree differs from historical proof')
  planes.append(observed);rcons.append(proof)
for role in proof_roles:prior_current(role)
report={'schema':'A1B2A3_LOCAL_READONLY_INPUT_SEMANTIC_PREFLIGHT_V1','status':'PASS_CURRENT_AT_REST_HEADERS_AND_RCON_WITH_HISTORICAL_CONTENT_BINDING','created_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'scope':'Historical complete18-tree/strict-plane proofs are unchanged and linked by exact whole-file SHA observed earlier this session with current7 still stable. This pass newly checks current XSM root/case/epoch/dimension/group-type headers, scalar keff bits and all three small RCON trees. It is not a current native readback, a new complete18-tree comparison, a solve, online qualification or physics acceptance.','historical_plan':{'path':str(PLAN),'sha256':hashlib.sha256(PLAN.read_bytes()).hexdigest()},'complete_SHA_observation_source':{'path':str(FACTS),'sha256':hashlib.sha256(raw).hexdigest(),'same_session_reused_without_rehash':True},'current_PACK_and_RCON_SHA_observations':[roles[k] for k in proof_roles],'historical_relationships':{'PACK_original_plan_Root_post_full_pins_equal':True,'RCON_original_plan_Root_post_full_pins_equal':True,'post_Root_report_and_tools_full_pins_equal':True,'Root_and_post_all18_tree_proofs_equal':True,'Root_and_post_three_RCON_proofs_equal':True,'Root_and_post_three_strict_plane_proofs_equal':True},'historical_complete18_tree_proofs':post[keys[0]],'current_strict_plane_headers_and_keff':planes,'current_three_RCON_full_logical_tree_proofs':rcons,'current_bounded_read_metrics':metrics,'current_group_value_arrays_read':False,'current_complete18_tree_recomputed':False,'native_executed':False,'physics_qualified':False,'online_chain_qualified':False,'semantic_observer_source':{'path':str(Path(__file__).resolve()),'sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},'pure_python_sources':[{'path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()} for path in (Path(parser.__file__),READBACK)],'elapsed_seconds':time.monotonic()-start}
with OUT.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print(json.dumps({'output':str(OUT),'status':report['status'],'sha256':hashlib.sha256(OUT.read_bytes()).hexdigest(),'total_current_selective_bytes_read':sum(v['bytes_read'] for v in metrics.values()),'current_type4_group_headers_checked':sum(v['verified_full_type4_group_records'] for v in planes),'elapsed_seconds':report['elapsed_seconds']}))
