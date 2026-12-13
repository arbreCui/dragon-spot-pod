"""Seal the complete cold angular study without qualifying physical accuracy."""
import argparse
import csv
import json
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
import prepare_AAA_white_trace_angular_convergence as angular

OUT = angular.ART / 'axial-material-AAA-white-trace-angular-closeout-20261005'
RESULT_SHA = '275b542018d35940159777b57f5f5269b206c3b2f685d0e46e181564b386e0df'
DECLARATION_SHA = 'aec1389e18a009a09fd1919e5e8291b23be1122136b0dbc301afd19d46ee91a8'


def verify():
    angular.mesh.require_file(angular.OUT / 'result.json', RESULT_SHA)
    angular.mesh.require_file(angular.OUT / 'declaration.json', DECLARATION_SHA)
    declaration = angular.read(angular.OUT / 'declaration.json')
    result = angular.read(angular.OUT / 'result.json')
    files = dict(declaration['files'])
    files.update({str(angular.OUT / name):wanted for name,wanted in result['outputs'].items()})
    files.update({str(angular.OUT / name):angular.mesh.base.digest(angular.OUT / name)
                  for name in ('declaration.json','run_claim.json','result.json')})
    for name,wanted in files.items():
        angular.mesh.require_file(Path(name),wanted)
    angular.ready()
    if (result['classification'] != 'COMPLETE_WHITE_TRACE_FROZEN_ANGULAR_SENSITIVITY_ONLY'
            or result['error'] is not None or result['completed_new_cases'] != [x[0] for x in angular.CASES]
            or result['reused_baseline'] != 'cold48_sn8'
            or result['elapsed_seconds'] > declaration['total_wall_seconds']
            or any(result[k] for k in ('AAA_accuracy_qualified','ABA_admitted','shared_solver_promoted'))):
        raise ValueError('complete bounded cold-only angular result required')
    stages = angular.read(angular.OUT / 'AAA/stages.json')['stages']
    if len(stages) != 18 or any(x['status'] != 'PASS' or x['elapsed_seconds'] > x['wall_cap_seconds'] for x in stages):
        raise ValueError('all eighteen original bounded stages must pass')
    return files,declaration,result


def prepare():
    files,declaration,result = verify()
    files.update({str(Path(__file__).resolve()):angular.mesh.base.digest(__file__),
                  str(Path(angular.__file__).resolve()):angular.mesh.base.digest(angular.__file__)})
    OUT.mkdir(exist_ok=False)
    roots = sorted(set(declaration['resource_roots']) | {str(OUT)})
    resources = angular.mesh.DiskResources(angular.ART,roots,8*2**30,40*2**30)
    angular.mesh.base.write_new(OUT / 'declaration.json',dict(
        schema='AXMAT_WHITE_TRACE_FROZEN_ANGULAR_CLOSEOUT_V1',files=files,
        resource_roots=roots,min_free_bytes=8*2**30,artifact_budget_bytes=40*2**30,
        resources_before=resources.check(),total_wall_seconds=60,
        numeric_children_at_once=0,retries=0,transport_launched=False,
        scope='Recheck all frozen input/output pins, compiled analytic kernels and controls, '
              'original native terminals, saved accounting and conservative original-cell sums. '
              'Report the internal angular convergence and CE means diagnostically only. '
              'The original AAA accuracy assessment remains unqualified.'))
    print(json.dumps(angular.mesh.base.pin(OUT / 'declaration.json')))


def run(expected):
    angular.mesh.require_file(OUT / 'declaration.json',expected)
    declaration = angular.read(OUT / 'declaration.json')
    for name,wanted in declaration['files'].items():
        angular.mesh.require_file(Path(name),wanted)
    resources = angular.mesh.DiskResources(angular.ART,declaration['resource_roots'],
        declaration['min_free_bytes'],declaration['artifact_budget_bytes'])
    resources.check()
    angular.mesh.base.write_new(OUT / 'run_claim.json',dict(declaration_sha256=expected,
        started_unix=time.time(),retries=0))
    started = time.monotonic()
    result = dict(classification='FAILED_ANGULAR_CLOSEOUT_NO_RETRY',error=None,
        transport_launched=False,independent_accuracy_qualified=False,ABA_admitted=False)
    try:
        _,_,previous = verify()
        sys.path.insert(0,str(angular.CE / 'runtime'))
        balance = angular.mesh.load_module('angular_closeout_original_balance',angular.CE / 'runtime/compare_balance_symmetry.py')
        saved_verifier = angular.mesh.load_module('angular_closeout_saved_fields',angular.OUT / 'runtime/saved_field_verifier.py')
        angular.mesh.base.OUT = angular.OUT
        kernels = {'SN8':angular.compiled_kernel(angular.OUT / 'unit',angular.inputs_path('original_track'),8,True)}
        rows = list(csv.DictReader((angular.OUT / 'original_cell_comparison.csv').open()))
        if len(rows) != 288:
            raise ValueError('complete three by ninety-six conservative comparison required')
        locations = {}
        folders = [('cold48_sn8',angular.MESH / 'cold48_sn8',8),
            *[(c,angular.OUT/c,sn) for c,nz,sn,cap in angular.CASES]]
        for case,folder,sn in folders:
            angular.mesh.base.check_terminal((folder / 'solve.log').read_text())
            saved = angular.read(folder / 'saved_state_admission.json')
            actual = saved_verifier.saved_state(folder,48,sn,balance)
            if any(actual[k] != saved[k] for k in actual):
                raise ValueError('saved original-rule admission differs on reevaluation')
            if angular.mesh.base.structure(folder,48,sn)['records_verified'] != 3330:
                raise ValueError('incomplete frozen radial/basis verification')
            if sn != 8:
                kernels['SN'+str(sn)] = angular.compiled_kernel(folder / 'unit',folder / 'track.xsm',sn)
            fine = list(csv.DictReader((folder / 'observables.regions.csv').open()))
            mapped = [x for x in rows if x['case'] == case]
            if len(mapped) != 96 or {(int(x['radial_region']),int(x['axial_cell'])) for x in mapped} != {(r,c) for r in range(1,9) for c in range(1,13)}:
                raise ValueError('missing or duplicate original-cell key')
            for row in mapped:
                selected = [x for x in fine if x['radial_region'] == row['radial_region']
                    and (int(x['axial_cell'])-1)//4+1 == int(row['axial_cell'])]
                if len(selected) != 4:
                    raise ValueError('incomplete four-cell integral mapping')
                for key in ('volume_cm3','flux_per_global_nufission','nufission_fraction'):
                    if sum(float(x[key]) for x in selected) != float(row[key]):
                        raise ValueError('conservative saved sum differs: '+key)
            fuel = [x for x in mapped if int(x['radial_region']) in (4,5,6,7)]
            worst = max(fuel,key=lambda x:abs(float(x['signed_fuel_relative_difference'])))
            locations[case] = dict(worst_radial_region=int(worst['radial_region']),
                worst_original_axial_cell=int(worst['axial_cell']),
                worst_signed_relative=float(worst['signed_fuel_relative_difference']),
                original_saved_checks=actual['checks'],scalar_entries=actual['saved_scalar_entries'])
        if time.monotonic()-started > declaration['total_wall_seconds']:
            raise ValueError('read-only closeout exceeded sixty-second limit')
        result.update(classification='COMPLETE_COLD_ANGULAR_CLOSEOUT_UNQUALIFIED',
            angular_result_sha256=RESULT_SHA,stages_passed=18,locations=locations,kernels=kernels,
            comparisons=previous['comparisons'],original_AAA_reference='AAA_REFERENCE_NOT_QUALIFIED',
            next_step='Fresh complete coupled AAA validation at the finest studied 48-cell/SN32 '
                      'setting, with the same physical inputs and all original gates. '
                      'The cold result does not qualify AAA or admit ABA.')
        changes = previous['comparisons']['angular_changes']
        points = previous['comparisons']['diagnostic_CE_saved_mean_comparisons']
        lines = ['AAA angular refinement stage report','',
            'Fixed 48 layers; cold comparison of orders 8/16/32 completed. Order 8 reuses the completed saved results; only two new solves were added.',
            'All 18 bounded stages passed, total time %.3f s; for orders 16/32 the original inner/outer iterations, true scalar positivity, current signs, telescoping sums and mirror checks passed.' % previous['elapsed_seconds'],
            'The 3330 radial/basis records of all three are identical item by item; physical materials, geometry and original acceptance thresholds unchanged.',
            'The order-8 compiled operator is byte-identical to the original version; the compiled operators of every order agree with the same analytic formula and pass the conservation and positive-semidefiniteness checks.',
            'This boundary model still uses the constant outer-sodium-region boundary trace and the uniform transverse azimuth approximation; it is not the exact 3D heterogeneous boundary operator.','',
            'Internal angular changes (conservatively mapped back to the original 12 layers, each with one global ν-fission normalization):']
        for label,values in changes.items():
            lines.append('%s: reactivity %+.6f pcm, flux L2 %.6f%%, maximum relative change of fuel fraction %.6f%%.' %
                (label,values['reactivity_change_pcm'],100*values['normalized_flux_l2'],100*values['max_fuel_fraction_relative']))
        lines += ['','Comparison with saved means of the completed independent reference, for diagnosis only:']
        for case,values in points.items():
            lines.append('%s: flux L2 %.6f%%, maximum relative difference of fuel fraction %.6f%%, worst location radial region %d, original axial layer %d.' %
                (case,100*values['CE_saved_mean_flux_l2'],100*values['CE_saved_mean_max_fuel_relative'],
                 locations[case]['worst_radial_region'],locations[case]['worst_original_axial_cell']))
        lines += ['','Changes under angular refinement decrease, but the diagnostic difference from the reference fuel distribution increases; a coarser setting must not be chosen to fit the reference.',
            'These are cold numerical results with the final radial operator fixed; no new full coupled solution and no new independent original eight-item accuracy classification.',
            'The original full AAA assessment is still seven passes and one failure (fuel fraction); the 3% gate is unchanged, ABA not admitted.',
            'Next: run a new full coupled control at the finest studied setting of 48 layers/order 32, then rerun all original accuracy checks.',
            'No local normalization, end removal, fitted correction coefficients or accuracy-qualification upgrade; the telescoping sum is still not a proof of full absorption/source particle balance.']
        with (OUT / 'REPORT.txt').open('x') as stream:
            stream.write('\n'.join(lines)+'\n')
    except BaseException as error:
        result['error'] = repr(error)
        raise
    finally:
        for name,wanted in declaration['files'].items():
            if angular.mesh.base.digest(name) != wanted:
                result.update(classification='INPUT_CHANGED',error='changed: '+name)
        result['elapsed_seconds'] = time.monotonic()-started
        result['resources'] = resources.check()
        angular.mesh.base.write_new(OUT / 'result.json',result)
        angular.mesh.base.write_new(OUT / 'seal.json',dict(schema='AXMAT_IMMUTABLE_COLD_ANGULAR_CLOSEOUT_V1',
            files={str(p.relative_to(OUT)):angular.mesh.base.digest(p) for p in OUT.rglob('*')
                   if p.is_file() and p.name != 'seal.json'}))
    print(json.dumps({k:v for k,v in result.items() if k not in ('resources','comparisons','locations','kernels')},indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare','run'))
    parser.add_argument('--sha256')
    args = parser.parse_args()
    prepare() if args.action == 'prepare' else run(args.sha256)
