#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PROTOCOL="$ROOT/validation/level5/self_consistent_rank_trajectory_protocol.md"
PROTOCOL_LOCK="$ROOT/validation/level5/self_consistent_rank_trajectory_protocol.sha256"
EXPECTED_PROTOCOL=539a9fd6240c7d00bfb98774ef223dc897dcea2fb61da367b0ab4d6453a8ed6d
EXPECTED_PROTOCOL_LOCK=7bb6408626ae115706c669999aec988fd674f49c4086cddac476b9dad6c8328f

# This is deliberately the first validation action.  It binds every later
# seed action to the protocol that was frozen before either initializer run.
(
  cd "$ROOT"
  sha256sum -c validation/level5/self_consistent_rank_trajectory_protocol.sha256
) >/dev/null
test "$(sha256sum "$PROTOCOL" | awk '{print $1}')" = "$EXPECTED_PROTOCOL"
test "$(sha256sum "$PROTOCOL_LOCK" | awk '{print $1}')" = \
  "$EXPECTED_PROTOCOL_LOCK"

PYTHONDONTWRITEBYTECODE=1
OMP_NUM_THREADS=1
LC_ALL=C
export PYTHONDONTWRITEBYTECODE OMP_NUM_THREADS LC_ALL

ARTIFACTS="$ROOT/validation/artifacts"
FINAL="$ARTIFACTS/level5-self-consistent-seed"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
STAGE="$ARTIFACTS/.level5-self-consistent-seed-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-self-consistent-seed.lock"
PREVIOUS="$ARTIFACTS/.level5-self-consistent-seed.previous-$$"
POSTCHECK="$ARTIFACTS/.level5-self-consistent-seed-postcheck-${STAMP}-$$.log"
POSTCHECK_ERR="$ARTIFACTS/.level5-self-consistent-seed-postcheck-${STAMP}-$$.err"
POSTCHECK_STATUS="$ARTIFACTS/.level5-self-consistent-seed-postcheck-${STAMP}-$$.status"

DECK="$ROOT/validation/level5/self_consistent_seed.x2m"
CHECKER="$ROOT/validation/level5/check_self_consistent_seed.py"
TESTS="$ROOT/validation/level5/test_self_consistent_seed.py"
XSM_SEMANTIC_CHECKER="$ROOT/validation/level5/check_xsm_semantic_identity.py"
XSM_SEMANTIC_TESTS="$ROOT/validation/level5/test_xsm_semantic_identity.py"
RUNNER="$ROOT/validation/level5/run_self_consistent_seed.sh"
DRAGON_SOURCE=${DRAGON:-"$ROOT/src/Dragon"}
DLIB_SOURCE=${DLIB370:-${DRAGLIB_ROOT}/shem370_endfb8r1_v5p1/draglibshem370_endfb8r1_v5p1.xsm}

ACCEPTED_TRACK_SOURCE="$ARTIFACTS/level5-checkpoint-solver/solver_track.xsm"
ACCEPTED_MACROLIB_SOURCE="$ARTIFACTS/level5-rank2-online-response/inputs/xsm/basis9_macrolib.xsm"

LEVEL3="$ARTIFACTS/level3"
DIRECT_MAP="$ARTIFACTS/level5-checkpoint-direct-map"
STATE8="$ARTIFACTS/level5-checkpoint-state8"
STATE9="$ARTIFACTS/level5-checkpoint-state9"
REVISION1_FAILURE="$ARTIFACTS/level5-self-consistent-seed-revision1-failure"
REVISION2_FAILURE="$ARTIFACTS/level5-self-consistent-seed-revision2-control-failure"

EXPECTED_DRAGON=b383bac0fd95e240258b0d9ea633bdd7e8cc2358e716e45aa358539a616465e3
EXPECTED_DLIB=66b9a7b3e8534a54cf590db63a7c1dbd96b4a95c636f0e3a6eee5b219bbcc1e9
EXPECTED_DLIB_BYTES=769113024
EXPECTED_TRACK=101ba0ad64c91723fdeb002e62c6226347fcfaeff188e125d699d70e113febc7
EXPECTED_ACCEPTED_MACROLIB_REFERENCE=97a3923efefd8621cebd23b6f887d797228daa6335d52179b8533f8fa7bd4b24
EXPECTED_LEVEL3_INPUT=22b34dd8c6d59cbf7a30c91e4aa169ea22e3eeaa3e229c0d38c73c1c7dfc998d
EXPECTED_LEVEL3_ARTIFACT=1a2935a4c86cb29fe8e927731f1745c9744e7ae6711aa3c8d43cc8730d6ca4e1
EXPECTED_DIRECT_INPUT=5642e257627546281cab9f9a1a9bf39cb3feaafae259ad29d94424977b3150be
EXPECTED_DIRECT_ARTIFACT=00f09903599522d025f272296def6571d1f70d052003940066d71d54c861076c
EXPECTED_STATE8_INPUT=d04e3232053f2b40a2132f989192b3efcbe14f9f2f8f387672ed2e738bb33863
EXPECTED_STATE8_ARTIFACT=7fabcf6cfffdb293aaa83f8f323e02fbac44a17f14c60c43bd9e5535931f4f6a
EXPECTED_STATE9_INPUT=d72f81b9da49435ba5baa006ff62af3c4d026db449e319742a38bc44714ce0be
EXPECTED_STATE9_ARTIFACT=d7f259341e545ae35986a2f50f2009a6bbef65493a5e0336747c2a5fccdb64cf
EXPECTED_REVISION1_FAILURE_ARTIFACT=64d825834653ff736335ca15f0e22fc9b46c14620a7fb5e361cad848932190c0
EXPECTED_REVISION2_FAILURE_ARTIFACT=45848bf5f70ad164e2ea7c72b4babf058ffe720e260bec6049c61118b5df9c65
EXPECTED_XSM_SEMANTIC_CHECKER=1f7d6a965193b0756fac9a05ff5306af9a0ce10f508d2a7a00f4f06ea5067afe
EXPECTED_XSM_SEMANTIC_TESTS=0e5c6f4e94aca51f589c25a27640cd990fe34f80df0238ced1bc3a8a724676ef
EXPECTED_MACROLIB_WORDS=6989281
EXPECTED_MACROLIB_NODES=19620
EXPECTED_MACROLIB_RECORDS=19248
EXPECTED_MACROLIB_VALUE_BYTES=27120160
EXPECTED_MACROLIB_CANONICAL=1bd2c9e770bf83297988b2cbb6dc47d57cc131f201dc3b727e7c6dcc9b3c15f0

PYTHON=${PYTHON:-python3}
PYTHON_PATH=$(command -v "$PYTHON")

for input in \
  "$PROTOCOL" "$PROTOCOL_LOCK" "$DECK" "$CHECKER" "$TESTS" \
  "$XSM_SEMANTIC_CHECKER" "$XSM_SEMANTIC_TESTS" "$RUNNER" \
  "$DRAGON_SOURCE" "$DLIB_SOURCE" \
  "$ACCEPTED_TRACK_SOURCE" "$ACCEPTED_MACROLIB_SOURCE" \
  "$ROOT/data/SpotSnapBld.c2m" \
  "$ROOT/data/SpotLibrary.c2m" \
  "$ROOT/data/rnr_0burn_spot_proc/rnr_cc.c2m" \
  "$ROOT/data/rnr_0burn_spot_proc/rnr_interpol.c2m" \
  "$ROOT/data/rnr_0burn_spot_proc/irena_pincell.dat"
do
  test -f "$input"
  test -s "$input"
done
test -x "$DRAGON_SOURCE"
test -x "$PYTHON_PATH"

for source in \
  ASM.f FLU.f FLU2DR.f KDRDRV.F SPOT.f SPOT1P.f90 SPOPOD.f90 \
  SPOASM.f SPOLIB.f90 SPOMESH.f90 SPOPHYS.f90 SPOCOMP.f90 \
  SPOLEQA.f90 SPOT_LEAKAGE.f90
do
  test -s "$ROOT/src/$source"
done

for parent in "$LEVEL3" "$DIRECT_MAP" "$STATE8" "$STATE9"
do
  for name in input_manifest.sha256 artifact_manifest.sha256 \
    symlink_manifest.txt check.log input_manifest_check.log
  do
    test -s "$parent/$name"
  done
done
for name in artifact_manifest.sha256 failure_record.txt input_manifest.sha256 \
  input_manifest_lock.sha256 seed_a/run.log seed_a/run.status \
  symlink_manifest_check.log
do
  test -s "$REVISION1_FAILURE/$name"
done
for name in artifact_manifest.sha256 failure_record.txt input_manifest.sha256 \
  input_manifest_lock.sha256 seed_a/run.log seed_a/run.status \
  seed_b/run.log seed_b/run.status \
  diagnostics/raw_byte_control.tsv diagnostics/seed_runtime_audit.tsv \
  diagnostics/seed_a_vs_accepted_macrolib.semantic.json \
  diagnostics/seed_b_vs_accepted_macrolib.semantic.json \
  diagnostics/check_xsm_semantic_identity.py \
  diagnostics/test_xsm_semantic_identity.py \
  diagnostics/xsm_semantic_checker_tests.log \
  symlink_manifest_check.log hardlink_manifest_check.log
do
  test -s "$REVISION2_FAILURE/$name"
done
for parent in "$DIRECT_MAP" "$STATE8" "$STATE9"
do
  test -s "$parent/symlink_manifest_check.log"
done

test "$(sha256sum "$DRAGON_SOURCE" | awk '{print $1}')" = "$EXPECTED_DRAGON"
test "$(sha256sum "$DLIB_SOURCE" | awk '{print $1}')" = "$EXPECTED_DLIB"
test "$(wc -c < "$DLIB_SOURCE" | tr -d ' ')" -eq "$EXPECTED_DLIB_BYTES"
test "$(sha256sum "$ACCEPTED_TRACK_SOURCE" | awk '{print $1}')" = \
  "$EXPECTED_TRACK"
test "$(sha256sum "$ACCEPTED_MACROLIB_SOURCE" | awk '{print $1}')" = \
  "$EXPECTED_ACCEPTED_MACROLIB_REFERENCE"
test "$(sha256sum "$XSM_SEMANTIC_CHECKER" | awk '{print $1}')" = \
  "$EXPECTED_XSM_SEMANTIC_CHECKER"
test "$(sha256sum "$XSM_SEMANTIC_TESTS" | awk '{print $1}')" = \
  "$EXPECTED_XSM_SEMANTIC_TESTS"

mkdir -p "$ARTIFACTS"
test ! -e "$STAGE"
test ! -L "$STAGE"
test ! -e "$PREVIOUS"
test ! -L "$PREVIOUS"
for path in "$POSTCHECK" "$POSTCHECK_ERR" "$POSTCHECK_STATUS"
do
  test ! -e "$path"
  test ! -L "$path"
done
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another self-consistent seed run owns $LOCK" >&2
  exit 2
fi

PUBLISHED=0
cleanup() {
  status=$?
  failure_artifact="${STAGE}.post-publish-failed"
  if test "$status" -ne 0 && test "$PUBLISHED" -eq 1; then
    if test -e "$FINAL" || test -L "$FINAL"; then
      mv "$FINAL" "$failure_artifact" 2>/dev/null || true
    fi
    if test -e "$PREVIOUS" || test -L "$PREVIOUS"; then
      mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
    fi
  elif test "$status" -ne 0 && \
    (test -e "$PREVIOUS" || test -L "$PREVIOUS") && \
    ! test -e "$FINAL" && ! test -L "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0; then
    if test -e "$failure_artifact" || test -L "$failure_artifact"; then
      echo "SELF-CONSISTENT SEED POST-PUBLICATION CHECK FAILED; sealed candidate retained at $failure_artifact" >&2
    else
      echo "SELF-CONSISTENT SEED FAILED; partial evidence retained at $STAGE" >&2
    fi
    if test -e "$POSTCHECK" || test -e "$POSTCHECK_ERR" || \
      test -e "$POSTCHECK_STATUS"; then
      echo "POST-PUBLICATION DIAGNOSTICS: $POSTCHECK $POSTCHECK_ERR $POSTCHECK_STATUS" >&2
    fi
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p \
  "$STAGE/inputs/accepted" \
  "$STAGE/inputs/procedures" \
  "$STAGE/inputs/sources" \
  "$STAGE/inputs/upstream" \
  "$STAGE/statuses" \
  "$STAGE/results"

# Freeze all numerical inputs as regular files.  In particular, the 370-group
# draglib is copied rather than left as the external DLIB_370 symlink used by
# older exploratory runners.
cp -pL "$DRAGON_SOURCE" "$STAGE/inputs/Dragon"
cp -pL "$DLIB_SOURCE" "$STAGE/inputs/DLIB8R1_370"
chmod a-w "$STAGE/inputs/DLIB8R1_370"
cp -pL "$PROTOCOL" \
  "$STAGE/inputs/self_consistent_rank_trajectory_protocol.md"
cp -pL "$PROTOCOL_LOCK" \
  "$STAGE/inputs/self_consistent_rank_trajectory_protocol.sha256"
cp -pL "$DECK" "$STAGE/inputs/self_consistent_seed.x2m"
cp -pL "$CHECKER" "$STAGE/inputs/check_self_consistent_seed.py"
cp -pL "$TESTS" "$STAGE/inputs/test_self_consistent_seed.py"
cp -pL "$XSM_SEMANTIC_CHECKER" \
  "$STAGE/inputs/check_xsm_semantic_identity.py"
cp -pL "$XSM_SEMANTIC_TESTS" \
  "$STAGE/inputs/test_xsm_semantic_identity.py"
cp -pL "$RUNNER" "$STAGE/inputs/run_self_consistent_seed.sh"
cp -pL "$ACCEPTED_TRACK_SOURCE" \
  "$STAGE/inputs/accepted/accepted_axial_track.xsm"
cp -pL "$ACCEPTED_MACROLIB_SOURCE" \
  "$STAGE/inputs/accepted/accepted_axial_macrolib.xsm"

cp -pL "$ROOT/data/SpotSnapBld.c2m" \
  "$STAGE/inputs/procedures/SpotSnapBld.c2m"
cp -pL "$ROOT/data/SpotLibrary.c2m" \
  "$STAGE/inputs/procedures/SpotLibrary.c2m"
cp -pL "$ROOT/data/rnr_0burn_spot_proc/rnr_cc.c2m" \
  "$STAGE/inputs/procedures/rnr_cc.c2m"
cp -pL "$ROOT/data/rnr_0burn_spot_proc/rnr_interpol.c2m" \
  "$STAGE/inputs/procedures/rnr_interpol.c2m"
cp -pL "$ROOT/data/rnr_0burn_spot_proc/irena_pincell.dat" \
  "$STAGE/inputs/procedures/irena_pincell.dat"

for source in \
  ASM.f FLU.f FLU2DR.f KDRDRV.F SPOT.f SPOT1P.f90 SPOPOD.f90 \
  SPOASM.f SPOLIB.f90 SPOMESH.f90 SPOPHYS.f90 SPOCOMP.f90 \
  SPOLEQA.f90 SPOT_LEAKAGE.f90
do
  cp -pL "$ROOT/src/$source" "$STAGE/inputs/sources/$source"
done

copy_parent_evidence() {
  label=$1
  parent=$2
  for name in input_manifest.sha256 artifact_manifest.sha256 \
    symlink_manifest.txt check.log input_manifest_check.log
  do
    cp -pL "$parent/$name" "$STAGE/inputs/upstream/${label}_${name}"
  done
  if test -f "$parent/symlink_manifest_check.log"; then
    cp -pL "$parent/symlink_manifest_check.log" \
      "$STAGE/inputs/upstream/${label}_symlink_manifest_check.log"
  fi
}

copy_parent_evidence level3 "$LEVEL3"
copy_parent_evidence direct_map "$DIRECT_MAP"
copy_parent_evidence state8 "$STATE8"
copy_parent_evidence state9 "$STATE9"

cp -pL "$REVISION1_FAILURE/artifact_manifest.sha256" \
  "$STAGE/inputs/upstream/revision1_failure_artifact_manifest.sha256"
cp -pL "$REVISION1_FAILURE/failure_record.txt" \
  "$STAGE/inputs/upstream/revision1_failure_record.txt"
cp -pL "$REVISION1_FAILURE/input_manifest.sha256" \
  "$STAGE/inputs/upstream/revision1_failure_input_manifest.sha256"
cp -pL "$REVISION1_FAILURE/input_manifest_lock.sha256" \
  "$STAGE/inputs/upstream/revision1_failure_input_manifest_lock.sha256"
cp -pL "$REVISION1_FAILURE/seed_a/run.log" \
  "$STAGE/inputs/upstream/revision1_failure_seed_a_run.log"
cp -pL "$REVISION1_FAILURE/seed_a/run.status" \
  "$STAGE/inputs/upstream/revision1_failure_seed_a_run.status"
cp -pL "$REVISION1_FAILURE/symlink_manifest_check.log" \
  "$STAGE/inputs/upstream/revision1_failure_symlink_manifest_check.log"

cp -pL "$REVISION2_FAILURE/artifact_manifest.sha256" \
  "$STAGE/inputs/upstream/revision2_failure_artifact_manifest.sha256"
cp -pL "$REVISION2_FAILURE/failure_record.txt" \
  "$STAGE/inputs/upstream/revision2_failure_record.txt"
cp -pL "$REVISION2_FAILURE/input_manifest.sha256" \
  "$STAGE/inputs/upstream/revision2_failure_input_manifest.sha256"
cp -pL "$REVISION2_FAILURE/input_manifest_lock.sha256" \
  "$STAGE/inputs/upstream/revision2_failure_input_manifest_lock.sha256"
for replica in seed_a seed_b
do
  cp -pL "$REVISION2_FAILURE/$replica/run.log" \
    "$STAGE/inputs/upstream/revision2_failure_${replica}_run.log"
  cp -pL "$REVISION2_FAILURE/$replica/run.status" \
    "$STAGE/inputs/upstream/revision2_failure_${replica}_run.status"
  cp -pL \
    "$REVISION2_FAILURE/diagnostics/${replica}_vs_accepted_macrolib.semantic.json" \
    "$STAGE/inputs/upstream/revision2_failure_${replica}_vs_accepted_macrolib.semantic.json"
done
cp -pL "$REVISION2_FAILURE/diagnostics/raw_byte_control.tsv" \
  "$STAGE/inputs/upstream/revision2_failure_raw_byte_control.tsv"
cp -pL "$REVISION2_FAILURE/diagnostics/seed_runtime_audit.tsv" \
  "$STAGE/inputs/upstream/revision2_failure_seed_runtime_audit.tsv"
cp -pL "$REVISION2_FAILURE/diagnostics/xsm_semantic_checker_tests.log" \
  "$STAGE/inputs/upstream/revision2_failure_xsm_semantic_checker_tests.log"
cp -pL "$REVISION2_FAILURE/diagnostics/check_xsm_semantic_identity.py" \
  "$STAGE/inputs/upstream/revision2_failure_semantic_checker.py"
cp -pL "$REVISION2_FAILURE/diagnostics/test_xsm_semantic_identity.py" \
  "$STAGE/inputs/upstream/revision2_failure_semantic_checker_tests.py"
cp -pL "$REVISION2_FAILURE/symlink_manifest_check.log" \
  "$STAGE/inputs/upstream/revision2_failure_symlink_manifest_check.log"
cp -pL "$REVISION2_FAILURE/hardlink_manifest_check.log" \
  "$STAGE/inputs/upstream/revision2_failure_hardlink_manifest_check.log"

test -x "$STAGE/inputs/Dragon"
test -z "$(find "$STAGE/inputs" -type l -print)"
test -z "$(find "$STAGE/inputs" -type f ! -size +0c -print)"

test "$(sha256sum "$STAGE/inputs/Dragon" | awk '{print $1}')" = \
  "$EXPECTED_DRAGON"
test "$(sha256sum "$STAGE/inputs/DLIB8R1_370" | awk '{print $1}')" = \
  "$EXPECTED_DLIB"
test "$(sha256sum "$STAGE/inputs/accepted/accepted_axial_track.xsm" | awk '{print $1}')" = \
  "$EXPECTED_TRACK"
test "$(sha256sum "$STAGE/inputs/accepted/accepted_axial_macrolib.xsm" | awk '{print $1}')" = \
  "$EXPECTED_ACCEPTED_MACROLIB_REFERENCE"
test "$(sha256sum "$STAGE/inputs/check_xsm_semantic_identity.py" | awk '{print $1}')" = \
  "$EXPECTED_XSM_SEMANTIC_CHECKER"
test "$(sha256sum "$STAGE/inputs/test_xsm_semantic_identity.py" | awk '{print $1}')" = \
  "$EXPECTED_XSM_SEMANTIC_TESTS"

(
  cd "$STAGE"
  find inputs -type f -exec sha256sum {} \; | sort -k2,2 \
    > input_manifest.sha256
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" -eq \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  sha256sum -c input_manifest.sha256 > statuses/input_manifest_initial.log
)
INPUT_MANIFEST_SHA256=$(sha256sum "$STAGE/input_manifest.sha256" | awk '{print $1}')
printf '%s  input_manifest.sha256\n' "$INPUT_MANIFEST_SHA256" \
  > "$STAGE/input_manifest_lock.sha256"
(
  cd "$STAGE"
  sha256sum -c input_manifest_lock.sha256 \
    > statuses/input_manifest_lock_initial.log
)

check_manifest_hashes() {
  test "$(sha256sum "$REVISION1_FAILURE/artifact_manifest.sha256" | awk '{print $1}')" = \
    "$EXPECTED_REVISION1_FAILURE_ARTIFACT"
  test "$(sha256sum "$REVISION2_FAILURE/artifact_manifest.sha256" | awk '{print $1}')" = \
    "$EXPECTED_REVISION2_FAILURE_ARTIFACT"
  test "$(sha256sum "$LEVEL3/input_manifest.sha256" | awk '{print $1}')" = \
    "$EXPECTED_LEVEL3_INPUT"
  test "$(sha256sum "$LEVEL3/artifact_manifest.sha256" | awk '{print $1}')" = \
    "$EXPECTED_LEVEL3_ARTIFACT"
  test "$(sha256sum "$DIRECT_MAP/input_manifest.sha256" | awk '{print $1}')" = \
    "$EXPECTED_DIRECT_INPUT"
  test "$(sha256sum "$DIRECT_MAP/artifact_manifest.sha256" | awk '{print $1}')" = \
    "$EXPECTED_DIRECT_ARTIFACT"
  test "$(sha256sum "$STATE8/input_manifest.sha256" | awk '{print $1}')" = \
    "$EXPECTED_STATE8_INPUT"
  test "$(sha256sum "$STATE8/artifact_manifest.sha256" | awk '{print $1}')" = \
    "$EXPECTED_STATE8_ARTIFACT"
  test "$(sha256sum "$STATE9/input_manifest.sha256" | awk '{print $1}')" = \
    "$EXPECTED_STATE9_INPUT"
  test "$(sha256sum "$STATE9/artifact_manifest.sha256" | awk '{print $1}')" = \
    "$EXPECTED_STATE9_ARTIFACT"
}

replay_parent_manifests() {
  phase=$1
  check_manifest_hashes
  (
    cd "$REVISION1_FAILURE"
    sha256sum -c artifact_manifest.sha256
  ) > "$STAGE/statuses/${phase}_revision1_failure_artifact.log"
  (
    cd "$REVISION2_FAILURE"
    sha256sum -c artifact_manifest.sha256
  ) > "$STAGE/statuses/${phase}_revision2_failure_artifact.log"
  # The Level-3 input manifest is legacy provenance with an obsolete absolute
  # executable entry.  Its digest is checked above; only its artifact manifest
  # is replayed, exactly as frozen by protocol revision 1.
  (
    cd "$LEVEL3"
    sha256sum -c artifact_manifest.sha256
  ) > "$STAGE/statuses/${phase}_level3_artifact.log"
  for specification in \
    "direct_map:$DIRECT_MAP" \
    "state8:$STATE8" \
    "state9:$STATE9"
  do
    label=${specification%%:*}
    parent=${specification#*:}
    (
      cd "$parent"
      sha256sum -c input_manifest.sha256
      sha256sum -c artifact_manifest.sha256
    ) > "$STAGE/statuses/${phase}_${label}_manifests.log"
  done
}

verify_frozen_boundary() {
  phase=$1
  (
    cd "$ROOT"
    sha256sum -c validation/level5/self_consistent_rank_trajectory_protocol.sha256
  ) > "$STAGE/statuses/${phase}_protocol_lock.log"
  test "$(sha256sum "$PROTOCOL" | awk '{print $1}')" = "$EXPECTED_PROTOCOL"
  test "$(sha256sum "$PROTOCOL_LOCK" | awk '{print $1}')" = \
    "$EXPECTED_PROTOCOL_LOCK"
  cmp "$PROTOCOL" \
    "$STAGE/inputs/self_consistent_rank_trajectory_protocol.md"
  cmp "$PROTOCOL_LOCK" \
    "$STAGE/inputs/self_consistent_rank_trajectory_protocol.sha256"
  (
    cd "$STAGE"
    test "$(cat input_manifest_lock.sha256)" = \
      "$INPUT_MANIFEST_SHA256  input_manifest.sha256"
    sha256sum -c input_manifest_lock.sha256 \
      > "statuses/${phase}_input_manifest_lock.log"
    sha256sum -c input_manifest.sha256 \
      > "statuses/${phase}_input_manifest.log"
  )
  test -z "$(find "$STAGE/inputs" -type l -print)"
  replay_parent_manifests "$phase"
}

(
  cd "$STAGE/inputs"
  "$PYTHON_PATH" test_self_consistent_seed.py
) > "$STAGE/statuses/unit_tests.log" 2>&1
(
  cd "$STAGE/inputs"
  "$PYTHON_PATH" test_xsm_semantic_identity.py
) > "$STAGE/statuses/xsm_semantic_unit_tests.log" 2>&1

"$PYTHON_PATH" "$STAGE/inputs/check_self_consistent_seed.py" \
  --deck "$STAGE/inputs/self_consistent_seed.x2m" \
  --protocol "$STAGE/inputs/self_consistent_rank_trajectory_protocol.md" \
  --protocol-lock "$STAGE/inputs/self_consistent_rank_trajectory_protocol.sha256" \
  --static-only > "$STAGE/statuses/static_check.log"

{
  echo "START_UTC=$STAMP"
  echo "OMP_NUM_THREADS=1"
  echo "PYTHONDONTWRITEBYTECODE=1"
  echo "LC_ALL=C"
  echo "PYTHON_EXECUTED=$PYTHON_PATH"
  echo "DRAGON_EXECUTED=seed-local regular copies of inputs/Dragon"
  echo "DRAGON_SHA256=$EXPECTED_DRAGON"
  echo "DLIB_EXECUTED=seed-local regular copies of inputs/DLIB8R1_370"
  echo "DLIB_SHA256=$EXPECTED_DLIB"
  echo "DLIB_BYTES=$EXPECTED_DLIB_BYTES"
  echo "PROTOCOL_SHA256=$EXPECTED_PROTOCOL"
  echo "PROTOCOL_LOCK_SHA256=$EXPECTED_PROTOCOL_LOCK"
  echo "REVISION1_FAILURE_ARTIFACT_SHA256=$EXPECTED_REVISION1_FAILURE_ARTIFACT"
  echo "REVISION2_FAILURE_ARTIFACT_SHA256=$EXPECTED_REVISION2_FAILURE_ARTIFACT"
  echo "XSM_SEMANTIC_CHECKER_SHA256=$EXPECTED_XSM_SEMANTIC_CHECKER"
  echo "XSM_SEMANTIC_TESTS_SHA256=$EXPECTED_XSM_SEMANTIC_TESTS"
  echo "MACROLIB_SEMANTIC_CANONICAL_SHA256=$EXPECTED_MACROLIB_CANONICAL"
  echo "MACROLIB_SEMANTIC_WORDS=$EXPECTED_MACROLIB_WORDS"
  echo "MACROLIB_SEMANTIC_NODES=$EXPECTED_MACROLIB_NODES"
  echo "MACROLIB_SEMANTIC_RECORDS=$EXPECTED_MACROLIB_RECORDS"
  echo "MACROLIB_SEMANTIC_VALUE_BYTES=$EXPECTED_MACROLIB_VALUE_BYTES"
  echo "INPUT_MANIFEST_SHA256=$INPUT_MANIFEST_SHA256"
  echo "SNAPSHOT_TEMPERATURES_C=650,750,850"
  echo "CLAD_TEMPERATURE_C=620"
  echo "SODIUM_TEMPERATURE_C=475"
  echo "SOLVER_EPS=5.0e-7"
  echo "SEED_RADIAL_EIGENVALUE_SOLVES_PER_REPLICA=3"
  echo "SEED_SPOD_ASSEMBLIES=0"
  echo "SEED_AXIAL_SOLVES=0"
  echo "SEED_RELAXATION_OR_EMPIRICAL_PARAMETERS=0"
  uname -a | sed 's/^/UNAME=/'
} > "$STAGE/run_environment.txt"

prepare_seed_replica() {
  label=$1
  branch="$STAGE/$label"
  test ! -e "$branch"
  test ! -L "$branch"
  mkdir "$branch"
  cp -p "$STAGE/inputs/Dragon" "$branch/Dragon"
  cp -p "$STAGE/inputs/DLIB8R1_370" "$branch/DLIB8R1_370"
  cp -p "$STAGE/inputs/self_consistent_seed.x2m" \
    "$branch/self_consistent_seed.x2m"
  for name in SpotSnapBld.c2m SpotLibrary.c2m rnr_cc.c2m \
    rnr_interpol.c2m irena_pincell.dat
  do
    cp -p "$STAGE/inputs/procedures/$name" "$branch/$name"
  done
  chmod a-w "$branch/DLIB8R1_370"
  test -x "$branch/Dragon"
  test -z "$(find "$branch" -type l -print)"
  for output in TRACK_f initial_snapshots.xsm initial_axial_track.xsm \
    initial_axial_macrolib.xsm initial_radial_track.bin \
    run.log run.err run.status
  do
    test ! -e "$branch/$output"
    test ! -L "$branch/$output"
  done
  (
    cd "$branch"
    sha256sum Dragon DLIB8R1_370 self_consistent_seed.x2m \
      SpotSnapBld.c2m SpotLibrary.c2m rnr_cc.c2m \
      rnr_interpol.c2m irena_pincell.dat | sort -k2,2
  ) > "$STAGE/statuses/${label}_runtime_inputs.sha256"
}

verify_replica_inputs() {
  label=$1
  branch="$STAGE/$label"
  (
    cd "$branch"
    sha256sum -c "$STAGE/statuses/${label}_runtime_inputs.sha256"
  ) > "$STAGE/statuses/${label}_runtime_inputs_check.log"
  cmp "$branch/Dragon" "$STAGE/inputs/Dragon"
  cmp "$branch/DLIB8R1_370" "$STAGE/inputs/DLIB8R1_370"
  cmp "$branch/self_consistent_seed.x2m" \
    "$STAGE/inputs/self_consistent_seed.x2m"
  for name in SpotSnapBld.c2m SpotLibrary.c2m rnr_cc.c2m \
    rnr_interpol.c2m irena_pincell.dat
  do
    cmp "$branch/$name" "$STAGE/inputs/procedures/$name"
  done
}

run_seed_replica() {
  label=$1
  branch="$STAGE/$label"
  status=0
  (
    cd "$branch"
    ./Dragon < self_consistent_seed.x2m > run.log 2> run.err
  ) || status=$?
  printf '%s\n' "$status" > "$branch/run.status"
  test "$status" -eq 0
  test ! -s "$branch/run.err"
  grep -Fq 'LEVEL5-SEED-COMPLETE' "$branch/run.log"
  grep -Fq 'normal end of execution for dragon 5' "$branch/run.log"
  for output in initial_snapshots.xsm initial_axial_track.xsm \
    initial_axial_macrolib.xsm TRACK_f
  do
    test -f "$branch/$output"
    test ! -L "$branch/$output"
    test -s "$branch/$output"
  done
  before=$(sha256sum "$branch/TRACK_f" | awk '{print $1}')
  mv "$branch/TRACK_f" "$branch/initial_radial_track.bin"
  after=$(sha256sum "$branch/initial_radial_track.bin" | awk '{print $1}')
  test "$before" = "$after"
  printf 'before_sha256\tafter_sha256\n%s\t%s\n' "$before" "$after" \
    > "$STAGE/statuses/${label}_track_rename.tsv"
  verify_replica_inputs "$label"
  test -z "$(find "$branch" -type l -print)"
}

# Both complete branch input sets exist before the first solve.  Neither branch
# can consume a product produced by the other branch.
prepare_seed_replica seed_a
prepare_seed_replica seed_b
verify_replica_inputs seed_a
verify_replica_inputs seed_b

verify_frozen_boundary before_seed_a
verify_replica_inputs seed_a
run_seed_replica seed_a
verify_frozen_boundary after_seed_a
verify_frozen_boundary before_seed_b
verify_replica_inputs seed_b
run_seed_replica seed_b
verify_frozen_boundary after_seed_b

for payload in \
  initial_axial_macrolib.xsm \
  initial_axial_track.xsm \
  initial_radial_track.bin \
  initial_snapshots.xsm
do
  cmp "$STAGE/seed_a/$payload" "$STAGE/seed_b/$payload"
done
cmp "$STAGE/seed_a/initial_axial_track.xsm" \
  "$STAGE/inputs/accepted/accepted_axial_track.xsm"
cmp "$STAGE/seed_b/initial_axial_track.xsm" \
  "$STAGE/inputs/accepted/accepted_axial_track.xsm"

mkdir "$STAGE/canonical"
for payload in \
  initial_axial_macrolib.xsm \
  initial_axial_track.xsm \
  initial_radial_track.bin \
  initial_snapshots.xsm
do
  cp -p "$STAGE/seed_a/$payload" "$STAGE/canonical/$payload"
  test ! -L "$STAGE/canonical/$payload"
done
test "$(find "$STAGE/canonical" -type f | wc -l | tr -d ' ')" -eq 4
test -z "$(find "$STAGE/canonical" -type l -print)"

(
  cd "$STAGE"
  for payload in \
    initial_axial_macrolib.xsm \
    initial_axial_track.xsm \
    initial_radial_track.bin \
    initial_snapshots.xsm
  do
    sha256sum "canonical/$payload"
  done > seed_lock.sha256
  test "$(wc -l < seed_lock.sha256 | tr -d ' ')" -eq 4
  sha256sum -c seed_lock.sha256 > statuses/seed_lock_check.log
)

semantic_status=0
"$PYTHON_PATH" "$STAGE/inputs/check_xsm_semantic_identity.py" \
  --require-clean-packed \
  --expected-words "$EXPECTED_MACROLIB_WORDS" \
  --expected-nodes "$EXPECTED_MACROLIB_NODES" \
  --expected-records "$EXPECTED_MACROLIB_RECORDS" \
  --expected-value-bytes "$EXPECTED_MACROLIB_VALUE_BYTES" \
  --expected-canonical-sha256 "$EXPECTED_MACROLIB_CANONICAL" \
  "$STAGE/inputs/accepted/accepted_axial_macrolib.xsm" \
  "$STAGE/canonical/initial_axial_macrolib.xsm" \
  > "$STAGE/results/accepted_axial_macrolib.semantic.json" \
  2> "$STAGE/statuses/accepted_axial_macrolib.semantic.err" || \
  semantic_status=$?
printf '%s\n' "$semantic_status" \
  > "$STAGE/statuses/accepted_axial_macrolib.semantic.status"
test "$semantic_status" -eq 0
test ! -s "$STAGE/statuses/accepted_axial_macrolib.semantic.err"
test -s "$STAGE/results/accepted_axial_macrolib.semantic.json"

{
  printf 'payload\tseed_a_sha256\tseed_b_sha256\tcanonical_sha256\taccepted_reference_sha256\taccepted_control\n'
  for payload in \
    initial_axial_macrolib.xsm \
    initial_axial_track.xsm \
    initial_radial_track.bin \
    initial_snapshots.xsm
  do
    a=$(sha256sum "$STAGE/seed_a/$payload" | awk '{print $1}')
    b=$(sha256sum "$STAGE/seed_b/$payload" | awk '{print $1}')
    canonical=$(sha256sum "$STAGE/canonical/$payload" | awk '{print $1}')
    case $payload in
      initial_axial_macrolib.xsm)
        accepted=$EXPECTED_ACCEPTED_MACROLIB_REFERENCE
        control=full-tree-semantic-bitwise-clean-packed
        ;;
      initial_axial_track.xsm)
        accepted=$EXPECTED_TRACK
        control=raw-byte
        ;;
      *)
        accepted=NA
        control=same-path-a-b-raw-byte
        ;;
    esac
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' \
      "$payload" "$a" "$b" "$canonical" "$accepted" "$control"
  done
} > "$STAGE/results/seed.tsv"

"$PYTHON_PATH" "$STAGE/inputs/check_self_consistent_seed.py" \
  --deck "$STAGE/inputs/self_consistent_seed.x2m" \
  --protocol "$STAGE/inputs/self_consistent_rank_trajectory_protocol.md" \
  --protocol-lock "$STAGE/inputs/self_consistent_rank_trajectory_protocol.sha256" \
  --run-a "$STAGE/seed_a" \
  --run-b "$STAGE/seed_b" \
  --canonical "$STAGE/canonical" \
  --seed-lock "$STAGE/seed_lock.sha256" \
  --accepted-track "$STAGE/inputs/accepted/accepted_axial_track.xsm" \
  --accepted-macrolib "$STAGE/inputs/accepted/accepted_axial_macrolib.xsm" \
  --xsm-semantic-checker "$STAGE/inputs/check_xsm_semantic_identity.py" \
  --macrolib-semantic-report \
    "$STAGE/results/accepted_axial_macrolib.semantic.json" \
  --input-manifest "$STAGE/input_manifest.sha256" \
  --input-manifest-lock "$STAGE/input_manifest_lock.sha256" \
  > "$STAGE/check.log"
cat "$STAGE/check.log"
printf 'SELF-CONSISTENT-SEED\tPASS\n' > "$STAGE/statuses/final_status.tsv"

# Nothing may have changed while the two expensive replicas or final checker
# were running.
verify_frozen_boundary before_publication

(
  cd "$STAGE"
  find . -type l -print | sort > symlink_manifest.txt
  test ! -s symlink_manifest.txt
  echo 'SELF-CONSISTENT SEED SYMLINK AUDIT PASS: 0 symlinks' \
    > symlink_manifest_check.log
  find . -type f ! -name artifact_manifest.sha256 \
    -exec sha256sum {} \; | sort -k2,2 > artifact_manifest.sha256
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
  sha256sum -c artifact_manifest.sha256 >/dev/null
)

if test -e "$FINAL" || test -L "$FINAL"; then
  mv "$FINAL" "$PREVIOUS"
fi
if ! mv "$STAGE" "$FINAL"; then
  if (test -e "$PREVIOUS" || test -L "$PREVIOUS") && \
    ! test -e "$FINAL" && ! test -L "$FINAL"; then
    mv "$PREVIOUS" "$FINAL"
  fi
  exit 2
fi
PUBLISHED=1

# Re-run the independent checker against the published, relocation-stable
# artifact.  Its output remains outside the sealed artifact, so the artifact
# manifest is not changed by this post-publication audit.
postcheck_status=0
"$PYTHON_PATH" "$FINAL/inputs/check_self_consistent_seed.py" \
  --deck "$FINAL/inputs/self_consistent_seed.x2m" \
  --protocol "$FINAL/inputs/self_consistent_rank_trajectory_protocol.md" \
  --protocol-lock "$FINAL/inputs/self_consistent_rank_trajectory_protocol.sha256" \
  --run-a "$FINAL/seed_a" \
  --run-b "$FINAL/seed_b" \
  --canonical "$FINAL/canonical" \
  --seed-lock "$FINAL/seed_lock.sha256" \
  --accepted-track "$FINAL/inputs/accepted/accepted_axial_track.xsm" \
  --accepted-macrolib "$FINAL/inputs/accepted/accepted_axial_macrolib.xsm" \
  --xsm-semantic-checker "$FINAL/inputs/check_xsm_semantic_identity.py" \
  --macrolib-semantic-report \
    "$FINAL/results/accepted_axial_macrolib.semantic.json" \
  --input-manifest "$FINAL/input_manifest.sha256" \
  --input-manifest-lock "$FINAL/input_manifest_lock.sha256" \
  > "$POSTCHECK" 2> "$POSTCHECK_ERR" || postcheck_status=$?
printf '%s\n' "$postcheck_status" > "$POSTCHECK_STATUS"
test "$postcheck_status" -eq 0
test ! -s "$POSTCHECK_ERR"
cat "$POSTCHECK"
(
  cd "$FINAL"
  test ! -s symlink_manifest.txt
  test -z "$(find . -type l -print)"
  test "$(cat input_manifest_lock.sha256)" = \
    "$INPUT_MANIFEST_SHA256  input_manifest.sha256"
  sha256sum -c input_manifest_lock.sha256 >/dev/null
  sha256sum -c input_manifest.sha256 >/dev/null
  sha256sum -c seed_lock.sha256 >/dev/null
  sha256sum -c artifact_manifest.sha256 >/dev/null
)
rm -f "$POSTCHECK" "$POSTCHECK_ERR" "$POSTCHECK_STATUS"
rm -rf "$PREVIOUS"
PUBLISHED=0

echo "SELF-CONSISTENT SEED PUBLISHED: $FINAL"
