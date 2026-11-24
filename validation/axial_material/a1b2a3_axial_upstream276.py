#!/usr/bin/env python3
"""A separate, single twenty-second axial trial with flushed solver diagnostics.

All five completed predecessor stages are reused by verified copies. Nothing
runs on import, preparation, or verification. A failed trial cannot be resumed.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import pwd
import resource
import re
import signal
import subprocess
import shutil
import stat
import sys
import time

import a1b2a3_rebuilt_preflight as pf
import a1b2a3_rebuilt_host as previous
import a1b2a3_bounded_engineering as bounded
import a1b2a3_bounded_readback as readback
import a1b2a3_axial_alias_contract as contract
import a1b2a3_axial_upstream276_readback as upstream276
import a1b2a3_saved_readback_liveness as diagnostic_liveness
import a1b2a3_axial_upstream276_fd as upstream276_fd
import a1b2a3_local_guard as guard
from a1b2a3_local_resources import within, scan, OUTPUT_BOUND, SOURCE_BOUND, RECEIPT_RESERVE

ROOT = pf.ROOT
BUNDLE = ROOT / 'validation/artifacts/a1b2a3-axial-upstream276-plan-20261024'
PLAN_PATH = BUNDLE / 'PLAN.json'
OUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream276-test-20261024'
CONTEXT = OUT / 'context'
RESULT = OUT / 'RESULT.json'
PREDECESSOR_CONTROL = bounded.BUNDLE
PREDECESSOR_OUTPUT = bounded.OUT
PREDECESSOR_PLAN_SHA = '14b4652fe673dd88d0052933b551e55796abb51c2c13cf7934fa87fbd966492b'
PREDECESSOR_RESULT_SHA = 'af5c475796991876a61680bcb5a5caabf93621982716d6295229333479d84476'
SCHEMA = 'A1B2A3_AXIAL_UPSTREAM276_PLAN_V1'
RESULT_SCHEMA = 'A1B2A3_AXIAL_UPSTREAM276_RESULT_V1'
STAGES, STAGE_CAPS, WHOLE_SECONDS = ['axial'], {'axial': 20}, 300
# Effective only after explicit user approval and a newly sealed source review.
# No predecessor CAPS dictionary or historical receipt is modified.
FRESH_BUDGET_BYTES = 2**31  # This new profile has no approved disk exception.
SOURCE_FILES = dict(driver=Path(__file__).resolve(),
    fd=ROOT / 'validation/axial_material/a1b2a3_axial_upstream276_fd.py',
    contract=ROOT / 'validation/axial_material/a1b2a3_axial_alias_contract.py',
    upstream276=ROOT / 'validation/axial_material/a1b2a3_axial_upstream276_readback.py',
    runtime_builder=ROOT / 'runtime/a1b2a3/upstream276_build.py',
    runtime_logger=ROOT / 'runtime/a1b2a3/upstream276_logger.f90')
DIAGNOSTIC_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-upstream276-runtime-20261024'
ALIAS_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-alias-plan-20261021'
ALIAS_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-alias-test-20261021'
PROGRESS_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-progress-plan-20261022'
PROGRESS_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-progress-test-20261022'
PROGRESS_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-progress-runtime-20261022'
PROGRESS_PLAN_SHA = '7e99cc0f3f225311bd64a9e2543dead1e45763e84de0027439ccc6c2b6173e2f'
PROGRESS_RESULT_SHA = 'fb80412d531cdcc52e86f29825a1d3ddca285c65839b47e1c4bc311737124f50'
RESIDUAL_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-residual-plan-20261022'
RESIDUAL_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-residual-test-20261022'
RESIDUAL_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-residual-runtime-20261022'
RESIDUAL_PLAN_SHA = 'e4db1393c24c43ec0fc5ad343cc9ea031fa5d100782ed79c70fcb8fa9c29d89d'
RESIDUAL_RESULT_SHA = '839455a27838ec91165e1b04b286d29e7da54bf9b09b08c8e6df7668ca296936'
RESIDUAL_READBACK = ROOT / 'validation/axial_material/a1b2a3_axial_residual_readback.py'
RESIDUAL_READBACK_SHA = '4caa3c773d6eb2f5c265fdd1ec72dd7ca55df714fd082f3c269ad0be1c2e2860'
GROUPED_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-grouped-plan-20261022'
GROUPED_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-grouped-test-20261022'
GROUPED_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-grouped-runtime-20261022'
GROUPED_PLAN_SHA = '04e1abd7324b72635407afb7be8d7b8b9ece7b3448370202d9411d567eb0c52a'
GROUPED_RESULT_SHA = 'b42ca3d48ab8f0b3555a2b57229ceffce439aa4fb5bb8cab584a1ea9aca094eb'
GROUPED_READBACK = ROOT / 'validation/axial_material/a1b2a3_axial_grouped_readback.py'
GROUPED_READBACK_SHA = '14d938b9a528d4c5aa605bd6bfe8ec646d8c07725c3d3b1171143a6f7d230111'
SOURCETERM_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-sourceterm-plan-20261022'
SOURCETERM_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-sourceterm-test-20261022'
SOURCETERM_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-sourceterm-runtime-20261022'
SOURCETERM_PLAN_SHA = '4a91bc7077c68860e9419216fd071a9e2298b6f36b057b375a356bce04039ad6'
SOURCETERM_RESULT_SHA = 'a022026a210e2a03301acf02f4b29d70ccb0fdd7fde91484c2b2047ff561b370'
SOURCETERM_READBACK = ROOT / 'validation/axial_material/a1b2a3_axial_sourceterm_readback.py'
SOURCETERM_READBACK_SHA = '3dbe1bb6c4a08710f9ca8f34844feb7c681bbe4d89487613fee6842b110edad7'
DONORFLOW_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-donorflow-plan-20261022'
DONORFLOW_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-donorflow-test-20261022'
DONORFLOW_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-donorflow-runtime-20261022'
DONORFLOW_PLAN_SHA = '28c8fb9cadfcfff15bb835d29fac892180266390f3ff67e740ed44f598c7b898'
DONORFLOW_RESULT_SHA = 'aebc56d10ad6de4a0993dd7c649e0c8d9da1b73ca54d19f3486b8e865138aaf9'
DONORFLOW_READBACK = ROOT / 'validation/axial_material/a1b2a3_axial_donorflow_readback.py'
DONORFLOW_READBACK_SHA = '6d471c4d2d96eb9a74da264f0b9c1c71e7dbde161d299ce66e7888734cc80f9f'
# Reuse the original actual verification receipt without claiming a new run.
VERIFICATION_CONTROL = DONORFLOW_CONTROL
UPSTREAM_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-upstream-plan-20261022'
UPSTREAM_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream-test-20261022'
UPSTREAM_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-upstream-runtime-20261022'
UPSTREAM_PLAN_SHA = '71f980d59e7a12bbd733174456e2c60deb1920ea4168c5619b2e8fe6b9f4571c'
UPSTREAM_RESULT_SHA = '9ba047f75878c4ff091976b80836339382eddba65c2cff5092d1a9dd0e699472'
UPSTREAM_READBACK = ROOT / 'validation/axial_material/a1b2a3_axial_upstream_readback.py'
UPSTREAM_READBACK_SHA = '0d7d133b26472b1c40df8bb6f9e740e5f5ffb9d948c6c6de5451b68fb74bf0c2'
UPSTREAM306_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-upstream306-plan-20261022'
UPSTREAM306_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream306-test-20261022'
UPSTREAM306_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-upstream306-runtime-20261022'
UPSTREAM306_PLAN_SHA = 'c28b910f13607561e85719531de50d3f62e06995f8f4d24061673ab8c57bd7d6'
UPSTREAM306_RESULT_SHA = '79b6a2ad5e462779eb32066c6b22418ae6a7b180e30d7e3383a38d143880c399'
UPSTREAM306_READBACK = ROOT / 'validation/axial_material/a1b2a3_axial_upstream306_readback.py'
UPSTREAM306_READBACK_SHA = '18a3062b9ecdc17de9226bb77571be9ba3a4e6f7a51942df7890af8a4fce15bb'
UPSTREAM303_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-upstream303-plan-20261022'
UPSTREAM303_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream303-test-20261022'
UPSTREAM303_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-upstream303-runtime-20261022'
UPSTREAM303_PLAN_SHA = 'c488b03a2cf1237d04ba41dcd6e5602044c6c44fe17178773a8846430c83d3fc'
UPSTREAM303_RESULT_SHA = 'dbd9cc1cbb05439faecbb12e7bf27648fa7139f18c81474b49f7ccfe0e732c58'
UPSTREAM303_RESULT_BYTES = 20752975
UPSTREAM303_READBACK = ROOT / 'validation/axial_material/a1b2a3_axial_upstream303_readback.py'
UPSTREAM303_READBACK_SHA = '5a9e8243056e8cb17291f9d03c11a3656815217533fe89f0498263e861ef01c9'
UPSTREAM300_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-upstream300-plan-20261023'
UPSTREAM300_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream300-test-20261023'
UPSTREAM300_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-upstream300-runtime-20261023'
UPSTREAM300_PLAN_SHA = 'dfc7fbf4ba805e0add75456238da394cfa76c272006fc63c55dc8cddf5851eed'
UPSTREAM300_RESULT_SHA = 'b71d3e2c2c0f8903ab996c81cbededbf5137039f2fc415e286c76979dfa97d82'
UPSTREAM300_RESULT_BYTES = 25352813
UPSTREAM300_READBACK = ROOT / 'validation/axial_material/a1b2a3_axial_upstream300_readback.py'
UPSTREAM300_READBACK_SHA = '260e67fd6e6c79b6f66ace614a53519e395dc0ebb4522d0f2aefddefa0c9a7c7'
UPSTREAM297_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-upstream297-plan-20261023'
UPSTREAM297_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream297-test-20261023'
UPSTREAM297_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-upstream297-runtime-20261023'
UPSTREAM297_PLAN_SHA = '36676fb2e46163645ca443e724ccfed6948cb042aebed8fbd99ed7b48944ef07'
UPSTREAM297_RESULT_SHA = 'e2674ba0c1da2d827c3c7f5c41fb694e402ee1bce3b72be1b6becfcbc0d0730a'
UPSTREAM297_RESULT_BYTES = 27742705
UPSTREAM297_READBACK = ROOT / 'validation/axial_material/a1b2a3_axial_upstream297_readback.py'
UPSTREAM297_READBACK_SHA = 'dfde7448b5234b789ce9f7732dbc2e947d42dfb7be12c63f49f65a587c750133'

FAILED_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-upstream294-plan-20261023'
FAILED_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream294-test-20261023'
FAILED_PLAN_SHA = '0c75775cb6eb6d76d285eb1a6397e72937cc910711c9b4d34c0be375df4a560a'
FAILED_RESULT_SHA = '34f9dbd239300079f74eab0f1f7c84550c4f1954e09d93b855e3ebfc6daab05d'
FAILED_CLAIM_SHA = '431c006b79f086cd8a807e93ee296aa466759aa2e347c2a4ea76d44c3c0e40c3'

PERMISSION_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-upstream294-permission-plan-20261023'
PERMISSION_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream294-permission-test-20261023'
PERMISSION_PLAN_SHA = '1ed5c85067a4825159d9f31740558e50e1066875d66f1676468ec44b8a7d00b5'
PERMISSION_RESULT_SHA = '40fa8a8177c32bf9589df9bbcda4f9dbde7498ab179859279c40a72af3debce4'
PERMISSION_CLAIM_SHA = 'daad32e0927de201cd46d9b2d6c9badedcf314bfa9ebc3f68038fd97fe568b96'
CONTROL_BOUND = 2 * 2**20
AUTHORIZATION_SHA = None  # Reject until this profile receives its own authorization.
PS_PATH = Path('/bin/ps')
PROBE_CODE = 'import time; time.sleep(10)'
PROBE_POLICY = dict(schema='A1B2A3_UPSTREAM276_PROBE_POLICY_V1',
    sample_timeout_seconds=2, cleanup_term_seconds=1, cleanup_kill_seconds=1,
    total_probe_seconds=5, before_output_or_execution_claim=True,
    fixed_child_code=PROBE_CODE, ps_arguments=['-o', 'rss=', '-p'],
    positive_rss_below_mib=512, same_host_process_required=True,
    probe_is_not_engineering_attempt=True, original_watchdog_unchanged=True)

UPSTREAM291_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-upstream291-plan-20261023'
UPSTREAM291_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream291-test-20261023'
UPSTREAM291_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-upstream291-runtime-20261023'
UPSTREAM291_PLAN_SHA = '0c544fada00de464566f828552b2f746ecbee984bb72e7d0d7d4dcdf7bf04848'
UPSTREAM291_RESULT_SHA = '4e7652b8f891d0754222faad6e854fecb340e0c96edeafa950d73629080bb220'
UPSTREAM291_RESULT_BYTES = 18955112
UPSTREAM291_CLAIM_SHA = '591988cd5901358b2be2b8a383488e896ba73bbe8aee6464890b1dfdbc76c66d'

UPSTREAM288_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-upstream288-plan-20261023'
UPSTREAM288_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream288-test-20261023'
UPSTREAM288_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-upstream288-runtime-20261023'
UPSTREAM288_PLAN_SHA = '96bb923b843704a214334194358c4536c806fd70f7e63ffc48f87fd065976177'
UPSTREAM288_RESULT_SHA = '8e3cfeee647c11faf1b8d8de9716d5162253b6e3231717895be1e6399b7617f1'
UPSTREAM288_RESULT_BYTES = 20058301
UPSTREAM288_CLAIM_SHA = '307a9f185ed6a89831c8f5416229ec7c273235b8954e60c974b2ea0b84837098'
UPSTREAM285_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-upstream285-plan-20261023'
UPSTREAM285_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream285-test-20261023'
UPSTREAM285_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-upstream285-runtime-20261023'
UPSTREAM285_PLAN_SHA = 'd20b3dd9df9522aa10cac4b7abc420b1cf40454e31632354c272f4ea8d3fa0a6'
UPSTREAM285_RESULT_SHA = 'bc085ecda41351b8a88cd943abd7e562963c5017f989ce05a0b8d5bbdc4f6256'
UPSTREAM285_RESULT_BYTES = 19522589
UPSTREAM285_CLAIM_SHA = 'd75d69df5e4293c4c874a21bca2718cfd4b42919db7cfcaf770500a74525de4e'

UPSTREAM282_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-upstream282-plan-20261023'
UPSTREAM282_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream282-test-20261023'
UPSTREAM282_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-upstream282-runtime-20261023'
UPSTREAM282_PLAN_SHA = '611fafd3a329b7a7f634fe3b2bb0e609d0fb42e6b65f152c15a360a2a16b981f'
UPSTREAM282_RESULT_SHA = 'c7b92de95bac7539c53f80d97d0e4d8f050faf1a7a57f9553a01ffb356dcee9c'
UPSTREAM282_RESULT_BYTES = 23531036
UPSTREAM282_CLAIM_SHA = 'a0bc873c284a6147cd4ae01e0aa1d396159c7961ec05024caee759c45130ff7d'

UPSTREAM279_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-upstream279-plan-20261023'
UPSTREAM279_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream279-test-20261023'
UPSTREAM279_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-upstream279-runtime-20261023'
UPSTREAM279_PLAN_SHA = 'd89a5d16268fe941253c47c2c43065f8df362344ca645714e89c0ac5816e3a46'
UPSTREAM279_RESULT_SHA = '321c049ffa189c910c2979052a86caa9a19699b6ba6705fc81e4c735797c03ea'
UPSTREAM279_RESULT_BYTES = 24632599
UPSTREAM279_CLAIM_SHA = '261fe9081cd30eca998ec2334f11f04fef401bb35e3e1a7de812746a49ba58aa'
SAVED279_CONTROL = ROOT / 'validation/artifacts/a1b2a3-upstream279-saved-recovery-20261024'
SYNTHETIC279_CONTROL = ROOT / 'validation/artifacts/a1b2a3-upstream279-synthetic-memory-20261024'
EVIDENCE_ROOT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream276-evidence-20261024'
LIVENESS_FACTORY = ROOT / 'validation/axial_material/a1b2a3_saved_readback_liveness.py'
LIVENESS_FACTORY_SHA = '4bfa1f09d53a9fdf4672b9d005470581f6f51d9e20b037305cf11cf94b8bf0e9'
DIAGNOSTIC_MEMORY_POLICY = dict(pinned_predecessor_derivation=True, predecessor_layers=14,
    new_layer_dead_buffers_released=True, reverse_ast_exact=True,
    release_compared_diagnostic=True, original_readers_unchanged=True)

PLAN_PERSISTENCE_POLICY = dict(format='complete_compact_json', sort_keys=True,
    separators=[',',':'], allow_nan=False, trailing_newline=True,
    preserve_all_fields=True, exclusive_create=True, fsync=True,
    fixed_path_only=True, no_partial_plan=True, control_bytes_bound=2*2**20)


SYSTEMPS_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-upstream294-systemps-plan-20261023'
SYSTEMPS_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream294-systemps-test-20261023'
SYSTEMPS_RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-upstream294-runtime-20261023'
SYSTEMPS_PLAN_SHA = 'a65231d62a5384320ced0afa563614872472c9da53c7acd369ab5de8fff724ed'
SYSTEMPS_RESULT_SHA = 'c8f2bd211fb286ee55a5ec8629a857cc6d8dcd11284b068333b29134ae2d4543'
SYSTEMPS_RESULT_BYTES = 33603523
SYSTEMPS_CLAIM_SHA = '784d258799e3064a670cbb1889a4c740385d91c0b23ffebb76f78f33ab12d123'
SAVED_SYSTEMPS_READER = ROOT / 'validation/axial_material/a1b2a3_systemps_saved_result.py'
SAVED_SYSTEMPS_READER_SHA = '155aee8ff245149485e437cb0e88c1b905701e6ffeded76f61a1804b5f443878'
RESULT_PERSISTENCE_POLICY = dict(encoding='UTF-8', sort_keys=True, separators=[',', ':'],
    allow_nan=False, trailing_newline=True, compact_metadata_bound_bytes=32*2**20,
    output_bound_bytes=128*2**20, exclusive_create=True, fsync=True,
    preserve_all_fields=True, no_partial_result=True,
    refusal_receipt='RESULT_PERSISTENCE_REFUSAL.json', refusal_never_grants_science=True)

RESULT_METADATA_BOUND = 32 * 2**20
INPUT_NAMES = ('plane3_rcon.xsm', 'radial1.bin', 'radial2.bin', 'radial3.bin',
    'basis.xsm', 'axial_track_unmarked.xsm', 'axial_macro.xsm', 'axial_track.xsm',
    'global_rcon.xsm', 'initial_system.xsm')
QUALIFICATION = dict(bounded.QUALIFICATION)
RESOURCE_POLICY = dict(bounded.RESOURCE_POLICY,
    new_control_bound_bytes=CONTROL_BOUND,
    result_persistence=RESULT_PERSISTENCE_POLICY,
    rss_permission_preflight=PROBE_POLICY,
    fresh_budget_bytes=FRESH_BUDGET_BYTES,
    original_fresh_budget_bytes=pf.CAPS['fresh_bytes'],
    fresh_scope='All 87 original roots, retained successor roots, external dependencies, open-unlinked files and complete reserves remain charged. Only this explicit profile fresh cap changes; history/free fresh reservations use the same new amount.',
    reuse='All ten saved input files are copied to fresh context with full SHA and live source current7; no predecessor stage is executed.',
    correction='The same alias-corrected deck is reused byte for byte. Only the independent runtime adds bounded, flushed diagnostic markers; no numerical input changes.',
    diagnostics='An independent sixteenth stream observes groups 274/275/276, nine transfers to 277/278/279 and twelve feedback edges from groups 280/281 into all six groups. Feedback is an explicitly measured subset of the 367-group external source and is never added twice. Actual old inputs and conditional next products, raw and recipient-modal coordinates, and frozen groups are distinguished. First 64 inner iterations are dense; later adjacent pairs have explicit gaps. Previous fifteen streams and parsers remain unchanged. New Host readback explicitly derives the pinned fourteen predecessor delegation layers, releases the new layer input buffers, and releases the compared diagnostic tree; all reverse AST proofs and all original acceptance checks remain required. New stream is bounded at 4 MiB and 4096 events; total log stays at 32 MiB and output at 128 MiB. Independent stream caps do not promise all streams can simultaneously exhaust their caps. The current fixed RESULT and exact prior303/prior300/prior297 RESULTS use their existing 32 MiB bounded reader. The fixed prior291, prior288, prior285, prior282 and prior279 RESULTS each use a separate exact-pin 32 MiB predecessor reader. The new PLAN preserves every field in compact JSON with exclusive creation and the unchanged 2 MiB control cap. Diagnostic equality preserves the original sorted finite JSON encoding exactly with complete left-then-right validation and full streaming comparison; it does not replace equality with a hash or relax any metadata bound. All other metadata keeps its original loader. The exact prior systemps RESULT uses its immutable saved-only recovery reader. New RESULT persistence uses complete compact JSON with the same strict 32 MiB bound and an exclusive fail-closed refusal receipt if it cannot be saved. No source propagation observation grants scientific convergence; timeout is STOPPED_NO_RETRY.')
compact, inventory, current = bounded.compact, bounded.inventory, bounded.current
owner_budget, number, group_absent, preserved = bounded.owner_budget, bounded.number, bounded.group_absent, bounded.preserved
future_absent = bounded.future_absent


class ResultPersistenceRefusal(RuntimeError):
    def __init__(self, reason, report_pin=None):
        super().__init__(reason)
        self.reason, self.report_pin = reason, report_pin


def write_result_compact(report, checkpoint=lambda: None):
    """Write every result field once, bounded before creating the final file.

    Only serialization whitespace changes. Iteration hashes the complete
    deterministic UTF-8 payload, including its newline, without a second full
    encoded copy. A refusal never leaves a partial RESULT or grants science.
    """
    pf.need(not os.path.lexists(RESULT), 'result already exists; no overwrite')
    refusal_path=OUT/'RESULT_PERSISTENCE_REFUSAL.json'
    pf.need(not os.path.lexists(refusal_path), 'persistence refusal already exists; no retry')
    pf.no_symlinks(OUT)
    digest=hashlib.sha256(); count=0; payload=bytearray(); budget_tick=0
    serialization_error=None
    try:
        encoder=json.JSONEncoder(sort_keys=True,separators=(',',':'),allow_nan=False,ensure_ascii=True)
        for piece in encoder.iterencode(report):
            raw=piece.encode('utf-8'); count+=len(raw); digest.update(raw)
            if payload is not None:
                if count<RESULT_METADATA_BOUND:payload.extend(raw)
                else:payload=None
            budget_tick+=len(raw)
            if budget_tick>=65536:checkpoint();budget_tick=0
        count+=1;digest.update(b'\n')
        if payload is not None:
            if count<RESULT_METADATA_BOUND:payload.extend(b'\n')
            else:payload=None
    except BaseException as exc:
        serialization_error=exc;payload=None
    # inventory rejects links/special files and preserves the exact current7
    # accounting used elsewhere by the Host. No generic metadata cap changes.
    entries=inventory(OUT,exclude=(RESULT,refusal_path))
    existing_bytes=sum(item[4] for item in entries.values())
    reason=None
    if serialization_error is not None:reason='serialization or persistence checkpoint refused: '+repr(serialization_error)
    elif payload is None:reason='compact RESULT metadata must be strictly below 32 MiB'
    elif existing_bytes+count>=OUTPUT_BOUND:reason='complete output including compact RESULT exceeds 128 MiB'
    created_identity=None;fd=None
    if reason is None:
        try:
            checkpoint()
            fd=os.open(RESULT,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            created_identity=pf.identity(os.fstat(fd))
            view=memoryview(payload);offset=0
            while offset<len(view):
                written=os.write(fd,view[offset:offset+65536])
                if written<=0:raise OSError('zero-length RESULT write')
                offset+=written
                checkpoint()
            os.fsync(fd)
            written_info=os.fstat(fd)
            pf.need(stat.S_ISREG(written_info.st_mode) and written_info.st_nlink==1 and
                (written_info.st_dev,written_info.st_ino)==tuple(created_identity[:2]) and
                written_info.st_size==count,'new RESULT write identity/size')
            os.close(fd);fd=None
            result_pin=pf.stable_pin(RESULT)
            pf.need(result_pin['identity'][:2]==created_identity[:2] and
                    result_pin['sha256']==digest.hexdigest() and result_pin['size_bytes']==count,
                    'complete compact RESULT persisted bytes')
            return result_pin
        except BaseException as exc:
            reason='exclusive compact RESULT persistence failed: '+repr(exc)
            if fd is not None:os.close(fd);fd=None
            # Remove only the inode created by this call. A foreign replacement
            # is never removed and the refusal explicitly records that failure.
            if created_identity is not None and os.path.lexists(RESULT):
                info=RESULT.lstat()
                if stat.S_ISREG(info.st_mode) and (info.st_dev,info.st_ino)==tuple(created_identity[:2]):
                    RESULT.unlink()
                else:reason+='; foreign RESULT identity retained'
    receipt=dict(schema='A1B2A3_UPSTREAM276_RESULT_PERSISTENCE_REFUSAL_V1',
        status='STOPPED_RESULT_PERSISTENCE_REFUSAL',reason=reason,no_retry=True,
        original_report_status=report.get('status'),original_failure=report.get('failure'),
        complete_serialization=serialization_error is None,
        encoded_bytes=count if serialization_error is None else None,
        encoded_sha256=digest.hexdigest() if serialization_error is None else None,
        result_metadata_bound_bytes=RESULT_METADATA_BOUND,output_bound_bytes=OUTPUT_BOUND,
        existing_output_bytes=existing_bytes,plan_pin=report.get('plan_pin'),
        completed_stages=[],scientific_acceptance=False,physics_qualified=False,
        full_diagnostics_not_persisted=True,raw_logs_and_claim_retained=True,
        actual_stage_count=len(report.get('actual_stages',[])),
        preserved_output_pins=report.get('output_pins',{}))
    raw=(json.dumps(receipt,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    report_pin=None
    if len(raw)<65536 and existing_bytes+len(raw)<OUTPUT_BOUND:
        with os.fdopen(os.open(refusal_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        report_pin=pf.stable_pin(refusal_path)
    raise ResultPersistenceRefusal(reason,report_pin)


def read_result(pin):
    """Bound only this profile RESULT and three exact saved predecessor RESULTS.

    The shared 16 MiB metadata loader and all input/source readers are unchanged.
    Every read still requires the complete current7 pin and SHA over one FD.
    """
    path = Path(pin['path'])
    prior = {UPSTREAM303_OUTPUT / 'RESULT.json': (UPSTREAM303_RESULT_SHA, UPSTREAM303_RESULT_BYTES),
             UPSTREAM300_OUTPUT / 'RESULT.json': (UPSTREAM300_RESULT_SHA, UPSTREAM300_RESULT_BYTES),
             UPSTREAM297_OUTPUT / 'RESULT.json': (UPSTREAM297_RESULT_SHA, UPSTREAM297_RESULT_BYTES)}
    pf.need(path == RESULT or path in prior, 'fixed saved-result path')
    pf.need(type(pin.get('size_bytes')) is int and 0 < pin['size_bytes'] < RESULT_METADATA_BOUND,
            'bounded saved-result metadata size')
    if path in prior:
        pf.need((pin['sha256'], pin['size_bytes']) == prior[path], 'exact prior saved result bytes')
    pf.stable_pin(path, expected=pin)
    pf.no_symlinks(path)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), 'rb') as stream:
        pf.need(pf.identity(os.fstat(stream.fileno())) == pin['identity'], 'result metadata open changed')
        raw = stream.read(pin['size_bytes'] + 1)
        pf.need(pf.identity(os.fstat(stream.fileno())) == pin['identity'], 'result metadata EOF changed')
    pf.need(len(raw) == pin['size_bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256'] and
            pf.identity(path.lstat()) == pin['identity'], 'result metadata changed')
    return json.loads(raw)


def prior_progress_pins():
    """Bind the unchanged earlier diagnostic without executing its verifier."""
    pp = pf.stable_pin(PROGRESS_CONTROL / 'PLAN.json')
    rp = pf.stable_pin(PROGRESS_OUTPUT / 'RESULT.json')
    pf.need(pp['sha256'] == PROGRESS_PLAN_SHA and rp['sha256'] == PROGRESS_RESULT_SHA,
            'exact sealed prior progress plan/result')
    result = pf.read_json(rp)
    pf.need(pf.same_json(result['plan_pin'], pp) and result['status'] == 'STOPPED_NO_RETRY' and
        result['completed_stages'] == [] and result['scientific_readback'] is None and
        result['axial_output_pin'] is None, 'prior progress remains stopped without science')
    prior_plan = pf.read_json(pp)
    roots = (PROGRESS_CONTROL, PROGRESS_OUTPUT, PROGRESS_RUNTIME)
    selected = {pin['path']: pin for pin in pf.full_pins(prior_plan) + pf.full_pins(result)
                if within(Path(pin['path']), roots)}
    selected.update({pp['path']: pp, rp['path']: rp})
    pf.verify_pins(list(selected.values()))
    return pp, rp, {'prior_progress_' + str(index): selected[path]
                    for index, path in enumerate(sorted(selected))}


def prior_residual_pins():
    pp, rp = pf.stable_pin(RESIDUAL_CONTROL / 'PLAN.json'), pf.stable_pin(RESIDUAL_OUTPUT / 'RESULT.json')
    pf.need(pp['sha256'] == RESIDUAL_PLAN_SHA and rp['sha256'] == RESIDUAL_RESULT_SHA,
            'exact sealed preceding residual plan/result')
    result, prior_plan = pf.read_json(rp), pf.read_json(pp)
    pf.need(pf.same_json(result['plan_pin'], pp) and result['status'] == 'STOPPED_NO_RETRY' and
        result['completed_stages'] == [] and result['scientific_readback'] is None and
        result['axial_output_pin'] is None, 'prior residual remains stopped without science')
    roots = (RESIDUAL_CONTROL, RESIDUAL_OUTPUT, RESIDUAL_RUNTIME)
    selected = {pin['path']: pin for pin in pf.full_pins(prior_plan) + pf.full_pins(result)
                if within(Path(pin['path']), roots)}
    selected.update({pp['path']: pp, rp['path']: rp})
    pf.verify_pins(list(selected.values()))
    return pp, rp, {'prior_residual_' + str(index): selected[path]
                    for index, path in enumerate(sorted(selected))}


def prior_grouped_pins():
    pp, rp = pf.stable_pin(GROUPED_CONTROL / 'PLAN.json'), pf.stable_pin(GROUPED_OUTPUT / 'RESULT.json')
    pf.need(pp['sha256'] == GROUPED_PLAN_SHA and rp['sha256'] == GROUPED_RESULT_SHA,
            'exact sealed preceding grouped plan/result')
    result, prior_plan = pf.read_json(rp), pf.read_json(pp)
    pf.need(pf.same_json(result['plan_pin'], pp) and result['status'] == 'STOPPED_NO_RETRY' and
        result['completed_stages'] == [] and result['scientific_readback'] is None and
        result['axial_output_pin'] is None, 'prior grouped remains stopped without science')
    roots = (GROUPED_CONTROL, GROUPED_OUTPUT, GROUPED_RUNTIME)
    selected = {pin['path']: pin for pin in pf.full_pins(prior_plan) + pf.full_pins(result)
                if within(Path(pin['path']), roots)}
    selected.update({pp['path']: pp, rp['path']: rp})
    pf.verify_pins(list(selected.values()))
    return pp, rp, {'prior_grouped_' + str(index): selected[path]
                    for index, path in enumerate(sorted(selected))}


def prior_sourceterm_pins():
    pp, rp = pf.stable_pin(SOURCETERM_CONTROL / 'PLAN.json'), pf.stable_pin(SOURCETERM_OUTPUT / 'RESULT.json')
    pf.need(pp['sha256'] == SOURCETERM_PLAN_SHA and rp['sha256'] == SOURCETERM_RESULT_SHA,
            'exact sealed preceding sourceterm plan/result')
    result, prior_plan = pf.read_json(rp), pf.read_json(pp)
    pf.need(pf.same_json(result['plan_pin'], pp) and result['status'] == 'STOPPED_NO_RETRY' and
        result['completed_stages'] == [] and result['scientific_readback'] is None and
        result['axial_output_pin'] is None, 'prior sourceterm remains stopped without science')
    roots = (SOURCETERM_CONTROL, SOURCETERM_OUTPUT, SOURCETERM_RUNTIME)
    selected = {pin['path']: pin for pin in pf.full_pins(prior_plan) + pf.full_pins(result)
                if within(Path(pin['path']), roots)}
    selected.update({pp['path']: pp, rp['path']: rp})
    pf.verify_pins(list(selected.values()))
    return pp, rp, {'prior_sourceterm_' + str(index): selected[path]
                    for index, path in enumerate(sorted(selected))}


def prior_donorflow_pins():
    pp, rp = pf.stable_pin(DONORFLOW_CONTROL / 'PLAN.json'), pf.stable_pin(DONORFLOW_OUTPUT / 'RESULT.json')
    pf.need(pp['sha256'] == DONORFLOW_PLAN_SHA and rp['sha256'] == DONORFLOW_RESULT_SHA,
            'exact sealed preceding donorflow plan/result')
    result, prior_plan = pf.read_json(rp), pf.read_json(pp)
    pf.need(pf.same_json(result['plan_pin'], pp) and result['status'] == 'STOPPED_NO_RETRY' and
        result['completed_stages'] == [] and result['scientific_readback'] is None and
        result['axial_output_pin'] is None, 'prior donorflow remains stopped without science')
    roots = (DONORFLOW_CONTROL, DONORFLOW_OUTPUT, DONORFLOW_RUNTIME)
    selected = {pin['path']: pin for pin in pf.full_pins(prior_plan) + pf.full_pins(result)
                if within(Path(pin['path']), roots)}
    selected.update({pp['path']: pp, rp['path']: rp})
    pf.verify_pins(list(selected.values()))
    return pp, rp, {'prior_donorflow_' + str(index): selected[path]
                    for index, path in enumerate(sorted(selected))}


def prior_upstream_pins():
    pp, rp = pf.stable_pin(UPSTREAM_CONTROL / 'PLAN.json'), pf.stable_pin(UPSTREAM_OUTPUT / 'RESULT.json')
    pf.need(pp['sha256'] == UPSTREAM_PLAN_SHA and rp['sha256'] == UPSTREAM_RESULT_SHA,
            'exact sealed preceding upstream plan/result')
    result, prior_plan = pf.read_json(rp), pf.read_json(pp)
    pf.need(pf.same_json(result['plan_pin'], pp) and result['status'] == 'STOPPED_NO_RETRY' and
        result['completed_stages'] == [] and result['scientific_readback'] is None and
        result['axial_output_pin'] is None, 'prior upstream remains stopped without science')
    roots = (UPSTREAM_CONTROL, UPSTREAM_OUTPUT, UPSTREAM_RUNTIME)
    selected = {pin['path']: pin for pin in pf.full_pins(prior_plan) + pf.full_pins(result)
                if within(Path(pin['path']), roots)}
    selected.update({pp['path']: pp, rp['path']: rp})
    pf.verify_pins(list(selected.values()))
    return pp, rp, {'prior_upstream_' + str(index): selected[path]
                    for index, path in enumerate(sorted(selected))}


def prior_upstream306_pins():
    pp, rp = pf.stable_pin(UPSTREAM306_CONTROL / 'PLAN.json'), pf.stable_pin(UPSTREAM306_OUTPUT / 'RESULT.json')
    pf.need(pp['sha256'] == UPSTREAM306_PLAN_SHA and rp['sha256'] == UPSTREAM306_RESULT_SHA,
            'exact sealed preceding upstream306 plan/result')
    result, prior_plan = pf.read_json(rp), pf.read_json(pp)
    pf.need(pf.same_json(result['plan_pin'], pp) and result['status'] == 'STOPPED_NO_RETRY' and
        result['completed_stages'] == [] and result['scientific_readback'] is None and
        result['axial_output_pin'] is None, 'prior upstream306 remains stopped without science')
    roots = (UPSTREAM306_CONTROL, UPSTREAM306_OUTPUT, UPSTREAM306_RUNTIME)
    selected = {pin['path']: pin for pin in pf.full_pins(prior_plan) + pf.full_pins(result)
                if within(Path(pin['path']), roots)}
    selected.update({pp['path']: pp, rp['path']: rp})
    pf.verify_pins(list(selected.values()))
    return pp, rp, {'prior_upstream306_' + str(index): selected[path]
                    for index, path in enumerate(sorted(selected))}


def prior_upstream303_pins():
    pp, rp = pf.stable_pin(UPSTREAM303_CONTROL / 'PLAN.json'), pf.stable_pin(UPSTREAM303_OUTPUT / 'RESULT.json')
    pf.need(pp['sha256'] == UPSTREAM303_PLAN_SHA and rp['sha256'] == UPSTREAM303_RESULT_SHA,
            'exact sealed preceding upstream303 plan/result')
    result, prior_plan = read_result(rp), pf.read_json(pp)
    pf.need(pf.same_json(result['plan_pin'], pp) and result['status'] == 'STOPPED_NO_RETRY' and
        result['completed_stages'] == [] and result['scientific_readback'] is None and
        result['axial_output_pin'] is None, 'prior upstream303 remains stopped without science')
    roots = (UPSTREAM303_CONTROL, UPSTREAM303_OUTPUT, UPSTREAM303_RUNTIME)
    selected = {pin['path']: pin for pin in pf.full_pins(prior_plan) + pf.full_pins(result)
                if within(Path(pin['path']), roots)}
    selected.update({pp['path']: pp, rp['path']: rp})
    vp = pf.stable_pin(UPSTREAM303_CONTROL / 'VERIFICATION.json')
    tp = pf.stable_pin(UPSTREAM303_CONTROL / 'VERIFY_TOOLS.json')
    pf.need(vp['sha256'] == '8bc15cc3d5867b832988c865de7aa1913c7e5d837709679ad57bb23aa5acf16c' and
        tp['sha256'] == 'f73e8f6e009bf32b28f3603fd0b371b1f0b8891b30cc98f4c7de36e798f2c167', 'exact prior303 saved-only recovery closure')
    verification, tools = pf.read_json(vp), pf.read_json(tp)
    terminal = tools['actual_terminal_return']
    pf.need(verification['status'] == 'PASS_SAVED_UPSTREAM303_EVIDENCE_RECOVERY' and
        verification['execution_status'] == 'STOPPED_NO_RETRY' and verification['native_started'] is False and
        verification['full_saved_verification_performed'] is True and verification['original_host_cli_exit_code'] == 1 and
        pf.same_json(verification['plan_pin'], pp) and pf.same_json(verification['result_pin'], rp) and
        tools['observed_closed'] is True and type(tools['original_integer_exit_code']) is int and
        tools['original_integer_exit_code'] == 0 and type(terminal['exit_code']) is int and terminal['exit_code'] == 0 and
        terminal.get('session_id') is None and pf.same_json(tools['actual_tool_returns'][-1], terminal) and
        pf.same_json(json.loads(terminal['output']), verification), 'honest prior303 recovery verification')
    code = verification['recovery_source_pin']
    pf.need(code['path'] == str(UPSTREAM303_CONTROL / 'VERIFY_SAVED_METADATA_RECOVERY.py') and
        code['sha256'] == '40ecb8a9ded20f6ec59ecb7c7ad0601242555d0bea8e489b5355f52e9cce16a3',
        'retained prior303 recovery implementation')
    selected.update({vp['path']: vp, tp['path']: tp, code['path']: code})
    pf.verify_pins(list(selected.values()))
    return pp, rp, {'prior_upstream303_' + str(index): selected[path]
                    for index, path in enumerate(sorted(selected))}


def prior_upstream300_pins():
    pp, rp = pf.stable_pin(UPSTREAM300_CONTROL / 'PLAN.json'), pf.stable_pin(UPSTREAM300_OUTPUT / 'RESULT.json')
    pf.need(pp['sha256'] == UPSTREAM300_PLAN_SHA and rp['sha256'] == UPSTREAM300_RESULT_SHA,
            'exact sealed preceding upstream300 plan/result')
    result, prior_plan = read_result(rp), pf.read_json(pp)
    pf.need(pf.same_json(result['plan_pin'], pp) and result['status'] == 'STOPPED_NO_RETRY' and
        result['completed_stages'] == [] and result['scientific_readback'] is None and
        result['axial_output_pin'] is None, 'prior upstream300 remains stopped without science')
    roots = (UPSTREAM300_CONTROL, UPSTREAM300_OUTPUT, UPSTREAM300_RUNTIME)
    selected = {pin['path']: pin for pin in pf.full_pins(prior_plan) + pf.full_pins(result)
                if within(Path(pin['path']), roots)}
    selected.update({pp['path']: pp, rp['path']: rp})
    vp = pf.stable_pin(UPSTREAM300_CONTROL / 'VERIFICATION.json')
    tp = pf.stable_pin(UPSTREAM300_CONTROL / 'VERIFY_TOOLS.json')
    pf.need(vp['sha256'] == 'a656d185075410e400e4dc2007567efc8c8f8d79599209ba9ec12d4ef97a5f72' and
        tp['sha256'] == '9ac67ce285b21690900147e591abf026a00d7c29a6be85b9d89798fa0365ce96', 'exact prior300 saved verification closure')
    verification, tools = pf.read_json(vp), pf.read_json(tp)
    terminal = tools['actual_terminal_return']
    pf.need(verification['status'] == 'PASS_SAVED_UPSTREAM300_EVIDENCE' and
        verification['execution_status'] == 'STOPPED_NO_RETRY' and verification['native_started'] is False and
        verification['stdout_mode'] == 'full_readonly_verification_compact_stdout' and
        type(verification['actual_verifier_process']['returncode']) is int and verification['actual_verifier_process']['returncode'] == 0 and
        pf.same_json(verification['plan_pin'], pp) and pf.same_json(verification['result_pin'], rp) and
        tools['observed_closed'] is True and type(tools['original_integer_exit_code']) is int and
        tools['original_integer_exit_code'] == 0 and type(terminal['exit_code']) is int and terminal['exit_code'] == 0 and
        terminal.get('session_id') is None and pf.same_json(tools['actual_tool_returns'][-1], terminal) and
        pf.same_json(json.loads(terminal['output']), verification), 'honest prior300 full saved verification')
    code = verification['verifier_helper_pin']
    pf.need(code['path'] == str(UPSTREAM300_CONTROL / 'VERIFY_SAVED_COMPACT.py') and
        code['sha256'] == '33f94c0a37533e741b9e58230307c43d19d7ff9bc309154e6789973486aa8592',
        'retained prior300 verification presentation helper')
    selected.update({vp['path']: vp, tp['path']: tp, code['path']: code})
    pf.verify_pins(list(selected.values()))
    return pp, rp, {'prior_upstream300_' + str(index): selected[path]
                    for index, path in enumerate(sorted(selected))}


def prior_upstream297_pins():
    pp, rp = pf.stable_pin(UPSTREAM297_CONTROL / 'PLAN.json'), pf.stable_pin(UPSTREAM297_OUTPUT / 'RESULT.json')
    pf.need(pp['sha256'] == UPSTREAM297_PLAN_SHA and rp['sha256'] == UPSTREAM297_RESULT_SHA,
            'exact sealed preceding upstream297 plan/result')
    result, prior_plan = read_result(rp), pf.read_json(pp)
    pf.need(pf.same_json(result['plan_pin'], pp) and result['status'] == 'STOPPED_NO_RETRY' and
        result['completed_stages'] == [] and result['scientific_readback'] is None and
        result['axial_output_pin'] is None, 'prior upstream297 remains stopped without science')
    roots = (UPSTREAM297_CONTROL, UPSTREAM297_OUTPUT, UPSTREAM297_RUNTIME)
    selected = {pin['path']: pin for pin in pf.full_pins(prior_plan) + pf.full_pins(result)
                if within(Path(pin['path']), roots)}
    selected.update({pp['path']: pp, rp['path']: rp})
    vp = pf.stable_pin(UPSTREAM297_CONTROL / 'VERIFICATION.json')
    tp = pf.stable_pin(UPSTREAM297_CONTROL / 'VERIFY_TOOLS.json')
    pf.need(vp['sha256'] == '7677753eff8e041c8dbc76860f855439b0f7a51fc0d879dcc281ab1624caed22' and
        tp['sha256'] == 'a269e40ee2ba686106dad07756f8b8624db941117c0f15f758df748928e9a36b', 'exact prior297 saved verification closure')
    verification, tools = pf.read_json(vp), pf.read_json(tp)
    terminal = tools['actual_terminal_return']
    pf.need(verification['status'] == 'PASS_SAVED_UPSTREAM297_EVIDENCE' and
        verification['execution_status'] == 'STOPPED_NO_RETRY' and verification['native_started'] is False and
        verification['stdout_mode'] == 'full_readonly_verification_compact_stdout' and
        type(verification['actual_verifier_process']['returncode']) is int and verification['actual_verifier_process']['returncode'] == 0 and
        pf.same_json(verification['plan_pin'], pp) and pf.same_json(verification['result_pin'], rp) and
        tools['observed_closed'] is True and type(tools['original_integer_exit_code']) is int and
        tools['original_integer_exit_code'] == 0 and type(terminal['exit_code']) is int and terminal['exit_code'] == 0 and
        terminal.get('session_id') is None and pf.same_json(tools['actual_tool_returns'][-1], terminal) and
        pf.same_json(json.loads(terminal['output']), verification), 'honest prior297 full saved verification')
    code = verification['verifier_helper_pin']
    pf.need(code['path'] == str(UPSTREAM297_CONTROL / 'VERIFY_SAVED_COMPACT.py') and
        code['sha256'] == '3faa875239347fa20692da21730b75c8e19ed26087f07324a5c867e29d53e60e',
        'retained prior297 verification presentation helper')
    selected.update({vp['path']: vp, tp['path']: tp, code['path']: code})
    pf.verify_pins(list(selected.values()))
    return pp, rp, {'prior_upstream297_' + str(index): selected[path]
                    for index, path in enumerate(sorted(selected))}

def predecessor_evidence():
    future_absent()
    plan_pin, result_pin = pf.stable_pin(PREDECESSOR_CONTROL / 'PLAN.json'), pf.stable_pin(PREDECESSOR_OUTPUT / 'RESULT.json')
    pf.need(plan_pin['sha256'] == PREDECESSOR_PLAN_SHA and result_pin['sha256'] == PREDECESSOR_RESULT_SHA,
            'exact completed-five-stage predecessor required')
    old, result = pf.read_json(plan_pin), pf.read_json(result_pin)
    bounded.validate_completed_prefix(result)
    pf.need(result['status'] == 'STOPPED_NO_RETRY' and result['completed_stages'] == bounded.STAGES[:5] and
        result['stopped_stage'] == 'axial' and pf.same_json(result['plan_pin'], plan_pin) and
        len(result['actual_stages']) == 6 and result['actual_stages'][-1]['status'] == 'FAILED',
        'predecessor five successful stages and stopped axial scope')
    entries = inventory(PREDECESSOR_OUTPUT, exclude=(PREDECESSOR_OUTPUT / 'RESULT.json',))
    bounded.validate_outputs(result, entries)
    pf.verify_pins(pf.full_pins(old))
    pf.verify_pins(list(result['output_pins'].values()))
    pf.verify_pins(pf.full_pins(result))
    pf.need(set(result['successful_output_pins']) == set(INPUT_NAMES), 'ten complete reusable predecessor inputs')
    check_pin = pf.stable_pin(VERIFICATION_CONTROL / 'PREDECESSOR_VERIFICATION.json')
    tools_pin = pf.stable_pin(VERIFICATION_CONTROL / 'PREDECESSOR_VERIFICATION_TOOLS.json')
    checked, tools = pf.read_json(check_pin), pf.read_json(tools_pin)
    pf.need(checked['schema'] == 'A1B2A3_BOUNDED_ENGINEERING_VERIFICATION_V1' and
        checked['status'] == 'PASS_SAVED_BOUNDED_EVIDENCE' and checked['execution_status'] == 'STOPPED_NO_RETRY' and
        checked['completed_stages'] == bounded.STAGES[:5] and checked['stopped_stage'] == 'axial' and
        checked['verified_watchdogs'] == bounded.STAGES and checked['new_native_process_started'] is False and
        pf.same_json(checked['plan_pin'], plan_pin) and pf.same_json(checked['result_pin'], result_pin) and
        all(checked[key] is value for key, value in QUALIFICATION.items()), 'independent predecessor verification')
    bindings = pf.read_json(old['binding_manifest_pin'])
    argv = [bindings['environment']['python']['path'], '-B', old['source_pins']['driver']['path'], 'verify',
            '--plan-pin', compact(plan_pin), '--result-pin', compact(result_pin)]
    actual = tools['actual_terminal_return']
    pf.need(tools['schema'] == 'A1B2A3_AXIAL_DONORFLOW_PREDECESSOR_VERIFICATION_TOOLS_V1' and tools['argv'] == argv and
        tools['observed_closed'] is True and type(tools['original_integer_exit_code']) is int and
        tools['original_integer_exit_code'] == 0 and type(actual['exit_code']) is int and actual['exit_code'] == 0 and
        actual.get('session_id') is None and pf.same_json(json.loads(actual['output'].strip().splitlines()[-1]), checked),
        'actual closed independent predecessor verify tool required')
    pf.need(pf.same_json(tools['actual_tool_returns'][-1], actual), 'terminal tool return sequence mismatch')
    return old, result, bindings, plan_pin, result_pin, check_pin, tools_pin


def expected_stage(bindings, deck_pin, runtime_pin):
    return dict(purpose='axial_upstream276_bounded', cwd=str(CONTEXT), deck_pin=deck_pin,
        runtime_pin=runtime_pin,
        readonly_fd_inputs=bindings['inputs']['readonly_fd_inputs'], exact_environment=previous.ENV,
        receipt_path=str(CONTEXT / 'axial.FD_before_exec.json'), cpu_seconds=20)


def validate_policy(plan, bindings):
    upstream276_fd.permission_policy(plan,bindings)
    pf.need(plan['schema'] == SCHEMA and plan['bundle'] == str(BUNDLE) and plan['engineering_output'] == str(OUT),
            'fixed upstream276 profile')
    pf.need(type(plan.get('fresh_budget_bytes')) is int and plan['fresh_budget_bytes'] == FRESH_BUDGET_BYTES,
            'exact explicit upstream276 fresh disk budget')
    pf.need(plan['engineering_stages'] == STAGES and pf.same_json(plan['stage_caps'], STAGE_CAPS) and
        type(plan['whole_seconds']) is int and plan['whole_seconds'] == 300 and
        plan['no_retry'] is True and plan['run_automatically'] is False and type(plan['workload_budget']) is int and
        plan['workload_budget'] == 1, 'one axial twenty-second attempt only')
    pf.need(pf.same_json(plan['caps'], pf.CAPS) and pf.same_json(plan['production_config'], pf.CONFIG) and
        pf.same_json(plan['qualification'], QUALIFICATION) and pf.same_json(plan['resource_policy'], RESOURCE_POLICY),
        'original numerical/resource limits remain unchanged')
    pf.need(set(plan['source_pins']) == set(SOURCE_FILES) and
        all(plan['source_pins'][role]['path'] == str(path) for role, path in SOURCE_FILES.items()), 'exact upstream276 sources')
    pf.need(plan['prior_progress_plan_pin']['path'] == str(PROGRESS_CONTROL / 'PLAN.json') and
        plan['prior_progress_plan_pin']['sha256'] == PROGRESS_PLAN_SHA and
        plan['prior_progress_result_pin']['path'] == str(PROGRESS_OUTPUT / 'RESULT.json') and
        plan['prior_progress_result_pin']['sha256'] == PROGRESS_RESULT_SHA, 'sealed preceding diagnostic identity')
    pf.need(plan['prior_residual_plan_pin']['path'] == str(RESIDUAL_CONTROL / 'PLAN.json') and
        plan['prior_residual_plan_pin']['sha256'] == RESIDUAL_PLAN_SHA and
        plan['prior_residual_result_pin']['path'] == str(RESIDUAL_OUTPUT / 'RESULT.json') and
        plan['prior_residual_result_pin']['sha256'] == RESIDUAL_RESULT_SHA,
        'sealed preceding residual identity')
    pf.need(plan['support_pins']['residual_readback']['path'] == str(RESIDUAL_READBACK) and
        plan['support_pins']['residual_readback']['sha256'] == RESIDUAL_READBACK_SHA,
        'exact unchanged residual parser dependency')
    pf.need(plan['prior_grouped_plan_pin']['path'] == str(GROUPED_CONTROL / 'PLAN.json') and
        plan['prior_grouped_plan_pin']['sha256'] == GROUPED_PLAN_SHA and
        plan['prior_grouped_result_pin']['path'] == str(GROUPED_OUTPUT / 'RESULT.json') and
        plan['prior_grouped_result_pin']['sha256'] == GROUPED_RESULT_SHA,
        'exact prior grouped diagnostic identity')
    pf.need(plan['support_pins']['grouped_readback']['path'] == str(GROUPED_READBACK) and
        plan['support_pins']['grouped_readback']['sha256'] == GROUPED_READBACK_SHA,
        'exact sealed grouped parser dependency')
    pf.need(plan['prior_sourceterm_plan_pin']['path'] == str(SOURCETERM_CONTROL / 'PLAN.json') and
        plan['prior_sourceterm_plan_pin']['sha256'] == SOURCETERM_PLAN_SHA and
        plan['prior_sourceterm_result_pin']['path'] == str(SOURCETERM_OUTPUT / 'RESULT.json') and
        plan['prior_sourceterm_result_pin']['sha256'] == SOURCETERM_RESULT_SHA,
        'exact prior sourceterm diagnostic identity')
    pf.need(plan['support_pins']['sourceterm_readback']['path'] == str(SOURCETERM_READBACK) and
        plan['support_pins']['sourceterm_readback']['sha256'] == SOURCETERM_READBACK_SHA,
        'exact sealed sourceterm parser dependency')
    pf.need(plan['prior_donorflow_plan_pin']['path'] == str(DONORFLOW_CONTROL / 'PLAN.json') and
        plan['prior_donorflow_plan_pin']['sha256'] == DONORFLOW_PLAN_SHA and
        plan['prior_donorflow_result_pin']['path'] == str(DONORFLOW_OUTPUT / 'RESULT.json') and
        plan['prior_donorflow_result_pin']['sha256'] == DONORFLOW_RESULT_SHA,
        'exact prior donorflow diagnostic identity')
    pf.need(plan['support_pins']['donorflow_readback']['path'] == str(DONORFLOW_READBACK) and
        plan['support_pins']['donorflow_readback']['sha256'] == DONORFLOW_READBACK_SHA,
        'exact sealed donorflow parser dependency')
    pf.need(plan['prior_upstream_plan_pin']['path'] == str(UPSTREAM_CONTROL / 'PLAN.json') and
        plan['prior_upstream_plan_pin']['sha256'] == UPSTREAM_PLAN_SHA and
        plan['prior_upstream_result_pin']['path'] == str(UPSTREAM_OUTPUT / 'RESULT.json') and
        plan['prior_upstream_result_pin']['sha256'] == UPSTREAM_RESULT_SHA,
        'exact prior upstream diagnostic identity')
    pf.need(plan['support_pins']['upstream_readback']['path'] == str(UPSTREAM_READBACK) and
        plan['support_pins']['upstream_readback']['sha256'] == UPSTREAM_READBACK_SHA,
        'exact sealed upstream parser dependency')
    pf.need(plan['prior_upstream306_plan_pin']['path'] == str(UPSTREAM306_CONTROL / 'PLAN.json') and
        plan['prior_upstream306_plan_pin']['sha256'] == UPSTREAM306_PLAN_SHA and
        plan['prior_upstream306_result_pin']['path'] == str(UPSTREAM306_OUTPUT / 'RESULT.json') and
        plan['prior_upstream306_result_pin']['sha256'] == UPSTREAM306_RESULT_SHA,
        'exact prior upstream306 diagnostic identity')
    pf.need(plan['support_pins']['upstream306_readback']['path'] == str(UPSTREAM306_READBACK) and
        plan['support_pins']['upstream306_readback']['sha256'] == UPSTREAM306_READBACK_SHA,
        'exact sealed upstream306 parser dependency')
    pf.need(plan['prior_upstream303_plan_pin']['path'] == str(UPSTREAM303_CONTROL / 'PLAN.json') and
        plan['prior_upstream303_plan_pin']['sha256'] == UPSTREAM303_PLAN_SHA and
        plan['prior_upstream303_result_pin']['path'] == str(UPSTREAM303_OUTPUT / 'RESULT.json') and
        plan['prior_upstream303_result_pin']['sha256'] == UPSTREAM303_RESULT_SHA and
        plan['prior_upstream303_result_pin']['size_bytes'] == UPSTREAM303_RESULT_BYTES,
        'exact prior upstream303 diagnostic identity')
    pf.need(plan['support_pins']['upstream303_readback']['path'] == str(UPSTREAM303_READBACK) and
        plan['support_pins']['upstream303_readback']['sha256'] == UPSTREAM303_READBACK_SHA,
        'exact sealed upstream303 parser dependency')
    pf.need(plan['prior_upstream300_plan_pin']['path'] == str(UPSTREAM300_CONTROL / 'PLAN.json') and
        plan['prior_upstream300_plan_pin']['sha256'] == UPSTREAM300_PLAN_SHA and
        plan['prior_upstream300_result_pin']['path'] == str(UPSTREAM300_OUTPUT / 'RESULT.json') and
        plan['prior_upstream300_result_pin']['sha256'] == UPSTREAM300_RESULT_SHA and
        plan['prior_upstream300_result_pin']['size_bytes'] == UPSTREAM300_RESULT_BYTES,
        'exact prior upstream300 diagnostic identity')
    pf.need(plan['support_pins']['upstream300_readback']['path'] == str(UPSTREAM300_READBACK) and
        plan['support_pins']['upstream300_readback']['sha256'] == UPSTREAM300_READBACK_SHA,
        'exact sealed upstream300 parser dependency')
    pf.need(plan['prior_upstream297_plan_pin']['path'] == str(UPSTREAM297_CONTROL / 'PLAN.json') and
        plan['prior_upstream297_plan_pin']['sha256'] == UPSTREAM297_PLAN_SHA and
        plan['prior_upstream297_result_pin']['path'] == str(UPSTREAM297_OUTPUT / 'RESULT.json') and
        plan['prior_upstream297_result_pin']['sha256'] == UPSTREAM297_RESULT_SHA and
        plan['prior_upstream297_result_pin']['size_bytes'] == UPSTREAM297_RESULT_BYTES,
        'exact prior upstream297 diagnostic identity')
    pf.need(plan['support_pins']['upstream297_readback']['path'] == str(UPSTREAM297_READBACK) and
        plan['support_pins']['upstream297_readback']['sha256'] == UPSTREAM297_READBACK_SHA,
        'exact sealed upstream297 parser dependency')
    pf.need(type(plan.get('result_metadata_bound_bytes')) is int and
        plan['result_metadata_bound_bytes'] == RESULT_METADATA_BOUND, 'bounded result-only metadata policy')
    pf.need(set(plan['input_pins']) == set(INPUT_NAMES) and all(
        pin['path'] == str(PREDECESSOR_OUTPUT / 'context' / name) for name, pin in plan['input_pins'].items()),
        'only the ten saved predecessor inputs')
    pf.need(plan['corrected_deck_pin']['path'] == str(BUNDLE / 'decks/axial.x2m') and
        pf.same_json(plan['original_deck_pin'], bindings['prepared_inputs']['axial.x2m']['prepared']) and
        pf.same_json(plan['fd_stages'], {'axial': expected_stage(bindings, plan['corrected_deck_pin'], plan['diagnostic_runtime_pins']['Dragon'])}),
        'exact corrected axial FD stage')


def write_plan_compact(plan):
    """Persist every PLAN field at one fixed path under the existing C cap."""
    pf.need(pf.same_json(plan.get('plan_persistence_policy'),PLAN_PERSISTENCE_POLICY),
            'explicit compact PLAN persistence policy')
    pf.no_symlinks(PLAN_PATH)
    pf.need(not os.path.lexists(PLAN_PATH),'exclusive new PLAN')
    raw=(json.dumps(plan,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    upstream276_fd.control_bytes(len(raw))
    owned=None
    try:
        descriptor=os.open(PLAN_PATH,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o644)
        with os.fdopen(descriptor,'wb') as stream:
            owned=os.fstat(stream.fileno())
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        q=pf.stable_pin(PLAN_PATH)
        pf.need(q['identity'][:2]==[owned.st_dev,owned.st_ino] and
                q['size_bytes']==len(raw) and q['sha256']==hashlib.sha256(raw).hexdigest(),
                'complete owned compact PLAN bytes')
        upstream276_fd.control_bytes()
        return q
    except BaseException:
        if owned is not None and os.path.lexists(PLAN_PATH):
            current=PLAN_PATH.lstat()
            if (current.st_dev,current.st_ino)==(owned.st_dev,owned.st_ino):
                PLAN_PATH.unlink()
        raise


def canonical_helper_pins():
    """Declare immutable C entry points before PLAN exists; identities are CLI inputs."""
    return {role: pf.stable_pin(BUNDLE/name) for role,name in (
        ('canonical_plan_preflight','VALIDATE_PLAN_ONLY.py'),
        ('canonical_saved_verifier','VERIFY_SAVED_COMPACT.py'))}


def validate_canonical_helpers(plan):
    for role,expected in canonical_helper_pins().items():
        pf.need(pf.same_json(plan['support_pins'].get(role),expected),
                'fixed canonical helper identity changed: '+role)


def prepare():
    started = time.monotonic()
    pf.need(not os.path.lexists(PLAN_PATH) and not os.path.lexists(OUT), 'fresh upstream276 plan/output required')
    old, result, bindings, pp, rp, vp, tp = predecessor_evidence()
    progress_plan, progress_result, progress_pins = prior_progress_pins()
    residual_plan, residual_result, residual_pins = prior_residual_pins()
    grouped_plan, grouped_result, grouped_pins = prior_grouped_pins()
    sourceterm_plan, sourceterm_result, sourceterm_pins = prior_sourceterm_pins()
    donorflow_plan, donorflow_result, donorflow_pins = prior_donorflow_pins()
    upstream_plan, upstream_result, upstream_pins = prior_upstream_pins()
    upstream306_plan, upstream306_result, upstream306_pins = prior_upstream306_pins()
    upstream303_plan, upstream303_result, upstream303_pins = prior_upstream303_pins()
    upstream300_plan, upstream300_result, upstream300_pins = prior_upstream300_pins()
    upstream297_plan, upstream297_result, upstream297_pins = prior_upstream297_pins()
    failed_plan,failed_result,failed_claim,failed_pins=upstream276_fd.failed294_evidence()
    permission_plan,permission_result,permission_claim,permission_pins=upstream276_fd.failed_permission_evidence()
    systemps_plan,systemps_result,systemps_claim,systemps_pins=upstream276_fd.prior_systemps_evidence()
    upstream291_plan,upstream291_result,upstream291_claim,upstream291_pins=upstream276_fd.prior_upstream291_evidence()
    upstream288_plan,upstream288_result,upstream288_claim,upstream288_pins=upstream276_fd.prior_upstream288_evidence()
    upstream285_plan,upstream285_result,upstream285_claim,upstream285_pins=upstream276_fd.prior_upstream285_evidence()
    upstream282_plan,upstream282_result,upstream282_claim,upstream282_pins=upstream276_fd.prior_upstream282_evidence()
    upstream279_plan,upstream279_result,upstream279_claim,upstream279_pins=upstream276_fd.prior_upstream279_evidence()
    authorization=upstream276_fd.permission_authorization()
    runtime_pins = upstream276_fd.runtime_evidence()
    checked = pf.check_manifest(pf.BUNDLE / 'local_bindings.json', previous.BINDING_PIN_SHA)
    original = bindings['prepared_inputs']['axial.x2m']['prepared']
    deck = contract.derive_deck(original)
    directory = BUNDLE / 'decks'
    directory.mkdir()
    with (directory / 'axial.x2m').open('xb') as stream:
        stream.write(deck)
    corrected = pf.stable_pin(directory / 'axial.x2m')
    facts = contract.validate(original, corrected, result['successful_output_pins']['initial_system.xsm'],
                              checkpoint=lambda: owner_budget(started), bindings=bindings)
    support = dict(old['support_pins'])
    support.update(canonical_helper_pins())
    support.update(failed_pins)
    support.update(permission_pins)
    support.update(systemps_pins)
    support.update(upstream291_pins)
    support.update(upstream288_pins)
    support.update(upstream285_pins)
    support.update(upstream282_pins)
    support.update(upstream279_pins)
    support['diagnostic_liveness_factory']=pf.stable_pin(LIVENESS_FACTORY)
    support['rss_ps']=pf.stable_pin(PS_PATH)
    upstream276_fd.verify_support('rss_ps', support['rss_ps'])
    support.update({'bounded_' + role: pin for role, pin in old['source_pins'].items()})
    support.update(predecessor_plan=pp, predecessor_result=rp, predecessor_verification=vp,
                   predecessor_verification_tools=tp)
    support.update({'predecessor_output_' + str(i): pin for i, pin in enumerate(result['output_pins'].values())})
    support['bounded_readback'] = pf.stable_pin(Path(readback.__file__).resolve())
    support.update({'diagnostic_runtime_' + name: pin for name, pin in runtime_pins.items()})
    support.update(progress_pins)
    support.update(residual_pins)
    support.update(grouped_pins)
    support.update(sourceterm_pins)
    support.update(donorflow_pins)
    support.update(upstream_pins)
    support.update(upstream306_pins)
    support.update(upstream303_pins)
    support['upstream303_readback'] = pf.stable_pin(UPSTREAM303_READBACK)
    support.update(upstream300_pins)
    support['upstream300_readback'] = pf.stable_pin(UPSTREAM300_READBACK)
    support.update(upstream297_pins)
    support['upstream297_readback'] = pf.stable_pin(UPSTREAM297_READBACK)
    support['upstream306_readback'] = pf.stable_pin(UPSTREAM306_READBACK)
    support['upstream_readback'] = pf.stable_pin(UPSTREAM_READBACK)
    support['donorflow_readback'] = pf.stable_pin(DONORFLOW_READBACK)
    support['residual_readback'] = pf.stable_pin(RESIDUAL_READBACK)
    support['grouped_readback'] = pf.stable_pin(GROUPED_READBACK)
    support['sourceterm_readback'] = pf.stable_pin(SOURCETERM_READBACK)
    support['runtime_base_builder'] = pf.stable_pin(ROOT / 'runtime/a1b2a3/build.py')
    support['runtime_base_manifest'] = pf.stable_pin(ROOT / 'runtime/a1b2a3/source_manifest.json')
    support['alias_plan'] = pf.stable_pin(ALIAS_CONTROL / 'PLAN.json')
    support['alias_result'] = pf.stable_pin(ALIAS_OUTPUT / 'RESULT.json')
    pf.need(support['alias_plan']['sha256'] == '005c4572af38d8e67f1bf3ed7d77fb9eeadefb564d2fef676ee68afeeaeee84b' and
        support['alias_result']['sha256'] == 'abe6e78586be21259c262aeca5d52edf100cc304707479405ceedc4f76660d01', 'sealed preceding timeout')
    previous.source_module(support['parser'], 'snapshot_control_preflight')
    readback.module(bindings, readback.READBACK)
    readback.module(bindings, readback.DECKS)
    _, _, proof = guard.load_guards()
    plan = dict(diagnostic_memory_policy=DIAGNOSTIC_MEMORY_POLICY,prior_upstream279_plan_pin=upstream279_plan,prior_upstream279_result_pin=upstream279_result,prior_upstream279_claim_pin=upstream279_claim,
        prior_upstream282_plan_pin=upstream282_plan,prior_upstream282_result_pin=upstream282_result,prior_upstream282_claim_pin=upstream282_claim,
        prior_upstream285_plan_pin=upstream285_plan,prior_upstream285_result_pin=upstream285_result,prior_upstream285_claim_pin=upstream285_claim,
        prior_upstream288_plan_pin=upstream288_plan,prior_upstream288_result_pin=upstream288_result,prior_upstream288_claim_pin=upstream288_claim,
            prior_upstream291_plan_pin=upstream291_plan,prior_upstream291_result_pin=upstream291_result,prior_upstream291_claim_pin=upstream291_claim,
            prior_systemps_plan_pin=systemps_plan,prior_systemps_result_pin=systemps_result,prior_systemps_claim_pin=systemps_claim,
        plan_persistence_policy=PLAN_PERSISTENCE_POLICY,result_persistence_policy=RESULT_PERSISTENCE_POLICY,prior_permission_plan_pin=permission_plan,prior_permission_result_pin=permission_result,prior_permission_claim_pin=permission_claim,
        control_bound_bytes=CONTROL_BOUND,prior_failed294_plan_pin=failed_plan,prior_failed294_result_pin=failed_result,prior_failed294_claim_pin=failed_claim,
        additional_attempt_authorization_pin=authorization,rss_preflight_policy=PROBE_POLICY,
        rss_preflight_python_pin=bindings['environment']['python'],schema=SCHEMA, bundle=str(BUNDLE), engineering_output=str(OUT),
        predecessor_plan_pin=pp, predecessor_result_pin=rp,
        predecessor_verification_pin=vp, predecessor_verification_tools_pin=tp,
        prior_progress_plan_pin=progress_plan, prior_progress_result_pin=progress_result,
        prior_residual_plan_pin=residual_plan, prior_residual_result_pin=residual_result,
        prior_grouped_plan_pin=grouped_plan, prior_grouped_result_pin=grouped_result,
        prior_sourceterm_plan_pin=sourceterm_plan, prior_sourceterm_result_pin=sourceterm_result,
        prior_donorflow_plan_pin=donorflow_plan, prior_donorflow_result_pin=donorflow_result,
        prior_upstream_plan_pin=upstream_plan, prior_upstream_result_pin=upstream_result,
        prior_upstream306_plan_pin=upstream306_plan, prior_upstream306_result_pin=upstream306_result,
        prior_upstream303_plan_pin=upstream303_plan, prior_upstream303_result_pin=upstream303_result,
        prior_upstream300_plan_pin=upstream300_plan, prior_upstream300_result_pin=upstream300_result,
        prior_upstream297_plan_pin=upstream297_plan, prior_upstream297_result_pin=upstream297_result,
        binding_manifest_pin=checked['manifest_pin'], input_pins=result['successful_output_pins'],
        original_deck_pin=original, corrected_deck_pin=corrected, alias_contract=facts,
        diagnostic_runtime_pins=runtime_pins,
        source_pins={role: pf.stable_pin(path) for role, path in SOURCE_FILES.items()}, support_pins=support,
        guard_dependency_pins=proof['local_import_dependencies'], guard_evidence_pins=proof['historical_live_guard_evidence'],
        guard_controls_pin=old['guard_controls_pin'], white_fixture_pin=old['white_fixture_pin'],
        caps=pf.CAPS, production_config=pf.CONFIG, engineering_stages=STAGES, stage_caps=STAGE_CAPS,
        whole_seconds=300, result_metadata_bound_bytes=RESULT_METADATA_BOUND, fresh_budget_bytes=FRESH_BUDGET_BYTES, fd_stages={'axial': expected_stage(bindings, corrected, runtime_pins['Dragon'])},
        qualification=QUALIFICATION, resource_policy=RESOURCE_POLICY, no_retry=True,
        run_automatically=False, workload_budget=1)
    validate_policy(plan, bindings)
    pf.need(pf.same_json(upstream276_fd.runtime_evidence(), plan['diagnostic_runtime_pins']), 'diagnostic runtime binding changed')
    resources = make_resources(plan, bindings, started)
    resources.full('prepare')
    return write_plan_compact(plan)


def validate_plan(plan_pin, *, fresh=False, started=None):
    started = time.monotonic() if started is None else started
    pf.need(plan_pin['path'] == str(PLAN_PATH), 'fixed upstream276 plan required')
    upstream276_fd.control_bytes()
    plan = pf.read_json(plan_pin)
    validate_canonical_helpers(plan)
    old, result, bindings, pp, rp, vp, tp = predecessor_evidence()
    progress_plan, progress_result, progress_pins = prior_progress_pins()
    residual_plan, residual_result, residual_pins = prior_residual_pins()
    grouped_plan, grouped_result, grouped_pins = prior_grouped_pins()
    sourceterm_plan, sourceterm_result, sourceterm_pins = prior_sourceterm_pins()
    donorflow_plan, donorflow_result, donorflow_pins = prior_donorflow_pins()
    upstream_plan, upstream_result, upstream_pins = prior_upstream_pins()
    upstream306_plan, upstream306_result, upstream306_pins = prior_upstream306_pins()
    upstream303_plan, upstream303_result, upstream303_pins = prior_upstream303_pins()
    upstream300_plan, upstream300_result, upstream300_pins = prior_upstream300_pins()
    upstream297_plan, upstream297_result, upstream297_pins = prior_upstream297_pins()
    failed_plan,failed_result,failed_claim,failed_pins=upstream276_fd.failed294_evidence()
    permission_plan,permission_result,permission_claim,permission_pins=upstream276_fd.failed_permission_evidence()
    systemps_plan,systemps_result,systemps_claim,systemps_pins=upstream276_fd.prior_systemps_evidence()
    upstream291_plan,upstream291_result,upstream291_claim,upstream291_pins=upstream276_fd.prior_upstream291_evidence()
    upstream288_plan,upstream288_result,upstream288_claim,upstream288_pins=upstream276_fd.prior_upstream288_evidence()
    upstream285_plan,upstream285_result,upstream285_claim,upstream285_pins=upstream276_fd.prior_upstream285_evidence()
    upstream282_plan,upstream282_result,upstream282_claim,upstream282_pins=upstream276_fd.prior_upstream282_evidence()
    upstream279_plan,upstream279_result,upstream279_claim,upstream279_pins=upstream276_fd.prior_upstream279_evidence()
    authorization=upstream276_fd.permission_authorization()
    for key, expected in dict(predecessor_plan_pin=pp, predecessor_result_pin=rp,
        predecessor_verification_pin=vp, predecessor_verification_tools_pin=tp,
        binding_manifest_pin=old['binding_manifest_pin'], input_pins=result['successful_output_pins'],
        guard_controls_pin=old['guard_controls_pin'], white_fixture_pin=old['white_fixture_pin']).items():
        pf.need(pf.same_json(plan[key], expected), 'predecessor role changed: ' + key)
    pf.need(pf.same_json(plan['prior_progress_plan_pin'], progress_plan) and
        pf.same_json(plan['prior_progress_result_pin'], progress_result) and
        all(pf.same_json(plan['support_pins'].get(key), pin) for key, pin in progress_pins.items()),
        'prior progress support identities changed')
    pf.need(pf.same_json(plan['prior_residual_plan_pin'], residual_plan) and
        pf.same_json(plan['prior_residual_result_pin'], residual_result) and
        all(pf.same_json(plan['support_pins'].get(key), pin) for key, pin in residual_pins.items()),
        'prior residual support identities changed')
    pf.need(pf.same_json(grouped_plan, plan['prior_grouped_plan_pin']) and
        pf.same_json(grouped_result, plan['prior_grouped_result_pin']) and
        all(pf.same_json(plan['support_pins'].get(key), pin) for key, pin in grouped_pins.items()),
        'prior grouped support identities changed')
    pf.need(pf.same_json(sourceterm_plan, plan['prior_sourceterm_plan_pin']) and
        pf.same_json(sourceterm_result, plan['prior_sourceterm_result_pin']) and
        all(pf.same_json(plan['support_pins'].get(key), pin) for key, pin in sourceterm_pins.items()),
        'prior sourceterm support identities changed')
    pf.need(pf.same_json(donorflow_plan, plan['prior_donorflow_plan_pin']) and
        pf.same_json(donorflow_result, plan['prior_donorflow_result_pin']) and
        all(pf.same_json(plan['support_pins'].get(key), pin) for key, pin in donorflow_pins.items()),
        'prior donorflow support identities changed')
    pf.need(pf.same_json(upstream_plan, plan['prior_upstream_plan_pin']) and
        pf.same_json(upstream_result, plan['prior_upstream_result_pin']) and
        all(pf.same_json(plan['support_pins'].get(key), pin) for key, pin in upstream_pins.items()),
        'prior upstream support identities changed')
    pf.need(pf.same_json(upstream306_plan, plan['prior_upstream306_plan_pin']) and
        pf.same_json(upstream306_result, plan['prior_upstream306_result_pin']) and
        all(pf.same_json(plan['support_pins'].get(key), pin) for key, pin in upstream306_pins.items()),
        'prior upstream306 support identities changed')
    pf.need(pf.same_json(upstream303_plan, plan['prior_upstream303_plan_pin']) and
        pf.same_json(upstream303_result, plan['prior_upstream303_result_pin']) and
        all(pf.same_json(plan['support_pins'].get(key), pin) for key, pin in upstream303_pins.items()),
        'prior upstream303 support identities changed')
    pf.need(pf.same_json(upstream300_plan, plan['prior_upstream300_plan_pin']) and
        pf.same_json(upstream300_result, plan['prior_upstream300_result_pin']) and
        all(pf.same_json(plan['support_pins'].get(key), pin) for key, pin in upstream300_pins.items()),
        'prior upstream300 support identities changed')
    pf.need(pf.same_json(upstream297_plan, plan['prior_upstream297_plan_pin']) and
        pf.same_json(upstream297_result, plan['prior_upstream297_result_pin']) and
        all(pf.same_json(plan['support_pins'].get(key), pin) for key, pin in upstream297_pins.items()),
        'prior upstream297 support identities changed')
    for key,value in dict(prior_upstream279_plan_pin=upstream279_plan,prior_upstream279_result_pin=upstream279_result,prior_upstream279_claim_pin=upstream279_claim,
        prior_upstream282_plan_pin=upstream282_plan,prior_upstream282_result_pin=upstream282_result,prior_upstream282_claim_pin=upstream282_claim,
        prior_upstream285_plan_pin=upstream285_plan,prior_upstream285_result_pin=upstream285_result,prior_upstream285_claim_pin=upstream285_claim,
        prior_upstream288_plan_pin=upstream288_plan,prior_upstream288_result_pin=upstream288_result,prior_upstream288_claim_pin=upstream288_claim,
            prior_upstream291_plan_pin=upstream291_plan,prior_upstream291_result_pin=upstream291_result,prior_upstream291_claim_pin=upstream291_claim,
            prior_systemps_plan_pin=systemps_plan,prior_systemps_result_pin=systemps_result,prior_systemps_claim_pin=systemps_claim,
            prior_permission_plan_pin=permission_plan,prior_permission_result_pin=permission_result,prior_permission_claim_pin=permission_claim,
            prior_failed294_plan_pin=failed_plan,prior_failed294_result_pin=failed_result,
            prior_failed294_claim_pin=failed_claim,additional_attempt_authorization_pin=authorization).items():
        pf.need(pf.same_json(plan[key],value),'permission lineage changed')
    pf.need(all(pf.same_json(plan['support_pins'].get(k),v) for k,v in failed_pins.items()),'failed294 support changed')
    pf.need(all(pf.same_json(plan['support_pins'].get(k),v) for k,v in permission_pins.items()),'failed permission support changed')
    pf.need(all(pf.same_json(plan['support_pins'].get(k),v) for k,v in systemps_pins.items()),'prior systemps support changed')
    pf.need(all(pf.same_json(plan['support_pins'].get(k),v) for k,v in upstream288_pins.items()),'prior upstream288 support changed')
    pf.need(all(pf.same_json(plan['support_pins'].get(k),v) for k,v in upstream285_pins.items()),'prior upstream285 support changed')
    pf.need(all(pf.same_json(plan['support_pins'].get(k),v) for k,v in upstream279_pins.items()),'prior upstream279 support changed')
    pf.need(all(pf.same_json(plan['support_pins'].get(k),v) for k,v in upstream282_pins.items()),'prior upstream282 support changed')
    pf.need(all(pf.same_json(plan['support_pins'].get(k),v) for k,v in upstream291_pins.items()),'prior upstream291 support changed')
    validate_policy(plan, bindings)
    pf.verify_pins(pf.full_pins(plan))
    pf.need(pf.same_json(upstream276_fd.runtime_evidence(), plan['diagnostic_runtime_pins']), 'diagnostic runtime binding changed')
    checked = pf.check_manifest(pf.BUNDLE / 'local_bindings.json', previous.BINDING_PIN_SHA)
    pf.need(pf.same_json(checked['manifest_pin'], plan['binding_manifest_pin']), 'sealed binding changed')
    facts = contract.validate(plan['original_deck_pin'], plan['corrected_deck_pin'],
                              plan['input_pins']['initial_system.xsm'], checkpoint=lambda: owner_budget(started), bindings=bindings)
    pf.need(pf.same_json(facts, plan['alias_contract']), 'exact cross-stage alias contract')
    previous.source_module(plan['support_pins']['parser'], 'snapshot_control_preflight')
    readback.module(bindings, readback.READBACK)
    readback.module(bindings, readback.DECKS)
    _, _, proof = guard.load_guards()
    declared = {pin['path']: pin for pin in pf.full_pins(plan)}
    for pin in proof['local_import_dependencies']:
        pf.need(pin['path'] in declared and pf.same_json(pin, declared[pin['path']]), 'undeclared local import')
    pf.need(pf.same_json(proof['historical_live_guard_evidence'], plan['guard_evidence_pins']), 'guard evidence changed')
    if fresh:
        pf.need(not os.path.lexists(OUT), 'one fresh trial, no retry or resume')
    return plan, bindings


def make_resources(plan, bindings, started):
    base = previous.resource_contract(plan, bindings, pf.read_json(bindings['historical_plan']),
                                     work=OUT, started=started, whole_seconds=300)
    base.extra_roots.extend([previous.BUNDLE, PREDECESSOR_CONTROL, PREDECESSOR_OUTPUT,
                             ALIAS_CONTROL, ALIAS_OUTPUT, PROGRESS_CONTROL, PROGRESS_OUTPUT,
                             PROGRESS_RUNTIME, RESIDUAL_CONTROL, RESIDUAL_OUTPUT, RESIDUAL_RUNTIME, GROUPED_CONTROL, GROUPED_OUTPUT, GROUPED_RUNTIME,
                             SOURCETERM_CONTROL, SOURCETERM_OUTPUT, SOURCETERM_RUNTIME,
                             DONORFLOW_CONTROL, DONORFLOW_OUTPUT, DONORFLOW_RUNTIME,
                             UPSTREAM_CONTROL, UPSTREAM_OUTPUT, UPSTREAM_RUNTIME,
                             UPSTREAM306_CONTROL, UPSTREAM306_OUTPUT, UPSTREAM306_RUNTIME,
                             UPSTREAM303_CONTROL, UPSTREAM303_OUTPUT, UPSTREAM303_RUNTIME,
                             UPSTREAM300_CONTROL, UPSTREAM300_OUTPUT, UPSTREAM300_RUNTIME,
                             UPSTREAM297_CONTROL, UPSTREAM297_OUTPUT, UPSTREAM297_RUNTIME, FAILED_CONTROL, FAILED_OUTPUT, PERMISSION_CONTROL, PERMISSION_OUTPUT, SYSTEMPS_CONTROL, SYSTEMPS_OUTPUT, SYSTEMPS_RUNTIME, UPSTREAM291_CONTROL, UPSTREAM291_OUTPUT, UPSTREAM291_RUNTIME, UPSTREAM288_CONTROL, UPSTREAM288_OUTPUT, UPSTREAM288_RUNTIME, UPSTREAM285_CONTROL, UPSTREAM285_OUTPUT, UPSTREAM285_RUNTIME, UPSTREAM282_CONTROL, UPSTREAM282_OUTPUT, UPSTREAM282_RUNTIME, UPSTREAM279_CONTROL, UPSTREAM279_OUTPUT, UPSTREAM279_RUNTIME, SAVED279_CONTROL, SYNTHETIC279_CONTROL, DIAGNOSTIC_RUNTIME, EVIDENCE_ROOT])
    base.all_roots = base.roots + base.extra_roots
    pf.need(len(base.roots) == 87 and len(base.all_roots) == len(set(base.all_roots)) and
        not any(a != b and a in b.parents for a in base.all_roots for b in base.all_roots), 'nonoverlapping charged roots')
    base.external = {path for path in base.external if not within(path, base.all_roots)}
    return LiveResources(base)


def source_review(plan_pin, plan):
    rp, tp = pf.stable_pin(BUNDLE / 'SOURCE_REVIEW.json'), pf.stable_pin(BUNDLE / 'SOURCE_REVIEW_TOOLS.json')
    review, tools = pf.read_json(rp), pf.read_json(tp)
    pf.need(review['schema'] == 'A1B2A3_AXIAL_UPSTREAM276_SOURCE_REVIEW_V1' and review['status'] == 'PASS_SOURCE_ONLY' and
        review['source_only'] is True and review['native_started'] is False and review['failure'] is None and
        pf.same_json(review['plan_pin'], plan_pin), 'independent alias source-only review')
    for key in ('diagnostic_memory_policy','prior_upstream279_plan_pin','prior_upstream279_result_pin','prior_upstream279_claim_pin','plan_persistence_policy','prior_upstream282_plan_pin','prior_upstream282_result_pin','prior_upstream282_claim_pin','prior_upstream285_plan_pin','prior_upstream285_result_pin','prior_upstream285_claim_pin','prior_upstream288_plan_pin','prior_upstream288_result_pin','prior_upstream288_claim_pin','prior_upstream291_plan_pin','prior_upstream291_result_pin','prior_upstream291_claim_pin','prior_systemps_plan_pin','prior_systemps_result_pin','prior_systemps_claim_pin','result_persistence_policy','prior_permission_plan_pin','prior_permission_result_pin','prior_permission_claim_pin','control_bound_bytes','source_pins', 'caps', 'resource_policy', 'qualification', 'fresh_budget_bytes', 'result_metadata_bound_bytes', 'additional_attempt_authorization_pin', 'prior_failed294_plan_pin', 'prior_failed294_result_pin', 'prior_failed294_claim_pin', 'rss_preflight_policy', 'rss_preflight_python_pin'):
        pf.need(key in review and key in plan and pf.same_json(review[key], plan[key]), 'review scope changed')
    actual = tools['actual_terminal_return']
    pf.need(tools['schema'] == 'A1B2A3_AXIAL_UPSTREAM276_SOURCE_REVIEW_TOOLS_V1' and tools['observed_closed'] is True and
        type(tools['original_integer_exit_code']) is int and tools['original_integer_exit_code'] == 0 and
        type(actual['exit_code']) is int and actual['exit_code'] == 0 and actual.get('session_id') is None and
        pf.same_json(json.loads(actual['output'].strip().splitlines()[-1])['review_pin'], rp), 'closed source review tools')
    pf.need(pf.same_json(tools['actual_tool_returns'][-1], actual), 'source review terminal tool sequence')
    return rp, tp


def copy_verified(pin, destination, checkpoint):
    """Copy only a planned saved input, hashing the same open FD through EOF."""
    pf.stable_pin(pin['path'], expected=pin)
    pf.need(pin['size_bytes'] < OUTPUT_BOUND and destination.parent == CONTEXT, 'bounded planned copy')
    pf.no_symlinks(destination)
    digest, count = hashlib.sha256(), 0
    with os.fdopen(os.open(pin['path'], os.O_RDONLY | os.O_NOFOLLOW), 'rb') as src:
        pf.need(pf.identity(os.fstat(src.fileno())) == pin['identity'], 'copy open current7')
        with destination.open('xb') as dst:
            while block := src.read(2**20):
                checkpoint()
                dst.write(block)
                digest.update(block)
                count += len(block)
            dst.flush()
            os.fsync(dst.fileno())
        pf.need(pf.identity(os.fstat(src.fileno())) == pin['identity'], 'copy EOF current7')
    current(pin)
    pf.need(count == pin['size_bytes'] and digest.hexdigest() == pin['sha256'], 'copy full SHA mismatch')
    copied = pf.stable_pin(destination)
    pf.need(copied['size_bytes'] == count and copied['sha256'] == pin['sha256'], 'destination exact copy')
    return copied


def stage_command(plan, bindings, plan_pin, *, create=False):
    copied = {name: pf.stable_pin(CONTEXT / name) for name in INPUT_NAMES}
    for name, pin in copied.items():
        original = plan['input_pins'][name]
        pf.need(pin['size_bytes'] == original['size_bytes'] and pin['sha256'] == original['sha256'], 'manifest input exact copy')
    manifest = dict(schema='A1B2A3_AXIAL_UPSTREAM276_FD_STAGE_V1', stage_label='axial', upstream276_plan_pin=plan_pin,
        predecessor_result_pin=plan['predecessor_result_pin'], stage=plan['fd_stages']['axial'],
        copied_input_pins=copied,execution_claim_pin=pf.stable_pin(OUT/'EXECUTION_CLAIM.json'))
    destination = CONTEXT / 'axial.FD_manifest.json'
    if create:
        previous.copy_small(plan['corrected_deck_pin'], CONTEXT / 'axial.x2m')
        pf.write_new_json(destination, manifest)
    pin = pf.stable_pin(destination)
    pf.need(pf.same_json(pf.read_json(pin), manifest), 'fixed alias FD manifest')
    return [bindings['environment']['python']['path'], '-B', plan['source_pins']['fd']['path'], '--manifest-pin', compact(pin)]


def stage_evidence(plan, bindings, plan_pin, record, *, success):
    command = stage_command(plan, bindings, plan_pin)
    wp = pf.stable_pin(CONTEXT / 'axial.watchdog.json')
    watch = pf.read_json(wp)
    pf.need(all(number(watch[key], positive=key != 'sampled_peak_rss_mib')
        for key in ('wall_cap_seconds', 'elapsed_seconds', 'sampled_peak_rss_mib')) and
        number(record['wall_cap_seconds'], positive=True), 'finite watchdog values')
    pf.need(record['label'] == 'context/axial' and record['command'] == watch['command'] == command and
        type(watch['returncode']) is int and watch['rss_cap_mib'] == 512 and watch['own_child_only'] is True and
        watch['liveness_group_cleanup'] is True and 0 < watch['wall_cap_seconds'] <= record['wall_cap_seconds'] <= 20 and
        group_absent(watch['pid']), 'original guard / owned group proof')
    text = upstream276.read_log(CONTEXT / 'axial.log')
    if success:
        pf.need(record['status'] == 'PASS' and watch['returncode'] == 0 and watch['limit_failure'] is None and
            watch['sampled_peak_rss_mib'] < 512 and watch['elapsed_seconds'] < watch['wall_cap_seconds'], 'completed short axial')
        _, production, _ = guard.load_guards()
        production.check_dragon_log(text, previous.MARKERS['axial'])
    proof = dict(watch_pin=wp, watch=watch, own_process_group_absent=True,
        sampling_observed=watch['sampled_peak_rss_mib'] > 0, hard_memory_ceiling_proven=False)
    path = CONTEXT / 'axial.FD_before_exec.json'
    if success or path.exists():
        rp = pf.stable_pin(path)
        r, stage = pf.read_json(rp), plan['fd_stages']['axial']
        manifest = pf.read_json(pf.stable_pin(CONTEXT / 'axial.FD_manifest.json'))
        env = dict(previous.ENV, PATH='/usr/bin:/bin', HOME=pwd.getpwuid(os.getuid()).pw_dir, LANG='C', LC_ALL='C')
        pf.need(r['schema'] == 'A1B2A3_AXIAL_UPSTREAM276_FD_BEFORE_EXEC_V1' and r['stage_label'] == 'axial' and
            all(type(r[key]) is int for key in ('PID', 'process_group', 'stdin_readonly_fd')) and
            r['PID'] == r['process_group'] == watch['pid'] and r['new_child_spawned'] is False and
            pf.same_json(r['upstream276_plan_pin'], plan_pin) and pf.same_json(r['predecessor_result_pin'], plan['predecessor_result_pin']) and
            pf.same_json(r['execution_claim_pin'],pf.stable_pin(OUT/'EXECUTION_CLAIM.json')) and
            pf.same_json(r['manifest_pin'], pf.stable_pin(CONTEXT / 'axial.FD_manifest.json')) and
            pf.same_json(r['copied_input_pins'], manifest['copied_input_pins']) and
            pf.same_json(r['alias_contract'], plan['alias_contract']) and
            pf.same_json(r['runtime_pin'], stage['runtime_pin']) and pf.same_json(r['stdin_deck_pin'], stage['deck_pin']) and
            r['stdin_readonly_fd'] == 0 and pf.same_json(r['stdin_observed_identity'], stage['deck_pin']['identity']) and
            pf.same_json(r['cpu_soft_hard_seconds'], [20, 20]) and r['cwd'] == str(CONTEXT) and
            r['exact_native_exec_argv'] == [stage['runtime_pin']['path']] and pf.same_json(r['native_environment'], env), 'same PID full-FD proof')
        pf.need([(x['fd'], x['role'], x['pin']) for x in r['fixed_fd_proofs']] ==
            [(x['fd'], x['role'], x['pin']) for x in stage['readonly_fd_inputs']] and
            all(type(x['fd']) is int and x['readonly'] is True and x['complete_SHA_verified'] is True and
                x['inheritable'] is True and pf.same_json(x['observed_identity'], x['pin']['identity']) for x in r['fixed_fd_proofs']),
            'three exact read-only descriptors')
        proof['fd_receipt_pin'] = rp
    return proof, text



class PermissionPreflightRefusal(RuntimeError):
    def __init__(self, report):
        self.report=report
        super().__init__('same-scope RSS preflight failed before execution claim: '+str(report['failure']))


def rss_permission_preflight(plan, bindings):
    upstream276_fd.permission_policy(plan,bindings)
    python=plan['rss_preflight_python_pin'];ps=plan['support_pins']['rss_ps']
    pf.stable_pin(python['path'],expected=python,allow_tool_hardlink=True)
    upstream276_fd.verify_support('rss_ps',ps)
    pf.need(not os.path.lexists(OUT),'permission preflight requires absent fresh output')
    started=time.monotonic(); process=None; isolated_group=False
    command=[python['path'],'-B','-S','-c',PROBE_CODE]
    report=dict(schema='A1B2A3_UPSTREAM276_RSS_PERMISSION_PREFLIGHT_V1',status='FAILED_PRECLAIM_RSS_PREFLIGHT',
        owner_pid=os.getpid(),uid=os.getuid(),euid=os.geteuid(),python_pin=python,ps_pin=ps,
        authorization_pin=plan['additional_attempt_authorization_pin'],child_command=command,cwd=str(BUNDLE),
        started_unix=time.time(),policy=PROBE_POLICY,failure=None,cleanup_complete=False,
        same_host_process_scope=True,engineering_native_started=False,execution_claim_created=False)
    try:
        env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',
            VECLIB_MAXIMUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
        process=subprocess.Popen(command,cwd=BUNDLE,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,env=env,start_new_session=True)
        report['child_pid']=process.pid
        pf.need(process.pid>1 and os.getpgid(process.pid)==process.pid,'isolated harmless probe child')
        isolated_group=True
        report['ps_command']=[str(PS_PATH),'-o','rss=','-p',str(process.pid)]
        sample=subprocess.run(report['ps_command'],capture_output=True,text=True,timeout=2.)
        report.update(sample_returncode=sample.returncode,sample_stdout=sample.stdout,sample_stderr=sample.stderr,
            child_alive_after_sample=process.poll() is None)
        pf.need(sample.returncode==0 and not sample.stderr and len(sample.stdout)<=4096 and
            re.fullmatch(r'\s*[0-9]+\s*',sample.stdout) is not None,'own-child RSS unavailable')
        report['rss_kib']=int(sample.stdout)
        pf.need(0<report['rss_kib']<512*1024 and report['child_alive_after_sample'],'positive live own-child RSS required')
    except BaseException as error:
        report['failure']=repr(error)
    finally:
        if process is not None:
            try:
                try:
                    if isolated_group:os.killpg(process.pid,signal.SIGTERM)
                    else:process.terminate()
                except ProcessLookupError:pass
                try:process.wait(timeout=1.)
                except subprocess.TimeoutExpired:
                    try:
                        if isolated_group:os.killpg(process.pid,signal.SIGKILL)
                        else:process.kill()
                    except ProcessLookupError:pass
                    process.wait(timeout=1.)
                report['child_returncode']=process.returncode
                report['child_group_absent']=group_absent(process.pid)
                report['cleanup_complete']=report['child_group_absent']
            except BaseException as error:
                report['cleanup_error']=repr(error);report['failure']=report['failure'] or repr(error)
        report.update(elapsed_seconds=time.monotonic()-started,finished_unix=time.time())
    if report['failure'] is None:
        report['status']='PASS_SAME_SCOPE_RSS_PREFLIGHT'
        try:upstream276_fd.validate_probe(report,plan,owner_pid=os.getpid())
        except BaseException as error:report['failure']=repr(error);report['status']='FAILED_PRECLAIM_RSS_PREFLIGHT'
    if report['failure'] is not None:raise PermissionPreflightRefusal(report)
    pf.stable_pin(python['path'],expected=python,allow_tool_hardlink=True)
    upstream276_fd.verify_support('rss_ps',ps)
    pf.need(not os.path.lexists(OUT),'probe cannot create engineering output')
    return report


def run(plan_pin):
    started = time.monotonic()
    plan, bindings = validate_plan(plan_pin, fresh=True, started=started)
    review_pin, tools_pin = source_review(plan_pin, plan)
    owner_budget(started)
    preflight=rss_permission_preflight(plan,bindings)
    owner_budget(started)
    OUT.mkdir()
    runner = resources = None
    error, proof, scientific, axial_pin = None, None, None, None
    diagnostic, diagnostic_error = None, None
    copied, completed, cleanup_errors = {}, [], []
    try:
        pf.write_new_json(OUT / 'EXECUTION_CLAIM.json', dict(schema='A1B2A3_UPSTREAM276_EXECUTION_CLAIM_V1',
            authorization_pin=plan['additional_attempt_authorization_pin'],rss_permission_preflight=preflight,plan_pin=plan_pin, predecessor_result_pin=plan['predecessor_result_pin'],
            PID=os.getpid(), no_retry=True, single_stage='axial', stage_cap_seconds=20, whole_seconds=300, started_unix=time.time()))
        CONTEXT.mkdir()
        resources = make_resources(plan, bindings, started)
        resources.full('before_copies')
        for name in INPUT_NAMES:
            copied[name] = copy_verified(plan['input_pins'][name], CONTEXT / name, resources.checkpoint)
        facts = contract.validate(plan['original_deck_pin'], plan['corrected_deck_pin'], copied['initial_system.xsm'],
                                  checkpoint=resources.checkpoint, bindings=bindings)
        pf.need(pf.same_json(facts, plan['alias_contract']), 'copied initial cross-stage contract')
        resources.full('before_runner')
        runner = guard.create_runner(OUT, 'AXIAL_UPSTREAM276_ONLY', resources, total_seconds=300-(time.monotonic()-started))
        resources.full('before_axial')
        preserved(copied)
        command = stage_command(plan, bindings, plan_pin, create=True)
        try:
            text = runner.execute(CONTEXT, 'axial', command, 20, marker=previous.MARKERS['axial'], deck='axial.x2m')
        finally:
            if (CONTEXT / 'axial.watchdog.json').exists():
                watch = pf.read_json(pf.stable_pin(CONTEXT / 'axial.watchdog.json'))
                if not group_absent(watch['pid']):
                    runner.bounded.terminate_process_group(watch['pid'], runner.bounded.TERM_GRACE_SECONDS)
                pf.need(group_absent(watch['pid']), 'owned child group remains')
            resources.full('after_axial')
        preserved(copied)
        candidate_proof, text = stage_evidence(plan, bindings, plan_pin, runner.records[0], success=True)
        candidate_diagnostic = upstream276.parse(text)
        pf.need(candidate_diagnostic['status'] == 'OBSERVED_SOLVER_RETURN', 'diagnostic solver return required')
        candidate_scientific = readback.verify_stage('axial', CONTEXT, bindings, text, resources.checkpoint)
        preserved(copied)
        candidate_pin = pf.stable_pin(CONTEXT / 'ax_current.xsm')
        resources.full('after_readback_axial')
        proof, scientific, axial_pin, completed = candidate_proof, candidate_scientific, candidate_pin, ['axial']
    except BaseException as exc:
        error = exc
    finally:
        if runner and (CONTEXT / 'axial.watchdog.json').exists():
            try:
                watch = pf.read_json(pf.stable_pin(CONTEXT / 'axial.watchdog.json'))
                if not group_absent(watch['pid']):
                    runner.bounded.terminate_process_group(watch['pid'], runner.bounded.TERM_GRACE_SECONDS)
                pf.need(group_absent(watch['pid']), 'owned group survived cleanup')
            except BaseException as exc:
                cleanup_errors.append(repr(exc)); error = error or exc
        try:
            if (CONTEXT / 'axial.log').exists():
                diagnostic = parse_diagnostic(upstream276.read_log(CONTEXT / 'axial.log'), plan, started)
        except BaseException as exc:
            diagnostic_error = repr(exc)
            error = error or exc
        try:
            preserved(copied)
            preserved(plan['input_pins'])
            entries = inventory(OUT, exclude=(RESULT,))
            pf.need(sum(x[4] for x in entries.values()) < OUTPUT_BOUND, 'final output cap')
            outputs = {path: pf.stable_pin(path) for path in sorted(entries)}
            owner_budget(started)
        except BaseException as exc:
            error = error or exc; outputs = {}; cleanup_errors.append('final inventory: ' + repr(exc))
        if error is not None:
            # Diagnostics and original runner records survive a stop, but an
            # interrupted or failed final validation cannot grant science.
            completed, proof, scientific, axial_pin = [], None, None, None
        report = dict(schema=RESULT_SCHEMA, status='PASS_BOUNDED_AXIAL_UPSTREAM276_READBACK' if error is None else 'STOPPED_NO_RETRY',
            failure=None if error is None else repr(error), plan_pin=plan_pin, predecessor_result_pin=plan['predecessor_result_pin'],
            rss_permission_preflight=preflight,additional_attempt_authorization_pin=plan['additional_attempt_authorization_pin'],
            plan_persistence_policy=plan['plan_persistence_policy'],diagnostic_memory_policy=plan['diagnostic_memory_policy'],
            prior_upstream279_plan_pin=plan['prior_upstream279_plan_pin'],prior_upstream279_result_pin=plan['prior_upstream279_result_pin'],prior_upstream279_claim_pin=plan['prior_upstream279_claim_pin'],
            prior_upstream285_plan_pin=plan['prior_upstream285_plan_pin'],prior_upstream285_result_pin=plan['prior_upstream285_result_pin'],prior_upstream285_claim_pin=plan['prior_upstream285_claim_pin'],
            prior_upstream282_plan_pin=plan['prior_upstream282_plan_pin'],prior_upstream282_result_pin=plan['prior_upstream282_result_pin'],prior_upstream282_claim_pin=plan['prior_upstream282_claim_pin'],
            prior_upstream288_plan_pin=plan['prior_upstream288_plan_pin'],prior_upstream288_result_pin=plan['prior_upstream288_result_pin'],
            prior_upstream288_claim_pin=plan['prior_upstream288_claim_pin'],
            prior_upstream291_plan_pin=plan['prior_upstream291_plan_pin'],prior_upstream291_result_pin=plan['prior_upstream291_result_pin'],
            prior_upstream291_claim_pin=plan['prior_upstream291_claim_pin'],
            prior_systemps_plan_pin=plan['prior_systemps_plan_pin'],prior_systemps_result_pin=plan['prior_systemps_result_pin'],
            prior_systemps_claim_pin=plan['prior_systemps_claim_pin'],result_persistence_policy=RESULT_PERSISTENCE_POLICY,
            prior_permission_plan_pin=plan['prior_permission_plan_pin'],prior_permission_result_pin=plan['prior_permission_result_pin'],
            prior_permission_claim_pin=plan['prior_permission_claim_pin'],control_bound_bytes=CONTROL_BOUND,
            prior_failed294_plan_pin=plan['prior_failed294_plan_pin'],prior_failed294_result_pin=plan['prior_failed294_result_pin'],
            prior_failed294_claim_pin=plan['prior_failed294_claim_pin'],source_review_pin=review_pin, source_review_tools_pin=tools_pin, completed_stages=completed,
            actual_stages=[] if runner is None else runner.records, copied_input_pins=copied,
            axial_output_pin=axial_pin, stage_evidence=proof, scientific_readback=scientific,
            upstream276_diagnostic=diagnostic, diagnostic_error=diagnostic_error,
            upstream276_is_not_scientific_acceptance=True,
            alias_contract=plan['alias_contract'], output_pins=outputs, no_retry=True, stage_caps=STAGE_CAPS, whole_seconds=300, fresh_budget_bytes=FRESH_BUDGET_BYTES,
            elapsed_seconds=time.monotonic()-started, cleanup_errors=cleanup_errors,
            partial_outputs_are_not_scientific_checkpoints=error is not None,
            guard_proof=None if runner is None else guard.runner_proof(runner), resource_policy=RESOURCE_POLICY,
            full_resource_checks=[] if resources is None else resources.full_records,
            light_resource_check_count=0 if resources is None else resources.light_count, **QUALIFICATION)
        write_result_compact(report, checkpoint=lambda: owner_budget(started))
    return pf.stable_pin(RESULT)


def validate_result(result, plan, entries):
    pf.need(type(result.get('fresh_budget_bytes')) is int and result['fresh_budget_bytes'] == FRESH_BUDGET_BYTES,
            'saved explicit upstream276 fresh budget')
    pf.need(result['schema'] == RESULT_SCHEMA and result['completed_stages'] in ([], ['axial']) and
        result['no_retry'] is True and pf.same_json(result['stage_caps'], STAGE_CAPS) and
        type(result['whole_seconds']) is int and result['whole_seconds'] == 300 and
        number(result['elapsed_seconds']) and all(result[key] is value for key, value in QUALIFICATION.items()) and
        result['upstream276_is_not_scientific_acceptance'] is True, 'bounded result scope')
    upstream276_fd.validate_probe(result['rss_permission_preflight'],plan)
    pf.need(type(result.get('control_bound_bytes')) is int and result['control_bound_bytes']==CONTROL_BOUND,'saved new control bound')
    for key in ('diagnostic_memory_policy','prior_upstream279_plan_pin','prior_upstream279_result_pin','prior_upstream279_claim_pin','plan_persistence_policy','prior_upstream282_plan_pin','prior_upstream282_result_pin','prior_upstream282_claim_pin','prior_upstream285_plan_pin','prior_upstream285_result_pin','prior_upstream285_claim_pin','prior_upstream288_plan_pin','prior_upstream288_result_pin','prior_upstream288_claim_pin','prior_upstream291_plan_pin','prior_upstream291_result_pin','prior_upstream291_claim_pin','prior_systemps_plan_pin','prior_systemps_result_pin','prior_systemps_claim_pin','result_persistence_policy','prior_permission_plan_pin','prior_permission_result_pin','prior_permission_claim_pin','additional_attempt_authorization_pin','prior_failed294_plan_pin','prior_failed294_result_pin','prior_failed294_claim_pin'):
        pf.need(pf.same_json(result[key],plan[key]),'saved permission lineage changed')
    records = result['actual_stages']
    pf.need(len(records) <= 1 and (not records or records[0]['label'] == 'context/axial'), 'single axial attempt only')
    success = result['status'] == 'PASS_BOUNDED_AXIAL_UPSTREAM276_READBACK'
    pf.need(result['status'] in ('PASS_BOUNDED_AXIAL_UPSTREAM276_READBACK', 'STOPPED_NO_RETRY') and
        result['partial_outputs_are_not_scientific_checkpoints'] is (not success), 'partial result scope')
    if success:
        pf.need(result['completed_stages'] == ['axial'] and len(records) == 1 and result['failure'] is None and
            result['elapsed_seconds'] < 300 and not result['cleanup_errors'] and result['diagnostic_error'] is None and
            result['upstream276_diagnostic'] is not None and
            result['upstream276_diagnostic']['status'] == 'OBSERVED_SOLVER_RETURN', 'closed successful trial')
    else:
        pf.need(bool(result['failure']) and result['completed_stages'] == [] and
            result['stage_evidence'] is None and result['scientific_readback'] is None and
            result['axial_output_pin'] is None, 'stopped diagnostic trial never grants science')
    completed = bool(result['completed_stages'])
    pf.need(not completed or len(records) == 1, 'completed axial requires its actual runner record')
    pf.need((result['stage_evidence'] is not None) == completed and (result['scientific_readback'] is not None) == completed and
        (result['axial_output_pin'] is not None) == completed, 'scientific claims only for completed axial')
    pf.need(set(entries) == set(result['output_pins']), 'complete output inventory')
    for path, pin in result['output_pins'].items():
        pf.need(pin['path'] == path and pf.same_json(pin['identity'], entries[path]), 'output key/current7')
    copied = result['copied_input_pins']
    pf.need(set(copied) == set(INPUT_NAMES[:len(copied)]) and (not records or set(copied) == set(INPUT_NAMES)), 'complete copied input prefix')
    for name, pin in copied.items():
        old = plan['input_pins'][name]
        pf.need(pin['path'] == str(CONTEXT / name) and pin['sha256'] == old['sha256'] and pin['size_bytes'] == old['size_bytes'] and
            pf.same_json(pin, result['output_pins'][pin['path']]), 'unchanged reused input')
    if completed:
        pin = result['axial_output_pin']
        pf.need(pin['path'] == str(CONTEXT / 'ax_current.xsm') and pf.same_json(pin, result['output_pins'][pin['path']]), 'axial output role')


def parse_diagnostic(text, plan, started):
    """Explicit pinned predecessor derivation; no original reader is patched."""
    pin=plan['support_pins']['diagnostic_liveness_factory']
    pf.need(pin['path']==str(LIVENESS_FACTORY) and pin['sha256']==LIVENESS_FACTORY_SHA,
            'fixed diagnostic liveness factory')
    pf.stable_pin(pin['path'],expected=pin)
    declared={p['path']:p for p in pf.full_pins(plan)}
    predecessor,proof=diagnostic_liveness.derive_readers(upstream276.upstream279,declared,
                                                       lambda:owner_budget(started))
    pf.need(proof['transformed_layers']==14 and proof['original_residual_unchanged'] is True and
            proof['original_modules_unmodified'] is True and
            all(row['reverse_ast_exact'] is True for row in proof['layers']), 'exact predecessor parse derivation')
    owner_budget(started)
    holder=[text]
    del text
    return upstream276.parse(holder.pop(),predecessor_parse=predecessor)


def exact_canonical_json_equal(left, right, checkpoint=lambda: None):
    """Exact old same_json encoding, without retaining two complete JSON strings.

    Validate the complete left encoding, then the complete right encoding, before
    comparing: a mismatch cannot hide a late unsupported value or nonfinite float.
    Both comparison streams are consumed through EOF. A single JSON string token
    may exceed the chunk size internally; this is not a total-memory hard bound.
    """
    def chunks(value):
        encoder = json.JSONEncoder(sort_keys=True, allow_nan=False)
        pieces, used = [], 0
        checkpoint()
        for token in encoder.iterencode(value):
            offset = 0
            while offset < len(token):
                take = min(65536-used, len(token)-offset)
                pieces.append(token[offset:offset+take]); used += take; offset += take
                if used == 65536:
                    checkpoint()
                    yield ''.join(pieces)
                    pieces, used = [], 0
        if pieces:
            checkpoint()
            yield ''.join(pieces)
        checkpoint()
    for value in (left, right):
        for chunk in chunks(value):
            pass
    a, b = iter(chunks(left)), iter(chunks(right))
    sentinel, equal = object(), True
    while True:
        x, y = next(a, sentinel), next(b, sentinel)
        if x is sentinel and y is sentinel:
            return equal
        if x is sentinel or y is sentinel or x != y:
            equal = False


def verify(plan_pin, result_pin):
    started = time.monotonic()
    plan, bindings = validate_plan(plan_pin, started=started)
    rp, tp = source_review(plan_pin, plan)
    pf.need(result_pin['path'] == str(RESULT), 'fixed result path')
    result = read_result(result_pin)
    pf.need(pf.same_json(result['plan_pin'], plan_pin) and pf.same_json(result['predecessor_result_pin'], plan['predecessor_result_pin']) and
        pf.same_json(result['source_review_pin'], rp) and pf.same_json(result['source_review_tools_pin'], tp) and
        pf.same_json(result['resource_policy'], RESOURCE_POLICY) and pf.same_json(result['alias_contract'], plan['alias_contract']), 'result provenance')
    validate_result(result, plan, inventory(OUT, exclude=(RESULT,)))
    pf.verify_pins(list(result['output_pins'].values()))
    claim=pf.read_json(result['output_pins'][str(OUT/'EXECUTION_CLAIM.json')])
    upstream276_fd.validate_claim(claim,plan_pin,plan)
    pf.need(pf.same_json(claim['rss_permission_preflight'],result['rss_permission_preflight']),'saved same-process probe differs')
    log_path = CONTEXT / 'axial.log'
    if log_path.exists():
        try:
            diagnostic = parse_diagnostic(upstream276.read_log(log_path), plan, started)
        except Exception as exc:
            pf.need(result['diagnostic_error'] == repr(exc) and result['upstream276_diagnostic'] is None and
                    result['status'] == 'STOPPED_NO_RETRY', 'honest diagnostic parsing failure')
        else:
            pf.need(result['diagnostic_error'] is None and exact_canonical_json_equal(diagnostic, result['upstream276_diagnostic'], lambda: owner_budget(started)),
                    'saved upstream276 diagnostics changed')
            del diagnostic
    else:
        pf.need(result['upstream276_diagnostic'] is None and result['diagnostic_error'] is None, 'no upstream276 without a log')
    preserved(plan['input_pins']); preserved(result['copied_input_pins'])
    resources = make_resources(plan, bindings, started)
    resources.full('readonly_verification')
    if 'initial_system.xsm' in result['copied_input_pins']:
        facts = contract.validate(plan['original_deck_pin'], plan['corrected_deck_pin'], result['copied_input_pins']['initial_system.xsm'],
                                  checkpoint=resources.checkpoint, bindings=bindings)
        pf.need(pf.same_json(facts, plan['alias_contract']), 'copied input alias contract')
    if result['actual_stages']:
        path = str(OUT / 'AXIAL_UPSTREAM276_ONLY/stages.json')
        pf.need(pf.same_json(pf.read_json(result['output_pins'][path])['stages'], result['actual_stages']), 'original runner records')
        if (CONTEXT / 'axial.watchdog.json').exists():
            proof, text = stage_evidence(plan, bindings, plan_pin, result['actual_stages'][0], success=bool(result['completed_stages']))
            if result['completed_stages']:
                pf.need(pf.same_json(proof, result['stage_evidence']), 'actual stage proof changed')
                actual = readback.verify_stage('axial', CONTEXT, bindings, text, resources.checkpoint)
                pf.need(pf.same_json(actual, result['scientific_readback']), 'scientific readback changed')
        else:
            pf.need(not result['completed_stages'] and result['actual_stages'][0]['status'] != 'PASS', 'completed stage lacks watchdog')
    resources.full('after_readonly_verification')
    owner_budget(started)
    pf.stable_pin(result_pin['path'], expected=result_pin)
    return dict(schema='A1B2A3_AXIAL_UPSTREAM276_VERIFICATION_V1', status='PASS_SAVED_UPSTREAM276_EVIDENCE',
        execution_status=result['status'], plan_pin=plan_pin, result_pin=result_pin, fresh_budget_bytes=FRESH_BUDGET_BYTES,
        completed_stages=result['completed_stages'], upstream276_diagnostic=result['upstream276_diagnostic'],
        diagnostic_error=result['diagnostic_error'], native_started=False, **QUALIFICATION)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('prepare', allow_abbrev=False)
    for name in ('run', 'verify'):
        command = commands.add_parser(name, allow_abbrev=False)
        command.add_argument('--plan-pin', required=True)
        if name == 'verify': command.add_argument('--result-pin', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'prepare': value = dict(status='PASS_PREPARED_ONLY', plan_pin=prepare(), native_started=False)
        elif args.command == 'run':
            pin = run(json.loads(args.plan_pin)); result = read_result(pin)
            print(json.dumps(dict(status=result['status'], result_pin=pin, completed_stages=result['completed_stages'])))
            return 0 if result['status'] == 'PASS_BOUNDED_AXIAL_UPSTREAM276_READBACK' else 2
        else: value = verify(json.loads(args.plan_pin), json.loads(args.result_pin))
        print(json.dumps(value, allow_nan=False)); return 0
    except ResultPersistenceRefusal as error:
        print(json.dumps(dict(status='RESULT_PERSISTENCE_REFUSED',reason=error.reason,refusal_pin=error.report_pin,no_retry=True),allow_nan=False),file=sys.stderr);return 1
    except PermissionPreflightRefusal as error:
        print(json.dumps(dict(status='REFUSED_BEFORE_EXECUTION_CLAIM',rss_permission_preflight=error.report),allow_nan=False),file=sys.stderr);return 1
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(dict(status='REFUSED', reason=repr(error))), file=sys.stderr); return 1


# LiveResources is the explicit profile-local facade below. The original
# HostResources instance and guard classes/methods remain unmodified.

def profile_resource_snapshot(base):
    """Original full accounting and gates, with one explicit profile disk budget.

    This is deliberately an auditable local copy of HostResources.check. The
    original resource class, all path occurrences, all other thresholds, and
    the original failed 2 GiB admission remain unchanged.
    """
    pf.need(type(base.plan.get('fresh_budget_bytes')) is int and base.plan['fresh_budget_bytes'] == FRESH_BUDGET_BYTES,
            'resource contract explicit fresh budget')
    elapsed = time.monotonic() - base.started
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)
    pf.need(elapsed < base.whole_seconds and peak < pf.CAPS['rss_mib'] * 2**20,
            'Host elapsed/RSS cap exceeded')
    # Runtime checks use current7, after initial complete hashes have been admitted.
    for row in base.bindings['history']:
        path = Path(row['current_path'])
        pf.no_symlinks(path)
        if row['current'] is None:
            pf.need(not os.path.lexists(path), 'historical absent path reappeared')
        else:
            pf.need(pf.identity(path.lstat()) == row['current']['identity'], f'bound input changed: {path}')
    for pin in [*base.plan['source_pins'].values(), *base.dependencies, base.plan['binding_manifest_pin']]:
        pf.no_symlinks(Path(pin['path']))
        pf.need(pf.identity(Path(pin['path']).lstat()) == pin['identity'], 'Host source current7 changed')
    for pin in base.bindings['runtime']['files'].values():
        pf.need(pf.identity(Path(pin['path']).lstat()) == pin['identity'], 'runtime current7 changed')
    joint = scan(base.roots)
    extras = scan(base.extra_roots, allowed_missing=[base.future])
    external = scan(base.external)
    art = pf.ROOT / 'validation/artifacts'
    history_roots = set(art.glob('axial-material-*')) | set(base.extra_roots)
    history = scan(history_roots, allowed_missing=[base.future])
    pf.need(history_roots == set(art.glob('axial-material-*')) | set(base.extra_roots),
            'dynamic history roots changed during scan')
    output = scan([base.work], allowed_missing=[base.work])
    # Inputs and runtime remain charged in fresh/history but are not Host source.
    source = scan([base.old_bundle, base.bundle], exclude=[base.old_bundle / 'runtime',
        base.old_bundle / 'prepared_inputs', base.bundle / 'smoke', base.bundle / 'smoke_guard_controls'])
    outside_sources = scan(p for p in base.sources if not within(p, [base.old_bundle, base.bundle]))
    unlinked = {}
    for name in os.listdir('/dev/fd'):
        try:
            st = os.fstat(int(name))
        except (ValueError, OSError):
            continue
        if stat.S_ISREG(st.st_mode) and st.st_nlink == 0:
            unlinked[st.st_dev, st.st_ino] = st.st_size
    fresh = joint['bytes'] + extras['bytes'] + external['bytes'] + sum(unlinked.values())
    free = shutil.disk_usage(art).free
    values = dict(fresh_reserved_bytes=fresh + OUTPUT_BOUND + SOURCE_BOUND + RECEIPT_RESERVE,
        history_reserved_bytes=history['bytes'] + pf.CAPS['cold_reserve_bytes'] +
            pf.CAPS['metadata_reserve_bytes'] + FRESH_BUDGET_BYTES + RECEIPT_RESERVE,
        own_source_reserved_bytes=source['bytes'] + outside_sources['bytes'] + RECEIPT_RESERVE,
        own_output_bytes=output['bytes'], open_unlinked_bytes=sum(unlinked.values()),
        free_after_reserves_bytes=free - pf.CAPS['cold_reserve_bytes'] - FRESH_BUDGET_BYTES - RECEIPT_RESERVE)
    checks = dict(fresh=values['fresh_reserved_bytes'] < FRESH_BUDGET_BYTES,
        history=values['history_reserved_bytes'] < pf.CAPS['history_bytes'],
        source=values['own_source_reserved_bytes'] < SOURCE_BOUND,
        output=values['own_output_bytes'] < OUTPUT_BOUND,
        free=values['free_after_reserves_bytes'] >= pf.CAPS['free_floor_bytes'])
    base.latest = dict(fresh_budget_bytes=FRESH_BUDGET_BYTES, original_fresh_budget_bytes=pf.CAPS['fresh_bytes'],
            owner_pid=os.getpid(), elapsed_seconds=elapsed, peak_rss_bytes=peak,
        retained_joint_roots=87, new_engineering_root_additional=True,
        history_roots=len(history_roots), joint=joint, extras=extras, external=external,
        history=history, values=values, checks=checks)
    pf.need(all(checks.values()), f'Host resource admission failed: {base.latest}')
    pf.need(time.monotonic() - base.started < base.whole_seconds, 'Host whole cap after scan')
    return base.latest


class LiveResources:
    """Explicit two-rate accounting; never presents a cached full scan as live."""
    def __init__(self, base):
        self.base, self.started = base, base.started
        self.full_records, self.light_count, self.latest = [], 0, None
        self.control = inventory(BUNDLE)
        self.baseline_output = 0
        self.last_full = None
        self.last_read_check = 0.0

    def full(self, label):
        upstream276_fd.control_bytes()
        future_absent()
        if (CONTEXT / 'axial.log').exists(): upstream276.log_size(CONTEXT / 'axial.log')
        pf.need(inventory(BUNDLE) == self.control, 'sealed control source tree changed before full check')
        snapshot = profile_resource_snapshot(self.base)
        pf.need(inventory(BUNDLE) == self.control, 'sealed control source tree changed during full check')
        self.last_full = snapshot
        self.baseline_output = snapshot['values']['own_output_bytes']
        self.full_records.append(dict(boundary=label, snapshot=snapshot))
        self.latest = dict(mode='full_profile_resource_scan_explicit_fresh_budget', boundary=label, snapshot=snapshot)
        return self.latest

    def check(self):
        upstream276_fd.control_bytes()
        elapsed, peak = owner_budget(self.started)
        if (CONTEXT / 'axial.log').exists(): upstream276.log_size(CONTEXT / 'axial.log')
        future_absent()
        pf.need(self.last_full is not None, 'actual full boundary check required')
        pf.need(inventory(BUNDLE) == self.control, 'sealed control source tree changed during a stage')
        checked_paths = set()
        live_pins = {}
        def no_links_once(path):
            for part in (path, *path.parents):
                if part not in checked_paths:
                    pf.need(not part.is_symlink(), 'symlink in live pinned path')
                    checked_paths.add(part)
        for row in self.base.bindings['history']:
            path = Path(row['current_path'])
            no_links_once(path)
            if row['current'] is None:
                pf.need(not os.path.lexists(path), 'historical absent input appeared')
            else:
                live_pins[row['current']['path']] = row['current']
        pins = [*self.base.plan['source_pins'].values(), *self.base.dependencies,
                self.base.plan['binding_manifest_pin'], *self.base.bindings['runtime']['files'].values(),
                self.base.bindings['runtime']['seal']]
        for pin in pins:
            prior = live_pins.get(pin['path'])
            pf.need(prior is None or pf.same_json(prior, pin), 'conflicting live pin')
            live_pins[pin['path']] = pin
        for pin in live_pins.values():
            path = Path(pin['path'])
            no_links_once(path)
            pf.need(pf.identity(path.lstat()) == pin['identity'], 'live input/source current7 changed')
        entries = inventory(OUT)
        output_bytes = sum(row[4] for row in entries.values())
        growth = max(0, output_bytes - self.baseline_output)
        values = self.last_full['values']
        checks = dict(output=output_bytes < OUTPUT_BOUND,
            fresh=values['fresh_reserved_bytes'] + growth < FRESH_BUDGET_BYTES,
            history=values['history_reserved_bytes'] + growth < pf.CAPS['history_bytes'],
            source=values['own_source_reserved_bytes'] < SOURCE_BOUND,
            free=values['free_after_reserves_bytes'] - growth >= pf.CAPS['free_floor_bytes'])
        pf.need(all(checks.values()), 'live own-output growth exceeded resource reserve')
        owner_budget(self.started)
        self.light_count += 1
        self.latest = dict(mode='live_owner_current7_and_output_growth_only', elapsed_seconds=elapsed,
            owner_peak_rss_bytes=peak, own_output_bytes=output_bytes, growth_since_full_bytes=growth,
            full_boundary_index=len(self.full_records)-1, checks=checks,
            historical_trees_rescanned=False, hard_memory_ceiling_proven=False)
        return self.latest

    def checkpoint(self):
        owner_budget(self.started)
        if time.monotonic() - self.last_read_check >= 0.5:
            self.check()
            self.last_read_check = time.monotonic()


if __name__ == '__main__':
    raise SystemExit(main())
