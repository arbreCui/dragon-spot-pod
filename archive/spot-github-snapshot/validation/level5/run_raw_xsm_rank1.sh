#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export PYTHONDONTWRITEBYTECODE OMP_NUM_THREADS

ARTIFACTS="$ROOT/validation/artifacts"
RHS_RUN="$ARTIFACTS/level5-raw-xsm-rhs"
STATE9_RUN="$ARTIFACTS/level5-checkpoint-state9"
FINAL="$ARTIFACTS/level5-rank1-space"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-rank1-space-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-rank1-space.lock"
PREVIOUS="$ARTIFACTS/.level5-rank1-space.previous-$$"

DECK="$ROOT/validation/level5/rebuild_rank1_basis.x2m"
SOURCE="$ROOT/validation/level5/raw_xsm_rank1.f90"
REDUCER="$ROOT/validation/level5/reduce_raw_xsm_rank1.py"
CHECKER="$ROOT/validation/level5/check_raw_xsm_rank1.py"
RUNNER="$ROOT/validation/level5/run_raw_xsm_rank1.sh"
SYMLINK_CHECKER="$ROOT/validation/check_symlink_manifest.py"

PRE8_SOURCE="$RHS_RUN/inputs/xsm/state8_pre_return.xsm"
PRE9_SOURCE="$RHS_RUN/inputs/xsm/state9_pre_return.xsm"
TRACK_SOURCE="$RHS_RUN/inputs/xsm/solver_track.xsm"
CELLS_SOURCE="$RHS_RUN/run_a/cells.tsv"
RHS_REDUCE_LOG="$RHS_RUN/run_a.reduce.log"
DRAGON_SOURCE="$STATE9_RUN/inputs/Dragon"
GANLIB_LIBRARY="$RHS_RUN/inputs/libGanlib.a"
GANLIB_MODULES="$RHS_RUN/inputs/ganlib_modules"

EXPECTED_PRE8_SHA256=c7a8a21863b00051f41b035721a5a2ab65c7ee7a0d18c5c474506551f0b6fb2a
EXPECTED_PRE9_SHA256=653798ef24dc226819d795d66bdb112ec3726b37512b85f1c3f1e1da0121d7e9
EXPECTED_TRACK_SHA256=101ba0ad64c91723fdeb002e62c6226347fcfaeff188e125d699d70e113febc7
EXPECTED_CELLS_SHA256=2971b1cb5daa93c08f30fe79370ae5efd9e29d15b7164fc915509a461edc92b7
EXPECTED_DRAGON_SHA256=b383bac0fd95e240258b0d9ea633bdd7e8cc2358e716e45aa358539a616465e3
EXPECTED_GANLIB_SHA256=18f2eeb58e7d3c483ab513d6283c5b93a57fcc6e9a9505fca0948653ce84fabb
EXPECTED_RHS_INPUT_MANIFEST_SHA256=4658fa735f1ed338b63d716743ef53b87288452bc1a5a435c40114f587585288
EXPECTED_RHS_ARTIFACT_MANIFEST_SHA256=67a7d848ad0459bc95a4f1b48ebb0a208f3c1740753d1fea96ebdea2445d9de9
EXPECTED_STATE9_INPUT_MANIFEST_SHA256=d72f81b9da49435ba5baa006ff62af3c4d026db449e319742a38bc44714ce0be
EXPECTED_STATE9_ARTIFACT_MANIFEST_SHA256=d7f259341e545ae35986a2f50f2009a6bbef65493a5e0336747c2a5fccdb64cf
EXPECTED_SPOPOD_SHA256=dd5c1c5b2a7c379a9d3f4e334e322ad6e16090d067f12154fb7611d5e7f7acc3
EXPECTED_SPOASM_SHA256=f48fdb33374057a50b2e7eff387bb7aa4c2cd4d0700d07c2ec95fcf64782bfa7
EXPECTED_SPOLIB_SHA256=6618e66082a278330456bd711c000b13629f9479a564897d698bcd9a5397ac6b

FC=${FC:-gfortran}
FC_PATH=$(command -v "$FC")
PYTHON=${PYTHON:-python3}
PYTHON_PATH=$(command -v "$PYTHON")

for input in \
  "$DECK" "$SOURCE" "$REDUCER" "$CHECKER" "$RUNNER" \
  "$SYMLINK_CHECKER" "$PRE8_SOURCE" "$PRE9_SOURCE" "$TRACK_SOURCE" \
  "$CELLS_SOURCE" "$RHS_REDUCE_LOG" "$DRAGON_SOURCE" \
  "$GANLIB_LIBRARY" \
  "$RHS_RUN/input_manifest.sha256" \
  "$RHS_RUN/artifact_manifest.sha256" \
  "$RHS_RUN/symlink_manifest.txt" "$RHS_RUN/check.log" \
  "$STATE9_RUN/input_manifest.sha256" \
  "$STATE9_RUN/artifact_manifest.sha256" \
  "$STATE9_RUN/symlink_manifest.txt" "$STATE9_RUN/check.log" \
  "$STATE9_RUN/contract/src/SPOPOD.f90" \
  "$STATE9_RUN/inputs/SPOASM.f" "$STATE9_RUN/inputs/SPOLIB.f90"
do
  test -f "$input"
  test ! -L "$input"
done
test -d "$GANLIB_MODULES"
test ! -L "$GANLIB_MODULES"
test -x "$FC_PATH"
test -x "$PYTHON_PATH"
test -x "$DRAGON_SOURCE"
test -f "$GANLIB_MODULES/ganlib.mod"
test -z "$(find "$GANLIB_MODULES" -type l -print)"

test "$(sha256sum "$PRE8_SOURCE" | awk '{print $1}')" = "$EXPECTED_PRE8_SHA256"
test "$(sha256sum "$PRE9_SOURCE" | awk '{print $1}')" = "$EXPECTED_PRE9_SHA256"
test "$(sha256sum "$TRACK_SOURCE" | awk '{print $1}')" = "$EXPECTED_TRACK_SHA256"
test "$(sha256sum "$CELLS_SOURCE" | awk '{print $1}')" = "$EXPECTED_CELLS_SHA256"
test "$(sha256sum "$DRAGON_SOURCE" | awk '{print $1}')" = "$EXPECTED_DRAGON_SHA256"
test "$(sha256sum "$GANLIB_LIBRARY" | awk '{print $1}')" = "$EXPECTED_GANLIB_SHA256"
test "$(sha256sum "$RHS_RUN/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_RHS_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$RHS_RUN/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_RHS_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$STATE9_RUN/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE9_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$STATE9_RUN/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE9_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$STATE9_RUN/contract/src/SPOPOD.f90" | awk '{print $1}')" = \
  "$EXPECTED_SPOPOD_SHA256"
test "$(sha256sum "$STATE9_RUN/inputs/SPOASM.f" | awk '{print $1}')" = \
  "$EXPECTED_SPOASM_SHA256"
test "$(sha256sum "$STATE9_RUN/inputs/SPOLIB.f90" | awk '{print $1}')" = \
  "$EXPECTED_SPOLIB_SHA256"
rg -q '^LEVEL5 RAW-XSM RHS PASS:' "$RHS_RUN/check.log"
rg -q '^LEVEL5 STATE9 PASS' "$STATE9_RUN/check.log"
rg -q 'c89=9\.99999073889533130e-01' "$RHS_RUN/check.log"

mkdir -p "$ARTIFACTS"
test ! -e "$RUN"
test ! -L "$RUN"
test ! -e "$PREVIOUS"
test ! -L "$PREVIOUS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another frozen rank-one space audit owns $LOCK" >&2
  exit 2
fi

remove_runtime_links() {
  for branch in run_a run_b
  do
    for name in state8_pre_return.xsm state9_pre_return.xsm solver_track.xsm
    do
      path="$RUN/$branch/$name"
      if test -L "$path"; then
        rm "$path"
      fi
    done
  done
}

cleanup() {
  status=$?
  remove_runtime_links 2>/dev/null || true
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if test "$status" -ne 0; then
    echo "FROZEN RANK-ONE SPACE AUDIT FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p \
  "$RUN/inputs/ganlib_modules" \
  "$RUN/inputs/upstream" \
  "$RUN/inputs/contract" \
  "$RUN/run_a" "$RUN/run_b"

# Validate both complete upstream evidence packages before selecting any file.
(
  cd "$RHS_RUN"
  sha256sum -c input_manifest.sha256 > "$RUN/rhs_input_check.log"
  sha256sum -c artifact_manifest.sha256 > "$RUN/rhs_artifact_check.log"
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" = \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
  "$PYTHON_PATH" "$SYMLINK_CHECKER" --internal-only \
    "$RHS_RUN" "$RHS_RUN/symlink_manifest.txt" \
    > "$RUN/rhs_symlink_check.log"
)
(
  cd "$STATE9_RUN"
  sha256sum -c input_manifest.sha256 > "$RUN/state9_input_check.log"
  sha256sum -c artifact_manifest.sha256 > "$RUN/state9_artifact_check.log"
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" = \
    "$(find inputs contract -type f | wc -l | tr -d ' ')"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
  "$PYTHON_PATH" "$SYMLINK_CHECKER" --internal-only \
    "$STATE9_RUN" "$STATE9_RUN/symlink_manifest.txt" \
    > "$RUN/state9_symlink_check.log"
)

# Freeze the small replay and provenance set. The 434 MiB pre-return inputs
# remain in their already-sealed upstream artifact and are never republished.
cp "$DECK" "$RUN/inputs/rebuild_rank1_basis.x2m"
cp "$SOURCE" "$RUN/inputs/raw_xsm_rank1.f90"
cp "$REDUCER" "$RUN/inputs/reduce_raw_xsm_rank1.py"
cp "$CHECKER" "$RUN/inputs/check_raw_xsm_rank1.py"
cp "$RUNNER" "$RUN/inputs/run_raw_xsm_rank1.sh"
cp "$SYMLINK_CHECKER" "$RUN/inputs/check_symlink_manifest.py"
cp "$CELLS_SOURCE" "$RUN/inputs/cells.tsv"
cp "$RHS_REDUCE_LOG" "$RUN/inputs/raw_rhs_reduce.log"
cp "$DRAGON_SOURCE" "$RUN/inputs/Dragon"
cp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
cp "$GANLIB_MODULES"/*.mod "$RUN/inputs/ganlib_modules/"
cp "$STATE9_RUN/contract/src/SPOPOD.f90" "$RUN/inputs/contract/SPOPOD.f90"
cp "$STATE9_RUN/inputs/SPOASM.f" "$RUN/inputs/contract/SPOASM.f"
cp "$STATE9_RUN/inputs/SPOLIB.f90" "$RUN/inputs/contract/SPOLIB.f90"

cp "$RHS_RUN/input_manifest.sha256" \
  "$RUN/inputs/upstream/rhs_input_manifest.sha256"
cp "$RHS_RUN/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/rhs_artifact_manifest.sha256"
cp "$RHS_RUN/symlink_manifest.txt" \
  "$RUN/inputs/upstream/rhs_symlink_manifest.txt"
cp "$RHS_RUN/check.log" "$RUN/inputs/upstream/rhs_check.log"
cp "$STATE9_RUN/input_manifest.sha256" \
  "$RUN/inputs/upstream/state9_input_manifest.sha256"
cp "$STATE9_RUN/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/state9_artifact_manifest.sha256"
cp "$STATE9_RUN/symlink_manifest.txt" \
  "$RUN/inputs/upstream/state9_symlink_manifest.txt"
cp "$STATE9_RUN/check.log" "$RUN/inputs/upstream/state9_check.log"

cmp "$DECK" "$RUN/inputs/rebuild_rank1_basis.x2m"
cmp "$SOURCE" "$RUN/inputs/raw_xsm_rank1.f90"
cmp "$REDUCER" "$RUN/inputs/reduce_raw_xsm_rank1.py"
cmp "$CHECKER" "$RUN/inputs/check_raw_xsm_rank1.py"
cmp "$RUNNER" "$RUN/inputs/run_raw_xsm_rank1.sh"
cmp "$CELLS_SOURCE" "$RUN/inputs/cells.tsv"
cmp "$DRAGON_SOURCE" "$RUN/inputs/Dragon"
cmp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
test -z "$(find "$RUN/inputs" -type l -print)"
test -z "$(find "$RUN/inputs" -type f -name '*.xsm' -print)"

# Pin every live source and large external scientific input around all work.
(
  sha256sum \
    "$DECK" "$SOURCE" "$REDUCER" "$CHECKER" "$RUNNER" \
    "$SYMLINK_CHECKER" "$PRE8_SOURCE" "$PRE9_SOURCE" "$TRACK_SOURCE" \
    "$CELLS_SOURCE" "$RHS_REDUCE_LOG" "$DRAGON_SOURCE" \
    "$GANLIB_LIBRARY" \
    "$RHS_RUN/input_manifest.sha256" "$RHS_RUN/artifact_manifest.sha256" \
    "$RHS_RUN/symlink_manifest.txt" "$RHS_RUN/check.log" \
    "$STATE9_RUN/input_manifest.sha256" \
    "$STATE9_RUN/artifact_manifest.sha256" \
    "$STATE9_RUN/symlink_manifest.txt" "$STATE9_RUN/check.log" \
    "$STATE9_RUN/contract/src/SPOPOD.f90" \
    "$STATE9_RUN/inputs/SPOASM.f" "$STATE9_RUN/inputs/SPOLIB.f90"
  find "$GANLIB_MODULES" -type f -name '*.mod' -exec sha256sum {} \; | sort
) > "$RUN/upstream_sources.sha256"
sha256sum -c "$RUN/upstream_sources.sha256" \
  > "$RUN/upstream_sources_initial_check.log"

# Lock the no-solve deck. Counts below match executable assignments, not its
# MODULE declaration or prose comments.
test "$(rg -c ':=[[:space:]]*RECOVER:' "$RUN/inputs/rebuild_rank1_basis.x2m")" -eq 2
test "$(rg -c ':=[[:space:]]*SPOLIB:' "$RUN/inputs/rebuild_rank1_basis.x2m")" -eq 2
test "$(rg -c ':=[[:space:]]*ASM:' "$RUN/inputs/rebuild_rank1_basis.x2m")" -eq 2
test "$(rg -c 'SPOD[[:space:]]+1' "$RUN/inputs/rebuild_rank1_basis.x2m")" -eq 2
test "$(rg -c ':=[[:space:]]*DELETE:' "$RUN/inputs/rebuild_rank1_basis.x2m")" -eq 1
if rg -qi '\b(FLU|SPOLEAK|SPOPROJ|SPOCONV|SpotRefFS|SPOPHYS)[[:space:]]*:' \
  "$RUN/inputs/rebuild_rank1_basis.x2m"; then
  echo "rank-one basis deck contains a forbidden solve or feedback call" >&2
  exit 2
fi
if rg -qi '\b(X10|ALPHA|OMEGA|DAMP[A-Z0-9_]*|RELAX[A-Z0-9_]*|EMPIR[A-Z0-9_]*|CALIBRAT[A-Z0-9_]*)\b' \
  "$RUN/inputs/rebuild_rank1_basis.x2m"; then
  echo "rank-one basis deck contains a forbidden empirical control" >&2
  exit 2
fi

# Lock the reader as a direct Ganlib-only, read-only extractor.
if rg -qi '\b(LCMPUT|LCMPDL|LCMPPD|LCMPPL|LCMPTC|LCMPLC|LCMEQU|LCMDEL|LCMEXP|REDPUT)[[:space:]]*\(' \
  "$RUN/inputs/raw_xsm_rank1.f90"; then
  echo "raw rank-one reader contains a forbidden mutation" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(call[[:space:]]+)?(SPO[A-Z0-9_]*|SPOT[A-Z0-9_]*|ASM|FLU|DRAGON)[[:space:]]*[:(]' \
  "$RUN/inputs/raw_xsm_rank1.f90"; then
  echo "raw rank-one reader contains a forbidden solver call" >&2
  exit 2
fi
LCMOP_COUNT=$(rg -ic 'call[[:space:]]+LCMOP[[:space:]]*\(' \
  "$RUN/inputs/raw_xsm_rank1.f90" || true)
READ_ONLY_LCMOP_COUNT=$(rg -ic \
  'call[[:space:]]+LCMOP[[:space:]]*\([^,]+,[^,]+,[[:space:]]*2[[:space:]]*,[[:space:]]*2[[:space:]]*,[[:space:]]*0[[:space:]]*\)' \
  "$RUN/inputs/raw_xsm_rank1.f90" || true)
LCMCL_COUNT=$(rg -ic 'call[[:space:]]+LCMCL[[:space:]]*\(' \
  "$RUN/inputs/raw_xsm_rank1.f90" || true)
KEEP_LCMCL_COUNT=$(rg -ic \
  'call[[:space:]]+LCMCL[[:space:]]*\([^,]+,[[:space:]]*1[[:space:]]*\)' \
  "$RUN/inputs/raw_xsm_rank1.f90" || true)
test "${LCMOP_COUNT:-0}" -ge 1
test "${READ_ONLY_LCMOP_COUNT:-0}" -eq "${LCMOP_COUNT:-0}"
test "${LCMCL_COUNT:-0}" -ge 1
test "${KEEP_LCMCL_COUNT:-0}" -eq "${LCMCL_COUNT:-0}"
rg -q 'raw_basis\.tsv' "$RUN/inputs/raw_xsm_rank1.f90"
rg -q 'group_meta\.tsv' "$RUN/inputs/raw_xsm_rank1.f90"
if rg -qi 'raw_cells|PRE8|PRE9' "$RUN/inputs/raw_xsm_rank1.f90"; then
  echo "raw rank-one reader retains a superseded pre-return/cell contract" >&2
  exit 2
fi
if rg -qi '\bmath\.isclose\b|\b(rel_tol|abs_tol|alpha|omega|relaxation|empirical)[[:space:]]*=' \
  "$RUN/inputs/reduce_raw_xsm_rank1.py"; then
  echo "rank-one reducer contains a forbidden tolerance or fitted control" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(from|import)[[:space:]]+(requests|urllib|socket|subprocess)\b' \
  "$RUN/inputs/reduce_raw_xsm_rank1.py"; then
  echo "rank-one reducer contains an external execution or network dependency" >&2
  exit 2
fi

BUILD_FLAGS="-std=f2008 -O0 -ffp-contract=off -fno-fast-math"
{
  echo "FC=$FC_PATH"
  "$FC_PATH" --version | head -1
  echo "FLAGS=$BUILD_FLAGS"
  echo "LINK_LIBRARY=inputs/libGanlib.a"
  echo "LINK_EXTRA=-lstdc++"
  echo "GANLIB_PROVENANCE=level5-raw-xsm-rhs (verified before freeze)"
  uname -a
} > "$RUN/build_environment.txt"

"$FC_PATH" -std=f2008 -O0 -ffp-contract=off -fno-fast-math \
  -I "$RUN/inputs/ganlib_modules" \
  "$RUN/inputs/raw_xsm_rank1.f90" \
  "$RUN/inputs/libGanlib.a" -lstdc++ \
  -o "$RUN/inputs/raw_xsm_rank1" \
  > "$RUN/build.log" 2> "$RUN/build.err"
test ! -s "$RUN/build.err"
test -x "$RUN/inputs/raw_xsm_rank1"
nm "$RUN/inputs/raw_xsm_rank1" > "$RUN/nm.log"
if rg -qi 'spole1|spoleqa|spoleak|spoconv|spoproj|spofsrc|spofchk|spotreffs|spot_leakage|[[:space:]]dragon([[:space:]]|$)' \
  "$RUN/nm.log"; then
  echo "Ganlib-only rank-one reader contains a forbidden SPOT/Dragon symbol" >&2
  exit 2
fi

(
  cd "$RUN"
  find inputs -type f -exec sha256sum {} \; | sort > input_manifest.sha256
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" = \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  test -z "$(find inputs -type l -print)"
  test -z "$(find inputs -type f -name '*.xsm' -print)"
  sha256sum -c input_manifest.sha256 > input_manifest_check.log
)

{
  echo "MODE=frozen rank-one trial-space reconstruction and projection"
  echo "DRAGON_EXECUTED=inputs/Dragon; assembly only"
  echo "TRANSPORT_SOLVES=0"
  echo "RADIAL_SOLVES=0"
  echo "AXIAL_SOLVES=0"
  echo "SPOLIB_CALLS_PER_REBUILD=2"
  echo "TOTAL_SPOLIB_CALLS=4"
  echo "ASM_CALLS_PER_REBUILD=2"
  echo "TOTAL_ASM_CALLS=4"
  echo "ASSEMBLY_REPEATS=2"
  echo "ARCHIVED_READER_REDUCER_REPEATS=2"
  echo "CHECKER_LIVE_READER_REDUCER_REPEATS=2"
  echo "TOTAL_READER_REDUCER_EXECUTIONS=4"
  echo "X10_EXECUTED=NO"
  echo "EMPIRICAL_COEFFICIENTS=0"
  echo "RELAXATION_COEFFICIENTS=0"
  echo "USER_SVD_CUTOFFS=0"
  echo "SELECTED_RANK=1"
  echo "PRE_RETURN_XSM_REPUBLISHED=NO"
  echo "SYSTEM_XSM_OUTPUTS=run_a,run_b/basis8_system.xsm,basis9_system.xsm"
  echo "RHS_CELLS_SHA256=$EXPECTED_CELLS_SHA256"
  echo "PRE8_SHA256=$EXPECTED_PRE8_SHA256"
  echo "PRE9_SHA256=$EXPECTED_PRE9_SHA256"
  echo "TRACK_SHA256=$EXPECTED_TRACK_SHA256"
  echo "DRAGON_SHA256=$EXPECTED_DRAGON_SHA256"
  echo "INTERPRETATION=observed frozen e89 subspace geometry only; no full-coordinate response, causality or convergence claim"
} > "$RUN/run_environment.txt"

for branch in run_a run_b
do
  ln -s "$PRE8_SOURCE" "$RUN/$branch/state8_pre_return.xsm"
  ln -s "$PRE9_SOURCE" "$RUN/$branch/state9_pre_return.xsm"
  ln -s "$TRACK_SOURCE" "$RUN/$branch/solver_track.xsm"
  (
    cd "$RUN/$branch"
    ../inputs/Dragon < ../inputs/rebuild_rank1_basis.x2m \
      > "../${branch}.basis.log" 2> "../${branch}.basis.err"
  )
  test ! -s "$RUN/${branch}.basis.err"
  rm \
    "$RUN/$branch/state8_pre_return.xsm" \
    "$RUN/$branch/state9_pre_return.xsm" \
    "$RUN/$branch/solver_track.xsm"
  test -z "$(find "$RUN/$branch" -type l -print)"
  test -s "$RUN/$branch/basis8_system.xsm"
  test -s "$RUN/$branch/basis9_system.xsm"
  test "$(rg -c '^>\|LEVEL5-RANK1-BASIS8-COMPLETE' "$RUN/${branch}.basis.log")" -eq 1
  test "$(rg -c '^>\|LEVEL5-RANK1-BASIS9-COMPLETE' "$RUN/${branch}.basis.log")" -eq 1
  test "$(rg -c '^>\|LEVEL5-RANK1-BASIS-REBUILD-COMPLETE' "$RUN/${branch}.basis.log")" -eq 1
  test "$(rg -c 'SPOASM: modal ranks across[[:space:]]+370 groups: min=[[:space:]]*1, max=[[:space:]]*1 \(snapshot count=[[:space:]]*3\)' "$RUN/${branch}.basis.log")" -eq 2
  if rg -qi 'kernel error|XABORT|CONVERGENCE NOT REACHED|BEGIN MODULE[[:space:]]*:[[:space:]]*(FLU|SPOLEAK|SPOPROJ|SPOCONV|SPOPHYS)' \
    "$RUN/${branch}.basis.log"; then
    echo "$branch rank-one basis rebuild contains a forbidden execution" >&2
    exit 2
  fi

  (
    cd "$RUN"
    inputs/raw_xsm_rank1 \
      "$branch/basis8_system.xsm" \
      "$branch/basis9_system.xsm" \
      "$branch" > "${branch}.reader.log" 2> "${branch}.reader.err"
  )
  test ! -s "$RUN/${branch}.reader.err"
  test "$(wc -l < "$RUN/${branch}.reader.log" | tr -d ' ')" -eq 3
  test "$(sed -n '1p' "$RUN/${branch}.reader.log")" = \
    "RAWRANK1 DIMS 370 8 2960 370"
  test "$(sed -n '2p' "$RUN/${branch}.reader.log")" = \
    "RAWRANK1 NMODE/NSNAP 1 3 1 3"
  test "$(sed -n '3p' "$RUN/${branch}.reader.log")" = \
    "RAWRANK1 COMPLETE"
  test -s "$RUN/$branch/raw_basis.tsv"
  test -s "$RUN/$branch/group_meta.tsv"

  "$PYTHON_PATH" "$RUN/inputs/reduce_raw_xsm_rank1.py" \
    "$RUN/inputs/cells.tsv" \
    "$RUN/$branch/raw_basis.tsv" \
    "$RUN/$branch/group_meta.tsv" \
    "$RUN/$branch" \
    > "$RUN/${branch}.reduce.log" 2> "$RUN/${branch}.reduce.err"
  test ! -s "$RUN/${branch}.reduce.err"
  for table in cells.tsv plane_group.tsv plane.tsv group.tsv global.tsv subspace.tsv
  do
    test -s "$RUN/$branch/$table"
  done
done

cmp "$RUN/run_a/basis8_system.xsm" "$RUN/run_b/basis8_system.xsm"
cmp "$RUN/run_a/basis9_system.xsm" "$RUN/run_b/basis9_system.xsm"
cmp "$RUN/run_a.reader.log" "$RUN/run_b.reader.log"
cmp "$RUN/run_a.reduce.log" "$RUN/run_b.reduce.log"
for table in \
  raw_basis.tsv group_meta.tsv cells.tsv plane_group.tsv plane.tsv \
  group.tsv global.tsv subspace.tsv
do
  cmp "$RUN/run_a/$table" "$RUN/run_b/$table"
done

# The independent checker performs two additional live reader/reducer replays
# from the already byte-identical no-solve systems. Its CLI is frozen with the
# checker source copied above.
"$PYTHON_PATH" "$RUN/inputs/check_raw_xsm_rank1.py" \
  --source "$RUN/inputs/raw_xsm_rank1.f90" \
  --verifier "$RUN/inputs/raw_xsm_rank1" \
  --reducer "$RUN/inputs/reduce_raw_xsm_rank1.py" \
  --rhs-cells "$RUN/inputs/cells.tsv" \
  --sys8-a "$RUN/run_a/basis8_system.xsm" \
  --sys9-a "$RUN/run_a/basis9_system.xsm" \
  --sys8-b "$RUN/run_b/basis8_system.xsm" \
  --sys9-b "$RUN/run_b/basis9_system.xsm" \
  --run-a "$RUN/run_a" --run-b "$RUN/run_b" \
  --reader-log-a "$RUN/run_a.reader.log" \
  --reader-log-b "$RUN/run_b.reader.log" \
  --reduce-log-a "$RUN/run_a.reduce.log" \
  --reduce-log-b "$RUN/run_b.reduce.log" \
  > "$RUN/check.log"
test -s "$RUN/check.log"
rg -q '^LEVEL5 RAW-XSM RANK1 PASS:' "$RUN/check.log"
cat "$RUN/check.log"

# Every external and copied input must remain immutable. No temporary link is
# permitted to survive into the published derived package.
remove_runtime_links
(
  cd "$RUN"
  sha256sum -c input_manifest.sha256 > input_manifest_post_check.log
  sha256sum -c upstream_sources.sha256 > publication_upstream_sources_check.log
  cmp "$DECK" inputs/rebuild_rank1_basis.x2m
  cmp "$SOURCE" inputs/raw_xsm_rank1.f90
  cmp "$REDUCER" inputs/reduce_raw_xsm_rank1.py
  cmp "$CHECKER" inputs/check_raw_xsm_rank1.py
  cmp "$RUNNER" inputs/run_raw_xsm_rank1.sh
  cmp "$CELLS_SOURCE" inputs/cells.tsv
  cmp "$DRAGON_SOURCE" inputs/Dragon
  cmp "$GANLIB_LIBRARY" inputs/libGanlib.a
  test -z "$(find inputs -type f -name '*.xsm' -print)"
  find . -type l -print | sort | while IFS= read -r link
  do
    echo "$link -> $(readlink "$link")"
  done > symlink_manifest.txt
  "$PYTHON_PATH" inputs/check_symlink_manifest.py --internal-only \
    . symlink_manifest.txt > symlink_manifest_check.log
  test ! -s symlink_manifest.txt
  find . -type f ! -name artifact_manifest.sha256 \
    -exec sha256sum {} \; | sort > artifact_manifest.sha256
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
  sha256sum -c artifact_manifest.sha256 > /dev/null
)

if test -e "$FINAL" || test -L "$FINAL"; then
  mv "$FINAL" "$PREVIOUS"
fi
if ! mv "$RUN" "$FINAL"; then
  if test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL"
  fi
  exit 2
fi
RUN="$FINAL"

post_publish_ok=1
if ! (
  cd "$FINAL"
  sha256sum -c input_manifest.sha256 > /dev/null
  sha256sum -c artifact_manifest.sha256 > /dev/null
  "$PYTHON_PATH" inputs/check_symlink_manifest.py --internal-only \
    . symlink_manifest.txt > /dev/null
  test ! -s symlink_manifest.txt
  test -z "$(find inputs -type f -name '*.xsm' -print)"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
  sha256sum -c upstream_sources.sha256 > /dev/null
  rg -q '^LEVEL5 RAW-XSM RANK1 PASS:' check.log
); then
  post_publish_ok=0
fi
if test "$post_publish_ok" -ne 1; then
  FAILED="$ARTIFACTS/.level5-rank1-space-post-publish-failed-${STAMP}-$$"
  mv "$FINAL" "$FAILED"
  RUN="$FAILED"
  if test -e "$PREVIOUS"; then
    mv "$PREVIOUS" "$FINAL"
  fi
  exit 2
fi

rm -rf "$PREVIOUS"
echo "FROZEN RANK-ONE SPACE AUDIT PUBLISHED: $FINAL"
