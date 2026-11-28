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
FC_PATH=$(command -v "$FC")

ARTIFACTS="$ROOT/validation/artifacts"
REV7="$ARTIFACTS/level5-self-consistent-rank-trajectory-revision7-runtime-checker-failure"
GANLIB="$ARTIFACTS/level5-raw-xsm-feedback"
SEED="$ARTIFACTS/level5-self-consistent-seed"
LEVEL3="$ARTIFACTS/level3"
DIRECT_MAP="$ARTIFACTS/level5-checkpoint-direct-map"
STATE8="$ARTIFACTS/level5-checkpoint-state8"
STATE9="$ARTIFACTS/level5-checkpoint-state9"
ONLINE_RESPONSE="$ARTIFACTS/level5-rank2-online-response"
REVISION1_FAILURE="$ARTIFACTS/level5-self-consistent-seed-revision1-failure"
REVISION2_FAILURE="$ARTIFACTS/level5-self-consistent-seed-revision2-control-failure"
REVISION5_FAILURE="$ARTIFACTS/level5-self-consistent-rank-trajectory-revision5-compile-failure"
REVISION6_FAILURE="$ARTIFACTS/level5-self-consistent-rank-trajectory-revision6-runtime-checker-failure"
FINAL="$ARTIFACTS/level5-self-consistent-rank-trajectory"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
STAGE="$ARTIFACTS/.level5-self-consistent-rank-trajectory-revision8-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-self-consistent-rank-trajectory.lock"
POSTCHECK="$ARTIFACTS/.level5-self-consistent-rank-trajectory-revision8-postcheck-${STAMP}-$$"

LEVEL5="$ROOT/validation/level5"
SYMLINK_CHECKER="$ROOT/validation/check_symlink_manifest.py"
BINDING="$LEVEL5/self_consistent_rank_trajectory_execution_binding.sha256"
PROTOCOL="$LEVEL5/self_consistent_rank_trajectory_protocol.md"
PROTOCOL_LOCK="$LEVEL5/self_consistent_rank_trajectory_protocol.sha256"
DECK="$LEVEL5/self_consistent_rank_trajectory.x2m"
STATIC_CHECKER="$LEVEL5/check_self_consistent_rank_trajectory.py"
STATIC_TESTS="$LEVEL5/test_self_consistent_rank_trajectory.py"
RUNTIME_CHECKER="$LEVEL5/check_self_consistent_rank_trajectory_runtime.py"
RUNTIME_TESTS="$LEVEL5/test_self_consistent_rank_trajectory_runtime.py"
SEED_CHECKER="$LEVEL5/check_self_consistent_seed.py"
SEMANTIC_CHECKER="$LEVEL5/check_xsm_semantic_identity.py"
SEMANTIC_TESTS="$LEVEL5/test_xsm_semantic_identity.py"
RAW_CHECKER="$LEVEL5/check_raw_xsm_trajectory.py"
RAW_TESTS="$LEVEL5/test_raw_xsm_trajectory.py"
RAW_SOURCE="$LEVEL5/raw_xsm_trajectory.f90"
RUNNER="$LEVEL5/replay_self_consistent_rank_trajectory_revision8.sh"
RUNNER_LOCK="$LEVEL5/replay_self_consistent_rank_trajectory_revision8.sha256"
GANLIB_LIBRARY="$GANLIB/inputs/libGanlib.a"
GANLIB_MODULES="$GANLIB/inputs/ganlib_modules"

EXPECTED_BINDING=236d58eddf3dc668837b7b91c9db62ccd342867032c6380d2cd9c9a6117f0ca4
EXPECTED_PROTOCOL=56700d272847cc784a07213c234d0bf94d8eae8ae48105862a712786b87e27df
EXPECTED_PROTOCOL_LOCK=dccfcb49e2a9694730d4b859d04602f966034e01bdfad451f3c026923a48fdc5
EXPECTED_DECK=edf9800ef832a160cf50d689e26193f2b5d3bd8fd0d88ba8337667a9aa410384
EXPECTED_STATIC_CHECKER=22cbede88c17598314521963b9a3ab2b12af4f5b13988adeec947dcb156d54b6
EXPECTED_STATIC_TESTS=e7af9889705fc4fc5e5b8dfc863dc2b77577cc2de3d54fc46ce6cb73a92a228c
EXPECTED_RUNTIME_CHECKER=3186568adfb992bbe669ac35012ef8dcd83a1a46c35992ee2ffa5361b0594234
EXPECTED_RUNTIME_TESTS=5a54f87f2ab8a42515a0ecdf2855b07e44ebe16751b28e8cf027458ef56d9a88
EXPECTED_SEED_CHECKER=d6b412fa93a8494d03d1eb91723430b780ae3db0107ecdf20fc4e6b24f5f732e
EXPECTED_SEMANTIC_CHECKER=1f7d6a965193b0756fac9a05ff5306af9a0ce10f508d2a7a00f4f06ea5067afe
EXPECTED_SEMANTIC_TESTS=0e5c6f4e94aca51f589c25a27640cd990fe34f80df0238ced1bc3a8a724676ef
EXPECTED_RAW_CHECKER=9c866882498d131731024ed96b356199d77c779f958eaf1ff290738b990686a7
EXPECTED_RAW_TESTS=bf0c967451efde80d4dbcb781b9e714ccbce4b5f5d0376376e6e967ecbda6be0
EXPECTED_RAW_SOURCE=90190406adfc46abb4333e35f3097cbaabdc15ae23bd9999d7ef47cc19594f94
EXPECTED_GANLIB=18f2eeb58e7d3c483ab513d6283c5b93a57fcc6e9a9505fca0948653ce84fabb
EXPECTED_GANLIB_INPUT=cc7f0c1175a35145fd8396060a5ba4a24fdfa3411e341f00325428581e3c1d25
EXPECTED_GANLIB_ARTIFACT=ca10044d3b843a78d93ffc66160be16ab0dd2a2a0961ed960b7b682f719006a5
EXPECTED_REV7_INPUT=1d42926cd71b57fdaa5c42327b815b001b9694250e78c7a8ca1357ec5a486b67
EXPECTED_REV7_ARTIFACT=94487d9f2482313d0497b312b962c8439223b0cfab850cb92d14b4715643fdf4
EXPECTED_LEVEL3_INPUT=22b34dd8c6d59cbf7a30c91e4aa169ea22e3eeaa3e229c0d38c73c1c7dfc998d
EXPECTED_SYMLINK_CHECKER=230c528e6fcac053c0600c0db24bb5ba4857ab6cf0c4d1372d46ab3835f1e9f2

for required in \
  "$BINDING" "$PROTOCOL" "$PROTOCOL_LOCK" "$DECK" "$SYMLINK_CHECKER" \
  "$STATIC_CHECKER" "$STATIC_TESTS" "$RUNTIME_CHECKER" "$RUNTIME_TESTS" \
  "$SEED_CHECKER" "$SEMANTIC_CHECKER" "$SEMANTIC_TESTS" \
  "$RAW_CHECKER" "$RAW_TESTS" "$RAW_SOURCE" "$RUNNER" "$RUNNER_LOCK" \
  "$GANLIB_LIBRARY" "$REV7/input_manifest.sha256" \
  "$REV7/artifact_manifest.sha256" "$REV7/failure_record.txt"
do
  test -f "$required"
  test ! -L "$required"
  test -s "$required"
done
test -x "$PYTHON_PATH"
test -x "$FC_PATH"
test -d "$GANLIB_MODULES"
test ! -L "$GANLIB_MODULES"
test -f "$GANLIB_MODULES/ganlib.mod"
test "$(find "$GANLIB_MODULES" -type f -name '*.mod' | wc -l | tr -d ' ')" -eq 8
test -z "$(find "$GANLIB_MODULES" -type l -print)"
for package in \
  "$SEED" "$LEVEL3" "$DIRECT_MAP" "$STATE8" "$STATE9" \
  "$ONLINE_RESPONSE" "$REVISION1_FAILURE" "$REVISION2_FAILURE" \
  "$REVISION5_FAILURE" "$REVISION6_FAILURE" "$REV7" "$GANLIB"
do
  test -d "$package"
  test ! -L "$package"
  test -s "$package/artifact_manifest.sha256"
done

check_hash() {
  test "$(sha256sum "$1" | awk '{print $1}')" = "$2"
}

check_hash "$BINDING" "$EXPECTED_BINDING"
check_hash "$PROTOCOL" "$EXPECTED_PROTOCOL"
check_hash "$PROTOCOL_LOCK" "$EXPECTED_PROTOCOL_LOCK"
check_hash "$DECK" "$EXPECTED_DECK"
check_hash "$STATIC_CHECKER" "$EXPECTED_STATIC_CHECKER"
check_hash "$STATIC_TESTS" "$EXPECTED_STATIC_TESTS"
check_hash "$RUNTIME_CHECKER" "$EXPECTED_RUNTIME_CHECKER"
check_hash "$RUNTIME_TESTS" "$EXPECTED_RUNTIME_TESTS"
check_hash "$SEED_CHECKER" "$EXPECTED_SEED_CHECKER"
check_hash "$SEMANTIC_CHECKER" "$EXPECTED_SEMANTIC_CHECKER"
check_hash "$SEMANTIC_TESTS" "$EXPECTED_SEMANTIC_TESTS"
check_hash "$RAW_CHECKER" "$EXPECTED_RAW_CHECKER"
check_hash "$RAW_TESTS" "$EXPECTED_RAW_TESTS"
check_hash "$RAW_SOURCE" "$EXPECTED_RAW_SOURCE"
check_hash "$GANLIB_LIBRARY" "$EXPECTED_GANLIB"
check_hash "$GANLIB/input_manifest.sha256" "$EXPECTED_GANLIB_INPUT"
check_hash "$GANLIB/artifact_manifest.sha256" "$EXPECTED_GANLIB_ARTIFACT"
check_hash "$REV7/input_manifest.sha256" "$EXPECTED_REV7_INPUT"
check_hash "$REV7/artifact_manifest.sha256" "$EXPECTED_REV7_ARTIFACT"
check_hash "$SYMLINK_CHECKER" "$EXPECTED_SYMLINK_CHECKER"
test "$(wc -l < "$BINDING" | tr -d ' ')" -eq 65
test "$(cat "$RUNNER_LOCK")" = \
  "$(sha256sum "$RUNNER" | awk '{print $1}')  validation/level5/replay_self_consistent_rank_trajectory_revision8.sh"
(
  cd "$ROOT"
  sha256sum -c validation/level5/replay_self_consistent_rank_trajectory_revision8.sha256
) >/dev/null

(
  cd "$ROOT"
  sha256sum -c validation/level5/self_consistent_rank_trajectory_execution_binding.sha256
) >/dev/null
(
  cd "$REV7"
  sha256sum -c input_manifest_lock.sha256
  sha256sum -c input_manifest.sha256
  sha256sum -c artifact_manifest.sha256
) >/dev/null
(
  cd "$GANLIB"
  sha256sum -c input_manifest.sha256
  sha256sum -c artifact_manifest.sha256
) >/dev/null
test -z "$(find "$REV7" -type l -print)"
test -z "$(find "$REV7" -type f -links +1 -print)"

mkdir -p "$ARTIFACTS"
test ! -e "$STAGE"
test ! -L "$STAGE"
test ! -e "$POSTCHECK"
test ! -L "$POSTCHECK"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another revision-8 evidence replay owns $LOCK" >&2
  exit 2
fi

PUBLISHED=0
cleanup() {
  status=$?
  cleanup_failure=0
  if test "$status" -ne 0; then
    if test "$PUBLISHED" -eq 1 && test -e "$FINAL"; then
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
    echo "REVISION-8 EVIDENCE REPLAY FAILED; evidence retained at $STAGE" >&2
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

# The solve runner and this evidence replayer share the one publication lock
# because they target the same FINAL path.  Check the target only after lock
# ownership is established.
test ! -e "$FINAL"
test ! -L "$FINAL"

mkdir -p \
  "$STAGE/inputs/workspace" \
  "$STAGE/inputs/tools/ganlib_modules" \
  "$STAGE/inputs/upstream/revision7" \
  "$STAGE/inputs/upstream/ganlib" \
  "$STAGE/statuses" "$STAGE/results"
FROZEN_ROOT="$STAGE/inputs/workspace"
FROZEN_LEVEL5="$FROZEN_ROOT/validation/level5"

replay_standard_package() (
  replay_label=$1
  replay_path=$2
  replay_phase=$3
  replay_output=$4
  (
    cd "$replay_path"
    if test -f input_manifest_lock.sha256; then
      sha256sum -c input_manifest_lock.sha256
    fi
    sha256sum -c input_manifest.sha256
    sha256sum -c artifact_manifest.sha256
    test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq \
      "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
    test -z "$(find . -type f -links +1 -print)"
    if test -f symlink_manifest.txt; then
      "$PYTHON_PATH" -B "$SYMLINK_CHECKER" \
        "$replay_path" "$replay_path/symlink_manifest.txt"
    else
      test -z "$(find . -type l -print)"
    fi
  ) > "$replay_output/${replay_phase}_${replay_label}_manifests.log"
)

replay_seed_package() (
  replay_phase=$1
  replay_output=$2
  (
    cd "$SEED"
    sha256sum -c input_manifest_lock.sha256
    sha256sum -c input_manifest.sha256
    sha256sum -c seed_lock.sha256
    sha256sum -c artifact_manifest.sha256
    test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq \
      "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
    test -z "$(find . -type f -links +1 -print)"
    "$PYTHON_PATH" -B "$SYMLINK_CHECKER" \
      "$SEED" "$SEED/symlink_manifest.txt"
  ) > "$replay_output/${replay_phase}_seed_manifests.log"
)

replay_level3_package() (
  replay_phase=$1
  replay_output=$2
  check_hash "$LEVEL3/input_manifest.sha256" "$EXPECTED_LEVEL3_INPUT"
  (
    cd "$LEVEL3"
    sha256sum -c artifact_manifest.sha256
    test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq \
      "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
    test -z "$(find . -type f -links +1 -print)"
    "$PYTHON_PATH" -B "$SYMLINK_CHECKER" \
      "$LEVEL3" "$LEVEL3/symlink_manifest.txt"
  ) > "$replay_output/${replay_phase}_level3_artifact.log"
)

replay_all_parents() {
  replay_phase=$1
  replay_output=$2
  check_hash "$SYMLINK_CHECKER" "$EXPECTED_SYMLINK_CHECKER"
  replay_seed_package "$replay_phase" "$replay_output"
  replay_level3_package "$replay_phase" "$replay_output"
  replay_standard_package direct_map "$DIRECT_MAP" "$replay_phase" "$replay_output"
  replay_standard_package state8 "$STATE8" "$replay_phase" "$replay_output"
  replay_standard_package state9 "$STATE9" "$replay_phase" "$replay_output"
  replay_standard_package online_response "$ONLINE_RESPONSE" "$replay_phase" "$replay_output"
  replay_standard_package revision1_failure "$REVISION1_FAILURE" "$replay_phase" "$replay_output"
  replay_standard_package revision2_failure "$REVISION2_FAILURE" "$replay_phase" "$replay_output"
  replay_standard_package revision5_failure "$REVISION5_FAILURE" "$replay_phase" "$replay_output"
  replay_standard_package revision6_failure "$REVISION6_FAILURE" "$replay_phase" "$replay_output"
  replay_standard_package revision7_failure "$REV7" "$replay_phase" "$replay_output"
  replay_standard_package ganlib "$GANLIB" "$replay_phase" "$replay_output"
}

copy_relative() (
  source_path=$1
  destination_root=$2
  relative_path=${source_path#"$ROOT"/}
  test "$relative_path" != "$source_path"
  destination_path="$destination_root/$relative_path"
  mkdir -p "$(dirname -- "$destination_path")"
  cp -p "$source_path" "$destination_path"
  test -f "$destination_path"
  test ! -L "$destination_path"
  test -s "$destination_path"
)

while read -r digest relative
do
  test -n "$digest"
  test -n "$relative"
  copy_relative "$ROOT/$relative" "$FROZEN_ROOT"
done < "$BINDING"
copy_relative "$BINDING" "$FROZEN_ROOT"

for current in \
  "$SYMLINK_CHECKER" \
  "$STATIC_CHECKER" "$STATIC_TESTS" "$RUNTIME_CHECKER" "$RUNTIME_TESTS" \
  "$SEED_CHECKER" "$SEMANTIC_CHECKER" "$SEMANTIC_TESTS" \
  "$RAW_CHECKER" "$RAW_TESTS" "$RAW_SOURCE" "$RUNNER" "$RUNNER_LOCK"
do
  copy_relative "$current" "$FROZEN_ROOT"
done

# Freeze the complete file set scanned by check_method_contract.py.  The
# execution binding already covers the trajectory's numerical inputs, but the
# independent method audit deliberately scans a wider source/deck surface.
# It must inspect this immutable replay workspace rather than today's live
# checkout.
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
  test ! -L "$contract_input"
  copy_relative "$contract_input" "$FROZEN_ROOT"
done

cp -p "$GANLIB_LIBRARY" "$STAGE/inputs/tools/libGanlib.a"
cp -p "$GANLIB_MODULES"/*.mod "$STAGE/inputs/tools/ganlib_modules/"
cp -p "$REV7/input_manifest.sha256" \
  "$STAGE/inputs/upstream/revision7/input_manifest.sha256"
cp -p "$REV7/input_manifest_lock.sha256" \
  "$STAGE/inputs/upstream/revision7/input_manifest_lock.sha256"
cp -p "$REV7/artifact_manifest.sha256" \
  "$STAGE/inputs/upstream/revision7/artifact_manifest.sha256"
cp -p "$REV7/failure_record.txt" \
  "$STAGE/inputs/upstream/revision7/failure_record.txt"
cp -p "$REV7/statuses/final_check.status" \
  "$STAGE/inputs/upstream/revision7/final_check.status"
cp -p "$REV7/statuses/final_check.err" \
  "$STAGE/inputs/upstream/revision7/final_check.err"
cp -p "$REV7/statuses/rank1_status.tsv" \
  "$STAGE/inputs/upstream/revision7/rank1_status.tsv"
cp -p "$GANLIB/input_manifest.sha256" \
  "$STAGE/inputs/upstream/ganlib/input_manifest.sha256"
cp -p "$GANLIB/artifact_manifest.sha256" \
  "$STAGE/inputs/upstream/ganlib/artifact_manifest.sha256"

FROZEN_BINDING="$FROZEN_LEVEL5/self_consistent_rank_trajectory_execution_binding.sha256"
FROZEN_SYMLINK_CHECKER="$FROZEN_ROOT/validation/check_symlink_manifest.py"
FROZEN_PROTOCOL="$FROZEN_LEVEL5/self_consistent_rank_trajectory_protocol.md"
FROZEN_PROTOCOL_LOCK="$FROZEN_LEVEL5/self_consistent_rank_trajectory_protocol.sha256"
FROZEN_DECK="$FROZEN_LEVEL5/self_consistent_rank_trajectory.x2m"
FROZEN_STATIC_CHECKER="$FROZEN_LEVEL5/check_self_consistent_rank_trajectory.py"
FROZEN_STATIC_TESTS="$FROZEN_LEVEL5/test_self_consistent_rank_trajectory.py"
FROZEN_RUNTIME_CHECKER="$FROZEN_LEVEL5/check_self_consistent_rank_trajectory_runtime.py"
FROZEN_RUNTIME_TESTS="$FROZEN_LEVEL5/test_self_consistent_rank_trajectory_runtime.py"
FROZEN_SEMANTIC_TESTS="$FROZEN_LEVEL5/test_xsm_semantic_identity.py"
FROZEN_RAW_CHECKER="$FROZEN_LEVEL5/check_raw_xsm_trajectory.py"
FROZEN_RAW_TESTS="$FROZEN_LEVEL5/test_raw_xsm_trajectory.py"
FROZEN_RAW_SOURCE="$FROZEN_LEVEL5/raw_xsm_trajectory.f90"
FROZEN_RUNNER="$FROZEN_LEVEL5/replay_self_consistent_rank_trajectory_revision8.sh"
FROZEN_RUNNER_LOCK="$FROZEN_LEVEL5/replay_self_consistent_rank_trajectory_revision8.sha256"
FROZEN_REF="$FROZEN_ROOT/data/SpotRefFS.c2m"
FROZEN_PLANE="$FROZEN_ROOT/data/SpotPlaneFS.c2m"
RANK1_DECK="$FROZEN_LEVEL5/self_consistent_rank_trajectory_rank1.x2m"
RANK2_DECK="$FROZEN_LEVEL5/self_consistent_rank_trajectory_rank2.x2m"

check_hash "$FROZEN_BINDING" "$EXPECTED_BINDING"
check_hash "$FROZEN_SYMLINK_CHECKER" "$EXPECTED_SYMLINK_CHECKER"
check_hash "$FROZEN_PROTOCOL" "$EXPECTED_PROTOCOL"
check_hash "$FROZEN_PROTOCOL_LOCK" "$EXPECTED_PROTOCOL_LOCK"
check_hash "$FROZEN_DECK" "$EXPECTED_DECK"
check_hash "$FROZEN_STATIC_CHECKER" "$EXPECTED_STATIC_CHECKER"
check_hash "$FROZEN_STATIC_TESTS" "$EXPECTED_STATIC_TESTS"
check_hash "$FROZEN_RUNTIME_CHECKER" "$EXPECTED_RUNTIME_CHECKER"
check_hash "$FROZEN_RUNTIME_TESTS" "$EXPECTED_RUNTIME_TESTS"
check_hash "$FROZEN_LEVEL5/check_self_consistent_seed.py" \
  "$EXPECTED_SEED_CHECKER"
check_hash "$FROZEN_LEVEL5/check_xsm_semantic_identity.py" \
  "$EXPECTED_SEMANTIC_CHECKER"
check_hash "$FROZEN_SEMANTIC_TESTS" "$EXPECTED_SEMANTIC_TESTS"
check_hash "$FROZEN_RAW_CHECKER" "$EXPECTED_RAW_CHECKER"
check_hash "$FROZEN_RAW_TESTS" "$EXPECTED_RAW_TESTS"
check_hash "$FROZEN_RAW_SOURCE" "$EXPECTED_RAW_SOURCE"
test "$(cat "$FROZEN_RUNNER_LOCK")" = \
  "$(sha256sum "$FROZEN_RUNNER" | awk '{print $1}')  validation/level5/replay_self_consistent_rank_trajectory_revision8.sh"
check_hash "$STAGE/inputs/tools/libGanlib.a" "$EXPECTED_GANLIB"
for module in "$GANLIB_MODULES"/*.mod
do
  cmp "$module" "$STAGE/inputs/tools/ganlib_modules/${module##*/}"
done
cmp "$REV7/input_manifest.sha256" \
  "$STAGE/inputs/upstream/revision7/input_manifest.sha256"
cmp "$REV7/input_manifest_lock.sha256" \
  "$STAGE/inputs/upstream/revision7/input_manifest_lock.sha256"
cmp "$REV7/artifact_manifest.sha256" \
  "$STAGE/inputs/upstream/revision7/artifact_manifest.sha256"
cmp "$REV7/failure_record.txt" \
  "$STAGE/inputs/upstream/revision7/failure_record.txt"
cmp "$GANLIB/input_manifest.sha256" \
  "$STAGE/inputs/upstream/ganlib/input_manifest.sha256"
cmp "$GANLIB/artifact_manifest.sha256" \
  "$STAGE/inputs/upstream/ganlib/artifact_manifest.sha256"

replay_all_parents before "$STAGE/statuses"

cp -p "$FROZEN_DECK" "$RANK1_DECK"
sed 's/INTEGER spod_rank := 1 ;/INTEGER spod_rank := 2 ;/' \
  "$FROZEN_DECK" > "$RANK2_DECK"
cmp "$FROZEN_DECK" "$RANK1_DECK"
test "$(wc -c < "$RANK1_DECK" | tr -d ' ')" -eq \
  "$(wc -c < "$RANK2_DECK" | tr -d ' ')"
deck_cmp_status=0
cmp -l "$RANK1_DECK" "$RANK2_DECK" \
  > "$STAGE/statuses/deck_byte_diff.txt" || deck_cmp_status=$?
test "$deck_cmp_status" -eq 1
test "$(wc -l < "$STAGE/statuses/deck_byte_diff.txt" | tr -d ' ')" -eq 1
awk 'NF == 3 && $2 == 61 && $3 == 62 { ok=1 } END { exit !ok }' \
  "$STAGE/statuses/deck_byte_diff.txt"

BUILD_FLAGS="-std=f2008 -O0 -ffp-contract=off -fno-fast-math"
{
  echo "FC=$FC_PATH"
  "$FC_PATH" --version | head -1
  echo "FLAGS=$BUILD_FLAGS"
  echo "LINK_LIBRARY=inputs/tools/libGanlib.a"
  echo "LINK_EXTRA=-lstdc++"
  echo "DRAGON_LINKED=NO"
} > "$STAGE/statuses/raw_reader_build_environment.txt"
"$FC_PATH" -std=f2008 -O0 -ffp-contract=off -fno-fast-math \
  -I "$STAGE/inputs/tools/ganlib_modules" \
  "$FROZEN_RAW_SOURCE" "$STAGE/inputs/tools/libGanlib.a" -lstdc++ \
  -o "$STAGE/inputs/tools/raw_xsm_trajectory" \
  > "$STAGE/statuses/raw_reader_build.log" \
  2> "$STAGE/statuses/raw_reader_build.err"
test ! -s "$STAGE/statuses/raw_reader_build.err"
test -x "$STAGE/inputs/tools/raw_xsm_trajectory"
nm "$STAGE/inputs/tools/raw_xsm_trajectory" \
  > "$STAGE/statuses/raw_reader_nm.log"
if rg -qi 'spoleak|spoconv|spoproj|spofsrc|spofchk|spotreffs|spot_leakage|[[:space:]]dragon([[:space:]]|$)' \
  "$STAGE/statuses/raw_reader_nm.log"; then
  echo "raw trajectory reader contains a forbidden solver symbol" >&2
  exit 2
fi

test -z "$(find "$STAGE/inputs" -type l -print)"
test -z "$(find "$STAGE/inputs" -type f -links +1 -print)"
(
  cd "$FROZEN_ROOT"
  sha256sum -c validation/level5/self_consistent_rank_trajectory_execution_binding.sha256
) > "$STAGE/statuses/frozen_binding_check.log"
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
(
  cd "$FROZEN_LEVEL5"
  "$PYTHON_PATH" -B "$(basename -- "$FROZEN_RAW_TESTS")"
) > "$STAGE/statuses/raw_unit_tests.log" 2>&1
"$PYTHON_PATH" -B "$FROZEN_STATIC_CHECKER" \
  --static-only \
  --protocol "$FROZEN_PROTOCOL" \
  --protocol-lock "$FROZEN_PROTOCOL_LOCK" \
  --deck "$FROZEN_DECK" \
  --rank1-deck "$RANK1_DECK" \
  --rank2-deck "$RANK2_DECK" \
  --spot-ref-fs "$FROZEN_REF" \
  --spot-plane-fs "$FROZEN_PLANE" \
  > "$STAGE/statuses/static_check.log"
"$PYTHON_PATH" -B "$FROZEN_RAW_CHECKER" \
  --static-only \
  --source "$FROZEN_RAW_SOURCE" \
  --spoconv-source "$FROZEN_ROOT/src/SPOCONV.f90" \
  --protocol "$FROZEN_PROTOCOL" \
  --protocol-lock "$FROZEN_PROTOCOL_LOCK" \
  > "$STAGE/statuses/raw_static_check.log"

{
  echo "SOURCE_SOLVE_REVISION=7"
  echo "AUDIT_REVISION=8"
  echo "MODE=READ_ONLY_EVIDENCE_REPLAY"
  echo "DRAGON_INVOCATIONS=0"
  echo "PHYSICAL_DECK_CHANGES=0"
  echo "MODEL_CHANGES=0"
  echo "SOLVER_CHANGES=0"
  echo "EMPIRICAL_PARAMETERS=0"
  echo "RELAXATION_PARAMETERS=0"
  echo "ONLINE_RADIAL_EIGENVALUE_RESOLVES=0"
  echo "SOURCE_REV7_INPUT_MANIFEST_SHA256=$EXPECTED_REV7_INPUT"
  echo "SOURCE_REV7_ARTIFACT_MANIFEST_SHA256=$EXPECTED_REV7_ARTIFACT"
  echo "EXECUTION_BINDING_SHA256=$EXPECTED_BINDING"
  echo "EXECUTION_BINDING_ENTRIES=65"
  echo "INPUT_MANIFEST_SHA256=$INPUT_MANIFEST_SHA256"
  echo "BRANCH_COPY_MODE=ordinary recursive copies; no links"
  echo "BRANCHES=rank1_a,rank1_b,rank2_a,rank2_b"
  echo "RAW_RECONSTRUCTIONS=36"
  uname -a | sed 's/^/UNAME=/'
} > "$STAGE/run_environment.txt"

for branch in rank1_a rank1_b rank2_a rank2_b
do
  test -d "$REV7/$branch"
  test ! -L "$REV7/$branch"
  cp -pR "$REV7/$branch" "$STAGE/$branch"
  test -d "$STAGE/$branch"
  test ! -L "$STAGE/$branch"
done

awk '$2 ~ /^\.\/rank[12]_[ab]\// { print }' \
  "$REV7/artifact_manifest.sha256" > "$STAGE/branch_replay_manifest.sha256"
test "$(wc -l < "$STAGE/branch_replay_manifest.sha256" | tr -d ' ')" -eq 104
(
  cd "$STAGE"
  awk '{ print $2 }' branch_replay_manifest.sha256 | sort \
    > statuses/branch_expected_paths.txt
  find ./rank1_a ./rank1_b ./rank2_a ./rank2_b -type f -print | sort \
    > statuses/branch_actual_paths.txt
  cmp statuses/branch_expected_paths.txt statuses/branch_actual_paths.txt
  sha256sum -c branch_replay_manifest.sha256 \
    > statuses/branch_replay_manifest_check.log
)
test -z "$(find "$STAGE"/rank1_a "$STAGE"/rank1_b \
  "$STAGE"/rank2_a "$STAGE"/rank2_b -type l -print)"
test -z "$(find "$STAGE"/rank1_a "$STAGE"/rank1_b \
  "$STAGE"/rank2_a "$STAGE"/rank2_b -type f -links +1 -print)"
find "$STAGE"/rank1_a "$STAGE"/rank1_b \
  "$STAGE"/rank2_a "$STAGE"/rank2_b -type f \
  -exec stat -f '%d %i %N' {} \; | sort \
  > "$STAGE/statuses/branch_file_inodes.tsv"
awk '{ key=$1 SUBSEP $2; count[key]++ } \
  END { for (key in count) if (count[key] != 1) exit 1 }' \
  "$STAGE/statuses/branch_file_inodes.tsv"

for rank in rank1 rank2
do
  for output in \
    trajectory_trace.xsm state6_complete.xsm state7_axial.xsm \
    state8_pre_return.xsm state8_axial.xsm state9_pre_return.xsm \
    state9_system.xsm state9_axial.xsm state9_complete.xsm
  do
    cmp "$STAGE/${rank}_a/$output" "$STAGE/${rank}_b/$output"
  done
done

runtime_check() {
  check_stage=$1
  output_path=$2
  shift 2
  "$PYTHON_PATH" -B "$FROZEN_RUNTIME_CHECKER" \
    --stage "$check_stage" \
    --protocol "$FROZEN_PROTOCOL" \
    --protocol-lock "$FROZEN_PROTOCOL_LOCK" \
    --deck "$FROZEN_DECK" \
    --rank1-deck "$RANK1_DECK" \
    --rank2-deck "$RANK2_DECK" \
    --spot-ref-fs "$FROZEN_REF" \
    --spot-plane-fs "$FROZEN_PLANE" \
    --binding "$FROZEN_BINDING" \
    --binding-root "$FROZEN_ROOT" \
    --input-manifest "$STAGE/input_manifest.sha256" \
    --input-manifest-lock "$STAGE/input_manifest_lock.sha256" \
    --rank1-a "$STAGE/rank1_a" \
    --rank1-b "$STAGE/rank1_b" \
    "$@" > "$output_path"
}

runtime_check rank1 "$STAGE/results/rank1_check.json"
runtime_check final "$STAGE/results/final_check.json" \
  --rank2-a "$STAGE/rank2_a" --rank2-b "$STAGE/rank2_b"

"$PYTHON_PATH" -B "$FROZEN_RAW_CHECKER" \
  --source "$FROZEN_RAW_SOURCE" \
  --spoconv-source "$FROZEN_ROOT/src/SPOCONV.f90" \
  --protocol "$FROZEN_PROTOCOL" \
  --protocol-lock "$FROZEN_PROTOCOL_LOCK" \
  --verifier "$STAGE/inputs/tools/raw_xsm_trajectory" \
  --rank1-a "$STAGE/rank1_a/trajectory_trace.xsm" \
  --rank1-b "$STAGE/rank1_b/trajectory_trace.xsm" \
  --rank2-a "$STAGE/rank2_a/trajectory_trace.xsm" \
  --rank2-b "$STAGE/rank2_b/trajectory_trace.xsm" \
  --output "$STAGE/results/raw_binary64" \
  > "$STAGE/statuses/raw_binary64_check.log" \
  2> "$STAGE/statuses/raw_binary64_check.err"
test ! -s "$STAGE/statuses/raw_binary64_check.err"
test "$(find "$STAGE/results/raw_binary64" -type f | wc -l | tr -d ' ')" -eq 10
printf 'SELF-CONSISTENT-RANK-TRAJECTORY\tPASS\n' \
  > "$STAGE/statuses/final_status.tsv"

replay_all_parents after "$STAGE/statuses"
(
  cd "$STAGE"
  sha256sum -c input_manifest_lock.sha256 \
    > statuses/input_manifest_lock_post_check.log
  sha256sum -c input_manifest.sha256 \
    > statuses/input_manifest_post_check.log
  sha256sum -c branch_replay_manifest.sha256 \
    > statuses/branch_replay_manifest_post_check.log
  cmp "$RUNNER" inputs/workspace/validation/level5/replay_self_consistent_rank_trajectory_revision8.sh
  cmp "$RUNNER_LOCK" inputs/workspace/validation/level5/replay_self_consistent_rank_trajectory_revision8.sha256
  find . -type l -print | sort > symlink_manifest.txt
  test ! -s symlink_manifest.txt
  find . -type f -links +1 -print | sort > hardlink_manifest.txt
  test ! -s hardlink_manifest.txt
  printf 'SELF-CONSISTENT RANK TRAJECTORY REVISION-8 SYMLINK AUDIT PASS: 0 symlinks\n' \
    > symlink_manifest_check.log
  printf 'SELF-CONSISTENT RANK TRAJECTORY REVISION-8 HARDLINK AUDIT PASS: 0 hardlinks\n' \
    > hardlink_manifest_check.log
  find . -type f ! -path ./artifact_manifest.sha256 \
    -exec sha256sum {} \; | sort -k2,2 > artifact_manifest.sha256
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq \
    "$(find . -type f ! -path ./artifact_manifest.sha256 | wc -l | tr -d ' ')"
  sha256sum -c artifact_manifest.sha256 >/dev/null
)

test ! -e "$FINAL"
test ! -L "$FINAL"
mv "$STAGE" "$FINAL"
PUBLISHED=1
STAGE="$FINAL"

mkdir "$POSTCHECK"
replay_all_parents postpublication "$POSTCHECK"
(
  cd "$FINAL"
  sha256sum -c input_manifest_lock.sha256
  sha256sum -c input_manifest.sha256
  sha256sum -c branch_replay_manifest.sha256
  sha256sum -c artifact_manifest.sha256
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq \
    "$(find . -type f ! -path ./artifact_manifest.sha256 | wc -l | tr -d ' ')"
  test -z "$(find . -type l -print)"
  test -z "$(find . -type f -links +1 -print)"
) > "$POSTCHECK/manifests.log"

FINAL_FROZEN_ROOT="$FINAL/inputs/workspace"
FINAL_LEVEL5="$FINAL_FROZEN_ROOT/validation/level5"
"$PYTHON_PATH" -B \
  "$FINAL_LEVEL5/check_self_consistent_rank_trajectory_runtime.py" \
  --stage final \
  --protocol "$FINAL_LEVEL5/self_consistent_rank_trajectory_protocol.md" \
  --protocol-lock "$FINAL_LEVEL5/self_consistent_rank_trajectory_protocol.sha256" \
  --deck "$FINAL_LEVEL5/self_consistent_rank_trajectory.x2m" \
  --rank1-deck "$FINAL_LEVEL5/self_consistent_rank_trajectory_rank1.x2m" \
  --rank2-deck "$FINAL_LEVEL5/self_consistent_rank_trajectory_rank2.x2m" \
  --spot-ref-fs "$FINAL_FROZEN_ROOT/data/SpotRefFS.c2m" \
  --spot-plane-fs "$FINAL_FROZEN_ROOT/data/SpotPlaneFS.c2m" \
  --binding "$FINAL_LEVEL5/self_consistent_rank_trajectory_execution_binding.sha256" \
  --binding-root "$FINAL_FROZEN_ROOT" \
  --input-manifest "$FINAL/input_manifest.sha256" \
  --input-manifest-lock "$FINAL/input_manifest_lock.sha256" \
  --rank1-a "$FINAL/rank1_a" --rank1-b "$FINAL/rank1_b" \
  --rank2-a "$FINAL/rank2_a" --rank2-b "$FINAL/rank2_b" \
  > "$POSTCHECK/final_check.json"
cmp "$FINAL/results/final_check.json" "$POSTCHECK/final_check.json"

"$PYTHON_PATH" -B "$FINAL_LEVEL5/check_raw_xsm_trajectory.py" \
  --source "$FINAL_LEVEL5/raw_xsm_trajectory.f90" \
  --spoconv-source "$FINAL_FROZEN_ROOT/src/SPOCONV.f90" \
  --protocol "$FINAL_LEVEL5/self_consistent_rank_trajectory_protocol.md" \
  --protocol-lock "$FINAL_LEVEL5/self_consistent_rank_trajectory_protocol.sha256" \
  --verifier "$FINAL/inputs/tools/raw_xsm_trajectory" \
  --rank1-a "$FINAL/rank1_a/trajectory_trace.xsm" \
  --rank1-b "$FINAL/rank1_b/trajectory_trace.xsm" \
  --rank2-a "$FINAL/rank2_a/trajectory_trace.xsm" \
  --rank2-b "$FINAL/rank2_b/trajectory_trace.xsm" \
  --output "$POSTCHECK/raw_binary64" \
  > "$POSTCHECK/raw_binary64_check.log"
for evidence in \
  rank1_a.stdout rank1_a.tsv rank1_b.stdout rank1_b.tsv \
  rank2_a.stdout rank2_a.tsv rank2_b.stdout rank2_b.tsv \
  trajectory_comparison.tsv trajectory_summary.tsv
do
  cmp "$FINAL/results/raw_binary64/$evidence" \
    "$POSTCHECK/raw_binary64/$evidence"
done
cmp "$FINAL/statuses/raw_binary64_check.log" \
  "$POSTCHECK/raw_binary64_check.log"

rmdir "$LOCK"
PUBLISHED=0
trap - EXIT HUP INT TERM
echo "REVISION-8 EVIDENCE REPLAY PUBLISHED: $FINAL"
