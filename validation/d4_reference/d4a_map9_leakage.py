"""Read corrected D4-A CLOSED/9 endpoints, RETURNED/9 balance and the CE statepoint."""

import json
from pathlib import Path
import sys

import h5py
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "validation/axial_material"))
from aaa_shared_current_field import digest, list_handles, read_array, _open_xsm
from aaa_shared_momentum_report import write_atomically

ART = ROOT / "validation/artifacts"
MAP = ART / "d4a-scattering-mesh12-picard-map9-20260928"
FINAL = ART / "d4a-scattering-mesh12-map9-final-observables-20260929"
CE = ART / "d4a-corrected-ce-production-20260923"
NG, NR, NZ, SN = 370, 132, 12, 8


def manifest_hash(path, name):
    records = {p: h for h, p in (line.split(maxsplit=1) for line in path.read_text().splitlines())}
    return records[name]


def axial_endpoints():
    with _open_xsm(FINAL / "initial_axial_track.xsm") as x:
        def track(name, shape, kind):
            return read_array(x, x.root, name, shape, kind)

        key = track("KEYFLX$ANIS", (3, NR, NZ), 1) - 1
        np.testing.assert_array_equal(key[0]+1, track("KEYFLX", (NR, NZ), 1))
        np.testing.assert_array_equal(track("NCODE", 2, 1), [1, 1])
        np.testing.assert_array_equal(track("ZCODE", 2, 2), [0, 0])
        mu = track("U", SN, 2).astype(float)
        w = track("W", SN, 2).astype(float)
        pl = track("PL", (SN, 3), 2).astype(float)
        np.testing.assert_array_equal(pl[:, 1], mu)
        area = track("AREA2D", NR, 2).astype(float)
        volume = track("VOLUME", (NR, NZ), 2).astype(float)
        mat = track("MATCOD", (NR, NZ), 1) - 1
    with _open_xsm(FINAL / "initial_axial_macrolib.xsm") as x:
        nu = np.stack([read_array(x, x.directory(o), "NUSIGF", (32, 18), 2).astype(float).sum(axis=0)
                       for o, _, _ in list_handles(x, x.root, "GROUP", NG)])
    with _open_xsm(MAP / "closed_axial.xsm") as x:
        k = read_array(x, x.root, "SPOT-KEFF64", 1, 4).item()
        raw = np.stack([np.frombuffer(x.read(o, n), "<f8") for o, n, _ in list_handles(x, x.root, "FLUX64", NG)])
        legacy_phi = np.stack([np.frombuffer(x.read(o, n), "<f4")[key[0]]
                               for o, n, _ in list_handles(x, x.root, "FLUX", NG)])
    norm = float((nu[:, mat] * legacy_phi * volume).sum())
    scalar_count = key.size
    current_end = scalar_count + NR*(NZ+1)
    slots = raw[:, scalar_count:current_end].reshape(NG, NR, NZ+1)
    lower = raw[:, current_end:].reshape(NG, NR, SN)
    incoming = float(abs(lower[:, :, mu>0]).max())
    if incoming > 1e-13 * abs(lower).max():
        raise ValueError("Lower vacuum inflow exceeds numerical roundoff")
    face = np.einsum("grn,n,nl->lgr", lower, w, pl)
    first = np.einsum("lgr,r->l", face, area)
    err = float(abs(face[1] - slots[:, :, 0]).max())
    for layer in range(NZ):
        face = 2 * raw[:, key[:, :, layer]].transpose(1, 0, 2) - face
        err = max(err, float(abs(face[1] - slots[:, :, layer+1]).max()))
    if err > 1e-12 * abs(slots).max():
        raise ValueError("Reconstructed group/region current differs from stored slot")
    last = np.einsum("lgr,r->l", face, area)
    ends = {}
    for end, sign, moment in (("bottom", -1, first), ("top", 1, last)):
        scalar, current = moment[0], sign*moment[1]
        ends[end] = dict(normalized_outgoing_scalar=scalar*k/norm, normalized_outward_current=current*k/norm,
                         mean_outgoing_cosine=current/scalar)
    return dict(k=k, fission_norm=norm, ends=ends, current_slots_checked=slots.size,
                max_abs_current_slot_error=err, max_abs_lower_incoming_angular_flux=incoming,
                normalization="k/F times full-area integral; F uses stored REAL32 scalar mirror in REAL64 arithmetic.")


def radial_budget():
    planes = []
    with _open_xsm(MAP/"candidate_radial.xsm") as x:
        def items(d, name, count):
            return [x.directory(o) for o, _, _ in list_handles(x, d, name, count)]

        def read(d, name):
            o, n, kind = d[name]
            return np.frombuffer(x.read(o, n), {1:"<i4", 2:"<f4", 4:"<f8"}[kind])

        def vectors(directory, name):
            handles = list_handles(x, directory, name, NG)
            if any((length, kind) != (288, 4) for _, length, kind in handles):
                raise ValueError("Invalid radial group vector " + name)
            return np.stack([np.frombuffer(x.read(o, n), "<f8") for o, n, _ in handles])

        sections = [items(x.root, name, 3) for name in ("TRACK","SYSTEM","FLUX","MICROLIB2")]
        for tr, sy, fl, lib in zip(*sections, strict=True):
            mat, key = read(tr, "MATCOD")-1, read(tr, "KEYFLX")-1
            vol = read(tr, "VOLUME").astype(float)
            np.testing.assert_array_equal(read(tr, "ALBEDO"), np.ones(6))
            np.testing.assert_array_equal(read(tr, "BC-REFL+TRAN"), np.arange(1, 13))
            np.testing.assert_array_equal(read(sy, "SPOT-L1-RAW"), [1])
            authority = x.directory(fl["SPOT-R64"][0])
            np.testing.assert_array_equal(read(authority, "EPOCH"), [9])
            phi = vectors(authority, "FLUX")[:, key]
            source = vectors(authority, "QFISS")[:, key] @ vol
            leak = read(fl, "LEAK1D64") * (phi @ vol)
            volume_flux = np.stack([phi[:, mat==m] @ vol[mat==m] for m in range(6)])
            macro = x.directory(lib["MACROLIB"][0])
            net_removal = []
            for g, (system, group) in enumerate(zip(items(sy, "GROUP", NG), items(macro, "GROUP", NG), strict=True)):
                total = read(system, "DRAGON-TXSC")[1:].astype(float)
                self_scatter = read(system, "SPOT-S0-PHYS")[1:]
                np.testing.assert_array_equal(self_scatter, read(system, "DRAGON-S0XSC")[1:])
                removal = (total-self_scatter) @ volume_flux[:, g]
                scatter = read(group, "SCAT00")
                packed = zip(read(group, "NJJS00"), read(group, "IJJS00"), read(group, "IPOS00"), strict=True)
                for m, (n, last, offset) in enumerate(packed):
                    donors = last-1-np.arange(n)
                    other = donors != g
                    removal -= volume_flux[m, donors[other]] @ scatter[offset-1:offset-1+n][other]
                net_removal.append(removal)
            residual = np.asarray(net_removal) + leak - source
            planes.append(dict(plane=len(planes)+1, frozen_fission=float(source.sum()),
                               net_removal=float(np.sum(net_removal)), axial_loss=float(leak.sum()), boundary_net=0.,
                               absolute_residual_sum_over_frozen_source=float(abs(residual).sum()/source.sum())))
    return dict(rows=NG*len(planes), planes=planes)


def main():
    files = {}
    for name in ("initial_axial_track.xsm", "initial_axial_macrolib.xsm"):
        files[FINAL/name] = manifest_hash(MAP/"input_manifest.sha256", name)
    for name in ("closed_axial.xsm", "candidate_radial.xsm"):
        files[MAP/name] = manifest_hash(MAP/"output_manifest.sha256", name)
    statepoint = CE/"statepoint.300.h5"
    files[statepoint] = manifest_hash(CE/"result_receipt.sha256", statepoint.name)
    if any(digest(path) != expected for path, expected in files.items()):
        raise ValueError("An archived field, reader or reference differs from its sealed identity")
    spot = axial_endpoints()
    with h5py.File(statepoint, "r") as h:
        if int(h["n_realizations"][()]) != 200 or h["energy_mode"][()] != b"continuous-energy":
            raise ValueError("Unexpected CE statepoint")
        np.testing.assert_array_equal(h["tallies/tally 1/score_bins"][()], [b"nu-fission"])
        ce_k = float(h["k_combined"][0])
        _, leakage_sum, squares = h["global_tallies"][3]
        ce_leak = float(leakage_sum / 200)
        sem = float(np.sqrt((squares/200-ce_leak**2)/199))
    spot_leak = sum(value["normalized_outward_current"] for value in spot["ends"].values())
    dk = 1e5*(1/ce_k-1/spot["k"])
    leak_term = 1e5*(ce_leak/ce_k-spot_leak/spot["k"])
    rest = 1e5*((1-ce_leak)/ce_k-(1-spot_leak)/spot["k"])
    np.testing.assert_allclose(leak_term+rest, dk, atol=3e-11, rtol=0)
    result = dict(spot=spot, ce=dict(k=ce_k, total_leakage=ce_leak, total_leakage_sem=sem,
                                     active_batches=200, normalization="leaked/starting source weight"),
                  leakage_difference_percentage_points=100*(spot_leak-ce_leak),
                  combined_k_bookkeeping_pcm=dict(leakage=leak_term, remainder=rest, total=dk),
                  radial_fixed_source_balance=radial_budget(),
                  scope="The leakage ledger partitions 1/k as l/k + (1-l)/k. The remainder is unmeasured. "
                        "The radial frozen-source equation has solver-enforced group rebalance. "
                        "Neither calculation isolates a causal eigenvalue shift or independently measures absorption.",
                  sources={str(path.relative_to(ROOT)):sha for path, sha in files.items()})
    out = ART / "d4a-map9-reassessment-20261121/leakage.json"
    out.parent.mkdir(exist_ok=True)
    write_atomically(out, json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
