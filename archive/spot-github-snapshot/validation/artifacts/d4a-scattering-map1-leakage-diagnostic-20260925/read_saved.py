"""Read saved repaired map-1 fields; no transport or final acceptance."""
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import sys

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
MAP = OUT.parent / "d4a-scattering-picard-map1-20260924"
CE = OUT.parent / "d4a-corrected-ce-production-20260923"
CURRENT = OUT.parent / "d4a-axial-current-diagnostic-20260923/diagnose_d4a_axial_current"
RATES = ROOT / "validation/iterative/export_d4a_region_rates"
sys.path.insert(0, str(ROOT / "validation/d4_reference"))
from check_d4a_spot_ce_receipts import read_ce, sha256, verify_receipt
import h5py

assert sha256(MAP / "result.sha256") == "d45a0ff43100b0f9ec9ce5be693650bcf771e30eb9577d56cb7fa309d943f7ed"
assert sha256(CE / "result_receipt.sha256") == "84b0a10c2ad4762344d205c601392b2017534e5e542a7e58c1500e8400a871fe"
names = verify_receipt(MAP / "result.sha256", MAP)
verify_receipt(CE / "result_receipt.sha256", CE)
assert "CLASSIFICATION=VALID_NOT_MET" in (MAP / "gate.log").read_text()
protected = {str(path): sha256(path) for path in (
    MAP / "result.sha256", MAP / "closed_axial.xsm",
    MAP / "initial_axial_track.xsm", MAP / "initial_axial_macrolib.xsm",
    CE / "result_receipt.sha256", CE / "source_manifest.json", CURRENT, RATES,
    ROOT / "validation/iterative/diagnose_d4a_axial_current.f90",
    ROOT / "validation/iterative/export_d4a_region_rates.f90",
    ROOT / "src/SPORATE.f90", Path(__file__),
)}
for log, command in (
    ("current.log", [str(CURRENT), "initial_axial_track.xsm", "closed_axial.xsm", str(OUT / "current.csv")]),
    ("rates.log", [str(RATES), "closed_axial.xsm", "initial_axial_track.xsm", "initial_axial_macrolib.xsm", str(OUT / "rates.csv")]),
):
    with (OUT / log).open("x") as stream:
        subprocess.run(command, cwd=MAP, stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=10)

with (OUT / "current.csv").open() as stream:
    rows = list(csv.DictReader(stream))
assert [(int(r["plane"]), int(r["group"])) for r in rows] == [(p, g) for p in range(1, 4) for g in range(1, 371)]
for r in rows:
    assert all(math.isfinite(float(v)) for v in r.values())
    ratio = float(r["numerator"]) / float(r["denominator"])
    assert ratio == float(r["recomputed_leak"])
    assert struct.pack("d", ratio) == struct.pack("d", float(r["saved_leak"]))
    assert int(r["bitwise_equal"]) == 1 and float(r["leak_difference"]) == 0.0
    assert int(r["snapshot"]) == int(r["plane"])
for g in range(370):
    floors = [rows[g + p*370] for p in range(3)]
    for name in ("group_numerator", "bottom_outflow", "top_outflow", "telescoping_difference"):
        assert len({r[name] for r in floors}) == 1
    assert all(floors[p]["high_current"] == floors[p+1]["low_current"] for p in (0, 1))
    total = 0.0
    for r in floors:
        total += float(r["numerator"])
    assert total == float(floors[0]["group_numerator"])
    assert float(floors[0]["bottom_outflow"]) == -float(floors[0]["low_current"])
    assert float(floors[0]["top_outflow"]) == float(floors[2]["high_current"])
    assert total - (float(floors[0]["bottom_outflow"]) + float(floors[0]["top_outflow"])) == float(floors[0]["telescoping_difference"])
unique = rows[:370]  # Global end currents repeat in each of the three floor rows.
bottom = math.fsum(float(r["bottom_outflow"]) for r in unique)
top = math.fsum(float(r["top_outflow"]) for r in unique)
rate_values = re.findall(r"^D4A-REGION GLOBAL_NU_FISSION_RATE\s+(\S+)$", (OUT / "rates.log").read_text(), re.M)
k_values = re.findall(r"^ FLU2DR-TERM OUTER-GATE=PASS .*? KEFF=\s+(\S+)", (MAP / "axial.log").read_text(), re.M)
assert len(rate_values) == len(k_values) == 1
fission, k = float(rate_values[0]), float(k_values[0])
assert math.isfinite(fission) and fission > 0 and math.isfinite(k) and k > 0

contract = json.loads((CE / "model_contract.json").read_text())
assert contract["execution"] == {"batches": 300, "inactive": 100, "mode": "RUN", "particles": 20000, "seed": 731942, "threads": 18}
k_ce, sigma_k, _ = read_ce(CE, Path(contract["cross_sections_xml"]))
assert 1e5 * sigma_k / k_ce**2 <= 50.0  # Existing CE-only statistical gate.
with h5py.File(CE / "statepoint.300.h5", "r") as state:
    n = int(state["n_realizations"][()])
    native = state["global_tallies"][()]
    assert n == 200 and native.shape == (4, 3)
    mean = float(native[3, 1]) / n
    sem = math.sqrt((float(native[3, 2])/n - mean**2) / (n-1))
comparison = k * (bottom + top) / fission
summary = {
    "classification": "DIAGNOSTIC_ONLY_REPAIRED_CLOSED1_VALID_NOT_MET",
    "map_result_manifest_sha256": protected[str(MAP / "result.sha256")],
    "current_precision": "REAL64; fission denominator uses existing REAL32 FLUX mirror with REAL64 accumulation",
    "leakage_rows_bitwise_equal": len(rows),
    "shared_face_integrals_equal": 740,
    "nonpositive_scalar_flux_regions": sum(int(r["nonpositive_flux_regions"]) for r in rows),
    "negative_outward_end_regions": sum(int(r["bottom_negative_outflow_regions"]) + int(r["top_negative_outflow_regions"]) for r in unique),
    "negative_layer_group_divergences": sum(float(r["numerator"]) < 0 for r in rows),
    "max_abs_group_telescoping_difference": max(abs(float(r["telescoping_difference"])) for r in unique),
    "bottom_outflow": bottom, "top_outflow": top,
    "same_state_nu_fission_rate": fission, "logged_k64": k,
    "spot_source_normalized_leakage_kL_over_F": comparison,
    "ce_native_source_normalized_leakage": mean, "ce_leakage_sem": sem,
    "spot_minus_ce_percentage_points": 100*(comparison-mean),
    "limits": "Not a fixed point, mesh convergence, pure POD error, or final accuracy acceptance. No transport/CE rerun. No clipping or fitted scaling.",
}
assert verify_receipt(MAP / "result.sha256", MAP) == names
verify_receipt(CE / "result_receipt.sha256", CE)
assert all(sha256(Path(path)) == expected for path, expected in protected.items())
with (OUT / "summary.json").open("x") as stream:
    json.dump(summary, stream, indent=2)
    stream.write("\n")
with (OUT / "inputs.sha256").open("x") as stream:
    stream.writelines(f"{digest}  {path}\n" for path, digest in protected.items())
print(json.dumps(summary, indent=2))
print("READ-ONLY REPLAY COMPLETE; MAP/CE INPUTS UNCHANGED; NO FINAL ACCEPTANCE")
