import copy,unittest
from pathlib import Path as P
from unittest import mock
import prefix_forward_recipe_v2 as r
T=unittest.TestCase
class RecipeTests(T):
 eq=T.assertEqual
 ok=T.assertTrue
 no=T.assertRaises
 @classmethod
 def setUpClass(c):
  c.t={n:'/tools/'+n for n in r.TOOLS};c.b='/private/tmp/pf'
  c.m,c.x,_=r.s.source_plan(r.ON);c.p=r.plan(c.t,c.b,c.t['python'],r.ON)
 def test_jobs(s):
  p=s.p;cc=p['command_counts']
  s.eq([p['source_summary']['source_rows'],cc['complete_range'],cc['actual_executed']],[1487,[110,117],0])
  for k in 'execution_admitted compilation_executed transport_started resource_admitted identity_binding_created'.split():s.assertIs(p[k],False)
  s.eq(p['gc_policy'],{'ggc_min_expand':5,'ggc_min_heapsize':4096})
  order=[str(P(s.b)/'source'/n) for n in p['topology']['overlay_order']]
  s.eq(len(order),67);s.eq(p['metadata_jobs'],r.j.metadata_jobs(s.t,s.b))
  s.eq(p['compilation_jobs'],r.j.compilation_jobs(s.m,s.t,s.b,order,s.t['python']))
  for j in p['metadata_jobs']+p['compilation_jobs']:
   s.eq(set(j),r.j.JOB_FIELDS);s.assertNotIn('--param=ggc-min-expand=0',' '.join(j['argv']))
  s.ok(all('-j1' in j['argv'] for j in p['compilation_jobs'][:4]))
 def test_deps(s):
  g=s.p['topology'];m,_=r.parser()
  s.ok(all(g['fortran_order'][f] for f in r.FOLDERS))
  s.ok({'src/equation_kernel.f90','src/prefix_forward_kernel.f90'}<=set(g['module_dependencies']['src']['src/equation_diagnostic.f90']))
  s.eq(g['earlier_library_dependencies'][r.H],['Ganlib/src/ganlib.f90'])
  parsed={v['destination']:m.parse_file(str(r.s.ROOT/v['path'])) for v in s.m['sources'] if v['role']=='dragon_overlay'}
  deps,_=m.build_dep_graph(parsed);s.eq(g['overlay_order'],m.topo_sort(list(parsed),deps))
  s.eq(r.canonical(s.m),r.j.frozen.json_bytes(s.m))
  for f,deps in g['module_dependencies'].items():
   order=g['overlay_order'] if f=='overlay' else g['fortran_order'][f]
   for n,ds in deps.items():
    for d in ds:s.assertLess(order.index(d),order.index(n))
  for n in (*r.s.NEW_SOURCES,'../../src/FLU2DR64.f'):
   p=r.s.HERE/n;s.eq(r.parse_bytes(str(p),p.read_bytes(),m),m.parse_file(str(p)))
  for p in ({'a':({'a'},{'b'}),'b':({'b'},{'a'})},{'a':({'m'},set()),'b':({'m'},set())}):
   with s.no(RuntimeError):r.ordered(p,m)
 def test_modes(s):
  s.eq(r.plan(s.t,s.b,s.t['python'])['mode'],'disabled')
  for mode in ('hold-prefix',None,True):
   with s.no(RuntimeError):r.plan(s.t,s.b,s.t['python'],mode)
  for t,b,p in ((dict(s.t,x='/x'),s.b,s.t['python']),(s.t,s.b,'/wrong'),(s.t,'../x',s.t['python']),(dict(s.t,fc='fc'),s.b,s.t['python'])):
   with s.no(RuntimeError):r.plan(t,b,p)
 def test_closure(s):
  for i,z in enumerate(s.p['runtime_steps']):
   h=str(P(s.b)/'runtime'/z['runtime'])+':\n'
   q=z['after_rebind'];s.eq(r.closure_jobs(s.t,s.b,i,h),q);s.eq(len(q),2)
   s.eq(len(r.closure_jobs(s.t,s.b,i,h+' /opt/libgfortran.5.dylib (x)\n')),3)
  for i,h in ((True,''),(-1,''),(7,''),(0,'wrong:\n'),(0,s.b+'/runtime/lib/libgfortran.5.dylib:\n /opt/evil.dylib (x)\n')):
   with s.no(RuntimeError):r.closure_jobs(s.t,s.b,i,h)
 def test_pins(s):
  for kind in ('protocol','duplicate','hook','identity'):
   m,x=copy.deepcopy(s.m),dict(s.x);n=r.H
   if kind=='protocol':m['prefix_forward_derivation']['protocol']['hold_prefix_injection_present']=True
   elif kind=='duplicate':m['sources'].append(dict(next(v for v in m['sources'] if v['role']=='dragon_overlay')))
   else:
    x[n]+=b'\n! SPOT_PC_INJECT\n'
    if kind=='hook':next(v for v in m['sources'] if v['path']==n).update(size_bytes=len(x[n]),sha256=r.s.sha_bytes(x[n]))
   with s.no(RuntimeError):r.topology(m,x,r.ON)
 def test_read(s):
  import subprocess,os,contextlib
  with contextlib.ExitStack() as stack:
   for obj,key in ((subprocess,'Popen'),(os,'system'),(P,'mkdir'),(P,'write_bytes')):stack.enter_context(mock.patch.object(obj,key,side_effect=AssertionError))
   s.eq(r.plan(s.t,s.b,s.t['python'],r.ON)['status'],r.STATUS)

class HeaderTests(unittest.TestCase):
 def setUp(self):
  self.t={n:'/tools/'+n for n in r.TOOLS};self.b='/private/tmp/pf'
 def test_plain_arm64_exact_job_equivalence_all_roles(self):
  for i,name in enumerate(r.j.RUNTIME_ORDER):
   head=str(P(self.b)/'runtime'/name)
   for body in ('',' /opt/libgfortran.5.dylib (x)\n'):
    with self.subTest(runtime=name,body=body):
     plain=head+':\n'+body;arm=head+' (architecture arm64):\n'+body
     self.assertEqual(r.closure_jobs(self.t,self.b,i,plain),r.closure_jobs(self.t,self.b,i,arm))
     self.assertEqual(r.closure_jobs(self.t,self.b,i,arm),r.j.closure_jobs(self.t,self.b,i,arm))
 def test_reject_extra_architecture_path_type_and_unknown_dependency(self):
  head=str(P(self.b)/'runtime'/r.j.RUNTIME_ORDER[0])
  invalid=[None,False,b'',[], '',head+' (architecture x86_64):\n',head+' (architecture arm64e):\n',
   head+' (architecture arm64):\n'+head+':\n',head+':\n'+head+' (architecture arm64):\n',
   '/wrong (architecture arm64):\n',head+':\n /some/other: ',head+':\n /opt/evil.dylib (x)\n']
  for value in invalid:
   with self.subTest(value=value),self.assertRaises(RuntimeError):r.closure_jobs(self.t,self.b,0,value)
 def test_matches_frozen_offline_candidate(self):
  import hashlib
  self.assertEqual(hashlib.sha256(P(r.__file__).read_bytes()).hexdigest(),
   'cce4641170de88a70b75e2534ea72eaa6fb539cc18f5cdf1ee4e218355894fbd')
