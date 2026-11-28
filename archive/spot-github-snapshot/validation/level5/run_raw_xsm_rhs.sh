#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE

ARTIFACTS="$ROOT/validation/artifacts"
STATE8_RUN="$ARTIFACTS/level5-checkpoint-state8"
STATE9_RUN="$ARTIFACTS/level5-checkpoint-state9"
GANLIB_RUN="$ARTIFACTS/level5-raw-xsm-feedback"
FINAL="$ARTIFACTS/level5-raw-xsm-rhs"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-raw-xsm-rhs-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-raw-xsm-rhs.lock"
PREVIOUS="$ARTIFACTS/.level5-raw-xsm-rhs.previous-$$"

SOURCE="$ROOT/validation/level5/raw_xsm_rhs.f90"
REDUCER="$ROOT/validation/level5/reduce_raw_xsm_rhs.py"
CHECKER="$ROOT/validation/level5/check_raw_xsm_rhs.py"
RUNNER="$ROOT/validation/level5/run_raw_xsm_rhs.sh"
SYMLINK_CHECKER="$ROOT/validation/check_symlink_manifest.py"

# The pre-return archives preserve the leakage that was actually used by the
# two radial solves: L7 in x8 and L8 in x9.  AX7/AX8 are the corresponding
# old global fluxes projected by SPOPROJ.  Both accepted continuations used
# the same frozen axial tracking root.
PRE8_SOURCE="$STATE8_RUN/state8_pre_return.xsm"
AX7_SOURCE="$STATE8_RUN/inputs/upstream/state7_axial.xsm"
TRACK8_SOURCE="$STATE8_RUN/inputs/upstream/solver_track.xsm"
PRE9_SOURCE="$STATE9_RUN/state9_pre_return.xsm"
AX8_SOURCE="$STATE9_RUN/inputs/upstream/state8_axial.xsm"
TRACK9_SOURCE="$STATE9_RUN/inputs/upstream/solver_track.xsm"

# Reuse only the already-published Ganlib build chain.  The reader itself
# links no Dragon or SPOT object.
GANLIB_LIBRARY="$GANLIB_RUN/inputs/libGanlib.a"
GANLIB_MODULES="$GANLIB_RUN/inputs/ganlib_modules"
FC=${FC:-gfortran}
FC_PATH=$(command -v "$FC")

EXPECTED_PRE8_SHA256=c7a8a21863b00051f41b035721a5a2ab65c7ee7a0d18c5c474506551f0b6fb2a
EXPECTED_AX7_SHA256=1c675b4bbd32d30aeae56edbe3a65a46fa9369f0391183e2637716e061657c56
EXPECTED_PRE9_SHA256=653798ef24dc226819d795d66bdb112ec3726b37512b85f1c3f1e1da0121d7e9
EXPECTED_AX8_SHA256=bc6d0536ba9847b0ebc034df79b6bc9b403d451e573fe28e17d5f155a39e55c4
EXPECTED_TRACK_SHA256=101ba0ad64c91723fdeb002e62c6226347fcfaeff188e125d699d70e113febc7
EXPECTED_GANLIB_SHA256=18f2eeb58e7d3c483ab513d6283c5b93a57fcc6e9a9505fca0948653ce84fabb
EXPECTED_STATE8_INPUT_MANIFEST_SHA256=d04e3232053f2b40a2132f989192b3efcbe14f9f2f8f387672ed2e738bb33863
EXPECTED_STATE8_ARTIFACT_MANIFEST_SHA256=7fabcf6cfffdb293aaa83f8f323e02fbac44a17f14c60c43bd9e5535931f4f6a
EXPECTED_STATE9_INPUT_MANIFEST_SHA256=d72f81b9da49435ba5baa006ff62af3c4d026db449e319742a38bc44714ce0be
EXPECTED_STATE9_ARTIFACT_MANIFEST_SHA256=d7f259341e545ae35986a2f50f2009a6bbef65493a5e0336747c2a5fccdb64cf
EXPECTED_GANLIB_INPUT_MANIFEST_SHA256=cc7f0c1175a35145fd8396060a5ba4a24fdfa3411e341f00325428581e3c1d25
EXPECTED_GANLIB_ARTIFACT_MANIFEST_SHA256=ca10044d3b843a78d93ffc66160be16ab0dd2a2a0961ed960b7b682f719006a5

for input in \
  "$SOURCE" \
  "$REDUCER" \
  "$CHECKER" \
  "$RUNNER" \
  "$SYMLINK_CHECKER" \
  "$FC_PATH" \
  "$GANLIB_LIBRARY" \
  "$PRE8_SOURCE" \
  "$AX7_SOURCE" \
  "$TRACK8_SOURCE" \
  "$PRE9_SOURCE" \
  "$AX8_SOURCE" \
  "$TRACK9_SOURCE" \
  "$STATE8_RUN/input_manifest.sha256" \
  "$STATE8_RUN/artifact_manifest.sha256" \
  "$STATE8_RUN/symlink_manifest.txt" \
  "$STATE8_RUN/check.log" \
  "$STATE9_RUN/input_manifest.sha256" \
  "$STATE9_RUN/artifact_manifest.sha256" \
  "$STATE9_RUN/symlink_manifest.txt" \
  "$STATE9_RUN/check.log" \
  "$GANLIB_RUN/input_manifest.sha256" \
  "$GANLIB_RUN/artifact_manifest.sha256" \
  "$GANLIB_RUN/symlink_manifest.txt" \
  "$GANLIB_RUN/check.log"
do
  test -f "$input"
done
test -d "$GANLIB_MODULES"
test -x "$FC_PATH"
for input in \
  "$GANLIB_LIBRARY" "$PRE8_SOURCE" "$AX7_SOURCE" "$TRACK8_SOURCE" \
  "$PRE9_SOURCE" "$AX8_SOURCE" "$TRACK9_SOURCE"
do
  test ! -L "$input"
done
test -f "$GANLIB_MODULES/ganlib.mod"
test "$(find "$GANLIB_MODULES" -type f -name '*.mod' | wc -l | tr -d ' ')" -gt 0
test -z "$(find "$GANLIB_MODULES" -type l -name '*.mod' -print)"
cmp "$TRACK8_SOURCE" "$TRACK9_SOURCE"

test "$(sha256sum "$PRE8_SOURCE" | awk '{print $1}')" = "$EXPECTED_PRE8_SHA256"
test "$(sha256sum "$AX7_SOURCE" | awk '{print $1}')" = "$EXPECTED_AX7_SHA256"
test "$(sha256sum "$PRE9_SOURCE" | awk '{print $1}')" = "$EXPECTED_PRE9_SHA256"
test "$(sha256sum "$AX8_SOURCE" | awk '{print $1}')" = "$EXPECTED_AX8_SHA256"
test "$(sha256sum "$TRACK8_SOURCE" | awk '{print $1}')" = "$EXPECTED_TRACK_SHA256"
test "$(sha256sum "$GANLIB_LIBRARY" | awk '{print $1}')" = "$EXPECTED_GANLIB_SHA256"
test "$(sha256sum "$STATE8_RUN/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE8_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$STATE8_RUN/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE8_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$STATE9_RUN/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE9_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$STATE9_RUN/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE9_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$GANLIB_RUN/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_GANLIB_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$GANLIB_RUN/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_GANLIB_ARTIFACT_MANIFEST_SHA256"

SOURCE_START_SHA256=$(sha256sum "$SOURCE" | awk '{print $1}')
REDUCER_START_SHA256=$(sha256sum "$REDUCER" | awk '{print $1}')
CHECKER_START_SHA256=$(sha256sum "$CHECKER" | awk '{print $1}')
RUNNER_START_SHA256=$(sha256sum "$RUNNER" | awk '{print $1}')
SYMLINK_CHECKER_START_SHA256=$(sha256sum "$SYMLINK_CHECKER" | awk '{print $1}')

mkdir -p "$ARTIFACTS"
test ! -e "$RUN"
test ! -L "$RUN"
test ! -e "$PREVIOUS"
test ! -L "$PREVIOUS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another raw-XSM RHS audit owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if test "$status" -ne 0; then
    echo "RAW-XSM RHS AUDIT FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p \
  "$RUN/inputs/xsm" \
  "$RUN/inputs/ganlib_modules" \
  "$RUN/inputs/upstream" \
  "$RUN/run_a" \
  "$RUN/run_b"

# Verify every upstream package before copying from it.
for package in "$STATE8_RUN" "$STATE9_RUN" "$GANLIB_RUN"
do
  label=${package##*/}
  (
    cd "$package"
    sha256sum -c input_manifest.sha256 > "$RUN/${label}_input_check.log"
    sha256sum -c artifact_manifest.sha256 > "$RUN/${label}_artifact_check.log"
    test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
      "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
    python3 "$SYMLINK_CHECKER" --internal-only \
      "$package" "$package/symlink_manifest.txt" \
      > "$RUN/${label}_symlink_check.log"
  )
done

# Freeze all scientific inputs as ordinary files; publication has no live
# link to an earlier evidence directory.
cp "$PRE8_SOURCE" "$RUN/inputs/xsm/state8_pre_return.xsm"
cp "$AX7_SOURCE" "$RUN/inputs/xsm/state7_axial.xsm"
cp "$PRE9_SOURCE" "$RUN/inputs/xsm/state9_pre_return.xsm"
cp "$AX8_SOURCE" "$RUN/inputs/xsm/state8_axial.xsm"
cp "$TRACK8_SOURCE" "$RUN/inputs/xsm/solver_track.xsm"
cp "$SOURCE" "$RUN/inputs/"
cp "$REDUCER" "$RUN/inputs/"
cp "$CHECKER" "$RUN/inputs/"
cp "$RUNNER" "$RUN/inputs/"
cp "$SYMLINK_CHECKER" "$RUN/inputs/"
cp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
cp "$GANLIB_MODULES"/*.mod "$RUN/inputs/ganlib_modules/"

for generation in 8 9
do
  package="$ARTIFACTS/level5-checkpoint-state${generation}"
  cp "$package/input_manifest.sha256" \
    "$RUN/inputs/upstream/state${generation}_input_manifest.sha256"
  cp "$package/artifact_manifest.sha256" \
    "$RUN/inputs/upstream/state${generation}_artifact_manifest.sha256"
  cp "$package/symlink_manifest.txt" \
    "$RUN/inputs/upstream/state${generation}_symlink_manifest.txt"
  cp "$package/check.log" "$RUN/inputs/upstream/state${generation}_check.log"
done
cp "$GANLIB_RUN/input_manifest.sha256" \
  "$RUN/inputs/upstream/ganlib_input_manifest.sha256"
cp "$GANLIB_RUN/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/ganlib_artifact_manifest.sha256"
cp "$GANLIB_RUN/symlink_manifest.txt" \
  "$RUN/inputs/upstream/ganlib_symlink_manifest.txt"
cp "$GANLIB_RUN/check.log" "$RUN/inputs/upstream/ganlib_check.log"

for input in \
  "$RUN/inputs/xsm/state8_pre_return.xsm" \
  "$RUN/inputs/xsm/state7_axial.xsm" \
  "$RUN/inputs/xsm/state9_pre_return.xsm" \
  "$RUN/inputs/xsm/state8_axial.xsm" \
  "$RUN/inputs/xsm/solver_track.xsm" \
  "$RUN/inputs/libGanlib.a"
do
  test -f "$input"
  test ! -L "$input"
done
cmp "$PRE8_SOURCE" "$RUN/inputs/xsm/state8_pre_return.xsm"
cmp "$AX7_SOURCE" "$RUN/inputs/xsm/state7_axial.xsm"
cmp "$PRE9_SOURCE" "$RUN/inputs/xsm/state9_pre_return.xsm"
cmp "$AX8_SOURCE" "$RUN/inputs/xsm/state8_axial.xsm"
cmp "$TRACK8_SOURCE" "$RUN/inputs/xsm/solver_track.xsm"
cmp "$TRACK9_SOURCE" "$RUN/inputs/xsm/solver_track.xsm"
cmp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
cmp "$SOURCE" "$RUN/inputs/raw_xsm_rhs.f90"
cmp "$REDUCER" "$RUN/inputs/reduce_raw_xsm_rhs.py"
cmp "$CHECKER" "$RUN/inputs/check_raw_xsm_rhs.py"
cmp "$RUNNER" "$RUN/inputs/run_raw_xsm_rhs.sh"
cmp "$SYMLINK_CHECKER" "$RUN/inputs/check_symlink_manifest.py"
test "$(sha256sum "$RUN/inputs/raw_xsm_rhs.f90" | awk '{print $1}')" = "$SOURCE_START_SHA256"
test "$(sha256sum "$RUN/inputs/reduce_raw_xsm_rhs.py" | awk '{print $1}')" = "$REDUCER_START_SHA256"
test "$(sha256sum "$RUN/inputs/check_raw_xsm_rhs.py" | awk '{print $1}')" = "$CHECKER_START_SHA256"
test "$(sha256sum "$RUN/inputs/run_raw_xsm_rhs.sh" | awk '{print $1}')" = "$RUNNER_START_SHA256"
test "$(sha256sum "$RUN/inputs/check_symlink_manifest.py" | awk '{print $1}')" = "$SYMLINK_CHECKER_START_SHA256"
for module in "$GANLIB_MODULES"/*.mod
do
  cmp "$module" "$RUN/inputs/ganlib_modules/${module##*/}"
done
test -z "$(find "$RUN/inputs/ganlib_modules" -type l -print)"

# Reject a mutating or solver-capable reader before execution.  LCMSIX is
# read-only navigation and is intentionally permitted.
if rg -qi '\b(LCMPUT|LCMPDL|LCMPPD|LCMPPL|LCMPTC|LCMPLC|LCMEQU|LCMDEL|LCMEXP|REDPUT)[[:space:]]*\(' \
  "$RUN/inputs/raw_xsm_rhs.f90"; then
  echo "raw-XSM RHS reader contains a forbidden mutation" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(call[[:space:]]+)?(SPO[A-Z0-9_]*|SPOT[A-Z0-9_]*|ASM|FLU|DRAGON)[[:space:]]*[:(]' \
  "$RUN/inputs/raw_xsm_rhs.f90"; then
  echo "raw-XSM RHS reader contains a forbidden solver call" >&2
  exit 2
fi
if ! rg -qi "LCMLEN[[:space:]]*\([^\n]*['\"]SCAT00['\"]" \
  "$RUN/inputs/raw_xsm_rhs.f90"; then
  echo "raw-XSM RHS reader does not query dynamic SCAT00 lengths" >&2
  exit 2
fi
if ! rg -qi 'allocatable[^\n]*scat' "$RUN/inputs/raw_xsm_rhs.f90"; then
  echo "raw-XSM RHS reader lacks dynamic scattering storage" >&2
  exit 2
fi
if rg -qi '\bscat[a-z0-9_]*[[:space:]]*\([[:space:]]*[0-9]+[[:space:]]*\)' \
  "$RUN/inputs/raw_xsm_rhs.f90"; then
  echo "raw-XSM RHS reader contains fixed-size scattering storage" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(from|import)[[:space:]]+(requests|urllib|socket|subprocess)\b' \
  "$RUN/inputs/reduce_raw_xsm_rhs.py"; then
  echo "raw-XSM RHS reducer contains an external execution or network dependency" >&2
  exit 2
fi
LCMOP_COUNT=$(rg -ic 'call[[:space:]]+LCMOP[[:space:]]*\(' \
  "$RUN/inputs/raw_xsm_rhs.f90" || true)
READ_ONLY_LCMOP_COUNT=$(rg -ic \
  'call[[:space:]]+LCMOP[[:space:]]*\([^,]+,[^,]+,[[:space:]]*2[[:space:]]*,[[:space:]]*2[[:space:]]*,[[:space:]]*0[[:space:]]*\)' \
  "$RUN/inputs/raw_xsm_rhs.f90" || true)
LCMOP_COUNT=${LCMOP_COUNT:-0}
READ_ONLY_LCMOP_COUNT=${READ_ONLY_LCMOP_COUNT:-0}
test "$LCMOP_COUNT" -ge 1
test "$READ_ONLY_LCMOP_COUNT" -eq "$LCMOP_COUNT"
LCMCL_COUNT=$(rg -ic 'call[[:space:]]+LCMCL[[:space:]]*\(' \
  "$RUN/inputs/raw_xsm_rhs.f90" || true)
KEEP_LCMCL_COUNT=$(rg -ic \
  'call[[:space:]]+LCMCL[[:space:]]*\([^,]+,[[:space:]]*1[[:space:]]*\)' \
  "$RUN/inputs/raw_xsm_rhs.f90" || true)
LCMCL_COUNT=${LCMCL_COUNT:-0}
KEEP_LCMCL_COUNT=${KEEP_LCMCL_COUNT:-0}
test "$LCMCL_COUNT" -ge 1
test "$KEEP_LCMCL_COUNT" -eq "$LCMCL_COUNT"

BUILD_FLAGS="-std=f2008 -O0 -ffp-contract=off -fno-fast-math"
{
  echo "FC=$FC_PATH"
  "$FC_PATH" --version | head -1
  echo "FLAGS=$BUILD_FLAGS"
  echo "LINK_LIBRARY=inputs/libGanlib.a"
  echo "LINK_EXTRA=-lstdc++"
  echo "GANLIB_PROVENANCE=level5-raw-xsm-feedback (verified before freeze)"
  uname -a
} > "$RUN/build_environment.txt"

"$FC_PATH" -std=f2008 -O0 -ffp-contract=off -fno-fast-math \
  -I "$RUN/inputs/ganlib_modules" \
  "$RUN/inputs/raw_xsm_rhs.f90" \
  "$RUN/inputs/libGanlib.a" -lstdc++ \
  -o "$RUN/inputs/raw_xsm_rhs" \
  > "$RUN/build.log" 2> "$RUN/build.err"
test ! -s "$RUN/build.err"
test -x "$RUN/inputs/raw_xsm_rhs"
nm "$RUN/inputs/raw_xsm_rhs" > "$RUN/nm.log"
if rg -qi 'spole1|spoleqa|spoleak|spoconv|spoproj|spofsrc|spofchk|spotreffs|spot_leakage|[[:space:]]dragon([[:space:]]|$)' \
  "$RUN/nm.log"; then
  echo "Ganlib-only RHS reader contains a forbidden SPOT/Dragon symbol" >&2
  exit 2
fi
if command -v otool >/dev/null 2>&1; then
  otool -L "$RUN/inputs/raw_xsm_rhs" > "$RUN/dynamic_libraries.log"
fi

# Hash the live provenance separately.  Replays consume only regular files
# under inputs/, but publication also rejects a source race.
(
  sha256sum \
    "$SOURCE" "$REDUCER" "$CHECKER" "$RUNNER" "$SYMLINK_CHECKER" \
    "$PRE8_SOURCE" "$AX7_SOURCE" "$TRACK8_SOURCE" \
    "$PRE9_SOURCE" "$AX8_SOURCE" "$TRACK9_SOURCE" \
    "$GANLIB_LIBRARY" \
    "$STATE8_RUN/input_manifest.sha256" \
    "$STATE8_RUN/artifact_manifest.sha256" \
    "$STATE8_RUN/symlink_manifest.txt" "$STATE8_RUN/check.log" \
    "$STATE9_RUN/input_manifest.sha256" \
    "$STATE9_RUN/artifact_manifest.sha256" \
    "$STATE9_RUN/symlink_manifest.txt" "$STATE9_RUN/check.log" \
    "$GANLIB_RUN/input_manifest.sha256" \
    "$GANLIB_RUN/artifact_manifest.sha256" \
    "$GANLIB_RUN/symlink_manifest.txt" "$GANLIB_RUN/check.log"
  find "$GANLIB_MODULES" -type f -name '*.mod' -exec sha256sum {} \; | sort
) > "$RUN/upstream_sources.sha256"

MODULE_COUNT=$(find "$RUN/inputs/ganlib_modules" -type f -name '*.mod' \
  | wc -l | tr -d ' ')
(
  cd "$RUN"
  find inputs -type f -exec sha256sum {} \; | sort > input_manifest.sha256
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" -eq "$((24 + MODULE_COUNT))"
  sha256sum -c input_manifest.sha256 > input_manifest_check.log
)

{
  echo "MODE=Ganlib-only read-only frozen radial source/RHS decomposition"
  echo "DRAGON_EXECUTED=NO"
  echo "TRANSPORT_SOLVES=0"
  echo "X10_EXECUTED=NO"
  echo "EMPIRICAL_COEFFICIENTS=0"
  echo "RELAXATION_COEFFICIENTS=0"
  echo "PRE8_SHA256=$EXPECTED_PRE8_SHA256"
  echo "AX7_SHA256=$EXPECTED_AX7_SHA256"
  echo "PRE9_SHA256=$EXPECTED_PRE9_SHA256"
  echo "AX8_SHA256=$EXPECTED_AX8_SHA256"
  echo "TRACK_SHA256=$EXPECTED_TRACK_SHA256"
  echo "GANLIB_SHA256=$EXPECTED_GANLIB_SHA256"
  echo "GANLIB_MODULE_COUNT=$MODULE_COUNT"
  echo "OUTPUTS=cells.tsv plane_group.tsv plane.tsv group.tsv"
  echo "ARCHIVED_REPEATS=2 isolated output directories; tables and stdout compared bytewise"
  echo "CHECKER_LIVE_REPEATS=2 temporary isolated output directories"
  echo "TOTAL_READER_EXECUTIONS=4"
  echo "INTERPRETATION=stored source/RHS decomposition and association only; no response or causal coefficient"
} > "$RUN/run_environment.txt"

for branch in run_a run_b
do
  (
    cd "$RUN"
    inputs/raw_xsm_rhs \
      inputs/xsm/state7_axial.xsm \
      inputs/xsm/solver_track.xsm \
      inputs/xsm/state8_pre_return.xsm \
      inputs/xsm/state8_axial.xsm \
      inputs/xsm/state9_pre_return.xsm \
      "$branch" > "${branch}.log" 2> "${branch}.err"
  )
  test ! -s "$RUN/${branch}.err"
  test "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 -type f | wc -l | tr -d ' ')" -eq 1
  test -z "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 ! -type f -print)"
  test -s "$RUN/$branch/cells.tsv"
  python3 "$RUN/inputs/reduce_raw_xsm_rhs.py" \
    "$RUN/$branch/cells.tsv" "$RUN/$branch" \
    > "$RUN/${branch}.reduce.log" 2> "$RUN/${branch}.reduce.err"
  test ! -s "$RUN/${branch}.reduce.err"
  test "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 -type f | wc -l | tr -d ' ')" -eq 4
  for table in cells.tsv plane_group.tsv plane.tsv group.tsv
  do
    test -s "$RUN/$branch/$table"
  done
done

cmp "$RUN/run_a.log" "$RUN/run_b.log"
cmp "$RUN/run_a.reduce.log" "$RUN/run_b.reduce.log"
for table in cells.tsv plane_group.tsv plane.tsv group.tsv
do
  cmp "$RUN/run_a/$table" "$RUN/run_b/$table"
done

python3 "$RUN/inputs/check_raw_xsm_rhs.py" \
  --source "$RUN/inputs/raw_xsm_rhs.f90" \
  --verifier "$RUN/inputs/raw_xsm_rhs" \
  --reducer "$RUN/inputs/reduce_raw_xsm_rhs.py" \
  --pre8 "$RUN/inputs/xsm/state8_pre_return.xsm" \
  --ax7 "$RUN/inputs/xsm/state7_axial.xsm" \
  --pre9 "$RUN/inputs/xsm/state9_pre_return.xsm" \
  --ax8 "$RUN/inputs/xsm/state8_axial.xsm" \
  --track "$RUN/inputs/xsm/solver_track.xsm" \
  --run-a "$RUN/run_a" \
  --run-b "$RUN/run_b" \
  --log-a "$RUN/run_a.log" \
  --log-b "$RUN/run_b.log" \
  --reduce-log-a "$RUN/run_a.reduce.log" \
  --reduce-log-b "$RUN/run_b.reduce.log" \
  > "$RUN/check.log"
cat "$RUN/check.log"

# Publication is conditional on immutable inputs, exact provenance, complete
# manifests, and an empty symlink inventory.
(
  cd "$RUN"
  sha256sum -c input_manifest.sha256 > input_manifest_post_check.log
  cmp "$SOURCE" inputs/raw_xsm_rhs.f90
  cmp "$REDUCER" inputs/reduce_raw_xsm_rhs.py
  cmp "$CHECKER" inputs/check_raw_xsm_rhs.py
  cmp "$RUNNER" inputs/run_raw_xsm_rhs.sh
  cmp "$SYMLINK_CHECKER" inputs/check_symlink_manifest.py
  cmp "$PRE8_SOURCE" inputs/xsm/state8_pre_return.xsm
  cmp "$AX7_SOURCE" inputs/xsm/state7_axial.xsm
  cmp "$PRE9_SOURCE" inputs/xsm/state9_pre_return.xsm
  cmp "$AX8_SOURCE" inputs/xsm/state8_axial.xsm
  cmp "$TRACK8_SOURCE" inputs/xsm/solver_track.xsm
  cmp "$TRACK9_SOURCE" inputs/xsm/solver_track.xsm
  cmp "$GANLIB_LIBRARY" inputs/libGanlib.a
  for module in "$GANLIB_MODULES"/*.mod
  do
    cmp "$module" "inputs/ganlib_modules/${module##*/}"
  done
  find . -type l -print | sort | while IFS= read -r link; do
    echo "$link -> $(readlink "$link")"
  done > symlink_manifest.txt
  python3 inputs/check_symlink_manifest.py --internal-only \
    . symlink_manifest.txt > symlink_manifest_check.log
  test ! -s symlink_manifest.txt
  sha256sum -c upstream_sources.sha256 > publication_upstream_sources_check.log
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
  python3 inputs/check_symlink_manifest.py --internal-only \
    . symlink_manifest.txt > /dev/null
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
  sha256sum -c upstream_sources.sha256 > /dev/null
); then
  post_publish_ok=0
fi
if test "$post_publish_ok" -ne 1; then
  FAILED="$ARTIFACTS/.level5-raw-xsm-rhs-post-publish-failed-${STAMP}-$$"
  mv "$FINAL" "$FAILED"
  RUN="$FAILED"
  if test -e "$PREVIOUS"; then
    mv "$PREVIOUS" "$FINAL"
  fi
  exit 2
fi

rm -rf "$PREVIOUS"
echo "RAW-XSM RHS AUDIT PUBLISHED: $FINAL"
