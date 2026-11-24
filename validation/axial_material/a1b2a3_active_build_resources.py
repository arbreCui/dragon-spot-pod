from copy import deepcopy as copy
from pathlib import Path
import unittest

MIB=2**20
ROOT=Path(__file__).resolve().parents[2]
REFERENCE=dict(fresh_bytes=6*2**30,source_bytes=256*MIB)
PROPOSED=dict(fresh_bytes=53*2**27,source_bytes=336*MIB)
PHYSICAL=dict(export=32*MIB,build=512*MIB,candidate=96*MIB,
  control=5*MIB,backup=4*MIB)
SOURCE=dict(PHYSICAL,build=32*MIB,candidate=2*MIB)
EXTERNAL=MIB
POOLS=dict(old_pool_bytes=480*1024,draft_pool_bytes=32*1024,frozen_source_count=201)
PATHS={k:'/private/tmp/a1b2a3-active-'+k+'-20261031-01' for k in ('export','build')}
PATHS.update({k:str(ROOT/'validation/artifacts'/('a1b2a3-active-'+v+'-20261031-01'))
  for k,v in (('candidate','runtime'),('control','build'),('backup','build-backup'))})
FIELDS=('projected_fresh_bytes','projected_source_bytes',
  'projected_history_bytes','projected_free_after_reserves_bytes')
LIMITS=dict(host_seconds=300,work_seconds=290,rss_bytes=512*MIB,
  threads=1,compiler_jobs=1,future_transport_seconds=20,
  future_transport_attempts_authorized=0)

NOT_ADMITTED=('authorization_verified build_entry_ready complete_build_admitted '
  'readonly_host_admitted production_build_started transport_started').split()

def need(ok,message):
  if not ok: raise ValueError(message)

def integer(value):
  need(type(value) is int and value>=0,'integer')
  return value

def gates(values,caps):
  return dict(fresh=values[FIELDS[0]]<caps['fresh_bytes'],
    source=values[FIELDS[1]]<caps['source_bytes'],
    history=values[FIELDS[2]]<96*2**30,
    free=values[FIELDS[3]]>=8*2**30)

def project(basis,paths=PATHS,caps=PROPOSED):
  need(basis.get('schema')=='SPOT_ACTIVE_BUILD_DRAFT_BASIS_V1','draft basis')
  need(all(basis.get(k)==v for k,v in POOLS.items()),'pools/closure')
  prior=basis['retained_root_paths']
  need(type(prior) is list and len(prior)==len(set(prior))==195,'195 roots')
  need(type(paths) is dict and set(paths)==set(PHYSICAL),'five roles')
  roots=[*prior,*(paths[k] for k in PHYSICAL)]
  parts=[]
  for name in roots:
    need(type(name) is str,'literal')
    p=Path(name)
    need(p.is_absolute() and str(p)==name and '..' not in p.parts and
      not name.startswith('//'),'root')
    parts.append(p.parts)
  parts.sort()
  need(len(set(roots))==200 and all(b[:len(a)]!=a for a,b in zip(parts,parts[1:])),'root overlap')
  need(type(caps) is dict and set(caps)==set(REFERENCE),'exact caps')
  for key in caps: need(integer(caps[key])>=REFERENCE[key],'decreased cap')
  old=basis['values']
  for key in FIELDS: integer(old[key])
  need(all(gates(old,REFERENCE).values()),'old gates')
  disk=sum(PHYSICAL.values())+EXTERNAL
  source=sum(SOURCE.values())+EXTERNAL
  sr=caps['source_bytes']-REFERENCE['source_bytes']
  fr=caps['fresh_bytes']-REFERENCE['fresh_bytes']
  v=copy(old)
  for key,n in zip(FIELDS,(disk+sr,source,disk+sr+fr,-disk-sr-fr)): v[key]+=n
  return dict(schema='SPOT_ACTIVE_COMPLETE_BUILD_PROPOSAL_V1',
    status='DRAFT_COMPLETE_BUILD_NOT_AUTHORIZED',root_paths=roots,
    new_paths=dict(paths),inherited_values=copy(old),values=v,
    physical_envelopes=dict(PHYSICAL),source_envelopes=dict(SOURCE),
    external_implementation_and_tests_bytes=EXTERNAL,
    additional_source_cap_disk_reserve_bytes=sr,
    additional_fresh_cap_history_free_reserve_bytes=fr,
    reference_caps=dict(REFERENCE),proposed_caps=dict(caps),
    proposed_gates=gates(v,caps),old_caps_for_full_build=gates(v,REFERENCE),
    limits=dict(LIMITS),all_old_roots_and_reserves_retained=True,
    original_initialization_reused_without_copy=True,backup_is_independent_counted_root=True,
    required_before_build=['new scoped prep/supervisor/worker pins',
      'same source/tool/Host pins','exact resource authorization',
      'bounded backup; exact restore','new readonly validator'],
    **dict.fromkeys(NOT_ADMITTED,False))

class BudgetTests(unittest.TestCase):
  def reject(self,b=None,p=None,c=PROPOSED):
    with self.assertRaises(ValueError):
      project(self.b if b is None else b,self.p if p is None else p,c)
  def setUp(self):
    self.b=dict(schema='SPOT_ACTIVE_BUILD_DRAFT_BASIS_V1',
      retained_root_paths=['/old/r'+str(i) for i in range(195)],
      **POOLS,
      values=dict(zip(FIELDS,(6335598599,268435082,51395300000,89700000000))))
    self.p={k:'/new/'+k for k in PHYSICAL}
  def test_full_arithmetic_and_untouched_old_fields(self):
    before=copy(self.b);self.b['values']['original_output_reserve']=128*MIB
    got=project(self.b,self.p);eq=self.assertEqual
    for key,n in zip(FIELDS,(730,76,1370,-1370)):
      eq(got['values'][key],before['values'][key]+n*MIB)
    eq((got['values']['original_output_reserve'],got['root_paths'][:195],len(got['root_paths'])),
      (128*MIB,self.b['retained_root_paths'],200))
    self.assertTrue(all(got['proposed_gates'].values()))
    for key in ('fresh','source'): self.assertFalse(got['old_caps_for_full_build'][key])
    eq(got['inherited_values'],self.b['values'])
  def test_omitted_pool_or_source_refused(self):
    for key in POOLS:
      bad=copy(self.b);bad[key]-=1
      self.reject(bad)
  def test_all_roots_and_no_reuse_or_nesting(self):
    for value in ('/old/r0','/old/r0/child','/old','/new/build/child',
      '/new/../export','//new/export','relative'):
      with self.subTest(value=value): self.reject(p=dict(self.p,export=value))
    for count in (194,196):
      bad=copy(self.b);bad['retained_root_paths']=['/old/r'+str(i) for i in range(count)]
      self.reject(bad)
  def test_complete_old_caps_refused_even_if_current_fits(self):
    got=project(self.b,self.p,REFERENCE)
    for key in ('fresh','source'): self.assertFalse(got['proposed_gates'][key])
  def test_boundary_and_malformed_caps(self):
    for cap in (dict(PROPOSED,source_bytes=True),dict(PROPOSED,fresh_bytes=-1),{}):
      self.reject(c=cap)
    for value in (True,-1,None,1.0):
      bad=copy(self.b);bad['values'][FIELDS[0]]=value
      self.reject(bad)
    v=dict(self.b['values']);v[FIELDS[0]]=REFERENCE['fresh_bytes']
    self.assertFalse(gates(v,REFERENCE)['fresh'])
  def test_proposal_grants_no_build_or_transport(self):
    got=project(self.b,self.p)
    for key in NOT_ADMITTED: self.assertIs(got[key],False)
    self.assertEqual((got['limits'],got['limits']['future_transport_attempts_authorized']),(LIMITS,0))

if __name__=='__main__': unittest.main()
