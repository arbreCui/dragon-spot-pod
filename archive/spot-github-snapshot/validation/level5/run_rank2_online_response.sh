#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
OMP_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE OMP_NUM_THREADS

ARTIFACTS="$ROOT/validation/artifacts"
STATE8_PARENT="$ARTIFACTS/level5-checkpoint-state8"
CHECKPOINT_PARENT="$ARTIFACTS/level5-checkpoint-state9"
SCALAR_PARENT="$ARTIFACTS/level5-frozen-scalar-residual"
NESTED_PARENT="$ARTIFACTS/level5-frozen-nested-space"
FINAL="$ARTIFACTS/level5-rank2-online-response"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-rank2-online-response-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-rank2-online-response.lock"
PREVIOUS="$ARTIFACTS/.level5-rank2-online-response.previous-$$"
PUBLISH_STARTED=0
PUBLISH_VERIFIED=0

PROTOCOL="$ROOT/validation/level5/rank2_online_response_protocol.md"
SOURCE_DECK="$ROOT/validation/level5/rank2_online_response.x2m"
CHECKER="$ROOT/validation/level5/check_rank2_online_response.py"
TESTER="$ROOT/validation/level5/test_rank2_online_response.py"
RUNNER="$ROOT/validation/level5/run_rank2_online_response.sh"
SYMLINK_CHECKER="$ROOT/validation/check_symlink_manifest.py"
DIRECT_CHECKER="$ROOT/validation/level5/check_checkpoint_direct_map.py"
RADIAL_CHECKER="$ROOT/validation/level5/check_checkpoint_radial_solver.py"
SOLVER_CHECKER="$ROOT/validation/level5/check_checkpoint_solver.py"
STATE8_CHECKER="$ROOT/validation/level5/check_checkpoint_state8.py"
STATE9_CHECKER="$ROOT/validation/level5/check_checkpoint_state9.py"

DRAGON_SOURCE="$CHECKPOINT_PARENT/inputs/Dragon"
PRE9_SOURCE="$CHECKPOINT_PARENT/state9_pre_return.xsm"
STATE8_SOURCE="$CHECKPOINT_PARENT/inputs/upstream/state8_complete.xsm"
AX8_SOURCE="$CHECKPOINT_PARENT/inputs/upstream/state8_axial.xsm"
TRACK_SOURCE="$CHECKPOINT_PARENT/inputs/upstream/solver_track.xsm"
MAC9_SOURCE="$SCALAR_PARENT/run_a/basis9_macrolib.xsm"
CANONICAL_SYSTEM_SOURCE="$SCALAR_PARENT/run_a/basis9_system.xsm"
CANONICAL_AXIAL_SOURCE="$CHECKPOINT_PARENT/state9_axial.xsm"
CANONICAL_STATE_SOURCE="$CHECKPOINT_PARENT/compare_a/state9_complete.xsm"
PREVIOUS_COMPARE_A_SOURCE="$STATE8_PARENT/compare_a.log"
PREVIOUS_COMPARE_B_SOURCE="$STATE8_PARENT/compare_b.log"
PREVIOUS_CHECK_SOURCE="$STATE8_PARENT/check.log"

EXPECTED_STATE8_INPUT_MANIFEST_SHA256=d04e3232053f2b40a2132f989192b3efcbe14f9f2f8f387672ed2e738bb33863
EXPECTED_STATE8_ARTIFACT_MANIFEST_SHA256=7fabcf6cfffdb293aaa83f8f323e02fbac44a17f14c60c43bd9e5535931f4f6a
EXPECTED_CHECKPOINT_INPUT_MANIFEST_SHA256=d72f81b9da49435ba5baa006ff62af3c4d026db449e319742a38bc44714ce0be
EXPECTED_CHECKPOINT_ARTIFACT_MANIFEST_SHA256=d7f259341e545ae35986a2f50f2009a6bbef65493a5e0336747c2a5fccdb64cf
EXPECTED_SCALAR_INPUT_MANIFEST_SHA256=387e5d58f0776be2a513b6a97e14740c8faf6848d818aff207cd34fa51453a82
EXPECTED_SCALAR_ARTIFACT_MANIFEST_SHA256=8984fbd196670b20ebb49c4516bff4ed6103cf9eb5b84772e611b020ef445aaa
EXPECTED_NESTED_INPUT_MANIFEST_SHA256=5b066bfab513f8f4e5c7f19c6f6de8adcd1311c8a0081e9622cc486fb925d362
EXPECTED_NESTED_ARTIFACT_MANIFEST_SHA256=7e9dc126b86dde05e9f6fd10b3aa7ed3a14779ab87dfad590eb252f2b2cf83c0

EXPECTED_DRAGON_SHA256=b383bac0fd95e240258b0d9ea633bdd7e8cc2358e716e45aa358539a616465e3
EXPECTED_PRE9_SHA256=653798ef24dc226819d795d66bdb112ec3726b37512b85f1c3f1e1da0121d7e9
EXPECTED_STATE8_SHA256=269723248e7d87f4134341b499064d5634b86259b0b1d34f60e1d3bda319d14c
EXPECTED_AX8_SHA256=bc6d0536ba9847b0ebc034df79b6bc9b403d451e573fe28e17d5f155a39e55c4
EXPECTED_TRACK_SHA256=101ba0ad64c91723fdeb002e62c6226347fcfaeff188e125d699d70e113febc7
EXPECTED_MAC9_SHA256=97a3923efefd8621cebd23b6f887d797228daa6335d52179b8533f8fa7bd4b24
EXPECTED_CANONICAL_SYSTEM_SHA256=0dbbc3462f4c0a865f428bf7d0ccfe66cec6b0c6b4d2da9b6088ccc4650995ca
EXPECTED_CANONICAL_AXIAL_SHA256=0819ebacd58358ec3d5cac0724757c683f2fe1cfcd863a2a8d44f2bb0532752f
EXPECTED_CANONICAL_STATE_SHA256=e0445048375a1474d541718589cdff2aca743c86334698ab8ebead86cb4fdd12

PYTHON=${PYTHON:-python3}
PYTHON_PATH=$(command -v "$PYTHON")

require_sha256() {
  test "$(sha256sum "$1" | awk '{print $1}')" = "$2"
}

for input in \
  "$PROTOCOL" "$SOURCE_DECK" "$CHECKER" "$TESTER" "$RUNNER" \
  "$SYMLINK_CHECKER" "$DIRECT_CHECKER" "$SOLVER_CHECKER" \
  "$RADIAL_CHECKER" \
  "$STATE8_CHECKER" "$STATE9_CHECKER" "$DRAGON_SOURCE" \
  "$PRE9_SOURCE" "$STATE8_SOURCE" "$AX8_SOURCE" "$TRACK_SOURCE" \
  "$MAC9_SOURCE" "$CANONICAL_SYSTEM_SOURCE" \
  "$CANONICAL_AXIAL_SOURCE" "$CANONICAL_STATE_SOURCE" \
  "$PREVIOUS_COMPARE_A_SOURCE" "$PREVIOUS_COMPARE_B_SOURCE" \
  "$PREVIOUS_CHECK_SOURCE"
do
  test -f "$input"
  test ! -L "$input"
done
test -x "$PYTHON_PATH"
test -x "$DRAGON_SOURCE"

require_sha256 "$DRAGON_SOURCE" "$EXPECTED_DRAGON_SHA256"
require_sha256 "$PRE9_SOURCE" "$EXPECTED_PRE9_SHA256"
require_sha256 "$STATE8_SOURCE" "$EXPECTED_STATE8_SHA256"
require_sha256 "$AX8_SOURCE" "$EXPECTED_AX8_SHA256"
require_sha256 "$TRACK_SOURCE" "$EXPECTED_TRACK_SHA256"
require_sha256 "$MAC9_SOURCE" "$EXPECTED_MAC9_SHA256"
require_sha256 "$CANONICAL_SYSTEM_SOURCE" \
  "$EXPECTED_CANONICAL_SYSTEM_SHA256"
require_sha256 "$CANONICAL_AXIAL_SOURCE" \
  "$EXPECTED_CANONICAL_AXIAL_SHA256"
require_sha256 "$CANONICAL_STATE_SOURCE" \
  "$EXPECTED_CANONICAL_STATE_SHA256"
cmp "$SCALAR_PARENT/run_a/basis9_macrolib.xsm" \
  "$SCALAR_PARENT/run_b/basis9_macrolib.xsm"
cmp "$SCALAR_PARENT/run_a/basis9_system.xsm" \
  "$SCALAR_PARENT/run_b/basis9_system.xsm"
cmp "$CHECKPOINT_PARENT/compare_a/state9_complete.xsm" \
  "$CHECKPOINT_PARENT/compare_b/state9_complete.xsm"

mkdir -p "$ARTIFACTS"
test ! -e "$RUN"
test ! -L "$RUN"
test ! -e "$PREVIOUS"
test ! -L "$PREVIOUS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another rank-2 online-response run owns $LOCK" >&2
  exit 2
fi

remove_runtime_links() (
  for branch in rank1_a rank1_b rank2_a rank2_b
  do
    for name in \
      state8_complete.xsm state8_axial.xsm solver_track.xsm \
      state9_pre_return.xsm basis9_macrolib.xsm
    do
      path="$RUN/$branch/$name"
      if test -L "$path"; then
        rm "$path"
      fi
    done
  done
)

cleanup() {
  status=$?
  remove_runtime_links 2>/dev/null || true
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0 \
    && test "$PUBLISH_STARTED" -eq 1 \
    && test "$PUBLISH_VERIFIED" -ne 1 \
    && test -e "$FINAL"
  then
    interrupted="$ARTIFACTS/.level5-rank2-online-response-interrupted-${STAMP}-$$"
    if mv "$FINAL" "$interrupted" 2>/dev/null; then
      RUN="$interrupted"
    fi
  fi
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if test "$status" -ne 0; then
    echo "RANK2 ONLINE-RESPONSE RUN FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p \
  "$RUN/inputs/decks" "$RUN/inputs/xsm" "$RUN/inputs/canonical" \
  "$RUN/inputs/upstream" \
  "$RUN/rank1_a" "$RUN/rank1_b" "$RUN/rank2_a" "$RUN/rank2_b"

verify_parent() (
  package=$1
  expected_input_hash=$2
  expected_artifact_hash=$3
  expected_input_count=$4
  expected_artifact_count=$5
  expected_symlink_count=$6
  pass_pattern=$7
  label=$8

  require_sha256 "$package/input_manifest.sha256" "$expected_input_hash"
  require_sha256 "$package/artifact_manifest.sha256" "$expected_artifact_hash"
  test ! -L "$package/input_manifest.sha256"
  test ! -L "$package/artifact_manifest.sha256"
  (
    cd "$package"
    sha256sum -c input_manifest.sha256 > "$RUN/${label}_input_check.log"
    sha256sum -c artifact_manifest.sha256 > "$RUN/${label}_artifact_check.log"
    test "$(wc -l < input_manifest.sha256 | tr -d ' ')" -eq \
      "$expected_input_count"
    test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq \
      "$expected_artifact_count"
    test "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')" \
      -eq "$expected_artifact_count"
    test "$(find . -type l | wc -l | tr -d ' ')" -eq \
      "$expected_symlink_count"
    "$PYTHON_PATH" "$SYMLINK_CHECKER" --internal-only \
      "$package" "$package/symlink_manifest.txt" \
      > "$RUN/${label}_symlink_check.log"
    rg -q "$pass_pattern" check.log
  )
)

verify_all_parents() (
  suffix=$1
  verify_parent "$STATE8_PARENT" \
    "$EXPECTED_STATE8_INPUT_MANIFEST_SHA256" \
    "$EXPECTED_STATE8_ARTIFACT_MANIFEST_SHA256" \
    74 101 22 '^LEVEL5 STATE8 PASS' "state8_${suffix}"
  verify_parent "$CHECKPOINT_PARENT" \
    "$EXPECTED_CHECKPOINT_INPUT_MANIFEST_SHA256" \
    "$EXPECTED_CHECKPOINT_ARTIFACT_MANIFEST_SHA256" \
    76 103 22 '^LEVEL5 STATE9 PASS' "checkpoint_${suffix}"
  verify_parent "$SCALAR_PARENT" \
    "$EXPECTED_SCALAR_INPUT_MANIFEST_SHA256" \
    "$EXPECTED_SCALAR_ARTIFACT_MANIFEST_SHA256" \
    37 115 0 '^FROZEN SCALAR CHECK PASS:' "scalar_${suffix}"
  verify_parent "$NESTED_PARENT" \
    "$EXPECTED_NESTED_INPUT_MANIFEST_SHA256" \
    "$EXPECTED_NESTED_ARTIFACT_MANIFEST_SHA256" \
    33 92 0 '^FROZEN NESTED SPACE CHECK PASS:' "nested_${suffix}"
)

verify_parent_read_only() (
  package=$1
  pass_pattern=$2
  cd "$package"
  sha256sum -c input_manifest.sha256 > /dev/null
  sha256sum -c artifact_manifest.sha256 > /dev/null
  "$PYTHON_PATH" "$SYMLINK_CHECKER" --internal-only \
    "$package" "$package/symlink_manifest.txt" > /dev/null
  rg -q "$pass_pattern" check.log
)

verify_all_parents initial

# Pin every live program, selected scientific input, canonical output, and
# complete parent seal around the experiment.  The copied artifact is then
# self-contained; no branch writes through an external link.
(
  sha256sum \
    "$PROTOCOL" "$SOURCE_DECK" "$CHECKER" "$TESTER" "$RUNNER" \
    "$SYMLINK_CHECKER" "$DIRECT_CHECKER" "$SOLVER_CHECKER" \
    "$RADIAL_CHECKER" \
    "$STATE8_CHECKER" "$STATE9_CHECKER" "$DRAGON_SOURCE" \
    "$PRE9_SOURCE" "$STATE8_SOURCE" "$AX8_SOURCE" "$TRACK_SOURCE" \
    "$MAC9_SOURCE" "$CANONICAL_SYSTEM_SOURCE" \
    "$CANONICAL_AXIAL_SOURCE" "$CANONICAL_STATE_SOURCE" \
    "$PREVIOUS_COMPARE_A_SOURCE" "$PREVIOUS_COMPARE_B_SOURCE" \
    "$PREVIOUS_CHECK_SOURCE" \
    "$STATE8_PARENT/input_manifest.sha256" \
    "$STATE8_PARENT/artifact_manifest.sha256" \
    "$STATE8_PARENT/symlink_manifest.txt" "$STATE8_PARENT/check.log" \
    "$CHECKPOINT_PARENT/input_manifest.sha256" \
    "$CHECKPOINT_PARENT/artifact_manifest.sha256" \
    "$CHECKPOINT_PARENT/symlink_manifest.txt" \
    "$CHECKPOINT_PARENT/check.log" \
    "$SCALAR_PARENT/input_manifest.sha256" \
    "$SCALAR_PARENT/artifact_manifest.sha256" \
    "$SCALAR_PARENT/symlink_manifest.txt" "$SCALAR_PARENT/check.log" \
    "$NESTED_PARENT/input_manifest.sha256" \
    "$NESTED_PARENT/artifact_manifest.sha256" \
    "$NESTED_PARENT/symlink_manifest.txt" "$NESTED_PARENT/check.log"
) > "$RUN/upstream_sources.sha256"
sha256sum -c "$RUN/upstream_sources.sha256" \
  > "$RUN/upstream_sources_initial_check.log"

cp "$PROTOCOL" "$RUN/inputs/rank2_online_response_protocol.md"
cp "$SOURCE_DECK" "$RUN/inputs/rank2_online_response.x2m"
cp "$CHECKER" "$RUN/inputs/check_rank2_online_response.py"
cp "$TESTER" "$RUN/inputs/test_rank2_online_response.py"
cp "$RUNNER" "$RUN/inputs/run_rank2_online_response.sh"
cp "$SYMLINK_CHECKER" "$RUN/inputs/check_symlink_manifest.py"
cp "$DIRECT_CHECKER" "$RUN/inputs/check_checkpoint_direct_map.py"
cp "$RADIAL_CHECKER" "$RUN/inputs/check_checkpoint_radial_solver.py"
cp "$SOLVER_CHECKER" "$RUN/inputs/check_checkpoint_solver.py"
cp "$STATE8_CHECKER" "$RUN/inputs/check_checkpoint_state8.py"
cp "$STATE9_CHECKER" "$RUN/inputs/check_checkpoint_state9.py"
cp "$DRAGON_SOURCE" "$RUN/inputs/Dragon"
cp "$PRE9_SOURCE" "$RUN/inputs/xsm/state9_pre_return.xsm"
cp "$STATE8_SOURCE" "$RUN/inputs/xsm/state8_complete.xsm"
cp "$AX8_SOURCE" "$RUN/inputs/xsm/state8_axial.xsm"
cp "$TRACK_SOURCE" "$RUN/inputs/xsm/solver_track.xsm"
cp "$MAC9_SOURCE" "$RUN/inputs/xsm/basis9_macrolib.xsm"
cp "$CANONICAL_SYSTEM_SOURCE" \
  "$RUN/inputs/canonical/rank1_state9_system.xsm"
cp "$CANONICAL_AXIAL_SOURCE" \
  "$RUN/inputs/canonical/rank1_state9_axial.xsm"
cp "$CANONICAL_STATE_SOURCE" \
  "$RUN/inputs/canonical/rank1_state9_complete.xsm"
cp "$PREVIOUS_COMPARE_A_SOURCE" \
  "$RUN/inputs/upstream/state8_compare_a.log"
cp "$PREVIOUS_COMPARE_B_SOURCE" \
  "$RUN/inputs/upstream/state8_compare_b.log"
cp "$PREVIOUS_CHECK_SOURCE" "$RUN/inputs/upstream/state8_check.log"

for parent in state8 checkpoint scalar nested
do
  case "$parent" in
    state8) package=$STATE8_PARENT ;;
    checkpoint) package=$CHECKPOINT_PARENT ;;
    scalar) package=$SCALAR_PARENT ;;
    nested) package=$NESTED_PARENT ;;
  esac
  cp "$package/input_manifest.sha256" \
    "$RUN/inputs/upstream/${parent}_input_manifest.sha256"
  cp "$package/artifact_manifest.sha256" \
    "$RUN/inputs/upstream/${parent}_artifact_manifest.sha256"
  cp "$package/symlink_manifest.txt" \
    "$RUN/inputs/upstream/${parent}_symlink_manifest.txt"
  cp "$package/check.log" "$RUN/inputs/upstream/${parent}_check.log"
done

# The source file is rank-1/probe.  These exact substitutions are the only
# derivation operations used to form the four executable decks.
cp "$RUN/inputs/rank2_online_response.x2m" \
  "$RUN/inputs/decks/rank1_probe.x2m"
sed 's/^INTEGER compare_mode := 0 ;$/INTEGER compare_mode := 1 ;/' \
  "$RUN/inputs/rank2_online_response.x2m" \
  > "$RUN/inputs/decks/rank1_return.x2m"
sed 's/^INTEGER selected_rnk := 1 ;$/INTEGER selected_rnk := 2 ;/' \
  "$RUN/inputs/rank2_online_response.x2m" \
  > "$RUN/inputs/decks/rank2_probe.x2m"
sed \
  -e 's/^INTEGER selected_rnk := 1 ;$/INTEGER selected_rnk := 2 ;/' \
  -e 's/^INTEGER compare_mode := 0 ;$/INTEGER compare_mode := 1 ;/' \
  "$RUN/inputs/rank2_online_response.x2m" \
  > "$RUN/inputs/decks/rank2_return.x2m"

test "$(rg -c '^INTEGER selected_rnk := 1 ;$' \
  "$RUN/inputs/rank2_online_response.x2m")" -eq 1
test "$(rg -c '^INTEGER compare_mode := 0 ;$' \
  "$RUN/inputs/rank2_online_response.x2m")" -eq 1
cmp "$RUN/inputs/rank2_online_response.x2m" \
  "$RUN/inputs/decks/rank1_probe.x2m"

for copied in "$RUN/inputs" "$RUN/inputs/decks" "$RUN/inputs/xsm" \
  "$RUN/inputs/canonical" "$RUN/inputs/upstream"
do
  test -z "$(find "$copied" -type l -print)"
done
test -x "$RUN/inputs/Dragon"
require_sha256 "$RUN/inputs/Dragon" "$EXPECTED_DRAGON_SHA256"
require_sha256 "$RUN/inputs/xsm/state9_pre_return.xsm" "$EXPECTED_PRE9_SHA256"
require_sha256 "$RUN/inputs/xsm/state8_complete.xsm" "$EXPECTED_STATE8_SHA256"
require_sha256 "$RUN/inputs/xsm/state8_axial.xsm" "$EXPECTED_AX8_SHA256"
require_sha256 "$RUN/inputs/xsm/solver_track.xsm" "$EXPECTED_TRACK_SHA256"
require_sha256 "$RUN/inputs/xsm/basis9_macrolib.xsm" "$EXPECTED_MAC9_SHA256"
require_sha256 "$RUN/inputs/canonical/rank1_state9_system.xsm" \
  "$EXPECTED_CANONICAL_SYSTEM_SHA256"
require_sha256 "$RUN/inputs/canonical/rank1_state9_axial.xsm" \
  "$EXPECTED_CANONICAL_AXIAL_SHA256"
require_sha256 "$RUN/inputs/canonical/rank1_state9_complete.xsm" \
  "$EXPECTED_CANONICAL_STATE_SHA256"

(
  cd "$RUN"
  find inputs -type f -exec sha256sum {} \; | sort > input_manifest.sha256
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" -eq \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  test -z "$(find inputs -type l -print)"
  sha256sum -c input_manifest.sha256 > input_manifest_check.log
)

{
  echo "MODE=frozen x9 local online response; rank-1 control versus rank-2 treatment"
  echo "OMP_NUM_THREADS=$OMP_NUM_THREADS"
  echo "DRAGON_EXECUTED=inputs/Dragon"
  echo "DRAGON_SHA256=$EXPECTED_DRAGON_SHA256"
  echo "PRE9_SHA256=$EXPECTED_PRE9_SHA256"
  echo "STATE8_SHA256=$EXPECTED_STATE8_SHA256"
  echo "AX8_SHA256=$EXPECTED_AX8_SHA256"
  echo "TRACK_SHA256=$EXPECTED_TRACK_SHA256"
  echo "MAC9_SHA256=$EXPECTED_MAC9_SHA256"
  echo "CONTROL_RANK=1"
  echo "TREATMENT_RANK=2"
  echo "REPLICATES_PER_RANK=2"
  echo "RADIAL_SOLVES=0"
  echo "AXIAL_SOLVES_PER_REPLICATE=1"
  echo "DIRECT_RETURNS_PER_REPLICATE_IF_ADMISSIBLE=1"
  echo "RELAXATION_COEFFICIENTS=0"
  echo "EMPIRICAL_COEFFICIENTS=0"
  echo "X10_EXECUTED=NO"
  echo "INTERPRETATION=local frozen-state response only"
} > "$RUN/run_environment.txt"

(
  cd "$RUN/inputs"
  "$PYTHON_PATH" test_rank2_online_response.py
) > "$RUN/test.log" 2>&1
rg -q '^Ran [0-9][0-9]* tests in ' "$RUN/test.log"
rg -q '^OK$' "$RUN/test.log"

# The independent checker freezes the protocol, exact four-deck family,
# selected input hashes, canonical controls, and all three direct parent
# seals before any Dragon process is permitted to start.
"$PYTHON_PATH" "$RUN/inputs/check_rank2_online_response.py" \
  --protocol "$RUN/inputs/rank2_online_response_protocol.md" \
  --source-deck "$RUN/inputs/rank2_online_response.x2m" \
  --rank1-probe-deck "$RUN/inputs/decks/rank1_probe.x2m" \
  --rank1-return-deck "$RUN/inputs/decks/rank1_return.x2m" \
  --rank2-probe-deck "$RUN/inputs/decks/rank2_probe.x2m" \
  --rank2-return-deck "$RUN/inputs/decks/rank2_return.x2m" \
  --dragon "$RUN/inputs/Dragon" \
  --pre-return "$RUN/inputs/xsm/state9_pre_return.xsm" \
  --axial8 "$RUN/inputs/xsm/state8_axial.xsm" \
  --track "$RUN/inputs/xsm/solver_track.xsm" \
  --macrolib "$RUN/inputs/xsm/basis9_macrolib.xsm" \
  --checkpoint-input-manifest \
    "$RUN/inputs/upstream/checkpoint_input_manifest.sha256" \
  --checkpoint-artifact-manifest \
    "$RUN/inputs/upstream/checkpoint_artifact_manifest.sha256" \
  --scalar-input-manifest \
    "$RUN/inputs/upstream/scalar_input_manifest.sha256" \
  --scalar-artifact-manifest \
    "$RUN/inputs/upstream/scalar_artifact_manifest.sha256" \
  --nested-input-manifest \
    "$RUN/inputs/upstream/nested_input_manifest.sha256" \
  --nested-artifact-manifest \
    "$RUN/inputs/upstream/nested_artifact_manifest.sha256" \
  --previous-compare-a "$RUN/inputs/upstream/state8_compare_a.log" \
  --previous-compare-b "$RUN/inputs/upstream/state8_compare_b.log" \
  --previous-state "$RUN/inputs/xsm/state8_complete.xsm" \
  --previous-check "$RUN/inputs/upstream/state8_check.log" \
  --canonical-system "$RUN/inputs/canonical/rank1_state9_system.xsm" \
  --canonical-axial "$RUN/inputs/canonical/rank1_state9_axial.xsm" \
  --canonical-state "$RUN/inputs/canonical/rank1_state9_complete.xsm" \
  --stage preflight \
  > "$RUN/preflight_check.log" 2> "$RUN/preflight_check.err"
test ! -s "$RUN/preflight_check.err"
test -s "$RUN/preflight_check.log"
cat "$RUN/preflight_check.log"

for branch in rank1_a rank1_b rank2_a rank2_b
do
  ln -s ../inputs/xsm/state8_complete.xsm \
    "$RUN/$branch/state8_complete.xsm"
  ln -s ../inputs/xsm/state8_axial.xsm \
    "$RUN/$branch/state8_axial.xsm"
  ln -s ../inputs/xsm/solver_track.xsm \
    "$RUN/$branch/solver_track.xsm"
  ln -s ../inputs/xsm/state9_pre_return.xsm \
    "$RUN/$branch/state9_pre_return.xsm"
  ln -s ../inputs/xsm/basis9_macrolib.xsm \
    "$RUN/$branch/basis9_macrolib.xsm"
done

assert_no_transients() (
  transient_dir=$1
  test -z "$(find "$transient_dir" -mindepth 1 -maxdepth 1 \
    \( -name '_DUMMY*' -o -name '_main001*' \) -print)"
)

run_probe() (
  branch_name=$1
  expected_rank=$2
  deck_name=$3
  policy=$4
  branch="$RUN/$branch_name"

  assert_no_transients "$branch"
  test ! -e "$branch/probe.log"
  test ! -e "$branch/probe.err"
  for output in state9_system.xsm state9_axial.xsm state9_complete.xsm
  do
    test ! -e "$branch/$output"
    test ! -L "$branch/$output"
  done
  probe_status=0
  (
    cd "$branch"
    ../inputs/Dragon < "../inputs/decks/$deck_name" \
      > probe.log 2> probe.err
  ) || probe_status=$?
  printf '%s\n' "$probe_status" > "$branch/probe.status"
  test -f "$branch/probe.log"
  test ! -L "$branch/probe.log"
  test -f "$branch/probe.err"
  test ! -L "$branch/probe.err"
  for output in state9_system.xsm state9_axial.xsm
  do
    if test -e "$branch/$output" || test -L "$branch/$output"; then
      test -f "$branch/$output"
      test ! -L "$branch/$output"
    fi
  done
  if test -e "$branch/state9_complete.xsm" \
    || test -L "$branch/state9_complete.xsm"; then
    test -f "$branch/state9_complete.xsm"
    test ! -L "$branch/state9_complete.xsm"
  fi
  if test "$policy" = strict; then
    test "$probe_status" -eq 0
    test ! -s "$branch/probe.err"
    test -s "$branch/state9_system.xsm"
    test -s "$branch/state9_axial.xsm"
    test ! -e "$branch/state9_complete.xsm"
    test "$(rg -c '^>\|LEVEL5-RANK-RESPONSE-PROBE-COMPLETE' \
      "$branch/probe.log")" -eq 1
    test "$(rg -c 'SPOASM: modal ranks across[[:space:]]+370 groups: min=[[:space:]]*'"$expected_rank"', max=[[:space:]]*'"$expected_rank"' \(snapshot count=[[:space:]]*3\)' \
      "$branch/probe.log")" -eq 1
    if rg -qi 'kernel error|XABORT|CONVERGENCE NOT REACHED|FLU2DR-DIAG' \
      "$branch/probe.log"; then
      echo "$branch_name probe failed a hard solver gate" >&2
      exit 2
    fi
    assert_no_transients "$branch"
  fi
  if test -s "$branch/state9_system.xsm" \
    && test -s "$branch/state9_axial.xsm"; then
    (
      cd "$branch"
      sha256sum state9_system.xsm state9_axial.xsm
    ) > "$RUN/${branch_name}_probe_outputs.sha256"
  fi
)

run_return() (
  branch_name=$1
  deck_name=$2
  policy=$3
  branch="$RUN/$branch_name"

  assert_no_transients "$branch"
  test -s "$branch/state9_system.xsm"
  test -s "$branch/state9_axial.xsm"
  test ! -e "$branch/state9_complete.xsm"
  test ! -e "$branch/return.log"
  test ! -e "$branch/return.err"
  test -f "$RUN/${branch_name}_probe_outputs.sha256"
  (
    cd "$branch"
    sha256sum -c "../${branch_name}_probe_outputs.sha256" > /dev/null
  )
  return_status=0
  (
    cd "$branch"
    ../inputs/Dragon < "../inputs/decks/$deck_name" \
      > return.log 2> return.err
  ) || return_status=$?
  printf '%s\n' "$return_status" > "$branch/return.status"
  test -f "$branch/return.log"
  test ! -L "$branch/return.log"
  test -f "$branch/return.err"
  test ! -L "$branch/return.err"
  if test -e "$branch/state9_complete.xsm" \
    || test -L "$branch/state9_complete.xsm"; then
    test -f "$branch/state9_complete.xsm"
    test ! -L "$branch/state9_complete.xsm"
  fi
  if test "$policy" = strict; then
    test "$return_status" -eq 0
    test ! -s "$branch/return.err"
    test -s "$branch/state9_complete.xsm"
    test "$(rg -c '^>\|LEVEL5-RANK-RESPONSE-RETURN-COMPLETE' \
      "$branch/return.log")" -eq 1
    if rg -qi 'kernel error|XABORT|CONVERGENCE NOT REACHED|FLU2DR-DIAG' \
      "$branch/return.log"; then
      echo "$branch_name return failed a hard execution gate" >&2
      exit 2
    fi
    (
      cd "$branch"
      sha256sum -c "../${branch_name}_probe_outputs.sha256" > /dev/null
    )
    assert_no_transients "$branch"
  fi
)

# Control probes must pass independently and reproduce before any direct
# return is allowed.  No treatment process is started in this phase.
run_probe rank1_a 1 rank1_probe.x2m strict
run_probe rank1_b 1 rank1_probe.x2m strict
cmp "$RUN/rank1_a/state9_system.xsm" "$RUN/rank1_b/state9_system.xsm"
cmp "$RUN/rank1_a/state9_axial.xsm" "$RUN/rank1_b/state9_axial.xsm"

"$PYTHON_PATH" "$RUN/inputs/check_rank2_online_response.py" \
  --protocol "$RUN/inputs/rank2_online_response_protocol.md" \
  --source-deck "$RUN/inputs/rank2_online_response.x2m" \
  --rank1-probe-deck "$RUN/inputs/decks/rank1_probe.x2m" \
  --rank1-return-deck "$RUN/inputs/decks/rank1_return.x2m" \
  --rank2-probe-deck "$RUN/inputs/decks/rank2_probe.x2m" \
  --rank2-return-deck "$RUN/inputs/decks/rank2_return.x2m" \
  --dragon "$RUN/inputs/Dragon" \
  --pre-return "$RUN/inputs/xsm/state9_pre_return.xsm" \
  --axial8 "$RUN/inputs/xsm/state8_axial.xsm" \
  --track "$RUN/inputs/xsm/solver_track.xsm" \
  --macrolib "$RUN/inputs/xsm/basis9_macrolib.xsm" \
  --checkpoint-input-manifest \
    "$RUN/inputs/upstream/checkpoint_input_manifest.sha256" \
  --checkpoint-artifact-manifest \
    "$RUN/inputs/upstream/checkpoint_artifact_manifest.sha256" \
  --scalar-input-manifest \
    "$RUN/inputs/upstream/scalar_input_manifest.sha256" \
  --scalar-artifact-manifest \
    "$RUN/inputs/upstream/scalar_artifact_manifest.sha256" \
  --nested-input-manifest \
    "$RUN/inputs/upstream/nested_input_manifest.sha256" \
  --nested-artifact-manifest \
    "$RUN/inputs/upstream/nested_artifact_manifest.sha256" \
  --previous-compare-a "$RUN/inputs/upstream/state8_compare_a.log" \
  --previous-compare-b "$RUN/inputs/upstream/state8_compare_b.log" \
  --previous-state "$RUN/inputs/xsm/state8_complete.xsm" \
  --previous-check "$RUN/inputs/upstream/state8_check.log" \
  --canonical-system "$RUN/inputs/canonical/rank1_state9_system.xsm" \
  --canonical-axial "$RUN/inputs/canonical/rank1_state9_axial.xsm" \
  --canonical-state "$RUN/inputs/canonical/rank1_state9_complete.xsm" \
  --rank1-a "$RUN/rank1_a" --rank1-b "$RUN/rank1_b" \
  --stage rank1-probe \
  > "$RUN/rank1_probe_check.log" 2> "$RUN/rank1_probe_check.err"
test ! -s "$RUN/rank1_probe_check.err"
test -s "$RUN/rank1_probe_check.log"
cat "$RUN/rank1_probe_check.log"

run_return rank1_a rank1_return.x2m strict
run_return rank1_b rank1_return.x2m strict
cmp "$RUN/rank1_a/state9_complete.xsm" \
  "$RUN/rank1_b/state9_complete.xsm"

"$PYTHON_PATH" "$RUN/inputs/check_rank2_online_response.py" \
  --protocol "$RUN/inputs/rank2_online_response_protocol.md" \
  --source-deck "$RUN/inputs/rank2_online_response.x2m" \
  --rank1-probe-deck "$RUN/inputs/decks/rank1_probe.x2m" \
  --rank1-return-deck "$RUN/inputs/decks/rank1_return.x2m" \
  --rank2-probe-deck "$RUN/inputs/decks/rank2_probe.x2m" \
  --rank2-return-deck "$RUN/inputs/decks/rank2_return.x2m" \
  --dragon "$RUN/inputs/Dragon" \
  --pre-return "$RUN/inputs/xsm/state9_pre_return.xsm" \
  --axial8 "$RUN/inputs/xsm/state8_axial.xsm" \
  --track "$RUN/inputs/xsm/solver_track.xsm" \
  --macrolib "$RUN/inputs/xsm/basis9_macrolib.xsm" \
  --checkpoint-input-manifest \
    "$RUN/inputs/upstream/checkpoint_input_manifest.sha256" \
  --checkpoint-artifact-manifest \
    "$RUN/inputs/upstream/checkpoint_artifact_manifest.sha256" \
  --scalar-input-manifest \
    "$RUN/inputs/upstream/scalar_input_manifest.sha256" \
  --scalar-artifact-manifest \
    "$RUN/inputs/upstream/scalar_artifact_manifest.sha256" \
  --nested-input-manifest \
    "$RUN/inputs/upstream/nested_input_manifest.sha256" \
  --nested-artifact-manifest \
    "$RUN/inputs/upstream/nested_artifact_manifest.sha256" \
  --previous-compare-a "$RUN/inputs/upstream/state8_compare_a.log" \
  --previous-compare-b "$RUN/inputs/upstream/state8_compare_b.log" \
  --previous-state "$RUN/inputs/xsm/state8_complete.xsm" \
  --previous-check "$RUN/inputs/upstream/state8_check.log" \
  --canonical-system "$RUN/inputs/canonical/rank1_state9_system.xsm" \
  --canonical-axial "$RUN/inputs/canonical/rank1_state9_axial.xsm" \
  --canonical-state "$RUN/inputs/canonical/rank1_state9_complete.xsm" \
  --rank1-a "$RUN/rank1_a" --rank1-b "$RUN/rank1_b" \
  --stage rank1-final \
  > "$RUN/rank1_final_check.log" 2> "$RUN/rank1_final_check.err"
test ! -s "$RUN/rank1_final_check.err"
test -s "$RUN/rank1_final_check.log"
cat "$RUN/rank1_final_check.log"
cmp "$RUN/rank1_a/state9_axial.xsm" \
  "$RUN/inputs/canonical/rank1_state9_axial.xsm"
cmp "$RUN/rank1_a/state9_complete.xsm" \
  "$RUN/inputs/canonical/rank1_state9_complete.xsm"

# Re-establish immutability after the complete control gate.  Rank 2 is not
# executed unless both staged independent control audits returned success.
(
  cd "$RUN"
  sha256sum -c input_manifest.sha256 > rank1_input_manifest_check.log
)
sha256sum -c "$RUN/upstream_sources.sha256" \
  > "$RUN/rank1_upstream_sources_check.log"

run_probe rank2_a 2 rank2_probe.x2m treatment
run_probe rank2_b 2 rank2_probe.x2m treatment

test ! -e "$RUN/results"
rank2_probe_status=0
"$PYTHON_PATH" "$RUN/inputs/check_rank2_online_response.py" \
  --protocol "$RUN/inputs/rank2_online_response_protocol.md" \
  --source-deck "$RUN/inputs/rank2_online_response.x2m" \
  --rank1-probe-deck "$RUN/inputs/decks/rank1_probe.x2m" \
  --rank1-return-deck "$RUN/inputs/decks/rank1_return.x2m" \
  --rank2-probe-deck "$RUN/inputs/decks/rank2_probe.x2m" \
  --rank2-return-deck "$RUN/inputs/decks/rank2_return.x2m" \
  --dragon "$RUN/inputs/Dragon" \
  --pre-return "$RUN/inputs/xsm/state9_pre_return.xsm" \
  --axial8 "$RUN/inputs/xsm/state8_axial.xsm" \
  --track "$RUN/inputs/xsm/solver_track.xsm" \
  --macrolib "$RUN/inputs/xsm/basis9_macrolib.xsm" \
  --checkpoint-input-manifest \
    "$RUN/inputs/upstream/checkpoint_input_manifest.sha256" \
  --checkpoint-artifact-manifest \
    "$RUN/inputs/upstream/checkpoint_artifact_manifest.sha256" \
  --scalar-input-manifest \
    "$RUN/inputs/upstream/scalar_input_manifest.sha256" \
  --scalar-artifact-manifest \
    "$RUN/inputs/upstream/scalar_artifact_manifest.sha256" \
  --nested-input-manifest \
    "$RUN/inputs/upstream/nested_input_manifest.sha256" \
  --nested-artifact-manifest \
    "$RUN/inputs/upstream/nested_artifact_manifest.sha256" \
  --previous-compare-a "$RUN/inputs/upstream/state8_compare_a.log" \
  --previous-compare-b "$RUN/inputs/upstream/state8_compare_b.log" \
  --previous-state "$RUN/inputs/xsm/state8_complete.xsm" \
  --previous-check "$RUN/inputs/upstream/state8_check.log" \
  --canonical-system "$RUN/inputs/canonical/rank1_state9_system.xsm" \
  --canonical-axial "$RUN/inputs/canonical/rank1_state9_axial.xsm" \
  --canonical-state "$RUN/inputs/canonical/rank1_state9_complete.xsm" \
  --rank2-a "$RUN/rank2_a" --rank2-b "$RUN/rank2_b" \
  --output "$RUN/results" --stage rank2-probe \
  > "$RUN/rank2_probe_check.log" 2> "$RUN/rank2_probe_check.err" \
  || rank2_probe_status=$?

case "$rank2_probe_status" in
  0)
    RANK2_ADMISSIBLE=1
    test ! -s "$RUN/rank2_probe_check.err"
    test ! -e "$RUN/results"
    ;;
  3)
    RANK2_ADMISSIBLE=0
    test -d "$RUN/results"
    test ! -L "$RUN/results"
    test -f "$RUN/results/classification.txt"
    test ! -L "$RUN/results/classification.txt"
    test "$(cat "$RUN/results/classification.txt")" = \
      'RANK2-NONADMISSIBLE'
    test "$(wc -l < "$RUN/results/classification.txt" | tr -d ' ')" -eq 1
    test -s "$RUN/results/failure.txt"
    test -f "$RUN/results/failure.txt"
    test ! -L "$RUN/results/failure.txt"
    test "$(find "$RUN/results" -mindepth 1 -maxdepth 1 -type f \
      | wc -l | tr -d ' ')" -eq 2
    test -z "$(find "$RUN/results" -mindepth 1 -maxdepth 1 ! -type f -print)"
    ;;
  *)
    cat "$RUN/rank2_probe_check.log" || true
    cat "$RUN/rank2_probe_check.err" >&2 || true
    echo "rank-2 probe checker failed with status $rank2_probe_status" >&2
    exit 2
    ;;
esac
test -s "$RUN/rank2_probe_check.log"
cat "$RUN/rank2_probe_check.log"

RANK2_RETURNS_EXECUTED=0
rank2_final_status=not-run
if test "$RANK2_ADMISSIBLE" -eq 1; then
  for branch in rank2_a rank2_b
  do
    test "$(cat "$RUN/$branch/probe.status")" -eq 0
    test ! -s "$RUN/$branch/probe.err"
    test -s "$RUN/$branch/state9_system.xsm"
    test -s "$RUN/$branch/state9_axial.xsm"
    test ! -e "$RUN/$branch/state9_complete.xsm"
    test -f "$RUN/${branch}_probe_outputs.sha256"
    assert_no_transients "$RUN/$branch"
  done
  cmp "$RUN/rank2_a/state9_system.xsm" "$RUN/rank2_b/state9_system.xsm"
  cmp "$RUN/rank2_a/state9_axial.xsm" "$RUN/rank2_b/state9_axial.xsm"

  run_return rank2_a rank2_return.x2m treatment
  run_return rank2_b rank2_return.x2m treatment
  RANK2_RETURNS_EXECUTED=1
  rank2_final_status=0

  # Return admissibility is also decided by the independent checker.  The
  # treatment runner preserves nonzero Dragon exits, stderr, missing states,
  # and A/B differences for the rank2-final staged decision.
  "$PYTHON_PATH" "$RUN/inputs/check_rank2_online_response.py" \
    --protocol "$RUN/inputs/rank2_online_response_protocol.md" \
    --source-deck "$RUN/inputs/rank2_online_response.x2m" \
    --rank1-probe-deck "$RUN/inputs/decks/rank1_probe.x2m" \
    --rank1-return-deck "$RUN/inputs/decks/rank1_return.x2m" \
    --rank2-probe-deck "$RUN/inputs/decks/rank2_probe.x2m" \
    --rank2-return-deck "$RUN/inputs/decks/rank2_return.x2m" \
    --dragon "$RUN/inputs/Dragon" \
    --pre-return "$RUN/inputs/xsm/state9_pre_return.xsm" \
    --axial8 "$RUN/inputs/xsm/state8_axial.xsm" \
    --track "$RUN/inputs/xsm/solver_track.xsm" \
    --macrolib "$RUN/inputs/xsm/basis9_macrolib.xsm" \
    --checkpoint-input-manifest \
      "$RUN/inputs/upstream/checkpoint_input_manifest.sha256" \
    --checkpoint-artifact-manifest \
      "$RUN/inputs/upstream/checkpoint_artifact_manifest.sha256" \
    --scalar-input-manifest \
      "$RUN/inputs/upstream/scalar_input_manifest.sha256" \
    --scalar-artifact-manifest \
      "$RUN/inputs/upstream/scalar_artifact_manifest.sha256" \
    --nested-input-manifest \
      "$RUN/inputs/upstream/nested_input_manifest.sha256" \
    --nested-artifact-manifest \
      "$RUN/inputs/upstream/nested_artifact_manifest.sha256" \
    --previous-compare-a "$RUN/inputs/upstream/state8_compare_a.log" \
    --previous-compare-b "$RUN/inputs/upstream/state8_compare_b.log" \
    --previous-state "$RUN/inputs/xsm/state8_complete.xsm" \
    --previous-check "$RUN/inputs/upstream/state8_check.log" \
    --canonical-system "$RUN/inputs/canonical/rank1_state9_system.xsm" \
    --canonical-axial "$RUN/inputs/canonical/rank1_state9_axial.xsm" \
    --canonical-state "$RUN/inputs/canonical/rank1_state9_complete.xsm" \
    --rank2-a "$RUN/rank2_a" --rank2-b "$RUN/rank2_b" \
    --output "$RUN/results" --stage rank2-final \
    > "$RUN/rank2_final_check.log" 2> "$RUN/rank2_final_check.err" \
    || rank2_final_status=$?

  case "$rank2_final_status" in
    0)
      test ! -s "$RUN/rank2_final_check.err"
      test -s "$RUN/rank2_final_check.log"
      test ! -e "$RUN/results"
      for branch in rank2_a rank2_b
      do
        test "$(cat "$RUN/$branch/return.status")" -eq 0
        test ! -s "$RUN/$branch/return.err"
        test -s "$RUN/$branch/state9_complete.xsm"
        (
          cd "$RUN/$branch"
          sha256sum -c "../${branch}_probe_outputs.sha256" > /dev/null
        )
        assert_no_transients "$RUN/$branch"
      done
      cmp "$RUN/rank2_a/state9_complete.xsm" \
        "$RUN/rank2_b/state9_complete.xsm"

      final_status=0
      "$PYTHON_PATH" "$RUN/inputs/check_rank2_online_response.py" \
        --protocol "$RUN/inputs/rank2_online_response_protocol.md" \
        --source-deck "$RUN/inputs/rank2_online_response.x2m" \
        --rank1-probe-deck "$RUN/inputs/decks/rank1_probe.x2m" \
        --rank1-return-deck "$RUN/inputs/decks/rank1_return.x2m" \
        --rank2-probe-deck "$RUN/inputs/decks/rank2_probe.x2m" \
        --rank2-return-deck "$RUN/inputs/decks/rank2_return.x2m" \
        --dragon "$RUN/inputs/Dragon" \
        --pre-return "$RUN/inputs/xsm/state9_pre_return.xsm" \
        --axial8 "$RUN/inputs/xsm/state8_axial.xsm" \
        --track "$RUN/inputs/xsm/solver_track.xsm" \
        --macrolib "$RUN/inputs/xsm/basis9_macrolib.xsm" \
        --checkpoint-input-manifest \
          "$RUN/inputs/upstream/checkpoint_input_manifest.sha256" \
        --checkpoint-artifact-manifest \
          "$RUN/inputs/upstream/checkpoint_artifact_manifest.sha256" \
        --scalar-input-manifest \
          "$RUN/inputs/upstream/scalar_input_manifest.sha256" \
        --scalar-artifact-manifest \
          "$RUN/inputs/upstream/scalar_artifact_manifest.sha256" \
        --nested-input-manifest \
          "$RUN/inputs/upstream/nested_input_manifest.sha256" \
        --nested-artifact-manifest \
          "$RUN/inputs/upstream/nested_artifact_manifest.sha256" \
        --previous-compare-a "$RUN/inputs/upstream/state8_compare_a.log" \
        --previous-compare-b "$RUN/inputs/upstream/state8_compare_b.log" \
        --previous-state "$RUN/inputs/xsm/state8_complete.xsm" \
        --previous-check "$RUN/inputs/upstream/state8_check.log" \
        --canonical-system "$RUN/inputs/canonical/rank1_state9_system.xsm" \
        --canonical-axial "$RUN/inputs/canonical/rank1_state9_axial.xsm" \
        --canonical-state "$RUN/inputs/canonical/rank1_state9_complete.xsm" \
        --rank1-a "$RUN/rank1_a" --rank1-b "$RUN/rank1_b" \
        --rank2-a "$RUN/rank2_a" --rank2-b "$RUN/rank2_b" \
        --output "$RUN/results" --stage final \
        > "$RUN/check.log" 2> "$RUN/check.err" \
        || final_status=$?
      if test "$final_status" -ne 0; then
        cat "$RUN/check.log" || true
        cat "$RUN/check.err" >&2 || true
        echo "full final checker failed with status $final_status" >&2
        exit 2
      fi
      test ! -s "$RUN/check.err"
      rg -q '^RANK2 ONLINE RESPONSE CHECK PASS:' "$RUN/check.log"
      test -s "$RUN/results/response.tsv"
      test -s "$RUN/results/comparison.tsv"
      OUTCOME=$(awk -F '\t' 'NR == 2 {print $1}' \
        "$RUN/results/comparison.tsv")
      case "$OUTCOME" in
        RANK2-PARETO-IMPROVES|RANK2-EQUAL|RANK2-PARETO-WORSE|RANK2-TRADEOFF) ;;
        *)
          echo "final checker returned an unknown classification: $OUTCOME" >&2
          exit 2
          ;;
      esac
      ;;
    3)
      RANK2_ADMISSIBLE=0
      test -d "$RUN/results"
      test "$(cat "$RUN/results/classification.txt")" = \
        'RANK2-NONADMISSIBLE'
      test "$(wc -l < "$RUN/results/classification.txt" | tr -d ' ')" -eq 1
      test -s "$RUN/results/failure.txt"
      test "$(find "$RUN/results" -mindepth 1 -maxdepth 1 -type f \
        | wc -l | tr -d ' ')" -eq 2
      test -z "$(find "$RUN/results" -mindepth 1 -maxdepth 1 ! -type f -print)"
      OUTCOME=RANK2-NONADMISSIBLE
      cp "$RUN/rank2_final_check.log" "$RUN/check.log"
      cp "$RUN/rank2_final_check.err" "$RUN/check.err"
      ;;
    *)
      cat "$RUN/rank2_final_check.log" || true
      cat "$RUN/rank2_final_check.err" >&2 || true
      echo "rank2-final checker failed with status $rank2_final_status" >&2
      exit 2
      ;;
  esac
else
  for branch in rank2_a rank2_b
  do
    test ! -e "$RUN/$branch/return.log"
    test ! -e "$RUN/$branch/return.err"
    test ! -e "$RUN/$branch/return.status"
  done
  OUTCOME=RANK2-NONADMISSIBLE
  cp "$RUN/rank2_probe_check.log" "$RUN/check.log"
  cp "$RUN/rank2_probe_check.err" "$RUN/check.err"
fi
RANK2_A_FILE_COUNT=$(find "$RUN/rank2_a" -mindepth 1 -maxdepth 1 -type f \
  | wc -l | tr -d ' ')
RANK2_B_FILE_COUNT=$(find "$RUN/rank2_b" -mindepth 1 -maxdepth 1 -type f \
  | wc -l | tr -d ' ')
printf '%s\n' "$OUTCOME" > "$RUN/outcome.txt"
{
  echo "OUTCOME=$OUTCOME"
  echo "RANK2_PROBE_CHECKER_STATUS=$rank2_probe_status"
  echo "RANK2_FINAL_CHECKER_STATUS=$rank2_final_status"
  echo "RANK2_RETURNS_EXECUTED=$RANK2_RETURNS_EXECUTED"
  echo "RANK2_A_REGULAR_FILES=$RANK2_A_FILE_COUNT"
  echo "RANK2_B_REGULAR_FILES=$RANK2_B_FILE_COUNT"
} > "$RUN/outcome_environment.txt"
cat "$RUN/check.log"

for output in state9_system.xsm state9_axial.xsm state9_complete.xsm
do
  cmp "$RUN/rank1_a/$output" "$RUN/rank1_b/$output"
done
if test "$RANK2_ADMISSIBLE" -eq 1; then
  cmp "$RUN/rank2_a/state9_system.xsm" \
    "$RUN/rank2_b/state9_system.xsm"
  cmp "$RUN/rank2_a/state9_axial.xsm" \
    "$RUN/rank2_b/state9_axial.xsm"
  cmp "$RUN/rank2_a/state9_complete.xsm" \
    "$RUN/rank2_b/state9_complete.xsm"
fi

# Runtime links point only to immutable files inside this fresh artifact, but
# they are execution scaffolding rather than evidence.  Remove all twenty
# before the regular-file census and require an empty sealed symlink manifest.
remove_runtime_links
for branch in rank1_a rank1_b
do
  assert_no_transients "$RUN/$branch"
  test "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 -type f \
    | wc -l | tr -d ' ')" -eq 9
  test -z "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 \
    ! -type f -print)"
done
if test "$RANK2_ADMISSIBLE" -eq 1; then
  RANK2_BRANCH_FILE_MIN=9
elif test "$RANK2_RETURNS_EXECUTED" -eq 1; then
  RANK2_BRANCH_FILE_MIN=6
else
  RANK2_BRANCH_FILE_MIN=3
fi
for branch in rank2_a rank2_b
do
  branch_file_count=$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 -type f \
    | wc -l | tr -d ' ')
  test "$branch_file_count" -ge "$RANK2_BRANCH_FILE_MIN"
  if test "$branch" = rank2_a; then
    test "$branch_file_count" -eq "$RANK2_A_FILE_COUNT"
  else
    test "$branch_file_count" -eq "$RANK2_B_FILE_COUNT"
  fi
  if test "$RANK2_ADMISSIBLE" -eq 1; then
    test "$branch_file_count" -eq 9
    assert_no_transients "$RUN/$branch"
  fi
  test -z "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 \
    ! -type f -print)"
done

(
  cd "$RUN"
  sha256sum -c input_manifest.sha256 > input_manifest_post_check.log
  sha256sum -c upstream_sources.sha256 \
    > publication_upstream_sources_check.log
)
verify_all_parents post

require_sha256 "$RUN/inputs/Dragon" "$EXPECTED_DRAGON_SHA256"
require_sha256 "$RUN/inputs/xsm/state9_pre_return.xsm" "$EXPECTED_PRE9_SHA256"
require_sha256 "$RUN/inputs/xsm/state8_complete.xsm" "$EXPECTED_STATE8_SHA256"
require_sha256 "$RUN/inputs/xsm/state8_axial.xsm" "$EXPECTED_AX8_SHA256"
require_sha256 "$RUN/inputs/xsm/solver_track.xsm" "$EXPECTED_TRACK_SHA256"
require_sha256 "$RUN/inputs/xsm/basis9_macrolib.xsm" "$EXPECTED_MAC9_SHA256"

(
  cd "$RUN"
  test -z "$(find . -mindepth 1 ! -type d ! -type f ! -type l -print)"
  find . -type l -print | sort | while IFS= read -r link
  do
    echo "$link -> $(readlink "$link")"
  done > symlink_manifest.txt
  "$PYTHON_PATH" inputs/check_symlink_manifest.py --internal-only \
    . symlink_manifest.txt > symlink_manifest_check.log
  test ! -s symlink_manifest.txt
  test -z "$(find . -type l -print)"
  find . -type f ! -name artifact_manifest.sha256 \
    -exec sha256sum {} \; | sort > artifact_manifest.sha256
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
  sha256sum -c artifact_manifest.sha256 > /dev/null
)

# Signals are blocked only over the old/new rename window.  A failed
# read-only post-publication audit is quarantined and the prior seal restored.
trap '' HUP INT TERM
if test -e "$FINAL" || test -L "$FINAL"; then
  mv "$FINAL" "$PREVIOUS"
fi
PUBLISH_STARTED=1
if ! mv "$RUN" "$FINAL"; then
  if test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL"
  fi
  PUBLISH_STARTED=0
  trap 'exit 130' HUP INT TERM
  exit 2
fi
RUN="$FINAL"
trap 'exit 130' HUP INT TERM

set +e
(
  set -e
  cd "$FINAL"
  sha256sum -c input_manifest.sha256 > /dev/null
  sha256sum -c artifact_manifest.sha256 > /dev/null
  sha256sum -c upstream_sources.sha256 > /dev/null
  "$PYTHON_PATH" inputs/check_symlink_manifest.py --internal-only \
    . symlink_manifest.txt > /dev/null
  test ! -s symlink_manifest.txt
  test -z "$(find . -type l -print)"
  test -z "$(find . -mindepth 1 ! -type d ! -type f ! -type l -print)"
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" -eq \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
  test "$(sha256sum inputs/Dragon | awk '{print $1}')" = \
    "$EXPECTED_DRAGON_SHA256"
  test "$(sha256sum inputs/xsm/state9_pre_return.xsm | awk '{print $1}')" = \
    "$EXPECTED_PRE9_SHA256"
  test "$(sha256sum inputs/xsm/state8_complete.xsm | awk '{print $1}')" = \
    "$EXPECTED_STATE8_SHA256"
  test "$(sha256sum inputs/xsm/state8_axial.xsm | awk '{print $1}')" = \
    "$EXPECTED_AX8_SHA256"
  test "$(sha256sum inputs/xsm/solver_track.xsm | awk '{print $1}')" = \
    "$EXPECTED_TRACK_SHA256"
  test "$(sha256sum inputs/xsm/basis9_macrolib.xsm | awk '{print $1}')" = \
    "$EXPECTED_MAC9_SHA256"
  test "$(sha256sum inputs/canonical/rank1_state9_system.xsm | awk '{print $1}')" = \
    "$EXPECTED_CANONICAL_SYSTEM_SHA256"
  test "$(sha256sum inputs/canonical/rank1_state9_axial.xsm | awk '{print $1}')" = \
    "$EXPECTED_CANONICAL_AXIAL_SHA256"
  test "$(sha256sum inputs/canonical/rank1_state9_complete.xsm | awk '{print $1}')" = \
    "$EXPECTED_CANONICAL_STATE_SHA256"
  cmp rank1_a/state9_axial.xsm inputs/canonical/rank1_state9_axial.xsm
  cmp rank1_a/state9_complete.xsm inputs/canonical/rank1_state9_complete.xsm
  for output in state9_system.xsm state9_axial.xsm state9_complete.xsm
  do
    cmp "rank1_a/$output" "rank1_b/$output"
  done
  for branch in rank1_a rank1_b
  do
    test "$(find "$branch" -mindepth 1 -maxdepth 1 -type f \
      | wc -l | tr -d ' ')" -eq 9
    test -z "$(find "$branch" -mindepth 1 -maxdepth 1 ! -type f -print)"
    test -z "$(find "$branch" -mindepth 1 -maxdepth 1 \
      \( -name '_DUMMY*' -o -name '_main001*' \) -print)"
  done
  outcome=$(cat outcome.txt)
  returns_executed=$(sed -n \
    's/^RANK2_RETURNS_EXECUTED=\([01]\)$/\1/p' outcome_environment.txt)
  test -n "$returns_executed"
  recorded_probe_status=$(sed -n \
    's/^RANK2_PROBE_CHECKER_STATUS=//p' \
    outcome_environment.txt)
  case "$recorded_probe_status" in 0|3) ;; *) exit 2 ;; esac
  recorded_final_status=$(sed -n \
    's/^RANK2_FINAL_CHECKER_STATUS=//p' \
    outcome_environment.txt)
  case "$recorded_final_status" in not-run|0|3) ;; *) exit 2 ;; esac
  expected_rank2_a_files=$(sed -n \
    's/^RANK2_A_REGULAR_FILES=\([0-9][0-9]*\)$/\1/p' \
    outcome_environment.txt)
  expected_rank2_b_files=$(sed -n \
    's/^RANK2_B_REGULAR_FILES=\([0-9][0-9]*\)$/\1/p' \
    outcome_environment.txt)
  test -n "$expected_rank2_a_files"
  test -n "$expected_rank2_b_files"
  case "$outcome" in
    RANK2-NONADMISSIBLE)
      if test "$returns_executed" -eq 1; then
        rank2_file_min=6
        test "$recorded_probe_status" -eq 0
        test "$recorded_final_status" -eq 3
        test -s rank2_final_check.log
      else
        rank2_file_min=3
        test "$recorded_probe_status" -eq 3
        test "$recorded_final_status" = not-run
        test ! -e rank2_final_check.log
        test ! -e rank2_final_check.err
        for branch in rank2_a rank2_b
        do
          test ! -e "$branch/return.log"
          test ! -e "$branch/return.err"
          test ! -e "$branch/return.status"
        done
      fi
      test "$(cat results/classification.txt)" = 'RANK2-NONADMISSIBLE'
      test "$(wc -l < results/classification.txt | tr -d ' ')" -eq 1
      test -s results/failure.txt
      test "$(find results -mindepth 1 -maxdepth 1 -type f \
        | wc -l | tr -d ' ')" -eq 2
      test -z "$(find results -mindepth 1 -maxdepth 1 ! -type f -print)"
      rg -q 'RANK2-NONADMISSIBLE' check.log
      ;;
    RANK2-PARETO-IMPROVES|RANK2-EQUAL|RANK2-PARETO-WORSE|RANK2-TRADEOFF)
      test "$returns_executed" -eq 1
      test "$recorded_probe_status" -eq 0
      test "$recorded_final_status" -eq 0
      test -s rank2_final_check.log
      rank2_file_min=9
      test "$expected_rank2_a_files" -eq 9
      test "$expected_rank2_b_files" -eq 9
      cmp rank2_a/state9_system.xsm rank2_b/state9_system.xsm
      cmp rank2_a/state9_axial.xsm rank2_b/state9_axial.xsm
      cmp rank2_a/state9_complete.xsm rank2_b/state9_complete.xsm
      test ! -s check.err
      rg -q '^RANK2 ONLINE RESPONSE CHECK PASS:' check.log
      test -s results/response.tsv
      test -s results/comparison.tsv
      test "$(awk -F '\t' 'NR == 2 {print $1}' results/comparison.tsv)" = \
        "$outcome"
      ;;
    *)
      exit 2
      ;;
  esac
  for branch in rank2_a rank2_b
  do
    branch_file_count=$(find "$branch" -mindepth 1 -maxdepth 1 -type f \
      | wc -l | tr -d ' ')
    test "$branch_file_count" -ge "$rank2_file_min"
    if test "$branch" = rank2_a; then
      test "$branch_file_count" -eq "$expected_rank2_a_files"
    else
      test "$branch_file_count" -eq "$expected_rank2_b_files"
    fi
    if test "$outcome" != RANK2-NONADMISSIBLE; then
      test -z "$(find "$branch" -mindepth 1 -maxdepth 1 \
        \( -name '_DUMMY*' -o -name '_main001*' \) -print)"
    fi
    test -z "$(find "$branch" -mindepth 1 -maxdepth 1 ! -type f -print)"
  done
  test -s preflight_check.log
  test -s rank1_probe_check.log
  test -s rank1_final_check.log
  test -s rank2_probe_check.log
  rg -q '^Ran [0-9][0-9]* tests in ' test.log
  rg -q '^OK$' test.log
  test "$(sha256sum inputs/upstream/checkpoint_input_manifest.sha256 | awk '{print $1}')" = \
    "$EXPECTED_CHECKPOINT_INPUT_MANIFEST_SHA256"
  test "$(sha256sum inputs/upstream/checkpoint_artifact_manifest.sha256 | awk '{print $1}')" = \
    "$EXPECTED_CHECKPOINT_ARTIFACT_MANIFEST_SHA256"
  test "$(sha256sum inputs/upstream/scalar_input_manifest.sha256 | awk '{print $1}')" = \
    "$EXPECTED_SCALAR_INPUT_MANIFEST_SHA256"
  test "$(sha256sum inputs/upstream/scalar_artifact_manifest.sha256 | awk '{print $1}')" = \
    "$EXPECTED_SCALAR_ARTIFACT_MANIFEST_SHA256"
  test "$(sha256sum inputs/upstream/nested_input_manifest.sha256 | awk '{print $1}')" = \
    "$EXPECTED_NESTED_INPUT_MANIFEST_SHA256"
  test "$(sha256sum inputs/upstream/nested_artifact_manifest.sha256 | awk '{print $1}')" = \
    "$EXPECTED_NESTED_ARTIFACT_MANIFEST_SHA256"
  verify_parent_read_only "$STATE8_PARENT" '^LEVEL5 STATE8 PASS'
  verify_parent_read_only "$CHECKPOINT_PARENT" '^LEVEL5 STATE9 PASS'
  verify_parent_read_only "$SCALAR_PARENT" '^FROZEN SCALAR CHECK PASS:'
  verify_parent_read_only "$NESTED_PARENT" '^FROZEN NESTED SPACE CHECK PASS:'
)
post_publish_status=$?
set -e
if test "$post_publish_status" -ne 0; then
  FAILED="$ARTIFACTS/.level5-rank2-online-response-post-publish-failed-${STAMP}-$$"
  mv "$FINAL" "$FAILED"
  RUN="$FAILED"
  if test -e "$PREVIOUS"; then
    mv "$PREVIOUS" "$FINAL"
  fi
  PUBLISH_STARTED=0
  exit 2
fi

PUBLISH_VERIFIED=1
rm -rf "$PREVIOUS"
echo "RANK2 ONLINE-RESPONSE AUDIT PUBLISHED: $FINAL"
