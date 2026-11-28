#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
BINDING="$ROOT/validation/level5/self_consistent_rank_trajectory_execution_binding.sha256"
EXPECTED_BINDING=1ec92a243bd7e275c37b9aebb600d2ce0b2862d0e45d8e527989c266b1ce629d
EXPECTED_LEVEL3_INPUT=22b34dd8c6d59cbf7a30c91e4aa169ea22e3eeaa3e229c0d38c73c1c7dfc998d

# This is deliberately the first validation action.  No stage, lock, deck, or
# branch exists until the complete predeclared execution binding has passed.
test "$(sha256sum "$BINDING" | awk '{print $1}')" = "$EXPECTED_BINDING"
test "$(wc -l < "$BINDING" | tr -d ' ')" -eq 63
(
  cd "$ROOT"
  sha256sum -c validation/level5/self_consistent_rank_trajectory_execution_binding.sha256
) >/dev/null

PYTHONDONTWRITEBYTECODE=1
OMP_NUM_THREADS=1
LC_ALL=C
export PYTHONDONTWRITEBYTECODE OMP_NUM_THREADS LC_ALL

PYTHON=${PYTHON:-python3}
PYTHON_PATH=$(command -v "$PYTHON")

ARTIFACTS="$ROOT/validation/artifacts"
FINAL="$ARTIFACTS/level5-self-consistent-rank-trajectory"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
STAGE="$ARTIFACTS/.level5-self-consistent-rank-trajectory-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-self-consistent-rank-trajectory.lock"
PREVIOUS="$ARTIFACTS/.level5-self-consistent-rank-trajectory.previous-$$"
POSTCHECK="$ARTIFACTS/.level5-self-consistent-rank-trajectory-postcheck-${STAMP}-$$"

PROTOCOL="$ROOT/validation/level5/self_consistent_rank_trajectory_protocol.md"
PROTOCOL_LOCK="$ROOT/validation/level5/self_consistent_rank_trajectory_protocol.sha256"
TEMPLATE="$ROOT/validation/level5/self_consistent_rank_trajectory.x2m"
STATIC_CHECKER="$ROOT/validation/level5/check_self_consistent_rank_trajectory.py"
STATIC_TESTS="$ROOT/validation/level5/test_self_consistent_rank_trajectory.py"
RUNTIME_CHECKER="$ROOT/validation/level5/check_self_consistent_rank_trajectory_runtime.py"
RUNTIME_TESTS="$ROOT/validation/level5/test_self_consistent_rank_trajectory_runtime.py"
SEMANTIC_CHECKER="$ROOT/validation/level5/check_xsm_semantic_identity.py"
SEMANTIC_TESTS="$ROOT/validation/level5/test_xsm_semantic_identity.py"
RUNNER="$ROOT/validation/level5/run_self_consistent_rank_trajectory.sh"

EXPECTED_STATIC_CHECKER=9ba6a74c738dfd264cf00d0900d6ecd48e2c952ecf4499fb2035270295e98f44
EXPECTED_STATIC_TESTS=e7af9889705fc4fc5e5b8dfc863dc2b77577cc2de3d54fc46ce6cb73a92a228c
EXPECTED_RUNTIME_CHECKER=b8ab36d32fddfc81c20bd3f62866e689300dc9c81753feaa90228f15081c22e6
EXPECTED_RUNTIME_TESTS=f9b3cfa7e0a154fab04963090d7c9c9fa191780050c6a4207206c9e80458db0f
EXPECTED_SEMANTIC_CHECKER=1f7d6a965193b0756fac9a05ff5306af9a0ce10f508d2a7a00f4f06ea5067afe
EXPECTED_SEMANTIC_TESTS=0e5c6f4e94aca51f589c25a27640cd990fe34f80df0238ced1bc3a8a724676ef
EXPECTED_SEED_CHECKER=d6b412fa93a8494d03d1eb91723430b780ae3db0107ecdf20fc4e6b24f5f732e

SEED="$ARTIFACTS/level5-self-consistent-seed"
SEED_CHECKER_SOURCE="$SEED/inputs/check_self_consistent_seed.py"
DIRECT_MAP="$ARTIFACTS/level5-checkpoint-direct-map"
STATE8="$ARTIFACTS/level5-checkpoint-state8"
STATE9="$ARTIFACTS/level5-checkpoint-state9"
ONLINE_RESPONSE="$ARTIFACTS/level5-rank2-online-response"
LEVEL3="$ARTIFACTS/level3"
REVISION1_FAILURE="$ARTIFACTS/level5-self-consistent-seed-revision1-failure"
REVISION2_FAILURE="$ARTIFACTS/level5-self-consistent-seed-revision2-control-failure"
REVISION5_FAILURE="$ARTIFACTS/level5-self-consistent-rank-trajectory-revision5-compile-failure"
REVISION6_FAILURE="$ARTIFACTS/level5-self-consistent-rank-trajectory-revision6-runtime-checker-failure"

for required in \
  "$BINDING" "$PROTOCOL" "$PROTOCOL_LOCK" "$TEMPLATE" \
  "$STATIC_CHECKER" "$STATIC_TESTS" "$RUNTIME_CHECKER" "$RUNTIME_TESTS" \
  "$SEMANTIC_CHECKER" "$SEMANTIC_TESTS" "$RUNNER" "$SEED_CHECKER_SOURCE"
do
  test -f "$required"
  test ! -L "$required"
  test -s "$required"
done
test -x "$PYTHON_PATH"
test "$(sha256sum "$STATIC_CHECKER" | awk '{print $1}')" = \
  "$EXPECTED_STATIC_CHECKER"
test "$(sha256sum "$STATIC_TESTS" | awk '{print $1}')" = \
  "$EXPECTED_STATIC_TESTS"
test "$(sha256sum "$RUNTIME_CHECKER" | awk '{print $1}')" = \
  "$EXPECTED_RUNTIME_CHECKER"
test "$(sha256sum "$RUNTIME_TESTS" | awk '{print $1}')" = \
  "$EXPECTED_RUNTIME_TESTS"
test "$(sha256sum "$SEMANTIC_CHECKER" | awk '{print $1}')" = \
  "$EXPECTED_SEMANTIC_CHECKER"
test "$(sha256sum "$SEMANTIC_TESTS" | awk '{print $1}')" = \
  "$EXPECTED_SEMANTIC_TESTS"
test "$(sha256sum "$SEED_CHECKER_SOURCE" | awk '{print $1}')" = \
  "$EXPECTED_SEED_CHECKER"

for package in \
  "$SEED" "$DIRECT_MAP" "$STATE8" "$STATE9" "$ONLINE_RESPONSE" \
  "$LEVEL3" "$REVISION1_FAILURE" "$REVISION2_FAILURE" \
  "$REVISION5_FAILURE" "$REVISION6_FAILURE"
do
  test -d "$package"
  test ! -L "$package"
  test -s "$package/input_manifest.sha256"
  test -s "$package/artifact_manifest.sha256"
done
for seed_evidence in input_manifest_lock.sha256 seed_lock.sha256
do
  test -s "$SEED/$seed_evidence"
done

mkdir -p "$ARTIFACTS"
test ! -e "$STAGE"
test ! -L "$STAGE"
test ! -e "$PREVIOUS"
test ! -L "$PREVIOUS"
test ! -e "$POSTCHECK"
test ! -L "$POSTCHECK"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another self-consistent rank trajectory owns $LOCK" >&2
  exit 2
fi

PUBLISHED=0
FAILURE_CLASS=EXPERIMENT-INVALID
cleanup() {
  cleanup_status=$?
  failure_artifact="${STAGE}.post-publish-failed"
  if test "$cleanup_status" -ne 0 && test "$PUBLISHED" -eq 1; then
    if test -e "$FINAL" || test -L "$FINAL"; then
      mv "$FINAL" "$failure_artifact" 2>/dev/null || true
    fi
    if test -e "$PREVIOUS" || test -L "$PREVIOUS"; then
      mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
    fi
  elif test "$cleanup_status" -ne 0 && \
    (test -e "$PREVIOUS" || test -L "$PREVIOUS") && \
    ! test -e "$FINAL" && ! test -L "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  rmdir "$LOCK" 2>/dev/null || true
  if test "$cleanup_status" -ne 0; then
    if test "$PUBLISHED" -eq 1; then
      echo "TRAJECTORY POST-PUBLICATION CHECK FAILED; sealed candidate retained at $failure_artifact" >&2
      echo "POST-PUBLICATION DIAGNOSTICS: $POSTCHECK" >&2
    else
      echo "$FAILURE_CLASS; partial evidence retained at $STAGE" >&2
    fi
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p "$STAGE/inputs/workspace" "$STAGE/statuses" "$STAGE/results"
FROZEN_ROOT="$STAGE/inputs/workspace"
FROZEN_LEVEL5="$FROZEN_ROOT/validation/level5"

copy_relative() (
  copy_source=$1
  copy_root=$2
  copy_relative_path=${copy_source#"$ROOT"/}
  test "$copy_relative_path" != "$copy_source"
  copy_destination="$copy_root/$copy_relative_path"
  mkdir -p "$(dirname -- "$copy_destination")"
  cp -pL "$copy_source" "$copy_destination"
  test -f "$copy_destination"
  test ! -L "$copy_destination"
  test -s "$copy_destination"
)

# Freeze every one of the 63 binding entries without changing its relative
# path.  This lets the copied binding replay from a relocation-stable root.
while read -r binding_digest binding_relative
do
  test -n "$binding_digest"
  test -n "$binding_relative"
  copy_relative "$ROOT/$binding_relative" "$FROZEN_ROOT"
done < "$BINDING"
copy_relative "$BINDING" "$FROZEN_ROOT"

# Freeze all three independent checkers, their no-Dragon test suites, and this
# runner in the same workspace layout used by their source-relative imports.
for current_input in \
  "$STATIC_CHECKER" "$STATIC_TESTS" "$RUNTIME_CHECKER" "$RUNTIME_TESTS" \
  "$SEMANTIC_CHECKER" "$SEMANTIC_TESTS" "$RUNNER"
do
  copy_relative "$current_input" "$FROZEN_ROOT"
done
cp -pL "$SEED_CHECKER_SOURCE" "$FROZEN_LEVEL5/check_self_consistent_seed.py"
test -f "$FROZEN_LEVEL5/check_self_consistent_seed.py"
test ! -L "$FROZEN_LEVEL5/check_self_consistent_seed.py"
test -s "$FROZEN_LEVEL5/check_self_consistent_seed.py"

# Freeze the complete file set read by check_method_contract.py.  Some are
# already among the 63 binding entries; copying them again is byte preserving.
for contract_input in \
  "$ROOT/src/SPOLEAK.f90" \
  "$ROOT/src/SPOT.f" \
  "$ROOT/src/SPOPOD.f90" \
  "$ROOT/src/SPOASM.f" \
  "$ROOT/src/SPOT1P.f90" \
  "$ROOT/src/SPOLEQA.f90" \
  "$ROOT/src/SPOPROJ.f90" \
  "$ROOT/src/SPOGBAL.f90" \
  "$ROOT/src/SPOCOMP.f90" \
  "$ROOT/src/SPOCONV.f90" \
  "$ROOT/src/SPOMESH.f90" \
  "$ROOT/src/SPOPHYS.f90" \
  "$ROOT/src/SPOT_LEAKAGE.f90" \
  "$ROOT/src/FLU2DR.f" \
  "$ROOT"/validation/level*/*.x2m \
  "$ROOT"/data/Spot*.c2m
do
  test -f "$contract_input"
  copy_relative "$contract_input" "$FROZEN_ROOT"
done

FROZEN_BINDING="$FROZEN_LEVEL5/self_consistent_rank_trajectory_execution_binding.sha256"
FROZEN_PROTOCOL="$FROZEN_LEVEL5/self_consistent_rank_trajectory_protocol.md"
FROZEN_PROTOCOL_LOCK="$FROZEN_LEVEL5/self_consistent_rank_trajectory_protocol.sha256"
FROZEN_TEMPLATE="$FROZEN_LEVEL5/self_consistent_rank_trajectory.x2m"
FROZEN_STATIC_CHECKER="$FROZEN_LEVEL5/check_self_consistent_rank_trajectory.py"
FROZEN_STATIC_TESTS="$FROZEN_LEVEL5/test_self_consistent_rank_trajectory.py"
FROZEN_RUNTIME_CHECKER="$FROZEN_LEVEL5/check_self_consistent_rank_trajectory_runtime.py"
FROZEN_RUNTIME_TESTS="$FROZEN_LEVEL5/test_self_consistent_rank_trajectory_runtime.py"
FROZEN_SEMANTIC_TESTS="$FROZEN_LEVEL5/test_xsm_semantic_identity.py"
FROZEN_RUNNER="$FROZEN_LEVEL5/run_self_consistent_rank_trajectory.sh"
FROZEN_REF="$FROZEN_ROOT/data/SpotRefFS.c2m"
FROZEN_PLANE="$FROZEN_ROOT/data/SpotPlaneFS.c2m"
FROZEN_SEED="$FROZEN_ROOT/validation/artifacts/level5-self-consistent-seed"

test "$(sha256sum "$FROZEN_BINDING" | awk '{print $1}')" = "$EXPECTED_BINDING"
test "$(wc -l < "$FROZEN_BINDING" | tr -d ' ')" -eq 63
(
  cd "$FROZEN_ROOT"
  sha256sum -c validation/level5/self_consistent_rank_trajectory_execution_binding.sha256
) > "$STAGE/statuses/frozen_binding_initial.log"

# Derive both arms once, before any input manifest or branch exists.  The
# rank-1 deck is the template itself; cmp -l must report exactly the ASCII
# byte 1 -> 2 and no length or second-site difference.
RANK1_DECK="$FROZEN_LEVEL5/self_consistent_rank_trajectory_rank1.x2m"
RANK2_DECK="$FROZEN_LEVEL5/self_consistent_rank_trajectory_rank2.x2m"
cp -p "$FROZEN_TEMPLATE" "$RANK1_DECK"
sed 's/INTEGER spod_rank := 1 ;/INTEGER spod_rank := 2 ;/' \
  "$FROZEN_TEMPLATE" > "$RANK2_DECK"
cmp "$FROZEN_TEMPLATE" "$RANK1_DECK"
test "$(wc -c < "$RANK1_DECK" | tr -d ' ')" -eq \
  "$(wc -c < "$RANK2_DECK" | tr -d ' ')"
deck_cmp_status=0
cmp -l "$RANK1_DECK" "$RANK2_DECK" \
  > "$STAGE/statuses/deck_byte_diff.txt" || deck_cmp_status=$?
test "$deck_cmp_status" -eq 1
test "$(wc -l < "$STAGE/statuses/deck_byte_diff.txt" | tr -d ' ')" -eq 1
awk 'NF == 3 && $2 == 61 && $3 == 62 { ok=1 } END { exit !ok }' \
  "$STAGE/statuses/deck_byte_diff.txt"

test -z "$(find "$STAGE/inputs" -type l -print)"
test -z "$(find "$STAGE/inputs" -type f -links +1 -print)"
test -z "$(find "$STAGE/inputs" -type f ! -size +0c -print)"

(
  cd "$STAGE"
  find inputs -type f -exec sha256sum {} \; | sort -k2,2 \
    > input_manifest.sha256
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" -eq \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  sha256sum -c input_manifest.sha256 \
    > statuses/input_manifest_initial.log
)
INPUT_MANIFEST_SHA256=$(sha256sum "$STAGE/input_manifest.sha256" | awk '{print $1}')
printf '%s  input_manifest.sha256\n' "$INPUT_MANIFEST_SHA256" \
  > "$STAGE/input_manifest_lock.sha256"
(
  cd "$STAGE"
  sha256sum -c input_manifest_lock.sha256 \
    > statuses/input_manifest_lock_initial.log
)

# All source-only gates pass against frozen copies before branch population.
(
  cd "$FROZEN_ROOT"
  "$PYTHON_PATH" -B validation/check_method_contract.py
) > "$STAGE/statuses/method_contract.log" 2>&1
(
  cd "$FROZEN_LEVEL5"
  "$PYTHON_PATH" -B "$(basename -- "$FROZEN_STATIC_TESTS")"
) > "$STAGE/statuses/static_unit_tests.log" 2>&1
(
  cd "$FROZEN_LEVEL5"
  "$PYTHON_PATH" -B "$(basename -- "$FROZEN_RUNTIME_TESTS")"
) > "$STAGE/statuses/runtime_unit_tests.log" 2>&1
(
  cd "$FROZEN_LEVEL5"
  "$PYTHON_PATH" -B "$(basename -- "$FROZEN_SEMANTIC_TESTS")"
) > "$STAGE/statuses/semantic_unit_tests.log" 2>&1
"$PYTHON_PATH" -B "$FROZEN_STATIC_CHECKER" \
  --static-only \
  --protocol "$FROZEN_PROTOCOL" \
  --protocol-lock "$FROZEN_PROTOCOL_LOCK" \
  --deck "$FROZEN_TEMPLATE" \
  --rank1-deck "$RANK1_DECK" \
  --rank2-deck "$RANK2_DECK" \
  --spot-ref-fs "$FROZEN_REF" \
  --spot-plane-fs "$FROZEN_PLANE" \
  > "$STAGE/statuses/static_check.log"

{
  echo "START_UTC=$STAMP"
  echo "OMP_NUM_THREADS=1"
  echo "PYTHONDONTWRITEBYTECODE=1"
  echo "LC_ALL=C"
  echo "PYTHON_EXECUTED=$PYTHON_PATH"
  echo "EXECUTION_BINDING_SHA256=$EXPECTED_BINDING"
  echo "EXECUTION_BINDING_ENTRIES=63"
  echo "LEVEL3_INPUT_MANIFEST_SHA256=$EXPECTED_LEVEL3_INPUT"
  echo "LEVEL3_INPUT_ENTRIES_LIVE_REPLAY=forbidden-obsolete-absolute-Dragon"
  echo "INPUT_MANIFEST_SHA256=$INPUT_MANIFEST_SHA256"
  echo "DRAGON_SHA256=$(sha256sum "$FROZEN_SEED/inputs/Dragon" | awk '{print $1}')"
  echo "BRANCHES=rank1_a,rank1_b,rank2_a,rank2_b"
  echo "SOLVE_ORDER=rank1_a,rank1_b,rank1_gate,rank2_a,rank2_b,final_gate"
  echo "TRAJECTORY_OUTPUTS_PER_BRANCH=9"
  echo "RADIAL_EIGENVALUE_RESOLVES_PER_BRANCH=0"
  echo "RELAXATION_OR_EMPIRICAL_PARAMETERS=0"
  uname -a | sed 's/^/UNAME=/'
} > "$STAGE/run_environment.txt"

assert_no_links() (
  link_root=$1
  test -z "$(find "$link_root" -type l -print)"
  test -z "$(find "$link_root" -type f -links +1 -print)"
)

create_empty_branch() (
  empty_name=$1
  empty_path="$STAGE/$empty_name"
  test ! -e "$empty_path"
  test ! -L "$empty_path"
  mkdir "$empty_path"
  test -z "$(find "$empty_path" -mindepth 1 -print -quit)"
)

for branch_name in rank1_a rank1_b rank2_a rank2_b
do
  create_empty_branch "$branch_name"
done

prepare_branch() (
  prepare_name=$1
  prepare_rank=$2
  prepare_path="$STAGE/$prepare_name"
  test -d "$prepare_path"
  test -z "$(find "$prepare_path" -mindepth 1 -print -quit)"
  cp -p "$FROZEN_SEED/inputs/Dragon" "$prepare_path/Dragon"
  cp -p "$FROZEN_REF" "$prepare_path/SpotRefFS.c2m"
  cp -p "$FROZEN_PLANE" "$prepare_path/SpotPlaneFS.c2m"
  if test "$prepare_rank" -eq 1; then
    cp -p "$RANK1_DECK" "$prepare_path/self_consistent_rank_trajectory.x2m"
  else
    test "$prepare_rank" -eq 2
    cp -p "$RANK2_DECK" "$prepare_path/self_consistent_rank_trajectory.x2m"
  fi
  for seed_name in \
    initial_axial_macrolib.xsm \
    initial_axial_track.xsm \
    initial_radial_track.bin \
    initial_snapshots.xsm
  do
    cp -p "$FROZEN_SEED/canonical/$seed_name" "$prepare_path/$seed_name"
  done
  test -x "$prepare_path/Dragon"
  assert_no_links "$prepare_path"
  for absent_output in \
    trajectory_trace.xsm \
    state6_complete.xsm \
    state7_axial.xsm \
    state8_pre_return.xsm \
    state8_axial.xsm \
    state9_pre_return.xsm \
    state9_system.xsm \
    state9_axial.xsm \
    state9_complete.xsm \
    seed_after.sha256 run.log run.err run.status
  do
    test ! -e "$prepare_path/$absent_output"
    test ! -L "$prepare_path/$absent_output"
  done
  (
    cd "$prepare_path"
    sha256sum \
      initial_axial_macrolib.xsm \
      initial_axial_track.xsm \
      initial_radial_track.bin \
      initial_snapshots.xsm > seed_before.sha256
    sha256sum -c seed_before.sha256 >/dev/null
    sha256sum \
      Dragon SpotPlaneFS.c2m SpotRefFS.c2m \
      self_consistent_rank_trajectory.x2m \
      initial_axial_macrolib.xsm initial_axial_track.xsm \
      initial_radial_track.bin initial_snapshots.xsm \
      seed_before.sha256 | sort -k2,2
  ) > "$STAGE/statuses/${prepare_name}_runtime_inputs.sha256"
)

prepare_branch rank1_a 1
prepare_branch rank1_b 1
prepare_branch rank2_a 2
prepare_branch rank2_b 2

# Branch-local input names and hashes are identical within each replicated
# rank, while every regular file has its own inode (copies, never hardlinks).
cmp "$STAGE/statuses/rank1_a_runtime_inputs.sha256" \
  "$STAGE/statuses/rank1_b_runtime_inputs.sha256"
cmp "$STAGE/statuses/rank2_a_runtime_inputs.sha256" \
  "$STAGE/statuses/rank2_b_runtime_inputs.sha256"
{
  for branch_name in rank1_a rank1_b rank2_a rank2_b
  do
    for branch_input in \
      Dragon SpotPlaneFS.c2m SpotRefFS.c2m \
      self_consistent_rank_trajectory.x2m \
      initial_axial_macrolib.xsm initial_axial_track.xsm \
      initial_radial_track.bin initial_snapshots.xsm seed_before.sha256
    do
      printf '%s\t%s\n' \
        "$(stat -f '%d:%i' "$STAGE/$branch_name/$branch_input")" \
        "$branch_name/$branch_input"
    done
  done
} > "$STAGE/statuses/branch_input_inodes.tsv"
test "$(cut -f1 "$STAGE/statuses/branch_input_inodes.tsv" | sort -u | wc -l | tr -d ' ')" -eq 36

(
  cd "$STAGE"
  sha256sum statuses/rank1_a_runtime_inputs.sha256 \
    statuses/rank1_b_runtime_inputs.sha256 \
    statuses/rank2_a_runtime_inputs.sha256 \
    statuses/rank2_b_runtime_inputs.sha256 \
    > branch_input_manifest_lock.sha256
  sha256sum -c branch_input_manifest_lock.sha256 \
    > statuses/branch_input_manifest_lock_initial.log
)

verify_branch_inputs() (
  verify_name=$1
  verify_path="$STAGE/$verify_name"
  (
    cd "$verify_path"
    sha256sum -c "$STAGE/statuses/${verify_name}_runtime_inputs.sha256"
    sha256sum -c seed_before.sha256
  ) > "$STAGE/statuses/${verify_name}_runtime_inputs_check.log"
  assert_no_links "$verify_path"
)

verify_branch_seed() (
  seed_name=$1
  seed_path="$STAGE/$seed_name"
  (
    cd "$seed_path"
    sha256sum -c seed_before.sha256
    if test -f seed_after.sha256; then
      sha256sum -c seed_after.sha256
      cmp seed_before.sha256 seed_after.sha256
    fi
  ) > "$STAGE/statuses/${seed_name}_seed_check.log"
  while read -r expected_seed_digest expected_seed_path
  do
    expected_seed_name=${expected_seed_path#canonical/}
    test "$(sha256sum "$seed_path/$expected_seed_name" | awk '{print $1}')" = \
      "$expected_seed_digest"
  done < "$FROZEN_SEED/seed_lock.sha256"
)

verify_all_branch_inputs() {
  for verify_all_name in rank1_a rank1_b rank2_a rank2_b
  do
    verify_branch_inputs "$verify_all_name"
    verify_branch_seed "$verify_all_name"
  done
}

replay_package() (
  replay_label=$1
  replay_path=$2
  replay_phase=$3
  (
    cd "$replay_path"
    sha256sum -c input_manifest.sha256
    sha256sum -c artifact_manifest.sha256
  ) > "$STAGE/statuses/${replay_phase}_${replay_label}_manifests.log"
)

replay_seed_package() (
  seed_phase=$1
  (
    cd "$SEED"
    sha256sum -c input_manifest_lock.sha256
    sha256sum -c input_manifest.sha256
    sha256sum -c seed_lock.sha256
    sha256sum -c artifact_manifest.sha256
  ) > "$STAGE/statuses/${seed_phase}_seed_manifests.log"
)

replay_level3_provenance() (
  level3_phase=$1
  # This historical input manifest contains the obsolete absolute executable
  # ${SPOT_ROOT}/src/Dragon.  Its file digest is provenance only; resolving
  # its entries against today's workspace is explicitly forbidden.
  test "$(sha256sum "$LEVEL3/input_manifest.sha256" | awk '{print $1}')" = \
    "$EXPECTED_LEVEL3_INPUT"
  (
    cd "$LEVEL3"
    sha256sum -c artifact_manifest.sha256
  ) > "$STAGE/statuses/${level3_phase}_level3_artifact.log"
)

verify_frozen_boundary() (
  boundary_phase=$1
  test "$(sha256sum "$BINDING" | awk '{print $1}')" = "$EXPECTED_BINDING"
  (
    cd "$ROOT"
    sha256sum -c validation/level5/self_consistent_rank_trajectory_execution_binding.sha256
  ) > "$STAGE/statuses/${boundary_phase}_live_binding.log"
  (
    cd "$FROZEN_ROOT"
    sha256sum -c validation/level5/self_consistent_rank_trajectory_execution_binding.sha256
  ) > "$STAGE/statuses/${boundary_phase}_frozen_binding.log"
  (
    cd "$STAGE"
    test "$(cat input_manifest_lock.sha256)" = \
      "$INPUT_MANIFEST_SHA256  input_manifest.sha256"
    sha256sum -c input_manifest_lock.sha256
    sha256sum -c input_manifest.sha256
    sha256sum -c branch_input_manifest_lock.sha256
  ) > "$STAGE/statuses/${boundary_phase}_stage_manifests.log"
  replay_seed_package "$boundary_phase"
  replay_package direct_map "$DIRECT_MAP" "$boundary_phase"
  replay_package state8 "$STATE8" "$boundary_phase"
  replay_package state9 "$STATE9" "$boundary_phase"
  replay_package online_response "$ONLINE_RESPONSE" "$boundary_phase"
  replay_package revision1_failure "$REVISION1_FAILURE" "$boundary_phase"
  replay_package revision2_failure "$REVISION2_FAILURE" "$boundary_phase"
  replay_package revision5_failure "$REVISION5_FAILURE" "$boundary_phase"
  replay_package revision6_failure "$REVISION6_FAILURE" "$boundary_phase"
  replay_level3_provenance "$boundary_phase"
  verify_all_branch_inputs
  assert_no_links "$STAGE"
)

run_branch() {
  run_name=$1
  run_path="$STAGE/$run_name"
  verify_branch_inputs "$run_name"
  verify_branch_seed "$run_name"
  run_status=0
  (
    cd "$run_path"
    ./Dragon < self_consistent_rank_trajectory.x2m \
      > run.log 2> run.err
  ) || run_status=$?
  printf '%s\n' "$run_status" > "$run_path/run.status"
  test "$run_status" -eq 0
  test ! -s "$run_path/run.err"
  grep -Fq 'LEVEL5-TRAJECTORY-WINDOW-COMPLETE' "$run_path/run.log"
  grep -Fq 'normal end of execution for dragon 5' "$run_path/run.log"
  for run_output in \
    trajectory_trace.xsm \
    state6_complete.xsm \
    state7_axial.xsm \
    state8_pre_return.xsm \
    state8_axial.xsm \
    state9_pre_return.xsm \
    state9_system.xsm \
    state9_axial.xsm \
    state9_complete.xsm
  do
    test -f "$run_path/$run_output"
    test ! -L "$run_path/$run_output"
    test -s "$run_path/$run_output"
  done
  (
    cd "$run_path"
    sha256sum \
      initial_axial_macrolib.xsm \
      initial_axial_track.xsm \
      initial_radial_track.bin \
      initial_snapshots.xsm > seed_after.sha256
    sha256sum -c seed_after.sha256 >/dev/null
    cmp seed_before.sha256 seed_after.sha256
  )
  verify_branch_inputs "$run_name"
  verify_branch_seed "$run_name"
  assert_no_links "$run_path"
}

runtime_check_rank1() {
  "$PYTHON_PATH" -B "$FROZEN_RUNTIME_CHECKER" \
    --stage rank1 \
    --protocol "$FROZEN_PROTOCOL" \
    --protocol-lock "$FROZEN_PROTOCOL_LOCK" \
    --deck "$FROZEN_TEMPLATE" \
    --rank1-deck "$RANK1_DECK" \
    --rank2-deck "$RANK2_DECK" \
    --spot-ref-fs "$FROZEN_REF" \
    --spot-plane-fs "$FROZEN_PLANE" \
    --binding "$FROZEN_BINDING" \
    --binding-root "$FROZEN_ROOT" \
    --input-manifest "$STAGE/input_manifest.sha256" \
    --input-manifest-lock "$STAGE/input_manifest_lock.sha256" \
    --rank1-a "$STAGE/rank1_a" \
    --rank1-b "$STAGE/rank1_b"
}

runtime_check_final() {
  final_root=$1
  final_output=$2
  final_error=$3
  "$PYTHON_PATH" -B \
    "$final_root/inputs/workspace/validation/level5/check_self_consistent_rank_trajectory_runtime.py" \
    --stage final \
    --protocol "$final_root/inputs/workspace/validation/level5/self_consistent_rank_trajectory_protocol.md" \
    --protocol-lock "$final_root/inputs/workspace/validation/level5/self_consistent_rank_trajectory_protocol.sha256" \
    --deck "$final_root/inputs/workspace/validation/level5/self_consistent_rank_trajectory.x2m" \
    --rank1-deck "$final_root/inputs/workspace/validation/level5/self_consistent_rank_trajectory_rank1.x2m" \
    --rank2-deck "$final_root/inputs/workspace/validation/level5/self_consistent_rank_trajectory_rank2.x2m" \
    --spot-ref-fs "$final_root/inputs/workspace/data/SpotRefFS.c2m" \
    --spot-plane-fs "$final_root/inputs/workspace/data/SpotPlaneFS.c2m" \
    --binding "$final_root/inputs/workspace/validation/level5/self_consistent_rank_trajectory_execution_binding.sha256" \
    --binding-root "$final_root/inputs/workspace" \
    --input-manifest "$final_root/input_manifest.sha256" \
    --input-manifest-lock "$final_root/input_manifest_lock.sha256" \
    --rank1-a "$final_root/rank1_a" \
    --rank1-b "$final_root/rank1_b" \
    --rank2-a "$final_root/rank2_a" \
    --rank2-b "$final_root/rank2_b" \
    > "$final_output" 2> "$final_error"
}

# All four complete branch input sets now exist.  Rank 2 cannot consume any
# rank-1 product, and it is not executed unless the independent rank-1 gate
# passes first.
verify_all_branch_inputs
verify_frozen_boundary before_rank1_a
run_branch rank1_a
verify_frozen_boundary after_rank1_a
verify_frozen_boundary before_rank1_b
run_branch rank1_b
verify_frozen_boundary after_rank1_b

for rank1_output in \
  trajectory_trace.xsm \
  state6_complete.xsm \
  state7_axial.xsm \
  state8_pre_return.xsm \
  state8_axial.xsm \
  state9_pre_return.xsm \
  state9_system.xsm \
  state9_axial.xsm \
  state9_complete.xsm
do
  cmp "$STAGE/rank1_a/$rank1_output" "$STAGE/rank1_b/$rank1_output"
done
rank1_check_status=0
runtime_check_rank1 > "$STAGE/results/rank1_check.json" \
  2> "$STAGE/statuses/rank1_check.err" || rank1_check_status=$?
printf '%s\n' "$rank1_check_status" > "$STAGE/statuses/rank1_check.status"
test "$rank1_check_status" -eq 0
test ! -s "$STAGE/statuses/rank1_check.err"
test -s "$STAGE/results/rank1_check.json"
printf 'RANK1-CONTROL\tPASS\n' > "$STAGE/statuses/rank1_status.tsv"
verify_frozen_boundary after_rank1_gate

verify_frozen_boundary before_rank2_a
FAILURE_CLASS=RANK2-NONADMISSIBLE
run_branch rank2_a
FAILURE_CLASS=EXPERIMENT-INVALID
verify_frozen_boundary after_rank2_a
verify_frozen_boundary before_rank2_b
FAILURE_CLASS=RANK2-NONADMISSIBLE
run_branch rank2_b
FAILURE_CLASS=EXPERIMENT-INVALID
verify_frozen_boundary after_rank2_b

FAILURE_CLASS=RANK2-NONADMISSIBLE
for rank2_output in \
  trajectory_trace.xsm \
  state6_complete.xsm \
  state7_axial.xsm \
  state8_pre_return.xsm \
  state8_axial.xsm \
  state9_pre_return.xsm \
  state9_system.xsm \
  state9_axial.xsm \
  state9_complete.xsm
do
  cmp "$STAGE/rank2_a/$rank2_output" "$STAGE/rank2_b/$rank2_output"
done
final_check_status=0
runtime_check_final "$STAGE" "$STAGE/check.log" \
  "$STAGE/statuses/final_check.err" || final_check_status=$?
printf '%s\n' "$final_check_status" > "$STAGE/statuses/final_check.status"
test "$final_check_status" -eq 0
test ! -s "$STAGE/statuses/final_check.err"
test -s "$STAGE/check.log"
FAILURE_CLASS=EXPERIMENT-INVALID
printf 'SELF-CONSISTENT-RANK-TRAJECTORY\tPASS\n' \
  > "$STAGE/statuses/final_status.tsv"
verify_frozen_boundary before_publication

(
  cd "$STAGE"
  find . -type l -print | sort > symlink_manifest.txt
  test ! -s symlink_manifest.txt
  find . -type f -links +1 -print | sort > hardlink_manifest.txt
  test ! -s hardlink_manifest.txt
  printf 'SELF-CONSISTENT RANK TRAJECTORY SYMLINK AUDIT PASS: 0 symlinks\n' \
    > symlink_manifest_check.log
  printf 'SELF-CONSISTENT RANK TRAJECTORY HARDLINK AUDIT PASS: 0 hardlinks\n' \
    > hardlink_manifest_check.log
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

# Post-publication outputs remain outside the sealed artifact.  A failure
# quarantines the new candidate and restores the previous published seal.
mkdir "$POSTCHECK"
test "$(sha256sum "$BINDING" | awk '{print $1}')" = "$EXPECTED_BINDING"
(
  cd "$ROOT"
  sha256sum -c validation/level5/self_consistent_rank_trajectory_execution_binding.sha256
) > "$POSTCHECK/live_binding.log"
(
  cd "$SEED"
  sha256sum -c input_manifest_lock.sha256
  sha256sum -c input_manifest.sha256
  sha256sum -c seed_lock.sha256
  sha256sum -c artifact_manifest.sha256
) > "$POSTCHECK/seed_manifests.log"
for postcheck_specification in \
  "direct_map:$DIRECT_MAP" \
  "state8:$STATE8" \
  "state9:$STATE9" \
  "online_response:$ONLINE_RESPONSE" \
  "revision1_failure:$REVISION1_FAILURE" \
  "revision2_failure:$REVISION2_FAILURE" \
  "revision5_failure:$REVISION5_FAILURE" \
  "revision6_failure:$REVISION6_FAILURE"
do
  postcheck_label=${postcheck_specification%%:*}
  postcheck_package=${postcheck_specification#*:}
  (
    cd "$postcheck_package"
    sha256sum -c input_manifest.sha256
    sha256sum -c artifact_manifest.sha256
  ) > "$POSTCHECK/${postcheck_label}_manifests.log"
done
test "$(sha256sum "$LEVEL3/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_LEVEL3_INPUT"
(
  cd "$LEVEL3"
  sha256sum -c artifact_manifest.sha256
) > "$POSTCHECK/level3_artifact.log"
postcheck_status=0
runtime_check_final "$FINAL" "$POSTCHECK/final_check.json" \
  "$POSTCHECK/final_check.err" || postcheck_status=$?
printf '%s\n' "$postcheck_status" > "$POSTCHECK/final_check.status"
test "$postcheck_status" -eq 0
test ! -s "$POSTCHECK/final_check.err"
cmp "$FINAL/check.log" "$POSTCHECK/final_check.json"
"$PYTHON_PATH" -B \
  "$FINAL/inputs/workspace/validation/level5/check_self_consistent_rank_trajectory.py" \
  --static-only \
  --protocol "$FINAL/inputs/workspace/validation/level5/self_consistent_rank_trajectory_protocol.md" \
  --protocol-lock "$FINAL/inputs/workspace/validation/level5/self_consistent_rank_trajectory_protocol.sha256" \
  --deck "$FINAL/inputs/workspace/validation/level5/self_consistent_rank_trajectory.x2m" \
  --rank1-deck "$FINAL/inputs/workspace/validation/level5/self_consistent_rank_trajectory_rank1.x2m" \
  --rank2-deck "$FINAL/inputs/workspace/validation/level5/self_consistent_rank_trajectory_rank2.x2m" \
  --spot-ref-fs "$FINAL/inputs/workspace/data/SpotRefFS.c2m" \
  --spot-plane-fs "$FINAL/inputs/workspace/data/SpotPlaneFS.c2m" \
  > "$POSTCHECK/static_check.log" 2> "$POSTCHECK/static_check.err"
test ! -s "$POSTCHECK/static_check.err"
cmp "$FINAL/statuses/static_check.log" "$POSTCHECK/static_check.log"
(
  cd "$FINAL"
  test ! -s symlink_manifest.txt
  test ! -s hardlink_manifest.txt
  test -z "$(find . -type l -print)"
  test -z "$(find . -type f -links +1 -print)"
  sha256sum -c input_manifest_lock.sha256 >/dev/null
  sha256sum -c input_manifest.sha256 >/dev/null
  sha256sum -c branch_input_manifest_lock.sha256 >/dev/null
  sha256sum -c artifact_manifest.sha256 >/dev/null
)

rm -rf "$POSTCHECK"
rm -rf "$PREVIOUS"
PUBLISHED=0

echo "SELF-CONSISTENT RANK TRAJECTORY PUBLISHED: $FINAL"
