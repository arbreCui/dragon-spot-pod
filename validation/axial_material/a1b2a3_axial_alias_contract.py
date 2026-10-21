"""Pure deck correction and read-only linkage checks for the axial successor.

Only eight identifier tokens change. File names, numerical parameters, saved
initialization and the original FLU name checks remain unchanged.
"""
from __future__ import annotations

from collections import Counter
import hashlib
from pathlib import Path
import re

import a1b2a3_rebuilt_preflight as pf
import a1b2a3_bounded_readback as readback

ORIGINAL_AXIAL_SHA = '22f6d143e4c41e445aef0ff05d92a7e4229297ecca7d93110d7d14185297b527'
ORIGINAL_INITIAL_SHA = 'd2b61141cf0f3af9f5110a3cddd8ed80a289c79623e2f952717b410b89e2f0b9'
BINDING_SHA = 'c0075e482b0f9d12bda566b797167aecbd0fe60c1ac284710b6ea86d5e608e58'
BINDING_PATH = pf.ROOT / 'validation/artifacts/a1b2a3-rebuilt-preflight-20261021/local_bindings.json'
ALIASES = {'MACROLIB3': 'MACRO', 'TRACK_AX': 'AXTRACK'}
LINKS = {'LINK.MACRO': 'MACRO', 'LINK.TRACK': 'AXTRACK'}

# This intentionally accepts only the small grammar of the two fixed decks.
# Quoted text is one token, so strings cannot impersonate identifiers/calls.
TOKEN = re.compile(
    r"(?P<space>\s+)|(?P<string>'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\")|"
    r"(?P<identifier>[A-Za-z_][A-Za-z0-9_-]*:?)|"
    r"(?P<number>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][+-]?\d+)?)|"
    r"(?P<symbol>:=|::|[;:.])")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def tokens(text):
    need(type(text) is str and text.isascii(), 'ASCII CLE deck required')
    result, offset = [], 0
    while offset < len(text):
        match = TOKEN.match(text, offset)
        need(match is not None, 'unsupported or malformed CLE token at ' + str(offset))
        if match.lastgroup != 'space':
            result.append((match.lastgroup, match.group(), match.start(), match.end()))
        offset = match.end()
    return result


def derive_bytes(raw):
    need(type(raw) is bytes and hashlib.sha256(raw).hexdigest() == ORIGINAL_AXIAL_SHA,
         'exact sealed predecessor axial deck required')
    text = raw.decode('ascii')
    pieces, counts, offset = [], Counter(), 0
    for kind, value, begin, end in tokens(text):
        if kind == 'identifier' and value in ALIASES:
            pieces.extend((text[offset:begin], ALIASES[value]))
            counts[value] += 1
            offset = end
    pieces.append(text[offset:])
    need(counts == {'MACROLIB3': 4, 'TRACK_AX': 4}, 'exact eight alias tokens required')
    corrected = ''.join(pieces).encode('ascii')
    need(not any(kind == 'identifier' and value in ALIASES
                 for kind, value, *_ in tokens(corrected.decode('ascii'))), 'old alias remains')
    return corrected


def pinned_bytes(pin):
    pf.stable_pin(pin['path'], expected=pin)
    data = Path(pin['path']).read_bytes()
    need(hashlib.sha256(data).hexdigest() == pin['sha256'] and len(data) == pin['size_bytes'],
         'pinned deck bytes changed')
    pf.stable_pin(pin['path'], expected=pin)
    return data


def derive_deck(original_deck_pin):
    return derive_bytes(pinned_bytes(original_deck_pin))


def statements(text):
    result, current = [], []
    for kind, value, *_ in tokens(text):
        if kind == 'symbol' and value == ';':
            result.append(current)
            current = []
        else:
            current.append(value)
    if current:
        result.append(current)
    return result


def declarations(rows):
    by_path, by_name = {}, {}
    for row in rows:
        if row and row[0] == 'XSM_FILE':
            need(len(row) == 5 and row[2:4] == ['::', 'FILE'] and
                 re.fullmatch(r'[A-Z_][A-Z0-9_]{0,11}', row[1]) and
                 len(row[4]) >= 2 and row[4][0] == row[4][-1] == "'",
                 'ordinary complete XSM declaration required')
            path, name = row[4][1:-1], row[1]
            need(path not in by_path and name not in by_name, 'duplicate XSM declaration')
            by_path[path], by_name[name] = name, path
    return by_path


def call(rows, module):
    found = [row for row in rows if len(row) >= 3 and row[1:3] == [':=', module]]
    need(len(found) == 1 and '::' in found[0], 'one actual module call required: ' + module)
    row = found[0]
    return row[0], row[3:row.index('::')]


def parse_contract(initial_text, axial_text, saved_links):
    initial_rows, axial_rows = statements(initial_text), statements(axial_text)
    initial, axial = declarations(initial_rows), declarations(axial_rows)
    need(type(saved_links) is dict and saved_links == LINKS, 'saved initial LINK.MACRO/TRACK mismatch')
    initial_paths = {'./axial_macro.xsm': 'MACRO', './axial_track.xsm': 'AXTRACK',
                     './initial_system.xsm': 'SYSOUT', './basis.xsm': 'BASIS',
                     './global_rcon.xsm': 'GRCON', './plane3_rcon.xsm': 'RCON3',
                     '/dev/fd/101': 'PACK', '/dev/fd/102': 'RCON1', '/dev/fd/103': 'RCON2'}
    axial_paths = {'./axial_macro.xsm': 'MACRO', './axial_track.xsm': 'AXTRACK',
                   './initial_system.xsm': 'SYSTEM_NEXT', './ax_current.xsm': 'AX_OUT'}
    need(initial == initial_paths and axial == axial_paths, 'cross-stage file/name declaration mismatch')
    need(call(initial_rows, 'SPOOPP64:') == ('SYSOUT',
        ['MACRO', 'AXTRACK', 'PACK', 'BASIS', 'GRCON', 'RCON1', 'RCON2', 'RCON3']),
        'initial producer operand names/order mismatch')
    expected = {'FLU:': ['MACRO', 'AXTRACK', 'SYSTEM_NEXT'],
                'SPOGBAL:': ['AX_CURRENT', 'AXTRACK', 'SYSTEM_NEXT', 'MACRO'],
                'SPOSTATE:': ['AX_CURRENT', 'AXTRACK', 'SYSTEM_NEXT', 'MACRO']}
    for module, arguments in expected.items():
        need(call(axial_rows, module) == ('AX_CURRENT', arguments), 'axial consumer names/order mismatch: ' + module)
    need(sum(row == ['AX_OUT', ':=', 'AX_CURRENT'] for row in axial_rows) == 1,
         'one final persistent output assignment required')
    return dict(status='PASS_CROSS_STAGE_OBJECT_NAMES', saved_links=dict(saved_links),
                producer='SPOOPP64:', consumers=expected,
                initial_file_roles=initial_paths, axial_file_roles=axial_paths)


def validate(original_deck_pin, corrected_deck_pin, initial_system_pin,
             checkpoint=lambda: None, bindings=None):
    need(callable(checkpoint), 'read-only resource checkpoint required')
    checkpoint()
    binding_pin = pf.stable_pin(BINDING_PATH)
    need(binding_pin['sha256'] == BINDING_SHA, 'sealed runtime/input binding required')
    actual_bindings = pf.read_json(binding_pin)
    if bindings is None:
        bindings = actual_bindings
    need(pf.same_json(bindings, actual_bindings), 'exact original bindings required')
    need(pf.same_json(original_deck_pin, bindings['prepared_inputs']['axial.x2m']['prepared']),
         'original axial input role changed')
    initial_deck_pin = bindings['prepared_inputs']['initial.x2m']['prepared']
    need(initial_deck_pin['sha256'] == ORIGINAL_INITIAL_SHA, 'sealed initial deck required')
    initial_text = pinned_bytes(initial_deck_pin).decode('ascii')
    original = pinned_bytes(original_deck_pin)
    corrected = pinned_bytes(corrected_deck_pin)
    need(corrected == derive_bytes(original), 'only eight alias identifiers may change')
    pf.stable_pin(initial_system_pin['path'], expected=initial_system_pin)
    rb = readback.module(bindings, readback.READBACK)
    previous = rb.READ_CHECK
    rb.READ_CHECK = checkpoint
    try:
        with rb._open_xsm(initial_system_pin['path']) as a:
            rb.chars(a, a.root, 'SIGNATURE', 'L_PIJ')
            rb.chars(a, a.root, 'SPOT-BTYPE', 'POD-FIXED')
            links = {}
            for name in LINKS:
                need(a.root[name][1:] == (3, 3), 'typed twelve-character system link required: ' + name)
                raw = rb.read_record(a, a.root, name)
                text = raw.decode('ascii').rstrip(' ')
                need(raw == text.ljust(12).encode('ascii'), 'canonical padded system link required')
                links[name] = text
            names = parse_contract(initial_text, corrected.decode('ascii'), links)
    finally:
        rb.READ_CHECK = previous
    pf.stable_pin(initial_system_pin['path'], expected=initial_system_pin)
    checkpoint()
    return dict(status='PASS_AXIAL_ALIAS_CONTRACT', original_axial_sha256=original_deck_pin['sha256'],
                corrected_axial_sha256=corrected_deck_pin['sha256'],
                initial_system_sha256=initial_system_pin['sha256'],
                initial_deck_sha256=initial_deck_pin['sha256'], identifier_changes=8,
                replacements={'MACROLIB3': {'to': 'MACRO', 'count': 4},
                              'TRACK_AX': {'to': 'AXTRACK', 'count': 4}},
                numerical_parameters_and_paths_unchanged=True,
                cross_stage_names=names, new_native_process_started=False)
