#!/usr/bin/env python3
"""No native processes: logging-only derivation and candidate guard regressions."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import upstream276_build as p


class Upstream276BuildTests(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(subprocess,'Popen',side_effect=AssertionError('no native')))
        self.stack.enter_context(patch.object(os,'system',side_effect=AssertionError('no native')))

    def test_every_original_byte_and_order_is_preserved(self):
        manifest,changed,proof=p.source_plan()
        self.assertEqual(set(proof),{'src/FLU.f','src/FLUDRV.f','src/FLU2DR64.f','src/SPOF64.f','runtime/a1b2a3/overlay/SPOT1P64.f90'})
        self.assertEqual(sum(r['inserted_calls'] for r in proof.values()),153)
        for name in proof:
            recovered=p.erase_insertions(changed[name])
            self.assertEqual(recovered,(p.ROOT/name).read_bytes())
        original=json.loads(p.BASE_MANIFEST.read_text())
        self.assertEqual(manifest['dragon_link_order'],original['dragon_link_order'])
        self.assertEqual([r for r in manifest['sources'] if r['role']=='dragon_overlay' and not r['path'].endswith('SPOT1P64.f90')],
            [r for r in original['sources'] if r['role']=='dragon_overlay' and not r['path'].endswith('SPOT1P64.f90')])

    def test_anchor_drift_and_unapproved_file_are_refused(self):
        data=(p.ROOT/'src/FLU.f').read_bytes()
        with self.assertRaisesRegex(RuntimeError,'nonunique insertion anchor'):
            p.derive_source('src/FLU.f',data.replace(b'IF(NENTRY.LE.1)',b'IF(NENTRY.LT.2)'))
        with self.assertRaisesRegex(RuntimeError,'unapproved diagnostic source'):
            p.derive_source('src/OTHER.f',data)

    def test_source_plan_has_only_five_changes_and_one_logger(self):
        manifest,changed,_=p.source_plan()
        original=json.loads(p.BASE_MANIFEST.read_text())
        old={r['destination']:r for r in original['sources']}
        differences=[r for r in manifest['sources'] if r!=old.get(r['destination'])]
        self.assertEqual(len(differences),6)
        self.assertEqual({r['path'] for r in differences},set(changed))

    def test_real_checks_are_after_values_and_actual_decision_branches(self):
        _,changed,_=p.source_plan(); s=changed['src/FLU2DR64.f'].decode()
        self.assertIn("      ITERF_LAST=ITERF\n"+p.block('      CALL SPOT_GROUPED_DUMP(IT,JT,IGDEBO,NGRP,EINR_LAST)','      CALL SPOT_SOURCE_DUMP(IT,JT)','      CALL SPOT_DFLOW_DUMP(IT,JT)','      CALL SPOT_UPSTR_DUMP(IT,JT)','      CALL SPOT_UP306_DUMP(IT,JT)','      CALL SPOT_UP303_DUMP(IT,JT)','      CALL SPOT_UP300_DUMP(IT,JT)','      CALL SPOT_UP297_DUMP(IT,JT)','      CALL SPOT_UP294_DUMP(IT,JT)','      CALL SPOT_UP291_DUMP(IT,JT)','      CALL SPOT_UP288_DUMP(IT,JT)','      CALL SPOT_UP285_DUMP(IT,JT)','      CALL SPOT_UP282_DUMP(IT,JT)','      CALL SPOT_UP279_DUMP(IT,JT)','      CALL SPOT_UP276_DUMP(IT,JT)')+p.inner('INNER_CHECK'),s)
        self.assertIn("         IINR_STATE=1\n"+p.inner('INNER_PASS'),s)
        self.assertIn("      IINR_STATE=3\n"+p.inner('INNER_CAP','ITERF_LAST'),s)
        self.assertIn(p.outer('OUTER_PASS')+p.call('OUTER_END','IT')+'         GO TO 410\n',s)
        self.assertIn('  400 CONTINUE\n'+p.outer('OUTER_CAP','IEXTF'),s)
        self.assertIn("      EINN=0.0\n      ICHAR=ICHAR+1\n",s)

    def test_all_iterations_observed_with_hard_log_cap(self):
        logger=p.LOGGER.read_text()
        self.assertEqual(p.MAX_EVENTS,8192)
        self.assertTrue(p.PROTOCOL['every_outer_and_inner'])
        self.assertIn('if(sequence >= MAX_EVENTS) return',logger)
        self.assertIn("out_event='TRACE_LIMIT'",logger)
        self.assertIn('flush(6)',logger)
        self.assertIn('call system_clock(clock_count,clock_rate)',logger)
        self.assertLess(740*7+32,8192)
        self.assertNotIn('mod(jt',logger.split('module SPOT_UPSTR_MOD',1)[0].lower())
        self.assertIn('double precision, intent(in) :: einn,eext,eunk',logger)
        self.assertIn('real, intent(in) :: epsinr,epsout,epsunk',logger)

    def test_group_capture_precedes_overwrite_and_ratio_is_original_value(self):
        _, changed, _ = p.source_plan(); s = changed['src/FLU2DR64.f'].decode()
        capture = p.block('      CALL SPOT_GROUPED_CAPTURE(IT,JT,IG,NGRP,NREG,NUNKNO,',
            '     & KEYFLX(1,1,1),FLUX(1,IG,6),FLUX(1,IG,7),GINN,FINN)')
        self.assertIn(capture+'      FLUX(:NUNKNO,IG,5)=FLUX(:NUNKNO,IG,6)\n', s)
        self.assertIn('      GINN=GINN/FINN\n'+p.block('      CALL SPOT_GROUPED_RATIO(IT,JT,IG,GINN)'), s)
        self.assertIn('     & MOD(JT-1,NCTOT).GE.NCPTM)', s)
        self.assertEqual(p.PROTOCOL['full_snapshots_outer1'], [1,25,38])
        self.assertLess(740*5+3*(370-3),8192)

    def test_group_logger_only_reads_dynamic_native_arrays(self):
        logger=p.LOGGER.read_text()
        self.assertIn('key(nreg)',logger)
        self.assertIn('old(nunk),new(nunk),numer,denom',logger)
        self.assertIn('do ir=1,nreg',logger)
        self.assertIn('maximum=max(maximum,records(ig)%ratio)',logger)
        self.assertIn('maximum==einn',logger)
        self.assertIn('maxdiff==numer.and.maxden==denom',logger)
        self.assertIn('full=it==1.and.any(jt==[1,25,38])',logger)
        self.assertIn("'SPOT_RESIDUAL_V1 seq='",logger)
        self.assertIn("'SPOT_GROUPED_V1 seq='",logger)

    def test_candidate_rejects_wrong_status_before_any_process(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d).resolve()
            (path/'candidate_manifest.json').write_text(json.dumps({'schema':p.SCHEMA,'status':'PASS'}))
            with self.assertRaisesRegex(RuntimeError,'wrong diagnostic candidate'):
                p.validate_candidate(path)

    def test_candidate_rejects_physical_claim(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d).resolve()
            (path/'candidate_manifest.json').write_text(json.dumps({'schema':p.SCHEMA,
                'status':p.STATUS,'qualification':dict(p.QUALIFICATION,physics_qualified=True)}))
            with self.assertRaisesRegex(RuntimeError,'qualification changed'):
                p.validate_candidate(path)

    def test_successful_synthetic_stage_seals_all_provenance_and_is_readable(self):
        # Exercise packaging with seven tiny synthetic runtime artifacts, without
        # compiling or accepting them as a scientific runtime.
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();output=root/'built';(output/'runtime').mkdir(parents=True)
            runtime={}
            for name in p.RUNTIME_NAMES:
                path=output/'runtime'/name;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(('synthetic '+name).encode());runtime[name]=p.pin(path)
            manifest={'synthetic':True};changed={'src/SYNTHETIC.f':b'synthetic source'};proof={'synthetic':True}
            report=dict(status='PASS_SOURCE_BUILD_NO_TRANSPORT',transport_executed=False,
                source_manifest={'sha256':p.sha_bytes(p.json_bytes(manifest))},builder=p.pin(p.BASE_BUILDER),
                runtime_files=runtime,commands=[])
            (output/'build_report.json').write_bytes(p.json_bytes(report))
            import contextlib,io
            with patch.object(p,'source_plan',return_value=(manifest,changed,proof)),contextlib.redirect_stdout(io.StringIO()):
                p.stage(output,root/'candidate')
                sealed=p.validate_candidate(root/'candidate')
            self.assertEqual(sealed['provenance_pins']['previous_logger'],p.pin(p.PREVIOUS_LOGGER))
            self.assertEqual(sealed['provenance_pins']['previous_builder'],p.pin(p.PREVIOUS_BUILDER))
            self.assertFalse(sealed['qualification']['transport_executed'])
            self.assertEqual(set(sealed['runtime_files']),set(p.RUNTIME_NAMES))

    def test_stage_rejects_existing_output(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(RuntimeError,'fresh absolute path'):
                p.stage(Path('/unused'),Path(d).resolve())

    def test_pin_rejects_symlink_and_hardlink(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve(); a=root/'a'; a.write_bytes(b'x')
            b=root/'b'; b.symlink_to(a)
            with self.assertRaisesRegex(RuntimeError,'symlink'): p.pin(b)
            b.unlink(); os.link(a,b)
            with self.assertRaisesRegex(RuntimeError,'single regular'): p.pin(a)


    def test_actual_overlay_and_source_hooks_are_read_only_insertions(self):
        _,changed,proof=p.source_plan()
        s=changed['src/FLU2DR64.f'].decode()
        self.assertLess(s.index('CALL SPOT_SOURCE_ARGMAX'),s.index('FLUX(:NUNKNO,IG,6)=FLUX(:NUNKNO,IG,7)'))
        self.assertLess(s.index('CALL SPOT_SOURCE_DOOR'),s.index('CALL SPOF64(KPSYS'))
        q=changed['runtime/a1b2a3/overlay/SPOT1P64.f90'].decode()
        self.assertIn('call SPOT_SOURCE_MODAL(igroup',q)
        self.assertLess(q.index('call SPOT_SOURCE_MODAL'),q.index('deallocate(opposite,modal_cour'))
        self.assertEqual(proof['runtime/a1b2a3/overlay/SPOT1P64.f90']['inserted_calls'],14)
        logger=p.LOGGER.read_text().split('module SPOT_SOURCE_MOD',1)[1]
        self.assertNotIn('intent(out)',logger.split('module SPOT_DFLOW_MOD',1)[0].lower())
        self.assertNotIn('intent(inout)',logger.lower())
        self.assertIn('donors(jg,ir,k)=dble(xs(ix))*flux(ind,jg)',logger)
        self.assertIn('mm(l)=mm(l)+dn(l,n)*cell(n,1,z)',logger)

    def test_source_budget_covers_all_first_outer_inner_steps(self):
        self.assertEqual(p.PROTOCOL['source_max_events'],16384)
        self.assertLess(740*20+12*20,16384)
        s=p.LOGGER.read_text()
        self.assertIn('MAX_SOURCE_EVENTS=16384',s)
        self.assertIn('groups(k)==313.or.(it==1.and.any(jt==[1,25,38]))',s)
        self.assertIn("call add_s('event','TRACE_LIMIT')",s)
        self.assertIn('if(source_seq>=MAX_SOURCE_EVENTS) return',s)
        self.assertIn('sexpect=-dh(ir,k)*buckling*outer_flux(ir,k)',s)
        self.assertIn("call add_s('space',space)",s)

    def test_upstream_sampling_and_global_byte_budget(self):
        self.assertTrue(p.QUALIFICATION['iteration_sampling'])
        self.assertTrue(p.QUALIFICATION['upstream276_iteration_sampling'])
        self.assertTrue(p.QUALIFICATION['preceding_streams_preserved'])
        self.assertEqual(p.PROTOCOL['upstream276_max_events'],4096)
        self.assertEqual(p.PROTOCOL['upstream276_max_bytes'],4*1024**2)
        selected=[j for j in range(1,741) if j<=64 or j%16 in (0,1)]
        self.assertEqual(selected[:65],list(range(1,66)))
        self.assertLess(len(selected)*23,4096)
        self.assertEqual(p.PROTOCOL['total_log_bytes'],32*1024**2)
        self.assertLess(64*23,4096)
        logger=p.LOGGER.read_text().split('module SPOT_UP276_MOD',1)[1]
        self.assertIn('byte_count+len_trim(line)+1+256>MAX_BYTES',logger)
        self.assertIn('byte_count=byte_count+len_trim(line)+1',logger)
        self.assertIn('printed_it==it.and.printed_jt+1==jt',logger)
        self.assertIn('if(any(group(:NC)==j)) cycle',logger)

    def test_removing_only_new_calls_recovers_prior_derived_sources(self):
        import importlib.util,re
        spec=importlib.util.spec_from_file_location('prior_upstream_builder',p.HERE/'upstream279_build.py')
        prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)
        _,old,old_proof=prior.source_plan();_,new,new_proof=p.source_plan()
        pattern=rb'(?m)^(?:      CALL|  call) SPOT_UP276_[^\n]*\n(?:(?:     & |    & )[^\n]*\n)*'
        self.assertEqual(sum(row['inserted_calls'] for row in new_proof.values())-
                         sum(row['inserted_calls'] for row in old_proof.values()),8)
        for name in new_proof:
            self.assertEqual(re.sub(pattern,b'',new[name]),old[name])
            self.assertEqual(p.erase_new_insertions(new[name]),old[name])
            self.assertEqual(new_proof[name]['previous_derived_sha256'],p.sha_bytes(old[name]))

    def test_previous_fifteen_stream_logger_is_exact_prefix(self):
        previous=(p.HERE/'upstream279_logger.f90').read_bytes()
        self.assertTrue(p.LOGGER.read_bytes().startswith(previous))
        self.assertEqual(p.PROTOCOL['donorflow_max_events'],16384)
        self.assertLess(740*18,16384)
        s=p.source_plan()[1]['src/FLU2DR64.f'].decode()
        self.assertIn('FLUX(:NUNKNO,IGDEB:NGRP,7)=FLUX(:NUNKNO,IGDEB:NGRP,6)\n'+
                      '      CALL SPOT_DFLOW_START',s)
        self.assertLess(s.index('CALL SPOT_DFLOW_AFTER'),s.index('FLUX(:NUNKNO,IG,6)=FLUX(:NUNKNO,IG,7)'))
        logger=p.LOGGER.read_text()
        self.assertIn('if(has_previous) previous_match=all(old==previous)',logger)
        self.assertIn('if(.not.all(flux(keys(i),:)==old(i,:)))',logger)
        self.assertIn('mold(j)=mold(j)+f*(xs(j,i,k)*old(i,j))',logger)
        self.assertIn('mnext(j)=mnext(j)+f*(xs(j,i,k)*new(i,j))',logger)
        self.assertIn('oldmodal(k)=oldmodal(k)/coeff(1,k)',logger)


    def test_feedback_partition_and_public_inputs_only(self):
        self.assertEqual(p.PROTOCOL['upstream276_groups'], [274,275,276])
        self.assertEqual(p.PROTOCOL['recipient_groups'], [277,278,279])
        self.assertEqual(p.PROTOCOL['feedback_donors'], [280,281])
        self.assertEqual(p.PROTOCOL['feedback_recipients'], [274,275,276,277,278,279])
        self.assertEqual(p.PROTOCOL['external_group_count'],367)
        self.assertTrue(p.PROTOCOL['feedback_included_in_external'])
        s=p.LOGGER.read_text().split('module SPOT_UP276_MOD',1)[1]
        self.assertIn('group(NN)=[274,275,276,277,278,279,280,281]',s)
        self.assertIn('do k=1,NTARGET',s)
        self.assertIn('do j=NTARGET+1,NN',s)
        self.assertIn('NN=8,NC=3,NREC=3,NTARGET=6',s)
        self.assertEqual(p.PROTOCOL['complete_block_events'],23)
        self.assertIn("fresh('FEEDBACK',group(k))",s)
        self.assertIn("fresh('FEEDBACK_FROZEN',group(k))",s)
        wrappers=s.split('end module SPOT_UP276_MOD',1)[1]
        self.assertNotIn('intent(out)',wrappers.lower())
        self.assertNotIn('intent(inout)',s.lower())
        self.assertEqual(wrappers.count('subroutine SPOT_UP276_'),8)

    def test_new_module_changes_only_names_and_selected_group_numbers(self):
        previous=p.PREVIOUS_LOGGER.read_bytes()
        marker=b'\nmodule SPOT_UP279_MOD\n'
        self.assertEqual(previous.count(marker),1)
        prior_tail=previous[previous.index(marker)+1:]
        expected=prior_tail.replace(b'SPOT_UP279_',b'SPOT_UP276_').replace(
            b'SPOT_UPSTREAM279_V1',b'SPOT_UPSTREAM276_V1').replace(
            b'group(NN)=[277,278,279,280,281,282,283,284]',
            b'group(NN)=[274,275,276,277,278,279,280,281]')
        self.assertEqual(p.LOGGER.read_bytes(),previous+expected)

if __name__=='__main__': unittest.main()
