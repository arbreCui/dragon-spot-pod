"""Read-only source/metadata route review; no business imports or execution."""
import ast
import hashlib
import json
import os
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = Path('${SPOT_ROOT}')
AM = ROOT / 'validation/axial_material'
ART = ROOT / 'validation/artifacts'
CE = ART / 'axial-material-ce-qualified-AAA-white-trace-precision-specpin-20261004'
OLD_SOURCE = ART / 'axial-material-qualified-AB-white-trace-refined-envpin-admission-20261005'
F = Path('/private/tmp/axmat_v12_final_cold_input_candidates_20261009/prepare_owned_specs_identity_key_delta_graph_table_cold_runtime_v12.py')
PEER = Path('/private/tmp/axmat_AAA_to_ABA_original_gate_route_readonly_20261009')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def identity(path):
    s = path.lstat()
    assert path.is_file() and not path.is_symlink(), str(path)
    return {k: getattr(s, k) for k in ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')}

def put(name, value):
    with (OUT / name).open('x', encoding='utf-8') as f:
        json.dump(value, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write('\n')

files = [
    F,
    ART / 'axial-material-production-qualified-AB-white-trace-refined-envpin-20261005/runtime/production_runner.py',
    AM / 'prepare_qualified_AAA_source_factor_reference_analysis.py',
    AM / 'prepare_qualified_AAA_rank1_cache_monitored_graph_reference.py',
    AM / 'review_qualified_AAA_refined_input_identity.py',
    AM / 'prepare_qualified_AAA_refined_reference_analysis.py',
    AM / 'prepare_qualified_ABA_rank1_cache_execution.py',
    AM / 'prepare_qualified_ABA_rank1_cache_ce_reference.py',
    OLD_SOURCE / 'refined_reference_analysis_recipe.json',
    ART / 'axial-material-AAA-white-trace-refined-closeout-20261005/REPORT.txt',
    ART / 'axial-material-AAA-source-factor-closeout-20261006/REPORT.txt',
    CE / 'AAA/execution.json', CE / 'AAA/native_result.json',
    CE / 'AAA/measurement_admission.json', CE / 'statistical_rules.json',
    CE / 'balance_symmetry_rules.json', CE / 'AAA/reference_contract.json',
    PEER / 'REPORT.json', PEER / 'actual_readonly_tool_return.json',
]
recipe = json.loads((OLD_SOURCE / 'refined_reference_analysis_recipe.json').read_bytes())
files += [Path(v['path']) for v in recipe['unchanged_reference_implementations'].values()]
before = {str(p): identity(p) for p in files}
payloads = {str(p): p.read_bytes() for p in files}
pins = {str(p): dict(path=str(p), sha256=sha(payloads[str(p)]), size_bytes=len(payloads[str(p)]), identity=before[str(p)]) for p in files}

assert pins[str(F)]['sha256'] == '7037cf10b98e0f5098a87bb87808940a85132abce48e6156db7b136eddcfbf71'
controller = files[1]
assert pins[str(controller)]['sha256'] == '38de03ed0f5b3e2d82b4153a45d1e548d58a34747f526f8bcd51bbe01e935128'
assert pins[str(OLD_SOURCE / 'refined_reference_analysis_recipe.json')]['sha256'] == '56ebbfcc334dc77b1134a218f46a60393503a79bd9b167f2ef2e74aba11e5806'
for item in recipe['unchanged_reference_implementations'].values():
    assert pins[item['path']]['sha256'] == item['sha256']
for key in ('reference_execution', 'complete_independent_native_sample'):
    assert pins[recipe[key]['path']]['sha256'] == recipe[key]['sha256']
assert pins[str(PEER / 'REPORT.json')]['sha256'] == '3a58817cfacc687e27c65a77d075ad953ab7428b8d7a6ddf0742f76c663b882c'
assert pins[str(PEER / 'actual_readonly_tool_return.json')]['sha256'] == '3c012c509da8bbe096039ca2b386926187fff5d554a30eabc027e2a9205af426'

gates = ['input_equivalence','source_convergence','block_stability','statistical_resolution','keff','scalar_flux','nu_fission','currents_balance_symmetry']
assert recipe['original_eight_checks'] == gates
assert recipe['fixed_history'] == dict(inactive_batches=100, active_batches=2000, particles_per_generation=10000,
    generations_per_batch=10, first_active=101, last_active=2100, raw_generation_entries=21000, batched_generation_entries=2100)
assert recipe['original_analysis_total_wall_seconds'] == 120

def inventory(path):
    t = ast.parse(payloads[str(path)])
    result = {}
    for n in ast.walk(t):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            result[n.name] = {'line':n.lineno,'end_line':n.end_lineno}
    return result

source_lines = {str(p): inventory(p) for p in files if p.suffix == '.py'}
ft = ast.parse(payloads[str(F)])
constants = {}
for n in ft.body:
    if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
        try:
            constants[n.targets[0].id] = ast.literal_eval(n.value)
        except (ValueError, TypeError):
            pass
assert 'choices' not in constants
ftext = payloads[str(F)].decode()
assert "p=require(expected_prepared['path'],prepared_sha)" in ftext
assert "expected_prepared=dict(path=str(OUTPUT/'prepared_cold.json')" in ftext
assert 'mandatory_original2000_eight_gate_and120_reference_closeout_pending=True' in ftext
assert "choices=('declare','prepare','prepare-binding','run-controls','finalize-cold','run-AAA')" in ftext
assert 'run-ABA' not in ftext
raw_stat = Path(recipe['unchanged_reference_implementations']['reference_statistics.py']['path'])
stat_text = payloads[str(raw_stat)].decode()
assert 'active_batches=2000' in stat_text and 'particles=10000, generations_per_batch=10' in stat_text
rules = json.loads(payloads[str(CE / 'statistical_rules.json')])
assert rules['active_batches'] == 2000 and rules['generations_per_batch'] == 10
assert rules['flux_l2_target'] == .01 and rules['fuel_fission_max_target'] == .03
assert rules['block_lengths'] == [5,10] and rules['bootstrap_replicates'] == 4000
assert rules['k_base_allowance_pcm'] == 500.0 and rules['k_sigma_multiplier'] == 3.0 and rules['k_sigma_pcm_max'] == 50
native = json.loads(payloads[str(CE / 'AAA/native_result.json')])
assert native['status'] == 'NATIVE_COMPLETE_PENDING_INDEPENDENT_ANALYSIS' and type(native['returncode']) is int and native['returncode'] == 0 and native['error'] is None
names = [f'statepoint.{i:04d}.h5' for i in range(101,2101)]
assert {x for x in native['outputs'] if x.startswith('statepoint.') and x.endswith('.h5')} == set(names)
statepoints = [CE / 'AAA' / n for n in names]
sample_before = {str(p): identity(p) for p in statepoints}
assert len(sample_before) == 2000
sample_digest = sha(json.dumps(sample_before, sort_keys=True, separators=(',',':')).encode())
sample_bytes = sum(x['st_size'] for x in sample_before.values())
contract = json.loads(payloads[str(CE / 'AAA/reference_contract.json')])
assert contract['case'] == 'AAA' and len(contract['region_layer_bins']) == 96 and len(contract['plane_bins']) == 13

monitored = AM / 'prepare_qualified_AAA_rank1_cache_monitored_graph_reference.py'
mt = payloads[str(monitored)].decode()
assert 'TOTAL_WALL, RSS_CAP, RESERVE = 120, 512, 256 * 2**20' in mt
run_segment = ast.get_source_segment(mt, next(n for n in ast.parse(mt).body if isinstance(n, ast.FunctionDef) and n.name == 'run'))
assert run_segment.index('started = time.monotonic()') < run_segment.index('d, actual = admission(')
assert 'total_wall_scope="Run entry through actual complete closeout tail; all six stages and native export included"' in mt

after = {str(p): identity(p) for p in files}
assert before == after
assert sample_before == {str(p): identity(p) for p in statepoints}

report = dict(
    schema='SPOT_V12_ORIGINAL_AAA_REFERENCE_TO_ABA_SOURCE_ROUTE_READONLY_V1',
    status='PASS_SOURCE_ROUTE_ONLY',
    current_numerical_reference_ready=False,
    scientific_qualification=False, AAA_accuracy_qualified=False, ABA_admitted=False,
    business_imports=0, business_calls=0, numerical_children=0, fixtures_run=0, root_polling=0, project_written=False,
    reviewed_small_file_count=len(files), reviewed_small_bytes=sum(len(v) for v in payloads.values()),
    source_and_metadata_pins=pins,
    source_function_line_inventory=source_lines,
    immutable_identities_before_after_equal=True,
    child_ABA_route=dict(report=pins[str(PEER/'REPORT.json')], actual_receipt=pins[str(PEER/'actual_readonly_tool_return.json')]),
    reference_dependency=dict(recipe=pins[str(OLD_SOURCE/'refined_reference_analysis_recipe.json')],
       CE_root=str(CE), fixed_history=recipe['fixed_history'], original_eight_checks=gates,
       statepoint_paths_count=2000, statepoint_logical_bytes=sample_bytes, statepoint_seven_identity_set_sha256=sample_digest,
       statepoint_metadata_before_after_equal=True, statepoint_payload_byte_hashes_reverified_in_this_review=False,
       original_native_result=pins[str(CE/'AAA/native_result.json')], original_execution=pins[str(CE/'AAA/execution.json')],
       statistical_rules=pins[str(CE/'statistical_rules.json')], contract=pins[str(CE/'AAA/reference_contract.json')],
       immutable_statistics_implementation=recipe['unchanged_reference_implementations']['reference_statistics.py'],
       note='The original sample can serve as a dependency pending verification. Currently only the 2000-file metadata is fresh and complete; future actual analysis must re-verify full SHA and full history, and the current state does not replace that gate.'),
    required_current_parameter_sources=[
       dict(parameter='CURRENT_PREPARED_PATH/SHA', source='actual V12 WORK/prepared_cold.json and successful run-AAA Root terminal prepared descriptor', rule='AAA status.prepared_sha256 must match everywhere in collector/physical/qualify_aba; do not alter the original standard prepared.json to pose as coldSHA'),
       dict(parameter='CURRENT_STATUS_PATH/SHA', source='actual V12 WORK/AAA/run_status.json after genuine run-AAA exit0', rule='WAITING_REFERENCE/caseAAA/VALID_MET/contiguous maps up to first MET/all stage+seals+ownPID512/original 43200 full tail'),
       dict(parameter='CURRENT_FINAL', source='status.cases.AAA.final_directory', rule='must be WORK/AAA/mapNNN; all archives/training/bootstrap/maps sealed. Read that final/closed_axial.xsm, do not hard-code the old map012'),
       dict(parameter='CURRENT_SPEC/RANK/BASIS/EXPERIMENT', source='actual prepared.case_spec/rank_addendum/experiment_id; WORK/training/common_basis.xsm', rule='full typed source values/SHA, do not borrow the old experiment or fixed k/nu_fission results'),
       dict(parameter='CURRENT_BUILD_AND_FULL_INPUT_CHAIN', source='actual V11 component seal5517/source admission/object/runtime + actual V12 combined seal1f0/TERM3966/PREPf431/whole INPUT durable ten-member Root449d and Rootadmissionc47dfa', rule='new component has INPUT qualification only; analysis needs exact source/current runtime/whole65 seven body/current owner graph/physical fields; the old 92d build qualification cannot be applied to the new kernel'),
       dict(parameter='CURRENT_COLD_SOURCE/DECL/PREP/BINDING/CONTROL/FINALIZATION/TERMINAL', source='genuine actual V12 stage Root receipt and SOURCE/WORK/TERM/CT small proof', rule='future items not yet obtained stay None; currentcoldterminal full seal+4tails cannot be replaced by source READY'),
       dict(parameter='STAGED_EXPORT_INPUTS', source='WORK/AAA/bootstrap/initial_axial_track.xsm; currentfinal/closed_axial.xsm; WORK/AAA/bootstrap/initial_axial_macrolib.xsm', rule='actual SHA/immutable stage receipt per source; track/axial/macro independent copies, original exporter81da2+fdfb unchanged'),
       dict(parameter='COLLECTOR_RECEIPT', source='fresh exported/physical/projection/statistics/currents/measurement bindings; generated collector actual declarationSHA', rule='the formal new receipt must be derived by the original collector, whole2000/21000/2100/type etc. complete; 8PASS must not be filled in by hand'),
    ],
    analysis_execution_source_template=dict(
       primary=str(monitored), scientific_ancestor=str(AM/'prepare_qualified_AAA_source_factor_reference_analysis.py'),
       cli_declare=['ANALYSIS_P12','NEW_REVIEWED_REFERENCE_FACTORY','declare','--prepared-sha256','ACTUAL_V12_COLD_PREPARED_SHA','--status-sha256','ACTUAL_V12_AAA_STATUS_SHA','--build-seal-sha256','ACTUAL_V11_COMPONENT_SEAL','--build-terminal-evidence','ACTUAL_V11_COMPONENT_ROOT_TERMINAL_PATH','--build-terminal-evidence-sha256','ACTUAL_V11_COMPONENT_ROOT_TERMINAL_SHA'],
       cli_prepare=['ANALYSIS_P12','NEW_REVIEWED_REFERENCE_FACTORY','prepare','--sha256','ACTUAL_NEW_REFERENCE_DECL_SHA','--input-terminal-evidence-sha256','ACTUAL_NEW_REFERENCE_DECL_ROOT_RECEIPT_SHA'],
       cli_run=['ANALYSIS_P12','NEW_REVIEWED_REFERENCE_FACTORY','run','--sha256','ACTUAL_NEW_REFERENCE_DECL_SHA','--input-terminal-evidence-sha256','ACTUAL_NEW_REFERENCE_DECL_ROOT_RECEIPT_SHA'],
       cli_qualification=['ANALYSIS_P12','NEW_REVIEWED_REFERENCE_FACTORY','admit-qualification','--sha256','ACTUAL_NEW_REFERENCE_SEAL_SHA','--qualification-sha256','ACTUAL_NEW_FORMAL_QUALIFICATION_SHA','--terminal-evidence','ACTUAL_NEW_REFERENCE_ROOT_EXIT0_RECEIPT_PATH','--terminal-evidence-sha256','ACTUAL_NEW_REFERENCE_ROOT_EXIT0_RECEIPT_SHA'],
       all_cli_templates_not_executed=True,
       no_as_is_v12_ready_claim='The old factory PROD/BUILD/controller identity, prepared.json literal, coupling schema/cache observer and old source graph are hard-coded; new independent roots + exact identity/source/full current input wiring and an inverse review are needed; the old script cannot be run directly. The new V12 coldF has no run-ABA CLI.'),
    six_analysis_stages=[
       dict(label='fine/export',source='original export_observables executable',arguments=['track.xsm','axial.xsm','macro.xsm','observables'],cwd='NEW_REFERENCE_OUT/fine',max_seconds=60),
       dict(label='fine/physical',source='original review_qualified_AAA_refined_input_identity.py with only current provenance path/SHA and prepared_cold basename wiring',arguments=['ANALYSIS_P12','NEW_OUT/runtime/current_physical_identity.py']),
       dict(label='AAA/project',source='original full fine checks + fixed 48→12 conservative projection',arguments=['ANALYSIS_P12','NEW_FACTORY','project-worker','--sha256','ACTUAL_DECL_SHA']),
       dict(label='AAA/statistics',source=recipe['unchanged_reference_implementations']['reference_statistics.py'],arguments=['ANALYSIS_P12','NEW_OUT/runtime/reference_statistics.py','analyze','--rules','NEW_OUT/statistical_rules.json','--case-spec','NEW_OUT/observation_case_spec.json','--contract',str(CE/'AAA/reference_contract.json'),'--statepoints',str(CE/'AAA'),'--production-regions','NEW_OUT/observation/observables.regions.csv','--production-summary','NEW_OUT/observation/observables.summary.txt','--output','NEW_OUT/AAA/statistics.json']),
       dict(label='AAA/currents',source=recipe['unchanged_reference_implementations']['compare_balance_symmetry.py'],arguments=['ANALYSIS_P12','NEW_OUT/runtime/compare_balance_symmetry.py','compare','--rules','NEW_OUT/balance_symmetry_rules.json','--statistics-rules','NEW_OUT/statistical_rules.json','SAME_COMMON_SPEC_CONTRACT_STATEPOINT_REGION_SUMMARY_ARGS','--production-faces','NEW_OUT/observation/observables.faces.csv','--output','NEW_OUT/AAA/currents_balance_symmetry.json']),
       dict(label='AAA/collect',source=recipe['unchanged_reference_implementations']['assess_qualified_AAA_white_trace_precision.py'],arguments=['ANALYSIS_P12','NEW_OUT/runtime/current_reference_collector.py','ACTUAL_DECL_SHA'],output='assessment + only all8PASS pending receipt, publication/terminal eligibility separate'),
    ],
    preserved_budgets=dict(analysis_whole_seconds=120, analysis_clock='run entry includes initial admission, all6 stages, final fullINPUT/immutable/resource checks, publication/hash/seal and four tail fields', native_export_seconds=60, own_pid_rss_mib=512, children=1,threads=1,retries=0,archive_source_plus_out_bytes=256*2**20,history_bytes=96*2**30,min_disk_free_bytes=8*2**30,producer='original P14 separately pinned',analysis='original P12/OpenMC/Numpy separately pinned', no_work_moved_outside_timer=True),
    all_eight_gates=gates,
    scientific_thresholds=dict(flux_volume_weighted_global_normalized_l2=.01, fuel_normalized_nu_fission_max=.03, block_lengths=[5,10], bootstrap_replicates=4000, quantiles=[.05,.95],keff_abs_reactivity_pcm='500+3*sigma_pcm', keff_sigma_pcm_max=50, z_max=3.29,lag1_abs_max=.5, physical_volume_relative_tolerance=5e-6, independent_current_full_neutron_balance='NOT_ASSESSED without independent absorption/source tally; keep original current/symmetry gate, no invented threshold'),
    reusable_old_sample_conditions=[
       'The new actual AAA full MET/WAITING_REFERENCE matches the original whole input/all sources/original physical parameters; new saved fine fields fully export the original REAL64/SN32, not a copy of the old observables.',
       'All AAA material slots MICROLIB2 in the new archives match the A snapshot in name, mixture number, density, temperature, usage/volume and ENERGY bytes; TRACK radial/white/vacuum/material/geometry/boundary match the original.',
       'Actual 48 cells of 3.125cm each, 3 regions of 50cm each, original 12 observation cells of 12.5cm; 384 full volumes→96bins/13planes, original 5e-6 volume tolerance and the full global nu-fission normalization; all fine checks PASS first, no bin deleted/fitted.',
       'CE execution/native/log/model/libraries/sampling/source proofs full SHA and full SHA of the 2000 contiguous statepoints kept; original k_generation/entropy 21000 raw each, 2100 batched, 10-generation aggregation and all statistical sufficiency gates complete.',
       'recipe and the old measurement/inputphysical are dependencies only; the current newphysical/export/projection/measurement/collector receipts re-bind actualnewprepared/status/final/spec/rank/basis/currentruntime.',
    ],
    actual_new_reference_transport_required_if=[
       'If the current physical material composition/density/temperature/nuclear data source, geometry/boundary/reference model or tally contract changes, the original sample no longer covers the target physical state; a new independent sampling declaration and source review are needed first, and the old AAA sample cannot be borrowed directly.',
       'If the full 2000 statepoints/history/provenance or the original reference model/library/executable identity cannot be verified, and exact recovery is not feasible, a new independent reference computation is needed; the original sample must not be truncated.',
       'If the original statistical rules judge reference statistics insufficient or source/history unstable: keep INCONCLUSIVE; additional/recomputed sampling must be newly pre-declared and independently reviewed, is not authorized by this recipe, and block/gates must not be tuned afterwards nor samples secretly stitched together.',
       'After entering real ABA the material slots are ABA, and the AAA sample cannot prove ABA; the original ABA CE entry requires new ABA physics/observables/a full independent sample and qualification.',
    ],
    not_automatic_new_transport_reason='If only storage/cache/runtime/source identity changes and the new physical match PASSes, a new AAA CE run is not automatically required; a definite nu_fission FAIL also cannot be masked by resampling/fitting. The current V12 physical match is still in the future, so it cannot be asserted in advance that the sample is consumable.',
    current_qualification_blockers=[
       'The current V12 real cold AAA success/WAITING_REFERENCE and the current observables/physical/collector/qualification are all in the future; filling them as success is not allowed.',
       'Old refined/source-factor 7PASS+nu_fissionFAIL; the later rank1 monitored reference completed 6 stages but was still nu_fissionFAIL and the 120s fullcloseout failed. The old qualification cannot be transferred.',
       'The original 120 s budget already had a real failure from repeated entry admission/final closeout time; the new reference wiring must reduce repeated residency/re-read cost while keeping the full original INPUT/scientific equivalence; timing must not be moved, scope reduced, stat trusted in place of full SHA, or time added.',
       'The new V12 independent reference factory and the ABA ownPID-bound wrapper are not yet implemented/reviewed; the old scripts hard-bind the old identity; no new current CLI READY granted.',
    ],
    actual_readonly_tool_terminal=None,
)
put('REPORT.json',report)
put('small_source_evidence_manifest.json',{'schema':'READONLY_ROUTE_SMALL_SOURCE_EVIDENCE_MANIFEST_V1','pins':pins,'function_line_inventory':source_lines})
text = '''V12 AAA independent accuracy acceptance → ABA original route (read-only source preparation, not yet run)

Conclusion: first complete the new cold AAA, with a real exit 0, full ownPID512/stage seals/four-tail gates passed and WAITING_REFERENCE/VALID_MET; only then can the independent reference review be done. The old refined/source-factor seven-pass-one-fail is not a new V12 qualification.

1. Where the current identity comes from
Use the real WORK/prepared_cold.json (its SHA is the SHA bound by the cold AAA status and the Root terminal); do not mistakenly use the SHA of the old standard prepared.json. The real status.cases.AAA.final_directory determines the exported closed_axial; bootstrap's initial_axial_track / initial_axial_macrolib, the other two items, are bound per their actual seals. The full case_spec/rank_addendum, training/common_basis, current runtime, and the V11 component/V12 full INPUT/cold real provenance chain in the current prepared are all re-wired.

2. Full reference and conditions for reusing old data
The original recipe56ebbf fixes 100 inactive +2000 active (0101..2100), 10000 particles/10 generations; k/entropy each keep 21000 raw+2100 batch. The original CE sample metadata of 2000 files is still present (439558000 bytes); H5 content was not re-hashed this time. A future real review must do full SHA + model/nuclear data/log provenance and full history. All 48-cell real observables must be newly exported, along with new nuclide materials/temperatures/densities/nuclear data, radial/white/vacuum/geometry; the 384 fine volumes fully merged into 96 observation bins keeping 13 planes. Only if these new physical-equivalence checks pass can the old independent sample be used for the new result; the old assessment/qualification cannot be borrowed. Only if the physics/reference contract changes or the original full evidence cannot be recovered and verified is a new independent reference transport needed. Insufficient statistics must be INCONCLUSIVE; extra sampling must be pre-declared separately, and resampling must not mask a definite FAIL.

3. Reusable original execution interface
declare/prepare/run/admit-qualification in the original prepare_qualified_AAA_rank1_cache_monitored_graph_reference.py is the full bounded interface ancestor. A current-identity source/OUT/TERM must be built separately with a source inverse review: the old PROD/BUILD/controller/schema/observer/old graph and prepared.json paths cannot be called as is for V12. Reference analysis uses the original P12 environment; production stays P14. In particular, copy the recipe-frozen reference_statistics.py (1578b8…; active2000/10 generations), and do not switch to the AM generic default 250/1-generation version.
Six original stages: fine/export, fine/physical, AAA/project, AAA/statistics, AAA/currents, AAA/collect. Parameter templates and exact source line numbers are in the machine report. The original 120 s, counted from the run entry, fully covers admission, export, the six stages, the final full-input verification and publish/hash/seal/four tails; export 60 s, ownRSS512, 1 thread/1 child/0retry, SOURCE+OUT256MiB, history96GiB/free8 all kept. The previous actual 120 s failure is an implementation-route risk; gates cannot be adjusted or work moved out of the timing.

4. Eight gates and qualification publication
input_equivalence/source_convergence/block_stability/statistical_resolution/keff/scalar_flux/nu_fission/currents_balance_symmetry must all PASS. Original flux global volume-weighted L2 1%, fuel nu-fission maximum difference 3%, keff allowed 500+3sigma pcm with sigma<=50; block5/10 and 4000 bootstrap/full entropy etc. unchanged. The original collector derives prepared/spec/rank/basis/status and the three independent report receipts from the current evidence. pending is not admitted; only when the formal receipt + full scientific seal + real Root0/full stdout + final four tails + original qualify_aba all pass is the next stage allowed.

5. ABA entry
The equivalent original entry is the current production_runner run CURRENT_PREPARED --sha256 CURRENT_SHA --case ABA --reference-qualification CURRENT_FORMAL_Q --reference-sha256 CURRENT_Q_SHA; the original qualify_aba runs before ABA is created. The new V12 coldF currently has no run-ABA; the next step must wire exactly from the original guarded ABA execution ancestor keeping ownPID512/original budgets, rather than running the old wrapper bare. ABA re-does bootstrap/mapping, and after numerical MET is still WAITING_REFERENCE; the old AAA sample cannot prove ABA, and a later independent ABA reference is needed.

Currently only the source route PASS; future reference/AAA/ABA all unknown. All read evidence keeps seven identities identical before and after. No business import/call, CLI execution, fixture, Root polling, numerical child process or project write; the actual read-only tool terminal state is saved as a separate receipt.
'''
with (OUT / 'REPORT.txt').open('x', encoding='utf-8') as f:
    f.write(text)
print(json.dumps({'status':report['status'],'report_sha256':sha((OUT/'REPORT.json').read_bytes()),'small_files':len(files),'small_bytes':report['reviewed_small_bytes'],'statepoint_metadata_count':2000,'project_written':False,'business_calls':0},ensure_ascii=False))
