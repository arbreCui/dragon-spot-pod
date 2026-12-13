"""Pure authority, conserved-budget and archival-boundary regressions."""
from copy import deepcopy
import hashlib
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import a1b2a3_terminal_churn_resources as r
import a1b2a3_terminal_churn_preparation as p
from a1b2a3_identity_recertification import Refusal


def pin(path, size=1):
    return dict(path=str(path),size_bytes=size,sha256='a'*64,identity=[1,2,33188,1,size,3,3])


def sources():
    original={str(r.ROOT/'synthetic'/('old-'+str(i)+'.py')):
              pin(r.ROOT/'synthetic'/('old-'+str(i)+'.py')) for i in range(338)}
    return original,dict(original,**{name:pin(name,2) for name in r.new_source_paths()})


def clean():
    return dict(forecast=dict(values=dict(projected_fresh_bytes=9640706266,
        projected_source_bytes=619708042,projected_history_bytes=57920643841,
        projected_free_after_reserves_bytes=40*2**30),
        gates=dict.fromkeys(('fresh','source','history','free','output','control','log'),True)),
        fd_observation=dict(bytes=0),filesystem_free_bytes=80*2**30)


class ConservedScopeTests(unittest.TestCase):
    def forecast(self,**kw):
        return r.forecast(clean(),current_free=kw.get('free',80*2**30),
            materialized_delta=kw.get('materialized',0),open_unlinked_bytes=kw.get('fd',0))

    def test_whole_new_scope_includes_history_and_both_cap_deltas(self):
        got=self.forecast()
        self.assertEqual(got['values']['projected_fresh_bytes'],10240491738)
        self.assertEqual(got['values']['projected_source_bytes'],664796810)
        self.assertEqual(got['values']['projected_history_bytes'],59191517953)
        self.assertEqual(got['values']['projected_free_after_reserves_bytes'],40*2**30-1212*2**20)
        self.assertEqual(got['root_count'],228)
        self.assertTrue(all(got['gates'].values()))

    def test_new_materialization_is_credited_once_not_as_a_refund(self):
        original=self.forecast()
        materialized=self.forecast(free=80*2**30-12345,materialized=12345)
        self.assertEqual(original['values'],materialized['values'])

    def test_open_unlinked_bytes_are_added_to_fresh_usage(self):
        self.assertEqual(self.forecast(fd=8192)['values']['projected_fresh_bytes'],10240491738+8192)

    def test_full_roots_caps_and_no_duplicate_export_or_candidate(self):
        self.assertEqual(r.CAPS,dict(fresh_bytes=10334765056,source_bytes=671088640))
        self.assertEqual(set(r.NEW_RESOURCE_PATHS),{'build','control','backup'})
        self.assertEqual(sum(r.PHYSICAL[k] for k in r.NEW_RESOURCE_PATHS),523*2**20)
        self.assertEqual(sum(r.SOURCE[k] for k in r.NEW_RESOURCE_PATHS),43*2**20)
        self.assertEqual(r.FINAL_RECEIPT_RESERVE_BYTES,256*1024)

    def test_exact_338_plus_ten_sources_and_all_old_pins(self):
        original,union=sources()
        self.assertEqual(len(r.validate_source_union(original,union,modules=[])),348)
        bad=deepcopy(union);bad[next(iter(original))]['sha256']='b'*64
        with self.assertRaises(Refusal):r.validate_source_union(original,bad,modules=[])

    def test_unknown_import_and_missing_source_are_rejected(self):
        original,union=sources()
        with self.assertRaises(Refusal):r.validate_source_union(original,union,
            modules=[SimpleNamespace(__file__=str(r.ROOT/'unlisted.py'))])
        del union[next(iter(r.new_source_paths()))]
        with self.assertRaises(Refusal):r.validate_source_union(original,union,modules=[])

    def test_source_union_cannot_be_only_the_new_ten(self):
        original,union=sources()
        with self.assertRaises(Refusal):r.validate_source_union(original,
            {name:union[name] for name in r.new_source_paths()},modules=[])

    def test_every_inherited_gate_remains_required_and_strict_boolean(self):
        for gate in clean()['forecast']['gates']:
            for rejected in (False,1):
                value=clean();value['forecast']['gates'][gate]=rejected
                with self.subTest(gate=gate,value=rejected),self.assertRaises(Refusal):
                    r.forecast(value,current_free=80*2**30,materialized_delta=0,open_unlinked_bytes=0)

    def test_bool_cannot_masquerade_as_byte_count_or_materialization(self):
        for field in ('current_free','materialized_delta','open_unlinked_bytes'):
            kwargs=dict(current_free=80*2**30,materialized_delta=0,open_unlinked_bytes=0);kwargs[field]=True
            expected=Refusal if field=='materialized_delta' else ValueError
            with self.subTest(field=field),self.assertRaises(expected):r.forecast(clean(),**kwargs)

    def test_fresh_work_never_subtracts_old_debt_or_allows_extra_roles(self):
        valid=r.execution_budget_from_usage(dict(build=0,control=0))
        self.assertEqual(valid['execution_envelopes']['build'],512*2**20)
        self.assertEqual(valid['execution_envelopes']['control'],7*2**20)
        self.assertEqual(valid['execution_envelopes']['export'],0)
        for wrong in (dict(build=1,control=0),dict(build=0,control=True),dict(build=0,control=0,backup=0)):
            with self.subTest(wrong=wrong),self.assertRaises(Refusal):r.execution_budget_from_usage(wrong)

    def test_old_mixed_fortran_sources_remain_in_the_explicit_union(self):
        original,union=sources();name=next(iter(original));item=original.pop(name);union.pop(name)
        name=name[:-3]+'.f';item['path']=name;original[name]=item;union[name]=deepcopy(item)
        self.assertEqual(len(r.validate_source_union(original,union,modules=[])),348)

    def test_initial_new_files_do_not_receive_a_free_space_credit(self):
        base=dict(clean_report=dict(old_resources=dict(native_pool={},retained_role_usage={},role_usage={})),
            initial_new_role_usage={'build':dict(bytes=0),'control':dict(bytes=1234),'backup':dict(bytes=5678)})
        with patch.object(r.inherited,'materialized_bytes',return_value=10000):
            self.assertEqual(r.baseline_materialized_bytes(base),16912)


class AuthorizationTests(unittest.TestCase):
    def authority(self):
        _,union=sources()
        return p.authorization_template('approved 9.625 GiB/640 MiB, continue build and read-only admission',union)

    def test_approved_scope_is_build_and_readonly_only(self):
        value=self.authority()
        self.assertEqual(value['approved_caps'],dict(fresh_bytes=10334765056,source_bytes=671088640))
        self.assertFalse(value['transport_authorized'])
        self.assertFalse(value['initialization_authorized'])
        self.assertFalse(value['execution_admitted'])
        self.assertEqual(len(value['source_pins']),348)

    def test_previous_caps_cannot_authorize_new_work(self):
        value=self.authority();value['approved_caps']=dict(fresh_bytes=9*2**30,source_bytes=591*2**20)
        with self.assertRaises(Refusal):p.validate_authorization(value)

    def test_caps_or_time_memory_threads_cannot_drift(self):
        for field in ('host_seconds','rss_bytes','threads'):
            value=self.authority();value['limits'][field]+=1
            with self.subTest(field=field),self.assertRaises(Refusal):p.validate_authorization(value)

    def test_no_transport_initialization_or_hidden_authority_fields(self):
        for field in ('transport_authorized','initialization_authorized','execution_admitted','unknown'):
            value=self.authority();value[field]=True
            with self.subTest(field=field),self.assertRaises(Refusal):p.validate_authorization(value)

    def test_previous_output_directory_or_source_identity_is_not_reusable_authority(self):
        value=self.authority();value['scope']=str(r.ROOT/'validation/artifacts/old-scope')
        with self.assertRaises(Refusal):p.validate_authorization(value)
        value=self.authority();value['source_pins'][next(iter(value['source_pins']))]['sha256']='b'*64
        with self.assertRaises(Refusal):p.validate_authorization(value)

    def test_empty_authorization_or_changed_operation_is_rejected(self):
        _,union=sources()
        with self.assertRaises(Refusal):p.authorization_template('',union)
        value=self.authority();value['allowed_operations']=['transport']
        with self.assertRaises(Refusal):p.validate_authorization(value)


class ArchiveTests(unittest.TestCase):
    def record(self):
        raw='historical document\n'.encode();document=pin(r.DOC,len(raw));document['sha256']=hashlib.sha256(raw).hexdigest()
        return raw,dict(schema=p.NATIVE_DOCUMENT_SCHEMA,status=p.NATIVE_DOCUMENT_STATUS,compression='gzip',
            document_pin=document,archive_pin=pin(p.NATIVE_DOCUMENT_ARCHIVE,20),
            original_bytes=len(raw),original_sha256=document['sha256'])

    def test_historical_document_accepts_exact_saved_bytes(self):
        raw,record=self.record()
        p.validate_document_archive_record(record,record['document_pin'])
        self.assertEqual(p.validate_document_archive_bytes(record,raw),raw)

    def test_current_or_truncated_document_cannot_replace_the_saved_version(self):
        raw,record=self.record()
        for bad in (raw[:-1],raw+b'new'):
            with self.subTest(bad=bad),self.assertRaises(Refusal):p.validate_document_archive_bytes(record,bad)

    def test_archive_role_cannot_move_to_arbitrary_document_path(self):
        _,record=self.record();document=deepcopy(record['document_pin'])
        record['archive_pin']['path']='/tmp/arbitrary.gz'
        with self.assertRaises(Refusal):p.validate_document_archive_record(record,document)

    def test_same_content_with_wrong_original_file_identity_is_rejected(self):
        _,record=self.record();record['document_pin']['identity'][4]+=1
        with self.assertRaises(Refusal):p.validate_document_archive_record(record,record['document_pin'])


if __name__=='__main__':unittest.main()
