"""Derive the D4-A white-wall P1 input from the CLOSED/9 geometry and quadrature."""
import argparse
import json
import math
from pathlib import Path

import numpy as np

from build_d4a_pin_crosswalk import read_saved
import d4a_map9_leakage as d4


def wall_input():
    pin = d4.ART / "d4a-mesh12-map9-pin-diagnostic-20260929"
    geometry = pin / "saved_geometry.txt"
    track = d4.FINAL / "initial_axial_track.xsm"
    radial = d4.MAP / "candidate_radial.xsm"
    for path, manifest in ((geometry, pin / "result.sha256"),
                           (track, d4.MAP / "input_manifest.sha256"),
                           (radial, d4.MAP / "output_manifest.sha256")):
        if d4.digest(path) != d4.manifest_hash(manifest, path.name):
            raise ValueError(f"Unexpected map-9 input {path}")
    snapshot = read_saved(geometry)
    boundary = [edge for edge in snapshot["elements"] if 0 in edge[2:4]]
    owners = {max(edge[2:4]) for edge in boundary}
    if len(owners) != 1 or len(boundary) != 12 or any(edge[1] != 1 for edge in boundary):
        raise ValueError("Expected the twelve straight outer half-faces of one region")
    owner = owners.pop()
    if snapshot["regions"][owner][0] != 1:
        raise ValueError("The boundary does not touch outer sodium")
    perimeter = math.fsum(math.hypot(edge[6], edge[7]) for edge in boundary)
    with d4._open_xsm(track) as x:
        area = d4.read_array(x, x.root, "AREA2D", d4.NR, 2).astype(float)
        mu = d4.read_array(x, x.root, "U", d4.SN, 2).astype(float)
        w = d4.read_array(x, x.root, "W", d4.SN, 2).astype(float)
    np.testing.assert_allclose(area.sum(), math.sqrt(3)*perimeter**2/24, rtol=2e-6)
    weighted_mu = w*mu
    source_shape = mu/(weighted_mu @ mu)
    # Incoming azimuth average of max(normal cosine, 0) = sqrt(1-mu²)/pi.
    # The white reflected law has zero mean axial cosine at a vertical face.
    incident = np.sqrt(1-mu**2)/np.pi
    np.testing.assert_allclose(w @ source_shape, 0., atol=2e-15)
    np.testing.assert_allclose(weighted_mu @ source_shape, 1., rtol=2e-15)
    scalar_ratio = []
    with d4._open_xsm(radial) as x:
        for t, f in zip(d4.list_handles(x, x.root, "TRACK", 3),
                        d4.list_handles(x, x.root, "FLUX", 3), strict=True):
            tr, fl = x.directory(t[0]), x.directory(f[0])
            np.testing.assert_array_equal(d4.read_array(x, tr, "ALBEDO", 6, 2), np.ones(6))
            np.testing.assert_array_equal(d4.read_array(x, tr, "BC-REFL+TRAN", 12, 1), np.arange(1, 13))
            b = d4.read_array(x, tr, "KEYCUR$MCCG", 12, 1) - 1
            wall_key = d4.read_array(x, tr, "KEYFLX", d4.NR, 1)[owner-1] - 1
            bw = d4.read_array(x, tr, "V$MCCG", 144, 2).astype(float)[b]
            authority = x.directory(fl["SPOT-R64"][0])
            flux = np.stack([np.frombuffer(x.read(o, n), "<f8")
                             for o, n, _ in d4.list_handles(x, authority, "FLUX", d4.NG)])
            border = flux[:, b] @ bw / bw.sum()
            scalar_ratio.append(float(border.sum()/flux[:, wall_key].sum()))
    return dict(
        region_one_based=owner, perimeter_cm=perimeter, outer_sodium_area_cm2=area[owner-1],
        complete_cross_section_area_cm2=area.sum(), boundary_segments=len(boundary),
        perimeter_over_complete_area_per_cm=perimeter/area.sum(),
        map9_scalar_boundary_to_outer_region_by_zone=scalar_ratio,
        momentum_quadrature=dict(axial_cosines=mu.tolist(), weights=w.tolist(),
                                 wall_crossing_weight=incident.tolist(), p1_shape=source_shape.tolist()),
        law="For each current iterate use outer sodium angular flux at each axial ordinate, uniform in "
            "horizontal azimuth. Test its signed incident axial momentum with w*mu*sqrt(1-mu^2)/pi. "
            "The white reflected axial momentum is zero. Multiply by perimeter/full area and the wall "
            "radial basis test, then lift as mu/sum(w*mu^2). The particle moment is identically zero.",
        scope="The archived radial boundary scalar has no axial-angle bins. Its ratio above is descriptive "
              "and is not applied as a multiplier to the angular flux.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    result = wall_input()
    output.mkdir(parents=True, exist_ok=True)
    d4.write_atomically(output / "wall_p1.dat",
                        f"{result['region_one_based']} {result['perimeter_cm']:.17g}\n")
    d4.write_atomically(output / "wall_input.json", json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
