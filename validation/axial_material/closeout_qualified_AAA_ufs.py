"""Seal UFS and auxiliary AAA diagnoses without relabeling scientific failures."""
import csv
import hashlib
import json
from pathlib import Path
import shutil

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
ART=ROOT/'validation/artifacts'
CE=ART/'axial-material-ce-qualified-AAA-ufs-20261004'
PARENT=ART/'axial-material-ce-qualified-AB-compensated-20261004'
OUT=ART/'axial-material-AAA-ufs-closeout-20261004'
TOOLS=ROOT/'validation/axial_material'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def write_new(path,value):
    with Path(path).open('x') as stream:
        json.dump(value,stream,ensure_ascii=False,indent=2);stream.write('\n')


def summary(stats):
    blocks=[]
    for row in stats['block_reports']:
        checks=row['source_stationarity']['checks']
        blocks.append(dict(length=row['block_length'],blocks=row['blocks'],
            failed_channels=[name for name,result in checks.items() if not result['passed']],
            max_abs_lag1=max(abs(result['lag1']) for result in checks.values()),
            reference_only_error_upper_95=row['reference_only_error_upper_95'],resolution_passed=row['resolution_passed']))
    return dict(classification=stats['classification'],checks=stats['checks'],k=stats['k'],
        point_discrepancies=stats['point_discrepancies'],upper_95=stats['conservative_upper_95'],
        lower_05=stats['conservative_lower_05'],inconclusive_reasons=stats['inconclusive_reasons'],
        history_bridges=stats['history_bridges'],blocks=blocks)


def main():
    old=json.loads((PARENT/'AAA/statistics.json').read_text())
    new=json.loads((CE/'AAA/statistics.json').read_text())
    assessment=json.loads((CE/'AAA/reference_assessment.json').read_text())
    analysis=json.loads((CE/'AAA/analysis_result.json').read_text())
    native=json.loads((CE/'AAA/native_result.json').read_text())
    frozen_root=ART/'axial-material-AAA-frozen-axial-sensitivities-20261004'
    metadata_root=ART/'axial-material-AAA-frozen-axial-metadata-20261004'
    balance_root=ART/'axial-material-AAA-global-transverse-balance-20261004'
    frozen=json.loads((frozen_root/'result.json').read_text())
    adapted=json.loads((metadata_root/'result.json').read_text())
    balance=json.loads((balance_root/'result.json').read_text())
    if analysis['classification']!='COMPLETE_REFERENCE_ANALYSIS' or analysis['reference_assessment_sha256']!=digest(CE/'AAA/reference_assessment.json'):
        raise ValueError('complete original-rule assessment required')
    if native['returncode']!=0 or native['error'] is not None:
        raise ValueError('native diagnostic incomplete')
    if len(new['statepoint_identities'])!=250:
        raise ValueError('all active batches required')
    if not assessment['ABA_admitted'] and (ART/'axial-material-production-qualified-AB-compensated-20261004/ABA/run_claim.json').exists():
        raise ValueError('ABA cannot start from an unqualified AAA assessment')
    scope_review=json.loads((CE/'white_axial_source_scope_review.json').read_text())
    for name,wanted in scope_review['files'].items():
        if digest(name)!=wanted:raise ValueError('boundary source-scope review input changed')
    evidence=[PARENT/'AAA/statistics.json',PARENT/'AAA/reference_assessment.json',
        CE/'declaration.json',CE/'input_sampling_review.json',CE/'smoke_activation_receipt.json',CE/'input_equivalence_AAA.json',
        CE/'analysis_collection_declaration.json',CE/'white_axial_source_scope_review.json',CE/'AAA/execution.json',CE/'AAA/measurement_admission.json',
        CE/'AAA/native_result.json',CE/'AAA/statistics.json',CE/'AAA/currents_balance_symmetry.json',
        CE/'AAA/reference_assessment.json',CE/'AAA/analysis_result.json',CE/'AAA/aba_guard_rejection.json',
        frozen_root/'execution.json',frozen_root/'result.json',metadata_root/'execution.json',metadata_root/'metadata_admission.json',metadata_root/'result.json',
        balance_root/'declaration.json',balance_root/'result.json',balance_root/'driver_claim.json',balance_root/'AAA/stages.json']
    for report in (new,json.loads((CE/'AAA/currents_balance_symmetry.json').read_text())):
        for name,wanted in report['input_identities'].items():
            if digest(name)!=wanted:raise ValueError('analysis input changed')
        for item in report['statepoint_identities']:
            if digest(item['path'])!=item['sha256']:raise ValueError('statepoint changed')
    for key,item in assessment['evidence'].items():
        if digest(item['path'])!=item['sha256']:raise ValueError('assessment evidence changed')
    for name,wanted in balance['input_identities'].items():
        if digest(name)!=wanted:raise ValueError('transverse diagnostic input changed')
    for name,wanted in frozen['outputs'].items():
        if digest(frozen_root/name)!=wanted:raise ValueError('frozen sensitivity output changed')
    for name,wanted in adapted['outputs'].items():
        if digest(metadata_root/name)!=wanted:raise ValueError('adapted sensitivity output changed')
    for name,wanted in json.loads((metadata_root/'execution.json').read_text())['files'].items():
        if digest(name)!=wanted:raise ValueError('metadata study input changed')
    guard=json.loads((CE/'AAA/aba_guard_rejection.json').read_text())
    if guard['status']!='PASS_ACTUAL_ABA_GUARD_REJECTS_UNQUALIFIED_AAA' or guard['ABA_started']:
        raise ValueError('actual ABA refusal evidence required')
    for item in (guard['assessment'],guard['runtime']):
        if digest(item['path'])!=item['sha256']:raise ValueError('ABA guard evidence changed')
    OUT.mkdir(exist_ok=False);(OUT/'source_record').mkdir()
    sources=['prepare_qualified_AAA_ce_ufs.py','prepare_qualified_AAA_ufs_analysis.py',
        'assess_qualified_AAA_reference_ufs.py','run_qualified_AAA_reference_analysis_ufs.py',
        'frozen_AAA_axial_sensitivities.py','frozen_AAA_axial_sensitivities_metadata.py',
        'audit_AAA_global_transverse_balance.py','run_AAA_global_balance_bounded.py','review_AAA_white_axial_scope.py',
        'reference_statistics.py','compare_balance_symmetry.py',Path(__file__).name]
    for name in sources:shutil.copy2(TOOLS/name,OUT/'source_record'/name)
    rows=list(csv.DictReader((ART/'axial-material-qualified-AAA-observables-20261004/observables.regions.csv').open()))
    keys=sorted((int(row['radial_region']),int(row['axial_cell'])) for row in rows)
    profiles={}
    for label,stats,contract_path in [('Original CE',old,PARENT/'AAA/reference_contract.json'),('Weighted UFS CE',new,CE/'AAA/reference_contract.json')]:
        contract=json.loads(contract_path.read_text())
        grouped={key:[] for key in keys}
        for row in contract['region_layer_bins']:grouped[(row['region'],row['production_axial_cell'])].append(row)
        if any(len(value)!=1 for value in grouped.values()):raise ValueError('one-to-one 12-cell figure mapping required')
        mapped=[grouped[key][0] for key in keys]
        profiles[label]=[sum(stats['reference_nufission_fraction'][i] for i,row in enumerate(mapped)
            if row['production_axial_cell']==z and row['region'] in (4,5,6,7)) for z in range(1,13)]
        if abs(sum(profiles[label])-1)>1e-12:raise ValueError('plot global normalization mapping failed')
    production=[sum(float(row['nufission_fraction']) for row in rows if int(row['axial_cell'])==z and int(row['radial_region']) in (4,5,6,7)) for z in range(1,13)]
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(2,2,figsize=(11,8))
    z=np.arange(6.25,150,12.5)
    axes[0,0].plot(z,production,'o-',label='SPOT saved REAL64')
    for label,values in profiles.items():axes[0,0].plot(z,values,'s--',label=label)
    axes[0,0].set(title='Fuel nu-fission per axial cell',xlabel='z (cm)',ylabel='Fraction of global nu-fission');axes[0,0].legend(fontsize=8)
    colors=['#d1873e','#367b98']
    for index,(label,stats) in enumerate([('Original CE',old),('Weighted UFS CE',new)]):
        diag=summary(stats)
        axes[0,1].plot([5,10],[row['max_abs_lag1'] for row in diag['blocks']],'o-',label=label,color=colors[index])
        axes[1,0].plot(np.linspace(0,150,13),stats['currents']['net_plus_z_per_nufission'],'o-',label=label,color=colors[index])
        axes[1,1].errorbar(index,stats['k']['reactivity_difference_pcm'],yerr=3*stats['k']['sigma_pcm'],fmt='o',color=colors[index],capsize=5)
    axes[0,1].axhline(.5,color='#555',linestyle='--',label='Original lag gate')
    axes[0,1].set(title='Largest source-proxy block correlation',xlabel='Generations per block',ylabel='Absolute lag-one correlation',xticks=[5,10]);axes[0,1].legend(fontsize=8)
    p_faces=list(csv.DictReader((ART/'axial-material-qualified-AAA-observables-20261004/observables.faces.csv').open()))
    p_current=[sum(float(row['current_per_global_nufission']) for row in p_faces if int(row['face'])==face) for face in range(13)]
    axes[1,0].plot(np.linspace(0,150,13),p_current,'o-',label='SPOT saved REAL64')
    axes[1,0].set(title='Signed axial current',xlabel='z (cm)',ylabel='Net +z current / global nu-fission');axes[1,0].legend(fontsize=8)
    axes[1,1].axhspan(-500,500,color='#777',alpha=.12)
    axes[1,1].set(title='SPOT minus CE reactivity',ylabel='pcm; bars: 3 statistical sigma',xticks=[0,1],xticklabels=['Original CE','Weighted UFS CE'])
    for ax in axes.flat:ax.grid(axis='y',alpha=.18)
    fig.suptitle('AAA source-sampling diagnostic: '+assessment['classification'].replace('_',' '),fontsize=13)
    fig.text(.06,.02,'All original gates retained. Profiles are sample means, not pointwise confidence bands.\nSource proxies are not source-bank histories. Current telescoping does not certify full neutron balance.',fontsize=8)
    fig.tight_layout(rect=(0,.07,1,.94));fig.savefig(OUT/'comparison.png',dpi=180);fig.savefig(OUT/'comparison.svg');plt.close(fig)
    combined=dict(schema='AXMAT_UFS_AAA_DIAGNOSIS_CLOSEOUT_V1',classification=assessment['classification'],
        original=summary(old),weighted_UFS=summary(new),frozen_axial=adapted.get('comparisons',{}),
        frozen_axial_classification=frozen['classification'],frozen_axial_error=frozen['error'],
        metadata_study_classification=adapted['classification'],metadata_study_error=adapted['error'],
        metadata_study_total_with_prior_charge_seconds=adapted['total_with_prior_charge_seconds'],
        transverse_balance=balance['normalized_by_fission_source'],ABA_admitted=assessment['ABA_admitted'],
        goal_complete=False,shared_solver_promoted=False,physical_inputs_changed=False,original_thresholds_changed=False,
        input_records={str(p):digest(p) for p in evidence})
    write_new(OUT/'verification.json',combined)
    lines=['2026-10-04: AAA weighted source sampling and axial diagnostics','',
        'A/B snapshots and the AAA four-round numerical convergence results are kept. The full material-comparison goal is not yet complete.',
        'Independent reference verdict of this round: '+assessment['classification'],
        'ABA: '+('admitted; check the actual execution records.' if assessment['ABA_admitted'] else 'not admitted, not started.'),'',
        'Weighted sampling only adds a fixed 1x1x12 UFS mesh; production samples, independent initial source, physical materials, temperature, geometry, boundaries, nuclear data and original gates are all unchanged.',
        'The small sample actually returned non-unit positive source weights, and all 12 axial zones have source particles. This only proves the feature is enabled, not statistical or physical accuracy.',
        f'Full independent reference time {native["elapsed_seconds"]:.3f} s, 100 warm-up batches + 250 statistics batches, 50000 particles per batch, single thread, no repeated attempts.','']
    for label,stats in [('Original reference',old),('Weighted reference',new)]:
        s=summary(stats);k=s['k']
        lines += [f'{label}: k={k["reference"]:.12f} +/- {k["sigma_k"]:.9f}; difference {k["reactivity_difference_pcm"]:.3f} pcm, allowance {k["allowance_pcm"]:.3f} pcm.',
            f'  Flux L2 point estimate/95% upper bound: {stats["point_discrepancies"][0]*100:.4f}% / {stats["conservative_upper_95"][0]*100:.4f}%; original target 1%.',
            f'  Fuel nu-fission maximum difference point estimate/95% upper bound: {stats["point_discrepancies"][1]*100:.4f}% / {stats["conservative_upper_95"][1]*100:.4f}%; original target 3%.',
            '  Verdict: '+stats['classification']+'; unconfirmed items: '+(', '.join(stats['inconclusive_reasons']) or 'none')]
        for b in s['blocks']:lines.append(f'  Block {b["length"]}: {len(b["failed_channels"])} source proxy channels failed; maximum lag-1 correlation {b["max_abs_lag1"]:.6f}; reference resolution '+('PASS' if b['resolution_passed'] else 'unconfirmed'))
        for name,b in s['history_bridges'].items():
            lines.append(f'  Warm-up/statistics bridge {name}: '+('PASS' if b['passed'] else 'failed')+f'; Welch z={b["welch_z"]:.6f}, original allowance 3.29.')
    lines += ['', 'Full AAA checks:', *[f'  {key}: {value}' for key,value in assessment['checks'].items()], '',
        'When statistics are unconfirmed, differences are diagnostic only and cannot claim passing physical accuracy acceptance. No per-layer/per-group fitting or normalization.', '',
        'Axial comparison with fixed radial state: '+frozen['classification']]
    if frozen['error']:lines.append('  Reason not completed: '+frozen['error'])
    lines += ['  The original attempt completed the cold-start baseline; the 24-cell case was stopped before solving by the old axial storage size of the fixed basis. That record is kept.',
        '  The new version only adapts STATE-VECTOR(9) of each reference package; all other bytes of the file are identical; the native size check and per-group basis/radial coefficient checks are kept.',
        '  The baseline solve is not repeated; the original attempt time counts toward the 1440 s total limit.',
        '  New version verdict: '+adapted['classification']]
    if adapted['error']:lines.append('  New version reason not completed: '+adapted['error'])
    for label,values in adapted.get('comparisons',{}).items():lines.append('  '+label+': '+json.dumps(values,ensure_ascii=False))
    lines += ['  These are independent fixed-radial sensitivities; no new radial transport or coupled iteration was run; they cannot be subtracted item by item for attribution, nor release ABA.', '',
        'Saved double-precision P0 overall accounts (relative to the fission source):',
        *[f'  {name}: {value:.12e}' for name,value in balance['normalized_by_fission_source'].items()],
        '  This uses the original multigroup transfer and transport correction coefficients and reports the net contribution of the closure term separately; it is not an independent continuous-energy absorption measurement.','',
        'Next: continue with AAA source history and the failed physical accuracy, then complete independent admission, and finally run ABA.',
        'Source review recorded the structural difference between white-boundary angular redistribution and the axial scalar radial term. This is only a lead for later comparison; it has not been confirmed to quantitatively explain this round\'s difference.',
        'verification.json keeps all actual inputs and result summaries; comparison.png uses the verified radial/axial mapping. Old records are not overwritten.']
    with (OUT/'REPORT.txt').open('x') as stream:stream.write('\n'.join(lines)+'\n')
    with (OUT/'result.sha256').open('x') as stream:
        for p in sorted(OUT.rglob('*')):
            if p.is_file() and p.name!='result.sha256':stream.write(f'{digest(p)}  {p.relative_to(OUT)}\n')
    for line in (OUT/'result.sha256').read_text().splitlines():
        expected,name=line.split('  ',1)
        if digest(OUT/name)!=expected:raise ValueError('closeout seal verification failed')
    print(json.dumps(dict(classification=assessment['classification'],report=str(OUT/'REPORT.txt'),seal_sha256=digest(OUT/'result.sha256')),ensure_ascii=False,indent=2))


if __name__=='__main__':main()
