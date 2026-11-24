#!/usr/bin/env python3
"""Fixed diagnostic successor: exact reused inputs, readonly FDs, same PID."""
from __future__ import annotations
import argparse
import errno
import fcntl
import hashlib
import importlib.util
import json
import lzma
import math
import re
import os
from pathlib import Path
import pwd
import resource
import stat
import sys
import time
import zlib

import a1b2a3_bounded_fd as pins
import a1b2a3_rebuilt_preflight as pf
import a1b2a3_axial_alias_contract as contract

ROOT = pf.ROOT
BUNDLE = ROOT / 'validation/artifacts/a1b2a3-axial-upstream276-plan-20261024'
PLAN_PATH = BUNDLE / 'PLAN.json'
OUT = ROOT / 'validation/artifacts/a1b2a3-axial-upstream276-test-20261024'
CONTEXT = OUT / 'context'
RUNTIME = ROOT / 'validation/artifacts/a1b2a3-axial-upstream276-runtime-20261024'
BUILDER = ROOT / 'runtime/a1b2a3/upstream276_build.py'
PREDECESSOR_CONTROL = ROOT / 'validation/artifacts/a1b2a3-bounded-plan-20261021'
PREDECESSOR_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-bounded-engineering-20261021'
PREDECESSOR_PLAN_SHA = '14b4652fe673dd88d0052933b551e55796abb51c2c13cf7934fa87fbd966492b'
PREDECESSOR_RESULT_SHA = 'af5c475796991876a61680bcb5a5caabf93621982716d6295229333479d84476'
PROGRESS_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-progress-plan-20261022'
PROGRESS_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-progress-test-20261022'
PROGRESS_PLAN_SHA = '7e99cc0f3f225311bd64a9e2543dead1e45763e84de0027439ccc6c2b6173e2f'
PROGRESS_RESULT_SHA = 'fb80412d531cdcc52e86f29825a1d3ddca285c65839b47e1c4bc311737124f50'
RESIDUAL_CONTROL = ROOT / 'validation/artifacts/a1b2a3-axial-residual-plan-20261022'
RESIDUAL_OUTPUT = ROOT / 'validation/artifacts/a1b2a3-axial-residual-test-20261022'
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
FRESH_BUDGET_BYTES = 2**31  # This new profile has no approved disk exception.
STAGE_CAPS = {'axial': 20}
INPUT_NAMES = ('plane3_rcon.xsm', 'radial1.bin', 'radial2.bin', 'radial3.bin',
    'basis.xsm', 'axial_track_unmarked.xsm', 'axial_macro.xsm', 'axial_track.xsm', 'global_rcon.xsm', 'initial_system.xsm')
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
ENVIRONMENT, FD_ROLES, STAGE_KEYS = pins.ENVIRONMENT, pins.FD_ROLES, pins.STAGE_KEYS
FDRefusal, need, same = pins.FDRefusal, pins.need, pins.same
clean_path, check_current, open_verified = pins.clean_path, pins.check_current, pins.open_verified
verify, read_metadata, identity, json_object = pins.verify, pins.read_metadata, pins.identity, pins.json_object



SYSTEM_PS_PATH = '/bin/ps'
ROLE = 'rss_ps'


def require_system_ps_stat(info):
    """Separate stat predicate so real temp-file ownership/modes can be tested."""
    pins.need(stat.S_ISREG(info.st_mode) and info.st_uid == 0,
               'ROOT_OWNED_SYSTEM_PS_REQUIRED')
    pins.need(info.st_nlink == 1, 'SYSTEM_PS_HARDLINK_REFUSED')
    pins.need(bool(info.st_mode & 0o111) and not (info.st_mode & 0o022),
               'SYSTEM_PS_EXECUTABLE_NOT_GROUP_OTHER_WRITABLE')


def check_ps_current(pin, fd=None):
    pins.need(isinstance(pin, dict) and set(pin) == {'path','sha256','size_bytes','identity'},
               'EXACT_SYSTEM_PS_PIN_REQUIRED')
    pins.need(pin['path'] == SYSTEM_PS_PATH, 'EXACT_SYSTEM_PS_PATH_REQUIRED')
    pins.need(type(pin['size_bytes']) is int and pin['size_bytes'] >= 0 and
               isinstance(pin['identity'], list) and len(pin['identity']) == 7 and
               all(type(value) is int for value in pin['identity']), 'INVALID_SYSTEM_PS_PIN_TYPES')
    pins.need(isinstance(pin['sha256'], str) and len(pin['sha256']) == 64 and
               all(char in '0123456789abcdef' for char in pin['sha256']), 'INVALID_SYSTEM_PS_SHA256')
    path = pins.clean_path(pin['path'])
    info = path.lstat()
    require_system_ps_stat(info)
    pins.need(pins.identity(info) == pin['identity'] and info.st_size == pin['size_bytes'],
               'SYSTEM_PS_CURRENT7_MISMATCH')
    if fd is not None:
        opened = os.fstat(fd)
        require_system_ps_stat(opened)
        pins.need(pins.identity(opened) == pin['identity'], 'SYSTEM_PS_OPEN_FD_CURRENT7_MISMATCH')
        pins.need(fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY,
                   'SYSTEM_PS_OPEN_FD_NOT_READONLY')
    return path


def verify_ps(pin):
    path = check_ps_current(pin)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        check_ps_current(pin, fd)
        digest, count = hashlib.sha256(), 0
        while block := os.read(fd, 2**20):
            digest.update(block)
            count += len(block)
        pins.need(count == pin['size_bytes'] and digest.hexdigest() == pin['sha256'],
                   'SYSTEM_PS_COMPLETE_SHA_MISMATCH')
        check_ps_current(pin, fd)
    finally:
        os.close(fd)


def verify_support(role, pin):
    if role == ROLE:
        verify_ps(pin)
    else:
        pins.verify(pin)


def check_support(role, pin):
    if role == ROLE:
        check_ps_current(pin)
    else:
        pins.check_current(pin)


def permission_authorization():
    need(isinstance(AUTHORIZATION_SHA,str) and len(AUTHORIZATION_SHA)==64,
         'PROFILE_AUTHORIZATION_NOT_YET_SEALED')
    pin=pf.stable_pin(BUNDLE/'ADDITIONAL_ATTEMPT_AUTHORIZATION.json')
    need(pin['sha256']==AUTHORIZATION_SHA,'EXACT_ADDITIONAL_ATTEMPT_AUTHORIZATION')
    value=read_metadata(pin)
    wanted=dict(schema='A1B2A3_AXIAL_UPSTREAM276_ADDITIONAL_ATTEMPT_AUTHORIZATION_V1',
        additional_attempts=1,new_profile_attempt=True,keep_failed_attempt=True,
        keep_both_failed_attempts=True,new_control_bytes=CONTROL_BOUND,
        fresh_plan_and_output=True,reuse_initialization=True,disk_bytes=FRESH_BUDGET_BYTES,
        axial_wall_cpu_seconds=20,rss_mib=512,host_seconds=300,threads=1,no_retry=True,
        output_bytes=128*2**20,total_log_bytes=32*2**20,source_control_bytes=8*2**20,
        preclaim_same_scope_rss_preflight_required=True,all_original_admission_gates_required=True,
        long_transport_authorized=False)
    need(all(k in value and same(value[k],v) for k,v in wanted.items()),'ADDITIONAL_ATTEMPT_SCOPE')
    need(isinstance(value.get('answer'),str) and bool(value['answer'].strip()) and
         isinstance(value.get('question_item_id'),list) and len(value['question_item_id'])==3 and
         value['question_item_id'][0]=='request_user_input_async' and
         isinstance(value['question_item_id'][1],str) and type(value['question_item_id'][2]) is int,
         'ACTUAL_THIS_PROFILE_USER_DISK_AUTHORIZATION')
    return pin


def failed294_evidence():
    pp, rp, cp = (pf.stable_pin(path) for path in
        (FAILED_CONTROL/'PLAN.json', FAILED_OUTPUT/'RESULT.json', FAILED_OUTPUT/'EXECUTION_CLAIM.json'))
    need((pp['sha256'],rp['sha256'],cp['sha256']) ==
        (FAILED_PLAN_SHA,FAILED_RESULT_SHA,FAILED_CLAIM_SHA), 'EXACT_FAILED294_RECORDS')
    old, result, claim = read_metadata(pp), read_metadata(rp), read_metadata(cp)
    need(same(result['plan_pin'],pp) and same(claim['plan_pin'],pp) and
        result['status']=='STOPPED_NO_RETRY' and result['completed_stages']==[] and
        result['scientific_readback'] is None and result['axial_output_pin'] is None and
        result['failure']=="PermissionError(1, 'Operation not permitted')" and
        result['upstream294_diagnostic']['event_count']==0 and
        result['upstream294_diagnostic']['completed_upstream294_blocks']==0 and
        claim['no_retry'] is True, 'FAILED294_REMAINS_FAILED_WITHOUT_OBSERVATIONS')
    roots=(FAILED_CONTROL,FAILED_OUTPUT,SYSTEMPS_RUNTIME)
    selected={p['path']:p for p in pf.full_pins(old)+pf.full_pins(result)
        if any(Path(p['path'])==root or root in Path(p['path']).parents for root in roots)}
    selected.update({p['path']:p for p in [pp,rp,cp,*old['source_pins'].values()]})
    pf.verify_pins(list(selected.values()))
    need(not os.path.lexists(FAILED_OUTPUT/'context/axial.FD_before_exec.json') and
        not os.path.lexists(FAILED_OUTPUT/'context/ax_current.xsm'), 'FAILED294_EMPTY_EXEC_BOUNDARY_PRESERVED')
    return pp,rp,cp,{'failed294_'+str(i):selected[k] for i,k in enumerate(sorted(selected))}



def control_bytes(extra=0):
    need(type(extra) is int and extra>=0,'CONTROL_EXTRA_BYTES_TYPED')
    clean_path(BUNDLE)
    root_info=BUNDLE.lstat()
    need(stat.S_ISDIR(root_info.st_mode) and root_info.st_uid==os.getuid(),'OWNED_CONTROL_DIRECTORY')
    total=0
    for directory,dirs,files in os.walk(BUNDLE,followlinks=False):
        for name in dirs+files:
            path=clean_path(Path(directory)/name);info=path.lstat()
            need(info.st_uid==os.getuid() and (stat.S_ISDIR(info.st_mode) or
                (stat.S_ISREG(info.st_mode) and info.st_nlink==1)),'ORDINARY_OWNED_CONTROL_TREE')
            if stat.S_ISREG(info.st_mode):total+=info.st_size
    need(total+extra<=CONTROL_BOUND,'NEW_CONTROL_TWO_MIB_LIMIT')
    return total


def failed_permission_evidence():
    pp,rp,cp=(pf.stable_pin(path) for path in
        (PERMISSION_CONTROL/'PLAN.json',PERMISSION_OUTPUT/'RESULT.json',PERMISSION_OUTPUT/'EXECUTION_CLAIM.json'))
    need((pp['sha256'],rp['sha256'],cp['sha256'])==
        (PERMISSION_PLAN_SHA,PERMISSION_RESULT_SHA,PERMISSION_CLAIM_SHA),'EXACT_FAILED_PERMISSION_RECORDS')
    old,result,claim=read_metadata(pp),read_metadata(rp),read_metadata(cp)
    need(same(result['plan_pin'],pp) and same(claim['plan_pin'],pp) and result['status']=='STOPPED_NO_RETRY' and
        result['completed_stages']==[] and result['scientific_readback'] is None and result['axial_output_pin'] is None and
        result['upstream294_diagnostic']['event_count']==0 and result['upstream294_diagnostic']['completed_upstream294_blocks']==0 and
        result['rss_permission_preflight']['status']=='PASS_SAME_SCOPE_RSS_PREFLIGHT' and claim['no_retry'] is True,
        'PERMISSION_REMAINS_FAILED_WITHOUT_OBSERVATIONS')
    log=result['output_pins'][str(PERMISSION_OUTPUT/'context/axial.log')]
    need(read_metadata(log)==dict(status='FD_REFUSED',reason='OWNED_REGULAR_FILE_REQUIRED'),'EXACT_PERMISSION_FD_REFUSAL')
    roots=(PERMISSION_CONTROL,PERMISSION_OUTPUT,SYSTEMPS_RUNTIME)
    selected={p['path']:p for p in pf.full_pins(old)+pf.full_pins(result)+pf.full_pins(claim)
        if any(Path(p['path'])==root or root in Path(p['path']).parents for root in roots)}
    selected.update({p['path']:p for p in [pp,rp,cp,*old['source_pins'].values()]})
    need(str(PS_PATH) not in selected,'SYSTEM_PS_HAS_ONLY_ITS_EXPLICIT_ROLE')
    pf.verify_pins(list(selected.values()))
    need(not os.path.lexists(PERMISSION_OUTPUT/'context/axial.FD_before_exec.json') and
        not os.path.lexists(PERMISSION_OUTPUT/'context/ax_current.xsm'),'PERMISSION_PRE_EXEC_FAILURE_PRESERVED')
    return pp,rp,cp,{'failed_permission_'+str(i):selected[k] for i,k in enumerate(sorted(selected))}


def prior_systemps_evidence():
    """Read the exact saved successful-diagnostic predecessor; never run it.

    Its original CLI refusal remains part of the evidence. The sole exception
    to ordinary metadata loading is its immutable, exact-file whitespace
    recovery reader. Canonical retained evidence replaces no historical pin.
    """
    reader_pin=pf.stable_pin(SAVED_SYSTEMPS_READER)
    need(reader_pin['sha256']==SAVED_SYSTEMPS_READER_SHA,'EXACT_SAVED_SYSTEMPS_READER')
    spec=importlib.util.spec_from_file_location('a1b2a3_systemps_saved_result',SAVED_SYSTEMPS_READER)
    reader=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=reader
    spec.loader.exec_module(reader)
    pf.stable_pin(SAVED_SYSTEMPS_READER,expected=reader_pin)
    pp,rp,cp=(pf.stable_pin(p) for p in (SYSTEMPS_CONTROL/'PLAN.json',SYSTEMPS_OUTPUT/'RESULT.json',SYSTEMPS_OUTPUT/'EXECUTION_CLAIM.json'))
    need((pp['sha256'],rp['sha256'],rp['size_bytes'],cp['sha256'])==
         (SYSTEMPS_PLAN_SHA,SYSTEMPS_RESULT_SHA,SYSTEMPS_RESULT_BYTES,SYSTEMPS_CLAIM_SHA),'EXACT_PRIOR_SYSTEMPS_RECORDS')
    old,claim=read_metadata(pp),read_metadata(cp)
    result,facts=reader.load_saved_result(rp)
    need(same(result['plan_pin'],pp) and same(claim['plan_pin'],pp) and
         result['status']=='STOPPED_NO_RETRY' and result['completed_stages']==[] and
         result['scientific_readback'] is None and result['axial_output_pin'] is None and
         result['failure']=="RuntimeError('own-child wall cap reached')" and
         result['diagnostic_error'] is None and result['upstream294_diagnostic']['completed_upstream294_blocks']==37 and
         result['upstream294_diagnostic']['event_count']==851 and claim['no_retry'] is True,
         'PRIOR_SYSTEMPS_STOPPED_WITH_DIAGNOSTICS_NOT_SCIENCE')
    pinned={
        'VERIFICATION.json':'e317e2b4c9e5ccc96ac4476d0184de9d642c4dacffdf6e27a8f55250333a18ba',
        'VERIFY_TOOLS.json':'f1836d49169c39918ac9c50b6e6fdfc6dd40076014f3813943de82948a64330e',
        'SCIENCE_REVIEW.json':'2deab0fabfd5e761e3799a1bc27b38f88863161ba089f8768a6936a8bf58c856',
        'SCIENCE_REVIEW_TOOLS.json':'68c5ee4fb9285328814cec6d203007cd42c1a9a8c757d2f51a1f3c8ce69b6814',
        'FINAL_INDEPENDENT_CHECK.json':'88b680db9c43f67a85ee3b54c4a700f65d835e6da6408dfbbe5e725d3c14d1e2',
        'FINAL_INDEPENDENT_CHECK_TOOLS.json':'42a41c766ca5ef78c87e9736dc5ea4ac2324dca8d0033694d4a65f1806ffa067',
        'RUN_TOOLS.json':'839578a8c380d8cf781700d4acb6cc4343ef7e4043c39a0952eb7305d6068950'}
    evidence={name:pf.stable_pin(SYSTEMPS_CONTROL/name) for name in pinned}
    need(all(evidence[name]['sha256']==sha for name,sha in pinned.items()),'EXACT_PRIOR_SYSTEMPS_CLOSED_EVIDENCE')
    reports={name:read_metadata(pin) for name,pin in evidence.items()}
    verification=reports['VERIFICATION.json'];science=reports['SCIENCE_REVIEW.json'];final=reports['FINAL_INDEPENDENT_CHECK.json']
    need(verification['schema']=='A1B2A3_UPSTREAM294_SYSTEMPS_SAVED_RECOVERY_VERIFICATION_V1' and
         verification['status']=='PASS_SAVED_UPSTREAM294_SYSTEMPS_EVIDENCE_RECOVERY' and
         verification['original_host_cli_exit_code']==1 and verification['original_live_reader_changed'] is False and
         verification['original_module_globals_unchanged'] is True and verification['original_verifier_code_object_reused'] is True and
         verification['full_saved_verification_performed'] is True and verification['all_other_reads_use_original_loader'] is True and
         verification['native_started'] is False and verification['retry_performed'] is False and
         verification['scientific_acceptance'] is False and same(verification['plan_pin'],pp) and
         same(verification['result_pin'],rp) and same(verification['recovery_reader_pin'],reader_pin) and
         same(verification['saved_read_facts'],facts),
         'PRIOR_SYSTEMPS_SAVED_ONLY_RECOVERY_CLOSURE')
    need(science['schema']=='A1B2A3_UPSTREAM294_SYSTEMPS_SCIENCE_REVIEW_V1' and
         science['status']=='PASS_INDEPENDENT_SAVED_SCIENCE_REVIEW' and science['readback_reparsed_equal'] is True and
         science['completed_inners']==37 and science['events']==851 and science['physics_qualified'] is False and
         science['scientific_readback_granted'] is False and science['execution_status']=='STOPPED_NO_RETRY',
         'PRIOR_SYSTEMPS_DIAGNOSTIC_REVIEW_CLOSURE')
    need(final['schema']=='A1B2A3_AXIAL_UPSTREAM294_SYSTEMPS_FINAL_INDEPENDENT_CHECK_V1' and
         final['status']=='PASS_INDEPENDENT_EVIDENCE_AND_PRESERVATION_CHECK' and
         same(final['plan_pin'],pp) and same(final['result_pin'],rp) and final['scientific_acceptance'] is False and
         final['original_host_cli_exit_code']==1 and final['both_preceding_failed_attempts_preserved'] is True,
         'PRIOR_SYSTEMPS_PRESERVATION_CLOSURE')
    for name,exit_code in (('VERIFY_TOOLS.json',0),('SCIENCE_REVIEW_TOOLS.json',0),('FINAL_INDEPENDENT_CHECK_TOOLS.json',0),('RUN_TOOLS.json',1)):
        tool=reports[name];actual=tool['actual_terminal_return']
        need(tool['observed_closed'] is True and type(tool['original_integer_exit_code']) is int and
             tool['original_integer_exit_code']==exit_code and type(actual['exit_code']) is int and
             actual['exit_code']==exit_code and actual.get('session_id') is None and
             same(tool['actual_tool_returns'][-1],actual),'PRIOR_SYSTEMPS_ACTUAL_CLOSED_'+name)
    vt=reports['VERIFY_TOOLS.json']
    need(vt['schema']=='A1B2A3_UPSTREAM294_SYSTEMPS_VERIFY_TOOLS_V1' and vt['stdout_was_redirected'] is True and
         vt['actual_terminal_return']['output']=='' and vt['redirected_stdout_path']==str(SYSTEMPS_CONTROL/'VERIFICATION.json') and
         same(vt['redirected_stdout_pin'],evidence['VERIFICATION.json']),'PRIOR_SYSTEMPS_ACTUAL_REDIRECTED_VERIFICATION')
    st=json.loads(reports['SCIENCE_REVIEW_TOOLS.json']['actual_terminal_return']['output'].strip().splitlines()[-1])
    ft=json.loads(reports['FINAL_INDEPENDENT_CHECK_TOOLS.json']['actual_terminal_return']['output'].strip().splitlines()[-1])
    need(st['path']==evidence['SCIENCE_REVIEW.json']['path'] and st['sha256']==evidence['SCIENCE_REVIEW.json']['sha256'] and
         same(ft['report_pin'],evidence['FINAL_INDEPENDENT_CHECK.json']),'PRIOR_SYSTEMPS_ACTUAL_REPORT_LINKS')
    need(reports['RUN_TOOLS.json']['original_cli_exit_code']==1 and
         not os.path.lexists(SYSTEMPS_OUTPUT/'context/ax_current.xsm'),'PRIOR_SYSTEMPS_ORIGINAL_STOP_PRESERVED')
    roots=(SYSTEMPS_CONTROL,SYSTEMPS_OUTPUT,SYSTEMPS_RUNTIME)
    selected={p['path']:p for p in pf.full_pins(old)+pf.full_pins(result)+pf.full_pins(claim)+pf.full_pins(science)
              if any(Path(p['path'])==root or root in Path(p['path']).parents for root in roots)}
    # Bind every retained canonical receipt/source in this small control tree;
    # historical external execution copies need not survive for new admission.
    for path in SYSTEMPS_CONTROL.rglob('*'):
        if path.is_file():selected[str(path)]=pf.stable_pin(path)
    selected.update({p['path']:p for p in [pp,rp,cp,reader_pin,*old['source_pins'].values(),*evidence.values()]})
    need(str(PS_PATH) not in selected,'SYSTEM_PS_HAS_ONLY_ITS_EXPLICIT_ROLE')
    pf.verify_pins(list(selected.values()))
    return pp,rp,cp,{'prior_systemps_'+str(i):selected[k] for i,k in enumerate(sorted(selected))}


def read_prior_upstream291_result(pin):
    """One exact saved compact RESULT; ordinary metadata remains at 16 MiB."""
    path=UPSTREAM291_OUTPUT/'RESULT.json'
    need(pin['path']==str(path) and pin['sha256']==UPSTREAM291_RESULT_SHA and
         type(pin['size_bytes']) is int and pin['size_bytes']==UPSTREAM291_RESULT_BYTES and
         0<pin['size_bytes']<RESULT_METADATA_BOUND,'EXACT_PRIOR_UPSTREAM291_RESULT')
    pf.stable_pin(path,expected=pin)
    pf.no_symlinks(path)
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        need(pf.identity(os.fstat(stream.fileno()))==pin['identity'],'PRIOR_UPSTREAM291_OPEN_IDENTITY')
        raw=stream.read(pin['size_bytes']+1)
        need(pf.identity(os.fstat(stream.fileno()))==pin['identity'],'PRIOR_UPSTREAM291_EOF_IDENTITY')
    need(len(raw)==pin['size_bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256'] and
         pf.identity(path.lstat())==pin['identity'],'PRIOR_UPSTREAM291_COMPLETE_CONTENT')
    return json.loads(raw)


def prior_upstream291_evidence():
    """Verify retained direct saved-read evidence without importing its Host."""
    pp,rp,cp=(pf.stable_pin(p) for p in (UPSTREAM291_CONTROL/'PLAN.json',UPSTREAM291_OUTPUT/'RESULT.json',UPSTREAM291_OUTPUT/'EXECUTION_CLAIM.json'))
    need((pp['sha256'],rp['sha256'],rp['size_bytes'],cp['sha256'])==
         (UPSTREAM291_PLAN_SHA,UPSTREAM291_RESULT_SHA,UPSTREAM291_RESULT_BYTES,UPSTREAM291_CLAIM_SHA),'EXACT_PRIOR_UPSTREAM291_RECORDS')
    old,claim=read_metadata(pp),read_metadata(cp)
    result=read_prior_upstream291_result(rp)
    need(same(result['plan_pin'],pp) and same(claim['plan_pin'],pp) and
         result['status']=='STOPPED_NO_RETRY' and result['completed_stages']==[] and
         result['scientific_readback'] is None and result['axial_output_pin'] is None and
         result['failure']=="RuntimeError('own-child wall cap reached')" and
         result['diagnostic_error'] is None and result['upstream291_diagnostic']['completed_upstream291_blocks']==34 and
         result['upstream291_diagnostic']['event_count']==782 and claim['no_retry'] is True,
         'PRIOR_UPSTREAM291_STOPPED_DIAGNOSTICS_NOT_SCIENCE')
    pinned={
        'VERIFICATION.json':'e7c83638b518fb3b1aabb97cb82b91f48e8e323587da1b6473e8dc014c3dad2b',
        'VERIFY_TOOLS.json':'1083b409247ed2210f65feeadc8915c297f3c1b3fd2360e86e4fd80207bbc90c',
        'SCIENCE_REVIEW.json':'c036941b5c15ff0f8ea6f1d50b84628285bad5b33f058c4236d4ab558529b892',
        'SCIENCE_REVIEW_TOOLS.json':'36d0e4cf18b8e55f31e47f912001b160196e7a5cf85f0bc4a2a9c385fd9265c3',
        'FINAL_INDEPENDENT_CHECK.json':'7a14787ec1e56871376a6d5d4c9b51c40f9138b0d4aa48b23469622fbd9946dc',
        'FINAL_CHECK_TOOLS.json':'919de5c7d6ff4ffce949d79ebd63e56cdf3bfe8d9d3d6b6c58c72f75caf31886',
        'RUN_TOOLS.json':'89e1e95974a57692d5036eabfc4e2ae7593a53b28356d8083ab2d7936d9fd2cb'}
    evidence={name:pf.stable_pin(UPSTREAM291_CONTROL/name) for name in pinned}
    need(all(evidence[name]['sha256']==sha for name,sha in pinned.items()),'EXACT_PRIOR_UPSTREAM291_CLOSED_EVIDENCE')
    reports={name:read_metadata(pin) for name,pin in evidence.items()}
    verification,science,final=(reports[n] for n in ('VERIFICATION.json','SCIENCE_REVIEW.json','FINAL_INDEPENDENT_CHECK.json'))
    need(verification['schema']=='A1B2A3_UPSTREAM291_COMPACT_SAVED_VERIFICATION_V1' and
         verification['status']=='PASS_SAVED_UPSTREAM291_EVIDENCE' and verification['execution_status']=='STOPPED_NO_RETRY' and
         all(verification[k] is True for k in ('full_saved_verification_performed','direct_original_verify_called',
             'original_module_globals_unchanged','generic_metadata_loader_unchanged','process_ban_before_project_imports')) and
         all(verification[k] is False for k in ('verifier_code_or_namespace_replaced','original_live_reader_changed',
             'native_started','retry_performed','scientific_acceptance')) and
         same(verification['plan_pin'],pp) and same(verification['result_pin'],rp) and
         verification['compact_diagnostic']['completed_upstream291_blocks']==34 and
         verification['compact_diagnostic']['event_count']==782,'PRIOR_UPSTREAM291_DIRECT_SAVED_VERIFICATION')
    need(science['schema']=='A1B2A3_UPSTREAM291_SCIENCE_REVIEW_V1' and
         science['status']=='PASS_INDEPENDENT_SAVED_SCIENCE_REVIEW' and science['readback_reparsed_equal'] is True and
         science['completed_inners']==34 and science['events']==782 and science['physics_qualified'] is False and
         science['scientific_readback_granted'] is False and science['execution_status']=='STOPPED_NO_RETRY' and
         same(science['input_pins'][rp['path']],rp),'PRIOR_UPSTREAM291_DIAGNOSTIC_REVIEW_CLOSURE')
    need(final['schema']=='A1B2A3_AXIAL_UPSTREAM291_FINAL_INDEPENDENT_CHECK_V1' and
         final['status']=='PASS_INDEPENDENT_EVIDENCE_AND_PRESERVATION_CHECK' and
         same(final['plan_pin'],pp) and same(final['result_pin'],rp) and
         same(final['verification_pin'],evidence['VERIFICATION.json']) and same(final['science_pin'],evidence['SCIENCE_REVIEW.json']) and
         final['scientific_acceptance'] is False and final['no_retry'] is True and final['original_cli_exit_code']==2 and
         final['earlier_two_failures_and_systemps_preserved'] is True and final['all_owned_process_groups_absent'] is True,
         'PRIOR_UPSTREAM291_PRESERVATION_CLOSURE')
    for name,exit_code in (('VERIFY_TOOLS.json',0),('SCIENCE_REVIEW_TOOLS.json',0),('FINAL_CHECK_TOOLS.json',0),('RUN_TOOLS.json',2)):
        tool=reports[name];actual=tool['actual_terminal_return']
        need(tool['observed_closed'] is True and type(tool['original_integer_exit_code']) is int and
             tool['original_integer_exit_code']==exit_code and type(actual['exit_code']) is int and
             actual['exit_code']==exit_code and actual.get('session_id') is None and
             same(tool['actual_tool_returns'][-1],actual),'PRIOR_UPSTREAM291_ACTUAL_CLOSED_'+name)
    vt=reports['VERIFY_TOOLS.json']
    need(vt['schema']=='A1B2A3_UPSTREAM291_VERIFY_TOOLS_V1' and vt['stdout_was_redirected'] is True and
         vt['actual_terminal_return']['output']=='' and vt['redirected_stdout_path']==str(UPSTREAM291_CONTROL/'VERIFICATION.json') and
         same(vt['redirected_stdout_pin'],evidence['VERIFICATION.json']),'PRIOR_UPSTREAM291_ACTUAL_REDIRECTED_VERIFICATION')
    st,ft,rt=(json.loads(reports[n]['actual_terminal_return']['output'].strip().splitlines()[-1]) for n in
              ('SCIENCE_REVIEW_TOOLS.json','FINAL_CHECK_TOOLS.json','RUN_TOOLS.json'))
    need(st['path']==evidence['SCIENCE_REVIEW.json']['path'] and st['sha256']==evidence['SCIENCE_REVIEW.json']['sha256'] and
         same(ft['report_pin'],evidence['FINAL_INDEPENDENT_CHECK.json']) and same(rt['result_pin'],rp) and
         rt['status']=='STOPPED_NO_RETRY' and rt['completed_stages']==[] and
         reports['RUN_TOOLS.json']['original_cli_exit_code']==2 and reports['RUN_TOOLS.json']['engineering_attempts']==1 and
         reports['RUN_TOOLS.json']['no_retry'] is True,'PRIOR_UPSTREAM291_ACTUAL_REPORT_LINKS')
    need(not os.path.lexists(UPSTREAM291_OUTPUT/'context/ax_current.xsm'),'PRIOR_UPSTREAM291_ORIGINAL_STOP_PRESERVED')
    roots=(UPSTREAM291_CONTROL,UPSTREAM291_OUTPUT,UPSTREAM291_RUNTIME)
    selected={p['path']:p for p in pf.full_pins(old)+pf.full_pins(result)+pf.full_pins(claim)+pf.full_pins(science)
              if any(Path(p['path'])==root or root in Path(p['path']).parents for root in roots)}
    # Keep canonical retained receipts; temporary historical execution copies
    # are not live imports of this successor. No pin is rewritten or replaced.
    for path in UPSTREAM291_CONTROL.rglob('*'):
        if path.is_file():selected[str(path)]=pf.stable_pin(path)
    selected.update({p['path']:p for p in [pp,rp,cp,*old['source_pins'].values(),*evidence.values()]})
    need(str(PS_PATH) not in selected,'SYSTEM_PS_HAS_ONLY_ITS_EXPLICIT_ROLE')
    pf.verify_pins(list(selected.values()))
    return pp,rp,cp,{'prior_upstream291_'+str(i):selected[k] for i,k in enumerate(sorted(selected))}


def read_prior_upstream288_result(pin):
    """One exact saved compact RESULT; ordinary metadata remains at 16 MiB."""
    path=UPSTREAM288_OUTPUT/'RESULT.json'
    need(pin['path']==str(path) and pin['sha256']==UPSTREAM288_RESULT_SHA and
         type(pin['size_bytes']) is int and pin['size_bytes']==UPSTREAM288_RESULT_BYTES and
         0<pin['size_bytes']<RESULT_METADATA_BOUND,'EXACT_PRIOR_UPSTREAM288_RESULT')
    pf.stable_pin(path,expected=pin)
    pf.no_symlinks(path)
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        need(pf.identity(os.fstat(stream.fileno()))==pin['identity'],'PRIOR_UPSTREAM288_OPEN_IDENTITY')
        raw=stream.read(pin['size_bytes']+1)
        need(pf.identity(os.fstat(stream.fileno()))==pin['identity'],'PRIOR_UPSTREAM288_EOF_IDENTITY')
    need(len(raw)==pin['size_bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256'] and
         pf.identity(path.lstat())==pin['identity'],'PRIOR_UPSTREAM288_COMPLETE_CONTENT')
    return json.loads(raw)


def read_prior_upstream288_science_archive(archive):
    """Read the one pinned complete science archive, with bounded inflation."""
    aq=archive['pin']
    need(aq['path']==str(UPSTREAM288_CONTROL/'SCIENCE_REVIEW.full.json.gz') and
         archive['gzip_single_member'] is True and type(archive['uncompressed_size_bytes']) is int and
         0<archive['uncompressed_size_bytes']<2**20,'PRIOR_UPSTREAM288_SCIENCE_ARCHIVE_SCOPE')
    pf.stable_pin(aq['path'],expected=aq)
    with os.fdopen(os.open(aq['path'],os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        need(pf.identity(os.fstat(stream.fileno()))==aq['identity'],'PRIOR_UPSTREAM288_SCIENCE_OPEN_IDENTITY')
        packed=stream.read(aq['size_bytes']+1)
        need(pf.identity(os.fstat(stream.fileno()))==aq['identity'],'PRIOR_UPSTREAM288_SCIENCE_EOF_IDENTITY')
    need(len(packed)==aq['size_bytes'] and hashlib.sha256(packed).hexdigest()==aq['sha256'] and
         pf.identity(Path(aq['path']).lstat())==aq['identity'],'PRIOR_UPSTREAM288_SCIENCE_ARCHIVE_BYTES')
    decoder=zlib.decompressobj(31);raw=decoder.decompress(packed,archive['uncompressed_size_bytes']+1)
    need(len(raw)==archive['uncompressed_size_bytes'] and decoder.eof and not decoder.unused_data and
         not decoder.unconsumed_tail and hashlib.sha256(raw).hexdigest()==archive['uncompressed_sha256'],
         'PRIOR_UPSTREAM288_SCIENCE_ARCHIVE_ROUNDTRIP')
    return json.loads(raw)


def prior_upstream288_evidence():
    """Verify retained direct saved-read evidence without importing its Host."""
    pp,rp,cp=(pf.stable_pin(p) for p in (UPSTREAM288_CONTROL/'PLAN.json',UPSTREAM288_OUTPUT/'RESULT.json',UPSTREAM288_OUTPUT/'EXECUTION_CLAIM.json'))
    need((pp['sha256'],rp['sha256'],rp['size_bytes'],cp['sha256'])==
         (UPSTREAM288_PLAN_SHA,UPSTREAM288_RESULT_SHA,UPSTREAM288_RESULT_BYTES,UPSTREAM288_CLAIM_SHA),'EXACT_PRIOR_UPSTREAM288_RECORDS')
    old,claim=read_metadata(pp),read_metadata(cp)
    result=read_prior_upstream288_result(rp)
    need(same(result['plan_pin'],pp) and same(claim['plan_pin'],pp) and
         result['status']=='STOPPED_NO_RETRY' and result['completed_stages']==[] and
         result['scientific_readback'] is None and result['axial_output_pin'] is None and
         result['failure']=="RuntimeError('own-child wall cap reached')" and
         result['diagnostic_error'] is None and result['upstream288_diagnostic']['completed_upstream288_blocks']==32 and
         result['upstream288_diagnostic']['event_count']==736 and claim['no_retry'] is True,
         'PRIOR_UPSTREAM288_STOPPED_DIAGNOSTICS_NOT_SCIENCE')
    pinned={'VERIFICATION.json': 'b014ba765ae78b9fade9202b4042cb11e61ba6291caee9a1505856745d34750f', 'VERIFY_TOOLS.json': '585d2ecfe5ed5df43d3f9636710485dda21d6f394d3c9cb89b742266feaddb8e', 'SCIENCE_REVIEW.json': '81ec7c95632be3329c2d0da2101fd613cdcb25eef0daa6298b47dace65b3ad75', 'SCIENCE_REVIEW_TOOLS.json': '11a6a24175d9cf1bd1eb62bd780496bf4d2ea432b3b372d7d677d8dde0202bc1', 'FINAL_INDEPENDENT_CHECK.json': 'fa82dea7092e26567cc3f538c10df92a0b2b92cfdf76339f51eb024a7c0803aa', 'FINAL_CHECK_TOOLS.json': 'aaf045174562a2e5b50ceb9d4aedf99a697654dfa7ba2db7070ac034535f3968', 'RUN_TOOLS.json': '2e59d1a1620d3a8390922fcf6881727743a252e316ecd6ac9729858cd24424c2'}
    evidence={name:pf.stable_pin(UPSTREAM288_CONTROL/name) for name in pinned}
    need(all(evidence[name]['sha256']==sha for name,sha in pinned.items()),'EXACT_PRIOR_UPSTREAM288_CLOSED_EVIDENCE')
    reports={name:read_metadata(pin) for name,pin in evidence.items()}
    verification,science,final=(reports[n] for n in ('VERIFICATION.json','SCIENCE_REVIEW.json','FINAL_INDEPENDENT_CHECK.json'))
    need(verification['schema']=='A1B2A3_UPSTREAM288_COMPACT_SAVED_VERIFICATION_V1' and
         verification['status']=='PASS_SAVED_UPSTREAM288_EVIDENCE' and verification['execution_status']=='STOPPED_NO_RETRY' and
         all(verification[k] is True for k in ('full_saved_verification_performed','direct_original_verify_called',
             'original_module_globals_unchanged','generic_metadata_loader_unchanged','process_ban_before_project_imports')) and
         all(verification[k] is False for k in ('verifier_code_or_namespace_replaced','original_live_reader_changed',
             'native_started','retry_performed','scientific_acceptance')) and
         same(verification['plan_pin'],pp) and same(verification['result_pin'],rp) and
         verification['compact_diagnostic']['completed_upstream288_blocks']==32 and
         verification['compact_diagnostic']['event_count']==736,'PRIOR_UPSTREAM288_DIRECT_SAVED_VERIFICATION')
    need(science['schema']=='A1B2A3_UPSTREAM288_SCIENCE_REVIEW_V1' and
         science['status']=='PASS_INDEPENDENT_SAVED_SCIENCE_REVIEW' and science['readback_reparsed_equal'] is True and
         science['completed_inners']==32 and science['events']==736 and science['physics_qualified'] is False and
         science['scientific_readback_granted'] is False and science['execution_status']=='STOPPED_NO_RETRY' and
         same(science['input_pins'][rp['path']],rp),'PRIOR_UPSTREAM288_DIAGNOSTIC_REVIEW_CLOSURE')
    need(final['schema']=='A1B2A3_AXIAL_UPSTREAM288_FINAL_INDEPENDENT_CHECK_V1' and
         final['status']=='PASS_INDEPENDENT_EVIDENCE_AND_PRESERVATION_CHECK' and
         same(final['plan_pin'],pp) and same(final['result_pin'],rp) and
         same(final['verification_pin'],evidence['VERIFICATION.json']) and same(final['science_pin'],evidence['SCIENCE_REVIEW.json']) and
         final['scientific_acceptance'] is False and final['no_retry'] is True and final['original_cli_exit_code']==2 and
         final['earlier_two_failures_systemps_and_upstream291_preserved'] is True and final['all_owned_process_groups_absent'] is True,
         'PRIOR_UPSTREAM288_PRESERVATION_CLOSURE')
    for name,exit_code in (('VERIFY_TOOLS.json',0),('SCIENCE_REVIEW_TOOLS.json',0),('FINAL_CHECK_TOOLS.json',0),('RUN_TOOLS.json',2)):
        tool=reports[name];actual=tool['actual_terminal_return']
        need(tool['observed_closed'] is True and type(tool['original_integer_exit_code']) is int and
             tool['original_integer_exit_code']==exit_code and type(actual['exit_code']) is int and
             actual['exit_code']==exit_code and actual.get('session_id') is None and
             same(tool['actual_tool_returns'][-1],actual),'PRIOR_UPSTREAM288_ACTUAL_CLOSED_'+name)
    vt=reports['VERIFY_TOOLS.json']
    need(vt['schema']=='A1B2A3_UPSTREAM288_VERIFY_TOOLS_V1' and vt['stdout_was_redirected'] is True and
         vt['actual_terminal_return']['output']=='' and
         same(vt['redirected_stdout_pin'],evidence['VERIFICATION.json']),'PRIOR_UPSTREAM288_ACTUAL_REDIRECTED_VERIFICATION')
    st,ft,rt=(json.loads(reports[n]['actual_terminal_return']['output'].strip().splitlines()[-1]) for n in
              ('SCIENCE_REVIEW_TOOLS.json','FINAL_CHECK_TOOLS.json','RUN_TOOLS.json'))
    need(st['path']==evidence['SCIENCE_REVIEW.json']['path'] and st['sha256']==evidence['SCIENCE_REVIEW.json']['sha256'] and
         same(ft['report_pin'],evidence['FINAL_INDEPENDENT_CHECK.json']) and same(rt['result_pin'],rp) and
         rt['status']=='STOPPED_NO_RETRY' and rt['completed_stages']==[] and
         reports['RUN_TOOLS.json']['original_cli_exit_code']==2 and reports['RUN_TOOLS.json']['engineering_attempts']==1 and
         reports['RUN_TOOLS.json']['no_retry'] is True,'PRIOR_UPSTREAM288_ACTUAL_REPORT_LINKS')
    need(not os.path.lexists(UPSTREAM288_OUTPUT/'context/ax_current.xsm'),'PRIOR_UPSTREAM288_ORIGINAL_STOP_PRESERVED')
    full_science=read_prior_upstream288_science_archive(science['full_report_archive'])
    need(set(science['full_report_omitted_fields'])=={'unobserved_intervals', 'exact_checks', 'individual_transfers', 'last_inner_check', 'permission_evidence', 'upstream_groups', 'limitations', 'disjoint_partitions', 'recovery_reader_pin', 'analysis_encoding', 'last_event', 'historical_systemps_exact_saved_result_recovery', 'focus', 'old_eleven_stream_nonclock_exact'},'PRIOR_UPSTREAM288_DECLARED_SUMMARY_FIELDS')
    need(set(full_science)-set(science)==set(science['full_report_omitted_fields']) and
         all(same(science[k],full_science[k]) for k in set(science)&set(full_science)),
         'PRIOR_UPSTREAM288_LOSSLESS_SCIENCE_PROJECTION')
    roots=(UPSTREAM288_CONTROL,UPSTREAM288_OUTPUT,UPSTREAM288_RUNTIME)
    selected={p['path']:p for p in pf.full_pins(old)+pf.full_pins(result)+pf.full_pins(claim)+pf.full_pins(science)+pf.full_pins(full_science)
              if any(Path(p['path'])==root or root in Path(p['path']).parents for root in roots)}
    # Keep canonical retained receipts; temporary historical execution copies
    # are not live imports of this successor. No pin is rewritten or replaced.
    for path in UPSTREAM288_CONTROL.rglob('*'):
        if path.is_file():selected[str(path)]=pf.stable_pin(path)
    selected.update({p['path']:p for p in [pp,rp,cp,*old['source_pins'].values(),*evidence.values()]})
    need(str(PS_PATH) not in selected,'SYSTEM_PS_HAS_ONLY_ITS_EXPLICIT_ROLE')
    # Large diagnostic trees are no longer live while selected pins are hashed.
    del result, full_science
    pf.verify_pins(list(selected.values()))
    return pp,rp,cp,{'prior_upstream288_'+str(i):selected[k] for i,k in enumerate(sorted(selected))}


def read_prior_upstream285_result(pin):
    """One exact saved compact RESULT; ordinary metadata remains at 16 MiB."""
    path=UPSTREAM285_OUTPUT/'RESULT.json'
    need(pin['path']==str(path) and pin['sha256']==UPSTREAM285_RESULT_SHA and
         type(pin['size_bytes']) is int and pin['size_bytes']==UPSTREAM285_RESULT_BYTES and
         0<pin['size_bytes']<RESULT_METADATA_BOUND,'EXACT_PRIOR_UPSTREAM285_RESULT')
    pf.stable_pin(path,expected=pin)
    pf.no_symlinks(path)
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        need(pf.identity(os.fstat(stream.fileno()))==pin['identity'],'PRIOR_UPSTREAM285_OPEN_IDENTITY')
        raw=stream.read(pin['size_bytes']+1)
        need(pf.identity(os.fstat(stream.fileno()))==pin['identity'],'PRIOR_UPSTREAM285_EOF_IDENTITY')
    need(len(raw)==pin['size_bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256'] and
         pf.identity(path.lstat())==pin['identity'],'PRIOR_UPSTREAM285_COMPLETE_CONTENT')
    return json.loads(raw)


def read_prior_upstream285_science_archive(archive):
    """Read the one pinned complete science archive, with bounded inflation."""
    aq=archive['pin']
    need(aq['path']==str(UPSTREAM285_CONTROL/'SCIENCE_REVIEW.full.json.gz') and
         archive['gzip_single_member'] is True and type(archive['uncompressed_size_bytes']) is int and
         0<archive['uncompressed_size_bytes']<2**20,'PRIOR_UPSTREAM285_SCIENCE_ARCHIVE_SCOPE')
    pf.stable_pin(aq['path'],expected=aq)
    with os.fdopen(os.open(aq['path'],os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        need(pf.identity(os.fstat(stream.fileno()))==aq['identity'],'PRIOR_UPSTREAM285_SCIENCE_OPEN_IDENTITY')
        packed=stream.read(aq['size_bytes']+1)
        need(pf.identity(os.fstat(stream.fileno()))==aq['identity'],'PRIOR_UPSTREAM285_SCIENCE_EOF_IDENTITY')
    need(len(packed)==aq['size_bytes'] and hashlib.sha256(packed).hexdigest()==aq['sha256'] and
         pf.identity(Path(aq['path']).lstat())==aq['identity'],'PRIOR_UPSTREAM285_SCIENCE_ARCHIVE_BYTES')
    decoder=zlib.decompressobj(31);raw=decoder.decompress(packed,archive['uncompressed_size_bytes']+1)
    need(len(raw)==archive['uncompressed_size_bytes'] and decoder.eof and not decoder.unused_data and
         not decoder.unconsumed_tail and hashlib.sha256(raw).hexdigest()==archive['uncompressed_sha256'],
         'PRIOR_UPSTREAM285_SCIENCE_ARCHIVE_ROUNDTRIP')
    return json.loads(raw)


def prior_upstream285_evidence():
    """Verify retained direct saved-read evidence without importing its Host."""
    pp,rp,cp=(pf.stable_pin(p) for p in (UPSTREAM285_CONTROL/'PLAN.json',UPSTREAM285_OUTPUT/'RESULT.json',UPSTREAM285_OUTPUT/'EXECUTION_CLAIM.json'))
    need((pp['sha256'],rp['sha256'],rp['size_bytes'],cp['sha256'])==
         (UPSTREAM285_PLAN_SHA,UPSTREAM285_RESULT_SHA,UPSTREAM285_RESULT_BYTES,UPSTREAM285_CLAIM_SHA),'EXACT_PRIOR_UPSTREAM285_RECORDS')
    old,claim=read_metadata(pp),read_metadata(cp)
    result=read_prior_upstream285_result(rp)
    need(same(result['plan_pin'],pp) and same(claim['plan_pin'],pp) and
         result['status']=='STOPPED_NO_RETRY' and result['completed_stages']==[] and
         result['scientific_readback'] is None and result['axial_output_pin'] is None and
         result['failure']=="RuntimeError('own-child wall cap reached')" and
         result['diagnostic_error'] is None and result['upstream285_diagnostic']['completed_upstream285_blocks']==28 and
         result['upstream285_diagnostic']['event_count']==644 and claim['no_retry'] is True,
         'PRIOR_UPSTREAM285_STOPPED_DIAGNOSTICS_NOT_SCIENCE')
    pinned={'VERIFICATION.json': 'b40b30abac085291cb5af4d1ef00bc1e66a95e6abaf4050f2d08d613366cb5ce', 'VERIFY_TOOLS.json': '15e5799aa8045e3ec14244a32da942597c0556b1e15bc0abfc93053d703ce73f', 'SCIENCE_REVIEW.json': '18d852958f5bb3eab7de04502254e78823e9f2dfba6d2edad0faf3ec6dbf1d30', 'SCIENCE_REVIEW_TOOLS.json': '2bc6ec1fa315a77d48f7d15f799e8215bb17b4cb79d894d572a4ed17c1f8c65a', 'FINAL_INDEPENDENT_CHECK.json': '2bd5df75f7a338eb64456ba6113458e06c297d23e3b65ed580869f925394c881', 'FINAL_CHECK_TOOLS.json': '826faf8d577ceec8a93b800945aa0e7f193a60b04635c36448e58c6aff2f5ce6', 'RUN_TOOLS.json': '4a4ddf51f52f11c3cc8bc39cde2a4353e5bb39111702a5a1ac6ea9b404dd6a8c'}
    evidence={name:pf.stable_pin(UPSTREAM285_CONTROL/name) for name in pinned}
    need(all(evidence[name]['sha256']==sha for name,sha in pinned.items()),'EXACT_PRIOR_UPSTREAM285_CLOSED_EVIDENCE')
    reports={name:read_metadata(pin) for name,pin in evidence.items()}
    verification,science,final=(reports[n] for n in ('VERIFICATION.json','SCIENCE_REVIEW.json','FINAL_INDEPENDENT_CHECK.json'))
    need(verification['schema']=='A1B2A3_UPSTREAM285_COMPACT_SAVED_VERIFICATION_V1' and
         verification['status']=='PASS_SAVED_UPSTREAM285_EVIDENCE' and verification['execution_status']=='STOPPED_NO_RETRY' and
         all(verification[k] is True for k in ('full_saved_verification_performed','direct_original_verify_called',
             'original_module_globals_unchanged','generic_metadata_loader_unchanged','process_ban_before_project_imports')) and
         all(verification[k] is False for k in ('verifier_code_or_namespace_replaced','original_live_reader_changed',
             'native_started','retry_performed','scientific_acceptance')) and
         same(verification['plan_pin'],pp) and same(verification['result_pin'],rp) and
         verification['compact_diagnostic']['completed_upstream285_blocks']==28 and
         verification['compact_diagnostic']['event_count']==644,'PRIOR_UPSTREAM285_DIRECT_SAVED_VERIFICATION')
    need(science['schema']=='A1B2A3_UPSTREAM285_SCIENCE_REVIEW_V1' and
         science['status']=='PASS_INDEPENDENT_SAVED_SCIENCE_REVIEW' and science['readback_reparsed_equal'] is True and
         science['completed_inners']==28 and science['events']==644 and science['physics_qualified'] is False and
         science['scientific_readback_granted'] is False and science['execution_status']=='STOPPED_NO_RETRY' and
         same(science['input_pins'][rp['path']],rp),'PRIOR_UPSTREAM285_DIAGNOSTIC_REVIEW_CLOSURE')
    need(final['schema']=='A1B2A3_AXIAL_UPSTREAM285_FINAL_INDEPENDENT_CHECK_V1' and
         final['status']=='PASS_INDEPENDENT_EVIDENCE_AND_PRESERVATION_CHECK' and
         same(final['plan_pin'],pp) and same(final['result_pin'],rp) and
         same(final['verification_pin'],evidence['VERIFICATION.json']) and same(final['science_pin'],evidence['SCIENCE_REVIEW.json']) and
         final['scientific_acceptance'] is False and final['no_retry'] is True and final['original_cli_exit_code']==2 and
         final['earlier_two_failures_systemps_upstream291_and_upstream288_preserved'] is True and final['all_owned_process_groups_absent'] is True,
         'PRIOR_UPSTREAM285_PRESERVATION_CLOSURE')
    for name,exit_code in (('VERIFY_TOOLS.json',0),('SCIENCE_REVIEW_TOOLS.json',0),('FINAL_CHECK_TOOLS.json',0),('RUN_TOOLS.json',2)):
        tool=reports[name];actual=tool['actual_terminal_return']
        need(tool['observed_closed'] is True and type(tool['original_integer_exit_code']) is int and
             tool['original_integer_exit_code']==exit_code and type(actual['exit_code']) is int and
             actual['exit_code']==exit_code and actual.get('session_id') is None and
             same(tool['actual_tool_returns'][-1],actual),'PRIOR_UPSTREAM285_ACTUAL_CLOSED_'+name)
    vt=reports['VERIFY_TOOLS.json']
    need(vt['schema']=='A1B2A3_AXIAL_UPSTREAM285_VERIFY_TOOLS_V1' and vt['stdout_was_redirected'] is True and
         vt['actual_terminal_return']['output']=='' and
         same(vt['redirected_stdout_pin'],evidence['VERIFICATION.json']),'PRIOR_UPSTREAM285_ACTUAL_REDIRECTED_VERIFICATION')
    st,ft,rt=(json.loads(reports[n]['actual_terminal_return']['output'].strip().splitlines()[-1]) for n in
              ('SCIENCE_REVIEW_TOOLS.json','FINAL_CHECK_TOOLS.json','RUN_TOOLS.json'))
    need(st['path']==evidence['SCIENCE_REVIEW.json']['path'] and st['sha256']==evidence['SCIENCE_REVIEW.json']['sha256'] and
         same(ft['report_pin'],evidence['FINAL_INDEPENDENT_CHECK.json']) and same(rt['result_pin'],rp) and
         rt['status']=='STOPPED_NO_RETRY' and rt['completed_stages']==[] and
         reports['RUN_TOOLS.json']['original_cli_exit_code']==2 and reports['RUN_TOOLS.json']['engineering_attempts']==1 and
         reports['RUN_TOOLS.json']['no_retry'] is True,'PRIOR_UPSTREAM285_ACTUAL_REPORT_LINKS')
    need(not os.path.lexists(UPSTREAM285_OUTPUT/'context/ax_current.xsm'),'PRIOR_UPSTREAM285_ORIGINAL_STOP_PRESERVED')
    full_science=read_prior_upstream285_science_archive(science['full_report_archive'])
    need(set(science['full_report_omitted_fields'])=={'unobserved_intervals', 'exact_checks', 'individual_transfers', 'last_inner_check', 'permission_evidence', 'upstream_groups', 'limitations', 'disjoint_partitions', 'recovery_reader_pin', 'analysis_encoding', 'last_event', 'historical_systemps_exact_saved_result_recovery', 'focus', 'old_twelve_stream_nonclock_exact'},'PRIOR_UPSTREAM285_DECLARED_SUMMARY_FIELDS')
    need(set(full_science)-set(science)==set(science['full_report_omitted_fields']) and
         all(same(science[k],full_science[k]) for k in set(science)&set(full_science)),
         'PRIOR_UPSTREAM285_LOSSLESS_SCIENCE_PROJECTION')
    roots=(UPSTREAM285_CONTROL,UPSTREAM285_OUTPUT,UPSTREAM285_RUNTIME)
    selected={p['path']:p for p in pf.full_pins(old)+pf.full_pins(result)+pf.full_pins(claim)+pf.full_pins(science)+pf.full_pins(full_science)
              if any(Path(p['path'])==root or root in Path(p['path']).parents for root in roots)}
    # Keep canonical retained receipts; temporary historical execution copies
    # are not live imports of this successor. No pin is rewritten or replaced.
    for path in UPSTREAM285_CONTROL.rglob('*'):
        if path.is_file():selected[str(path)]=pf.stable_pin(path)
    selected.update({p['path']:p for p in [pp,rp,cp,*old['source_pins'].values(),*evidence.values()]})
    need(str(PS_PATH) not in selected,'SYSTEM_PS_HAS_ONLY_ITS_EXPLICIT_ROLE')
    # Large diagnostic trees are no longer live while selected pins are hashed.
    del result, full_science
    pf.verify_pins(list(selected.values()))
    return pp,rp,cp,{'prior_upstream285_'+str(i):selected[k] for i,k in enumerate(sorted(selected))}


def read_prior_upstream282_result(pin):
    """One exact saved compact RESULT; ordinary metadata remains at 16 MiB."""
    path=UPSTREAM282_OUTPUT/'RESULT.json'
    need(pin['path']==str(path) and pin['sha256']==UPSTREAM282_RESULT_SHA and
         type(pin['size_bytes']) is int and pin['size_bytes']==UPSTREAM282_RESULT_BYTES and
         0<pin['size_bytes']<RESULT_METADATA_BOUND,'EXACT_PRIOR_UPSTREAM282_RESULT')
    pf.stable_pin(path,expected=pin)
    pf.no_symlinks(path)
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        need(pf.identity(os.fstat(stream.fileno()))==pin['identity'],'PRIOR_UPSTREAM282_OPEN_IDENTITY')
        raw=stream.read(pin['size_bytes']+1)
        need(pf.identity(os.fstat(stream.fileno()))==pin['identity'],'PRIOR_UPSTREAM282_EOF_IDENTITY')
    need(len(raw)==pin['size_bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256'] and
         pf.identity(path.lstat())==pin['identity'],'PRIOR_UPSTREAM282_COMPLETE_CONTENT')
    return json.loads(raw)


def read_prior_upstream282_science_archive(archive):
    """Read the one pinned complete science archive, with bounded inflation."""
    aq=archive['pin']
    need(aq['path']==str(UPSTREAM282_CONTROL/'SCIENCE_REVIEW.full.json.gz') and
         archive['gzip_single_member'] is True and type(archive['uncompressed_size_bytes']) is int and
         0<archive['uncompressed_size_bytes']<2**20,'PRIOR_UPSTREAM282_SCIENCE_ARCHIVE_SCOPE')
    pf.stable_pin(aq['path'],expected=aq)
    with os.fdopen(os.open(aq['path'],os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        need(pf.identity(os.fstat(stream.fileno()))==aq['identity'],'PRIOR_UPSTREAM282_SCIENCE_OPEN_IDENTITY')
        packed=stream.read(aq['size_bytes']+1)
        need(pf.identity(os.fstat(stream.fileno()))==aq['identity'],'PRIOR_UPSTREAM282_SCIENCE_EOF_IDENTITY')
    need(len(packed)==aq['size_bytes'] and hashlib.sha256(packed).hexdigest()==aq['sha256'] and
         pf.identity(Path(aq['path']).lstat())==aq['identity'],'PRIOR_UPSTREAM282_SCIENCE_ARCHIVE_BYTES')
    decoder=zlib.decompressobj(31);raw=decoder.decompress(packed,archive['uncompressed_size_bytes']+1)
    need(len(raw)==archive['uncompressed_size_bytes'] and decoder.eof and not decoder.unused_data and
         not decoder.unconsumed_tail and hashlib.sha256(raw).hexdigest()==archive['uncompressed_sha256'],
         'PRIOR_UPSTREAM282_SCIENCE_ARCHIVE_ROUNDTRIP')
    return json.loads(raw)


def prior_upstream282_evidence():
    """Verify retained direct saved-read evidence without importing its Host."""
    pp,rp,cp=(pf.stable_pin(p) for p in (UPSTREAM282_CONTROL/'PLAN.json',UPSTREAM282_OUTPUT/'RESULT.json',UPSTREAM282_OUTPUT/'EXECUTION_CLAIM.json'))
    need((pp['sha256'],rp['sha256'],rp['size_bytes'],cp['sha256'])==
         (UPSTREAM282_PLAN_SHA,UPSTREAM282_RESULT_SHA,UPSTREAM282_RESULT_BYTES,UPSTREAM282_CLAIM_SHA),'EXACT_PRIOR_UPSTREAM282_RECORDS')
    old,claim=read_metadata(pp),read_metadata(cp)
    result=read_prior_upstream282_result(rp)
    need(same(result['plan_pin'],pp) and same(claim['plan_pin'],pp) and
         result['status']=='STOPPED_NO_RETRY' and result['completed_stages']==[] and
         result['scientific_readback'] is None and result['axial_output_pin'] is None and
         result['failure']=="RuntimeError('own-child wall cap reached')" and
         result['diagnostic_error'] is None and result['upstream282_diagnostic']['completed_upstream282_blocks']==31 and
         result['upstream282_diagnostic']['event_count']==713 and claim['no_retry'] is True,
         'PRIOR_UPSTREAM282_STOPPED_DIAGNOSTICS_NOT_SCIENCE')
    pinned={'VERIFICATION.json': '4a42f4a867296999794c6f24153fb6a508b7da3573f6738bdd893416f5513763', 'VERIFY_TOOLS.json': '0d15e2136c2e4eaad344b4cf0af5d61090ac8bad56c9645b6aae8ec4f970ced2', 'SCIENCE_REVIEW.json': 'da969aff360f76d988d52b8089aa5eb848b3ae166cf1ae378745ff394e45f3ac', 'SCIENCE_REVIEW_TOOLS.json': 'a58eefe2ceb59235d132d75cdbf80515756d4b85a1ebe9b24bfe0f1e72356446', 'FINAL_INDEPENDENT_CHECK.json': 'd12c3d876844b6e313551b453bc82b80248edd4780c374f9dc0ecb017b15f129', 'FINAL_INDEPENDENT_CHECK_TOOLS.json': 'ec13c91629b719a6916fb025771bf286a6c30bb431fddd0f0c334dd223761e9d', 'RUN_TOOLS.json': '27142d987d96e298d932f37b2633c44975b7fc91359da7b0dc1eb4e81d574ba5', 'VERIFY_INITIAL_FAILURE_TOOLS.json': '30d1f170318a218c93077db2d25d75695bd1d7ad8ba6053cd0bc36419578bf46', 'VERIFY_MALLOC_FAILURE_TOOLS.json': '5c815e6d8735366c0b63daa244940e03123b9dd4ff3090dbd93f29db951e8653'}
    evidence={name:pf.stable_pin(UPSTREAM282_CONTROL/name) for name in pinned}
    need(all(evidence[name]['sha256']==sha for name,sha in pinned.items()),'EXACT_PRIOR_UPSTREAM282_CLOSED_EVIDENCE')
    reports={name:read_metadata(pin) for name,pin in evidence.items()}
    verification,science,final=(reports[n] for n in ('VERIFICATION.json','SCIENCE_REVIEW.json','FINAL_INDEPENDENT_CHECK.json'))
    need(verification['schema']=='A1B2A3_UPSTREAM282_COMPACT_SAVED_VERIFICATION_V1' and
         verification['status']=='PASS_SAVED_UPSTREAM282_EVIDENCE' and verification['execution_status']=='STOPPED_NO_RETRY' and
         all(verification[k] is True for k in ('full_saved_verification_performed','direct_original_verify_called',
             'original_module_globals_unchanged','generic_metadata_loader_unchanged','process_ban_before_project_imports','original_function_objects_code_and_namespaces_unchanged','wrapper_duplicate_plan_bindings_deferred')) and
         all(verification[k] is False for k in ('verifier_code_or_namespace_replaced','original_live_reader_changed',
             'native_started','retry_performed','scientific_acceptance')) and
         same(verification['plan_pin'],pp) and same(verification['result_pin'],rp) and
         verification['compact_diagnostic']['completed_upstream282_blocks']==31 and
         verification['compact_diagnostic']['event_count']==713,'PRIOR_UPSTREAM282_DIRECT_SAVED_VERIFICATION')
    need(science['schema']=='A1B2A3_UPSTREAM282_SCIENCE_REVIEW_V1' and
         science['status']=='PASS_INDEPENDENT_SAVED_SCIENCE_REVIEW' and science['readback_reparsed_equal'] is True and
         science['completed_inners']==31 and science['events']==713 and science['physics_qualified'] is False and
         science['scientific_readback_granted'] is False and science['execution_status']=='STOPPED_NO_RETRY' and
         same(science['input_pins'][rp['path']],rp),'PRIOR_UPSTREAM282_DIAGNOSTIC_REVIEW_CLOSURE')
    need(final['schema']=='A1B2A3_AXIAL_UPSTREAM282_FINAL_INDEPENDENT_CHECK_V1' and
         final['status']=='PASS_INDEPENDENT_EVIDENCE_AND_PRESERVATION_CHECK' and
         same(final['plan_pin'],pp) and same(final['result_pin'],rp) and
         same(final['verification_pin'],evidence['VERIFICATION.json']) and same(final['science_pin'],evidence['SCIENCE_REVIEW.json']) and
         final['scientific_acceptance'] is False and final['no_retry'] is True and final['original_cli_exit_code']==2 and
         final['earlier_two_failures_systemps_upstream291_and_upstream288_preserved'] is True and final['all_owned_process_groups_absent'] is True,
         'PRIOR_UPSTREAM282_PRESERVATION_CLOSURE')
    for name,exit_code in (('VERIFY_TOOLS.json',0),('SCIENCE_REVIEW_TOOLS.json',0),('FINAL_INDEPENDENT_CHECK_TOOLS.json',0),('RUN_TOOLS.json',2),('VERIFY_INITIAL_FAILURE_TOOLS.json',1),('VERIFY_MALLOC_FAILURE_TOOLS.json',1)):
        tool=reports[name];actual=tool['actual_terminal_return']
        need(tool['observed_closed'] is True and type(tool['original_integer_exit_code']) is int and
             tool['original_integer_exit_code']==exit_code and type(actual['exit_code']) is int and
             actual['exit_code']==exit_code and actual.get('session_id') is None and
             same(tool['actual_tool_returns'][-1],actual),'PRIOR_UPSTREAM282_ACTUAL_CLOSED_'+name)
    vt=reports['VERIFY_TOOLS.json']
    need(vt['schema']=='A1B2A3_AXIAL_UPSTREAM282_VERIFY_TOOLS_V1' and vt['readonly_check_after_two_retained_failures'] is True and
         vt['actual_terminal_return']['output']=='' and
         same(vt['redirected_stdout_pin'],evidence['VERIFICATION.json']),'PRIOR_UPSTREAM282_ACTUAL_REDIRECTED_VERIFICATION')
    st,ft,rt=(json.loads(reports[n]['actual_terminal_return']['output'].strip().splitlines()[-1]) for n in
              ('SCIENCE_REVIEW_TOOLS.json','FINAL_INDEPENDENT_CHECK_TOOLS.json','RUN_TOOLS.json'))
    need(st['path']==evidence['SCIENCE_REVIEW.json']['path'] and st['sha256']==evidence['SCIENCE_REVIEW.json']['sha256'] and
         same(ft['report_pin'],evidence['FINAL_INDEPENDENT_CHECK.json']) and same(rt['result_pin'],rp) and
         rt['status']=='STOPPED_NO_RETRY' and rt['completed_stages']==[] and
         reports['RUN_TOOLS.json']['original_cli_exit_code']==2 and reports['RUN_TOOLS.json']['engineering_attempts']==1 and
         reports['RUN_TOOLS.json']['no_retry'] is True,'PRIOR_UPSTREAM282_ACTUAL_REPORT_LINKS')
    lean=pf.stable_pin(UPSTREAM282_CONTROL/'VERIFY_SAVED_LEAN.py')
    need(lean['sha256']=='8639a65627384f9805d34acd6e9e0658ace6329a7bd6cd632d230c5c4c8fe7fb' and
         same(verification['verifier_helper_pin'],lean) and same(final['successful_verifier_helper_pin'],lean) and
         final['readonly_verification_failures_preserved']==2 and final['prior_upstream285_preserved'] is True,
         'PRIOR_UPSTREAM282_LEAN_AND_TWO_FAILURES')
    for name,empty in (('VERIFY_INITIAL_FAILURE_TOOLS.json','VERIFICATION_INITIAL_EMPTY.json'),
                       ('VERIFY_MALLOC_FAILURE_TOOLS.json','VERIFICATION_MALLOC_EMPTY.json')):
        failed=reports[name];ep=pf.stable_pin(UPSTREAM282_CONTROL/empty)
        need(failed['schema']=='A1B2A3_AXIAL_UPSTREAM282_'+name.removesuffix('.json')+'_V1' and
             failed['native_started'] is False and failed['engineering_attempts']==1 and ep['size_bytes']==0 and
             same(failed['retained_empty_stdout_pin'],ep) and
             failed['original_helper_pin']['sha256']=='937f38bf3c89faa644fe721ce041e0284be82dc4229b5ee1473ffda98c5aa7d3' and
             'Host elapsed/RSS cap exceeded' in failed['complete_stderr'],
             'PRIOR_UPSTREAM282_READONLY_FAILURE_PRESERVED')
    need(not os.path.lexists(UPSTREAM282_OUTPUT/'context/ax_current.xsm'),'PRIOR_UPSTREAM282_ORIGINAL_STOP_PRESERVED')
    full_science=read_prior_upstream282_science_archive(science['full_report_archive'])
    need(set(science['full_report_omitted_fields'])=={'unobserved_intervals', 'exact_checks', 'individual_transfers', 'last_inner_check', 'permission_evidence', 'upstream_groups', 'limitations', 'disjoint_partitions', 'recovery_reader_pin', 'analysis_encoding', 'last_event', 'historical_systemps_exact_saved_result_recovery', 'focus', 'old_thirteen_stream_nonclock_exact'},'PRIOR_UPSTREAM282_DECLARED_SUMMARY_FIELDS')
    need(set(full_science)-set(science)==set(science['full_report_omitted_fields']) and
         all(same(science[k],full_science[k]) for k in set(science)&set(full_science)),
         'PRIOR_UPSTREAM282_LOSSLESS_SCIENCE_PROJECTION')
    roots=(UPSTREAM282_CONTROL,UPSTREAM282_OUTPUT,UPSTREAM282_RUNTIME)
    selected={p['path']:p for p in pf.full_pins(old)+pf.full_pins(result)+pf.full_pins(claim)+pf.full_pins(science)+pf.full_pins(full_science)
              if any(Path(p['path'])==root or root in Path(p['path']).parents for root in roots)}
    # Keep canonical retained receipts; temporary historical execution copies
    # are not live imports of this successor. No pin is rewritten or replaced.
    for path in UPSTREAM282_CONTROL.rglob('*'):
        if path.is_file():selected[str(path)]=pf.stable_pin(path)
    selected.update({p['path']:p for p in [pp,rp,cp,*old['source_pins'].values(),*evidence.values()]})
    need(str(PS_PATH) not in selected,'SYSTEM_PS_HAS_ONLY_ITS_EXPLICIT_ROLE')
    # Large diagnostic trees are no longer live while selected pins are hashed.
    del result, full_science
    pf.verify_pins(list(selected.values()))
    return pp,rp,cp,{'prior_upstream282_'+str(i):selected[k] for i,k in enumerate(sorted(selected))}


def read_prior_upstream279_result(pin):
    """Only this exact predecessor RESULT may use the strict 32 MiB reader."""
    path=UPSTREAM279_OUTPUT/'RESULT.json'
    need(pin['path']==str(path) and pin['sha256']==UPSTREAM279_RESULT_SHA and
         type(pin['size_bytes']) is int and pin['size_bytes']==UPSTREAM279_RESULT_BYTES and
         0<pin['size_bytes']<RESULT_METADATA_BOUND,'EXACT_PRIOR_UPSTREAM279_RESULT')
    pf.stable_pin(path,expected=pin)
    pf.no_symlinks(path)
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        need(pf.identity(os.fstat(stream.fileno()))==pin['identity'],'PRIOR_UPSTREAM279_OPEN_IDENTITY')
        raw=stream.read(pin['size_bytes']+1)
        need(pf.identity(os.fstat(stream.fileno()))==pin['identity'],'PRIOR_UPSTREAM279_EOF_IDENTITY')
    need(len(raw)==pin['size_bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256'] and
         pf.identity(path.lstat())==pin['identity'],'PRIOR_UPSTREAM279_COMPLETE_CONTENT')
    return json.loads(raw)


def prior279_archive(pin, kind, expected_raw=None):
    """Bounded decoding of retained evidence; never execute archived code."""
    pf.stable_pin(pin['path'],expected=pin)
    need(0<pin['size_bytes']<2**20,'PRIOR279_SMALL_ARCHIVE')
    with os.fdopen(os.open(pin['path'],os.O_RDONLY|os.O_NOFOLLOW),'rb') as stream:
        need(pf.identity(os.fstat(stream.fileno()))==pin['identity'],'PRIOR279_ARCHIVE_OPEN')
        packed=stream.read(pin['size_bytes']+1)
        need(pf.identity(os.fstat(stream.fileno()))==pin['identity'],'PRIOR279_ARCHIVE_EOF')
    need(len(packed)==pin['size_bytes'] and hashlib.sha256(packed).hexdigest()==pin['sha256'] and
         pf.identity(Path(pin['path']).lstat())==pin['identity'],'PRIOR279_ARCHIVE_BYTES')
    if kind=='xz':
        # Historical preset-9 archives need a 64 MiB dictionary plus decoder state.
        decoder=lzma.LZMADecompressor(memlimit=96*2**20)
        raw=decoder.decompress(packed,max_length=2**20)
        need(decoder.eof and not decoder.unused_data,'PRIOR279_XZ_SINGLE_MEMBER')
    elif kind=='gzip':
        decoder=zlib.decompressobj(31);raw=decoder.decompress(packed,2**20)
        need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,'PRIOR279_GZIP_SINGLE_MEMBER')
    else:
        header,payload=packed.split(b'\n',1);header=json.loads(header)
        need(kind=='zdict' and header['schema']=='SPOT_EXACT_DEFLATE_TOOLS_V1' and
             header['window_bits']==-15,'PRIOR279_ZDICT_SCHEMA')
        allowed=[('validation/axial_material/a1b2a3_upstream279_saved_recovery.py',
                  '53f8bed3dea6de4917d380b76905533f21fe15020dc42e3ceea87f18296cd00a','raw'),
                 ('validation/artifacts/a1b2a3-upstream279-saved-recovery-20261024/BASELINE.source.py.gz',
                  '54b9b5985cad405ff2bea6d45dd418d78b399a69bfc07c6b00c400ef2d4f1376','gzip')]
        need(header['dictionary_sources']==[list(row) for row in allowed],'PRIOR279_DICTIONARY_SOURCES')
        parts=[]
        for relative,sha,mode in allowed:
            source=ROOT/relative;sp=pf.stable_pin(source)
            need(sp['sha256']==sha and sp['size_bytes']<65536,'PRIOR279_DICTIONARY_PIN')
            data=source.read_bytes();pf.stable_pin(source,expected=sp)
            if mode=='gzip':
                decoder=zlib.decompressobj(31);data=decoder.decompress(data,65536)
                need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,'PRIOR279_DICTIONARY_GZIP')
            parts.append(data.decode('utf-8'))
        dictionary=json.dumps(''.join(parts),ensure_ascii=True,separators=(',',':')).encode()[-32768:]
        need(hashlib.sha256(dictionary).hexdigest()==header['dictionary_sha256'],'PRIOR279_DICTIONARY_SHA')
        decoder=zlib.decompressobj(-15,zdict=dictionary);raw=decoder.decompress(payload,2**20)
        need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail and
             len(raw)==header['uncompressed_bytes'] and hashlib.sha256(raw).hexdigest()==header['uncompressed_sha256'],
             'PRIOR279_TOOLS_EXACT_INFLATION')
    need(len(raw)<2**20,'PRIOR279_INFLATION_BOUND')
    if expected_raw is not None:
        need((len(raw),hashlib.sha256(raw).hexdigest())==expected_raw,'PRIOR279_UNCOMPRESSED_PIN')
    return json.loads(raw)


def prior_upstream279_evidence():
    """The original failed verifier remains failed; bind its later full repair."""
    pp,rp,cp=(pf.stable_pin(p) for p in (UPSTREAM279_CONTROL/'PLAN.json',UPSTREAM279_OUTPUT/'RESULT.json',UPSTREAM279_OUTPUT/'EXECUTION_CLAIM.json'))
    need((pp['sha256'],rp['sha256'],rp['size_bytes'],cp['sha256'])==
         (UPSTREAM279_PLAN_SHA,UPSTREAM279_RESULT_SHA,UPSTREAM279_RESULT_BYTES,UPSTREAM279_CLAIM_SHA),'EXACT_PRIOR_UPSTREAM279_RECORDS')
    old,claim=read_metadata(pp),read_metadata(cp)
    result=read_prior_upstream279_result(rp)
    need(same(result['plan_pin'],pp) and same(claim['plan_pin'],pp) and
         result['status']=='STOPPED_NO_RETRY' and result['completed_stages']==[] and
         result['scientific_readback'] is None and result['axial_output_pin'] is None and
         result['failure']=="RuntimeError('own-child wall cap reached')" and result['diagnostic_error'] is None and
         result['upstream279_diagnostic']['completed_upstream279_blocks']==30 and
         result['upstream279_diagnostic']['event_count']==690 and claim['no_retry'] is True,
         'PRIOR279_STOPPED_NOT_SCIENCE')
    old_hashes={'SCIENCE_REVIEW.json':'49ed6ea121049bb0753c4ae12983f90533d29525c3fd9db6f69dddef6127272b',
        'SCIENCE_REVIEW_TOOLS.json':'d9fb9490fe3e53f6a5667a7115c3eff05baa9faf7bae7ea2da919a90089782f0',
        'RUN_TOOLS.json':'394ef84b3c94a4126ea0328cbd9954b63a89f1d3606c8d1bd81f470ce705c818',
        'PRESERVATION_CLOSURE.json':'bedf5d0e1efd924d326896201f6f2b5196e367027742db4528ca934ddc91f47b',
        'PRESERVATION_CLOSURE_TOOLS.json':'e1f6ae9aebb9f1162c8edc9b8d3acb87015790a275a4bc456f6a4b8222f5d14f'}
    repair_hashes={'MANIFEST.json':'296cc8f9fbe0f61a0e95c793577cb2ee6cd5adda8864282db0ed5b28ba1589e0',
        'VERIFICATION.json':'6824bd2551484860777a14c8d70dc7fa68744485deefd1d5c6a902a37f127c43',
        'VERIFY_TOOLS.json.xz':'214f45ed05447603e260ea7275154e816564df5b0bdcd50164b8c011ee941ff5',
        'FINAL_CLOSURE.json.xz':'d216c107bb65ad42a2c9fb8b460d13441838a23f277daccdc882a95cc999bf04',
        'FINAL_CLOSURE_TOOLS.zdict':'797f3aaf202e62b5b72b56db77163baab183ff8768446e72a7207d441ea160cb'}
    evidence={};reports={}
    for root,expected in ((UPSTREAM279_CONTROL,old_hashes),(SAVED279_CONTROL,repair_hashes)):
        for name,sha in expected.items():
            p=pf.stable_pin(root/name);need(p['sha256']==sha,'EXACT_PRIOR279_CLOSED_EVIDENCE')
            evidence[str(root/name)]=p
            reports[name]=prior279_archive(p,Path(name).suffix[1:]) if name.endswith(('.xz','.zdict')) else read_metadata(p)
    verification,manifest,science,final=(reports[k] for k in ('VERIFICATION.json','MANIFEST.json','SCIENCE_REVIEW.json','FINAL_CLOSURE.json.xz'))
    vp=evidence[str(SAVED279_CONTROL/'VERIFICATION.json')]
    need(verification['schema']=='A1B2A3_UPSTREAM279_SAVED_RECOVERY_VERIFICATION_V2' and
         verification['status']=='PASS_REPAIRED_FULL_SAVED_VERIFICATION' and
         all(verification[k] is True for k in ('full_saved_verification_performed','original_functions_code_globals_unchanged',
             'original_reader_functions_unchanged','derived_parser_used','original_roots_and_reserves_retained','process_ban_before_project_imports')) and
         all(verification[k] is False for k in ('direct_original_verify_called','native_started','retry_performed','scientific_acceptance')) and
         verification['prohibited_process_events']==[] and verification['elapsed_seconds']<300 and verification['peak_rss_bytes']<512*2**20 and
         same(verification['plan_pin'],pp) and same(verification['result_pin'],rp) and
         same(verification['manifest_pin'],evidence[str(SAVED279_CONTROL/'MANIFEST.json')]) and
         verification['execution_status']=='STOPPED_NO_RETRY' and verification['completed_stages']==[] and
         verification['ast_derivation']['reverse_derivation_ast_exact'] is True and
         verification['ast_derivation']['diagnostic_dead_after_comparison'] is True and
         verification['reader_derivation']['all_reverse_ast_exact'] is True and verification['reader_derivation']['transformed_layers']==14,
         'PRIOR279_REPAIRED_FULL_VERIFICATION')
    need(manifest['ready'] is True and same(manifest['plan_pin'],pp) and same(manifest['result_pin'],rp) and
         same(manifest['old_source_pins'],old['source_pins']) and
         manifest['canonical_reader_pin']['sha256']==LIVENESS_FACTORY_SHA and
         manifest['canonical_driver_pin']['sha256']=='53f8bed3dea6de4917d380b76905533f21fe15020dc42e3ceea87f18296cd00a',
         'PRIOR279_REPAIR_SOURCE_DERIVATION')
    for role in ('reader','driver'):
        a,b=(manifest[k+'_'+role+'_pin'] for k in ('canonical','execution'))
        need(a['sha256']==b['sha256'] and a['size_bytes']==b['size_bytes'],'PRIOR279_TRUE_EXECUTION_COPY')
        pf.verify_pins([a,b])
    tool=reports['VERIFY_TOOLS.json.xz'];terminal=tool['polls'][-1]
    need(tool['schema']=='SAVED_RECOVERY_VERIFY_TOOLS_V1' and tool['terminal_exit_code']==0 and
         type(terminal['exit_code']) is int and terminal['exit_code']==0 and terminal.get('session_id') is None and
         terminal['output']=='' and tool['native_started'] is False and same(tool['report_pin'],vp),
         'PRIOR279_ACTUAL_REPAIRED_VERIFY_EXIT_ZERO')
    need(final['status']=='PASS_SAVED_RECOVERY_AND_RETENTION' and final['full_saved_verification_passed'] is True and
         final['direct_original_verify_called'] is False and final['scientific_acceptance'] is False and
         final['original_failure_records_preserved'] is True and final['two_repair_failures_exactly_reconstructed'] is True and
         final['saved_verification_sha256']==vp['sha256'],'PRIOR279_REPAIRED_RETENTION')
    ft=reports['FINAL_CLOSURE_TOOLS.zdict'];end=ft['terminal']
    need(type(end['exit_code']) is int and end['exit_code']==0 and end.get('session_id') is None and
         ft['native_started'] is False,'PRIOR279_ACTUAL_RETENTION_EXIT_ZERO')
    body=json.loads(end['output'])
    need(body['status']==final['status'] and body['native_started'] is False and
         same(body['closure_pin'],evidence[str(SAVED279_CONTROL/'FINAL_CLOSURE.json.xz')]),
         'PRIOR279_ACTUAL_RETENTION_REPORT')
    retained=reports['PRESERVATION_CLOSURE.json']
    need(retained['status']=='PASS_RETENTION_AND_SHORT_RUN_INTEGRITY' and
         retained['original_host_saved_verification_passed'] is False and retained['final_full_acceptance'] is False and
         len(retained['readonly_verification_failures'])==3,'PRIOR279_ORIGINAL_FAILURES_NOT_RELABELED')
    need(science['status']=='PASS_INDEPENDENT_SAVED_SCIENCE_REVIEW' and same(science['result_pin'],rp) and
         science['readback_reparsed_equal'] is True and science['completed_inners']==30 and science['events']==690 and
         science['physics_qualified'] is False and science['scientific_readback_granted'] is False,'PRIOR279_SCIENCE_LINK')
    archive=science['full_report_archive']
    full=prior279_archive(archive['pin'],'gzip',(archive['uncompressed_size_bytes'],archive['uncompressed_sha256']))
    need(archive['pin']['path']==str(UPSTREAM279_CONTROL/'SCIENCE_REVIEW.full.json.gz') and
         same(full['input_pins'][rp['path']],rp) and
         set(full)-set(science)==set(science['full_report_omitted_fields']) and
         all(same(science[k],full[k]) for k in set(science)&set(full)), 'PRIOR279_LOSSLESS_SCIENCE')
    for name,code in (('RUN_TOOLS.json',2),('SCIENCE_REVIEW_TOOLS.json',0),('PRESERVATION_CLOSURE_TOOLS.json',0)):
        t=reports[name];end=t['actual_terminal_return']
        need(t['observed_closed'] is True and type(end['exit_code']) is int and end['exit_code']==code and
             t['original_integer_exit_code']==code and end.get('session_id') is None and
             same(t['actual_tool_returns'][-1],end),'PRIOR279_REAL_TOOL_CLOSURE')
    st=json.loads(reports['SCIENCE_REVIEW_TOOLS.json']['actual_terminal_return']['output'])
    need(same(st['report_pin'],evidence[str(UPSTREAM279_CONTROL/'SCIENCE_REVIEW.json')]),'PRIOR279_ACTUAL_SCIENCE_REPORT')
    need(reports['RUN_TOOLS.json']['engineering_attempts']==1 and reports['RUN_TOOLS.json']['run_entry_invocations']==2 and
         reports['RUN_TOOLS.json']['extra_authorization_used'] is True and not os.path.lexists(UPSTREAM279_OUTPUT/'context/ax_current.xsm'),
         'PRIOR279_ONE_ENGINEERING_ATTEMPT_AFTER_PRECLAIM_REFUSAL')
    roots=(UPSTREAM279_CONTROL,UPSTREAM279_OUTPUT,UPSTREAM279_RUNTIME,SAVED279_CONTROL,SYNTHETIC279_CONTROL)
    selected={p['path']:p for p in pf.full_pins(old)+pf.full_pins(result)+pf.full_pins(claim)+pf.full_pins(science)+pf.full_pins(full)
              if any(Path(p['path'])==root or root in Path(p['path']).parents for root in roots)}
    for root in (UPSTREAM279_CONTROL,SAVED279_CONTROL,SYNTHETIC279_CONTROL):
        for path in root.rglob('*'):
            if path.is_file():selected[str(path)]=pf.stable_pin(path)
    selected.update({p['path']:p for p in [pp,rp,cp,*old['source_pins'].values(),*evidence.values(),
        *(manifest[k+'_'+role+'_pin'] for k in ('canonical','execution') for role in ('driver','reader'))]})
    need(str(PS_PATH) not in selected,'SYSTEM_PS_HAS_ONLY_ITS_EXPLICIT_ROLE')
    del result,full
    pf.verify_pins(list(selected.values()))
    return pp,rp,cp,{'prior_upstream279_'+str(i):selected[k] for i,k in enumerate(sorted(selected))}


def permission_policy(plan, bindings):
    need(type(plan.get('control_bound_bytes')) is int and plan['control_bound_bytes']==CONTROL_BOUND,'EXACT_NEW_CONTROL_BOUND')
    need(same(plan.get('plan_persistence_policy'),PLAN_PERSISTENCE_POLICY),'EXACT_PLAN_PERSISTENCE_POLICY')
    need(same(plan.get('diagnostic_memory_policy'),DIAGNOSTIC_MEMORY_POLICY),'EXACT_DIAGNOSTIC_MEMORY_POLICY')
    lp=plan['support_pins']['diagnostic_liveness_factory']
    need(lp['path']==str(LIVENESS_FACTORY) and lp['sha256']==LIVENESS_FACTORY_SHA,'EXACT_DIAGNOSTIC_LIVENESS_FACTORY')
    for key,path,sha in (
        ('prior_upstream279_plan_pin',UPSTREAM279_CONTROL/'PLAN.json',UPSTREAM279_PLAN_SHA),
        ('prior_upstream279_result_pin',UPSTREAM279_OUTPUT/'RESULT.json',UPSTREAM279_RESULT_SHA),
        ('prior_upstream279_claim_pin',UPSTREAM279_OUTPUT/'EXECUTION_CLAIM.json',UPSTREAM279_CLAIM_SHA),
        ('prior_upstream285_plan_pin',UPSTREAM285_CONTROL/'PLAN.json',UPSTREAM285_PLAN_SHA),
        ('prior_upstream285_result_pin',UPSTREAM285_OUTPUT/'RESULT.json',UPSTREAM285_RESULT_SHA),
        ('prior_upstream285_claim_pin',UPSTREAM285_OUTPUT/'EXECUTION_CLAIM.json',UPSTREAM285_CLAIM_SHA),
        ('prior_upstream282_plan_pin',UPSTREAM282_CONTROL/'PLAN.json',UPSTREAM282_PLAN_SHA),
        ('prior_upstream282_result_pin',UPSTREAM282_OUTPUT/'RESULT.json',UPSTREAM282_RESULT_SHA),
        ('prior_upstream282_claim_pin',UPSTREAM282_OUTPUT/'EXECUTION_CLAIM.json',UPSTREAM282_CLAIM_SHA),
        ('prior_upstream288_plan_pin',UPSTREAM288_CONTROL/'PLAN.json',UPSTREAM288_PLAN_SHA),
        ('prior_upstream288_result_pin',UPSTREAM288_OUTPUT/'RESULT.json',UPSTREAM288_RESULT_SHA),
        ('prior_upstream288_claim_pin',UPSTREAM288_OUTPUT/'EXECUTION_CLAIM.json',UPSTREAM288_CLAIM_SHA),
        ('prior_upstream291_plan_pin',UPSTREAM291_CONTROL/'PLAN.json',UPSTREAM291_PLAN_SHA),
        ('prior_upstream291_result_pin',UPSTREAM291_OUTPUT/'RESULT.json',UPSTREAM291_RESULT_SHA),
        ('prior_upstream291_claim_pin',UPSTREAM291_OUTPUT/'EXECUTION_CLAIM.json',UPSTREAM291_CLAIM_SHA),
        ('prior_systemps_plan_pin',SYSTEMPS_CONTROL/'PLAN.json',SYSTEMPS_PLAN_SHA),
        ('prior_systemps_result_pin',SYSTEMPS_OUTPUT/'RESULT.json',SYSTEMPS_RESULT_SHA),
        ('prior_systemps_claim_pin',SYSTEMPS_OUTPUT/'EXECUTION_CLAIM.json',SYSTEMPS_CLAIM_SHA),
        ('prior_permission_plan_pin',PERMISSION_CONTROL/'PLAN.json',PERMISSION_PLAN_SHA),
        ('prior_permission_result_pin',PERMISSION_OUTPUT/'RESULT.json',PERMISSION_RESULT_SHA),
        ('prior_permission_claim_pin',PERMISSION_OUTPUT/'EXECUTION_CLAIM.json',PERMISSION_CLAIM_SHA),
        ('prior_failed294_plan_pin',FAILED_CONTROL/'PLAN.json',FAILED_PLAN_SHA),
        ('prior_failed294_result_pin',FAILED_OUTPUT/'RESULT.json',FAILED_RESULT_SHA),
        ('prior_failed294_claim_pin',FAILED_OUTPUT/'EXECUTION_CLAIM.json',FAILED_CLAIM_SHA),
        ('additional_attempt_authorization_pin',BUNDLE/'ADDITIONAL_ATTEMPT_AUTHORIZATION.json',AUTHORIZATION_SHA)):
        need(plan[key]['path']==str(path) and plan[key]['sha256']==sha,'EXACT_PERMISSION_LINEAGE_'+key)
    need(same(plan.get('result_persistence_policy'),RESULT_PERSISTENCE_POLICY),'EXACT_RESULT_PERSISTENCE_POLICY')
    need(same(plan['rss_preflight_policy'],PROBE_POLICY) and
        same(plan['rss_preflight_python_pin'],bindings['environment']['python']) and
        plan['support_pins']['rss_ps']['path']==str(PS_PATH), 'FIXED_RSS_PERMISSION_PROBE_POLICY')


def validate_probe(report, plan, *, owner_pid=None):
    need(report['schema']=='A1B2A3_UPSTREAM276_RSS_PERMISSION_PREFLIGHT_V1' and
        report['status']=='PASS_SAME_SCOPE_RSS_PREFLIGHT' and report['failure'] is None,
        'RSS_PREFLIGHT_PASS_REQUIRED')
    for key in ('owner_pid','child_pid','uid','euid','sample_returncode','child_returncode','rss_kib'):
        need(type(report[key]) is int,'RSS_PREFLIGHT_INTEGER_'+key)
    need(report['owner_pid']>1 and report['child_pid']>1 and report['owner_pid']!=report['child_pid'] and
        (owner_pid is None or report['owner_pid']==owner_pid), 'RSS_PREFLIGHT_SAME_HOST_PID')
    need(same(report['python_pin'],plan['rss_preflight_python_pin']) and
        same(report['ps_pin'],plan['support_pins']['rss_ps']) and
        same(report['authorization_pin'],plan['additional_attempt_authorization_pin']), 'RSS_PREFLIGHT_PINS')
    need(report['child_command']==[plan['rss_preflight_python_pin']['path'],'-B','-S','-c',PROBE_CODE] and
        report['ps_command']==[str(PS_PATH),'-o','rss=','-p',str(report['child_pid'])] and
        report['cwd']==str(BUNDLE), 'RSS_PREFLIGHT_EXACT_COMMANDS')
    need(report['sample_returncode']==0 and report['sample_stderr']=='' and
        isinstance(report['sample_stdout'],str) and len(report['sample_stdout'])<=4096 and
        re.fullmatch(r'\s*[0-9]+\s*',report['sample_stdout']) is not None and
        int(report['sample_stdout'])==report['rss_kib'] and 0<report['rss_kib']<512*1024,
        'RSS_PREFLIGHT_POSITIVE_SAMPLE')
    need(report['child_alive_after_sample'] is True and report['cleanup_complete'] is True and
        report['child_group_absent'] is True and report['child_returncode'] in (-15,-9) and
        report['same_host_process_scope'] is True and report['engineering_native_started'] is False and
        report['execution_claim_created'] is False, 'RSS_PREFLIGHT_CLEANUP_SCOPE')
    for key in ('started_unix','finished_unix','elapsed_seconds'):
        need(type(report[key]) in (int,float) and math.isfinite(report[key]) and report[key]>=0,
            'RSS_PREFLIGHT_FINITE_TIME')
    need(0<report['elapsed_seconds']<5 and report['started_unix']<=report['finished_unix'] and
        same(report['policy'],PROBE_POLICY),'RSS_PREFLIGHT_BOUNDED_TIME')
    return report


def validate_claim(claim, plan_pin, plan, *, parent_pid=None):
    need(claim['schema']=='A1B2A3_UPSTREAM276_EXECUTION_CLAIM_V1' and
        same(claim['plan_pin'],plan_pin) and same(claim['authorization_pin'],plan['additional_attempt_authorization_pin']) and
        type(claim['PID']) is int and claim['PID']>1 and claim['no_retry'] is True and
        claim['single_stage']=='axial' and type(claim['stage_cap_seconds']) is int and claim['stage_cap_seconds']==20 and
        type(claim['whole_seconds']) is int and claim['whole_seconds']==300 and
        (parent_pid is None or claim['PID']==parent_pid), 'PERMISSION_EXECUTION_CLAIM')
    validate_probe(claim['rss_permission_preflight'],plan,owner_pid=claim['PID'])
    need(type(claim['started_unix']) in (int,float) and math.isfinite(claim['started_unix']) and
        claim['started_unix']>=claim['rss_permission_preflight']['finished_unix'], 'PREFLIGHT_PRECEDES_CLAIM')
    return claim


def runtime_evidence():
    """Admit only the independently derived diagnostic build, without execution."""
    before = pf.stable_pin(BUILDER)
    spec = importlib.util.spec_from_file_location('a1b2a3_upstream276_runtime_builder', BUILDER)
    builder = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = builder
    spec.loader.exec_module(builder)
    builder.validate_candidate(RUNTIME)
    pf.stable_pin(BUILDER, expected=before)
    paths = sorted(path for path in RUNTIME.rglob('*') if path.is_file())
    need(paths and not any(path.is_symlink() for path in RUNTIME.rglob('*')), 'ORDINARY_DIAGNOSTIC_RUNTIME')
    result = {str(path.relative_to(RUNTIME)): pf.stable_pin(path) for path in paths}
    need('Dragon' in result and 'candidate_manifest.json' in result, 'DIAGNOSTIC_RUNTIME_ROLES')
    return result


def validate_stage(manifest_pin, checkpoint=lambda: None):
    control_bytes()
    manifest = read_metadata(manifest_pin)
    need(set(manifest) == {'schema', 'stage_label', 'upstream276_plan_pin', 'predecessor_result_pin', 'stage', 'copied_input_pins', 'execution_claim_pin'} and
         manifest['schema'] == 'A1B2A3_AXIAL_UPSTREAM276_FD_STAGE_V1' and manifest['stage_label'] == 'axial', 'EXACT_ALIAS_MANIFEST')
    need(manifest_pin['path'] == str(CONTEXT / 'axial.FD_manifest.json'), 'FIXED_MANIFEST_PATH')
    plan_pin = manifest['upstream276_plan_pin']
    need(plan_pin['path'] == str(PLAN_PATH), 'FIXED_ALIAS_PLAN')
    plan = read_metadata(plan_pin)
    need(same(permission_authorization(),plan['additional_attempt_authorization_pin']),'AUTHORIZATION_PIN')
    prior_upstream285=prior_upstream285_evidence()
    for key,value in zip(('prior_upstream285_plan_pin','prior_upstream285_result_pin','prior_upstream285_claim_pin'),prior_upstream285[:3]):
        need(same(plan[key],value),'PRIOR_UPSTREAM285_LINEAGE_CHANGED')
    need(all(same(plan['support_pins'].get(k),v) for k,v in prior_upstream285[3].items()),'PRIOR_UPSTREAM285_FULL_SUPPORT')
    prior_upstream279=prior_upstream279_evidence()
    for key,value in zip(('prior_upstream279_plan_pin','prior_upstream279_result_pin','prior_upstream279_claim_pin'),prior_upstream279[:3]):
        need(same(plan[key],value),'PRIOR_UPSTREAM279_IDENTITY')
    need(all(same(plan['support_pins'].get(k),v) for k,v in prior_upstream279[3].items()),'PRIOR_UPSTREAM279_FULL_SUPPORT')
    prior_upstream282=prior_upstream282_evidence()
    for key,value in zip(('prior_upstream282_plan_pin','prior_upstream282_result_pin','prior_upstream282_claim_pin'),prior_upstream282[:3]):
        need(same(plan[key],value),'PRIOR_UPSTREAM282_LINEAGE_CHANGED')
    need(all(same(plan['support_pins'].get(k),v) for k,v in prior_upstream282[3].items()),'PRIOR_UPSTREAM282_FULL_SUPPORT')
    prior_upstream288=prior_upstream288_evidence()
    for key,value in zip(('prior_upstream288_plan_pin','prior_upstream288_result_pin','prior_upstream288_claim_pin'),prior_upstream288[:3]):
        need(same(plan[key],value),'PRIOR_UPSTREAM288_LINEAGE_CHANGED')
    need(all(same(plan['support_pins'].get(k),v) for k,v in prior_upstream288[3].items()),'PRIOR_UPSTREAM288_FULL_SUPPORT')
    prior_upstream291=prior_upstream291_evidence()
    for key,value in zip(('prior_upstream291_plan_pin','prior_upstream291_result_pin','prior_upstream291_claim_pin'),prior_upstream291[:3]):
        need(same(plan[key],value),'PRIOR_UPSTREAM291_LINEAGE_CHANGED')
    need(all(same(plan['support_pins'].get(k),v) for k,v in prior_upstream291[3].items()),'PRIOR_UPSTREAM291_FULL_SUPPORT')
    prior_systemps=prior_systemps_evidence()
    for key,value in zip(('prior_systemps_plan_pin','prior_systemps_result_pin','prior_systemps_claim_pin'),prior_systemps[:3]):
        need(same(plan[key],value),'PRIOR_SYSTEMPS_LINEAGE_CHANGED')
    need(all(same(plan['support_pins'].get(k),v) for k,v in prior_systemps[3].items()),'PRIOR_SYSTEMPS_FULL_SUPPORT')
    failed=failed294_evidence()
    for key,value in zip(('prior_failed294_plan_pin','prior_failed294_result_pin','prior_failed294_claim_pin'),failed[:3]):
        need(same(plan[key],value),'FAILED294_LINEAGE_CHANGED')
    need(all(same(plan['support_pins'].get(k),v) for k,v in failed[3].items()),'FAILED294_FULL_SUPPORT')
    failed_permission=failed_permission_evidence()
    for key,value in zip(('prior_permission_plan_pin','prior_permission_result_pin','prior_permission_claim_pin'),failed_permission[:3]):
        need(same(plan[key],value),'FAILED_PERMISSION_LINEAGE_CHANGED')
    need(all(same(plan['support_pins'].get(k),v) for k,v in failed_permission[3].items()),'FAILED_PERMISSION_FULL_SUPPORT')
    need(type(plan.get('fresh_budget_bytes')) is int and plan['fresh_budget_bytes'] == FRESH_BUDGET_BYTES, 'EXPLICIT_FRESH_DISK_BUDGET')
    need(plan['schema'] == 'A1B2A3_AXIAL_UPSTREAM276_PLAN_V1' and plan['engineering_stages'] == ['axial'] and
         same(plan['stage_caps'], STAGE_CAPS) and type(plan['whole_seconds']) is int and plan['whole_seconds'] == 300 and
         plan['no_retry'] is True and plan['run_automatically'] is False and type(plan['workload_budget']) is int and
         plan['workload_budget'] == 1, 'EXACT_SINGLE_AXIAL_POLICY')
    need(plan['bundle'] == str(BUNDLE) and plan['engineering_output'] == str(OUT) and
         same(plan['caps'], pf.CAPS) and same(plan['production_config'], pf.CONFIG) and
         plan['qualification'] and all(value is False for value in plan['qualification'].values()), 'EXACT_UNQUALIFIED_POLICY')
    paths = dict(driver=str(ROOT / 'validation/axial_material/a1b2a3_axial_upstream276.py'),
        fd=str(Path(__file__).resolve()),
        contract=str(ROOT / 'validation/axial_material/a1b2a3_axial_alias_contract.py'),
        upstream276=str(ROOT / 'validation/axial_material/a1b2a3_axial_upstream276_readback.py'),
        runtime_builder=str(BUILDER), runtime_logger=str(ROOT / 'runtime/a1b2a3/upstream276_logger.f90'))
    need(set(plan['source_pins']) == set(paths) and all(plan['source_pins'][k]['path'] == v for k, v in paths.items()), 'EXACT_SOURCE_ROLES')
    progress_plan, progress_result = plan['prior_progress_plan_pin'], plan['prior_progress_result_pin']
    need(progress_plan['path'] == str(PROGRESS_CONTROL / 'PLAN.json') and progress_plan['sha256'] == PROGRESS_PLAN_SHA and
         progress_result['path'] == str(PROGRESS_OUTPUT / 'RESULT.json') and progress_result['sha256'] == PROGRESS_RESULT_SHA,
         'EXACT_PRIOR_PROGRESS_PINS')
    verify(progress_plan); verify(progress_result)
    residual_plan, residual_result = plan['prior_residual_plan_pin'], plan['prior_residual_result_pin']
    need(residual_plan['path'] == str(RESIDUAL_CONTROL / 'PLAN.json') and residual_plan['sha256'] == RESIDUAL_PLAN_SHA and
         residual_result['path'] == str(RESIDUAL_OUTPUT / 'RESULT.json') and residual_result['sha256'] == RESIDUAL_RESULT_SHA,
         'EXACT_PRIOR_RESIDUAL_PINS')
    need(plan['support_pins']['residual_readback']['path'] == str(RESIDUAL_READBACK) and
         plan['support_pins']['residual_readback']['sha256'] == RESIDUAL_READBACK_SHA, 'EXACT_RESIDUAL_READER')
    verify(residual_plan); verify(residual_result)
    grouped_plan, grouped_result = plan['prior_grouped_plan_pin'], plan['prior_grouped_result_pin']
    need(grouped_plan['path'] == str(GROUPED_CONTROL / 'PLAN.json') and grouped_plan['sha256'] == GROUPED_PLAN_SHA and
         grouped_result['path'] == str(GROUPED_OUTPUT / 'RESULT.json') and grouped_result['sha256'] == GROUPED_RESULT_SHA,
         'EXACT_PRIOR_GROUPED_PINS')
    need(plan['support_pins']['grouped_readback']['path'] == str(GROUPED_READBACK) and
         plan['support_pins']['grouped_readback']['sha256'] == GROUPED_READBACK_SHA, 'EXACT_GROUPED_READER')
    verify(grouped_plan); verify(grouped_result)
    sourceterm_plan, sourceterm_result = plan['prior_sourceterm_plan_pin'], plan['prior_sourceterm_result_pin']
    need(sourceterm_plan['path'] == str(SOURCETERM_CONTROL / 'PLAN.json') and sourceterm_plan['sha256'] == SOURCETERM_PLAN_SHA and
         sourceterm_result['path'] == str(SOURCETERM_OUTPUT / 'RESULT.json') and sourceterm_result['sha256'] == SOURCETERM_RESULT_SHA,
         'EXACT_PRIOR_SOURCETERM_PINS')
    need(plan['support_pins']['sourceterm_readback']['path'] == str(SOURCETERM_READBACK) and
         plan['support_pins']['sourceterm_readback']['sha256'] == SOURCETERM_READBACK_SHA, 'EXACT_SOURCETERM_READER')
    verify(sourceterm_plan); verify(sourceterm_result)
    donorflow_plan, donorflow_result = plan['prior_donorflow_plan_pin'], plan['prior_donorflow_result_pin']
    need(donorflow_plan['path'] == str(DONORFLOW_CONTROL / 'PLAN.json') and donorflow_plan['sha256'] == DONORFLOW_PLAN_SHA and
         donorflow_result['path'] == str(DONORFLOW_OUTPUT / 'RESULT.json') and donorflow_result['sha256'] == DONORFLOW_RESULT_SHA,
         'EXACT_PRIOR_DONORFLOW_PINS')
    need(plan['support_pins']['donorflow_readback']['path'] == str(DONORFLOW_READBACK) and
         plan['support_pins']['donorflow_readback']['sha256'] == DONORFLOW_READBACK_SHA, 'EXACT_DONORFLOW_READER')
    verify(donorflow_plan); verify(donorflow_result)
    upstream_plan, upstream_result = plan['prior_upstream_plan_pin'], plan['prior_upstream_result_pin']
    need(upstream_plan['path'] == str(UPSTREAM_CONTROL / 'PLAN.json') and upstream_plan['sha256'] == UPSTREAM_PLAN_SHA and
         upstream_result['path'] == str(UPSTREAM_OUTPUT / 'RESULT.json') and upstream_result['sha256'] == UPSTREAM_RESULT_SHA,
         'EXACT_PRIOR_UPSTREAM_PINS')
    need(plan['support_pins']['upstream_readback']['path'] == str(UPSTREAM_READBACK) and
         plan['support_pins']['upstream_readback']['sha256'] == UPSTREAM_READBACK_SHA, 'EXACT_UPSTREAM_READER')
    verify(upstream_plan); verify(upstream_result)
    upstream306_plan, upstream306_result = plan['prior_upstream306_plan_pin'], plan['prior_upstream306_result_pin']
    need(upstream306_plan['path'] == str(UPSTREAM306_CONTROL / 'PLAN.json') and upstream306_plan['sha256'] == UPSTREAM306_PLAN_SHA and
         upstream306_result['path'] == str(UPSTREAM306_OUTPUT / 'RESULT.json') and upstream306_result['sha256'] == UPSTREAM306_RESULT_SHA,
         'EXACT_PRIOR_UPSTREAM306_PINS')
    need(plan['support_pins']['upstream306_readback']['path'] == str(UPSTREAM306_READBACK) and
         plan['support_pins']['upstream306_readback']['sha256'] == UPSTREAM306_READBACK_SHA, 'EXACT_UPSTREAM306_READER')
    verify(upstream306_plan); verify(upstream306_result)
    upstream303_plan, upstream303_result = plan['prior_upstream303_plan_pin'], plan['prior_upstream303_result_pin']
    need(upstream303_plan['path'] == str(UPSTREAM303_CONTROL / 'PLAN.json') and upstream303_plan['sha256'] == UPSTREAM303_PLAN_SHA and
         upstream303_result['path'] == str(UPSTREAM303_OUTPUT / 'RESULT.json') and upstream303_result['sha256'] == UPSTREAM303_RESULT_SHA and
         upstream303_result['size_bytes'] == UPSTREAM303_RESULT_BYTES, 'EXACT_PRIOR_UPSTREAM303_PINS')
    need(plan['support_pins']['upstream303_readback']['path'] == str(UPSTREAM303_READBACK) and
         plan['support_pins']['upstream303_readback']['sha256'] == UPSTREAM303_READBACK_SHA, 'EXACT_UPSTREAM303_READER')
    upstream300_plan, upstream300_result = plan['prior_upstream300_plan_pin'], plan['prior_upstream300_result_pin']
    need(upstream300_plan['path'] == str(UPSTREAM300_CONTROL / 'PLAN.json') and upstream300_plan['sha256'] == UPSTREAM300_PLAN_SHA and
         upstream300_result['path'] == str(UPSTREAM300_OUTPUT / 'RESULT.json') and upstream300_result['sha256'] == UPSTREAM300_RESULT_SHA and
         upstream300_result['size_bytes'] == UPSTREAM300_RESULT_BYTES, 'EXACT_PRIOR_UPSTREAM300_PINS')
    need(plan['support_pins']['upstream300_readback']['path'] == str(UPSTREAM300_READBACK) and
         plan['support_pins']['upstream300_readback']['sha256'] == UPSTREAM300_READBACK_SHA, 'EXACT_UPSTREAM300_READER')
    verify(upstream300_plan); verify(upstream300_result)
    upstream297_plan, upstream297_result = plan['prior_upstream297_plan_pin'], plan['prior_upstream297_result_pin']
    need(upstream297_plan['path'] == str(UPSTREAM297_CONTROL / 'PLAN.json') and upstream297_plan['sha256'] == UPSTREAM297_PLAN_SHA and
         upstream297_result['path'] == str(UPSTREAM297_OUTPUT / 'RESULT.json') and upstream297_result['sha256'] == UPSTREAM297_RESULT_SHA and
         upstream297_result['size_bytes'] == UPSTREAM297_RESULT_BYTES, 'EXACT_PRIOR_UPSTREAM297_PINS')
    need(plan['support_pins']['upstream297_readback']['path'] == str(UPSTREAM297_READBACK) and
         plan['support_pins']['upstream297_readback']['sha256'] == UPSTREAM297_READBACK_SHA, 'EXACT_UPSTREAM297_READER')
    verify(upstream297_plan); verify(upstream297_result)
    need(type(plan.get('result_metadata_bound_bytes')) is int and
         plan['result_metadata_bound_bytes'] == RESULT_METADATA_BOUND, 'RESULT_ONLY_METADATA_BOUND')
    verify(upstream303_plan); verify(upstream303_result)
    for pin in plan['source_pins'].values():
        verify(pin)
        checkpoint()
    for role, pin in plan['support_pins'].items():
        verify_support(role, pin)
        checkpoint()
    pp, rp = plan['predecessor_plan_pin'], plan['predecessor_result_pin']
    need(pp['path'] == str(PREDECESSOR_CONTROL / 'PLAN.json') and pp['sha256'] == PREDECESSOR_PLAN_SHA and
         rp['path'] == str(PREDECESSOR_OUTPUT / 'RESULT.json') and rp['sha256'] == PREDECESSOR_RESULT_SHA and
         same(manifest['predecessor_result_pin'], rp), 'EXACT_PREDECESSOR_PLAN_AND_RESULT')
    old, result = read_metadata(pp), read_metadata(rp)
    need(result['status'] == 'STOPPED_NO_RETRY' and result['completed_stages'] ==
        ['train', 'rank', 'white_tracking', 'make_route_contract', 'initial'] and result['stopped_stage'] == 'axial' and
        same(result['plan_pin'], pp) and same(result['successful_output_pins'], plan['input_pins']), 'REUSE_EXACT_FIVE_SUCCESSFUL_STAGES')
    vp, tp = plan['predecessor_verification_pin'], plan['predecessor_verification_tools_pin']
    need(vp['path'] == str(VERIFICATION_CONTROL / 'PREDECESSOR_VERIFICATION.json') and
         tp['path'] == str(VERIFICATION_CONTROL / 'PREDECESSOR_VERIFICATION_TOOLS.json'), 'FIXED_PREDECESSOR_VERIFICATION')
    checked, tools = read_metadata(vp), read_metadata(tp)
    need(checked['schema'] == 'A1B2A3_BOUNDED_ENGINEERING_VERIFICATION_V1' and checked['status'] == 'PASS_SAVED_BOUNDED_EVIDENCE' and
         same(checked['plan_pin'], pp) and same(checked['result_pin'], rp) and checked['completed_stages'] == result['completed_stages'] and
         checked['execution_status'] == 'STOPPED_NO_RETRY' and checked['new_native_process_started'] is False, 'PREDECESSOR_VERIFICATION_SCOPE')
    actual = tools['actual_terminal_return']
    need(tools['schema'] == 'A1B2A3_AXIAL_DONORFLOW_PREDECESSOR_VERIFICATION_TOOLS_V1' and tools['observed_closed'] is True and
         type(tools['original_integer_exit_code']) is int and tools['original_integer_exit_code'] == 0 and
         type(actual['exit_code']) is int and actual['exit_code'] == 0 and actual.get('session_id') is None and
         same(json.loads(actual['output'].strip().splitlines()[-1]), checked), 'CLOSED_PREDECESSOR_TOOL')
    need(same(tools['actual_tool_returns'][-1], actual), 'PREDECESSOR_TERMINAL_SEQUENCE')
    binding_pin = plan['binding_manifest_pin']
    need(binding_pin['path'] == str(pins.BINDINGS) and binding_pin['sha256'] == pins.BINDING_SHA and
         same(binding_pin, old['binding_manifest_pin']), 'SEALED_BINDING')
    bindings = read_metadata(binding_pin)
    permission_policy(plan,bindings)
    claim_pin=manifest['execution_claim_pin']
    need(claim_pin['path']==str(OUT/'EXECUTION_CLAIM.json'),'FIXED_PERMISSION_CLAIM')
    validate_claim(read_metadata(claim_pin),plan_pin,plan,parent_pid=os.getppid())

    expected_argv = [bindings['environment']['python']['path'], '-B', old['source_pins']['driver']['path'], 'verify',
        '--plan-pin', json.dumps(pp, sort_keys=True, separators=(',', ':')),
        '--result-pin', json.dumps(rp, sort_keys=True, separators=(',', ':'))]
    need(tools['argv'] == expected_argv, 'EXACT_PREDECESSOR_VERIFY_ARGV')
    review_pin, review_tools_pin = pf.stable_pin(BUNDLE / 'SOURCE_REVIEW.json'), pf.stable_pin(BUNDLE / 'SOURCE_REVIEW_TOOLS.json')
    review, review_tools = read_metadata(review_pin), read_metadata(review_tools_pin)
    need(review['schema'] == 'A1B2A3_AXIAL_UPSTREAM276_SOURCE_REVIEW_V1' and review['status'] == 'PASS_SOURCE_ONLY' and
         review['source_only'] is True and review['native_started'] is False and review['failure'] is None and
         same(review['plan_pin'], plan_pin) and all(k in review and k in plan and same(review[k], plan[k]) for k in ('diagnostic_memory_policy','prior_upstream279_plan_pin','prior_upstream279_result_pin','prior_upstream279_claim_pin','plan_persistence_policy','prior_upstream282_plan_pin','prior_upstream282_result_pin','prior_upstream282_claim_pin','prior_upstream285_plan_pin','prior_upstream285_result_pin','prior_upstream285_claim_pin','prior_upstream288_plan_pin','prior_upstream288_result_pin','prior_upstream288_claim_pin','prior_upstream291_plan_pin','prior_upstream291_result_pin','prior_upstream291_claim_pin','prior_systemps_plan_pin','prior_systemps_result_pin','prior_systemps_claim_pin','result_persistence_policy','prior_permission_plan_pin','prior_permission_result_pin','prior_permission_claim_pin','control_bound_bytes','source_pins', 'caps', 'resource_policy', 'qualification', 'fresh_budget_bytes', 'result_metadata_bound_bytes', 'additional_attempt_authorization_pin', 'prior_failed294_plan_pin', 'prior_failed294_result_pin', 'prior_failed294_claim_pin', 'rss_preflight_policy', 'rss_preflight_python_pin')),
         'INDEPENDENT_ALIAS_SOURCE_REVIEW')
    actual_review = review_tools['actual_terminal_return']
    need(review_tools['schema'] == 'A1B2A3_AXIAL_UPSTREAM276_SOURCE_REVIEW_TOOLS_V1' and review_tools['observed_closed'] is True and
         type(review_tools['original_integer_exit_code']) is int and review_tools['original_integer_exit_code'] == 0 and
         type(actual_review['exit_code']) is int and actual_review['exit_code'] == 0 and actual_review.get('session_id') is None and
         same(json.loads(actual_review['output'].strip().splitlines()[-1])['review_pin'], review_pin), 'CLOSED_ALIAS_SOURCE_REVIEW_TOOL')
    need(same(review_tools['actual_tool_returns'][-1], actual_review), 'SOURCE_REVIEW_TERMINAL_SEQUENCE')
    python_pin = bindings['environment']['python']
    need(Path(sys.executable).resolve() == Path(python_pin['path']) and sys.flags.optimize == 0 and sys.dont_write_bytecode and
         sys.getprofile() is None, 'BOUND_UNOPTIMIZED_PYTHON')
    verify(python_pin, allow_tool_hardlink=True)
    stage = manifest['stage']
    need(set(plan['fd_stages']) == {'axial'} and set(stage) == STAGE_KEYS and same(stage, plan['fd_stages']['axial']) and
         stage['purpose'] == 'axial_upstream276_bounded' and type(stage['cpu_seconds']) is int and stage['cpu_seconds'] == 20,
         'EXACT_SINGLE_STAGE_AND_CPU')
    need(stage['cwd'] == str(CONTEXT) and stage['receipt_path'] == str(CONTEXT / 'axial.FD_before_exec.json') and
         not os.path.lexists(stage['receipt_path']), 'FRESH_FIXED_CONTEXT_RECEIPT')
    info = clean_path(stage['cwd']).lstat()
    need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid(), 'OWNED_CONTEXT')
    need(same(runtime_evidence(), plan['diagnostic_runtime_pins']), 'EXACT_DIAGNOSTIC_RUNTIME')
    need(same(stage['runtime_pin'], plan['diagnostic_runtime_pins']['Dragon']) and
         same(stage['readonly_fd_inputs'], bindings['inputs']['readonly_fd_inputs']) and
         same(stage['deck_pin'], plan['corrected_deck_pin']) and plan['corrected_deck_pin']['path'] == str(BUNDLE / 'decks/axial.x2m') and
         same(plan['original_deck_pin'], bindings['prepared_inputs']['axial.x2m']['prepared']), 'EXACT_RUNTIME_INPUTS_ALIAS_DECK')
    need([(x['fd'], x['role']) for x in stage['readonly_fd_inputs']] == list(FD_ROLES) and
         all(set(x) == {'fd', 'role', 'pin'} and type(x['fd']) is int for x in stage['readonly_fd_inputs']), 'EXACT_FD_ROLES')
    copied = manifest['copied_input_pins']
    need(set(copied) == set(plan['input_pins']) == set(INPUT_NAMES), 'TEN_COPIED_INPUTS')
    for name in INPUT_NAMES:
        src, dst = plan['input_pins'][name], copied[name]
        need(src['path'] == str(PREDECESSOR_OUTPUT / 'context' / name) and dst['path'] == str(CONTEXT / name) and
             src['size_bytes'] == dst['size_bytes'] and src['sha256'] == dst['sha256'], 'EXACT_SAVED_INPUT_COPY')
        verify(src); verify(dst); checkpoint()
    facts = contract.validate(plan['original_deck_pin'], stage['deck_pin'], copied['initial_system.xsm'],
                              checkpoint=checkpoint, bindings=bindings)
    need(same(facts, plan['alias_contract']), 'ALIAS_CROSS_STAGE_CONTRACT')
    need(same(stage['exact_environment'], ENVIRONMENT) and all(os.environ.get(k) == v for k, v in ENVIRONMENT.items()) and
         not any(k.startswith(('DYLD_', 'LD_')) and v for k, v in os.environ.items()) and
         not any(os.environ.get(k) for k in ('PYTHONPATH', 'PYTHONHOME', 'PYTHONSTARTUP', 'PYTHONOPTIMIZE')), 'EXACT_ENVIRONMENT')
    for pin in [*bindings['runtime']['files'].values(), bindings['runtime']['seal']]: verify(pin)
    for path in (pf.OLD_OUT, pf.OUT): need(not os.path.lexists(path), 'PREDECESSOR_FUTURE_OUTPUT_MUST_REMAIN_ABSENT')
    check_current(review_pin); check_current(review_tools_pin)
    checkpoint()
    return manifest, plan, bindings


def launch(manifest_pin):
    need(os.getpid() == os.getpgrp(), 'ISOLATED_CHILD_PROCESS_GROUP_REQUIRED')
    started = time.monotonic()
    def checkpoint():
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)
        need(time.monotonic() - started < 20 and peak < 512 * 2**20, 'ALIAS_LAUNCH_WALL_RSS_CAP')
    review_pins = [pf.stable_pin(BUNDLE / name) for name in ('SOURCE_REVIEW.json', 'SOURCE_REVIEW_TOOLS.json')]
    manifest, plan, bindings = validate_stage(manifest_pin, checkpoint)
    for pin in review_pins: check_current(pin)
    stage = manifest['stage']
    descriptors, targets, proof = [], [], []
    try:
        for target, _ in FD_ROLES:
            try: os.fstat(target)
            except OSError as error: need(error.errno == errno.EBADF, 'FD_SLOT_INSPECTION_ERROR')
            else: raise FDRefusal('FD_SLOT_ALREADY_OCCUPIED')
        seen = set()
        for row in stage['readonly_fd_inputs']:
            fd = open_verified(row['pin'])
            if fd in (101, 102, 103):
                moved = fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 104); os.close(fd); fd = moved
            descriptors.append(fd)
            inode = tuple(row['pin']['identity'][:2])
            need(inode not in seen, 'DUPLICATE_DEVICE_INODE'); seen.add(inode)
            os.dup2(fd, row['fd'], inheritable=True); targets.append(row['fd'])
            check_current(row['pin'], row['fd']); need(os.get_inheritable(row['fd']), 'FD_NOT_INHERITABLE')
            proof.append(dict(fd=row['fd'], role=row['role'], pin=row['pin'], readonly=True, complete_SHA_verified=True,
                              inheritable=True, observed_identity=identity(os.fstat(row['fd']))))
            checkpoint()
        deck = open_verified(stage['deck_pin']); descriptors.append(deck)
        runtime = open_verified(stage['runtime_pin']); descriptors.append(runtime)
        need(bool(os.fstat(runtime).st_mode & 0o111), 'RUNTIME_NOT_EXECUTABLE')
        cwd = clean_path(stage['cwd']); directory = cwd.stat(); os.chdir(cwd)
        need((os.stat('.').st_dev, os.stat('.').st_ino) == (directory.st_dev, directory.st_ino), 'CWD_CHANGED')
        hard = resource.getrlimit(resource.RLIMIT_CPU)[1]
        cpu = 20 if hard == resource.RLIM_INFINITY else min(20, hard)
        resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu)); resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        environment = dict(ENVIRONMENT, PATH='/usr/bin:/bin', HOME=pwd.getpwuid(os.getuid()).pw_dir, LANG='C', LC_ALL='C')
        os.dup2(deck, 0, inheritable=True); check_current(stage['deck_pin'], 0)
        facts = contract.validate(plan['original_deck_pin'], stage['deck_pin'], manifest['copied_input_pins']['initial_system.xsm'],
                                  checkpoint=checkpoint, bindings=bindings)
        need(same(facts, plan['alias_contract']), 'LAST_BEFORE_EXEC_ALIAS_CONTRACT')
        receipt = dict(schema='A1B2A3_AXIAL_UPSTREAM276_FD_BEFORE_EXEC_V1', stage_label='axial', purpose=stage['purpose'],
            execution_claim_pin=manifest['execution_claim_pin'],
            manifest_pin=manifest_pin, upstream276_plan_pin=manifest['upstream276_plan_pin'], predecessor_result_pin=manifest['predecessor_result_pin'],
            PID=os.getpid(), process_group=os.getpgrp(), cwd=str(cwd), runtime_pin=stage['runtime_pin'],
            stdin_deck_pin=stage['deck_pin'], stdin_readonly_fd=0, stdin_observed_identity=identity(os.fstat(0)),
            fixed_fd_proofs=proof, copied_input_pins=manifest['copied_input_pins'], alias_contract=facts,
            exact_native_exec_argv=[stage['runtime_pin']['path']], native_environment=environment,
            cpu_soft_hard_seconds=[cpu, cpu], new_child_spawned=False, native_exec_observed=False,
            receipt_scope='before same-PID exec only; original parent watchdog observes actual exit')
        destination = clean_path(stage['receipt_path'])
        with os.fdopen(os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'w') as stream:
            json.dump(receipt, stream, sort_keys=True, allow_nan=False); stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
        for row in stage['readonly_fd_inputs']: check_current(row['pin'], row['fd'])
        for pin in [manifest['execution_claim_pin'], plan['additional_attempt_authorization_pin'], manifest_pin, manifest['upstream276_plan_pin'], manifest['predecessor_result_pin'], plan['predecessor_plan_pin'],
                    plan['predecessor_verification_pin'], plan['predecessor_verification_tools_pin'], plan['binding_manifest_pin'],
                    plan['prior_progress_plan_pin'], plan['prior_progress_result_pin'],
                    plan['prior_residual_plan_pin'], plan['prior_residual_result_pin'],
                    plan['prior_grouped_plan_pin'], plan['prior_grouped_result_pin'],
                    plan['original_deck_pin'], *plan['input_pins'].values(), *manifest['copied_input_pins'].values(),
                    *plan['source_pins'].values(), *plan['diagnostic_runtime_pins'].values(),
                    *bindings['runtime']['files'].values(), bindings['runtime']['seal']]:
            check_current(pin)
        for role, pin in plan['support_pins'].items(): check_support(role, pin)
        for pin in review_pins: check_current(pin)
        check_current(bindings['environment']['python'], allow_tool_hardlink=True)
        check_current(stage['deck_pin'], deck); check_current(stage['deck_pin'], 0); check_current(stage['runtime_pin'], runtime)
        checkpoint()
        control_bytes()
        for fd in descriptors: os.close(fd)
        descriptors.clear()
        os.execve(stage['runtime_pin']['path'], [stage['runtime_pin']['path']], environment)
        raise FDRefusal('EXEC_RETURNED_UNEXPECTEDLY')
    finally:
        for fd in descriptors + targets: os.close(fd)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--manifest-pin', required=True)
    args = parser.parse_args(argv)
    try: launch(json.loads(args.manifest_pin, object_pairs_hook=json_object))
    except (FDRefusal, OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps(dict(status='FD_REFUSED', reason=str(error))), file=sys.stderr); return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
