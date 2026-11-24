"""Small successor tests; the retained 89-case suite owns old broad coverage.

No Host prepare/run/verify, solver, or subprocess is called by these tests.
"""
import ast
import copy
import gzip
import hashlib
import json
import lzma
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import a1b2a3_axial_upstream276 as host
import a1b2a3_axial_upstream276_fd as fd


HERE = Path(__file__).resolve().parent


def tree(profile, suffix=''):
    text=(HERE/('a1b2a3_axial_'+profile+suffix+'.py')).read_text()
    return ast.parse(text.replace('upstream276','upstream279').replace('UPSTREAM276','UPSTREAM279'))


def functions(module):
    return {n.name:n for n in module.body if isinstance(n,ast.FunctionDef)}


class SuccessorTests(unittest.TestCase):
    def test_limits_and_new_identity(self):
        self.assertEqual(host.FRESH_BUDGET_BYTES,fd.FRESH_BUDGET_BYTES)
        self.assertEqual(host.STAGE_CAPS,{'axial':20})
        self.assertEqual(host.WHOLE_SECONDS,300)
        self.assertEqual(host.pf.CAPS['rss_mib'],512)
        self.assertEqual(host.RESULT_METADATA_BOUND,32*2**20)
        self.assertEqual(host.CONTROL_BOUND,2*2**20)
        self.assertEqual(host.SOURCE_BOUND,8*2**20)
        self.assertEqual(host.OUTPUT_BOUND,128*2**20)
        for path in (host.BUNDLE,host.OUT,host.DIAGNOSTIC_RUNTIME):
            self.assertIn('upstream276-',str(path));self.assertTrue(str(path).endswith('20261024'))

    def test_unsealed_authorization_refuses_before_io(self):
        with mock.patch.object(fd,'AUTHORIZATION_SHA',None),mock.patch.object(fd.pf,'stable_pin') as read:
            with self.assertRaises(Exception):fd.permission_authorization()
            read.assert_not_called()

    def test_inherited_host_gates_exact_ast(self):
        old,new=functions(tree('upstream279')),functions(tree('upstream276'))
        for name in ('write_result_compact','write_plan_compact','read_result','exact_canonical_json_equal',
                     'canonical_helper_pins','validate_canonical_helpers','copy_verified','expected_stage',
                     'stage_command','stage_evidence','rss_permission_preflight','profile_resource_snapshot'):
            with self.subTest(name=name):self.assertEqual(ast.dump(old[name]),ast.dump(new[name]))

    def test_inherited_fd_and_root_owned_ps_gates_exact_ast(self):
        old,new=functions(tree('upstream279','_fd')),functions(tree('upstream276','_fd'))
        for name in ('require_system_ps_stat','check_ps_current','verify_ps','verify_support','check_support',
                     'validate_probe','validate_claim','launch','failed294_evidence','failed_permission_evidence',
                     'prior_systemps_evidence','prior_upstream282_evidence'):
            with self.subTest(name=name):self.assertEqual(ast.dump(old[name]),ast.dump(new[name]))

    def test_verify_only_parser_call_and_dead_diagnostic_change(self):
        old=functions(tree('upstream279'))['verify'];new=functions(tree('upstream276'))['verify']
        changed=deleted=0
        class Restore(ast.NodeTransformer):
            def visit_Call(self,node):
                nonlocal changed
                self.generic_visit(node)
                if isinstance(node.func,ast.Name) and node.func.id=='parse_diagnostic':
                    self_outer.assertEqual([ast.dump(x) for x in node.args[1:]],
                                           [ast.dump(ast.Name(id=x,ctx=ast.Load())) for x in ('plan','started')])
                    node.func=ast.Attribute(value=ast.Name(id='upstream279',ctx=ast.Load()),attr='parse',ctx=ast.Load())
                    node.args=node.args[:1];changed+=1
                return node
            def visit_Delete(self,node):
                nonlocal deleted
                self_outer.assertEqual([n.id for n in node.targets],['diagnostic']);deleted+=1
                return None
        self_outer=self
        restored=Restore().visit(copy.deepcopy(new))
        self.assertEqual((changed,deleted),(1,1));self.assertEqual(ast.dump(restored),ast.dump(old))
        statement=next(n for n in new.body if isinstance(n,ast.If) and isinstance(n.test,ast.Call))
        trial=statement.body[0]
        self.assertIsInstance(trial,ast.Try);self.assertIsInstance(trial.orelse[-1],ast.Delete)
        following=new.body[new.body.index(statement)+1:]
        self.assertFalse(any(isinstance(n,ast.Name) and n.id=='diagnostic' and isinstance(n.ctx,ast.Load)
                             for s in following for n in ast.walk(s)))

    def test_parser_explicit_dependency_and_checkpoint(self):
        pin={'path':str(host.LIVENESS_FACTORY),'sha256':host.LIVENESS_FACTORY_SHA}
        plan={'support_pins':{'diagnostic_liveness_factory':pin}}
        derived=object();expected=object()
        proof=dict(transformed_layers=14,original_residual_unchanged=True,
                   original_modules_unmodified=True,layers=[dict(reverse_ast_exact=True)]*14)
        with mock.patch.object(host.pf,'stable_pin'),mock.patch.object(host.pf,'full_pins',return_value=[pin]), \
             mock.patch.object(host,'owner_budget') as budget, \
             mock.patch.object(host.diagnostic_liveness,'derive_readers',return_value=(derived,proof)) as derive, \
             mock.patch.object(host.upstream276,'parse',return_value=expected) as parse:
            self.assertIs(host.parse_diagnostic('tiny',plan,4),expected)
            parse.assert_called_once_with('tiny',predecessor_parse=derived)
            self.assertIs(derive.call_args.args[0],host.upstream276.upstream279)
            derive.call_args.args[2]();budget.assert_called_with(4)

    def test_parser_rejects_factory_and_derivation_drift(self):
        base={'path':str(host.LIVENESS_FACTORY),'sha256':host.LIVENESS_FACTORY_SHA}
        proof=dict(transformed_layers=14,original_residual_unchanged=True,
                   original_modules_unmodified=True,layers=[dict(reverse_ast_exact=True)])
        cases=[('path','elsewhere'),('sha256','0'*64)]
        for key,value in cases:
            pin=dict(base,**{key:value})
            with mock.patch.object(host.pf,'stable_pin') as read:
                with self.assertRaises(Exception):host.parse_diagnostic('',{'support_pins':{'diagnostic_liveness_factory':pin}},0)
                read.assert_not_called()
        for key,value in (('transformed_layers',13),('original_residual_unchanged',False),
                          ('original_modules_unmodified',False),('layers',[dict(reverse_ast_exact=False)])):
            bad=dict(proof,**{key:value})
            with mock.patch.object(host.pf,'stable_pin'),mock.patch.object(host.pf,'full_pins',return_value=[base]), \
                 mock.patch.object(host.diagnostic_liveness,'derive_readers',return_value=(object(),bad)), \
                 mock.patch.object(host.upstream276,'parse') as parse:
                with self.assertRaises(Exception):host.parse_diagnostic('',{'support_pins':{'diagnostic_liveness_factory':base}},0)
                parse.assert_not_called()

    def test_prior_result_identity_mismatches_refuse_before_read(self):
        valid=dict(path=str(fd.UPSTREAM279_OUTPUT/'RESULT.json'),sha256=fd.UPSTREAM279_RESULT_SHA,
                   size_bytes=fd.UPSTREAM279_RESULT_BYTES)
        for key,value in (('path','wrong'),('sha256','0'*64),('size_bytes',True),
                          ('size_bytes',fd.UPSTREAM279_RESULT_BYTES+1),('size_bytes',32*2**20)):
            with self.subTest(key=key,value=value),mock.patch.object(fd.pf,'stable_pin') as read:
                with self.assertRaises(Exception):fd.read_prior_upstream279_result(dict(valid,**{key:value}))
                read.assert_not_called()

    def test_bounded_archives_roundtrip_and_bad_boundaries(self):
        raw=b'{"value":9007199254740993,"negative_zero":-0.0}'
        with tempfile.TemporaryDirectory() as folder:
            for kind,encode in (('gzip',gzip.compress),('xz',lzma.compress)):
                path=Path(folder).resolve()/kind;packed=encode(raw);path.write_bytes(packed)
                pin=fd.pf.stable_pin(path)
                self.assertEqual(fd.prior279_archive(pin,kind,(len(raw),hashlib.sha256(raw).hexdigest())),json.loads(raw))
                with self.assertRaises(Exception):fd.prior279_archive(pin,kind,(len(raw)+1,'0'*64))
                for bad in (packed[:-1],packed+packed,encode(b' '*2**20)):
                    path.write_bytes(bad)
                    with self.assertRaises(Exception):fd.prior279_archive(fd.pf.stable_pin(path),kind)

    def test_actual_small_compressed_closure_receipt(self):
        pin=fd.pf.stable_pin(fd.SAVED279_CONTROL/'FINAL_CLOSURE_TOOLS.zdict')
        value=fd.prior279_archive(pin,'zdict')
        self.assertEqual(value['terminal']['exit_code'],0)
        self.assertFalse(value['native_started'])
        self.assertEqual(json.loads(value['terminal']['output'])['status'],'PASS_SAVED_RECOVERY_AND_RETENTION')

    def test_metadata_fields_present_across_every_gate(self):
        keys={'diagnostic_memory_policy','prior_upstream279_plan_pin','prior_upstream279_result_pin','prior_upstream279_claim_pin'}
        h=functions(tree('upstream276'));f=functions(tree('upstream276','_fd'))
        for method in (h['prepare'],h['run'],h['source_review'],h['validate_result'],f['permission_policy'],f['validate_stage']):
            strings={n.value for n in ast.walk(method) if isinstance(n,ast.Constant) and isinstance(n.value,str)}
            strings|={n.arg for n in ast.walk(method) if isinstance(n,ast.keyword)}
            self.assertTrue(keys<=strings,(method.name,keys-strings))

    def test_all_old_resource_roots_retained_plus_six(self):
        def root_names(fn):
            call=next(n for n in ast.walk(fn) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)
                      and n.func.attr=='extend' and isinstance(n.func.value,ast.Attribute) and n.func.value.attr=='extra_roots')
            return [ast.unparse(n) for n in call.args[0].elts]
        old=root_names(functions(tree('upstream279'))['make_resources'])
        new=root_names(functions(tree('upstream276'))['make_resources'])
        added={'UPSTREAM279_CONTROL','UPSTREAM279_OUTPUT','UPSTREAM279_RUNTIME','SAVED279_CONTROL','SYNTHETIC279_CONTROL','EVIDENCE_ROOT'}
        self.assertEqual([x for x in new if x not in added],old)
        self.assertEqual(len(new),len(old)+6);self.assertEqual(len(new),len(set(new)))
        self.assertEqual(host.EVIDENCE_ROOT,host.ROOT/'validation/artifacts/a1b2a3-axial-upstream276-evidence-20261024')


if __name__=='__main__':unittest.main()
