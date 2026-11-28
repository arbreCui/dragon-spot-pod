"""Read-only CSV arithmetic/aggregation check; no physical acceptance gate."""
import csv
import json
import math
from pathlib import Path
import sys

with Path(sys.argv[1]).open(newline="") as stream:
    rows = list(csv.DictReader(stream))
assert len(rows) == 1110
assert {(int(r["plane"]), int(r["group"])) for r in rows} == {
    (p, g) for p in range(1, 4) for g in range(1, 371)
}
fields = ["collision", "self_scatter", "offgroup_scatter", "net_removal",
          "axial_loss", "frozen_fission", "boundary_net", "residual_components",
          "residual_local", "roundoff_difference", "absolute_term_scale"]
for row in rows:
    for field in fields:
        row[field] = float(row[field])
        assert math.isfinite(row[field]), (row["plane"], row["group"], field)
    assert row["net_removal"] == row["collision"]-row["self_scatter"]-row["offgroup_scatter"]
    assert row["residual_components"] == (
        row["net_removal"]+row["axial_loss"]+row["boundary_net"]-row["frozen_fission"])
    assert row["roundoff_difference"] == row["residual_components"]-row["residual_local"]
    scale = row["absolute_term_scale"]
    assert scale >= 0
    if scale == 0:
        assert row["normalization_status"] == "zero_denominator"
        assert row["residual_over_scale"] == "undefined"
    else:
        assert row["normalization_status"] == "defined"
        assert float(row["residual_over_scale"]) == row["residual_components"]/scale

result = {"classification": "DIAGNOSTIC_ONLY; NO_PHYSICS_OR_CONVERGENCE_PASS",
          "rows": len(rows), "csv_algebra": "EXACT_BINARY64_REPLAY", "planes": []}
for p in range(1, 4):
    group = [r for r in rows if int(r["plane"]) == p]
    totals = {field: math.fsum(r[field] for r in group) for field in fields}
    source = totals["frozen_fission"]
    ratios = [(abs(float(r["residual_over_scale"])), int(r["group"]))
              for r in group if r["normalization_status"] == "defined"]
    worst = max(ratios) if ratios else (None, None)
    totals.update(plane=p, max_abs_residual_over_scale=worst[0], worst_group=worst[1],
                  absolute_residual_sum=math.fsum(abs(r["residual_components"]) for r in group),
                  max_abs_order_difference=max(abs(r["roundoff_difference"]) for r in group))
    totals["absolute_residual_sum_over_frozen_source"] = (
        totals["absolute_residual_sum"]/source if source else None)
    totals["signed_residual_over_frozen_source"] = (
        totals["residual_components"]/source if source else None)
    result["planes"].append(totals)
print(json.dumps(result, indent=2))
