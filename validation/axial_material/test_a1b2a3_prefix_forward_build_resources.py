from copy import deepcopy
import unittest
import a1b2a3_prefix_forward_build_resources as r
class DraftResourcesTests(unittest.TestCase):
  eq=unittest.TestCase.assertEqual
  no=unittest.TestCase.assertFalse
  yes=unittest.TestCase.assertTrue
  is_=unittest.TestCase.assertIs

  def setUp(self):
    self.b=dict(schema='SPOT_PREFIX_FORWARD_OFFLINE_RESOURCES_V1',
      root_paths=['/fixture/old-'+str(i) for i in range(182)],
      source_pins={'/fixture/s.py':dict(path='/fixture/s.py',size_bytes=20,sha256='a'*64)},
      all_existing_reserves_retained=True,source_payload_added_once=True,
      execution_admitted=False,transport_authorized=False,
      values=dict(zip(r.FIELDS,(4670429878,104822777,47984309910,95727658101))))
    self.v=self.b['values']
    self.v['old_output_reserve']=128*r.MIB
    self.p={k:'/fixture/new-'+k for k in r.PHYSICAL}
  def project(self,**kwargs):
    return r.project(self.b,new_paths=self.p,**kwargs)
  def refuses(self,**kwargs):
    with self.assertRaises(ValueError):self.project(**kwargs)
  def test_formula(self):
    got=self.project()
    expected=dict(role_physical_bytes=645,role_source_bytes=71,
      additional_source_disk_reserve_bytes=76,additional_fresh_cap_history_free_reserve_bytes=768)
    for key,value in expected.items():self.eq(got['delta'][key],value*r.MIB)
    for field,delta in zip(r.FIELDS,(722,72,1490,-1490)):
      self.eq(got['values'][field],self.v[field]+delta*r.MIB)
    self.yes(all(got['proposal_gates'].values()))
    self.no(got['old_cap_gates_for_complete_proposal']['fresh'])
    self.no(got['old_cap_gates_for_complete_proposal']['source'])
  def test_preserved(self):
    saved=deepcopy(self.b);got=self.project()
    self.eq(self.b,saved)
    self.eq(got['inherited_values'],saved['values'])
    self.eq(got['inherited_source_pins'],saved['source_pins'])
    self.eq(got['root_paths'][:182],saved['root_paths'])
    self.eq(len(got['root_paths']),186)
    self.eq(got['values']['old_output_reserve'],128*r.MIB)
    got['inherited_source_pins']['/fixture/s.py']['size_bytes']=999
    self.eq(self.b,saved)
  def test_unadmitted(self):
    got=self.project()
    for key in ('current_measurement_performed','source_identity_checked_here',
      'current_host_identity_verified','authorization_verified','build_entry_available',
      'complete_runtime_build_admitted','initialization_authorized','execution_admitted',
      'transport_authorized','new_scope_absence_verified','future_external_absence_verified'):
      self.is_(got[key],False,key)
    self.eq(got['limits']['future_transport_attempts_authorized'],0)
    self.eq(got['limits']['rss_bytes'],512*r.MIB)
  def test_old_fail(self):
    self.v['projected_source_bytes']=101*r.MIB
    got=self.project()
    self.no(got['inherited_reference_gates']['source'])
    self.yes(got['proposal_gates']['source'])
  def test_old_caps(self):
    got=self.project(proposed_caps=r.REFERENCE_CAPS)
    for key in ('additional_source_disk_reserve_bytes','additional_fresh_cap_history_free_reserve_bytes'):
      self.eq(got['delta'][key],0)
    self.yes({'fresh','source'}<=set(got['proposal_blocks']))
  def test_gates(self):
    self.v[r.FIELDS[2]]=r.HISTORY_BOUND-1490*r.MIB
    self.v[r.FIELDS[3]]=r.FREE_FLOOR+1490*r.MIB-1
    got=self.project()
    self.no(got['proposal_gates']['history']);self.no(got['proposal_gates']['free'])
  def test_boundary(self):
    self.v[r.FIELDS[0]]=r.PROPOSED_CAPS['fresh_bytes']-722*r.MIB
    self.v[r.FIELDS[1]]=r.PROPOSED_CAPS['source_bytes']-72*r.MIB
    got=self.project()
    self.no(got['proposal_gates']['fresh']);self.no(got['proposal_gates']['source'])
  def test_reused(self):
    for path in (self.b['root_paths'][0],self.p['build']):
      self.p['export']=path;self.refuses()
  def test_paths(self):
    for path in ('/fixture','/fixture/old-0/child','/fixture/new-build/child',
      'relative/export','/fixture/../export','/fixture//export','//fixture/export'):
      with self.subTest(path=path):self.p['export']=path;self.refuses()
  def test_missing(self):
    saved=dict(self.p);self.p.pop('control');self.refuses()
    self.p=saved;self.b['root_paths'].pop();self.refuses()
  def test_invalid_basis(self):
    self.b['root_paths'][-1]=self.b['root_paths'][0];self.refuses()
    self.b['root_paths'][-1]='/fixture/old-181'
    self.b['source_pins']['/fixture/s.py']['path']='/another/s.py';self.refuses()
  def test_numbers(self):
    for caps in (dict(r.PROPOSED_CAPS,source_bytes=99*r.MIB),
      dict(r.PROPOSED_CAPS,fresh_bytes=True),{'source_bytes':176*r.MIB}):
      with self.subTest(caps=caps):self.refuses(proposed_caps=caps)
    for value in (True,-1,None,float('inf')):
      self.v[r.FIELDS[0]]=value
      with self.subTest(value=value):self.refuses()
if __name__=='__main__':unittest.main()
