"""Read-only failed-control diagnosis; no relink, signature edits or retry."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import runpy
import struct

HERE = Path(__file__).resolve().parent
RUN = HERE.with_name('d4a-linear-temperature-tone650-run-20260929')
ROOT = HERE.parents[2]
api = runpy.run_path(str(RUN/'run_once.py'), run_name='read_only')
sha, verify, dump = (api[k] for k in ('sha', 'verify', 'dump'))
state = json.loads((RUN/'run_status.json').read_text())
assert state['status'] == 'FAILED_NO_RETRY'
deadline = dt.datetime.fromisoformat(state['deadline_utc'])
assert dt.datetime.now(dt.timezone.utc) < deadline
pins = api['manifest'](RUN)
pins.update(json.loads((RUN/'inputs.json').read_text()))
verify(pins)


def read_macho(path):
    b = path.read_bytes()
    magic, cpu, subtype, filetype, ncmds, sz, flags, reserved = struct.unpack_from('<8I', b)
    assert magic == 0xfeedfacf and cpu == 0x100000c and filetype == 2
    commands, sections, special = [], [], {}
    pos = 32
    for i in range(ncmds):
        cmd, size = struct.unpack_from('<2I', b, pos)
        commands.append((cmd, pos, b[pos:pos+size]))
        if cmd == 0x19:
            seg = struct.unpack_from('<II16s4Q4I', b, pos)
            name = seg[2].rstrip(b'\0').decode()
            if name == '__LINKEDIT': special['linkedit_filesize'] = (pos+48, pos+56)
            for j in range(seg[9]):
                off = pos+72+80*j
                s = struct.unpack_from('<16s16s2Q8I', b, off)
                key = s[1].rstrip(b'\0').decode()+','+s[0].rstrip(b'\0').decode()
                zero = s[8] & 0xff in (1, 12, 18)
                payload = None if zero else b[s[4]:s[4]+s[3]]
                if payload is not None: assert len(payload) == s[3]
                sections.append((key, b[off:off+80], payload))
        elif cmd == 0x1b: special['uuid'] = (pos+8, pos+24)
        elif cmd == 0x1d:
            offset, length = struct.unpack_from('<2I', b, pos+8)
            special['signature_size'] = (pos+12, pos+16)
            special['signature'] = (offset, length)
        pos += size
    assert pos == 32+sz
    offset, length = special['signature']
    assert offset+length == len(b)
    magic, siglen, count = struct.unpack_from('>3I', b, offset)
    assert magic == 0xfade0cc0 and siglen <= length
    assert not any(b[offset+siglen:offset+length])
    code = []
    for i in range(count):
        kind, relative = struct.unpack_from('>2I', b, offset+12+8*i)
        start = offset+relative
        magic, bloblen = struct.unpack_from('>2I', b, start)
        if magic != 0xfade0c02: continue
        header = struct.unpack_from('>9I4B', b, start)
        _, _, version, flags, hash_off, ident_off, specials, slots, limit, hash_size, hash_type, platform, page = header
        assert specials == 0 and start+hash_off+slots*hash_size <= start+bloblen
        code.append(dict(identifier=b[start+ident_off:].split(b'\0',1)[0].decode(),
            flags=flags, page_slots=slots, code_limit=limit, hash_size=hash_size,
            hash_type=hash_type, page_size_log2=page,
            hashes=[b[start+hash_off+j*hash_size:start+hash_off+(j+1)*hash_size] for j in range(slots)]))
    assert len(code) == 1
    return b, commands, sections, special, code[0]


control = RUN/'build/Dragon_control'
original = ROOT/'validation/artifacts/d4a-scattering-mesh12-picard-runtime-20260925/Dragon'
new, nc, ns, nm, nd = read_macho(control)
old, oc, os, om, od = read_macho(original)
assert sha(original) == api['DRAGON_SHA']
assert len(nc) == len(oc) and len(ns) == len(os)
sections = []
for (name, desc, payload), (oldname, olddesc, oldpayload) in zip(ns, os):
    assert (name, desc, payload) == (oldname, olddesc, oldpayload)
    sections.append(dict(section=name, bitwise_identical=True,
        file_bytes=0 if payload is None else len(payload),
        sha256=None if payload is None else hashlib.sha256(payload).hexdigest()))
assert nm['signature'][0] == om['signature'][0]
changed = []
for (cmd, pos, raw), (oldcmd, oldpos, oldraw) in zip(nc, oc):
    assert (cmd, pos) == (oldcmd, oldpos)
    if raw != oldraw: changed.append(dict(index=len([x for x in nc if x[1] < pos]), command=hex(cmd)))
assert [x['command'] for x in changed] == ['0x19', '0x1b', '0x1d']
ignore = []
for name in ('linkedit_filesize', 'uuid', 'signature_size'):
    assert nm[name] == om[name]
    ignore.extend(range(*nm[name]))
ignore = set(ignore)
unexpected = [i for i,(x,y) in enumerate(zip(new[:nm['signature'][0]],old[:om['signature'][0]])) if x != y and i not in ignore]
assert not unexpected
newhashes, oldhashes = nd.pop('hashes'), od.pop('hashes')
different_pages = [i for i,(x,y) in enumerate(zip(newhashes,oldhashes)) if x != y]
assert len(newhashes) == len(oldhashes) and different_pages == [0]
assert nd['identifier'] == 'Dragon_control' and od['identifier'] == 'Dragon_scattering_probe'
assert not (RUN/'build/LIBDRA.o').exists() and not (RUN/'material').exists()
verify(pins)
assert dt.datetime.now(dt.timezone.utc) < deadline
result = dict(status='CONTROL_RELINK_METADATA_MISMATCH_NO_MATERIAL_EXECUTION',
    original_controller_status_preserved=state['status'], elapsed_s=state['elapsed_s_including_cleanup'],
    run_manifest_sha256=sha(RUN/'result.sha256'), checked_files=len(pins),
    control_sha256=sha(control), original_sha256=sha(original),
    all_sections_exact=sections, changed_load_commands=changed,
    differences_before_signature_confined_to=['LINKEDIT filesize', 'UUID', 'CODE_SIGNATURE datasize'],
    control_code_directory=nd, original_code_directory=od, differing_signature_page_indices=different_pages,
    candidate_compilations=0, candidate_material_runs=0, retries=0,
    production_files_unchanged=True, reviewed_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
    deadline_utc=deadline.isoformat(),
    limits=['Only the saved unmodified control is compared; no candidate was built or run.',
            'No binary/header/signature was patched, and the failed controller is not reclassified as success.',
            'Full executable hash includes output-name-dependent signing metadata.',
            'No conclusion about linear interpolation or new material accuracy follows.'])
dump(HERE/'review.json', result)
with (HERE/'result.sha256').open('x') as f:
    for p in (Path(__file__), HERE/'review.json'): f.write(f'{sha(p)}  {p.name}\n')
print(json.dumps(result, indent=2))
