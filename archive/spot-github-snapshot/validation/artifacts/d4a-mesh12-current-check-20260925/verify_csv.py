"""Check saved-current arithmetic only; no solver or acceptance decision."""
import csv
import json
import math
from pathlib import Path
import struct

out = Path(__file__).resolve().parent
with (out / "current12.csv").open() as stream:
    rows = list(csv.DictReader(stream))
assert [(int(r["plane"]), int(r["group"])) for r in rows] == [
    (p, g) for p in range(1, 4) for g in range(1, 371)]
for row in rows:
    assert all(math.isfinite(float(v)) for v in row.values())
    assert row["plane"] == row["snapshot"]
    ratio = float(row["numerator"]) / float(row["denominator"])
    assert struct.pack("d", ratio) == struct.pack("d", float(row["saved_leak"]))
    assert ratio == float(row["recomputed_leak"])
    assert int(row["bitwise_equal"]) == 1 and float(row["leak_difference"]) == 0.0
    assert float(row["face_integral_difference"]) == (
        float(row["high_current"]) - float(row["low_current"]) - float(row["numerator"]))
for g in range(370):
    zones = [rows[g+p*370] for p in range(3)]
    for field in ("group_numerator", "bottom_outflow", "top_outflow", "telescoping_difference",
                  "bottom_negative_outflow_regions", "top_negative_outflow_regions"):
        assert len({r[field] for r in zones}) == 1
    assert all(zones[p]["high_current"] == zones[p+1]["low_current"] for p in (0, 1))
    total = 0.0
    for row in zones:
        total += float(row["numerator"])
    bottom, top = -float(zones[0]["low_current"]), float(zones[2]["high_current"])
    assert total == float(zones[0]["group_numerator"])
    assert bottom == float(zones[0]["bottom_outflow"])
    assert top == float(zones[0]["top_outflow"])
    assert total - (bottom+top) == float(zones[0]["telescoping_difference"])
unique = rows[:370]  # Whole-domain totals repeat once per physical-zone row.
summary = {
    "classification": "DIAGNOSTIC_ONLY_MESH12_CLOSED0_NOT_FIXED_POINT",
    "numerical_cells": 12, "physical_zones": 3,
    "leakage_rows_bitwise_equal": len(rows), "shared_face_integrals_equal": 740,
    "nonpositive_scalar_flux_regions": sum(int(r["nonpositive_flux_regions"]) for r in rows),
    "negative_outward_end_regions": sum(int(r["bottom_negative_outflow_regions"]) +
                                         int(r["top_negative_outflow_regions"]) for r in unique),
    "negative_zone_group_divergences": sum(float(r["numerator"]) < 0 for r in rows),
    "max_abs_group_telescoping_difference": max(abs(float(r["telescoping_difference"])) for r in unique),
    "bottom_outflow": math.fsum(float(r["bottom_outflow"]) for r in unique),
    "top_outflow": math.fsum(float(r["top_outflow"]) for r in unique),
    "limits": "REAL64 source reconstruction only; no clipping, empirical tolerance, transport or CE rerun. "
              "Raw currents are not source-normalized CE leakage; later compare k*L/F using the same state. "
              "No convergence, reaction-balance, mesh-error or final accuracy claim.",
}
with (out / "summary.json").open("x") as stream:
    json.dump(summary, stream, indent=2)
    stream.write("\n")
print(json.dumps(summary, indent=2))
