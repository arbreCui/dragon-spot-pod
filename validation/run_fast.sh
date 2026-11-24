#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
# Some small Fortran tests emit .mod files into their current directory.
# Keep all such outputs away from the restored source/runtime tree.
FAST_WORKDIR=$(mktemp -d "${TMPDIR:-/tmp}/spot-fast.XXXXXX")
trap 'rm -rf "$FAST_WORKDIR"' EXIT HUP INT TERM
cd "$FAST_WORKDIR"

PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/d4_reference/test_evidence_diagnostics.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/test_compare_saved_axial.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/test_trace_physical_columns.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/test_coupled_reference_qualification.py"

PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/check_method_contract.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/test_spot_strict_inner.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/test_picard_control.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/test_one_map_mesh_layout.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/test_nonlinear_solver_contract.py"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$ROOT/validation/iterative" \
  python3 "$ROOT/validation/iterative/test_bounded_dragon.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/test_d4a_picard_series.py"
sh "$ROOT/validation/iterative/test_d4a_corrected_observables_replay.sh"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/test_d4a_repaired_observables.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/test_d4a_repaired_acceptance.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/test_d4a_repaired_packaging.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/test_export_d4a_corrected_result.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/d4_reference/test_d4a_spot_ce_receipts.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/check_source_identity.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/check_fixed_basis_contract.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/test_fixed_basis_contract.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_small_axial_engineering_marker.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_preflight_a1b2a3_local.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_local_host.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_progress_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_residual_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_grouped_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_sourceterm_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_donorflow_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_upstream_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_upstream306_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_upstream303_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_upstream300_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_upstream297_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_upstream294_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_upstream291_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_upstream288_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_upstream285_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_upstream282_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_upstream279_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_upstream276_build.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_stage_runtime.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/runtime/a1b2a3/test_compare_runtime.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_rebuilt_host.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_bounded_engineering.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_alias.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_progress.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_residual.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_grouped.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_sourceterm.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_donorflow.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_upstream.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_upstream306.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_upstream303.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_upstream300.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_upstream297.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_upstream294.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_upstream294_permission.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_upstream294_systemps.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_upstream291.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_upstream288.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_upstream285.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_upstream282.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/run_a1b2a3_synthetic_memory.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/test_a1b2a3_axial_upstream276_host.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/axial_material/run_a1b2a3_upstream276_tests.py" \
  --output "$FAST_WORKDIR/upstream276-reader"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/check_state_contract.py"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/iterative/test_state_math.py"
sh "$ROOT/validation/iterative/run_spophys_smoke.sh"
sh "$ROOT/validation/iterative/run_full_rank_picard_cycle.sh"
sh "$ROOT/validation/iterative/run_b1hom64.sh"
sh "$ROOT/validation/iterative/run_b2c_runtime_dimensions.sh"
sh "$ROOT/validation/iterative/run_b2h_runtime_geometry.sh"
sh "$ROOT/validation/iterative/run_a89_runtime_geometry.sh"
sh "$ROOT/validation/level1/run_level1.sh"
sh "$ROOT/validation/level2/run_level2.sh"
PYTHONDONTWRITEBYTECODE=1 python3 \
  "$ROOT/validation/level2/run_spot_source_moments.py"

printf '%s\n' 'SPOT ACTIVE FAST PASS'
