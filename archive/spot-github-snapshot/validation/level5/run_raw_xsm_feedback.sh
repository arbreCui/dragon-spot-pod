#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE

ARTIFACTS="$ROOT/validation/artifacts"
STATE8_RUN="$ARTIFACTS/level5-checkpoint-state8"
STATE9_RUN="$ARTIFACTS/level5-checkpoint-state9"
RAW_XSM_RUN="$ARTIFACTS/level5-raw-xsm-leak-span"
FINAL="$ARTIFACTS/level5-raw-xsm-feedback"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-raw-xsm-feedback-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-raw-xsm-feedback.lock"
PREVIOUS="$ARTIFACTS/.level5-raw-xsm-feedback.previous-$$"

SOURCE="$ROOT/validation/level5/raw_xsm_feedback.f90"
CHECKER="$ROOT/validation/level5/check_raw_xsm_feedback.py"
RUNNER="$ROOT/validation/level5/run_raw_xsm_feedback.sh"
SYMLINK_CHECKER="$ROOT/validation/check_symlink_manifest.py"

# Use only already-frozen, accepted state handoffs.  x7 and x8 are the
# regular upstream copies embedded in the next accepted continuation; x9 is
# the byte-identical completed output of the two state-nine compare branches.
STATE7_SOURCE="$STATE8_RUN/inputs/upstream/state7_complete.xsm"
STATE8_SOURCE="$STATE9_RUN/inputs/upstream/state8_complete.xsm"
STATE9_SOURCE_A="$STATE9_RUN/compare_a/state9_complete.xsm"
STATE9_SOURCE_B="$STATE9_RUN/compare_b/state9_complete.xsm"

# Reuse the independently published Ganlib-only build chain.  No Dragon or
# SPOT object is an input to this diagnostic.
GANLIB_LIBRARY="$RAW_XSM_RUN/inputs/libGanlib.a"
GANLIB_MODULES="$RAW_XSM_RUN/inputs/ganlib_modules"
FC=${FC:-gfortran}
FC_PATH=$(command -v "$FC")

# These are the accepted, already-published handoffs.  Pin their content, not
# merely their path, so a later replacement of an upstream package cannot
# silently redefine this diagnostic.
EXPECTED_STATE7_SHA256=3826c951231efaa3b01d1e44a2fc9229e52b4034a7b92e4426102bb8f4c53fb8
EXPECTED_STATE8_SHA256=269723248e7d87f4134341b499064d5634b86259b0b1d34f60e1d3bda319d14c
EXPECTED_STATE9_SHA256=e0445048375a1474d541718589cdff2aca743c86334698ab8ebead86cb4fdd12
EXPECTED_GANLIB_SHA256=18f2eeb58e7d3c483ab513d6283c5b93a57fcc6e9a9505fca0948653ce84fabb
EXPECTED_STATE8_INPUT_MANIFEST_SHA256=d04e3232053f2b40a2132f989192b3efcbe14f9f2f8f387672ed2e738bb33863
EXPECTED_STATE8_ARTIFACT_MANIFEST_SHA256=7fabcf6cfffdb293aaa83f8f323e02fbac44a17f14c60c43bd9e5535931f4f6a
EXPECTED_STATE9_INPUT_MANIFEST_SHA256=d72f81b9da49435ba5baa006ff62af3c4d026db449e319742a38bc44714ce0be
EXPECTED_STATE9_ARTIFACT_MANIFEST_SHA256=d7f259341e545ae35986a2f50f2009a6bbef65493a5e0336747c2a5fccdb64cf
EXPECTED_RAW_XSM_INPUT_MANIFEST_SHA256=b0686181d5a5e774cfefb36650ddce93efaca6fadbdfe9f51c0d6e6227887720
EXPECTED_RAW_XSM_ARTIFACT_MANIFEST_SHA256=1217f68e73d65c95c211692cf4a4895708bce10c998f27cc54907991892d3abf

for input in \
  "$SOURCE" \
  "$CHECKER" \
  "$RUNNER" \
  "$SYMLINK_CHECKER" \
  "$FC_PATH" \
  "$GANLIB_LIBRARY" \
  "$STATE7_SOURCE" \
  "$STATE8_SOURCE" \
  "$STATE9_SOURCE_A" \
  "$STATE9_SOURCE_B" \
  "$STATE8_RUN/input_manifest.sha256" \
  "$STATE8_RUN/artifact_manifest.sha256" \
  "$STATE8_RUN/symlink_manifest.txt" \
  "$STATE8_RUN/check.log" \
  "$STATE8_RUN/inputs/check_symlink_manifest.py" \
  "$STATE8_RUN/compare_a/state8_complete.xsm" \
  "$STATE8_RUN/compare_b/state8_complete.xsm" \
  "$STATE9_RUN/input_manifest.sha256" \
  "$STATE9_RUN/artifact_manifest.sha256" \
  "$STATE9_RUN/symlink_manifest.txt" \
  "$STATE9_RUN/check.log" \
  "$STATE9_RUN/inputs/check_symlink_manifest.py" \
  "$RAW_XSM_RUN/input_manifest.sha256" \
  "$RAW_XSM_RUN/artifact_manifest.sha256" \
  "$RAW_XSM_RUN/symlink_manifest.txt" \
  "$RAW_XSM_RUN/check.log" \
  "$RAW_XSM_RUN/inputs/check_symlink_manifest.py"
do
  test -f "$input"
done
test -d "$GANLIB_MODULES"
test ! -L "$GANLIB_LIBRARY"
test ! -L "$STATE7_SOURCE"
test ! -L "$STATE8_SOURCE"
test ! -L "$STATE9_SOURCE_A"
test ! -L "$STATE9_SOURCE_B"
test -x "$FC_PATH"
test "$(find "$GANLIB_MODULES" -type f -name '*.mod' | wc -l | tr -d ' ')" \
  -gt 0
test -z "$(find "$GANLIB_MODULES" -type l -name '*.mod' -print)"
test -f "$GANLIB_MODULES/ganlib.mod"
cmp "$STATE8_RUN/compare_a/state8_complete.xsm" \
  "$STATE8_RUN/compare_b/state8_complete.xsm"
cmp "$STATE8_RUN/compare_a/state8_complete.xsm" "$STATE8_SOURCE"
cmp "$STATE9_SOURCE_A" "$STATE9_SOURCE_B"
test "$(sha256sum "$STATE7_SOURCE" | awk '{print $1}')" = \
  "$EXPECTED_STATE7_SHA256"
test "$(sha256sum "$STATE8_SOURCE" | awk '{print $1}')" = \
  "$EXPECTED_STATE8_SHA256"
test "$(sha256sum "$STATE9_SOURCE_A" | awk '{print $1}')" = \
  "$EXPECTED_STATE9_SHA256"
test "$(sha256sum "$GANLIB_LIBRARY" | awk '{print $1}')" = \
  "$EXPECTED_GANLIB_SHA256"
test "$(sha256sum "$STATE8_RUN/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE8_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$STATE8_RUN/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE8_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$STATE9_RUN/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE9_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$STATE9_RUN/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE9_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$RAW_XSM_RUN/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_RAW_XSM_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$RAW_XSM_RUN/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_RAW_XSM_ARTIFACT_MANIFEST_SHA256"
SOURCE_START_SHA256=$(sha256sum "$SOURCE" | awk '{print $1}')
CHECKER_START_SHA256=$(sha256sum "$CHECKER" | awk '{print $1}')
RUNNER_START_SHA256=$(sha256sum "$RUNNER" | awk '{print $1}')
SYMLINK_CHECKER_START_SHA256=$(sha256sum "$SYMLINK_CHECKER" | awk '{print $1}')

mkdir -p "$ARTIFACTS"
test ! -e "$RUN"
test ! -L "$RUN"
test ! -e "$PREVIOUS"
test ! -L "$PREVIOUS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another raw-XSM feedback audit owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if test "$status" -ne 0; then
    echo "RAW-XSM FEEDBACK AUDIT FAILED; partial evidence retained at $RUN" >&2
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

# First prove that all three published evidence packages used below are
# intact.  The state packages establish the accepted x7/x8/x9 lineage; the
# earlier raw-XSM package establishes the Ganlib-only build provenance.
(
  cd "$STATE8_RUN"
  sha256sum -c input_manifest.sha256 \
    > "$RUN/upstream_state8_input_check.log"
  sha256sum -c artifact_manifest.sha256 \
    > "$RUN/upstream_state8_artifact_check.log"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 \
      | wc -l | tr -d ' ')"
  python3 "$SYMLINK_CHECKER" --internal-only \
    "$STATE8_RUN" "$STATE8_RUN/symlink_manifest.txt" \
    > "$RUN/upstream_state8_symlink_check.log"
)
(
  cd "$STATE9_RUN"
  sha256sum -c input_manifest.sha256 \
    > "$RUN/upstream_state9_input_check.log"
  sha256sum -c artifact_manifest.sha256 \
    > "$RUN/upstream_state9_artifact_check.log"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 \
      | wc -l | tr -d ' ')"
  python3 "$SYMLINK_CHECKER" --internal-only \
    "$STATE9_RUN" "$STATE9_RUN/symlink_manifest.txt" \
    > "$RUN/upstream_state9_symlink_check.log"
)
(
  cd "$RAW_XSM_RUN"
  sha256sum -c input_manifest.sha256 \
    > "$RUN/upstream_raw_xsm_input_check.log"
  sha256sum -c artifact_manifest.sha256 \
    > "$RUN/upstream_raw_xsm_artifact_check.log"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 \
      | wc -l | tr -d ' ')"
  python3 "$SYMLINK_CHECKER" --internal-only \
    "$RAW_XSM_RUN" "$RAW_XSM_RUN/symlink_manifest.txt" \
    > "$RUN/upstream_raw_xsm_symlink_check.log"
)

# Freeze every scientific input as a regular file.  The published artifact
# therefore remains replayable without any live symlink to an earlier run.
cp "$STATE7_SOURCE" "$RUN/inputs/xsm/state7_complete.xsm"
cp "$STATE8_SOURCE" "$RUN/inputs/xsm/state8_complete.xsm"
cp "$STATE9_SOURCE_A" "$RUN/inputs/xsm/state9_complete.xsm"
cp "$SOURCE" "$RUN/inputs/"
cp "$CHECKER" "$RUN/inputs/"
cp "$RUNNER" "$RUN/inputs/"
cp "$SYMLINK_CHECKER" "$RUN/inputs/"
cp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
cp "$GANLIB_MODULES"/*.mod "$RUN/inputs/ganlib_modules/"

cp "$STATE8_RUN/input_manifest.sha256" \
  "$RUN/inputs/upstream/state8_input_manifest.sha256"
cp "$STATE8_RUN/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/state8_artifact_manifest.sha256"
cp "$STATE8_RUN/symlink_manifest.txt" \
  "$RUN/inputs/upstream/state8_symlink_manifest.txt"
cp "$STATE8_RUN/check.log" "$RUN/inputs/upstream/state8_check.log"
cp "$STATE9_RUN/input_manifest.sha256" \
  "$RUN/inputs/upstream/state9_input_manifest.sha256"
cp "$STATE9_RUN/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/state9_artifact_manifest.sha256"
cp "$STATE9_RUN/symlink_manifest.txt" \
  "$RUN/inputs/upstream/state9_symlink_manifest.txt"
cp "$STATE9_RUN/check.log" "$RUN/inputs/upstream/state9_check.log"
cp "$RAW_XSM_RUN/input_manifest.sha256" \
  "$RUN/inputs/upstream/raw_xsm_input_manifest.sha256"
cp "$RAW_XSM_RUN/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/raw_xsm_artifact_manifest.sha256"
cp "$RAW_XSM_RUN/symlink_manifest.txt" \
  "$RUN/inputs/upstream/raw_xsm_symlink_manifest.txt"
cp "$RAW_XSM_RUN/check.log" "$RUN/inputs/upstream/raw_xsm_check.log"

cmp "$STATE8_RUN/input_manifest.sha256" \
  "$RUN/inputs/upstream/state8_input_manifest.sha256"
cmp "$STATE8_RUN/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/state8_artifact_manifest.sha256"
cmp "$STATE8_RUN/symlink_manifest.txt" \
  "$RUN/inputs/upstream/state8_symlink_manifest.txt"
cmp "$STATE8_RUN/check.log" "$RUN/inputs/upstream/state8_check.log"
cmp "$STATE9_RUN/input_manifest.sha256" \
  "$RUN/inputs/upstream/state9_input_manifest.sha256"
cmp "$STATE9_RUN/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/state9_artifact_manifest.sha256"
cmp "$STATE9_RUN/symlink_manifest.txt" \
  "$RUN/inputs/upstream/state9_symlink_manifest.txt"
cmp "$STATE9_RUN/check.log" "$RUN/inputs/upstream/state9_check.log"
cmp "$RAW_XSM_RUN/input_manifest.sha256" \
  "$RUN/inputs/upstream/raw_xsm_input_manifest.sha256"
cmp "$RAW_XSM_RUN/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/raw_xsm_artifact_manifest.sha256"
cmp "$RAW_XSM_RUN/symlink_manifest.txt" \
  "$RUN/inputs/upstream/raw_xsm_symlink_manifest.txt"
cmp "$RAW_XSM_RUN/check.log" "$RUN/inputs/upstream/raw_xsm_check.log"
test "$(sha256sum "$RUN/inputs/upstream/state8_input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE8_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$RUN/inputs/upstream/state8_artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE8_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$RUN/inputs/upstream/state9_input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE9_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$RUN/inputs/upstream/state9_artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE9_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$RUN/inputs/upstream/raw_xsm_input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_RAW_XSM_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$RUN/inputs/upstream/raw_xsm_artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_RAW_XSM_ARTIFACT_MANIFEST_SHA256"
for module in "$GANLIB_MODULES"/*.mod
do
  cmp "$module" "$RUN/inputs/ganlib_modules/${module##*/}"
done

for frozen in \
  "$RUN/inputs/xsm/state7_complete.xsm" \
  "$RUN/inputs/xsm/state8_complete.xsm" \
  "$RUN/inputs/xsm/state9_complete.xsm" \
  "$RUN/inputs/libGanlib.a"
do
  test -f "$frozen"
  test ! -L "$frozen"
done
cmp "$STATE7_SOURCE" "$RUN/inputs/xsm/state7_complete.xsm"
cmp "$STATE8_SOURCE" "$RUN/inputs/xsm/state8_complete.xsm"
cmp "$STATE9_SOURCE_A" "$RUN/inputs/xsm/state9_complete.xsm"
cmp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
cmp "$SOURCE" "$RUN/inputs/raw_xsm_feedback.f90"
cmp "$CHECKER" "$RUN/inputs/check_raw_xsm_feedback.py"
cmp "$RUNNER" "$RUN/inputs/run_raw_xsm_feedback.sh"
cmp "$SYMLINK_CHECKER" "$RUN/inputs/check_symlink_manifest.py"
test "$(sha256sum "$RUN/inputs/raw_xsm_feedback.f90" | awk '{print $1}')" = \
  "$SOURCE_START_SHA256"
test "$(sha256sum "$RUN/inputs/check_raw_xsm_feedback.py" | awk '{print $1}')" = \
  "$CHECKER_START_SHA256"
test "$(sha256sum "$RUN/inputs/run_raw_xsm_feedback.sh" | awk '{print $1}')" = \
  "$RUNNER_START_SHA256"
test "$(sha256sum "$RUN/inputs/check_symlink_manifest.py" | awk '{print $1}')" = \
  "$SYMLINK_CHECKER_START_SHA256"
test "$(sha256sum "$RUN/inputs/xsm/state7_complete.xsm" | awk '{print $1}')" = \
  "$EXPECTED_STATE7_SHA256"
test "$(sha256sum "$RUN/inputs/xsm/state8_complete.xsm" | awk '{print $1}')" = \
  "$EXPECTED_STATE8_SHA256"
test "$(sha256sum "$RUN/inputs/xsm/state9_complete.xsm" | awk '{print $1}')" = \
  "$EXPECTED_STATE9_SHA256"
test "$(sha256sum "$RUN/inputs/libGanlib.a" | awk '{print $1}')" = \
  "$EXPECTED_GANLIB_SHA256"
SOURCE_MODULE_COUNT=$(find "$GANLIB_MODULES" -type f -name '*.mod' \
  | wc -l | tr -d ' ')
FROZEN_MODULE_COUNT=$(find "$RUN/inputs/ganlib_modules" -type f \
  -name '*.mod' | wc -l | tr -d ' ')
test "$FROZEN_MODULE_COUNT" -eq "$SOURCE_MODULE_COUNT"
test -z "$(find "$RUN/inputs/ganlib_modules" -type l -print)"

# Reject an accidental mutating XSM reader before it is ever executed.  The
# Python checker repeats and strengthens this source/binary contract.  LCMSIX
# is navigation and is intentionally not classified as a write operation.
if rg -qi '\b(LCMPUT|LCMPDL|LCMPPD|LCMPPL|LCMPTC|LCMPLC|LCMEQU|LCMDEL|LCMEXP|REDPUT)[[:space:]]*\(' \
  "$RUN/inputs/raw_xsm_feedback.f90"; then
  echo "raw-XSM feedback reader contains a forbidden mutation" >&2
  exit 2
fi
LCMOP_COUNT=$(rg -ic \
  'call[[:space:]]+LCMOP[[:space:]]*\(' \
  "$RUN/inputs/raw_xsm_feedback.f90" || true)
READ_ONLY_LCMOP_COUNT=$(rg -ic \
  'call[[:space:]]+LCMOP[[:space:]]*\([^,]+,[^,]+,[[:space:]]*2[[:space:]]*,[[:space:]]*2[[:space:]]*,[[:space:]]*0[[:space:]]*\)' \
  "$RUN/inputs/raw_xsm_feedback.f90" || true)
LCMOP_COUNT=${LCMOP_COUNT:-0}
READ_ONLY_LCMOP_COUNT=${READ_ONLY_LCMOP_COUNT:-0}
test "$LCMOP_COUNT" -ge 1
test "$READ_ONLY_LCMOP_COUNT" -eq "$LCMOP_COUNT"
LCMCL_COUNT=$(rg -ic \
  'call[[:space:]]+LCMCL[[:space:]]*\(' \
  "$RUN/inputs/raw_xsm_feedback.f90" || true)
KEEP_LCMCL_COUNT=$(rg -ic \
  'call[[:space:]]+LCMCL[[:space:]]*\([^,]+,[[:space:]]*1[[:space:]]*\)' \
  "$RUN/inputs/raw_xsm_feedback.f90" || true)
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
  echo "GANLIB_PROVENANCE=level5-raw-xsm-leak-span (verified before freeze)"
  uname -a
} > "$RUN/build_environment.txt"

"$FC_PATH" -std=f2008 -O0 -ffp-contract=off -fno-fast-math \
  -I "$RUN/inputs/ganlib_modules" \
  "$RUN/inputs/raw_xsm_feedback.f90" \
  "$RUN/inputs/libGanlib.a" -lstdc++ \
  -o "$RUN/inputs/raw_xsm_feedback" \
  > "$RUN/build.log" 2> "$RUN/build.err"
test ! -s "$RUN/build.err"
test -x "$RUN/inputs/raw_xsm_feedback"
nm "$RUN/inputs/raw_xsm_feedback" > "$RUN/nm.log"
if rg -qi 'spole1|spoleqa|spoleak|spoconv|spot_leakage|[[:space:]]dragon([[:space:]]|$)' \
  "$RUN/nm.log"; then
  echo "Ganlib-only feedback reader contains a forbidden SPOT/Dragon symbol" >&2
  exit 2
fi
if command -v otool >/dev/null 2>&1; then
  otool -L "$RUN/inputs/raw_xsm_feedback" \
    > "$RUN/dynamic_libraries.log"
fi

# Record the exact live sources used for this publication.  This is a
# provenance/race check only; replay consumes the regular copies under inputs.
(
  sha256sum \
    "$SOURCE" \
    "$CHECKER" \
    "$RUNNER" \
    "$SYMLINK_CHECKER" \
    "$STATE8_RUN/input_manifest.sha256" \
    "$STATE8_RUN/artifact_manifest.sha256" \
    "$STATE8_RUN/symlink_manifest.txt" \
    "$STATE8_RUN/check.log" \
    "$STATE7_SOURCE" \
    "$STATE8_RUN/compare_a/state8_complete.xsm" \
    "$STATE8_RUN/compare_b/state8_complete.xsm" \
    "$STATE9_RUN/input_manifest.sha256" \
    "$STATE9_RUN/artifact_manifest.sha256" \
    "$STATE9_RUN/symlink_manifest.txt" \
    "$STATE9_RUN/check.log" \
    "$STATE8_SOURCE" \
    "$STATE9_SOURCE_A" \
    "$STATE9_SOURCE_B" \
    "$RAW_XSM_RUN/input_manifest.sha256" \
    "$RAW_XSM_RUN/artifact_manifest.sha256" \
    "$RAW_XSM_RUN/symlink_manifest.txt" \
    "$RAW_XSM_RUN/check.log" \
    "$GANLIB_LIBRARY"
  find "$GANLIB_MODULES" -type f -name '*.mod' -exec sha256sum {} \; | sort
) > "$RUN/upstream_sources.sha256"

MODULE_COUNT=$FROZEN_MODULE_COUNT
(
  cd "$RUN"
  find inputs -type f -exec sha256sum {} \; | sort > input_manifest.sha256
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" \
    -eq "$((21 + MODULE_COUNT))"
  sha256sum -c input_manifest.sha256 > input_manifest_check.log
)

{
  echo "MODE=Ganlib-only read-only raw-XSM diagnostic"
  echo "DRAGON_EXECUTED=NO"
  echo "TRANSPORT_SOLVES=0"
  echo "STATE7_SHA256=$(sha256sum "$RUN/inputs/xsm/state7_complete.xsm" | awk '{print $1}')"
  echo "STATE8_SHA256=$(sha256sum "$RUN/inputs/xsm/state8_complete.xsm" | awk '{print $1}')"
  echo "STATE9_SHA256=$(sha256sum "$RUN/inputs/xsm/state9_complete.xsm" | awk '{print $1}')"
  echo "GANLIB_SHA256=$(sha256sum "$RUN/inputs/libGanlib.a" | awk '{print $1}')"
  echo "GANLIB_MODULE_COUNT=$MODULE_COUNT"
  echo "OUTPUTS=cells.tsv plane_group.tsv plane_region.tsv group.tsv"
  echo "ARCHIVED_REPEATS=2 isolated output directories; tables and stdout compared bytewise"
  echo "CHECKER_LIVE_REPEATS=2 temporary isolated output directories"
  echo "TOTAL_READER_EXECUTIONS=4"
  echo "INTERPRETATION=signed co-localization and residual attribution only; no causal coefficient"
} > "$RUN/run_environment.txt"

for branch in run_a run_b
do
  (
    cd "$RUN"
    inputs/raw_xsm_feedback \
      inputs/xsm/state7_complete.xsm \
      inputs/xsm/state8_complete.xsm \
      inputs/xsm/state9_complete.xsm \
      "$branch" > "${branch}.log" 2> "${branch}.err"
  )
  test ! -s "$RUN/${branch}.err"
  test "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 -type f \
    | wc -l | tr -d ' ')" -eq 4
  test -z "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 ! -type f -print)"
  for table in cells.tsv plane_group.tsv plane_region.tsv group.tsv
  do
    test -s "$RUN/$branch/$table"
  done
done

cmp "$RUN/run_a.log" "$RUN/run_b.log"
for table in cells.tsv plane_group.tsv plane_region.tsv group.tsv
do
  cmp "$RUN/run_a/$table" "$RUN/run_b/$table"
done

python3 "$RUN/inputs/check_raw_xsm_feedback.py" \
  --source "$RUN/inputs/raw_xsm_feedback.f90" \
  --verifier "$RUN/inputs/raw_xsm_feedback" \
  --state7 "$RUN/inputs/xsm/state7_complete.xsm" \
  --state8 "$RUN/inputs/xsm/state8_complete.xsm" \
  --state9 "$RUN/inputs/xsm/state9_complete.xsm" \
  --run-a "$RUN/run_a" \
  --run-b "$RUN/run_b" \
  --log-a "$RUN/run_a.log" \
  --log-b "$RUN/run_b.log" \
  --state8-check "$RUN/inputs/upstream/state8_check.log" \
  --state9-check "$RUN/inputs/upstream/state9_check.log" \
  > "$RUN/check.log"
cat "$RUN/check.log"

# A reader or checker that changed any frozen input cannot be published.
(
  cd "$RUN"
  sha256sum -c input_manifest.sha256 > input_manifest_post_check.log
  cmp "$SOURCE" inputs/raw_xsm_feedback.f90
  cmp "$CHECKER" inputs/check_raw_xsm_feedback.py
  cmp "$RUNNER" inputs/run_raw_xsm_feedback.sh
  cmp "$SYMLINK_CHECKER" inputs/check_symlink_manifest.py
  cmp "$STATE7_SOURCE" inputs/xsm/state7_complete.xsm
  cmp "$STATE8_SOURCE" inputs/xsm/state8_complete.xsm
  cmp "$STATE9_SOURCE_A" inputs/xsm/state9_complete.xsm
  cmp "$STATE9_SOURCE_B" inputs/xsm/state9_complete.xsm
  cmp "$GANLIB_LIBRARY" inputs/libGanlib.a
  cmp "$STATE8_RUN/input_manifest.sha256" \
    inputs/upstream/state8_input_manifest.sha256
  cmp "$STATE8_RUN/artifact_manifest.sha256" \
    inputs/upstream/state8_artifact_manifest.sha256
  cmp "$STATE8_RUN/symlink_manifest.txt" \
    inputs/upstream/state8_symlink_manifest.txt
  cmp "$STATE8_RUN/check.log" inputs/upstream/state8_check.log
  cmp "$STATE9_RUN/input_manifest.sha256" \
    inputs/upstream/state9_input_manifest.sha256
  cmp "$STATE9_RUN/artifact_manifest.sha256" \
    inputs/upstream/state9_artifact_manifest.sha256
  cmp "$STATE9_RUN/symlink_manifest.txt" \
    inputs/upstream/state9_symlink_manifest.txt
  cmp "$STATE9_RUN/check.log" inputs/upstream/state9_check.log
  cmp "$RAW_XSM_RUN/input_manifest.sha256" \
    inputs/upstream/raw_xsm_input_manifest.sha256
  cmp "$RAW_XSM_RUN/artifact_manifest.sha256" \
    inputs/upstream/raw_xsm_artifact_manifest.sha256
  cmp "$RAW_XSM_RUN/symlink_manifest.txt" \
    inputs/upstream/raw_xsm_symlink_manifest.txt
  cmp "$RAW_XSM_RUN/check.log" inputs/upstream/raw_xsm_check.log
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
  sha256sum -c upstream_sources.sha256 \
    > publication_upstream_sources_check.log
  find . -type f ! -name artifact_manifest.sha256 \
    -exec sha256sum {} \; | sort > artifact_manifest.sha256
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 \
      | wc -l | tr -d ' ')"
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

# Recheck the sealed package and the live provenance after the atomic rename,
# without creating or modifying any file under the published directory.  This
# keeps artifact_manifest.sha256 a complete inventory of every regular file
# except the manifest itself.
post_publish_ok=1
if ! (
  cd "$FINAL"
  sha256sum -c input_manifest.sha256 > /dev/null
  sha256sum -c artifact_manifest.sha256 > /dev/null
  python3 inputs/check_symlink_manifest.py --internal-only \
    . symlink_manifest.txt > /dev/null
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 \
      | wc -l | tr -d ' ')"
  sha256sum -c upstream_sources.sha256 > /dev/null
); then
  post_publish_ok=0
fi
if test "$post_publish_ok" -ne 1; then
  FAILED="$ARTIFACTS/.level5-raw-xsm-feedback-post-publish-failed-${STAMP}-$$"
  mv "$FINAL" "$FAILED"
  RUN="$FAILED"
  if test -e "$PREVIOUS"; then
    mv "$PREVIOUS" "$FINAL"
  fi
  exit 2
fi

rm -rf "$PREVIOUS"
echo "RAW-XSM FEEDBACK AUDIT PUBLISHED: $FINAL"
