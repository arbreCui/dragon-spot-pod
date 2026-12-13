"""Read immutable current sources and record a plan; no business execution."""
import ast,hashlib,json
from pathlib import Path
D=Path('/private/tmp/axmat_v13_sender_fun_window_source_route_readonly_20261009')
R=Path('${SPOT_ROOT}/validation/axial_material')
C=R/'prepare_qualified_AB_rank1_factor_cache_cross_group_identity_key_delta_production.py'
G=R/'prepare_owned_specs_identity_key_delta_graph_table_combined_runtime_v12.py'
F=R/'prepare_owned_specs_identity_key_delta_graph_table_cold_runtime_v12.py'
S=Path('${SPOT_ROOT}/validation/artifacts/axial-material-qualified-AB-rank1-factor-cache-build-admission-20261007/FLU2DR64.f')
expected={C:'f136baab5047a8727cfd2c0abb5399acf617c25c4f4e7692242419e6f9daef4e',
 G:'5af1feebc7d40549750e1daec6148ae073a4c85c1eb3242485e6d9e80826861b',
 F:'7037cf10b98e0f5098a87bb87808940a85132abce48e6156db7b136eddcfbf71',
 S:'bb901bfed9a4199a5b4c98c58c93bf3b3dda597fd2047bfed6d267c8dcadac81'}
source_pins=[];function_inventory={}
for p,sha in expected.items():
 actual=hashlib.sha256(p.read_bytes()).hexdigest();assert actual==sha
 source_pins.append(dict(path=str(p),sha256=sha,size_bytes=p.stat().st_size))
 if p.suffix=='.py':
  text=p.read_text();t=ast.parse(text);function_inventory[str(p)]={n.name:{'line':n.lineno,'end_line':n.end_lineno,
   'sha256':hashlib.sha256(ast.get_source_segment(text,n).encode()).hexdigest()}
   for n in t.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
ct=C.read_text();gt=G.read_text();ft=F.read_text();sender=S.read_text()
for text in ('unchanged_sender_object=pin(SENDER_OBJECT)',"sole_new_production_overrides=[\"SPOT1P64.o\"]",
 "identity[\"inherited_sender_override\"] != pin(SENDER_OBJECT)"):
 assert text in ct,text
assert "sender=OLD/'build/FLU2DR64.o'" in gt
assert "sole_object_changes=['SPOT1P64.o','SPOASM.o']" in gt
assert 'SUBROUTINE FLUSP64(' in sender and 'FUN(NUN,NGRP)' in sender and 'F2(NUN,NGEFF),S2(NUN,NGEFF)' in sender
assert sender.count('CALL FLUSP64(')==4
plan=[
 {'step':1,'scope':'native source patch only','required':[
  'Fix the complete old FLU2DR64.f bb901 as the ancestor, giving the new complete sender source, per-region diff and complete inverse; no actual control or RSS success is assigned for now.',
  'SPOT1P64 top0800, ancestors 5e/343e, white boundary, arithmetic expressions and loop/reduction order keep the original-layer evidence; the new sender proof is an independent layer and does not change the ancestor sender_changed=False sub-proof.',
  'The final window API/eligibility/shape is decided by the actual native patch; keep the external production calling convention or fully prove every explicit caller change.']},
 {'step':2,'scope':'fresh V13 component','required':[
  'Brand-new SOURCE/OUT/TERM/FAMILY/schema, UNKNOWN actual success pins None, UNREADY; the old sender object 74b is only a historical input.',
  'prepare_build L673: privately recompile SOURCE/FLU2DR64.f->OUT/build/FLU2DR64.o with the original -O2/-march=native/-ffp-contract=off etc. flags; the original SPOT0800 and the three cache candidate/reference sources are also all recompiled and executed.',
  'The production link explicitly replaces SPOT1P64.o and FLU2DR64.o and changes the output; both candidates come before libDragon.a. Complete token inverse back to the original 92 link; old sender or unit/reference sender entering production is rejected.',
  'L647/663/673/801/1671/1719/1954: declarations, actual commands, labels, runner order, watch, audit, seal, external terminal and admission synchronize the new full stage count. All original 68 are actually rerun, with new sender compile/wrapper build/execute added; 68 is not the new total.',
  'The original cache control_audit L1363 and the complete 30-count original scope can be kept; add sender_control_audit and a global stage_count. If the counts total-stage field is extended, explicitly record original68 retained and new total; the old 68 must not call itself new all.',
  'source_admission L757 and runtime/build_identity L1740 add candidate_sender_source/object/patch/control raw evidence; sole overrides become SPOT1P64+FLU2DR64. binary_audit L1626 adds the new sender nm/otool/DWARF unit identity, the unique actual definitions of _flu2dr64_/_flusp64_ and exclusion of the production reference.',
  'production_admission L1954 re-verifies the complete new SOURCE/OUT sealed namespace, all old68+new stages, real rejection 23, complete Root exit0 and 4tail; publishes the new sender source/object/proof/control descriptors. The old corrected_sender_retained literal must make clear that it only means inheritance of the math fix, and must not keep claiming the old sender is byteexact.',
  '1800 total/600 per stage/512MiB/2GiB reservation/history96GiB/free8GiB/thread1/child1/retry0 and genuine OwnRSS/MRO unchanged.']},
 {'step':3,'scope':'new real sender wrapper controls','required':[
  'The original 68 are cache/direct-kernel controls and do not cover the sender window; the old source_factor control_source L404 only extracts two source arithmetic blocks and does not cover the FUN workspace either.',
  'The fresh wrapper exe must execute the changed window path compiled/extracted from the real candidate sender with byte-origin proof of the complete body; the old reference only allows independent unit symbol renaming; toy arithmetic or Fortran self-reported PASS is insufficient.',
  'Per actual patch eligibility, cover empty/single(first middle last)/sparse/all-active/different contiguous call windows; applicable paths in all four real FLUSP64 caller forms must be covered.',
  'Keep ILEAK0 and 3, B2zero/nonzero and the KEYFLX/MAT/IMERG zero skip branches; inactive FUN columns, SUN/FLUOLD and the original caller FLUX planes keep their original bits, and active FUN results equal the old complete reference bitwise.',
  'Include the original real receiver fixture integration; if a dispatch stub is used for window unit tests, state explicitly that it is dispatch scope only, and additionally keep the original 68 real kernel+wrapper to actual receiver path verification; a stub must not be taken as the complete FLU.',
  'Archive fixed input, old/full original raw results, new raw results, actual allocated/bounds/alias-workspace evidence and all stage stdout/watch, then have independent Python read and audit them bitwise. Merely declaring a reduced shape cannot prove absence of implicit array copies or production RSS.']},
 {'step':4,'scope':'fresh V13 combined','required':[
  'trim_component_contract L455, input L593 and record L679 take the complete new component three-parameter API, all sender descriptors/sourceproof/control/expanded stages, rather than granting qualification by the old factor label.',
  'combined_link_command L308 adds the unique token replacement old FLU2DR64->new actual sender; prepare_build L841 no longer uses the OLD sender; calls L804/886/974, objects L847-848, binary L956, admission L1092/sole_object_changes are synchronized.',
  'The production change set is SPOT1P64/SPOASM/FLU2DR64; selector/archives/flags/libs order kept, complete inverse back to old92. The new sender body and all control evidence enter current_new_owned_paths L1366/all owners of the complete graph.',
  'New SOURCE/OUT/TERM/PREFIX; real component pins are bound only after new component actual0; the combined run input is provided only after the brand-new five-stage link/metadata/audit+admit0 and 4tail.',
  'Keep the V12 graph-table helper e8f pure lossless storage and the complete whole INPUT graph/7body/alias/absence/resource scopes, without raising the 64MiB readcap or filtering inputs.']},
 {'step':5,'scope':'fresh whole INPUT standalone then cold','required':[
  'standalone fresh host/intake root/recorder retarget the new factory; new DECL/PREP/SEAL/RUN/HOST/API_RETURN/descriptors/counts/inventory unknown None; the old 65fc durable is historical input and cannot serve as the V13 return.',
  'The original P12 intake1800/600/512/thread1/child1/retry0, complete 7 INPUT phases/MRO/graph unchanged; after actual host0 complete return and the new durable complete 10 files, do the whole INPUT independent review; new counts are derived from facts.',
  'New C/B/F and cold SOURCE/WORK/CONTROL_TERM/COLD_TERM completely fresh; C checks the new sender proof in complete source_and_controls/paths, B the new complete 10map/ns/graph/helpers/Csha/counts, F only binds actually witnessed facts.',
  'cold P14, analysis P12, eight budgets 120/4200/600/300/4200/120/100/43200, ownRSS512, controls60/120, single thread single child zero retry, normal module/class and no overlay kept; 7futurecold, FORMAL_FACTORY_SHA, BINDING_CONTROLS_ACTUAL unknown None.',
  'Finalize after real declare/prepare/binding+new positive/oversize/short controls/Root TERM; a new unique AAA attempt. The V12 failed directory is permanently NORETRY, keeping only the failure historical input.',
  'Passing link/unit/input does not grant native RSS/complete coupling/independent accuracy/ABA; actual native<512, complete AAA convergence and the original eight accuracy gates are still required before lifting the ABA guard.']}
]
preserve=['patch_admission','cache_accounting','production_cache_shape_forecast','control_audit','stage_outcome_valid',
 'read_raw_fixture','raw_inventory','check_watch','external_terminal_admission']
retained={name:function_inventory[str(C)][name]for name in preserve if name in function_inventory[str(C)]}
report={'status':'SOURCE_ONLY_MINIMAL_ROUTE_REVIEW_COMPLETE','no_new_business_source_generated':True,
 'business_import_call_compile_run':False,'Root_session_poll':False,'project_write':False,
 'baseline_source_pins':source_pins,'critical_blocker':'Current component and combined both explicitly retain old sender object; retargeting trim identities alone leaves V13 unimplemented.',
 'sender_actual_source_patch_not_yet_reviewed':True,'new_success_pins_all_unknown':True,
 'minimum_full_route':plan,'candidate_inverse_required':{
  'native_sender':'complete bytes inverse to bb901 ancestor with finite classified edits',
  'new_component_factory':'whole source inverse to f136 with finite identity/build/link/sender gates edits; numerical cache model/fixtures/source proofs byteexact',
  'new_combined_factory':'whole source inverse to5af; added sender link/source/gate and identities only; graph/math/scope/budget unchanged',
  'new_cold_C_B_F_host':'whole source inverse toV12 current frozen sources with explicit identity and new sender evidence gates only; exact functions/templates/MRO/budgets outside classified regions'},
 'cache_body_functions_expected_retained':retained,'baseline_top_level_function_byte_inventory':function_inventory,
 'native_RSS_verified':False,'AAA_accuracy_qualified':False,'ABA_admitted':False}
q=D/'REPORT.json';q.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'status':report['status'],'report':str(q),'report_sha256':hashlib.sha256(q.read_bytes()).hexdigest(),
 'no_business_execution':True,'new_success_pins_bound':0},sort_keys=True))
