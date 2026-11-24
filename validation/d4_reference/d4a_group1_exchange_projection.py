"""Apply the candidate radial exchange to the existing group-1 field at both ranks."""

import argparse
import json

import numpy as np

from d4a_3d_reference_xs import directories, original_xs, vector
from d4a_frozen_sn_scores import track_arrays
from d4a_map9_leakage import _open_xsm, digest, list_handles, read_array, write_atomically
from d4a_white_radial_response import NG, NR, SERIES, balance, read_white_response


def compare():
    work = SERIES / "map20"
    geom, _, _, _, _ = track_arrays(work / "initial_axial_track.xsm", 8)
    total, scatter, fission, _ = original_xs()
    with _open_xsm(work / "closed_axial.xsm") as x:
        basis = read_array(x, x.root, "SPOT-X-BASIS", (NG, 2, NR), 2)[0].T.astype(float)
        offset, words, kind = list_handles(x, x.root, "FLUX64", NG)[0]
        if kind != 4:
            raise ValueError("A binary64 field is required")
        field = np.frombuffer(x.read(offset, words), "<f8")
        phi = field[geom["KEYFLX"] - 1]
        start = geom["KEYFLX$ANIS"].size
        faces = field[start:start + NR * 13].reshape(NR, 13)
    binding = json.loads((work / "radial_bindings.json").read_text())
    area = geom["AREA2D"].astype(float)
    test_basis = basis.T * (area / area.sum())
    cases = []
    with _open_xsm(work / "closed_snapshots.xsm") as x:
        returned = directories(x, x.root, "FLUX", 3)
        systems = directories(x, x.root, "SYSTEM", 3)
        for zone in range(3):
            name = f"plane{zone+1}.bin"
            if digest(SERIES / "radial_response_ready" / name) != binding["response_sha256"][name]:
                raise ValueError(f"Unbound radial table {name}")
            data = read_white_response(zone + 1, 1)
            conservation = balance(data)
            layers = geom["MAT1D"] == zone + 1
            sodium = geom["MATCOD"][0, layers] - 1
            if np.any(fission[sodium]) or np.any(scatter[sodium, 1:, 0, :]):
                raise ValueError("The isolated group-1 sodium witness has an additional source")
            loss = np.linalg.solve(data.matrix, np.eye(NR)) - np.diag(data.total_xs)
            modal_loss = test_basis @ (loss @ basis)
            scalar = phi[:, layers]
            net = (loss @ scalar)[0]
            supply = -(loss[0, 1:] @ scalar[1:])
            np.testing.assert_allclose(net, loss[0, 0] * scalar[0] - supply, atol=2e-20, rtol=1e-10)
            # Use the radial return that actually generated the rank-2 CLOSED/20 axial field.
            old_leak = read_array(x, returned[zone], "LEAK1D64", NG, 4)[0]
            row = directories(x, systems[zone], "GROUP", NG)[0]
            old_self = vector(x, row, "SPOT-S0-PHYS")[1]
            old_net = (-data.total_xs[0] + float(old_self) - old_leak) * scalar[0]
            v = geom["VOLUME"][0, layers].astype(float)
            removal = total[sodium, 0] * scalar[0]
            self_source = scatter[sodium, 0, 0, 0] * scalar[0]
            divergence = area[0] * np.diff(faces[0])[layers]
            face_scale = area[0] * (abs(faces[0, :-1]) + abs(faces[0, 1:]))[layers]
            defects = {}
            for label, radial in (("archived_ratio", old_net), ("candidate_exchange", net)):
                residual = v * (removal - self_source + radial) + divergence
                scale = v * (abs(removal) + abs(self_source) + abs(radial)) + face_scale
                defects[label] = (residual / scale).tolist()
            cases.append(dict(zone=zone + 1, rank2_weak_radial_matrix_per_cm=modal_loss.tolist(),
                              max_unit_source_balance_defect=conservation["largest_absolute_relative_column_defect"],
                              saved_source_replay_balance_defect=conservation["replay_balance_over_absolute_source"],
                              sodium_effective_inward_supply_by_layer=supply.tolist(),
                              sodium_signed_p0_defect_by_layer=defects))
    return dict(case="Group 1, region 1, on the unchanged CLOSED/20 rank-2 field.",
                candidate="C = R^-1 - diag(radial transport total); weak reduced matrix B^T W C B "
                          "with W = normalized area. The same C acts on the full physical field.",
                convention="Supply is the negative off-diagonal row action; an algebraic source, "
                           "not an interface current. P0 defect uses the SPOGBAL cell scale with "
                           "the absolute net radial term in both cases.",
                scope="Saved-field operator comparison; no updated flux, eigenvalue or POD output error.",
                cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    payload = json.dumps(compare(), indent=2, allow_nan=False) + "\n"
    if args.save:
        write_atomically(SERIES / "map20/group1_exchange_projection.json", payload)
    print(payload, end="")
