#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
OMP_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE OMP_NUM_THREADS

ARTIFACTS="$ROOT/validation/artifacts"
PARENT="$ARTIFACTS/level5-rank2-online-response"
GANLIB_PARENT="$ARTIFACTS/level5-frozen-scalar-residual"
FINAL="$ARTIFACTS/level5-rank2-modal-decomposition"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-rank2-modal-decomposition-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-rank2-modal-decomposition.lock"

PROTOCOL="$ROOT/validation/level5/rank2_modal_decomposition_protocol.md"
SOURCE="$ROOT/validation/level5/raw_xsm_rank2_modal.f90"
REDUCER="$ROOT/validation/level5/reduce_rank2_modal_decomposition.py"
CHECKER="$ROOT/validation/level5/check_rank2_modal_decomposition.py"
TESTS="$ROOT/validation/level5/test_rank2_modal_decomposition.py"
RUNNER="$ROOT/validation/level5/run_rank2_modal_decomposition.sh"

TRACK="$PARENT/inputs/xsm/solver_track.xsm"
PRE_RETURN="$PARENT/inputs/xsm/state9_pre_return.xsm"
PREVIOUS_STATE="$PARENT/inputs/xsm/state8_complete.xsm"
R1A_SYS="$PARENT/rank1_a/state9_system.xsm"
R1A_AX="$PARENT/rank1_a/state9_axial.xsm"
R1A_STATE="$PARENT/rank1_a/state9_complete.xsm"
R1B_SYS="$PARENT/rank1_b/state9_system.xsm"
R1B_AX="$PARENT/rank1_b/state9_axial.xsm"
R1B_STATE="$PARENT/rank1_b/state9_complete.xsm"
R2A_SYS="$PARENT/rank2_a/state9_system.xsm"
R2A_AX="$PARENT/rank2_a/state9_axial.xsm"
R2A_STATE="$PARENT/rank2_a/state9_complete.xsm"
R2B_SYS="$PARENT/rank2_b/state9_system.xsm"
R2B_AX="$PARENT/rank2_b/state9_axial.xsm"
R2B_STATE="$PARENT/rank2_b/state9_complete.xsm"
PARENT_RESPONSE="$PARENT/results/response.tsv"
PARENT_COMPARISON="$PARENT/results/comparison.tsv"
GANLIB_LIBRARY="$GANLIB_PARENT/inputs/libGanlib.a"
GANLIB_MODULES="$GANLIB_PARENT/inputs/ganlib_modules"

EXPECTED_PARENT_INPUT=c9d38bacc95bdba0dd76327fc95bfffd898db6f9a4c34342f81c726382923947
EXPECTED_PARENT_ARTIFACT=404e4dcb669a0b59d145aae5803c6d76b5f0ddde4935e2d2225a5eb2a3028f07
EXPECTED_GANLIB_PARENT_INPUT=387e5d58f0776be2a513b6a97e14740c8faf6848d818aff207cd34fa51453a82
EXPECTED_GANLIB_PARENT_ARTIFACT=8984fbd196670b20ebb49c4516bff4ed6103cf9eb5b84772e611b020ef445aaa
EXPECTED_TRACK=101ba0ad64c91723fdeb002e62c6226347fcfaeff188e125d699d70e113febc7
EXPECTED_PRE_RETURN=653798ef24dc226819d795d66bdb112ec3726b37512b85f1c3f1e1da0121d7e9
EXPECTED_PREVIOUS=269723248e7d87f4134341b499064d5634b86259b0b1d34f60e1d3bda319d14c
EXPECTED_R1_SYS=9f4997157c58722e945b926920214021cfd5d863b36b6ffa7696d82c7c8661d5
EXPECTED_R1_AX=0819ebacd58358ec3d5cac0724757c683f2fe1cfcd863a2a8d44f2bb0532752f
EXPECTED_R1_STATE=e0445048375a1474d541718589cdff2aca743c86334698ab8ebead86cb4fdd12
EXPECTED_R2_SYS=a271e08e53a93eb5161da59cd449780e84ef4c6e674a35a23a724254c6da4af9
EXPECTED_R2_AX=3c03048a00e004b2a49a61abe4ce84e9f4e2a9f9a70774a2ab72e008cb2659df
EXPECTED_R2_STATE=9837ee0e68968929ffe81dbd4432a0ddf503a49eea443d7d461337499ca26815
EXPECTED_GANLIB=18f2eeb58e7d3c483ab513d6283c5b93a57fcc6e9a9505fca0948653ce84fabb

FC=${FC:-gfortran}
PYTHON=${PYTHON:-python3}
FC_PATH=$(command -v "$FC")
PYTHON_PATH=$(command -v "$PYTHON")

for input in \
  "$PROTOCOL" "$SOURCE" "$REDUCER" "$CHECKER" "$TESTS" "$RUNNER" \
  "$TRACK" "$PRE_RETURN" "$PREVIOUS_STATE" \
  "$R1A_SYS" "$R1A_AX" "$R1A_STATE" \
  "$R1B_SYS" "$R1B_AX" "$R1B_STATE" \
  "$R2A_SYS" "$R2A_AX" "$R2A_STATE" \
  "$R2B_SYS" "$R2B_AX" "$R2B_STATE" \
  "$PARENT_RESPONSE" "$PARENT_COMPARISON" \
  "$PARENT/input_manifest.sha256" "$PARENT/artifact_manifest.sha256" \
  "$PARENT/symlink_manifest.txt" "$PARENT/check.log" \
  "$GANLIB_PARENT/input_manifest.sha256" \
  "$GANLIB_PARENT/artifact_manifest.sha256" \
  "$GANLIB_PARENT/symlink_manifest.txt" "$GANLIB_PARENT/check.log" \
  "$GANLIB_LIBRARY"
do
  test -f "$input"
  test ! -L "$input"
done
test -d "$GANLIB_MODULES"
test ! -L "$GANLIB_MODULES"
test -f "$GANLIB_MODULES/ganlib.mod"
test -z "$(find "$GANLIB_MODULES" -type l -print)"
test -x "$FC_PATH"
test -x "$PYTHON_PATH"

test "$(sha256sum "$PARENT/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_PARENT_INPUT"
test "$(sha256sum "$PARENT/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_PARENT_ARTIFACT"
test "$(sha256sum "$GANLIB_PARENT/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_GANLIB_PARENT_INPUT"
test "$(sha256sum "$GANLIB_PARENT/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_GANLIB_PARENT_ARTIFACT"
test "$(sha256sum "$TRACK" | awk '{print $1}')" = "$EXPECTED_TRACK"
test "$(sha256sum "$PRE_RETURN" | awk '{print $1}')" = "$EXPECTED_PRE_RETURN"
test "$(sha256sum "$PREVIOUS_STATE" | awk '{print $1}')" = "$EXPECTED_PREVIOUS"
test "$(sha256sum "$R1A_SYS" | awk '{print $1}')" = "$EXPECTED_R1_SYS"
test "$(sha256sum "$R1A_AX" | awk '{print $1}')" = "$EXPECTED_R1_AX"
test "$(sha256sum "$R1A_STATE" | awk '{print $1}')" = "$EXPECTED_R1_STATE"
test "$(sha256sum "$R2A_SYS" | awk '{print $1}')" = "$EXPECTED_R2_SYS"
test "$(sha256sum "$R2A_AX" | awk '{print $1}')" = "$EXPECTED_R2_AX"
test "$(sha256sum "$R2A_STATE" | awk '{print $1}')" = "$EXPECTED_R2_STATE"
test "$(sha256sum "$GANLIB_LIBRARY" | awk '{print $1}')" = "$EXPECTED_GANLIB"

cmp "$R1A_SYS" "$R1B_SYS"
cmp "$R1A_AX" "$R1B_AX"
cmp "$R1A_STATE" "$R1B_STATE"
cmp "$R2A_SYS" "$R2B_SYS"
cmp "$R2A_AX" "$R2B_AX"
cmp "$R2A_STATE" "$R2B_STATE"
test ! -s "$PARENT/symlink_manifest.txt"
test ! -s "$GANLIB_PARENT/symlink_manifest.txt"

mkdir -p "$ARTIFACTS"
test ! -e "$RUN"
test ! -L "$RUN"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another rank-2 modal decomposition owns $LOCK" >&2
  exit 2
fi

remove_runtime_links() (
  for branch in run_a run_b
  do
    work="$RUN/work_$branch"
    if test -d "$work"; then
      for name in track.xsm rank1_system.xsm rank1_axial.xsm \
        rank1_state.xsm rank2_system.xsm rank2_axial.xsm \
        rank2_state.xsm previous_state.xsm
      do
        if test -L "$work/$name"; then
          rm -f "$work/$name"
        fi
      done
      rmdir "$work" 2>/dev/null || true
    fi
  done
)

cleanup() {
  status=$?
  remove_runtime_links 2>/dev/null || true
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0; then
    echo "RANK-2 MODAL DECOMPOSITION FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p \
  "$RUN/inputs/ganlib_modules" "$RUN/inputs/upstream" \
  "$RUN/run_a/raw" "$RUN/run_a/derived" \
  "$RUN/run_b/raw" "$RUN/run_b/derived"

(
  cd "$PARENT"
  sha256sum -c input_manifest.sha256 > "$RUN/parent_input_check.log"
  sha256sum -c artifact_manifest.sha256 > "$RUN/parent_artifact_check.log"
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" = \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
  test -z "$(find . -type l -print)"
)
(
  cd "$GANLIB_PARENT"
  sha256sum -c input_manifest.sha256 > "$RUN/ganlib_parent_input_check.log"
  sha256sum -c artifact_manifest.sha256 > "$RUN/ganlib_parent_artifact_check.log"
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" = \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
  test -z "$(find . -type l -print)"
)

cp "$PROTOCOL" "$RUN/inputs/rank2_modal_decomposition_protocol.md"
cp "$SOURCE" "$RUN/inputs/raw_xsm_rank2_modal.f90"
cp "$REDUCER" "$RUN/inputs/reduce_rank2_modal_decomposition.py"
cp "$CHECKER" "$RUN/inputs/check_rank2_modal_decomposition.py"
cp "$TESTS" "$RUN/inputs/test_rank2_modal_decomposition.py"
cp "$RUNNER" "$RUN/inputs/run_rank2_modal_decomposition.sh"
cp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
cp "$GANLIB_MODULES"/*.mod "$RUN/inputs/ganlib_modules/"
cp "$PARENT/input_manifest.sha256" \
  "$RUN/inputs/upstream/online_input_manifest.sha256"
cp "$PARENT/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/online_artifact_manifest.sha256"
cp "$PARENT/symlink_manifest.txt" \
  "$RUN/inputs/upstream/online_symlink_manifest.txt"
cp "$PARENT/check.log" "$RUN/inputs/upstream/online_check.log"
cp "$PARENT_RESPONSE" "$RUN/inputs/upstream/response.tsv"
cp "$PARENT_COMPARISON" "$RUN/inputs/upstream/comparison.tsv"
cp "$GANLIB_PARENT/input_manifest.sha256" \
  "$RUN/inputs/upstream/ganlib_parent_input_manifest.sha256"
cp "$GANLIB_PARENT/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/ganlib_parent_artifact_manifest.sha256"
cp "$GANLIB_PARENT/symlink_manifest.txt" \
  "$RUN/inputs/upstream/ganlib_parent_symlink_manifest.txt"
cp "$GANLIB_PARENT/check.log" \
  "$RUN/inputs/upstream/ganlib_parent_check.log"

cmp "$PROTOCOL" "$RUN/inputs/rank2_modal_decomposition_protocol.md"
cmp "$SOURCE" "$RUN/inputs/raw_xsm_rank2_modal.f90"
cmp "$REDUCER" "$RUN/inputs/reduce_rank2_modal_decomposition.py"
cmp "$CHECKER" "$RUN/inputs/check_rank2_modal_decomposition.py"
cmp "$TESTS" "$RUN/inputs/test_rank2_modal_decomposition.py"
cmp "$RUNNER" "$RUN/inputs/run_rank2_modal_decomposition.sh"
cmp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
test -z "$(find "$RUN/inputs" -type l -print)"
test -z "$(find "$RUN/inputs" -type f -name '*.xsm' -print)"

(
  sha256sum \
    "$PROTOCOL" "$SOURCE" "$REDUCER" "$CHECKER" "$TESTS" "$RUNNER" \
    "$TRACK" "$PRE_RETURN" "$PREVIOUS_STATE" \
    "$R1A_SYS" "$R1A_AX" "$R1A_STATE" \
    "$R1B_SYS" "$R1B_AX" "$R1B_STATE" \
    "$R2A_SYS" "$R2A_AX" "$R2A_STATE" \
    "$R2B_SYS" "$R2B_AX" "$R2B_STATE" \
    "$PARENT_RESPONSE" "$PARENT_COMPARISON" \
    "$PARENT/input_manifest.sha256" "$PARENT/artifact_manifest.sha256" \
    "$PARENT/symlink_manifest.txt" "$PARENT/check.log" \
    "$GANLIB_PARENT/input_manifest.sha256" \
    "$GANLIB_PARENT/artifact_manifest.sha256" \
    "$GANLIB_PARENT/symlink_manifest.txt" "$GANLIB_PARENT/check.log" \
    "$GANLIB_LIBRARY"
  find "$GANLIB_MODULES" -type f -name '*.mod' -exec sha256sum {} \; | sort
) > "$RUN/upstream_sources.sha256"
sha256sum -c "$RUN/upstream_sources.sha256" \
  > "$RUN/upstream_sources_initial_check.log"

if rg -qi '\b(LCMPUT|LCMPDL|LCMPPD|LCMPPL|LCMPTC|LCMPLC|LCMEQU|LCMDEL|LCMEXP|REDPUT)[[:space:]]*\(' \
  "$RUN/inputs/raw_xsm_rank2_modal.f90"; then
  echo "rank-2 modal reader contains a forbidden mutation" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(call[[:space:]]+)?(SPO[A-Z0-9_]*|SPOT[A-Z0-9_]*|ASM|FLU|DRAGON)[[:space:]]*[:(]' \
  "$RUN/inputs/raw_xsm_rank2_modal.f90"; then
  echo "rank-2 modal reader contains a forbidden solver call" >&2
  exit 2
fi
LCMOP_COUNT=$(rg -ic 'call[[:space:]]+LCMOP[[:space:]]*\(' \
  "$RUN/inputs/raw_xsm_rank2_modal.f90" || true)
READ_ONLY_LCMOP_COUNT=$(rg -ic \
  'call[[:space:]]+LCMOP[[:space:]]*\([^,]+,[^,]+,[[:space:]]*2[[:space:]]*,[[:space:]]*2[[:space:]]*,[[:space:]]*0[[:space:]]*\)' \
  "$RUN/inputs/raw_xsm_rank2_modal.f90" || true)
test "${LCMOP_COUNT:-0}" -ge 1
test "${READ_ONLY_LCMOP_COUNT:-0}" -eq "${LCMOP_COUNT:-0}"
if rg -qi '\bmath\.isclose\b|\b(rel_tol|abs_tol|alpha|omega|relaxation|empirical)[[:space:]]*=' \
  "$RUN/inputs/reduce_rank2_modal_decomposition.py" \
  "$RUN/inputs/check_rank2_modal_decomposition.py"; then
  echo "rank-2 modal audit contains a forbidden adjustable tolerance" >&2
  exit 2
fi

BUILD_FLAGS="-std=f2008 -O0 -ffp-contract=off -fno-fast-math -Wall -Wextra -Werror"
{
  echo "FC=$FC_PATH"
  "$FC_PATH" --version | head -1
  echo "FLAGS=$BUILD_FLAGS"
  echo "LINK_LIBRARY=inputs/libGanlib.a"
  echo "LINK_EXTRA=-lstdc++"
  echo "GANLIB_PROVENANCE=level5-frozen-scalar-residual"
  uname -a
} > "$RUN/build_environment.txt"

"$FC_PATH" -std=f2008 -O0 -ffp-contract=off -fno-fast-math \
  -Wall -Wextra -Werror -I "$RUN/inputs/ganlib_modules" \
  "$RUN/inputs/raw_xsm_rank2_modal.f90" \
  "$RUN/inputs/libGanlib.a" -lstdc++ \
  -o "$RUN/inputs/raw_xsm_rank2_modal" \
  > "$RUN/build.log" 2> "$RUN/build.err"
test ! -s "$RUN/build.err"
test -x "$RUN/inputs/raw_xsm_rank2_modal"
nm "$RUN/inputs/raw_xsm_rank2_modal" > "$RUN/nm.log"
if rg -qi 'spole1|spoleak|spoconv|spoproj|spot1p|spof|[[:space:]]dragon([[:space:]]|$)' \
  "$RUN/nm.log"; then
  echo "Ganlib-only reader contains a forbidden SPOT/Dragon symbol" >&2
  exit 2
fi
if command -v otool >/dev/null 2>&1; then
  otool -L "$RUN/inputs/raw_xsm_rank2_modal" > "$RUN/dynamic_libraries.log"
fi

(
  cd "$RUN/inputs"
  "$PYTHON_PATH" -m unittest test_rank2_modal_decomposition.py
) > "$RUN/test.log" 2>&1
rg -q '^OK$' "$RUN/test.log"

(
  cd "$RUN"
  find inputs -type f -exec sha256sum {} \; | sort > input_manifest.sha256
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" = \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  sha256sum -c input_manifest.sha256 > input_manifest_check.log
)

{
  echo "MODE=frozen x9 rank-1/rank-2 archived P0 modal decomposition"
  echo "PARENT=level5-rank2-online-response"
  echo "GANLIB_ONLY_READER=YES"
  echo "DRAGON_EXECUTED=NO"
  echo "ASSEMBLY_EXECUTED=NO"
  echo "TRANSPORT_SOLVES=0"
  echo "RADIAL_SOLVES=0"
  echo "AXIAL_SOLVES=0"
  echo "RELAXATION_COEFFICIENTS=0"
  echo "EMPIRICAL_COEFFICIENTS=0"
  echo "RANK3_EXECUTED=NO"
  echo "X10_EXECUTED=NO"
  echo "FULL_ANGULAR_MODAL_AMPLITUDES=NOT_ARCHIVED"
  echo "INTERPRETATION=exact projector and direct-leakage algebra for archived P0 fields only"
} > "$RUN/run_environment.txt"

run_branch() (
  branch=$1
  r1_sys=$2
  r1_ax=$3
  r1_state=$4
  r2_sys=$5
  r2_ax=$6
  r2_state=$7
  work="$RUN/work_$branch"
  mkdir "$work"
  ln -s "$TRACK" "$work/track.xsm"
  ln -s "$r1_sys" "$work/rank1_system.xsm"
  ln -s "$r1_ax" "$work/rank1_axial.xsm"
  ln -s "$r1_state" "$work/rank1_state.xsm"
  ln -s "$r2_sys" "$work/rank2_system.xsm"
  ln -s "$r2_ax" "$work/rank2_axial.xsm"
  ln -s "$r2_state" "$work/rank2_state.xsm"
  ln -s "$PREVIOUS_STATE" "$work/previous_state.xsm"
  (
    cd "$work"
    ../inputs/raw_xsm_rank2_modal \
      track.xsm rank1_system.xsm rank1_axial.xsm rank1_state.xsm \
      rank2_system.xsm rank2_axial.xsm rank2_state.xsm \
      previous_state.xsm "../$branch/raw"
  ) > "$RUN/$branch/reader.log" 2> "$RUN/$branch/reader.err"
  test ! -s "$RUN/$branch/reader.err"
  for name in track.xsm rank1_system.xsm rank1_axial.xsm \
    rank1_state.xsm rank2_system.xsm rank2_axial.xsm \
    rank2_state.xsm previous_state.xsm
  do
    rm -f "$work/$name"
  done
  rmdir "$work"
  "$PYTHON_PATH" "$RUN/inputs/reduce_rank2_modal_decomposition.py" \
    "$RUN/$branch/raw" "$RUN/$branch/derived" \
    > "$RUN/$branch/reducer.log" 2> "$RUN/$branch/reducer.err"
  test ! -s "$RUN/$branch/reducer.err"
)

run_branch run_a \
  "$R1A_SYS" "$R1A_AX" "$R1A_STATE" \
  "$R2A_SYS" "$R2A_AX" "$R2A_STATE"
run_branch run_b \
  "$R1B_SYS" "$R1B_AX" "$R1B_STATE" \
  "$R2B_SYS" "$R2B_AX" "$R2B_STATE"

for branch in run_a run_b
do
  test "$(wc -l < "$RUN/$branch/raw/geometry.tsv" | tr -d ' ')" -eq 481
  test "$(wc -l < "$RUN/$branch/raw/basis.tsv" | tr -d ' ')" -eq 2961
  test "$(wc -l < "$RUN/$branch/raw/pod_meta.tsv" | tr -d ' ')" -eq 371
  test "$(wc -l < "$RUN/$branch/raw/system_common.tsv" | tr -d ' ')" -eq 45881
  test "$(wc -l < "$RUN/$branch/raw/unknowns.tsv" | tr -d ' ')" -eq 737041
  test "$(wc -l < "$RUN/$branch/raw/archive_cells.tsv" | tr -d ' ')" -eq 8881
  test "$(wc -l < "$RUN/$branch/raw/leakage.tsv" | tr -d ' ')" -eq 1111
  test "$(wc -l < "$RUN/$branch/raw/anchors.tsv" | tr -d ' ')" -eq 22
  test "$(wc -l < "$RUN/$branch/derived/basis_gate.tsv" | tr -d ' ')" -eq 371
  test "$(wc -l < "$RUN/$branch/derived/field_block.tsv" | tr -d ' ')" -eq 66971
  test "$(wc -l < "$RUN/$branch/derived/field_global.tsv" | tr -d ' ')" -eq 4
  test "$(wc -l < "$RUN/$branch/derived/leakage_components.tsv" | tr -d ' ')" -eq 1111
  test "$(wc -l < "$RUN/$branch/derived/leakage_summary.tsv" | tr -d ' ')" -eq 2
  test "$(wc -l < "$RUN/$branch/derived/residual_replay.tsv" | tr -d ' ')" -eq 3
  test "$(wc -l < "$RUN/$branch/derived/classification.tsv" | tr -d ' ')" -eq 6
done

(
  cd "$RUN/run_a/raw"
  find . -type f -exec sha256sum {} \; | sort
) > "$RUN/run_a_raw.sha256"
(
  cd "$RUN/run_b/raw"
  find . -type f -exec sha256sum {} \; | sort
) > "$RUN/run_b_raw.sha256"
(
  cd "$RUN/run_a/derived"
  find . -type f -exec sha256sum {} \; | sort
) > "$RUN/run_a_derived.sha256"
(
  cd "$RUN/run_b/derived"
  find . -type f -exec sha256sum {} \; | sort
) > "$RUN/run_b_derived.sha256"
cmp "$RUN/run_a_raw.sha256" "$RUN/run_b_raw.sha256"
cmp "$RUN/run_a_derived.sha256" "$RUN/run_b_derived.sha256"
cmp "$RUN/run_a/reader.log" "$RUN/run_b/reader.log"
cmp "$RUN/run_a/reducer.log" "$RUN/run_b/reducer.log"

"$PYTHON_PATH" "$RUN/inputs/check_rank2_modal_decomposition.py" \
  --source "$RUN/inputs/raw_xsm_rank2_modal.f90" \
  --reader "$RUN/inputs/raw_xsm_rank2_modal" \
  --reducer "$RUN/inputs/reduce_rank2_modal_decomposition.py" \
  --protocol "$RUN/inputs/rank2_modal_decomposition_protocol.md" \
  --track "$TRACK" \
  --rank1-system-a "$R1A_SYS" --rank1-axial-a "$R1A_AX" \
  --rank1-state-a "$R1A_STATE" \
  --rank1-system-b "$R1B_SYS" --rank1-axial-b "$R1B_AX" \
  --rank1-state-b "$R1B_STATE" \
  --rank2-system-a "$R2A_SYS" --rank2-axial-a "$R2A_AX" \
  --rank2-state-a "$R2A_STATE" \
  --rank2-system-b "$R2B_SYS" --rank2-axial-b "$R2B_AX" \
  --rank2-state-b "$R2B_STATE" \
  --previous-state "$PREVIOUS_STATE" \
  --parent-response "$PARENT_RESPONSE" \
  --parent-comparison "$PARENT_COMPARISON" \
  --run-a "$RUN/run_a" --run-b "$RUN/run_b" \
  > "$RUN/check.log" 2> "$RUN/check.err"
test ! -s "$RUN/check.err"
rg -q '^RANK2 MODAL DECOMPOSITION CHECK PASS:' "$RUN/check.log"
cat "$RUN/check.log"

remove_runtime_links
(
  cd "$PARENT"
  sha256sum -c input_manifest.sha256 > "$RUN/parent_input_post_check.log"
  sha256sum -c artifact_manifest.sha256 > "$RUN/parent_artifact_post_check.log"
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" = \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
  test -z "$(find . -type l -print)"
)
(
  cd "$GANLIB_PARENT"
  sha256sum -c input_manifest.sha256 > "$RUN/ganlib_parent_input_post_check.log"
  sha256sum -c artifact_manifest.sha256 > "$RUN/ganlib_parent_artifact_post_check.log"
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" = \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
  test -z "$(find . -type l -print)"
)
(
  cd "$RUN"
  sha256sum -c input_manifest.sha256 > input_manifest_post_check.log
  sha256sum -c upstream_sources.sha256 > upstream_sources_post_check.log
  test -z "$(find . -type l -print)"
  : > symlink_manifest.txt
  find . -type f ! -name artifact_manifest.sha256 \
    -exec sha256sum {} \; | sort > artifact_manifest.sha256
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
  sha256sum -c artifact_manifest.sha256 > /dev/null
)

test ! -e "$FINAL"
test ! -L "$FINAL"
mv "$RUN" "$FINAL"
RUN="$FINAL"

set +e
(
  set -e
  cd "$FINAL"
  sha256sum -c input_manifest.sha256 > /dev/null
  sha256sum -c artifact_manifest.sha256 > /dev/null
  sha256sum -c upstream_sources.sha256 > /dev/null
  test ! -s symlink_manifest.txt
  test -z "$(find . -type l -print)"
  rg -q '^RANK2 MODAL DECOMPOSITION CHECK PASS:' check.log
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
)
post_status=$?
set -e
if test "$post_status" -ne 0; then
  FAILED="$ARTIFACTS/.level5-rank2-modal-decomposition-post-failed-${STAMP}-$$"
  mv "$FINAL" "$FAILED"
  RUN="$FAILED"
  exit 2
fi

rmdir "$LOCK"
trap - EXIT HUP INT TERM
echo "RANK-2 MODAL DECOMPOSITION PUBLISHED: $FINAL"
