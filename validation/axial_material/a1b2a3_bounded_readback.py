"""Read-only scientific checkpoints for the separately bounded engineering trial.

Only a successfully terminated stage may call this module. Partial XSM files from
a killed child are evidence, never scientific checkpoints. No native calls occur.
"""
from __future__ import annotations
import importlib.util
import math
from pathlib import Path
import re
import struct
import sys

import a1b2a3_rebuilt_preflight as pf

READBACK = 'complete_B_engineering_context_readback.UNREADY.py'
DECKS = 'small_B_engineering_decks.UNREADY.py'
STAGES = ('train', 'rank', 'white_tracking', 'make_route_contract', 'initial', 'axial')
_MODULES = {}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def module(bindings, filename):
    pin = bindings['successor_source'][filename]
    pf.stable_pin(pin['path'], expected=pin)
    key = (pin['path'], pin['sha256'])
    if key not in _MODULES:
        name = '_bounded_science_' + pin['sha256']
        spec = importlib.util.spec_from_file_location(name, pin['path'])
        loaded = importlib.util.module_from_spec(spec)
        sys.modules[name] = loaded
        spec.loader.exec_module(loaded)
        _MODULES[key] = loaded
    pf.stable_pin(pin['path'], expected=pin)
    return _MODULES[key]


def values(rb, a, directory, name, kind, count):
    words = count * (2 if kind == 4 else 1)
    need(directory[name][1:] == (words, kind), 'typed extent: ' + name)
    raw = rb.read_record(a, directory, name)
    result = struct.unpack('<' + str(count) + {1: 'i', 2: 'f', 4: 'd'}[kind], raw)
    need(kind == 1 or all(math.isfinite(x) for x in result), 'non-finite: ' + name)
    return result


def basis(rb, path):
    with rb._open_xsm(path) as a:
        rb.chars(a, a.root, 'SIGNATURE', 'L_PIJ')
        need(values(rb, a, a.root, 'POD-RANK-G', 1, 370) == (1,) * 370, 'rank must be one in every group')
        spectra = values(rb, a, a.root, 'POD-SIGMA-G', 4, 1110)
        need(a.root['GROUP'][1:] == (370, 10), 'complete basis group list')
        for g in range(370):
            s = spectra[3*g:3*g+3]
            need(s[0] > 0 and s[0] >= s[1] >= s[2] >= 0, 'ordered positive-leading spectrum')
            d = rb.node(a, a.root, ['GROUP', g+1])
            for key, expected in (('NREG2D', 8), ('NSNAP', 3), ('POD-NMODE', 1)):
                need(values(rb, a, d, key, 1, 1) == (expected,), 'basis group dimension: ' + key)
            need(all(x > 0 for x in values(rb, a, d, 'VOL2D', 2, 8)), 'basis positive volumes')
            for key, kind, count in (('POD-BASIS', 2, 8), ('POD-COEFF', 2, 3),
                                      ('POD-REC-ERR', 4, 1), ('POD-ORTHO', 4, 1)):
                values(rb, a, d, key, kind, count)
            need(values(rb, a, d, 'POD-SIGMA', 4, 3) == s, 'group/root spectra differ')
        return {'groups': 370, 'rank': 1, 'snapshots': 3,
                'tree': rb.tree_digest(a, a.root)}


def track(rb, path):
    with rb._open_xsm(path) as a:
        rb.chars(a, a.root, 'SIGNATURE', 'L_TRACK')
        state = values(rb, a, a.root, 'STATE-VECTOR', 1, 40)
        need(tuple(state[i] for i in (0, 5, 6, 7, 8, 14, 15)) == (384, 8, 48, 3, 1, 32, 3),
             'exact 48-cell SN32 SCAT3 track')
        need(values(rb, a, a.root, 'MAT1D', 1, 48) == (1,)*16+(2,)*16+(3,)*16, 'A1/B2/A3 floor mapping')
        need(values(rb, a, a.root, 'NCODE', 1, 2) == (1, 1) and
             values(rb, a, a.root, 'ZCODE', 2, 2) == (0, 0), 'vacuum ends')
        return {'state': list(state), 'tree': rb.tree_digest(a, a.root)}


def route(rb, path):
    with rb._open_xsm(path) as a:
        for name, text in (('SIGNATURE', 'L_RCONTRACT'), ('CASE-NAME', 'PIN-ABA'), ('FLU-OPTION', 'B0')):
            rb.chars(a, a.root, name, text)
        for name, kind, count, raw in (
            ('EPS-TERMINAL', 2, 3, struct.pack('<3f', 2.5e-7, 5e-8, 2.5e-8)),
            ('FLU-CAPS', 1, 2, struct.pack('<2i', 500, 740)),
            ('FLU-ACCE', 1, 2, struct.pack('<2i', 3, 3))):
            values(rb, a, a.root, name, kind, count)
            need(rb.read_record(a, a.root, name) == raw, 'unchanged route declaration: ' + name)
        return {'tree': rb.tree_digest(a, a.root), 'mathematics_unchanged': True}


def initial(rb, context):
    copied = ('NREG2D', 'NSNAP', 'POD-NMODE', 'VOL2D', 'POD-BASIS',
              'POD-COEFF', 'POD-SIGMA', 'POD-REC-ERR', 'POD-ORTHO')
    with rb._open_xsm(context/'basis.xsm') as b, rb._open_xsm(context/'initial_system.xsm') as a:
        rb.chars(a, a.root, 'SIGNATURE', 'L_PIJ')
        rb.chars(a, a.root, 'SPOT-BTYPE', 'POD-FIXED')
        need(values(rb, a, a.root, 'SPOT-FIXB', 1, 1) == (1,), 'fixed-basis marker')
        state = values(rb, a, a.root, 'STATE-VECTOR', 1, 40)
        need(state[7] == 370 and state[8] > 0 and a.root['GROUP'][1:] == (370, 10), 'initial dimensions')
        for name in ('POD-RANK-G', 'POD-SIGMA-G'):
            need(a.root[name][1:] == b.root[name][1:] and rb.read_record(a, a.root, name) == rb.read_record(b, b.root, name), 'initial root basis changed')
        for group in range(1, 371):
            da, db = rb.node(a, a.root, ['GROUP', group]), rb.node(b, b.root, ['GROUP', group])
            for name in copied:
                need(da[name][1:] == db[name][1:] and rb.read_record(a, da, name) == rb.read_record(b, db, name), 'fixed basis content changed: ' + name)
            radial = values(rb, a, da, 'RADIAL-OP64', 4, 24)
            values(rb, a, da, 'RADIAL-OP', 2, 24)
            need(rb.read_record(a, da, 'RADIAL-OP') == struct.pack('<24f', *radial), 'radial REAL64/REAL32 mirror')
        diagnostics = {name: values(rb, a, a.root, name, 4, 1)[0]
                       for name in ('SPOT-RBAL', 'SPOT-Q-L2', 'SPOT-Q-MAX')}
        return {'fixed_basis_groups_byte_equal': 370, 'radial_operator_mirrors': 370,
                'diagnostics_not_physics_acceptance': diagnostics, 'tree': rb.tree_digest(a, a.root)}


def terminal_gates(log_text):
    # Anchoring excludes quoted/listed CLE text. These are native Fortran lines.
    lines = log_text.splitlines()
    outer = [x for x in lines if re.match(r'^\s*FLU2DR-TERM OUTER-GATE=PASS ', x)]
    inner = [x for x in lines if re.match(r'^\s*FLU2DR-TERM INNER-TERMINAL ', x)]
    need(len(outer) == len(inner) == 1, 'one actual strict outer and inner terminal gate required')
    fields = lambda s: dict(re.findall(r'([A-Z][A-Z0-9-]*)=\s*([^\s]+)', s))
    o, i = fields(outer[0]), fields(inner[0])
    def number(d, key):
        result = float(d[key].replace('D', 'E'))
        need(math.isfinite(result), 'finite terminal diagnostic')
        return result
    # The Fortran tolerances are REAL32 inputs; decimal log rounding is explicit.
    eps = float(format(struct.unpack('<f', struct.pack('<f', 5e-8))[0], '.8E'))
    need(1 <= int(o['IEXTF']) <= 500 and int(o['MAXOUT']) == 500 and o['EUNK-VALID'] == '1', 'outer terminal declaration')
    need(1 <= int(i['ITERF']) <= 740 and int(i['MAXINR']) == 740 and i['STATE'] == '1' and int(i['NGRP']) == 370, 'inner terminal declaration')
    need(number(o, 'KEFF') > 0, 'positive terminal keff')
    for d, error, tolerance in ((o, 'EEXT', 'EPSOUT'), (o, 'EUNK', 'EPSUNK'), (i, 'EINR', 'EPSINR')):
        need(number(d, tolerance) == eps and 0 <= number(d, error) < number(d, tolerance), 'strict terminal defect/tolerance')
    need(not any('CONVERGENCE NOT REACHED' in x for x in lines), 'unconverged output forbidden')
    return {'outer': outer[0].strip(), 'inner': inner[0].strip(), 'keff': number(o, 'KEFF')}


def flux_item(rb, a, name, group, kind, count):
    entry = a.root[name]
    need(entry[1:] == (370, 10), 'complete flux list: ' + name)
    ptr = struct.unpack('<i', a.read(entry[0]+group-1, 1))[0]
    wrapper = a.directory(ptr)
    need(set(wrapper) == {'***HANDLE***'}, 'flux list handle')
    return values(rb, a, wrapper, '***HANDLE***', kind, count)


def axial(rb, context, log_text):
    gates = terminal_gates(log_text)
    with rb._open_xsm(context/'ax_current.xsm') as a, rb._open_xsm(context/'axial_track.xsm') as t:
        rb.chars(a, a.root, 'SIGNATURE', 'L_FLUX')
        state = values(rb, a, a.root, 'STATE-VECTOR', 1, 40)
        ts = values(rb, t, t.root, 'STATE-VECTOR', 1, 40)
        need(state[0] == 370 and state[1] == ts[1] > 0 and state[10:12] == (740, 500), 'axial dimensions/caps')
        keff = values(rb, a, a.root, 'SPOT-KEFF64', 4, 1)[0]
        need(keff > 0 and keff == gates['keff'], 'stored/native terminal keff equality')
        values(rb, a, a.root, 'K-EFFECTIVE', 2, 1)
        need(rb.read_record(a, a.root, 'K-EFFECTIVE') == struct.pack('<f', keff), 'keff mirror')
        mat = values(rb, t, t.root, 'MATCOD', 1, 384)
        keys = values(rb, t, t.root, 'KEYFLX', 1, 384)
        need(all(0 <= k <= state[1] for k in keys), 'scalar flux key range')
        for group in range(1, 371):
            f64 = flux_item(rb, a, 'FLUX64', group, 4, state[1])
            f32 = flux_item(rb, a, 'FLUX', group, 2, state[1])
            need(struct.pack('<'+str(state[1])+'f', *f64) == struct.pack('<'+str(state[1])+'f', *f32), 'full flux REAL64/REAL32 mirror')
            need(all(f64[k-1] > 0 for m, k in zip(mat, keys) if m > 0 and k > 0), 'positive active scalar flux')
        need(values(rb, a, a.root, 'SPOT-X-DIMS', 1, 4) == (1, 370, 3, 1110), 'canonical state dimensions')
        need(values(rb, a, a.root, 'SPOT-X-RANK', 1, 370) == (1,)*370, 'canonical rank')
        for name, stride in (('SPOT-X-OFF', 3), ('SPOT-X-GOFF', 1), ('SPOT-X-BOFF', 8)):
            need(values(rb, a, a.root, name, 1, 371) == tuple(stride*x for x in range(371)), 'canonical offsets')
        for name, kind, count in (('SPOT-X-A', 4, 1110), ('SPOT-X-GRAM', 4, 370),
                                  ('SPOT-X-BASIS', 2, 2960), ('SPOT-X-L', 4, 1110),
                                  ('SPOT-X-PERP', 4, 1110), ('SPOT-X-GERR', 4, 1)):
            values(rb, a, a.root, name, kind, count)
        need(values(rb, a, a.root, 'SPOT-X-H', 4, 3) == (50., 50., 50.), 'canonical heights')
        need(values(rb, a, a.root, 'SPOT-X-FIXB', 1, 1) == (1,), 'canonical fixed basis')
        need(values(rb, a, a.root, 'SPOT-X-KEFF', 4, 1) == (keff,) and
             values(rb, a, a.root, 'SPOT-X-RHO', 4, 1) == (1.0/keff,), 'canonical keff/rho')
        need(values(rb, a, a.root, 'SPOT-X-NORM', 4, 1)[0] > 0, 'positive canonical normalization')
        rb.chars(a, a.root, 'SPOT-X-NID', 'NUFISS-UNIT')
        rb.chars(a, a.root, 'SPOT-X-BTYP', 'POD-FIXED')
        diagnostics = {}
        for name, entry in a.root.items():
            if name.startswith(('SPOT-GB', 'SPOT-MBAL', 'SPOT-PHI-', 'SPOT-NEG-', 'SPOT-MC-')) and entry[2] in (2, 4):
                diagnostics[name] = list(values(rb, a, a.root, name, entry[2], entry[1]//(2 if entry[2] == 4 else 1)))
        need('SPOT-GBAL' in diagnostics, 'completed SPOGBAL diagnostics required')
        return {'strict_terminal_gates': gates, 'keff64': keff, 'complete_flux_groups': 370,
                'canonical_state_complete': True, 'balance_diagnostics_not_physics_acceptance': diagnostics}


def verify_stage(label, context: Path, bindings: dict, log_text: str, checkpoint) -> dict:
    need(label in STAGES and callable(checkpoint), 'known completed stage and owning budget required')
    context = Path(context)
    checkpoint()
    rb = module(bindings, READBACK)
    previous = rb.READ_CHECK
    rb.READ_CHECK = checkpoint
    try:
        pack = bindings['inputs']['readonly_fd_inputs'][0]
        need(pack['fd'] == 101 and pack['role'] == 'current_complete_PACK', 'PACK role')
        if label == 'train':
            result = {'basis': basis(rb, context/'basis.xsm'), 'track': track(rb, context/'axial_track_unmarked.xsm'),
                      'macro_blocks': rb.verify_macro_blocks(pack['pin']['path'], context/'axial_macro.xsm'),
                      'material_mapping': rb.verify_complete_three_plane_material_mapping(pack['pin']['path'], context/'axial_track_unmarked.xsm', context/'axial_macro.xsm')}
        elif label == 'rank':
            result = {'rank_admission': module(bindings, DECKS).parse_rank_admission(log_text, 1),
                      'basis': basis(rb, context/'basis.xsm')}
            need(result['rank_admission']['classification'] == 'VALID_RANK_INPUT_PRECISION', 'rank admission')
        elif label == 'white_tracking':
            result = rb.verify_white_tracking_copy(context/'axial_track_unmarked.xsm', context/'axial_track.xsm')
        elif label == 'make_route_contract':
            result = route(rb, context/'global_rcon.xsm')
        elif label == 'initial':
            result = {'basis': basis(rb, context/'basis.xsm'), 'initial': initial(rb, context)}
        else:
            result = {'complete_original_readback': rb.verify_engineering_outputs(context, {'PACK_full_pin': pack['pin']}),
                      'additional_axial_readback': axial(rb, context, log_text)}
        checkpoint()
        return {'stage': label, 'status': 'PASS_COMPLETED_STAGE_READBACK', 'facts': result,
                'physics_qualified': False, 'full_coupled_convergence_claimed': False}
    finally:
        rb.READ_CHECK = previous
