import importlib.util
from pathlib import Path as P
import prefix_forward_build as s
import prefix_control_build_v5 as j
SCHEMA='SPOT_PREFIX_FORWARD_RECIPE_V1'
STATUS='PASS_SOURCE_RECIPE_ONLY_NOT_ADMITTED'
ON='first-forward-prefix'
H='src/prefix_forward_step.f90'
PARSER=s.ROOT/'script/make_depend.py'
TOOLS=set('fc cc cpp make ar otool install_name_tool codesign xcrun ps python'.split())
FOLDERS=('Ganlib/src','Utilib/src','Trivac/src','src')
need=s.need

canonical=j.frozen.json_bytes
def context(t,b,p):
 need(type(t) is dict and set(t)==TOOLS,'tool roles')
 for v in [*t.values(),str(b)]:
  need(type(v) is str and v.startswith('/') and '\x00' not in v and str(P(v))==v and '..' not in P(v).parts,'path')
 need(type(p) is str and p==t['python'],'same Python')
 return P(b)
def parser():
 v=PARSER.read_bytes();sp=importlib.util.spec_from_file_location('pf_depend',PARSER)
 m=importlib.util.module_from_spec(sp);sp.loader.exec_module(m)
 need(v==PARSER.read_bytes(),'parser changed')
 return m,dict(path=str(PARSER),size_bytes=len(v),sha256=s.sha_bytes(v))
def parse_bytes(name,data,m):
 ds,us=set(),set();fx=m.is_fixed_form(name)
 for v in data.decode('utf-8',errors='replace').splitlines():
  if m.is_comment(v,fx):continue
  ln=v.split('!',1)[0];u,d=m.USE_RE.match(ln),m.MODULE_RE.match(ln)
  if u:
   if u[1].lower() not in m.INTRINSIC:us.add(u[1].lower())
  elif d and d[1].lower()!='procedure':ds.add(d[1].lower())
 return ds,us
def ordered(p,m,seed=None):
 seen=set()
 for ds,_ in p.values():
  need(not seen&ds,'duplicate module');seen|=ds
 deps,_=m.build_dep_graph(p);o=m.topo_sort(sorted(p) if seed is None else seed,deps);pos={n:i for i,n in enumerate(o)}
 need(len(o)==len(p) and set(o)==set(p),'complete order')
 need(all(pos[d]<pos[n] for n,ds in deps.items() for d in ds),'cyclic module')
 return o,{n:sorted(ds) for n,ds in deps.items() if ds}
def topology(a,x,mode):
 need(a.get('prefix_forward_derivation',{}).get('protocol')==s.protocol(mode),'protocol')
 m,pin=parser();p={f:{} for f in (*FOLDERS,'overlay')};seen=set()
 for r in a['sources']:
  n,d=r['path'],r['destination']
  need('prefix_control' not in n+d,'hold-prefix source')
  need(not P(d).is_absolute() and '..' not in P(d).parts,'relative')
  if r['role'] not in ('base_src','base_Ganlib','base_Utilib','base_Trivac','dragon_overlay') or P(d).suffix.lower() not in ('.f90','.f','.for'):continue
  need(d not in seen,'duplicate');seen.add(d)
  v=x[n] if n in x else (s.ROOT/n).read_bytes()
  need(len(v)==r['size_bytes'] and s.sha_bytes(v)==r['sha256'],'source identity')
  need(b'SPOT_PC_' not in v.upper(),'hold-prefix hook')
  f='overlay' if r['role']=='dragon_overlay' else str(P(d).parent)
  need(f in p,'directory');p[f][d]=parse_bytes(d,v,m)
 g={f:ordered(v,m,list(v) if f=='overlay' else None) for f,v in p.items()};ov=g['overlay'][0]
 need(len(ov)==67 and len(a['dragon_link_order'])==71,'67/71 closure')
 mods={};inter={}
 for f in FOLDERS:
  for n,(ds,_) in p[f].items():
   for mod in ds:
    need(mod not in mods,'base module');mods[mod]=n
 for f in FOLDERS:
  for n,(_,us) in p[f].items():
   ds=sorted({mods[u] for u in us if u in mods and str(P(mods[u]).parent)!=f})
   need(all(FOLDERS.index(str(P(d).parent))<FOLDERS.index(f) for d in ds),'library order')
   if ds:inter[n]=ds
 if mode==ON:
  need({'src/equation_kernel.f90','src/prefix_forward_kernel.f90'}<=set(g['src'][1]['src/equation_diagnostic.f90']),'kernels')
  need(p['src'][H]==(set(),{'ganlib'}) and inter.get(H)==[mods['ganlib']],'step use')
 return dict(parser_pin=pin,overlay_order=ov,fortran_order={f:v[0] for f,v in g.items() if f!='overlay'},module_dependencies={f:v[1] for f,v in g.items()},earlier_library_dependencies=inter)
def closure_jobs(t,b,i,out):
 b=context(t,b,t['python']);need(type(i) is int and 0<=i<7,'runtime cursor')
 path=b/'runtime'/j.RUNTIME_ORDER[i]
 need(type(out) is str,'otool output')
 lines=out.splitlines()
 need(lines and lines[0] in (str(path)+':',str(path)+' (architecture arm64):')
      and not any(line.strip().endswith(':') for line in lines[1:]),'otool header')
 return j.closure_jobs(t,b,i,out)
def plan(t,b,py,mode='disabled'):
 b=context(t,b,py);s.mode(mode)
 a,x,_=s.source_plan(mode);g=topology(a,x,mode)
 o=[str(b/'source'/n) for n in g['overlay_order']]
 md=j.metadata_jobs(t,b);c=j.compilation_jobs(a,t,b,o,py)
 need(len(md)==9 and len(c)==80,'recipe count')
 steps=[dict(runtime=n,dependency_job=j.dependency_job(t,b,i),conditional_rebind=[0,1],after_rebind=j.closure_jobs(t,b,i,str(b/'runtime'/n)+':\n')) for i,n in enumerate(j.RUNTIME_ORDER)]
 return dict(schema=SCHEMA,status=STATUS,mode=mode,execution_admitted=False,compilation_executed=False,transport_started=False,resource_admitted=False,identity_binding_created=False,source_manifest_sha256=s.sha_bytes(canonical(a)),source_summary=a['summary'],protocol=s.protocol(mode),topology=g,gc_policy=dict(j.GC_POLICY),metadata_jobs=md,compilation_jobs=c,runtime_steps=steps,command_counts=dict(metadata=9,compilation_link_locate=80,dependency_inspection=7,signing_verification=14,conditional_rebinding=[0,7],complete_range=[110,117],actual_executed=0),limits=dict(s.LIMITS,complete_process_tree=True,compiler_jobs=1),clock='shared 300s')
