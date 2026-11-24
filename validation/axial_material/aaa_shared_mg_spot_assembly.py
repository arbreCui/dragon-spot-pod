"""Check the actual assembled radial/axial collision operators against the common input."""
import json
from pathlib import Path
import sys

import numpy as np

from qualified_snapshot_ingestion import list_handles
from snapshot_control_preflight import _open_xsm


def read_vector(xsm, directory, key):
    offset, length, type_code = directory[key]
    if type_code != 2:
        raise ValueError(f"{key} must have 32-bit real entries")
    return np.frombuffer(xsm.read(offset, length), "<f4")


def verify_assembly(macro_path, system_path, radial_path):
    with _open_xsm(macro_path) as macro, _open_xsm(system_path) as axial, _open_xsm(radial_path) as radial:
        def records(obj, directory, key, length):
            return [obj.directory(h[0]) for h in list_handles(obj, directory, key, length)]
        inputs = records(macro, macro.root, "GROUP", 370)
        axial_groups = records(axial, axial.root, "GROUP", 370)
        planes = records(radial, radial.root, "SYSTEM", 3)
        radial_groups = [records(radial, plane, "GROUP", 370) for plane in planes]
        for g, row in enumerate(inputs):
            total = read_vector(macro, row, "NTOT0")
            self_scatter = read_vector(macro, row, "SIGW00")
            axial_tot = read_vector(axial, axial_groups[g], "DRAGON-TXSC")
            axial_self = read_vector(axial, axial_groups[g], "DRAGON-S0XSC").reshape(3, 25)
            if (len(total) != 24 or len(axial_tot) != 25 or np.any(axial_self[1:]) or
                    not np.array_equal(total, axial_tot[1:]) or
                    not np.array_equal(self_scatter, axial_self[0, 1:])):
                raise ValueError(f"Axial group {g+1} raw total or isotropic within-group scatter mismatch")
            for p, groups in enumerate(radial_groups):
                selection = slice(8 * p, 8 * (p + 1))
                sys = groups[g]
                for key, expected in (("DRAGON-TXSC", total), ("DRAGON-S0XSC", self_scatter),
                                      ("SPOT-S0-PHYS", self_scatter)):
                    actual = read_vector(radial, sys, key)
                    if actual.size != 9 or not np.array_equal(actual[1:], expected[selection]):
                        raise ValueError(f"Radial plane {p+1}, group {g+1}: {key} differs from input")
        return dict(groups=370, materials=24, radial_planes=3, axial_scattering_moments=3,
                    actual_assembled_total_matches_raw_NTOT0=True, actual_assembled_self_scatter_matches_raw_P0=True,
                    axial_P1_P2_exactly_zero=True, actual_radial_self_includes_no_leakage=True)


if __name__ == "__main__":
    paths = [Path(arg) for arg in sys.argv[1:]]
    if len(paths) != 4:
        raise SystemExit("Use: macro.xsm axial_system.xsm radial_archive.xsm receipt.json")
    result = verify_assembly(*paths[:3])
    paths[3].write_text(json.dumps(result, indent=2) + "\n")

# ---------------------------------------------------------------------------
# RECONSTRUCTED SOURCE. The original aaa_shared_mg_spot_assembly.py was untracked and was deleted
# in the 2026-11-24 cleanup of validation/axial_material/. It was rebuilt
# on 2026-11-25 by hand from __pycache__/aaa_shared_mg_spot_assembly.cpython-312.pyc
# (dated 2026-11-23). Compiling it with CPython 3.12 reproduces that file's
# bytecode, constants, names, exception tables and line-number tables exactly.
# Original comments and the layout inside multi-line expressions could not be
# recovered; former comment-only lines are left blank.
