"""Memory-only complete ledger, source-union and saved-product tests."""
from copy import deepcopy
from contextlib import ExitStack
import gzip
import hashlib
import io
import json
from pathlib import Path
import stat
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import a1b2a3_terminal_preparation_resources as m


def fp(path,size=101):
    return dict(path=str(path),size_bytes=size,sha256='a'*64,
                identity=[1,2,stat.S_IFREG|0o600,1,size,3,4])


def sources():
    return {str(m.ROOT/n):fp(m.ROOT/n) for n in m.NEW_SOURCE_NAMES}


def base():
    values=dict(zip(m.FIELDS,(8197865690,457178762,55018185473,50411851354)))
    result=dict(clean_report=dict(forecast=dict(values=values,current_open_unlinked_bytes=0,
        filesystem_free_bytes=83585536000)),old_basis=dict(root_paths=[str(m.ROOT/('old%03d'%i)) for i in range(215)],
        gates=dict(output=True,control=True)))
    result['complete_values']=m.complete_values(result)
    return result


def header(kind=1,cpu=0x0100000c,magic=0xfeedfacf,commands=1,size=8):
    return struct.pack('<8I',magic,cpu,0,kind,commands,size,0,0)


class LedgerTests(unittest.TestCase):
    def test_all_six_roots_and_reserves_are_added_exactly_once(self):
        original=base();old=deepcopy(original)
        self.assertEqual(m.complete_values(original),dict(zip(m.FIELDS,
            (8982200538,541064842,56591049473,48838987354))))
        self.assertEqual(sum(m.PHYSICAL.values())+m.EXTERNAL,666*m.MIB)
        self.assertEqual(sum(m.SOURCE.values())+m.EXTERNAL,80*m.MIB)
        self.assertEqual(m.CAPS,dict(fresh_bytes=8992587776,source_bytes=543162368))
        self.assertEqual(original,old)
        roots=m.complete_roots(original)
        self.assertEqual(len(roots),221)
        self.assertEqual(set(roots)-set(original['old_basis']['root_paths']),set(m.RESOURCE_PATHS.values()))

    def test_current_materialization_only_adjusts_real_free_space(self):
        original=base();free=original['clean_report']['forecast']['filesystem_free_bytes']
        before=m.live_projected(original,filesystem_free_bytes=free)
        after=m.live_projected(original,1000,70,free-3070,other_actual_bytes=2000)
        self.assertEqual(after['values'][m.FIELDS[0]],before['values'][m.FIELDS[0]]+70)
        self.assertEqual(after['values'][m.FIELDS[1]],before['values'][m.FIELDS[1]])
        self.assertEqual(after['values'][m.FIELDS[2]],before['values'][m.FIELDS[2]])
        self.assertEqual(after['values'][m.FIELDS[3]],before['values'][m.FIELDS[3]]-70)
        self.assertTrue(all(after['gates'].values()))
        self.assertEqual(after['external_materialization_credit_bytes'],0)
        for name in m.NOT_ADMITTED:self.assertIs(after[name],False)

    def test_fd_delta_and_each_full_capacity_gate_remain_strict(self):
        original=base();free=original['clean_report']['forecast']['filesystem_free_bytes']
        for key,cap in ((m.FIELDS[0],m.CAPS['fresh_bytes']),(m.FIELDS[1],m.CAPS['source_bytes'])):
            bad=deepcopy(original);bad['complete_values'][key]=cap
            self.assertFalse(all(m.live_projected(bad,filesystem_free_bytes=free)['gates'].values()))
        bad=deepcopy(original);bad['old_basis']['gates']['output']=False
        self.assertFalse(m.live_projected(bad,filesystem_free_bytes=free)['gates']['output'])
        for kw in (dict(actual_pool_bytes=True),dict(open_unlinked_bytes=-1),dict(other_actual_bytes=1.5)):
            with self.assertRaises(ValueError):m.live_projected(original,filesystem_free_bytes=free,**kw)
        with self.assertRaises(ValueError):m.live_projected(original)


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.old={str(m.ROOT/('oldsource%03d'%i+('.f' if i==0 else '.py'))):
                  fp(m.ROOT/('oldsource%03d'%i+('.f' if i==0 else '.py'))) for i in range(267)}
        self.base=dict(source_pins=self.old)

    def validate(self,current,**kw):
        with patch.object(m,'validate_base',side_effect=lambda x:x):
            return m.validate_source_union(self.base,current,**kw)

    def test_complete_mixed267_plus_exact_fifteen_is_282(self):
        current={**self.old,**sources()}
        self.assertEqual(len(self.validate(current,modules=[])),282)
        self.validate(current,modules=[SimpleNamespace(__file__=next(iter(sources())))])

    def test_old_identity_missing_new_and_dynamic_extra_are_rejected(self):
        current={**deepcopy(self.old),**sources()}
        name=next(iter(self.old));current[name]['identity'][1]+=1
        with self.assertRaises(ValueError):self.validate(current,modules=[])
        current={**self.old,**sources()};del current[next(iter(sources()))]
        with self.assertRaises(ValueError):self.validate(current,modules=[])
        with self.assertRaises(ValueError):
            self.validate({**self.old,**sources()},modules=[SimpleNamespace(__file__=str(m.ROOT/'hidden.py'))])

    def test_early_stage_does_not_hide_later_imports(self):
        early={**self.old,**{str(m.ROOT/n):fp(m.ROOT/n) for n in m.NEW_SOURCE_NAMES[:6]}}
        self.assertEqual(len(self.validate(early,stage='native',modules=[])),273)
        with self.assertRaises(ValueError):
            self.validate(early,stage='native',modules=[SimpleNamespace(__file__=str(m.ROOT/m.NEW_SOURCE_NAMES[-1]))])

    def test_inventory_counts_all_created_implementations_even_if_not_imported(self):
        expected=sources()
        with patch.object(m.os.path,'lexists',return_value=True),patch.object(m,'pin',side_effect=lambda p,c:expected[str(p)]):
            self.assertEqual(m.implementation_inventory(),expected)
        with patch.object(m.os.path,'lexists',return_value=False):
            with self.assertRaises(ValueError):m.implementation_inventory()
        with patch.object(m.os.path,'lexists',return_value=True),patch.object(m,'pin',side_effect=lambda p,c:fp(p,m.EXTERNAL)):
            with self.assertRaises(ValueError):m.implementation_inventory()


class PoolTests(unittest.TestCase):
    def setUp(self):
        self.external=sources();self.doc=fp(m.DOC,m.DOC_BASE_BYTES+123)
        self.rows={str(m.C/'receipt.json.gz'):fp(m.C/'receipt.json.gz',2345)}

    def call(self,**kw):return m.pool_usage(self.rows,self.doc,self.external,**kw)

    def test_all_evidence_doc_fd_temporary_and_prospective_bytes_count(self):
        result=self.call(temporary_bytes=400,open_unlinked_bytes=500,prospective_bytes=600)
        self.assertEqual(result['current_bytes'],2345+123+400+500)
        self.assertEqual(result['current_source_bytes'],result['current_bytes'])
        self.assertEqual(result['projected_source_bytes'],result['current_bytes']+600)
        self.assertEqual(result['external_bytes'],15*101)
        self.assertEqual(result['old_pool_reused_bytes'],0)

    def test_source_and_physical_limits_remain_distinct_and_strict(self):
        remaining=m.SOURCE_POOL_BYTES-self.call()['current_source_bytes']
        self.assertEqual(self.call(prospective_bytes=remaining-1)['source_remaining_bytes'],1)
        with self.assertRaises(ValueError):self.call(prospective_bytes=remaining)
        name=str(m.C/'native.o');row=fp(name,12*m.MIB);self.rows[name]=row
        registry={name:dict(pin=row,kind='object')}
        with patch.object(m,'validate_binary',return_value=registry[name]):
            result=self.call(binary_registry=registry)
            self.assertEqual(result['current_bytes']-result['current_source_bytes'],12*m.MIB)
            with self.assertRaises(ValueError):
                self.call(binary_registry=registry,prospective_bytes=m.PHYSICAL_POOL_BYTES-result['current_bytes'])
        with self.assertRaises(ValueError):self.call()

    def test_unknown_path_or_missing_source_never_exempts_bytes(self):
        for key in ('temporary_bytes','open_unlinked_bytes','prospective_bytes'):
            for value in (True,-1,1.25):
                with self.subTest(key=key,value=value),self.assertRaises(ValueError):self.call(**{key:value})
        with self.assertRaises(ValueError):self.call(binary_registry={'unknown':dict(pin=fp('unknown'),kind='object')})
        self.rows={str(m.previous.C/'illegal'):fp(m.previous.C/'illegal')}
        with self.assertRaises(ValueError):self.call()
        self.rows={};self.external.pop(next(iter(self.external)))
        with self.assertRaises(ValueError):self.call()

    def test_frozen_document_allocation_and_external_full_bound(self):
        self.doc=fp(m.DOC,m.DOC_BASE_BYTES);self.doc['sha256']=m.DOC_BASE_SHA
        self.assertEqual(self.call()['document_growth_bytes'],0)
        self.doc['sha256']='b'*64
        with self.assertRaises(ValueError):self.call()
        self.doc=fp(m.DOC,m.DOC_BASE_BYTES-1)
        with self.assertRaises(ValueError):self.call()
        self.doc=fp(m.DOC,m.DOC_BASE_BYTES+1)
        self.external[next(iter(self.external))]['size_bytes']=m.EXTERNAL
        with self.assertRaises(ValueError):self.call()

    def test_registration_identity_kind_and_header_are_rechecked(self):
        path=m.C/'native.o';row=fp(path,4096)
        with patch.object(m,'pin',return_value=row),patch.object(m,'read_binary_header',return_value=header()):
            self.assertEqual(m.validate_binary(path,row),dict(pin=row,kind='object'))
        wrong=deepcopy(row);wrong['identity'][1]+=1
        with patch.object(m,'pin',return_value=wrong):
            with self.assertRaises(ValueError):m.validate_binary(path,row)
        for raw in (b'fake',header(cpu=7),header(kind=6),header(commands=0)):
            with patch.object(m,'pin',return_value=row),patch.object(m,'read_binary_header',return_value=raw):
                with self.assertRaises(ValueError):m.validate_binary(path,row)
        with patch.object(m,'pin',return_value=fp(m.C/'native.mod',4096)),patch.object(m,'read_binary_header',return_value=header()):
            with self.assertRaises(ValueError):m.validate_binary(m.C/'native.mod')


def product_case():
    work=m.C/'NATIVE_001_WORK';src=fp(work/'x.f90');obj=fp(work/'x.o',4096);exe=fp(work/'fixture',8192)
    compiler='/compiler';commands=[]
    for index,(inputs,output,flag) in enumerate((({src['path']:src},obj,['-c']),({obj['path']:obj},exe,[]))):
        commands.append(dict(kind='compiler',returncode=0,failure=None,launch_attempts=1,
            exit_status_observed=True,stdout_eof_observed=True,saved_stdout_exact_readback=True,
            raw_stdout_disk_bytes=0,elapsed_seconds=.1,wall_cap_seconds=20,cpu_cap_seconds=20,
            argv=[compiler,*flag,*inputs,'-o',output['path']],cwd=str(work),source_pins=inputs,
            product_pin=output,raw_status=0,pid=index+100,cleanup={}))
    value=dict(source_registrations={src['path']:src},products={p['path']:p for p in (obj,exe)},
               commands=commands,compiler_pin=dict(path=compiler))
    return value,work,{p['path']:p for p in (src,obj,exe)}


class ProductTests(unittest.TestCase):
    def run_case(self,value,work,pins):
        with ExitStack() as stack:
            stack.enter_context(patch.object(m,'pin',side_effect=lambda p,c:pins[str(p)]))
            stack.enter_context(patch.object(m,'verify_command_stdout',return_value={}))
            stack.enter_context(patch.object(m.historical,'validate_native_cleanup',return_value=55))
            stack.enter_context(patch.object(m,'validate_binary',side_effect=lambda p,e,c:
                dict(pin=e,kind='object' if Path(p).suffix=='.o' else 'executable')))
            return m.successful_products(value,work)

    def test_dictionary_products_in_neighboring_work_have_exact_lineage(self):
        value,work,pins=product_case();result=self.run_case(value,work,pins)
        self.assertEqual(set(result),set(value['products']))
        self.assertTrue(all(Path(name).is_relative_to(work) for name in result))

    def test_changed_input_missing_product_bad_argv_and_wrong_kind_reject(self):
        original,work,pins=product_case()
        mutations=(lambda x:x['source_registrations'].clear(),
            lambda x:x['products'].pop(next(iter(x['products']))),
            lambda x:x['commands'][0]['argv'].__setitem__(0,'/other-compiler'),
            lambda x:x['commands'][0].__setitem__('kind','fixture'),
            lambda x:x['commands'][1]['source_pins'][next(iter(x['commands'][1]['source_pins']))].__setitem__('sha256','c'*64))
        for mutate in mutations:
            value=deepcopy(original);mutate(value)
            with self.subTest(mutate=mutate),self.assertRaises(ValueError):self.run_case(value,work,pins)

    def test_unclosed_failed_or_retried_compiler_cannot_exempt_source(self):
        original,work,pins=product_case()
        for field,wrong in (('returncode',1),('returncode',False),('failure',{'error':'x'}),('launch_attempts',2),
            ('exit_status_observed',False),('stdout_eof_observed',False),('saved_stdout_exact_readback',False),
            ('raw_stdout_disk_bytes',100),('elapsed_seconds',20),('wall_cap_seconds',21),('cpu_cap_seconds',21),
            ('stream_finalization_errors',['failed']),('stdout_evidence_error',{'error':'failed'})):
            value=deepcopy(original);value['commands'][0][field]=wrong
            with self.subTest(field=field),self.assertRaises(ValueError):self.run_case(value,work,pins)

    def test_unknown_or_other_operation_artifact_is_not_reused(self):
        value,work,pins=product_case()
        with self.assertRaises(ValueError):self.run_case(value,m.C/'NATIVE_002_WORK',pins)
        value['products'][str(work/'unregistered.o')]=fp(work/'unregistered.o')
        with self.assertRaises(ValueError):self.run_case(value,work,pins)

    def test_original_compressed_stdout_is_verified_by_streamed_raw_hash(self):
        raw=b'ordinary compiler output\n';row=fp(m.C/'NATIVE_001'/'command.gz')
        command=dict(saved_stdout_pin=row,stdout_bytes=len(raw),stdout_sha256=hashlib.sha256(raw).hexdigest())
        with patch.object(m,'pin',return_value=row),patch.object(m.gzip,'open',return_value=io.BytesIO(raw)):
            self.assertEqual(m.verify_command_stdout(command),row)
        command['stdout_sha256']='f'*64
        with patch.object(m,'pin',return_value=row),patch.object(m.gzip,'open',return_value=io.BytesIO(raw)):
            with self.assertRaises(ValueError):m.verify_command_stdout(command)


class RetainedOperationTests(unittest.TestCase):
    def example(self):
        report_path=m.C/'NATIVE_001'/'RESULT.json.gz'
        old={str(m.ROOT/('retained%03d.py'%i)):fp(m.ROOT/('retained%03d.py'%i)) for i in range(267)}
        all_sources={**old,**sources()};closure=m.digest(all_sources)
        bridge=fp(m.BASELINE);bridge['sha256']=m.BASELINE_SHA
        tools={'fc':fp('/compiler'),'ps':fp('/bin/ps')};aliases={k:p['path'] for k,p in tools.items()}
        b=dict(source_pins=old,actual_tool_pins=tools,actual_tool_aliases=aliases)
        rp=fp(report_path);bp=fp(m.C/'BASIS_NATIVE_001.json.gz')
        failure=dict(type='ValueError',message='retained preparation failure')
        value=dict(schema='SPOT_TERMINAL_PREPARATION_VALIDATION_V1',status='STOPPED_TERMINAL_PREPARATION',
            mode='native',failure=failure,source_pins=all_sources,source_closure_sha256=closure,
            baseline_pin=bp,elapsed_seconds=2.,sampled_tree_peak_bytes=1000,conservative_tree_peak_bytes=2000,
            transport_started=False,execution_admitted=False,
            bound_tools=dict(clean_bridge_pin=bridge,aliases=aliases,resolved_paths=aliases,tool_pins=tools),
            compiler_pin={k:tools['fc'][k] for k in ('path','size_bytes','sha256')},
            ps_pin={k:tools['ps'][k] for k in ('path','size_bytes','sha256')})
        end=dict(status=value['status'],failure=failure,report_pin=rp,baseline_pin=bp,source_count=282,
            source_closure_sha256=closure,root_count=216,complete_root_count=221,
            budget=dict(elapsed_seconds=3.,peak_rss_bytes=3000),transport_started=False,execution_admitted=False)
        basis=dict(source_pins=all_sources,source_closure_sha256=closure,clean_bridge_pin=bridge)
        tool=dict(calls=[dict(exit_code=1,output=json.dumps(end))])
        content={str(report_path):(value,rp),str(m.C/'NATIVE_001_TOOL_RETURN.json'):(tool,fp('tool')),
                 bp['path']:(basis,bp)}
        return b,value,tool,content,report_path

    def run_case(self,b,content,report_path):
        product=str(m.C/'NATIVE_001_WORK'/'x.o');proved={product:dict(pin=fp(product),kind='object')}
        with ExitStack() as stack:
            stack.enter_context(patch.object(Path,'glob',return_value=[report_path]))
            stack.enter_context(patch.object(Path,'is_file',return_value=True))
            stack.enter_context(patch.object(Path,'resolve',autospec=True,side_effect=lambda p,**kw:p))
            stack.enter_context(patch.object(m,'read',side_effect=lambda p,c:content[str(p)]))
            stack.enter_context(patch.object(m,'verify'))
            stack.enter_context(patch.object(m.previous.previous.legacy,'validate_budget'))
            products=stack.enter_context(patch.object(m,'successful_products',return_value=proved))
            result=m.retained_binary_registry(base=b)
            self.assertEqual(products.call_args.args[1],m.C/'NATIVE_001_WORK')
            return result

    def test_failed_actual_operation_can_reuse_only_proved_neighbor_work_products(self):
        b,value,tool,content,path=self.example()
        result=self.run_case(b,content,path)
        self.assertEqual(len(result),1)
        self.assertEqual(value['status'],'STOPPED_TERMINAL_PREPARATION')
        self.assertEqual(tool['calls'][-1]['exit_code'],1)

    def test_unclosed_boolean_or_inconsistent_real_terminal_is_rejected(self):
        for mutation in (lambda t:t['calls'][-1].update(exit_code=True),
                         lambda t:t['calls'][-1].update(exit_code=0),
                         lambda t:t['calls'][-1].update(session_id=1),
                         lambda t:t['calls'][-1].update(output='{}\n'+t['calls'][-1]['output']),
                         lambda t:t['calls'].insert(0,dict(exit_code=0,output='{}'))):
            b,value,tool,content,path=self.example();mutation(tool)
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):self.run_case(b,content,path)

    def test_old267_identity_and_actual_compiler_origin_cannot_change(self):
        b,value,tool,content,path=self.example()
        value['bound_tools']['tool_pins']=deepcopy(value['bound_tools']['tool_pins'])
        value['bound_tools']['tool_pins']['fc']['sha256']='b'*64
        with self.assertRaises(ValueError):self.run_case(b,content,path)
        b,value,tool,content,path=self.example()
        value['source_pins']=deepcopy(value['source_pins']);value['source_pins'][next(iter(b['source_pins']))]['sha256']='b'*64
        with self.assertRaises(ValueError):self.run_case(b,content,path)


class BoundaryTests(unittest.TestCase):
    def test_old_inventory_and_document_archive_are_not_skipped(self):
        b=dict(old_basis={},anchors={},pure_pool_directory_identity=[1],pure_pool_inventory={'retained':'pins'},
            scope_pin=fp('scope'),closeout_retention_pin=fp('retention'),closeout_tool_pin=fp('tool'),
            source_pins={'old':fp('old')})
        with ExitStack() as stack:
            stack.enter_context(patch.object(m,'validate_base',return_value=b))
            scan=stack.enter_context(patch.object(m.previous,'verify_retained',return_value={'root_count':215}))
            stack.enter_context(patch.object(Path,'lstat',return_value=object()))
            stack.enter_context(patch.object(m,'identity',return_value=[1]))
            inventory=stack.enter_context(patch.object(m.previous,'inventory'))
            verify=stack.enter_context(patch.object(m,'verify'))
            archive=stack.enter_context(patch.object(m,'archived_document',return_value={'verified':True}))
            result=m.verify_retained(b)
            scan.assert_called_once();inventory.assert_called_once();archive.assert_called_once()
            self.assertEqual(verify.call_count,4);self.assertTrue(result['every_old_root_and_reserve_retained'])
            inventory.side_effect=ValueError('changed old tree')
            with self.assertRaises(ValueError):m.verify_retained(b)

    def test_build_archive_whitelist_and_walk_errors_fail_closed(self):
        role='build';path=Path(m.PATHS[role]);archive=path/'lib.a'
        info=SimpleNamespace(st_mode=stat.S_IFREG|0o600,st_nlink=1,st_size=100)
        folder=SimpleNamespace(st_mode=stat.S_IFDIR|0o700,st_nlink=1,st_size=0)
        backend=m.historical.historical.old.previous
        with ExitStack() as stack:
            stack.enter_context(patch.object(m.os.path,'lexists',side_effect=lambda p:Path(p)==path))
            # Autospec supplies the Path instance for this pure fake filesystem.
            stack.enter_context(patch.object(Path,'resolve',autospec=True,side_effect=lambda p:p))
            stack.enter_context(patch.object(Path,'lstat',autospec=True,side_effect=lambda p:folder if p==path else info))
            stack.enter_context(patch.object(m,'identity',side_effect=lambda x:(x.st_mode,x.st_size)))
            stack.enter_context(patch.object(m.os,'walk',return_value=[(str(path),[],['lib.a'])]))
            stack.enter_context(patch.object(backend,'binary_content',return_value=True))
            result=m.scan_roles();self.assertEqual(result[role]['bytes'],100);self.assertEqual(result[role]['source_bytes'],0)
        def denied(root,**kw):
            kw['onerror'](PermissionError('unreadable role'))
            return []
        with patch.object(m.os.path,'lexists',return_value=True),\
             patch.object(Path,'resolve',autospec=True,side_effect=lambda p:p),\
             patch.object(Path,'lstat',return_value=folder),patch.object(m.os,'walk',side_effect=denied):
            with self.assertRaises(PermissionError):m.scan_roles()


if __name__=='__main__':unittest.main()
