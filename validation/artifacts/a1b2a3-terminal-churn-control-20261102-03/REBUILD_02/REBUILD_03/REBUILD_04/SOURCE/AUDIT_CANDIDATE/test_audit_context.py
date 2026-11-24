"""Memory-only audit-context boundary tests; no process or filesystem mutation."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import audit_context as m


from a1b2a3_identity_recertification import Refusal

def pin(path,size=1,sha='a'*64):
    return dict(path=str(path),size_bytes=size,sha256=sha,identity=[1,2,33188,1,size,3,3])


def source_fixture():
    original={str(m.r.ROOT/'synthetic'/('old-'+str(i)+'.py')):pin(m.r.ROOT/'synthetic'/('old-'+str(i)+'.py')) for i in range(380)}
    sources=dict(deepcopy(original),**{name:pin(name,2) for name in m.r.new_source_paths()})
    candidates={name:pin(name,3) for name in m.NEW_PATHS}
    return dict(original_source_pins=original,source_pins=sources),sources,candidates


class Clock:
    def __init__(self):self.now=101.;self.process=17;self.checks=0
    def __call__(self):return self.now
    def pid(self):return self.process
    def check(self):self.checks+=1
    def context(self,phase='before',owner=100.):
        return m.PhaseContext(self.check,owner,phase,clock=self,pid=self.pid)


class CacheTests(unittest.TestCase):
    def test_once_validates_one_loader_and_never_crosses_instances(self):
        c=Clock();ctx=c.context();calls=[]
        def load():calls.append(1);return {'source':{'sha256':'a'*64}}
        first=ctx.once('basis',load)
        self.assertEqual(ctx.once('basis',load),first)
        self.assertEqual(calls,[1]);self.assertEqual(ctx.metrics['basis'],1)
        other=c.context('after');other.once('basis',load)
        self.assertEqual(calls,[1,1]);self.assertGreater(c.checks,0)

    def test_phase_pid_owner_and_invocation_mutation_refused(self):
        for field in ('phase','owner_started','entered','pid'):
            c=Clock();ctx=c.context();ctx.once('base',lambda:{'version':1})
            if field=='pid':c.process+=1
            else:setattr(ctx,field,'after' if field=='phase' else getattr(ctx,field)+1)
            with self.subTest(field=field),self.assertRaises(Refusal):ctx.once('base',lambda:None)

    def test_closed_context_rejects_read_verify_and_cached_lookup(self):
        c=Clock();ctx=c.context();item=pin('/synthetic/source')
        with patch.object(m.p,'verify',side_effect=lambda value,check,**kw:check()):
            ctx.verify(item);ctx.once('base',lambda:{'version':1});ctx.close()
            for operation in (lambda:ctx.once('base',lambda:None),lambda:ctx.verify(item),
                              lambda:ctx.read('/synthetic/evidence'),ctx.checkpoint,ctx.close):
                with self.assertRaises(Refusal):operation()

    def test_cached_decode_seal_rejects_mutation_on_hit_and_close(self):
        for operation in ('hit','close'):
            c=Clock();ctx=c.context();value=ctx.once('native',lambda:{'raw':{'returncode':0}})
            value['raw']['returncode']=7
            with self.subTest(operation=operation),self.assertRaises(Refusal):
                ctx.once('native',lambda:None) if operation=='hit' else ctx.close()

    def test_close_seal_work_remains_inside_original_twenty_seconds(self):
        c=Clock();ctx=c.context();ctx.once('native',lambda:{'raw_status':0})
        original=m.digest
        def slow(value):c.now+=20.;return original(value)
        with patch.object(m,'digest',side_effect=slow),self.assertRaises(Refusal):ctx.close()
        self.assertFalse(ctx.closed)

    def test_partial_loader_failure_never_becomes_cached_success(self):
        c=Clock();ctx=c.context()
        with self.assertRaises(ValueError):ctx.once('native',lambda:(_ for _ in ()).throw(ValueError('invalid raw status')))
        self.assertNotIn('native',ctx.cache);self.assertNotIn('native',ctx.pending)
        self.assertNotIn('native',ctx.metrics)
        with self.assertRaisesRegex(Refusal,'recursive'):
            ctx.once('recursive',lambda:ctx.once('recursive',lambda:{}))

    def test_worker_and_original_deadlines_are_independent_strict_limits(self):
        for phase,owner,elapsed in (('before',100.,20.),('after',100.,20.),('before',-189.,0.),('after',-199.,0.)):
            c=Clock();ctx=c.context(phase,owner);c.now+=elapsed
            with self.subTest(phase=phase,owner=owner,elapsed=elapsed),self.assertRaises(Refusal):ctx.checkpoint()
        c=Clock();ctx=c.context();c.now=100.
        with self.assertRaises(Refusal):ctx.checkpoint()
        with self.assertRaises(Refusal):c.context('prepare')
        with self.assertRaises(Refusal):c.context(owner=True)

    def test_pin_roles_do_not_share_tool_exception_and_conflict_is_rejected(self):
        c=Clock();ctx=c.context();item=pin('/synthetic/tool');calls=[]
        def verify(value,check,*,tool=False):check();calls.append((deepcopy(value),tool))
        with patch.object(m.p,'verify',side_effect=verify):
            ctx.verify(item);ctx.verify(item);ctx.verify(item,tool=True)
            self.assertEqual([flag for _,flag in calls],[False,True])
            changed=deepcopy(item);changed['sha256']='b'*64
            with self.assertRaises(Refusal):ctx.verify(changed)
            c.process+=1
            with self.assertRaises(Refusal):ctx.verify(item,tool=True)

    def test_mutated_verified_pin_cannot_escape_close_seal(self):
        c=Clock();ctx=c.context();item=pin('/synthetic/source')
        with patch.object(m.p,'verify',side_effect=lambda value,check,**kw:check()):ctx.verify(item)
        item['identity'][1]+=1
        with self.assertRaises(Refusal):ctx.close()

    def test_actual_read_is_once_but_fresh_end_verification_detects_changed_bytes(self):
        c=Clock();ctx=c.context();name='/synthetic/native.json';state={'raw':b'{"raw_status":0}'};reads=[]
        def current():return pin(name,len(state['raw']),hashlib.sha256(state['raw']).hexdigest())
        def read(path,check):check();reads.append(str(path));return json.loads(state['raw']),current()
        def verify(value,check,**kw):check();m.need(value==current(),'actual bytes or inode changed')
        with patch.object(m.p,'read',side_effect=read),patch.object(m.p,'verify',side_effect=verify):
            value,expected=ctx.read(name);ctx.read(name)
            self.assertEqual(reads,[name]);self.assertEqual(value,{'raw_status':0})
            state['raw']=b'{"raw_status":7}'
            # A decoded cache is not a fresh I/O check. The production end fence
            # explicitly re-verifies every read pin with the ordinary verifier.
            self.assertEqual(ctx.read(name)[0],{'raw_status':0})
            for item in ctx.read_pins.values():
                with self.assertRaises(Refusal):m.p.verify(item,ctx.checkpoint)


class SourceScopeTests(unittest.TestCase):
    def test_original390_and_exact_two_audit_sources_remain_distinct(self):
        base,sources,extra=source_fixture();original=deepcopy(sources)
        self.assertIs(m.validate_stored_sources(base,sources),sources)
        value=m.validate_union(sources,extra,modules=[SimpleNamespace(__file__=next(iter(extra)))])
        self.assertEqual(len(value),392);self.assertEqual(sources,original)
        self.assertEqual(set(value)-set(sources),m.NEW_PATHS)
        with self.assertRaises(Refusal):m.validate_stored_sources(base,value)

    def test_unknown_import_missing_extra_and_budget_overflow_rejected(self):
        _,sources,extra=source_fixture()
        with self.assertRaises(Refusal):m.validate_union(sources,extra,modules=[SimpleNamespace(__file__=str(m.r.ROOT/'unknown.py'))])
        for kind in ('old-missing','new-missing','extra','budget','collision'):
            old=deepcopy(sources);new=deepcopy(extra)
            if kind=='old-missing':old.pop(next(iter(old)))
            elif kind=='new-missing':new.pop(next(iter(new)))
            elif kind=='extra':new['/synthetic/unlisted.py']=pin('/synthetic/unlisted.py')
            elif kind=='budget':
                item=next(iter(new.values()));item['size_bytes']=m.MAX_SOURCE_BYTES;item['identity'][4]=m.MAX_SOURCE_BYTES
            else:
                old.pop(next(iter(old)));name=next(iter(new));old[name]=deepcopy(new[name])
            with self.subTest(kind=kind),self.assertRaises(Refusal):m.validate_union(old,new,modules=[])

    def test_full_pin_identity_cannot_be_replaced_by_compact_or_false_fields(self):
        for scope in ('old','new'):
            for field in ('sha256','identity','size','mode','path'):
                _,old,new=source_fixture();item=next(iter((old if scope=='old' else new).values()))
                if field=='sha256':item['sha256']='z'*64
                elif field=='identity':item.pop('identity')
                elif field=='size':item['identity'][4]+=1
                elif field=='mode':item['identity'][2]=0o040755
                else:item['path']='/synthetic/different.py'
                with self.subTest(scope=scope,field=field),self.assertRaises(Refusal):m.validate_union(old,new,modules=[])

    def test_dynamic_module_guard_uses_current_resolved_identity(self):
        _,old,new=source_fixture();module=SimpleNamespace(__file__=str(m.r.ROOT/'alias.py'))
        target=Path(next(iter(old)))
        with patch.object(Path,'resolve',lambda path,*args,**kwargs:target):
            self.assertEqual(len(m.validate_union(old,new,modules=[module])),392)
        with patch.object(Path,'resolve',lambda path,*args,**kwargs:m.r.ROOT/'unlisted.py'):
            with self.assertRaisesRegex(Refusal,'undeclared audit import'):
                m.validate_union(old,new,modules=[module])

    def test_stored_original_sources_cannot_drift_or_gain_new_qualification(self):
        base,value,_=source_fixture()
        for kind in ('hash','inode','missing','count','new-extra'):
            changed=deepcopy(value);key=next(iter(changed))
            if kind=='hash':changed[key]['sha256']='b'*64
            elif kind=='inode':changed[key]['identity'][1]+=1
            elif kind=='missing':changed.pop(key)
            elif kind=='count':base2=deepcopy(base);base2['original_source_pins'].pop(key)
            else:changed[next(iter(m.NEW_PATHS))]=pin(next(iter(m.NEW_PATHS)))
            with self.subTest(kind=kind),self.assertRaises(Refusal):
                m.validate_stored_sources(base2 if kind=='count' else base,changed)


class LiveBudgetTests(unittest.TestCase):
    def clean(self):
        return dict(forecast=dict(values=dict(m.r.FIXED_VALUES,projected_free_after_reserves_bytes=40*2**30),
            gates=dict.fromkeys(('fresh','source','history','free','output','control','log'),True)),
            fd_observation=dict(bytes=0),filesystem_free_bytes=80*2**30)

    def test_cached_frozen_basis_does_not_fix_live_fd_or_free_observations(self):
        c=Clock();ctx=c.context();base=ctx.once('base',self.clean)
        first=m.r.forecast(base,current_free=80*2**30,materialized_delta=0,open_unlinked_bytes=0)
        second=m.r.forecast(ctx.once('base',self.clean),current_free=80*2**30-8192,materialized_delta=0,open_unlinked_bytes=4096)
        self.assertEqual(second['values']['projected_fresh_bytes']-first['values']['projected_fresh_bytes'],4096)
        self.assertEqual(first['values']['projected_free_after_reserves_bytes']-second['values']['projected_free_after_reserves_bytes'],8192)
        self.assertEqual(first['root_count'],228);self.assertEqual(first['resource_caps'],m.r.CAPS)

    def test_all_existing_budget_gates_and_original_reserves_remain_required(self):
        for gate in self.clean()['forecast']['gates']:
            bad=self.clean();bad['forecast']['gates'][gate]=False
            with self.subTest(gate=gate),self.assertRaises(Refusal):m.r.forecast(bad,current_free=80*2**30,materialized_delta=0,open_unlinked_bytes=0)
        for field in m.r.FIXED_VALUES:
            bad=self.clean();bad['forecast']['values'][field]-=1
            with self.subTest(field=field),self.assertRaises(Refusal):m.r.forecast(bad,current_free=80*2**30,materialized_delta=0,open_unlinked_bytes=0)
        value=m.r.forecast(self.clean(),current_free=1,materialized_delta=0,open_unlinked_bytes=0)
        self.assertFalse(value['gates']['free'])

    def test_original_native_source_and_budget_predicates_are_still_real(self):
        _,sources,_=source_fixture()
        budget=dict(elapsed_seconds=1.,worker_elapsed_seconds=1.,peak_rss_bytes=2**20,wall_cap_seconds=300,
            work_cap_seconds=290,rss_cap_bytes=512*2**20,threads=1,worker_cap_seconds=None,finalization_only=False)
        value=dict(status=m.p.NATIVE_STATUS,source_count=390,source_pins=sources,source_closure_sha256=m.digest(sources),
            transport_started=False,all_children_reaped=True,full_build_started=False,elapsed_seconds=.5,
            peak_process_tree_bytes=2**19,budget=budget)
        end=dict(status=m.p.NATIVE_STATUS,budget=deepcopy(budget))
        self.assertIs(m.p.validate_qualified_report(value,end,sources,native=True),value)
        for kind in ('source','status','raw','build','rss','time','terminal-coverage'):
            bad=deepcopy(value);terminal=deepcopy(end)
            if kind=='source':bad['source_count']=392
            elif kind=='status':bad['status']='PASS_OTHER'
            elif kind=='raw':bad['all_children_reaped']=False
            elif kind=='build':bad['full_build_started']=True
            elif kind=='rss':bad['budget']['peak_rss_bytes']=512*2**20
            elif kind=='time':bad['budget']['elapsed_seconds']=300.
            else:terminal['budget']['elapsed_seconds']=.9
            with self.subTest(kind=kind),self.assertRaises(Refusal):m.p.validate_qualified_report(bad,terminal,sources,native=True)


class FenceTests(unittest.TestCase):
    def fixture(self):
        rows={};targets={};links={}
        def info(ino,mode=0o100644,size=7):
            return SimpleNamespace(st_dev=1,st_ino=ino,st_mode=mode,st_nlink=1,st_size=size,
                st_mtime_ns=100,st_ctime_ns=101,st_uid=501,st_gid=20)
        rows['/synthetic/root']=info(1,0o40755)
        rows['/synthetic/root/file']=info(2)
        rows['/synthetic/root/link']=info(3,0o120777)
        targets['/synthetic/root/link']=info(4);links['/synthetic/root/link']='../retained'
        return rows,targets,links,info

    def fence(self,rows,targets,links,roots=('/synthetic/root','/synthetic/absent'),walk_error=None):
        def ls(path):return deepcopy(rows[str(path)])
        def st(path):return deepcopy(targets.get(str(path),rows[str(path)]))
        def walk(root,**kwargs):
            if walk_error:kwargs['onerror'](walk_error)
            return iter([(str(root),[],['file','link'])])
        with patch.object(m.os.path,'lexists',side_effect=lambda p:str(p) in rows),\
             patch.object(Path,'lstat',ls),patch.object(Path,'stat',st):
            # Only OS entry points are substituted; the actual sorted walk,
            # link-target metadata and digest logic execute unchanged.
            with patch.object(Path,'is_dir',lambda path:str(path)=='/synthetic/root'),\
                 patch.object(Path,'is_symlink',lambda path:str(path) in links),\
                 patch.object(m.os,'readlink',side_effect=lambda path:links[str(path)]),\
                 patch.object(m.os,'walk',side_effect=walk):
                return m.metadata_fence(roots)

    def test_fresh_fence_covers_absence_content_identity_and_symlink_target(self):
        rows,targets,links,info=self.fixture();first=self.fence(rows,targets,links)
        self.assertEqual(first['root_count'],2);self.assertEqual(first['entries'],4)
        for kind in ('inode','size','ctime','link','target','new-root'):
            changed=deepcopy(rows);target=deepcopy(targets);names=dict(links)
            if kind=='inode':changed['/synthetic/root/file'].st_ino+=1
            elif kind=='size':changed['/synthetic/root/file'].st_size+=1
            elif kind=='ctime':changed['/synthetic/root/file'].st_ctime_ns+=1
            elif kind=='link':names['/synthetic/root/link']='../another'
            elif kind=='target':target['/synthetic/root/link'].st_ino+=1
            else:changed['/synthetic/absent']=info(7)
            with self.subTest(kind=kind):self.assertNotEqual(self.fence(changed,target,names),first)

    def test_walk_errors_and_duplicate_roots_never_become_partial_pass(self):
        rows,targets,links,_=self.fixture()
        with self.assertRaises(PermissionError):self.fence(rows,targets,links,walk_error=PermissionError('denied'))
        with self.assertRaises(Refusal):self.fence(rows,targets,links,roots=('/synthetic/root','/synthetic/root'))

    def test_full_228_declared_roots_are_not_replaced_by_small_cached_subset(self):
        roots=[f'/synthetic/retained-{i}' for i in range(228)]
        with patch.object(m.os.path,'lexists',return_value=False),patch.object(Path,'is_dir',return_value=False):
            value=m.metadata_fence(roots)
            smaller=m.metadata_fence(roots[:-1])
        self.assertEqual((value['entries'],value['root_count']),(228,228))
        self.assertNotEqual(value,smaller)


if __name__=='__main__':unittest.main()
