#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
OMP_NUM_THREADS=1
LC_ALL=C
export PYTHONDONTWRITEBYTECODE OMP_NUM_THREADS LC_ALL

PYTHON=${PYTHON:-python3}
FC=${FC:-gfortran}
PYTHON_PATH=$(command -v "$PYTHON")
PYTHON3_PATH=$(command -v python3)
FC_PATH=$(command -v "$FC")

ARTIFACTS="$ROOT/validation/artifacts"
TRAJECTORY="$ARTIFACTS/level5-self-consistent-rank-trajectory"
OLD_RHS="$ARTIFACTS/level5-raw-xsm-rhs"
GANLIB="$ARTIFACTS/level5-raw-xsm-feedback"
FINAL="$ARTIFACTS/level5-self-consistent-rank-rhs"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
STAGE="$ARTIFACTS/.level5-self-consistent-rank-rhs-${STAMP}-$$"
CANDIDATE="$STAGE"
LOCK="$ARTIFACTS/.level5-self-consistent-rank-rhs.lock"
POSTCHECK="$ARTIFACTS/.level5-self-consistent-rank-rhs-postcheck-${STAMP}-$$"

LEVEL5="$ROOT/validation/level5"
SYMLINK_CHECKER="$ROOT/validation/check_symlink_manifest.py"
PROTOCOL="$LEVEL5/self_consistent_rank_rhs_protocol.md"
PROTOCOL_LOCK="$LEVEL5/self_consistent_rank_rhs_protocol.sha256"
BINDING="$LEVEL5/self_consistent_rank_rhs_execution_binding.sha256"
RAW_SOURCE="$LEVEL5/raw_xsm_rhs.f90"
SINGLE_REDUCER="$LEVEL5/reduce_raw_xsm_rhs.py"
SINGLE_CHECKER="$LEVEL5/check_raw_xsm_rhs.py"
COMPARISON_REDUCER="$LEVEL5/reduce_raw_xsm_rhs_comparison.py"
COMPARISON_CHECKER="$LEVEL5/check_raw_xsm_rhs_comparison.py"
COMPARISON_TESTS="$LEVEL5/test_raw_xsm_rhs_comparison.py"
RUNNER="$LEVEL5/run_self_consistent_rank_rhs.sh"
RUNNER_LOCK="$LEVEL5/run_self_consistent_rank_rhs.sha256"
GANLIB_LIBRARY="$GANLIB/inputs/libGanlib.a"
GANLIB_MODULES="$GANLIB/inputs/ganlib_modules"

# These hashes bind the already accepted parents and unchanged primitive
# reader/reducer.  EXPECTED_BINDING seals the complete new Python/protocol
# surface; the input manifest then seals its copied executable realization.
EXPECTED_PROTOCOL=7216d69425fe1cf76a5981a60b32eb0a55aa55ff268ab9ec22a4457638f2d97e
EXPECTED_PROTOCOL_LOCK=06b861c516aceda2ea013049e4da49f2bf6a6ca36bcd0cb5e33c323dd06a84c6
EXPECTED_BINDING=b08b4b871188bbec9bb1c4bf93a01a1ad0634d5a09392b35eb63c91f23cb825d
EXPECTED_RAW_SOURCE=729fb10b5f0b2b4b2ec1be63b3c5a1a963a555b38fc5c8a575ceaab8b604bce3
EXPECTED_SINGLE_REDUCER=3c963af286b702ae8829ec936b44c0a53b5882dfaff26a4c32282dd91a20fe00
EXPECTED_SINGLE_CHECKER=77ea8528dfc1ebf2e8b6556087b7d7841bb33e5103cb4e8379f63e65f95cc699
EXPECTED_SYMLINK_CHECKER=230c528e6fcac053c0600c0db24bb5ba4857ab6cf0c4d1372d46ab3835f1e9f2
EXPECTED_GANLIB_LIBRARY=18f2eeb58e7d3c483ab513d6283c5b93a57fcc6e9a9505fca0948653ce84fabb
EXPECTED_TRAJECTORY_INPUT=3a1f8881516d35eae9a260cb20b0a36b5a7414f8808804586cb83a3e9064441b
EXPECTED_TRAJECTORY_BRANCH=633d35232472a3adf84962a31cdc476b624476eed50077b85e286bbd8c37ac71
EXPECTED_TRAJECTORY_ARTIFACT=1148883f35cc7ab4a0c6f2310b72e9f43a7c0efd919d6f09b64ffb37fc00a454
EXPECTED_RANK1_TRAJECTORY=b0f956f9de3567dafdb4d6507b4b31877e24b8b7eb43a410b9f339dd12125b25
EXPECTED_RANK2_TRAJECTORY=fcc34ff63c9c489e4564ae1afdf96ecade21654fff806195eaf6de03067a1695
EXPECTED_OLD_RHS_INPUT=4658fa735f1ed338b63d716743ef53b87288452bc1a5a435c40114f587585288
EXPECTED_OLD_RHS_ARTIFACT=67a7d848ad0459bc95a4f1b48ebb0a208f3c1740753d1fea96ebdea2445d9de9
EXPECTED_GANLIB_INPUT=cc7f0c1175a35145fd8396060a5ba4a24fdfa3411e341f00325428581e3c1d25
EXPECTED_GANLIB_ARTIFACT=ca10044d3b843a78d93ffc66160be16ab0dd2a2a0961ed960b7b682f719006a5

check_hash() {
  test "$(sha256sum "$1" | awk '{print $1}')" = "$2"
}

for required in \
  "$PROTOCOL" "$PROTOCOL_LOCK" "$BINDING" "$RAW_SOURCE" "$SINGLE_REDUCER" \
  "$SINGLE_CHECKER" "$COMPARISON_REDUCER" "$COMPARISON_CHECKER" \
  "$COMPARISON_TESTS" "$RUNNER" "$RUNNER_LOCK" "$SYMLINK_CHECKER" \
  "$GANLIB_LIBRARY" \
  "$TRAJECTORY/input_manifest.sha256" \
  "$TRAJECTORY/input_manifest_lock.sha256" \
  "$TRAJECTORY/branch_replay_manifest.sha256" \
  "$TRAJECTORY/artifact_manifest.sha256" \
  "$TRAJECTORY/results/raw_binary64/rank1_a.tsv" \
  "$TRAJECTORY/results/raw_binary64/rank1_b.tsv" \
  "$TRAJECTORY/results/raw_binary64/rank2_a.tsv" \
  "$TRAJECTORY/results/raw_binary64/rank2_b.tsv" \
  "$OLD_RHS/input_manifest.sha256" "$OLD_RHS/artifact_manifest.sha256" \
  "$GANLIB/input_manifest.sha256" "$GANLIB/artifact_manifest.sha256"
do
  test -f "$required"
  test ! -L "$required"
  test -s "$required"
done
for package in "$TRAJECTORY" "$OLD_RHS" "$GANLIB"
do
  test -d "$package"
  test ! -L "$package"
done
test -x "$PYTHON_PATH"
test -x "$PYTHON3_PATH"
test -x "$FC_PATH"
test -d "$GANLIB_MODULES"
test ! -L "$GANLIB_MODULES"
test -f "$GANLIB_MODULES/ganlib.mod"
test "$(find "$GANLIB_MODULES" -type f -name '*.mod' | wc -l | tr -d ' ')" -eq 8
test -z "$(find "$GANLIB_MODULES" -type l -print)"

# check_raw_xsm_rhs.py deliberately invokes python3 for its isolated reducer
# replay.  Require that name to resolve to the same interpreter selected here.
PYTHON_REAL=$("$PYTHON_PATH" -B -c 'import os,sys; print(os.path.realpath(sys.executable))')
PYTHON3_REAL=$("$PYTHON3_PATH" -B -c 'import os,sys; print(os.path.realpath(sys.executable))')
test "$PYTHON_REAL" = "$PYTHON3_REAL"

check_hash "$PROTOCOL" "$EXPECTED_PROTOCOL"
check_hash "$PROTOCOL_LOCK" "$EXPECTED_PROTOCOL_LOCK"
check_hash "$BINDING" "$EXPECTED_BINDING"
check_hash "$RAW_SOURCE" "$EXPECTED_RAW_SOURCE"
check_hash "$SINGLE_REDUCER" "$EXPECTED_SINGLE_REDUCER"
check_hash "$SINGLE_CHECKER" "$EXPECTED_SINGLE_CHECKER"
check_hash "$SYMLINK_CHECKER" "$EXPECTED_SYMLINK_CHECKER"
check_hash "$GANLIB_LIBRARY" "$EXPECTED_GANLIB_LIBRARY"
check_hash "$TRAJECTORY/input_manifest.sha256" "$EXPECTED_TRAJECTORY_INPUT"
check_hash "$TRAJECTORY/branch_replay_manifest.sha256" "$EXPECTED_TRAJECTORY_BRANCH"
check_hash "$TRAJECTORY/artifact_manifest.sha256" "$EXPECTED_TRAJECTORY_ARTIFACT"
check_hash "$TRAJECTORY/results/raw_binary64/rank1_a.tsv" "$EXPECTED_RANK1_TRAJECTORY"
check_hash "$TRAJECTORY/results/raw_binary64/rank2_a.tsv" "$EXPECTED_RANK2_TRAJECTORY"
check_hash "$OLD_RHS/input_manifest.sha256" "$EXPECTED_OLD_RHS_INPUT"
check_hash "$OLD_RHS/artifact_manifest.sha256" "$EXPECTED_OLD_RHS_ARTIFACT"
check_hash "$GANLIB/input_manifest.sha256" "$EXPECTED_GANLIB_INPUT"
check_hash "$GANLIB/artifact_manifest.sha256" "$EXPECTED_GANLIB_ARTIFACT"

test "$(cat "$PROTOCOL_LOCK")" = \
  "$EXPECTED_PROTOCOL  validation/level5/self_consistent_rank_rhs_protocol.md"
test "$(cat "$RUNNER_LOCK")" = \
  "$(sha256sum "$RUNNER" | awk '{print $1}')  validation/level5/run_self_consistent_rank_rhs.sh"
(
  cd "$ROOT"
  sha256sum -c validation/level5/self_consistent_rank_rhs_protocol.sha256
  sha256sum -c validation/level5/self_consistent_rank_rhs_execution_binding.sha256
  sha256sum -c validation/level5/run_self_consistent_rank_rhs.sha256
) >/dev/null

COMPARISON_REDUCER_START=$(sha256sum "$COMPARISON_REDUCER" | awk '{print $1}')
COMPARISON_CHECKER_START=$(sha256sum "$COMPARISON_CHECKER" | awk '{print $1}')
COMPARISON_TESTS_START=$(sha256sum "$COMPARISON_TESTS" | awk '{print $1}')
RUNNER_START=$(sha256sum "$RUNNER" | awk '{print $1}')
RUNNER_LOCK_START=$(sha256sum "$RUNNER_LOCK" | awk '{print $1}')

mkdir -p "$ARTIFACTS"
test ! -e "$STAGE"
test ! -L "$STAGE"
test ! -e "$POSTCHECK"
test ! -L "$POSTCHECK"
# Ignore termination signals only across the short interval between atomic
# lock acquisition and installation of the full cleanup state machine.  A
# pre-acquisition handler must never remove a lock owned by another process.
trap '' HUP INT TERM
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another self-consistent rank RHS audit owns $LOCK" >&2
  exit 2
fi

PUBLISHED=0
PUBLISHING=0
cleanup() {
  status=$?
  cleanup_failure=0
  if test "$status" -ne 0; then
    nested_candidate="$FINAL/${CANDIDATE##*/}"
    if test "$PUBLISHING" -eq 1 && test ! -e "$CANDIDATE" \
      && test -e "$nested_candidate"; then
      if mv "$nested_candidate" "$CANDIDATE"; then
        PUBLISHING=0
        STAGE="$CANDIDATE"
      else
        echo "FATAL: unable to recover nested unpublished candidate" >&2
        cleanup_failure=1
      fi
    fi
    quarantine=0
    if test "$PUBLISHED" -eq 1 && test -e "$FINAL"; then
      quarantine=1
    elif test "$PUBLISHING" -eq 1 && test -e "$FINAL" \
      && test ! -e "$CANDIDATE"; then
      quarantine=1
    fi
    if test "$quarantine" -eq 1; then
      failure_path="${FINAL}.postcheck-failed-${STAMP}-$$"
      test ! -e "$failure_path"
      if mv "$FINAL" "$failure_path"; then
        if test ! -e "$FINAL" && test -d "$failure_path"; then
          STAGE="$failure_path"
        else
          echo "FATAL: postcheck candidate quarantine is incomplete" >&2
          cleanup_failure=1
        fi
      else
        echo "FATAL: unable to quarantine failed published candidate" >&2
        cleanup_failure=1
      fi
    fi
    echo "SELF-CONSISTENT RANK RHS AUDIT FAILED; evidence retained at $STAGE" >&2
  fi
  if ! rmdir "$LOCK"; then
    echo "FATAL: unable to release $LOCK" >&2
    cleanup_failure=1
  fi
  if test "$cleanup_failure" -ne 0; then
    return 3
  fi
  return "$status"
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

# This is a new publication.  Never replace or back up an existing result.
test ! -e "$FINAL"
test ! -L "$FINAL"

mkdir -p \
  "$STAGE/inputs/workspace/validation/level5" \
  "$STAGE/inputs/workspace/validation" \
  "$STAGE/inputs/tools/ganlib_modules" \
  "$STAGE/inputs/upstream/trajectory" \
  "$STAGE/inputs/upstream/old_rhs" \
  "$STAGE/inputs/upstream/ganlib" \
  "$STAGE/inputs/branches" \
  "$STAGE/inputs/trajectory" \
  "$STAGE/results/branches" \
  "$STAGE/statuses"

replay_package() (
  label=$1
  package=$2
  phase=$3
  output=$4
  expected_input=$5
  expected_artifact=$6
  check_hash "$package/input_manifest.sha256" "$expected_input"
  check_hash "$package/artifact_manifest.sha256" "$expected_artifact"
  (
    cd "$package"
    if test -f input_manifest_lock.sha256; then
      sha256sum -c input_manifest_lock.sha256
    fi
    sha256sum -c input_manifest.sha256
    sha256sum -c artifact_manifest.sha256
    test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq \
      "$(find . -type f ! -path ./artifact_manifest.sha256 | wc -l | tr -d ' ')"
    test -z "$(find . -type f -links +1 -print)"
    if test -f symlink_manifest.txt; then
      "$PYTHON_PATH" -B "$SYMLINK_CHECKER" \
        "$package" "$package/symlink_manifest.txt"
    else
      test -z "$(find . -type l -print)"
    fi
  ) > "$output/${phase}_${label}_manifests.log"
)

replay_trajectory() {
  phase=$1
  output=$2
  replay_package trajectory "$TRAJECTORY" "$phase" "$output" \
    "$EXPECTED_TRAJECTORY_INPUT" "$EXPECTED_TRAJECTORY_ARTIFACT"
  check_hash "$TRAJECTORY/branch_replay_manifest.sha256" \
    "$EXPECTED_TRAJECTORY_BRANCH"
  (
    cd "$TRAJECTORY"
    sha256sum -c branch_replay_manifest.sha256
  ) > "$output/${phase}_trajectory_branch_manifest.log"
  check_hash "$TRAJECTORY/results/raw_binary64/rank1_a.tsv" \
    "$EXPECTED_RANK1_TRAJECTORY"
  check_hash "$TRAJECTORY/results/raw_binary64/rank2_a.tsv" \
    "$EXPECTED_RANK2_TRAJECTORY"
  cmp "$TRAJECTORY/results/raw_binary64/rank1_a.tsv" \
    "$TRAJECTORY/results/raw_binary64/rank1_b.tsv"
  cmp "$TRAJECTORY/results/raw_binary64/rank2_a.tsv" \
    "$TRAJECTORY/results/raw_binary64/rank2_b.tsv"
}

replay_all_parents() {
  phase=$1
  output=$2
  check_hash "$SYMLINK_CHECKER" "$EXPECTED_SYMLINK_CHECKER"
  replay_trajectory "$phase" "$output"
  replay_package old_rhs "$OLD_RHS" "$phase" "$output" \
    "$EXPECTED_OLD_RHS_INPUT" "$EXPECTED_OLD_RHS_ARTIFACT"
  replay_package ganlib "$GANLIB" "$phase" "$output" \
    "$EXPECTED_GANLIB_INPUT" "$EXPECTED_GANLIB_ARTIFACT"
}

replay_all_parents before "$STAGE/statuses"

FROZEN_LEVEL5="$STAGE/inputs/workspace/validation/level5"
FROZEN_SYMLINK_CHECKER="$STAGE/inputs/workspace/validation/check_symlink_manifest.py"
for source in \
  "$PROTOCOL" "$PROTOCOL_LOCK" "$BINDING" "$RAW_SOURCE" "$SINGLE_REDUCER" \
  "$SINGLE_CHECKER" "$COMPARISON_REDUCER" "$COMPARISON_CHECKER" \
  "$COMPARISON_TESTS" "$RUNNER" "$RUNNER_LOCK"
do
  cp -p "$source" "$FROZEN_LEVEL5/${source##*/}"
done
cp -p "$SYMLINK_CHECKER" "$FROZEN_SYMLINK_CHECKER"
cp -p "$GANLIB_LIBRARY" "$STAGE/inputs/tools/libGanlib.a"
cp -p "$GANLIB_MODULES"/*.mod "$STAGE/inputs/tools/ganlib_modules/"

for manifest in input_manifest.sha256 input_manifest_lock.sha256 \
  branch_replay_manifest.sha256 artifact_manifest.sha256 \
  symlink_manifest.txt hardlink_manifest.txt
do
  if test -f "$TRAJECTORY/$manifest"; then
    cp -p "$TRAJECTORY/$manifest" "$STAGE/inputs/upstream/trajectory/$manifest"
  fi
done
for manifest in input_manifest.sha256 artifact_manifest.sha256 symlink_manifest.txt
do
  if test -f "$OLD_RHS/$manifest"; then
    cp -p "$OLD_RHS/$manifest" "$STAGE/inputs/upstream/old_rhs/$manifest"
  fi
  if test -f "$GANLIB/$manifest"; then
    cp -p "$GANLIB/$manifest" "$STAGE/inputs/upstream/ganlib/$manifest"
  fi
done

cp -p "$TRAJECTORY/results/raw_binary64/rank1_a.tsv" \
  "$STAGE/inputs/trajectory/rank1_a.tsv"
cp -p "$TRAJECTORY/results/raw_binary64/rank2_a.tsv" \
  "$STAGE/inputs/trajectory/rank2_a.tsv"
cmp "$TRAJECTORY/results/raw_binary64/rank1_a.tsv" \
  "$STAGE/inputs/trajectory/rank1_a.tsv"
cmp "$TRAJECTORY/results/raw_binary64/rank2_a.tsv" \
  "$STAGE/inputs/trajectory/rank2_a.tsv"

SCIENTIFIC_INPUTS='state7_axial.xsm initial_axial_track.xsm state8_pre_return.xsm state8_axial.xsm state9_pre_return.xsm'
for branch in rank1_a rank1_b rank2_a rank2_b
do
  mkdir "$STAGE/inputs/branches/$branch"
  for name in $SCIENTIFIC_INPUTS
  do
    source="$TRAJECTORY/$branch/$name"
    destination="$STAGE/inputs/branches/$branch/$name"
    test -f "$source"
    test ! -L "$source"
    test "$(stat -f '%l' "$source")" -eq 1
    cp -p "$source" "$destination"
    test -f "$destination"
    test ! -L "$destination"
    test "$(stat -f '%l' "$destination")" -eq 1
    cmp "$source" "$destination"
  done
done

test "$(find "$STAGE/inputs/branches" -type f | wc -l | tr -d ' ')" -eq 20
test -z "$(find "$STAGE/inputs/branches" -type l -print)"
test -z "$(find "$STAGE/inputs/branches" -type f -links +1 -print)"
find "$STAGE/inputs/branches" -type f -exec stat -f '%d %i %N' {} \; | sort \
  > "$STAGE/statuses/scientific_input_inodes.tsv"
awk '{ key=$1 SUBSEP $2; count[key]++ } \
  END { for (key in count) if (count[key] != 1) exit 1 }' \
  "$STAGE/statuses/scientific_input_inodes.tsv"
for rank in rank1 rank2
do
  for name in $SCIENTIFIC_INPUTS
  do
    cmp "$STAGE/inputs/branches/${rank}_a/$name" \
      "$STAGE/inputs/branches/${rank}_b/$name"
  done
done
(
  cd "$STAGE"
  find inputs/branches -type f -exec sha256sum {} \; | sort -k2,2 \
    > scientific_import_manifest.sha256
  test "$(wc -l < scientific_import_manifest.sha256 | tr -d ' ')" -eq 20
  sha256sum -c scientific_import_manifest.sha256 \
    > statuses/scientific_import_manifest_check.log
)
SCIENTIFIC_MANIFEST_SHA256=$(sha256sum \
  "$STAGE/scientific_import_manifest.sha256" | awk '{print $1}')
printf '%s  scientific_import_manifest.sha256\n' \
  "$SCIENTIFIC_MANIFEST_SHA256" \
  > "$STAGE/scientific_import_manifest_lock.sha256"
(
  cd "$STAGE"
  sha256sum -c scientific_import_manifest_lock.sha256 \
    > statuses/scientific_import_manifest_lock_check.log
)

check_hash "$FROZEN_LEVEL5/self_consistent_rank_rhs_protocol.md" "$EXPECTED_PROTOCOL"
check_hash "$FROZEN_LEVEL5/self_consistent_rank_rhs_protocol.sha256" \
  "$EXPECTED_PROTOCOL_LOCK"
check_hash "$FROZEN_LEVEL5/self_consistent_rank_rhs_execution_binding.sha256" \
  "$EXPECTED_BINDING"
check_hash "$FROZEN_LEVEL5/raw_xsm_rhs.f90" "$EXPECTED_RAW_SOURCE"
check_hash "$FROZEN_LEVEL5/reduce_raw_xsm_rhs.py" "$EXPECTED_SINGLE_REDUCER"
check_hash "$FROZEN_LEVEL5/check_raw_xsm_rhs.py" "$EXPECTED_SINGLE_CHECKER"
check_hash "$FROZEN_SYMLINK_CHECKER" "$EXPECTED_SYMLINK_CHECKER"
test "$(sha256sum "$FROZEN_LEVEL5/reduce_raw_xsm_rhs_comparison.py" | awk '{print $1}')" = \
  "$COMPARISON_REDUCER_START"
test "$(sha256sum "$FROZEN_LEVEL5/check_raw_xsm_rhs_comparison.py" | awk '{print $1}')" = \
  "$COMPARISON_CHECKER_START"
test "$(sha256sum "$FROZEN_LEVEL5/test_raw_xsm_rhs_comparison.py" | awk '{print $1}')" = \
  "$COMPARISON_TESTS_START"
test "$(sha256sum "$FROZEN_LEVEL5/run_self_consistent_rank_rhs.sh" | awk '{print $1}')" = \
  "$RUNNER_START"
check_hash "$FROZEN_LEVEL5/run_self_consistent_rank_rhs.sha256" \
  "$RUNNER_LOCK_START"
test "$(cat "$FROZEN_LEVEL5/run_self_consistent_rank_rhs.sha256")" = \
  "$RUNNER_START  validation/level5/run_self_consistent_rank_rhs.sh"
for module in "$GANLIB_MODULES"/*.mod
do
  cmp "$module" "$STAGE/inputs/tools/ganlib_modules/${module##*/}"
done
(
  cd "$STAGE/inputs/workspace"
  sha256sum -c \
    validation/level5/self_consistent_rank_rhs_execution_binding.sha256
) > "$STAGE/statuses/frozen_execution_binding_check.log"
(
  cd "$STAGE/inputs/workspace"
  sha256sum -c validation/level5/run_self_consistent_rank_rhs.sha256
) > "$STAGE/statuses/frozen_runner_lock_check.log"

BUILD_FLAGS='-std=f2008 -O0 -ffp-contract=off -fno-fast-math'
{
  echo "FC=$FC_PATH"
  "$FC_PATH" --version | head -1
  echo "PYTHON=$PYTHON_REAL"
  "$PYTHON_PATH" --version
  echo "FLAGS=$BUILD_FLAGS"
  echo "LINK_LIBRARY=inputs/tools/libGanlib.a"
  echo "LINK_EXTRA=-lstdc++"
  echo "DRAGON_LINKED=NO"
  uname -a
} > "$STAGE/statuses/build_environment.txt"

if rg -qi '\b(LCMPUT|LCMPDL|LCMPPD|LCMPPL|LCMPTC|LCMPLC|LCMEQU|LCMDEL|LCMEXP|REDPUT)[[:space:]]*\(' \
  "$FROZEN_LEVEL5/raw_xsm_rhs.f90"; then
  echo "raw RHS reader contains a forbidden mutation" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(call[[:space:]]+)?(SPO[A-Z0-9_]*|SPOT[A-Z0-9_]*|ASM|FLU|DRAGON)[[:space:]]*[:(]' \
  "$FROZEN_LEVEL5/raw_xsm_rhs.f90"; then
  echo "raw RHS reader contains a forbidden solver call" >&2
  exit 2
fi

"$FC_PATH" -std=f2008 -O0 -ffp-contract=off -fno-fast-math \
  -I "$STAGE/inputs/tools/ganlib_modules" \
  "$FROZEN_LEVEL5/raw_xsm_rhs.f90" \
  "$STAGE/inputs/tools/libGanlib.a" -lstdc++ \
  -o "$STAGE/inputs/tools/raw_xsm_rhs" \
  > "$STAGE/statuses/reader_build.log" \
  2> "$STAGE/statuses/reader_build.err"
test ! -s "$STAGE/statuses/reader_build.err"
test -x "$STAGE/inputs/tools/raw_xsm_rhs"
nm "$STAGE/inputs/tools/raw_xsm_rhs" > "$STAGE/statuses/reader_nm.log"
if rg -qi 'spole1|spoleqa|spoleak|spoconv|spoproj|spofsrc|spofchk|spotreffs|spot_leakage|[[:space:]]dragon([[:space:]]|$)' \
  "$STAGE/statuses/reader_nm.log"; then
  echo "Ganlib-only RHS reader contains a forbidden SPOT/Dragon symbol" >&2
  exit 2
fi
if ! rg -qi 'lcmop' "$STAGE/statuses/reader_nm.log"; then
  echo "Ganlib-only RHS reader has no LCMOP symbol" >&2
  exit 2
fi

test -z "$(find "$STAGE/inputs" -type l -print)"
test -z "$(find "$STAGE/inputs" -type f -links +1 -print)"
(
  cd "$STAGE"
  find inputs -type f -exec sha256sum {} \; | sort -k2,2 \
    > input_manifest.sha256
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" -eq \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  sha256sum -c input_manifest.sha256 > statuses/input_manifest_check.log
)
INPUT_MANIFEST_SHA256=$(sha256sum "$STAGE/input_manifest.sha256" | awk '{print $1}')
printf '%s  input_manifest.sha256\n' "$INPUT_MANIFEST_SHA256" \
  > "$STAGE/input_manifest_lock.sha256"
(
  cd "$STAGE"
  sha256sum -c input_manifest_lock.sha256 \
    > statuses/input_manifest_lock_check.log
)

(
  cd "$FROZEN_LEVEL5"
  "$PYTHON_PATH" -B test_raw_xsm_rhs_comparison.py
) > "$STAGE/statuses/comparison_unit_tests.log" 2>&1

{
  echo "MODE=GANLIB_ONLY_READ_ONLY_FROZEN_RHS_COMPARISON"
  echo "DRAGON_INVOCATIONS=0"
  echo "TRANSPORT_SOLVES=0"
  echo "ONLINE_RADIAL_EIGENVALUE_RESOLVES=0"
  echo "X10_EXECUTED=NO"
  echo "EMPIRICAL_PARAMETERS=0"
  echo "RELAXATION_PARAMETERS=0"
  echo "BRANCHES=rank1_a,rank1_b,rank2_a,rank2_b"
  echo "SCIENTIFIC_INPUT_FILES=20 ordinary inode-independent copies"
  echo "ARCHIVED_READER_EXECUTIONS=4"
  echo "PREPUBLICATION_CHECKER_LIVE_READER_EXECUTIONS=4"
  echo "POSTPUBLICATION_CHECKER_LIVE_READER_EXECUTIONS=4"
  echo "TOTAL_READER_PROCESSES_OVER_COMPLETE_RUNNER=12"
  echo "COMPARISON_OUTPUTS=arm_scale.tsv,summary.tsv,plane.tsv,group.tsv,plane_group.tsv"
  echo "EXECUTION_BINDING_SHA256=$EXPECTED_BINDING"
  echo "INPUT_MANIFEST_SHA256=$INPUT_MANIFEST_SHA256"
  echo "INTERPRETATION=frozen five-term algebra and signed matched comparison only"
} > "$STAGE/run_environment.txt"

READER=$(CDPATH= cd -- "$STAGE/inputs/tools" && pwd)/raw_xsm_rhs
for branch in rank1_a rank1_b rank2_a rank2_b
do
  input_dir="$STAGE/inputs/branches/$branch"
  output_dir="$STAGE/results/branches/$branch"
  mkdir "$output_dir"
  output_abs=$(CDPATH= cd -- "$output_dir" && pwd)
  (
    cd "$input_dir"
    "$READER" \
      state7_axial.xsm initial_axial_track.xsm \
      state8_pre_return.xsm state8_axial.xsm state9_pre_return.xsm \
      "$output_abs"
  ) > "$STAGE/statuses/${branch}.reader.log" \
    2> "$STAGE/statuses/${branch}.reader.err"
  test ! -s "$STAGE/statuses/${branch}.reader.err"
  test "$(find "$output_dir" -mindepth 1 -maxdepth 1 -type f | wc -l | tr -d ' ')" -eq 1
  test -z "$(find "$output_dir" -mindepth 1 -maxdepth 1 ! -type f -print)"
  test -s "$output_dir/cells.tsv"
  "$PYTHON_PATH" -B "$FROZEN_LEVEL5/reduce_raw_xsm_rhs.py" \
    "$output_dir/cells.tsv" "$output_dir" \
    > "$STAGE/statuses/${branch}.reducer.log" \
    2> "$STAGE/statuses/${branch}.reducer.err"
  test ! -s "$STAGE/statuses/${branch}.reducer.err"
  test "$(find "$output_dir" -mindepth 1 -maxdepth 1 -type f | wc -l | tr -d ' ')" -eq 4
  for table in cells.tsv plane_group.tsv plane.tsv group.tsv
  do
    test -s "$output_dir/$table"
  done
done

for rank in rank1 rank2
do
  cmp "$STAGE/statuses/${rank}_a.reader.log" \
    "$STAGE/statuses/${rank}_b.reader.log"
  cmp "$STAGE/statuses/${rank}_a.reducer.log" \
    "$STAGE/statuses/${rank}_b.reducer.log"
  for table in cells.tsv plane_group.tsv plane.tsv group.tsv
  do
    cmp "$STAGE/results/branches/${rank}_a/$table" \
      "$STAGE/results/branches/${rank}_b/$table"
  done
done

"$PYTHON_PATH" -B "$FROZEN_LEVEL5/reduce_raw_xsm_rhs_comparison.py" \
  --rank1 "$STAGE/results/branches/rank1_a" \
  --rank2 "$STAGE/results/branches/rank2_a" \
  --rank1-trajectory "$STAGE/inputs/trajectory/rank1_a.tsv" \
  --rank2-trajectory "$STAGE/inputs/trajectory/rank2_a.tsv" \
  --output "$STAGE/results/comparison" \
  > "$STAGE/statuses/comparison_reducer.log" \
  2> "$STAGE/statuses/comparison_reducer.err"
test ! -s "$STAGE/statuses/comparison_reducer.err"
test "$(find "$STAGE/results/comparison" -mindepth 1 -maxdepth 1 -type f | wc -l | tr -d ' ')" -eq 5
test -z "$(find "$STAGE/results/comparison" -mindepth 1 -maxdepth 1 ! -type f -print)"
for table in arm_scale.tsv summary.tsv plane.tsv group.tsv plane_group.tsv
do
  test -s "$STAGE/results/comparison/$table"
done

"$PYTHON_PATH" -B "$FROZEN_LEVEL5/check_raw_xsm_rhs_comparison.py" \
  --source "$FROZEN_LEVEL5/raw_xsm_rhs.f90" \
  --verifier "$STAGE/inputs/tools/raw_xsm_rhs" \
  --single-reducer "$FROZEN_LEVEL5/reduce_raw_xsm_rhs.py" \
  --comparison-reducer "$FROZEN_LEVEL5/reduce_raw_xsm_rhs_comparison.py" \
  --rank1-trajectory "$STAGE/inputs/trajectory/rank1_a.tsv" \
  --rank2-trajectory "$STAGE/inputs/trajectory/rank2_a.tsv" \
  --comparison-dir "$STAGE/results/comparison" \
  --rank1-a "$STAGE/results/branches/rank1_a" \
  --rank1-a-inputs "$STAGE/inputs/branches/rank1_a" \
  --rank1-a-reader-log "$STAGE/statuses/rank1_a.reader.log" \
  --rank1-a-reducer-log "$STAGE/statuses/rank1_a.reducer.log" \
  --rank1-b "$STAGE/results/branches/rank1_b" \
  --rank1-b-inputs "$STAGE/inputs/branches/rank1_b" \
  --rank1-b-reader-log "$STAGE/statuses/rank1_b.reader.log" \
  --rank1-b-reducer-log "$STAGE/statuses/rank1_b.reducer.log" \
  --rank2-a "$STAGE/results/branches/rank2_a" \
  --rank2-a-inputs "$STAGE/inputs/branches/rank2_a" \
  --rank2-a-reader-log "$STAGE/statuses/rank2_a.reader.log" \
  --rank2-a-reducer-log "$STAGE/statuses/rank2_a.reducer.log" \
  --rank2-b "$STAGE/results/branches/rank2_b" \
  --rank2-b-inputs "$STAGE/inputs/branches/rank2_b" \
  --rank2-b-reader-log "$STAGE/statuses/rank2_b.reader.log" \
  --rank2-b-reducer-log "$STAGE/statuses/rank2_b.reducer.log" \
  > "$STAGE/statuses/comparison_check.log" \
  2> "$STAGE/statuses/comparison_check.err"
test ! -s "$STAGE/statuses/comparison_check.err"
test -s "$STAGE/statuses/comparison_check.log"
printf 'SCIENTIFIC-RHS-COMPARISON\tPASS\n' \
  > "$STAGE/statuses/scientific_comparison_status.tsv"

replay_all_parents after "$STAGE/statuses"
check_hash "$COMPARISON_REDUCER" "$COMPARISON_REDUCER_START"
check_hash "$COMPARISON_CHECKER" "$COMPARISON_CHECKER_START"
check_hash "$COMPARISON_TESTS" "$COMPARISON_TESTS_START"
check_hash "$RUNNER" "$RUNNER_START"
check_hash "$RUNNER_LOCK" "$RUNNER_LOCK_START"
test "$(cat "$RUNNER_LOCK")" = \
  "$RUNNER_START  validation/level5/run_self_consistent_rank_rhs.sh"
check_hash "$BINDING" "$EXPECTED_BINDING"
(
  cd "$ROOT"
  sha256sum -c \
    validation/level5/self_consistent_rank_rhs_execution_binding.sha256
) > "$STAGE/statuses/live_execution_binding_post_check.log"
(
  cd "$STAGE"
  sha256sum -c input_manifest_lock.sha256 \
    > statuses/input_manifest_lock_post_check.log
  sha256sum -c input_manifest.sha256 \
    > statuses/input_manifest_post_check.log
  sha256sum -c scientific_import_manifest.sha256 \
    > statuses/scientific_import_manifest_post_check.log
  sha256sum -c scientific_import_manifest_lock.sha256 \
    > statuses/scientific_import_manifest_lock_post_check.log
  find . -type l -print | sort > symlink_manifest.txt
  "$PYTHON_PATH" -B inputs/workspace/validation/check_symlink_manifest.py \
    --internal-only . symlink_manifest.txt > symlink_manifest_check.log
  test ! -s symlink_manifest.txt
  find . -type f -links +1 -print | sort > hardlink_manifest.txt
  test ! -s hardlink_manifest.txt
  printf 'SELF-CONSISTENT RANK RHS HARDLINK AUDIT PASS: 0 hardlinks\n' \
    > hardlink_manifest_check.log
  find . -type f ! -path ./artifact_manifest.sha256 \
    -exec sha256sum {} \; | sort -k2,2 > artifact_manifest.sha256
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq \
    "$(find . -type f ! -path ./artifact_manifest.sha256 | wc -l | tr -d ' ')"
  sha256sum -c artifact_manifest.sha256 >/dev/null
)

test ! -e "$FINAL"
test ! -L "$FINAL"
PUBLISHING=1
mv -n "$CANDIDATE" "$FINAL"
if test -e "$CANDIDATE"; then
  PUBLISHING=0
  echo "refused to replace an existing final publication" >&2
  exit 2
fi
nested_candidate="$FINAL/${CANDIDATE##*/}"
if test -e "$nested_candidate"; then
  mv "$nested_candidate" "$CANDIDATE"
  PUBLISHING=0
  STAGE="$CANDIDATE"
  echo "refused to publish inside an existing final directory" >&2
  exit 2
fi
test -d "$FINAL"
test ! -L "$FINAL"
PUBLISHED=1
PUBLISHING=0
STAGE="$FINAL"

mkdir "$POSTCHECK"
replay_all_parents postpublication "$POSTCHECK"
(
  cd "$FINAL"
  sha256sum -c input_manifest_lock.sha256
  sha256sum -c input_manifest.sha256
  sha256sum -c scientific_import_manifest.sha256
  sha256sum -c scientific_import_manifest_lock.sha256
  sha256sum -c artifact_manifest.sha256
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq \
    "$(find . -type f ! -path ./artifact_manifest.sha256 | wc -l | tr -d ' ')"
  test -z "$(find . -type l -print)"
  test -z "$(find . -type f -links +1 -print)"
) > "$POSTCHECK/manifests.log"
(
  cd "$FINAL/inputs/workspace"
  sha256sum -c \
    validation/level5/self_consistent_rank_rhs_execution_binding.sha256
) > "$POSTCHECK/frozen_execution_binding_check.log"
cmp "$FINAL/statuses/frozen_execution_binding_check.log" \
  "$POSTCHECK/frozen_execution_binding_check.log"
(
  cd "$FINAL/inputs/workspace"
  sha256sum -c validation/level5/run_self_consistent_rank_rhs.sha256
) > "$POSTCHECK/frozen_runner_lock_check.log"
cmp "$FINAL/statuses/frozen_runner_lock_check.log" \
  "$POSTCHECK/frozen_runner_lock_check.log"
(
  cd "$FINAL"
  "$PYTHON_PATH" -B inputs/workspace/validation/check_symlink_manifest.py \
    --internal-only . symlink_manifest.txt
) > "$POSTCHECK/symlink_manifest_check.log"
cmp "$FINAL/symlink_manifest_check.log" \
  "$POSTCHECK/symlink_manifest_check.log"

FINAL_LEVEL5="$FINAL/inputs/workspace/validation/level5"
"$PYTHON_PATH" -B "$FINAL_LEVEL5/reduce_raw_xsm_rhs_comparison.py" \
  --rank1 "$FINAL/results/branches/rank1_a" \
  --rank2 "$FINAL/results/branches/rank2_a" \
  --rank1-trajectory "$FINAL/inputs/trajectory/rank1_a.tsv" \
  --rank2-trajectory "$FINAL/inputs/trajectory/rank2_a.tsv" \
  --output "$POSTCHECK/comparison" \
  > "$POSTCHECK/comparison_reducer.log" \
  2> "$POSTCHECK/comparison_reducer.err"
test ! -s "$POSTCHECK/comparison_reducer.err"
cmp "$FINAL/statuses/comparison_reducer.log" "$POSTCHECK/comparison_reducer.log"
for table in arm_scale.tsv summary.tsv plane.tsv group.tsv plane_group.tsv
do
  cmp "$FINAL/results/comparison/$table" "$POSTCHECK/comparison/$table"
done

"$PYTHON_PATH" -B "$FINAL_LEVEL5/check_raw_xsm_rhs_comparison.py" \
  --source "$FINAL_LEVEL5/raw_xsm_rhs.f90" \
  --verifier "$FINAL/inputs/tools/raw_xsm_rhs" \
  --single-reducer "$FINAL_LEVEL5/reduce_raw_xsm_rhs.py" \
  --comparison-reducer "$FINAL_LEVEL5/reduce_raw_xsm_rhs_comparison.py" \
  --rank1-trajectory "$FINAL/inputs/trajectory/rank1_a.tsv" \
  --rank2-trajectory "$FINAL/inputs/trajectory/rank2_a.tsv" \
  --comparison-dir "$FINAL/results/comparison" \
  --rank1-a "$FINAL/results/branches/rank1_a" \
  --rank1-a-inputs "$FINAL/inputs/branches/rank1_a" \
  --rank1-a-reader-log "$FINAL/statuses/rank1_a.reader.log" \
  --rank1-a-reducer-log "$FINAL/statuses/rank1_a.reducer.log" \
  --rank1-b "$FINAL/results/branches/rank1_b" \
  --rank1-b-inputs "$FINAL/inputs/branches/rank1_b" \
  --rank1-b-reader-log "$FINAL/statuses/rank1_b.reader.log" \
  --rank1-b-reducer-log "$FINAL/statuses/rank1_b.reducer.log" \
  --rank2-a "$FINAL/results/branches/rank2_a" \
  --rank2-a-inputs "$FINAL/inputs/branches/rank2_a" \
  --rank2-a-reader-log "$FINAL/statuses/rank2_a.reader.log" \
  --rank2-a-reducer-log "$FINAL/statuses/rank2_a.reducer.log" \
  --rank2-b "$FINAL/results/branches/rank2_b" \
  --rank2-b-inputs "$FINAL/inputs/branches/rank2_b" \
  --rank2-b-reader-log "$FINAL/statuses/rank2_b.reader.log" \
  --rank2-b-reducer-log "$FINAL/statuses/rank2_b.reducer.log" \
  > "$POSTCHECK/comparison_check.log" \
  2> "$POSTCHECK/comparison_check.err"
test ! -s "$POSTCHECK/comparison_check.err"
cmp "$FINAL/statuses/comparison_check.log" "$POSTCHECK/comparison_check.log"

# Close the postpublication race window only after the final live reader and
# reducer processes have exited.  The second manifest pass must be identical
# to the one taken immediately after publication.
(
  cd "$FINAL"
  sha256sum -c input_manifest_lock.sha256
  sha256sum -c input_manifest.sha256
  sha256sum -c scientific_import_manifest.sha256
  sha256sum -c scientific_import_manifest_lock.sha256
  sha256sum -c artifact_manifest.sha256
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq \
    "$(find . -type f ! -path ./artifact_manifest.sha256 | wc -l | tr -d ' ')"
  test -z "$(find . -type l -print)"
  test -z "$(find . -type f -links +1 -print)"
) > "$POSTCHECK/manifests_after_live.log"
cmp "$POSTCHECK/manifests.log" "$POSTCHECK/manifests_after_live.log"

trap '' HUP INT TERM
rmdir "$LOCK"
trap - EXIT
PUBLISHED=0
PUBLISHING=0
echo "SELF-CONSISTENT RANK RHS AUDIT PUBLISHED: $FINAL"
