import copy,contextlib,io,os,subprocess,unittest
from pathlib import Path as P
from unittest import mock
import prefix_forward_active_recipe as r

class ActiveRecipe(unittest.TestCase):
 @classmethod
 def setUpClass(c):
  c.t={n:'/tools/'+n for n in r.TOOLS};c.b='/private/tmp/active-recipe'
  c.m,c.x,_=r.s.source_plan(r.ON)
  c.p=r.plan(c.t,c.b,c.t['python'],r.ON)
 def test_new_manifest_identity_and_unadmitted_status(self):
  p=self.p
  self.assertNotEqual(p['schema'],r.old.SCHEMA)
  self.assertEqual(p['source_manifest_sha256'],r.s.sha_bytes(r.canonical(self.m)))
  self.assertEqual(p['protocol'],r.s.protocol(r.ON))
  self.assertEqual(p['mode'],r.ON)
  self.assertEqual(p['status'],r.STATUS)
  for k in 'execution_admitted compilation_executed transport_started resource_admitted identity_binding_created'.split():
   self.assertIs(p[k],False)
 def test_complete_jobs_and_topology_equal_parent(self):
  old=r.old.plan(self.t,self.b,self.t['python'],r.old.ON)
  self.assertNotEqual(self.p['source_manifest_sha256'],old['source_manifest_sha256'])
  for k in ('topology','metadata_jobs','compilation_jobs','runtime_steps','command_counts','gc_policy'):
   self.assertEqual(self.p[k],old[k],k)
  self.assertEqual(len(self.m['sources']),1487)
  self.assertEqual(len({v['path'] for v in self.m['sources']}),1478)
  self.assertEqual(len(self.p['topology']['overlay_order']),67)
  self.assertEqual(len(self.m['dragon_link_order']),71)
 def test_protocol_and_legacy_field_refused(self):
  for kind in ('legacy','active','parent','qualification'):
   m=copy.deepcopy(self.m)
   if kind=='legacy':m['prefix_forward_derivation']=m['historical_parent_prefix_forward_derivation']
   elif kind=='active':m['prefix_forward_active_derivation']['protocol']['enabled']=False
   elif kind=='parent':m['historical_parent_prefix_forward_derivation']['protocol']['mode']='disabled'
   else:m['prefix_forward_active_derivation']['qualification']['execution_admitted']=True
   with self.subTest(kind=kind),self.assertRaises(RuntimeError):r.topology(m,self.x,r.ON)
 def test_changed_bytes_refused(self):
  x=dict(self.x);x[r.s.FLU]+=b'\n'
  with self.assertRaises(RuntimeError):r.topology(self.m,x,r.ON)
 def test_disabled(self):
  p=r.plan(self.t,self.b,self.t['python'])
  m,_,_=r.s.source_plan('disabled')
  self.assertEqual(p['mode'],'disabled')
  self.assertFalse(p['protocol']['enabled'])
  self.assertEqual(p['source_manifest_sha256'],r.s.sha_bytes(r.canonical(m)))
 def test_invalid_modes_paths_and_tools(self):
  for mode in ('first-forward-prefix','hold-prefix',None,True):
   with self.assertRaises(RuntimeError):r.plan(self.t,self.b,self.t['python'],mode)
  for t,b,p in ((self.t,'../x',self.t['python']),(self.t,self.b,'/wrong'),(dict(self.t,fc='fc'),self.b,self.t['python'])):
   with self.assertRaises(RuntimeError):r.plan(t,b,p,r.ON)
 def test_all_runtime_headers(self):
  for i,name in enumerate(r.old.j.RUNTIME_ORDER):
   h=str(P(self.b)/'runtime'/name)
   for body in ('',' /opt/libgfortran.5.dylib (x)\n'):
    self.assertEqual(r.closure_jobs(self.t,self.b,i,h+':\n'+body),r.closure_jobs(self.t,self.b,i,h+' (architecture arm64):\n'+body))
   for bad in (h+' (architecture x86_64):\n',h+':\n'+h+':\n','/wrong:\n',h+':\n /opt/evil.dylib (x)\n'):
    with self.assertRaises(RuntimeError):r.closure_jobs(self.t,self.b,i,bad)
 def test_plan_cannot_launch_or_write(self):
  original=io.open
  def read_only(file,mode='r',*a,**kw):
   self.assertFalse(any(k in mode for k in 'wax+'))
   return original(file,mode,*a,**kw)
  with contextlib.ExitStack() as s:
   s.enter_context(mock.patch.object(io,'open',side_effect=read_only))
   for obj,key in ((subprocess,'Popen'),(os,'system'),(P,'mkdir'),(P,'write_bytes'),(P,'write_text')):
    s.enter_context(mock.patch.object(obj,key,side_effect=AssertionError))
   self.assertEqual(r.plan(self.t,self.b,self.t['python'],r.ON)['status'],r.STATUS)
