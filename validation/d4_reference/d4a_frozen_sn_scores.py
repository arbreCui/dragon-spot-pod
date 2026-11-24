"""Score a saved D4-A fixed-radial axial field against CLOSED/9 and corrected CE."""

import argparse
import json
from pathlib import Path

import numpy as np

from d4a_map9_leakage import (
    ART, FINAL, NG, NR, NZ, _open_xsm, digest, list_handles, manifest_hash,
    read_array, write_atomically,
)


BASE_TRACK = FINAL / "initial_axial_track.xsm"
BASE_MACRO = FINAL / "initial_axial_macrolib.xsm"
REFERENCE = ART / "d4a-map9-reassessment-20261121"
NMOM = 3


def track_arrays(path, expected_sn):
    fixed_records = {
        "KEYFLX$ANIS": ((NMOM, NR, NZ), 1), "KEYFLX": ((NR, NZ), 1),
        "NCODE": (2, 1), "ZCODE": (2, 2), "AREA2D": (NR, 2),
        "VOLUME": ((NR, NZ), 2), "MATCOD": ((NR, NZ), 1),
        "VOL1D": (NZ, 2), "MAT1D": (NZ, 1),
    }
    with _open_xsm(path) as x, _open_xsm(BASE_TRACK) as original:
        data = {}
        for name, (shape, kind) in fixed_records.items():
            data[name] = read_array(x, x.root, name, shape, kind)
            np.testing.assert_array_equal(data[name], read_array(original, original.root, name, shape, kind))
        state = read_array(x, x.root, "STATE-VECTOR", 40, 1)
        sn = int(state[14])
        if sn not in (8, 16) or (expected_sn is not None and sn != expected_sn):
            raise ValueError(f"Unexpected angular quadrature SN{sn}")
        count = NMOM*NR*NZ + NR*(NZ+1) + NR*sn
        np.testing.assert_array_equal(state[[0, 1, 5, 6, 10, 11, 15]],
                                      [NR*NZ, count, NR, NZ, NMOM*NR*NZ, NR*(NZ+1), NMOM])
        mu = read_array(x, x.root, "U", sn, 2).astype(float)
        w = read_array(x, x.root, "W", sn, 2).astype(float)
        pl = read_array(x, x.root, "PL", (sn, NMOM), 2).astype(float)
    np.testing.assert_array_equal(data["NCODE"], [1, 1])
    np.testing.assert_array_equal(data["ZCODE"], [0, 0])
    np.testing.assert_array_equal(data["VOL1D"], np.full(NZ, 12.5))
    np.testing.assert_array_equal(data["MAT1D"], np.repeat([1, 2, 3], 4))
    nodes, weights = np.polynomial.legendre.leggauss(sn)
    np.testing.assert_allclose(mu, nodes, rtol=1e-6, atol=1e-7)
    np.testing.assert_allclose(w, weights, rtol=1e-6, atol=1e-7)
    np.testing.assert_allclose(pl, np.polynomial.legendre.legvander(mu, 2), rtol=1e-6, atol=1e-7)
    return data, mu, w, pl, count


def score(track_path, flux_path, macro_path=BASE_MACRO, expected_sn=None):
    inputs = {name: {"path": str(path), "sha256": digest(path)} for name, path in
              (("track", track_path), ("flux", flux_path), ("macro", macro_path))}
    manifest = FINAL / "observables.sha256"
    if (digest(BASE_TRACK) != manifest_hash(manifest, BASE_TRACK.name) or
            inputs["macro"]["sha256"] != manifest_hash(manifest, BASE_MACRO.name)):
        raise ValueError("Geometry or macroscopic library differs from the archived reference")
    geom, mu, w, pl, count = track_arrays(track_path, expected_sn)
    key = geom["KEYFLX$ANIS"] - 1
    area, volume = geom["AREA2D"].astype(float), geom["VOLUME"].astype(float)
    mat = geom["MATCOD"] - 1
    with _open_xsm(macro_path) as x:
        nu = np.stack([read_array(x, x.directory(o), "NUSIGF", (32, 18), 2).astype(float).sum(axis=0)
                       for o, _, _ in list_handles(x, x.root, "GROUP", NG)])
    with _open_xsm(flux_path) as x:
        k = read_array(x, x.root, "SPOT-KEFF64", 1, 4).item()
        double = list_handles(x, x.root, "FLUX64", NG)
        single = list_handles(x, x.root, "FLUX", NG)
        if (any((n, kind) != (2*count, 4) for _, n, kind in double) or
                any((n, kind) != (count, 2) for _, n, kind in single)):
            raise ValueError("Angular field records do not match the supplied track")
        raw = np.stack([np.frombuffer(x.read(o, n), "<f8") for o, n, _ in double])
        phi = np.stack([np.frombuffer(x.read(o, n), "<f4")[key[0]] for o, n, _ in single])
    if not (np.isfinite(raw).all() and np.isfinite(k) and k > 0):
        raise ValueError("Missing or invalid eigenfield")
    np.testing.assert_array_equal(phi, raw[:, key[0]].astype("<f4"))
    zone_fission = (nu[:, mat] * phi * volume).sum(axis=(0, 1)).reshape(3, 4).sum(axis=1)
    if not np.all(zone_fission > 0):
        raise ValueError("Nonpositive zone-integrated ν-fission")
    norm = float(zone_fission.sum())
    shares = zone_fission/norm
    current_end = key.size + NR*(NZ+1)
    slots = raw[:, key.size:current_end].reshape(NG, NR, NZ+1)
    lower = raw[:, current_end:].reshape(NG, NR, mu.size)
    incoming = float(np.abs(lower[:, :, mu > 0]).max())
    if incoming > 1e-13*np.abs(lower).max():
        raise ValueError("Unexpected nonzero lower-face vacuum inflow")
    face = np.einsum("grn,n,nl->lgr", lower, w, pl)
    bottom_scalar = float(np.einsum("gr,r->", face[0], area))
    err = float(np.abs(face[1] - slots[:, :, 0]).max())
    for z in range(NZ):
        face = 2*raw[:, key[:, :, z]].transpose(1, 0, 2) - face
        err = max(err, float(np.abs(face[1] - slots[:, :, z+1]).max()))
    if err > 1e-12*np.abs(slots).max():
        raise ValueError("Diamond reconstruction and stored axial currents disagree")
    top_scalar = float(np.einsum("gr,r->", face[0], area))
    ends = {}
    for end, z, sign, scalar in (("bottom", 0, -1, bottom_scalar), ("top", NZ, 1, top_scalar)):
        outward = slots[:, :, z] * (sign*area*k/norm)
        current = float(outward.sum())
        ends[end] = dict(normalized_outward_current=current, normalized_outgoing_scalar=scalar*k/norm,
                         mean_outgoing_cosine=current/(scalar*k/norm),
                         positive_outward_current=float(outward[outward > 0].sum()),
                         negative_outward_current=float(outward[outward < 0].sum()),
                         negative_group_region_slots=int(np.count_nonzero(outward < 0)))
    total = sum(row["normalized_outward_current"] for row in ends.values())
    leakage_file, comparison_file = REFERENCE / "leakage.json", REFERENCE / "comparison.json"
    leakage = json.loads(leakage_file.read_text())
    comparison = json.loads(comparison_file.read_text())
    original, ce = leakage["spot"], leakage["ce"]
    old_total = sum(end["normalized_outward_current"] for end in original["ends"].values())
    old_shares = np.asarray(comparison["shape"]["spot_zone_fractions"])
    ce_shares = np.asarray(comparison["shape"]["ce_zone_fractions"])
    dk = 1e5*(1/ce["k"] - 1/k)
    allowance = comparison["balance"]["ce_allowance_pcm"]
    return dict(sn=int(mu.size), k=k, fission_norm=norm, ends=ends, total_outward_current=total,
                zone_fractions=shares.tolist(), current_slots_checked=int(slots.size),
                max_abs_current_slot_error=err, max_abs_lower_incoming_angular_flux=incoming,
                vs_closed9=dict(reactivity_difference_pcm=1e5*(1/original["k"] - 1/k),
                                end_current_difference_pp={e: 100*(v["normalized_outward_current"] -
                                                          original["ends"][e]["normalized_outward_current"])
                                                          for e, v in ends.items()},
                                total_leakage_difference_pp=100*(total - old_total),
                                zone_share_difference_pp=(100*(shares-old_shares)).tolist()),
                vs_ce=dict(reactivity_difference_pcm=dk, allowance_pcm=allowance,
                           inside_k_allowance=bool(abs(dk) <= allowance),
                           total_leakage_difference_pp=100*(total-ce["total_leakage"]),
                           ce_total_leakage_sem_pp=100*ce["total_leakage_sem"],
                           zone_share_difference_pp=(100*(shares-ce_shares)).tolist()),
                normalization="End currents are signed outward over the full area times k/F. F is integrated "
                              "nu-fission from the REAL32 scalar mirror in REAL64. CE scores total leakage per "
                              "source particle only. Zone shares are normalized over the three zones.",
                inputs=inputs, reference_sha256={f.name: digest(f) for f in (leakage_file, comparison_file)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--track", type=Path, required=True)
    parser.add_argument("--flux", type=Path, required=True)
    parser.add_argument("--macro", type=Path, default=BASE_MACRO)
    parser.add_argument("--expect-sn", type=int, choices=(8, 16))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = score(args.track, args.flux, args.macro, args.expect_sn)
    payload = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.output:
        write_atomically(args.output, payload)
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
