"""Prepare the collision-kernel binary and independent 3-D source spectrum proposal."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from d4a_3d_reference_xs import ART, file_hash, fission_rates, material_audit, original_xs


OUT = ART / "d4a-independent-3d-20261121"
SCRATCH = Path("/private/tmp/spot-d4a-3d-20261121")


def save_json(path, data):
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        stream.write(json.dumps(data, indent=2, allow_nan=False)+"\n")
        tmp = Path(stream.name)
    tmp.replace(path)


def source_proposal(fission):
    fuel = fission[[3, 9, 15]]
    strength = fuel.sum(axis=2)
    spectrum = np.divide(fuel, strength[...,None], out=np.zeros_like(fuel),
                         where=strength[...,None] > 0.)
    # Average over emitting incident energies only, independently in each floor.
    # Each participating normalized spectrum is thus supported by the proposal.
    proposal = spectrum.sum(axis=1)/(strength > 0.).sum(axis=1)[:,None]
    proposal /= proposal.sum(axis=1, keepdims=True)
    if np.any((spectrum > 0.) & (proposal[:,None,:] == 0.)):
        raise ValueError("A physical fission birth is absent from the proposal")
    # Pairwise floating-point sums across the 370 bins introduce roundoff.
    sum_tolerance = 2*np.ceil(np.log2(fission.shape[-1]))*np.finfo(np.float64).eps
    np.testing.assert_allclose(spectrum.sum(axis=2), strength > 0., atol=sum_tolerance, rtol=0)
    np.testing.assert_allclose(proposal.sum(axis=1), 1., atol=sum_tolerance, rtol=0)
    weights = np.divide(spectrum, proposal[:, None, :], out=np.zeros_like(spectrum),
                        where=proposal[:,None,:] > 0.)
    checks = {"emitting_incident_groups_per_fuel": (strength > 0.).sum(axis=1).tolist(),
              "outgoing_groups_supported_per_fuel": (proposal > 0.).sum(axis=1).tolist(),
              "max_Fnormalized_over_q_per_fuel": weights.max(axis=(1,2)).tolist()}
    return proposal, spectrum, checks


def prepare(scratch, evidence):
    scratch.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    t, s, f, identity = original_xs()
    rates = fission_rates()
    audit = material_audit(t, s, f, rates, identity)
    q, normalized, checks = source_proposal(f)
    raw = scratch / "physics.bin"
    spectra = scratch / "physics.npz"
    fields = {"total": t, "P0": s[...,0], "P1": s[...,1], "fission_row_sum": f.sum(axis=2),
              "nu_fission_rate": rates, "q": q}
    layout = {}
    with NamedTemporaryFile(dir=scratch, delete=False) as stream:
        tmp = Path(stream.name)
        for name, field in fields.items():
            contiguous = np.ascontiguousarray(field, dtype="<f8")
            layout[name] = {"offset_bytes": stream.tell(), "shape": list(contiguous.shape),
                            "sha256": hashlib.sha256(contiguous.view("u1")).hexdigest()}
            stream.write(contiguous.data)
    # Check C-order, endianness and byte offsets against what the program will read.
    with tmp.open("rb") as stream:
        for name, field in fields.items():
            if stream.tell() != layout[name]["offset_bytes"]:
                raise ValueError(f"Payload offset mismatch for {name}")
            actual = np.fromfile(stream, "<f8", field.size).reshape(field.shape)
            np.testing.assert_array_equal(actual, field)
        if stream.read(1):
            raise ValueError("Unexpected bytes after q")
    tmp.replace(raw)
    with NamedTemporaryFile(dir=scratch, delete=False) as stream:
        tmp = Path(stream.name)
        np.savez_compressed(stream, q=q, fspectrum=normalized)
    with np.load(tmp, allow_pickle=False) as loaded:
        np.testing.assert_array_equal(loaded["q"], q)
        np.testing.assert_array_equal(loaded["fspectrum"], normalized)
    tmp.replace(spectra)
    save_json(evidence/"material.json", audit)
    manifest = dict(format="physics.bin: little-endian float64 in C order, [mix, incident, outgoing], no header; "
                           "physics.npz: q[3,370], fspectrum[3,370,370], bottom to top",
                    source_sha256=identity["macro_sha256"], binary_layout=layout, birth_proposal=checks,
                    payloads={p.name:dict(sha256=file_hash(p), bytes=p.stat().st_size) for p in (raw,spectra)})
    save_json(evidence/"physics_pack.json", manifest)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch", type=Path, default=SCRATCH)
    parser.add_argument("--evidence", type=Path, default=OUT)
    args = parser.parse_args()
    print(json.dumps(prepare(args.scratch, args.evidence)["birth_proposal"], indent=2))
