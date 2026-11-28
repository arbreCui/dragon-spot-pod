#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
PYTHONHASHSEED=0
OMP_NUM_THREADS=1
OPENBLAS_NUM_THREADS=1
MKL_NUM_THREADS=1
LC_ALL=C
export PYTHONDONTWRITEBYTECODE PYTHONHASHSEED OMP_NUM_THREADS
export OPENBLAS_NUM_THREADS MKL_NUM_THREADS LC_ALL
unset PYTHONOPTIMIZE

OPENMC_PYTHON=${OPENMC_PYTHON:-${CONDA_ROOT}/envs/openmc-dev/bin/python}
FC=${FC:-gfortran}
OPENMC_PYTHON_PATH=$(command -v "$OPENMC_PYTHON")
FC_PATH=$(command -v "$FC")

ARTIFACTS="$ROOT/validation/artifacts"
TRAJECTORY="$ARTIFACTS/level5-self-consistent-rank-trajectory"
LEVEL4="$ARTIFACTS/level4-formal"
GANLIB="$ARTIFACTS/level5-raw-xsm-feedback"
FINAL="$ARTIFACTS/level5-self-consistent-rank-reference"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
STAGE="$ARTIFACTS/.level5-self-consistent-rank-reference-${STAMP}-$$"
CANDIDATE="$STAGE"
LOCK="$ARTIFACTS/.level5-self-consistent-rank-reference.lock"
POSTCHECK="$ARTIFACTS/.level5-self-consistent-rank-reference-postcheck-${STAMP}-$$"

LEVEL5="$ROOT/validation/level5"
SOURCE="$LEVEL5/raw_xsm_rank_reference.f90"
EXTRACTOR="$LEVEL5/extract_openmc_rank_reference.py"
REDUCER="$LEVEL5/reduce_self_consistent_rank_reference.py"
CHECKER="$LEVEL5/check_self_consistent_rank_reference.py"
TESTS="$LEVEL5/test_self_consistent_rank_reference.py"
PROTOCOL="$LEVEL5/self_consistent_rank_reference_protocol.md"
PROTOCOL_LOCK="$LEVEL5/self_consistent_rank_reference_protocol.sha256"
BINDING="$LEVEL5/self_consistent_rank_reference_execution_binding.sha256"
SPORATE_SOURCE="$ROOT/src/SPORATE.f90"
SYMLINK_CHECKER="$ROOT/validation/check_symlink_manifest.py"
RUNNER="$LEVEL5/run_self_consistent_rank_reference.sh"
RUNNER_LOCK="$LEVEL5/run_self_consistent_rank_reference.sha256"
GANLIB_LIBRARY="$GANLIB/inputs/libGanlib.a"
GANLIB_MODULES="$GANLIB/inputs/ganlib_modules"

# The execution-binding value is deliberately filled only after the independent
# tests and checker have completed review.  The formal runner must remain
# fail-closed until that final sealing step and the runner lock both exist.
EXPECTED_BINDING=ae18b8062cfd3dbcbdcc3105f13ea45746c5932e318979bd3678b929039a5340
EXPECTED_PROTOCOL=0a36e140b3f15a6f709761d7af7c8da8264a108b2ccbfcba26ac540d45c0ce3f
EXPECTED_PROTOCOL_LOCK=e6acb89428f3d2182d9607454721633e5924c1a0aa8c4899f4b76a8ef4dac779
EXPECTED_SYMLINK_CHECKER=230c528e6fcac053c0600c0db24bb5ba4857ab6cf0c4d1372d46ab3835f1e9f2
EXPECTED_GANLIB_LIBRARY=18f2eeb58e7d3c483ab513d6283c5b93a57fcc6e9a9505fca0948653ce84fabb
EXPECTED_TRAJECTORY_INPUT=3a1f8881516d35eae9a260cb20b0a36b5a7414f8808804586cb83a3e9064441b
EXPECTED_TRAJECTORY_BRANCH=633d35232472a3adf84962a31cdc476b624476eed50077b85e286bbd8c37ac71
EXPECTED_TRAJECTORY_ARTIFACT=1148883f35cc7ab4a0c6f2310b72e9f43a7c0efd919d6f09b64ffb37fc00a454
EXPECTED_GANLIB_INPUT=cc7f0c1175a35145fd8396060a5ba4a24fdfa3411e341f00325428581e3c1d25
EXPECTED_GANLIB_ARTIFACT=ca10044d3b843a78d93ffc66160be16ab0dd2a2a0961ed960b7b682f719006a5

# The 13-file Level-4 identity is duplicated here intentionally: the protocol
# fixes its scientific meaning and this runner independently gates every byte.
EXPECTED_L4_DRAGON370=d561c4862b112764e6aae841744f07d287dce5683dc428ec2bdef9b3ed73a9af
EXPECTED_L4_EXPORT_ERR=e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
EXPECTED_L4_EXPORT_LOG=45969a0d62cbcccfd8e91fe55824b35ab2fb87997c3cbca9b501552f228969c8
EXPECTED_L4_GEOMETRY=90b9314234159946d197ae25b8a18cbc1a0fe3130169fb4ea22d4526935f0530
EXPECTED_L4_SUMMARY_JSON=2bc03ba7f3a89543eee0dcde6979c9f3a21be50d50c33c144330fc7a84b66e67
EXPECTED_L4_MATERIALS=837829e1d9d4fe19160242fc716cfcbb28614cf844be69dbc4a599e10b1e69d8
EXPECTED_L4_MGXS=39295149dc2f819f1a62d799a6f6d5f7d08fe6abefc42d48908c3fd5227ccc56
EXPECTED_L4_SETTINGS=126d7f8b235e3313cc2b93347f806244e4877015170b82f57b7b61a488c034a8
EXPECTED_L4_STATEPOINT=97517e81043e15e39d15d5e9bdaa44f698a2f4cef2f021948623a2c3105d1b89
EXPECTED_L4_SUMMARY_H5=9482123e065d97f6421daf41015e49725c69ae3e900c0bcc7f40f08a1f00358f
EXPECTED_L4_TALLIES_OUT=68e6e1275ec4cffae125ce6810e50a0ed0ad5c5db20fd5eab42fd7e2955fb680
EXPECTED_L4_TALLIES_XML=f3559beec27f220effa4575562b5bcc6b1fb1622df2f46c716d2db9e01c938af
EXPECTED_L4_TRANSFER_AUDIT=254a85b9bc04e440ed1b8212bbd0c35053545e563ba4404bb279fb0a51d37309

LEVEL4_FILES='dragon370.mgx export.err export.log openmc/geometry.xml openmc/level4_summary.json openmc/materials.xml openmc/mgxs.h5 openmc/settings.xml openmc/statepoint.200.h5 openmc/summary.h5 openmc/tallies.out openmc/tallies.xml openmc/transfer_audit.json'
BRANCH_INPUTS='state9_axial.xsm initial_axial_track.xsm initial_axial_macrolib.xsm'
BRANCHES='rank1_a rank1_b rank2_a rank2_b'
RESULT_FILES='reference_observables.tsv candidate_observables.tsv comparison.tsv fuel_cell_observables.tsv fuel_cell_comparison.tsv classification.tsv'

check_hash() {
  test "$(sha256sum "$1" | awk '{print $1}')" = "$2"
}

for required in \
  "$SOURCE" "$EXTRACTOR" "$REDUCER" "$CHECKER" "$TESTS" \
  "$PROTOCOL" "$PROTOCOL_LOCK" "$BINDING" "$SPORATE_SOURCE" \
  "$SYMLINK_CHECKER" "$RUNNER" "$RUNNER_LOCK" "$GANLIB_LIBRARY" \
  "$TRAJECTORY/input_manifest.sha256" \
  "$TRAJECTORY/input_manifest_lock.sha256" \
  "$TRAJECTORY/branch_replay_manifest.sha256" \
  "$TRAJECTORY/artifact_manifest.sha256" \
  "$GANLIB/input_manifest.sha256" "$GANLIB/artifact_manifest.sha256"
do
  test -f "$required"
  test ! -L "$required"
  test -s "$required"
done
for package in "$TRAJECTORY" "$LEVEL4" "$GANLIB"
do
  test -d "$package"
  test ! -L "$package"
done
test -x "$OPENMC_PYTHON_PATH"
test -x "$FC_PATH"
test -d "$GANLIB_MODULES"
test ! -L "$GANLIB_MODULES"
test -f "$GANLIB_MODULES/ganlib.mod"
test "$(find "$GANLIB_MODULES" -type f -name '*.mod' | wc -l | tr -d ' ')" -eq 8
test -z "$(find "$GANLIB_MODULES" -type l -print)"

PYTHON_REAL=$("$OPENMC_PYTHON_PATH" -B -c \
  'import os,sys; print(os.path.realpath(sys.executable))')
PYTHON_VERSION=$("$OPENMC_PYTHON_PATH" -B -c \
  'import sys; print(".".join(map(str, sys.version_info[:3])))')
"$OPENMC_PYTHON_PATH" -B -c \
  'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) and sys.version_info[:2] == (3, 12) else 2)'
OPENMC_FULL_VERSION=$("$OPENMC_PYTHON_PATH" -B -c \
  'import openmc; print(openmc.__version__)')
OPENMC_VERSION=${OPENMC_FULL_VERSION%%.dev*}
test "$OPENMC_VERSION" = "0.15.4"
OPENMC_MODULE=$("$OPENMC_PYTHON_PATH" -B -c \
  'import openmc,os; print(os.path.realpath(openmc.__file__))')
PYTHON_EXECUTABLE_SHA256=$(sha256sum "$PYTHON_REAL" | awk '{print $1}')
OPENMC_MODULE_SHA256=$(sha256sum "$OPENMC_MODULE" | awk '{print $1}')

check_hash "$PROTOCOL" "$EXPECTED_PROTOCOL"
check_hash "$PROTOCOL_LOCK" "$EXPECTED_PROTOCOL_LOCK"
check_hash "$BINDING" "$EXPECTED_BINDING"
check_hash "$SYMLINK_CHECKER" "$EXPECTED_SYMLINK_CHECKER"
check_hash "$GANLIB_LIBRARY" "$EXPECTED_GANLIB_LIBRARY"
check_hash "$TRAJECTORY/input_manifest.sha256" "$EXPECTED_TRAJECTORY_INPUT"
check_hash "$TRAJECTORY/branch_replay_manifest.sha256" "$EXPECTED_TRAJECTORY_BRANCH"
check_hash "$TRAJECTORY/artifact_manifest.sha256" "$EXPECTED_TRAJECTORY_ARTIFACT"
check_hash "$GANLIB/input_manifest.sha256" "$EXPECTED_GANLIB_INPUT"
check_hash "$GANLIB/artifact_manifest.sha256" "$EXPECTED_GANLIB_ARTIFACT"
test "$(cat "$PROTOCOL_LOCK")" = \
  "$EXPECTED_PROTOCOL  validation/level5/self_consistent_rank_reference_protocol.md"
test "$(cat "$RUNNER_LOCK")" = \
  "$(sha256sum "$RUNNER" | awk '{print $1}')  validation/level5/run_self_consistent_rank_reference.sh"
(
  cd "$ROOT"
  sha256sum -c validation/level5/self_consistent_rank_reference_protocol.sha256
  sha256sum -c validation/level5/self_consistent_rank_reference_execution_binding.sha256
  sha256sum -c validation/level5/run_self_consistent_rank_reference.sha256
) >/dev/null

BINDING_START=$(sha256sum "$BINDING" | awk '{print $1}')
RUNNER_START=$(sha256sum "$RUNNER" | awk '{print $1}')
RUNNER_LOCK_START=$(sha256sum "$RUNNER_LOCK" | awk '{print $1}')

mkdir -p "$ARTIFACTS"
test ! -e "$STAGE"
test ! -L "$STAGE"
test ! -e "$POSTCHECK"
test ! -L "$POSTCHECK"
trap '' HUP INT TERM
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another self-consistent rank reference audit owns $LOCK" >&2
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
      failure_base="${FINAL}.postcheck-failed-${STAMP}-$$"
      failure_path=$failure_base
      failure_index=0
      while test -e "$failure_path"
      do
        failure_index=$((failure_index + 1))
        failure_path="${failure_base}.${failure_index}"
      done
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
    echo "SELF-CONSISTENT RANK REFERENCE AUDIT FAILED; evidence retained at $STAGE" >&2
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

test ! -e "$FINAL"
test ! -L "$FINAL"

mkdir -p \
  "$STAGE/inputs/workspace/validation/level5" \
  "$STAGE/inputs/workspace/validation" \
  "$STAGE/inputs/workspace/src" \
  "$STAGE/inputs/tools/ganlib_modules" \
  "$STAGE/inputs/upstream/trajectory" \
  "$STAGE/inputs/upstream/ganlib" \
  "$STAGE/inputs/reference/level4-formal/openmc" \
  "$STAGE/inputs/branches" \
  "$STAGE/results/raw" \
  "$STAGE/results/reference" \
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
      "$OPENMC_PYTHON_PATH" -B "$SYMLINK_CHECKER" \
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
}

verify_level4() (
  reference=$1
  phase=$2
  output=$3
  {
    test -d "$reference"
    test ! -L "$reference"
    test -d "$reference/openmc"
    test ! -L "$reference/openmc"
    test "$(find "$reference" -type d | wc -l | tr -d ' ')" -eq 2
    test "$(find "$reference" -type f | wc -l | tr -d ' ')" -eq 13
    test -z "$(find "$reference" -mindepth 1 ! -type d ! -type f -print)"
    test -z "$(find "$reference" -type f -links +1 -print)"
    check_hash "$reference/dragon370.mgx" "$EXPECTED_L4_DRAGON370"
    check_hash "$reference/export.err" "$EXPECTED_L4_EXPORT_ERR"
    check_hash "$reference/export.log" "$EXPECTED_L4_EXPORT_LOG"
    check_hash "$reference/openmc/geometry.xml" "$EXPECTED_L4_GEOMETRY"
    check_hash "$reference/openmc/level4_summary.json" "$EXPECTED_L4_SUMMARY_JSON"
    check_hash "$reference/openmc/materials.xml" "$EXPECTED_L4_MATERIALS"
    check_hash "$reference/openmc/mgxs.h5" "$EXPECTED_L4_MGXS"
    check_hash "$reference/openmc/settings.xml" "$EXPECTED_L4_SETTINGS"
    check_hash "$reference/openmc/statepoint.200.h5" "$EXPECTED_L4_STATEPOINT"
    check_hash "$reference/openmc/summary.h5" "$EXPECTED_L4_SUMMARY_H5"
    check_hash "$reference/openmc/tallies.out" "$EXPECTED_L4_TALLIES_OUT"
    check_hash "$reference/openmc/tallies.xml" "$EXPECTED_L4_TALLIES_XML"
    check_hash "$reference/openmc/transfer_audit.json" "$EXPECTED_L4_TRANSFER_AUDIT"
    printf 'LEVEL4-FORMAL-REFERENCE\t%s\tPASS\t13\n' "$phase"
  } > "$output/${phase}_level4_reference.log"
)

replay_parents() {
  phase=$1
  output=$2
  check_hash "$SYMLINK_CHECKER" "$EXPECTED_SYMLINK_CHECKER"
  replay_trajectory "$phase" "$output"
  replay_package ganlib "$GANLIB" "$phase" "$output" \
    "$EXPECTED_GANLIB_INPUT" "$EXPECTED_GANLIB_ARTIFACT"
  verify_level4 "$LEVEL4" "$phase" "$output"
}

replay_parents before "$STAGE/statuses"

FROZEN_LEVEL5="$STAGE/inputs/workspace/validation/level5"
FROZEN_SYMLINK_CHECKER="$STAGE/inputs/workspace/validation/check_symlink_manifest.py"
FROZEN_SPORATE="$STAGE/inputs/workspace/src/SPORATE.f90"
for item in \
  "$SOURCE" "$EXTRACTOR" "$REDUCER" "$CHECKER" "$TESTS" \
  "$PROTOCOL" "$PROTOCOL_LOCK" "$BINDING" "$RUNNER" "$RUNNER_LOCK"
do
  cp -p "$item" "$FROZEN_LEVEL5/${item##*/}"
done
cp -p "$SYMLINK_CHECKER" "$FROZEN_SYMLINK_CHECKER"
cp -p "$SPORATE_SOURCE" "$FROZEN_SPORATE"
cp -p "$GANLIB_LIBRARY" "$STAGE/inputs/tools/libGanlib.a"
cp -p "$GANLIB_MODULES"/*.mod "$STAGE/inputs/tools/ganlib_modules/"
cmp "$GANLIB_LIBRARY" "$STAGE/inputs/tools/libGanlib.a"
check_hash "$STAGE/inputs/tools/libGanlib.a" "$EXPECTED_GANLIB_LIBRARY"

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
  if test -f "$GANLIB/$manifest"; then
    cp -p "$GANLIB/$manifest" "$STAGE/inputs/upstream/ganlib/$manifest"
  fi
done

for branch in $BRANCHES
do
  mkdir "$STAGE/inputs/branches/$branch"
  for name in $BRANCH_INPUTS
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

for relative in $LEVEL4_FILES
do
  source="$LEVEL4/$relative"
  destination="$STAGE/inputs/reference/level4-formal/$relative"
  test -f "$source"
  test ! -L "$source"
  test "$(stat -f '%l' "$source")" -eq 1
  cp -p "$source" "$destination"
  test -f "$destination"
  test ! -L "$destination"
  test "$(stat -f '%l' "$destination")" -eq 1
  cmp "$source" "$destination"
done
verify_level4 "$STAGE/inputs/reference/level4-formal" frozen "$STAGE/statuses"

test "$(find "$STAGE/inputs/branches" -type f | wc -l | tr -d ' ')" -eq 12
test "$(find "$STAGE/inputs/reference/level4-formal" -type f | wc -l | tr -d ' ')" -eq 13
test -z "$(find "$STAGE/inputs/branches" "$STAGE/inputs/reference" -type l -print)"
test -z "$(find "$STAGE/inputs/branches" "$STAGE/inputs/reference" -type f -links +1 -print)"
find "$STAGE/inputs/branches" "$STAGE/inputs/reference/level4-formal" \
  -type f -exec stat -f '%d %i %N' {} \; | sort \
  > "$STAGE/statuses/scientific_input_inodes.tsv"
test "$(wc -l < "$STAGE/statuses/scientific_input_inodes.tsv" | tr -d ' ')" -eq 25
awk '{ key=$1 SUBSEP $2; count[key]++ } \
  END { for (key in count) if (count[key] != 1) exit 1 }' \
  "$STAGE/statuses/scientific_input_inodes.tsv"

for rank in rank1 rank2
do
  for name in $BRANCH_INPUTS
  do
    cmp "$STAGE/inputs/branches/${rank}_a/$name" \
      "$STAGE/inputs/branches/${rank}_b/$name"
  done
done
for branch in rank1_b rank2_a rank2_b
do
  cmp "$STAGE/inputs/branches/rank1_a/initial_axial_track.xsm" \
    "$STAGE/inputs/branches/$branch/initial_axial_track.xsm"
  cmp "$STAGE/inputs/branches/rank1_a/initial_axial_macrolib.xsm" \
    "$STAGE/inputs/branches/$branch/initial_axial_macrolib.xsm"
done

(
  cd "$STAGE"
  find inputs/branches inputs/reference/level4-formal -type f \
    -exec sha256sum {} \; | sort -k2,2 > scientific_import_manifest.sha256
  test "$(wc -l < scientific_import_manifest.sha256 | tr -d ' ')" -eq 25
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

check_hash "$FROZEN_LEVEL5/self_consistent_rank_reference_protocol.md" \
  "$EXPECTED_PROTOCOL"
check_hash "$FROZEN_LEVEL5/self_consistent_rank_reference_protocol.sha256" \
  "$EXPECTED_PROTOCOL_LOCK"
check_hash "$FROZEN_LEVEL5/self_consistent_rank_reference_execution_binding.sha256" \
  "$EXPECTED_BINDING"
check_hash "$FROZEN_SYMLINK_CHECKER" "$EXPECTED_SYMLINK_CHECKER"
test "$(sha256sum "$FROZEN_LEVEL5/run_self_consistent_rank_reference.sh" | awk '{print $1}')" = \
  "$RUNNER_START"
check_hash "$FROZEN_LEVEL5/run_self_consistent_rank_reference.sha256" \
  "$RUNNER_LOCK_START"
test "$(cat "$FROZEN_LEVEL5/run_self_consistent_rank_reference.sha256")" = \
  "$RUNNER_START  validation/level5/run_self_consistent_rank_reference.sh"
for module in "$GANLIB_MODULES"/*.mod
do
  cmp "$module" "$STAGE/inputs/tools/ganlib_modules/${module##*/}"
done
(
  cd "$STAGE/inputs/workspace"
  sha256sum -c \
    validation/level5/self_consistent_rank_reference_execution_binding.sha256
) > "$STAGE/statuses/frozen_execution_binding_check.log"
(
  cd "$STAGE/inputs/workspace"
  sha256sum -c validation/level5/run_self_consistent_rank_reference.sha256
) > "$STAGE/statuses/frozen_runner_lock_check.log"

BUILD_FLAGS='-std=f2008 -O0 -ffp-contract=off -fno-fast-math'
{
  echo "FC=$FC_PATH"
  "$FC_PATH" --version | head -1
  echo "OPENMC_PYTHON=$PYTHON_REAL"
  echo "PYTHON_VERSION=$PYTHON_VERSION"
  echo "PYTHON_EXECUTABLE_SHA256=$PYTHON_EXECUTABLE_SHA256"
  echo "OPENMC_VERSION=$OPENMC_VERSION"
  echo "OPENMC_FULL_VERSION=$OPENMC_FULL_VERSION"
  echo "OPENMC_MODULE=$OPENMC_MODULE"
  echo "OPENMC_MODULE_SHA256=$OPENMC_MODULE_SHA256"
  echo "FLAGS=$BUILD_FLAGS"
  echo "LINK_LIBRARY=inputs/tools/libGanlib.a"
  echo "LINK_EXTRA=-lstdc++"
  echo "DRAGON_LINKED=NO"
  uname -a
} > "$STAGE/statuses/build_environment.txt"
"$OPENMC_PYTHON_PATH" -B -c '
from importlib.metadata import distributions
items = sorted(
    (dist.metadata.get("Name", "UNKNOWN"), dist.version)
    for dist in distributions()
)
for name, version in items:
    print(f"{name}=={version}")
' > "$STAGE/statuses/python_distributions.txt"
test -s "$STAGE/statuses/python_distributions.txt"

if rg -qi '\b(LCMPUT|LCMPDL|LCMPPD|LCMPPL|LCMPTC|LCMPLC|LCMEQU|LCMDEL|LCMEXP|REDPUT)[[:space:]]*\(' \
  "$FROZEN_LEVEL5/raw_xsm_rank_reference.f90"; then
  echo "rank reference reader contains a forbidden mutation" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(call[[:space:]]+)?(SPO[A-Z0-9_]*|SPOT[A-Z0-9_]*|ASM|FLU|DRAGON)[[:space:]]*[:(]' \
  "$FROZEN_LEVEL5/raw_xsm_rank_reference.f90"; then
  echo "rank reference reader contains a forbidden solver call" >&2
  exit 2
fi
test "$(rg -ic '\bcall[[:space:]]+LCMOP\b' \
  "$FROZEN_LEVEL5/raw_xsm_rank_reference.f90")" -eq 3
test "$(rg -ic 'call[[:space:]]+LCMOP\([^\n]*,2,2,0\)' \
  "$FROZEN_LEVEL5/raw_xsm_rank_reference.f90")" -eq 3
test "$(rg -ic '\bcall[[:space:]]+LCMCL\b' \
  "$FROZEN_LEVEL5/raw_xsm_rank_reference.f90")" -eq 3
test "$(rg -ic 'call[[:space:]]+LCMCL\([^\n]*,1\)' \
  "$FROZEN_LEVEL5/raw_xsm_rank_reference.f90")" -eq 3

"$FC_PATH" -std=f2008 -O0 -ffp-contract=off -fno-fast-math \
  -I "$STAGE/inputs/tools/ganlib_modules" \
  "$FROZEN_LEVEL5/raw_xsm_rank_reference.f90" \
  "$STAGE/inputs/tools/libGanlib.a" -lstdc++ \
  -o "$STAGE/inputs/tools/raw_xsm_rank_reference" \
  > "$STAGE/statuses/reader_build.log" \
  2> "$STAGE/statuses/reader_build.err"
test ! -s "$STAGE/statuses/reader_build.err"
test -x "$STAGE/inputs/tools/raw_xsm_rank_reference"
nm "$STAGE/inputs/tools/raw_xsm_rank_reference" > "$STAGE/statuses/reader_nm.log"
if rg -qi 'spole1|spoleqa|spoleak|spoconv|spoproj|spofsrc|spofchk|spotreffs|spot_leakage|[[:space:]]dragon([[:space:]]|$)' \
  "$STAGE/statuses/reader_nm.log"; then
  echo "Ganlib-only rank reference reader contains a forbidden SPOT/Dragon symbol" >&2
  exit 2
fi
if ! rg -qi 'lcmop' "$STAGE/statuses/reader_nm.log"; then
  echo "Ganlib-only rank reference reader has no LCMOP symbol" >&2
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
  "$OPENMC_PYTHON_PATH" -B test_self_consistent_rank_reference.py
) > "$STAGE/statuses/reference_unit_tests.log" 2>&1
test -s "$STAGE/statuses/reference_unit_tests.log"

{
  echo "MODE=GANLIB_ONLY_AND_OPENMC_STATEPOINT_READ_ONLY_REFERENCE"
  echo "DRAGON_INVOCATIONS=0"
  echo "OPENMC_EXECUTABLE_INVOCATIONS=0"
  echo "TRANSPORT_SOLVES=0"
  echo "ONLINE_RADIAL_EIGENVALUE_RESOLVES=0"
  echo "X10_EXECUTED=NO"
  echo "ACCURACY_PASS_THRESHOLD=NONE"
  echo "ERROR_WEIGHTS=NONE"
  echo "FITTED_PARAMETERS=NONE"
  echo "SCIENTIFIC_INPUT_FILES=25 ordinary inode-independent copies"
  echo "LEVEL4_REFERENCE_FILES=13"
  echo "ARCHIVED_GANLIB_READER_EXECUTIONS=4"
  echo "PREPUBLICATION_CHECKER_LIVE_GANLIB_READER_EXECUTIONS=4"
  echo "POSTPUBLICATION_CHECKER_LIVE_GANLIB_READER_EXECUTIONS=4"
  echo "TOTAL_GANLIB_READER_PROCESSES=12"
  echo "OPENMC_STATEPOINT_READS=5"
  echo "COMPARISON_REDUCER_EXECUTIONS=3"
  echo "CLASSIFICATION_ONLY=YES"
  echo "EVIDENCE_INTEGRITY_GATE=YES"
  echo "EXECUTION_BINDING_SHA256=$EXPECTED_BINDING"
  echo "INPUT_MANIFEST_SHA256=$INPUT_MANIFEST_SHA256"
} > "$STAGE/run_environment.txt"

READER=$(CDPATH= cd -- "$STAGE/inputs/tools" && pwd)/raw_xsm_rank_reference
for branch in $BRANCHES
do
  input_dir="$STAGE/inputs/branches/$branch"
  output="$STAGE/results/raw/$branch.tsv"
  output_dir=$(CDPATH= cd -- "$STAGE/results/raw" && pwd)
  (
    cd "$input_dir"
    "$READER" state9_axial.xsm initial_axial_track.xsm \
      initial_axial_macrolib.xsm "$output_dir/$branch.tsv"
  ) > "$STAGE/statuses/${branch}.reader.log" \
    2> "$STAGE/statuses/${branch}.reader.err"
  test ! -s "$STAGE/statuses/${branch}.reader.err"
  test -s "$output"
  test "$(cat "$STAGE/statuses/${branch}.reader.log")" = \
    "RAWRANKREF COMPLETE 370 480 177600"
done
test "$(find "$STAGE/results/raw" -mindepth 1 -maxdepth 1 -type f | wc -l | tr -d ' ')" -eq 4
test -z "$(find "$STAGE/results/raw" -mindepth 1 -maxdepth 1 ! -type f -print)"

cmp "$STAGE/statuses/rank1_a.reader.log" "$STAGE/statuses/rank1_b.reader.log"
cmp "$STAGE/statuses/rank2_a.reader.log" "$STAGE/statuses/rank2_b.reader.log"
cmp "$STAGE/results/raw/rank1_a.tsv" "$STAGE/results/raw/rank1_b.tsv"
cmp "$STAGE/results/raw/rank2_a.tsv" "$STAGE/results/raw/rank2_b.tsv"

"$OPENMC_PYTHON_PATH" -B "$FROZEN_LEVEL5/extract_openmc_rank_reference.py" \
  "$STAGE/inputs/reference/level4-formal/openmc" \
  "$STAGE/results/reference/openmc.tsv" \
  > "$STAGE/statuses/openmc_reference.reader.log" \
  2> "$STAGE/statuses/openmc_reference.reader.err"
test ! -s "$STAGE/statuses/openmc_reference.reader.err"
test -s "$STAGE/results/reference/openmc.tsv"
test "$(cat "$STAGE/statuses/openmc_reference.reader.log")" = \
  "RAWOPENMCREF COMPLETE 370 24 3"
test "$(find "$STAGE/results/reference" -mindepth 1 -maxdepth 1 -type f | wc -l | tr -d ' ')" -eq 1
test -z "$(find "$STAGE/results/reference" -mindepth 1 -maxdepth 1 ! -type f -print)"

"$OPENMC_PYTHON_PATH" -B "$FROZEN_LEVEL5/reduce_self_consistent_rank_reference.py" \
  --reference "$STAGE/results/reference/openmc.tsv" \
  --rank1-a "$STAGE/results/raw/rank1_a.tsv" \
  --rank1-b "$STAGE/results/raw/rank1_b.tsv" \
  --rank2-a "$STAGE/results/raw/rank2_a.tsv" \
  --rank2-b "$STAGE/results/raw/rank2_b.tsv" \
  --output "$STAGE/results/comparison" \
  > "$STAGE/statuses/comparison_reducer.log" \
  2> "$STAGE/statuses/comparison_reducer.err"
test ! -s "$STAGE/statuses/comparison_reducer.err"
test "$(cat "$STAGE/statuses/comparison_reducer.log")" = \
  "RANK-REFERENCE REDUCTION COMPLETE"
test "$(find "$STAGE/results/comparison" -mindepth 1 -maxdepth 1 -type f | wc -l | tr -d ' ')" -eq 6
test -z "$(find "$STAGE/results/comparison" -mindepth 1 -maxdepth 1 ! -type f -print)"
for table in $RESULT_FILES
do
  test -s "$STAGE/results/comparison/$table"
done
awk -F '\t' '
  NR == 1 {
    if ($0 != "classification\taccuracy_gate\tweights\tfitted_parameters") exit 1
  }
  NR == 2 {
    if ($1 != "RANK2-CENTRAL-PARETO-IMPROVES" &&
        $1 != "RANK2-CENTRAL-PARETO-WORSE" &&
        $1 != "RANK2-CENTRAL-EQUAL" &&
        $1 != "RANK2-CENTRAL-TRADEOFF") exit 1
    if ($2 != "NONE" || $3 != "NONE" || $4 != "NONE") exit 1
  }
  END { if (NR != 2) exit 1 }
' "$STAGE/results/comparison/classification.tsv"

"$OPENMC_PYTHON_PATH" -B "$FROZEN_LEVEL5/check_self_consistent_rank_reference.py" \
  --source "$FROZEN_LEVEL5/raw_xsm_rank_reference.f90" \
  --sporate-source "$FROZEN_SPORATE" \
  --extractor "$FROZEN_LEVEL5/extract_openmc_rank_reference.py" \
  --reducer "$FROZEN_LEVEL5/reduce_self_consistent_rank_reference.py" \
  --protocol "$FROZEN_LEVEL5/self_consistent_rank_reference_protocol.md" \
  --protocol-lock "$FROZEN_LEVEL5/self_consistent_rank_reference_protocol.sha256" \
  --verifier "$STAGE/inputs/tools/raw_xsm_rank_reference" \
  --reference-dir "$STAGE/inputs/reference/level4-formal/openmc" \
  --reference-raw "$STAGE/results/reference/openmc.tsv" \
  --rank1-a-dir "$STAGE/inputs/branches/rank1_a" \
  --rank1-a-raw "$STAGE/results/raw/rank1_a.tsv" \
  --rank1-b-dir "$STAGE/inputs/branches/rank1_b" \
  --rank1-b-raw "$STAGE/results/raw/rank1_b.tsv" \
  --rank2-a-dir "$STAGE/inputs/branches/rank2_a" \
  --rank2-a-raw "$STAGE/results/raw/rank2_a.tsv" \
  --rank2-b-dir "$STAGE/inputs/branches/rank2_b" \
  --rank2-b-raw "$STAGE/results/raw/rank2_b.tsv" \
  --results "$STAGE/results/comparison" \
  > "$STAGE/statuses/reference_check.log" \
  2> "$STAGE/statuses/reference_check.err"
test ! -s "$STAGE/statuses/reference_check.err"
test "$(cat "$STAGE/statuses/reference_check.log")" = \
  "SELF-CONSISTENT RANK REFERENCE CHECK PASS"

replay_parents after "$STAGE/statuses"
check_hash "$BINDING" "$BINDING_START"
check_hash "$BINDING" "$EXPECTED_BINDING"
check_hash "$RUNNER" "$RUNNER_START"
check_hash "$RUNNER_LOCK" "$RUNNER_LOCK_START"
test "$(cat "$RUNNER_LOCK")" = \
  "$RUNNER_START  validation/level5/run_self_consistent_rank_reference.sh"
(
  cd "$ROOT"
  sha256sum -c validation/level5/self_consistent_rank_reference_execution_binding.sha256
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
  printf 'EVIDENCE-INTEGRITY\tPASS\n' \
    > statuses/evidence_integrity_status.tsv
  find . -type l -print | sort > symlink_manifest.txt
  "$OPENMC_PYTHON_PATH" -B inputs/workspace/validation/check_symlink_manifest.py \
    --internal-only . symlink_manifest.txt > symlink_manifest_check.log
  test ! -s symlink_manifest.txt
  find . -type f -links +1 -print | sort > hardlink_manifest.txt
  test ! -s hardlink_manifest.txt
  printf 'SELF-CONSISTENT RANK REFERENCE HARDLINK AUDIT PASS: 0 hardlinks\n' \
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
replay_parents postpublication "$POSTCHECK"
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
    validation/level5/self_consistent_rank_reference_execution_binding.sha256
) > "$POSTCHECK/frozen_execution_binding_check.log"
cmp "$FINAL/statuses/frozen_execution_binding_check.log" \
  "$POSTCHECK/frozen_execution_binding_check.log"
(
  cd "$FINAL/inputs/workspace"
  sha256sum -c validation/level5/run_self_consistent_rank_reference.sha256
) > "$POSTCHECK/frozen_runner_lock_check.log"
cmp "$FINAL/statuses/frozen_runner_lock_check.log" \
  "$POSTCHECK/frozen_runner_lock_check.log"
(
  cd "$FINAL"
  "$OPENMC_PYTHON_PATH" -B inputs/workspace/validation/check_symlink_manifest.py \
    --internal-only . symlink_manifest.txt
) > "$POSTCHECK/symlink_manifest_check.log"
cmp "$FINAL/symlink_manifest_check.log" \
  "$POSTCHECK/symlink_manifest_check.log"

FINAL_LEVEL5="$FINAL/inputs/workspace/validation/level5"
FINAL_SPORATE="$FINAL/inputs/workspace/src/SPORATE.f90"
"$OPENMC_PYTHON_PATH" -B "$FINAL_LEVEL5/check_self_consistent_rank_reference.py" \
  --source "$FINAL_LEVEL5/raw_xsm_rank_reference.f90" \
  --sporate-source "$FINAL_SPORATE" \
  --extractor "$FINAL_LEVEL5/extract_openmc_rank_reference.py" \
  --reducer "$FINAL_LEVEL5/reduce_self_consistent_rank_reference.py" \
  --protocol "$FINAL_LEVEL5/self_consistent_rank_reference_protocol.md" \
  --protocol-lock "$FINAL_LEVEL5/self_consistent_rank_reference_protocol.sha256" \
  --verifier "$FINAL/inputs/tools/raw_xsm_rank_reference" \
  --reference-dir "$FINAL/inputs/reference/level4-formal/openmc" \
  --reference-raw "$FINAL/results/reference/openmc.tsv" \
  --rank1-a-dir "$FINAL/inputs/branches/rank1_a" \
  --rank1-a-raw "$FINAL/results/raw/rank1_a.tsv" \
  --rank1-b-dir "$FINAL/inputs/branches/rank1_b" \
  --rank1-b-raw "$FINAL/results/raw/rank1_b.tsv" \
  --rank2-a-dir "$FINAL/inputs/branches/rank2_a" \
  --rank2-a-raw "$FINAL/results/raw/rank2_a.tsv" \
  --rank2-b-dir "$FINAL/inputs/branches/rank2_b" \
  --rank2-b-raw "$FINAL/results/raw/rank2_b.tsv" \
  --results "$FINAL/results/comparison" \
  > "$POSTCHECK/reference_check.log" \
  2> "$POSTCHECK/reference_check.err"
test ! -s "$POSTCHECK/reference_check.err"
cmp "$FINAL/statuses/reference_check.log" "$POSTCHECK/reference_check.log"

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
echo "SELF-CONSISTENT RANK REFERENCE AUDIT PUBLISHED: $FINAL"
