#!/usr/bin/env python3
"""Unit tests for the frozen scalar-residual adapter and exact audit."""

from __future__ import annotations

import csv
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
REDUCER = HERE / "reduce_frozen_scalar_residual.py"
CHECKER = HERE / "check_frozen_scalar_residual.py"
OUTPUTS = ("block.tsv", "floor.tsv", "group.tsv", "global.tsv")


def write_tsv(path: Path, header: list[str], rows: list[list[str]]) -> None:
    with path.open("w", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def f32(value: float) -> float:
    return struct.unpack(">f", struct.pack(">f", value))[0]


def mul32(left: float, right: float) -> float:
    return f32(left * right)


def add32(left: float, right: float) -> float:
    return f32(left + right)


def next_positive_f32(value: float) -> float:
    bits = struct.unpack(">I", struct.pack(">f", value))[0]
    return struct.unpack(">f", struct.pack(">I", bits + 1))[0]


def real(value: float) -> str:
    return f"{value:.17e}"


def primitive_fixture(root: Path) -> tuple[Path, Path]:
    root.mkdir()
    states = (8, 9)
    groups = (1, 2)
    radials = (1, 2, 3)
    floors = (1, 2)
    families = (1, 2)
    nreg = len(radials) * len(floors)
    nunk = 100
    areas = {1: f32(1.0), 2: f32(1.5), 3: f32(2.0)}
    dz = {1: f32(2.0), 2: f32(4.0)}
    keff = {8: f32(1.25), 9: f32(1.5)}

    geometry: dict[int, tuple[int, int, float, float]] = {}
    geometry_rows: list[list[str]] = []
    for radial in radials:
        for floor in floors:
            region = (radial - 1) * len(floors) + floor
            volume = f32(areas[radial] * dz[floor])
            geometry[region] = (radial, floor, volume, areas[radial])
            geometry_rows.append([
                str(region), str(radial), str(floor), "1", "1", str(region),
                real(volume), real(areas[radial]), real(dz[floor]),
            ])
    write_tsv(root / "geometry.tsv", [
        "region", "radial", "floor", "snapshot", "material", "key",
        "volume", "area", "dz",
    ], geometry_rows)

    phi: dict[tuple[int, int, int], float] = {}
    q_used: dict[tuple[int, int, int], float] = {}
    flux_rows = []
    for state in states:
        for group in groups:
            for region in range(1, nreg + 1):
                p = f32(0.4 + (state - 8) * 0.03 + group * 0.05 + region * 0.01)
                q = f32(0.02 + (state - 8) * 0.002 + group * 0.003 - region * 0.0004)
                phi[state, group, region] = p
                q_used[state, group, region] = q
                flux_rows.append([str(state), str(group), str(region), real(p), real(q)])
    write_tsv(root / "flux_source.tsv", [
        "state", "group", "region", "phi", "q_used",
    ], flux_rows)

    tx: dict[tuple[int, int], float] = {}
    s0: dict[tuple[int, int], float] = {}
    operator_rows = []
    for state in states:
        for group in groups:
            tx_value = f32(0.3 + group * 0.02 + (state - 8) * 0.005)
            s0_value = f32(0.08 + group * 0.01 + (state - 8) * 0.003)
            tx[state, group] = tx_value
            s0[state, group] = s0_value
            operator_rows.append([
                str(state), str(group), "1", real(tx_value), real(s0_value),
                real(tx_value), real(s0_value), real(f32(0.0)),
            ])
    write_tsv(root / "operator_xs.tsv", [
        "state", "group", "material", "tx", "s0", "macro_ntot0",
        "macro_sigw00", "macro_tranc",
    ], operator_rows)

    radial_op: dict[tuple[int, int, int], float] = {}
    radial_rows = []
    for state in states:
        for group in groups:
            for radial in radials:
                value = f32(0.01 * radial + 0.002 * group + (state - 8) * 0.001)
                radial_op[state, group, radial] = value
                radial_rows.append([
                    str(state), str(group), str(radial), "1", real(value)
                ])
    write_tsv(root / "radial_operator.tsv", [
        "state", "group", "radial", "snapshot", "d_radial",
    ], radial_rows)

    currents: dict[tuple[int, int, int, int], float] = {}
    current_rows = []
    for state in states:
        for group in groups:
            for radial in radials:
                for face in (1, 2, 3):
                    value = f32(
                        -0.01 + state * 0.0002 + group * 0.001
                        + radial * 0.0003 + face * 0.0004
                    )
                    currents[state, group, radial, face] = value
                    unknown = 20 + (radial - 1) * 3 + face
                    current_rows.append([
                        str(state), str(group), str(radial), str(face),
                        str(unknown), real(value),
                    ])
    write_tsv(root / "currents.tsv", [
        "state", "group", "radial", "face", "unknown", "current",
    ], current_rows)

    chi: dict[tuple[int, int, int], float] = {}
    nusigf: dict[tuple[int, int, int], float] = {}
    fission_rows = []
    for state in states:
        for group in groups:
            for family in families:
                chi_value = f32(0.1 * group + 0.02 * family + (state - 8) * 0.004)
                nu_value = f32(0.015 * group + 0.003 * family + (state - 8) * 0.001)
                chi[state, group, family] = chi_value
                nusigf[state, group, family] = nu_value
                fission_rows.append([
                    str(state), str(group), "1", str(family),
                    real(chi_value), real(nu_value),
                ])
    write_tsv(root / "fission_xs.tsv", [
        "state", "group", "material", "family", "chi", "nusigf",
    ], fission_rows)

    scatter: dict[tuple[int, int, int], float] = {}
    scatter_map_rows = []
    scatter_value_rows = []
    for state in states:
        for target in groups:
            scatter_map_rows.append([
                str(state), str(target), "1", "2", "2", "1"
            ])
            for offset in (1, 2):
                value = f32(
                    0.004 * target + 0.001 * offset + (state - 8) * 0.0002
                )
                scatter[state, target, offset] = value
                scatter_value_rows.append([
                    str(state), str(target), str(offset), real(value)
                ])
    write_tsv(root / "scatter_map.tsv", [
        "state", "group", "material", "njj", "ijj", "ipos",
    ], scatter_map_rows)
    write_tsv(root / "scatter_values.tsv", [
        "state", "group", "offset", "scat00",
    ], scatter_value_rows)

    raw_rows: list[list[str]] = []
    for state in states:
        for target in groups:
            other_source = 1 if target == 2 else 2
            other_offset = 2 if other_source == 1 else 1
            for region in range(1, nreg + 1):
                radial, floor, volume, area = geometry[region]
                rate_dp_by_family = []
                rate32_by_family = []
                for family in families:
                    rate_dp = 0.0
                    rate_mixed = 0.0
                    for source in groups:
                        rate_dp = rate_dp + nusigf[state, source, family] * phi[state, source, region]
                        rate_mixed = rate_mixed + mul32(
                            nusigf[state, source, family], phi[state, source, region]
                        )
                    rate_dp_by_family.append(rate_dp / keff[state])
                    rate32_by_family.append(f32(rate_mixed / keff[state]))
                qf = 0.0
                qsp = f32(0.0)
                for family0, family in enumerate(families):
                    qf = qf + chi[state, target, family] * rate_dp_by_family[family0]
                    qsp = add32(
                        qsp,
                        mul32(chi[state, target, family], rate32_by_family[family0]),
                    )
                qs = scatter[state, target, other_offset] * phi[state, other_source, region]
                qsp = add32(
                    qsp,
                    mul32(scatter[state, target, other_offset], phi[state, other_source, region]),
                )
                qc = qf + qs
                p = phi[state, target, region]
                qu = q_used[state, target, region]
                d = radial_op[state, target, radial]
                left = currents[state, target, radial, floor]
                right = currents[state, target, radial, floor + 1]
                op = (tx[state, target] - s0[state, target]) + d
                op_phi = op * p
                axial = area * (right - left)
                lhs = (volume * op) * p + axial
                used = volume * (op_phi - qu) + axial
                consistent = volume * (op_phi - qc) + axial
                with_sp = volume * (op_phi - qsp) + axial
                raw_rows.append([
                    str(state), str(floor), str(target), str(radial),
                    real(volume), real(lhs), real(qu), real(qc), real(used),
                    real(consistent), real(qs), real(qf), real(qsp),
                    real(with_sp), real(qu - qc), real(p), "1", "1",
                    real(tx[state, target]), real(s0[state, target]), real(d),
                    real(left), real(right),
                ])
    write_tsv(root / "raw_cells.tsv", [
        "state", "floor", "group", "region", "volume", "balance_lhs",
        "q_used", "q_consistent", "balance_used", "balance_consistent",
        "q_scatter_consistent", "q_fission_consistent",
        "q_consistent_sp32", "balance_with_q_consistent_sp32",
        "source_mismatch", "phi", "material", "snapshot", "tx", "s0",
        "d_radial", "current_left", "current_right",
    ], raw_rows)

    group_balance_rows: list[list[str]] = []
    anchors: dict[int, tuple[float, float]] = {}
    for state in states:
        total_residual = 0.0
        total_scale = 0.0
        maximum = f32(0.0)
        for group in groups:
            cell_integral = 0.0
            scale = 0.0
            for radial in radials:
                for floor in floors:
                    region = (radial - 1) * len(floors) + floor
                    _, _, volume, _ = geometry[region]
                    p = phi[state, group, region]
                    d = radial_op[state, group, radial]
                    cell_density = (
                        ((tx[state, group] - s0[state, group]) + d) * p
                        - q_used[state, group, region]
                    )
                    cell_integral = cell_integral + volume * cell_density
                    magnitude = (
                        (
                            abs(tx[state, group] * p)
                            + abs(s0[state, group] * p)
                        )
                        + abs(d * p)
                    ) + abs(q_used[state, group, region])
                    scale = scale + volume * magnitude
            axial = 0.0
            for radial in radials:
                axial = axial + areas[radial] * (
                    currents[state, group, radial, 3]
                    - currents[state, group, radial, 1]
                )
            residual = cell_integral + axial
            scale = scale + abs(axial)
            signed = f32(residual / scale)
            maximum = max(maximum, abs(signed))
            total_residual = total_residual + residual
            total_scale = total_scale + scale
            group_balance_rows.append([
                str(state), str(group), real(cell_integral), real(axial),
                real(residual), real(scale), real(signed), real(abs(residual)),
            ])
        anchors[state] = (
            f32(abs(total_residual) / total_scale), maximum
        )
    write_tsv(root / "group_balance.tsv", [
        "state", "group", "cell_integral", "axial", "residual", "scale",
        "signed_normalized", "abs_residual",
    ], group_balance_rows)

    meta_rows = []
    for state in states:
        gbal, gmax = anchors[state]
        meta_rows.append([
            str(state), real(keff[state]), "2", str(nunk), str(nreg), "3",
            "2", "1", "20", "9", "1", "2", "DIRECT",
            real(gbal), real(gbal), real(gmax), real(gmax),
        ])
    write_tsv(root / "state_meta.tsv", [
        "state", "keff", "ngroup", "nunk", "nreg", "nreg2d", "nfloor",
        "nsnap", "ll4", "ll5", "nmix", "nfis", "xs_relation",
        "gbal_stored", "gbal_rebuilt", "gbal_max_stored",
        "gbal_max_rebuilt",
    ], meta_rows)

    basis_rows = []
    for state in states:
        for group in groups:
            for radial in radials:
                basis_rows.append([
                    str(state), str(group), str(radial), real(areas[radial]),
                    real(f32(0.2 * radial + 0.03 * group + (state - 8) * 0.01)),
                ])
    write_tsv(root / "raw_basis.tsv", [
        "state", "group", "region", "volume", "basis",
    ], basis_rows)
    return root / "raw_cells.tsv", root / "raw_basis.tsv"


def fixture(root: Path, *, ambiguous_state: bool = False) -> tuple[Path, Path]:
    cells_path = root / "raw_cells.tsv"
    basis_path = root / "raw_basis.tsv"
    cell_header = [
        "extra", "source_consistent", "region", "step", "cell_volume",
        "group", "cell_balance_used", "cell", "source_used",
        "q_consistent_sp32",
    ]
    if ambiguous_state:
        cell_header.append("state")
    cell_rows: list[list[str]] = []
    for state in (8, 9):
        for floor in (1, 2):
            for group in (1, 2):
                for region in (1, 2, 3):
                    volume = float((floor + 1) * (region + 2))
                    balance = (
                        (state - 7) * 0.031 + floor * 0.007
                        - group * 0.011 + region * 0.005
                    )
                    q_used = (
                        state * 0.002 + floor * 0.0003
                        + group * 0.0002 - region * 0.0001
                    )
                    q_consistent = q_used + (
                        (region - 2) * 0.00004 + group * 0.00001
                    )
                    row = [
                        "ignored", f"{q_consistent:.17e}", str(region),
                        str(state), f"{volume:.17e}", str(group),
                        f"{balance:.17e}", str(floor), f"{q_used:.17e}",
                        f"{q_consistent:.8e}",
                    ]
                    if ambiguous_state:
                        row.append(str(state))
                    cell_rows.append(row)
    # Deliberately reject any dependence on raw row order.
    write_tsv(cells_path, cell_header, list(reversed(cell_rows)))

    basis_header = ["region", "b", "unused", "group", "step"]
    basis_rows: list[list[str]] = []
    for state in (8, 9):
        for group in (1, 2):
            for region in (1, 2, 3):
                value = (
                    0.2 * region + 0.03 * group
                    + (0.01 if state == 9 else -0.01)
                )
                basis_rows.append([
                    str(region), f"{value:.17e}", "x", str(group), str(state)
                ])
    write_tsv(basis_path, basis_header, list(reversed(basis_rows)))
    return cells_path, basis_path


def environment() -> dict[str, str]:
    result = dict(os.environ)
    result["PYTHONDONTWRITEBYTECODE"] = "1"
    return result


class FrozenScalarResidualTest(unittest.TestCase):
    def run_reducer(
        self, cells: Path, basis: Path, output: Path
    ) -> subprocess.CompletedProcess[str]:
        output.mkdir(exist_ok=True)
        return subprocess.run(
            [sys.executable, str(REDUCER), str(cells), str(basis), str(output)],
            capture_output=True, text=True, env=environment(), timeout=60,
        )

    def checker_command(
        self, cells: Path, basis: Path, run_a: Path, run_b: Path | None = None,
        *, live: bool = False,
    ) -> list[str]:
        command = [
            sys.executable, str(CHECKER), "--cells", str(cells),
            "--basis", str(basis), "--primitives-a", str(run_a),
            "--primitives-b", str(run_b if run_b is not None else run_a),
            "--run-a", str(run_a),
            "--expected-floors", "2", "--expected-groups", "2",
            "--expected-regions", "3",
        ]
        if run_b is not None:
            command.extend(("--run-b", str(run_b)))
        if live:
            command.extend(("--reducer", str(REDUCER)))
        return command

    def test_exact_adapter_replay_and_tamper_detection(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-scalar-unit-") as temp:
            root = Path(temp)
            run_a, run_b = root / "a", root / "b"
            cells, basis = primitive_fixture(run_a)
            cells_b, basis_b = primitive_fixture(run_b)
            self.assertEqual(cells.read_bytes(), cells_b.read_bytes())
            self.assertEqual(basis.read_bytes(), basis_b.read_bytes())
            first = self.run_reducer(cells, basis, run_a)
            second = self.run_reducer(cells_b, basis_b, run_b)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(first.stdout, second.stdout)
            for name in OUTPUTS:
                self.assertEqual((run_a / name).read_bytes(), (run_b / name).read_bytes())
            self.assertEqual(len((run_a / "block.tsv").read_text().splitlines()), 25)

            production_lock = subprocess.run(
                [
                    sys.executable, str(CHECKER), "--cells", str(cells),
                    "--basis", str(basis), "--primitives-a", str(run_a),
                    "--primitives-b", str(run_b), "--run-a", str(run_a),
                ],
                capture_output=True, text=True, env=environment(), timeout=60,
            )
            self.assertNotEqual(production_lock.returncode, 0)
            self.assertIn("invalid primitive dimensions", production_lock.stderr)

            checked = subprocess.run(
                self.checker_command(cells, basis, run_a, run_b, live=True),
                capture_output=True, text=True, env=environment(), timeout=60,
            )
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertIn("FROZEN SCALAR CHECK PASS", checked.stdout)

            fission_path = run_b / "fission_xs.tsv"
            original_fission = fission_path.read_bytes()
            fission_lines = original_fission.decode("ascii").splitlines()
            changed_fission = fission_lines[1].split("\t")
            changed_fission[4] = real(f32(float(changed_fission[4]) + 0.015625))
            fission_lines[1] = "\t".join(changed_fission)
            fission_path.write_text("\n".join(fission_lines) + "\n", encoding="ascii")
            primitive_rejected = subprocess.run(
                self.checker_command(cells, basis, run_a, run_b),
                capture_output=True, text=True, env=environment(), timeout=60,
            )
            self.assertNotEqual(primitive_rejected.returncode, 0)
            self.assertIn("q_fission_consistent", primitive_rejected.stderr)
            fission_path.write_bytes(original_fission)

            cells_b_original = cells_b.read_bytes()
            cell_lines = cells_b_original.decode("ascii").splitlines()
            changed_cell = cell_lines[1].split("\t")
            changed_cell[12] = real(next_positive_f32(float(changed_cell[12])))
            cell_lines[1] = "\t".join(changed_cell)
            cells_b.write_text("\n".join(cell_lines) + "\n", encoding="ascii")
            mixed_rejected = subprocess.run(
                self.checker_command(cells, basis, run_a, run_b),
                capture_output=True, text=True, env=environment(), timeout=60,
            )
            self.assertNotEqual(mixed_rejected.returncode, 0)
            self.assertIn("q_consistent_sp32", mixed_rejected.stderr)
            cells_b.write_bytes(cells_b_original)

            group_path = run_b / "group_balance.tsv"
            group_original = group_path.read_bytes()
            group_lines = group_original.decode("ascii").splitlines()
            changed_group = group_lines[1].split("\t")
            changed_group[4] = real(float(changed_group[4]) + 1.0)
            group_lines[1] = "\t".join(changed_group)
            group_path.write_text("\n".join(group_lines) + "\n", encoding="ascii")
            group_rejected = subprocess.run(
                self.checker_command(cells, basis, run_a, run_b),
                capture_output=True, text=True, env=environment(), timeout=60,
            )
            self.assertNotEqual(group_rejected.returncode, 0)
            self.assertIn(":residual: binary64 mismatch", group_rejected.stderr)
            group_path.write_bytes(group_original)

            meta_path = run_b / "state_meta.tsv"
            meta_original = meta_path.read_bytes()
            meta_lines = meta_original.decode("ascii").splitlines()
            changed_meta = meta_lines[1].split("\t")
            changed_meta[13] = real(next_positive_f32(float(changed_meta[13])))
            meta_lines[1] = "\t".join(changed_meta)
            meta_path.write_text("\n".join(meta_lines) + "\n", encoding="ascii")
            anchor_rejected = subprocess.run(
                self.checker_command(cells, basis, run_a, run_b),
                capture_output=True, text=True, env=environment(), timeout=60,
            )
            self.assertNotEqual(anchor_rejected.returncode, 0)
            self.assertIn("state 8:gbal_stored", anchor_rejected.stderr)
            meta_path.write_bytes(meta_original)

            fields = (run_b / "global.tsv").read_text().splitlines()
            last = fields[-1].split("\t")
            last[-1] = f"{float(last[-1]) + 1.0:.17e}"
            fields[-1] = "\t".join(last)
            (run_b / "global.tsv").write_text("\n".join(fields) + "\n")
            rejected = subprocess.run(
                self.checker_command(cells, basis, run_a, run_b),
                capture_output=True, text=True, env=environment(), timeout=60,
            )
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("differs from independent replay", rejected.stderr)

    def test_ambiguous_alias_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory(prefix="spot-scalar-schema-") as temp:
            root = Path(temp)
            cells, basis = fixture(root, ambiguous_state=True)
            result = self.run_reducer(cells, basis, root / "output")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("exactly one alias for state", result.stderr)


if __name__ == "__main__":
    unittest.main()
