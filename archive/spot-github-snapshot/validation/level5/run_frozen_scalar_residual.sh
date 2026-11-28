#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export PYTHONDONTWRITEBYTECODE OMP_NUM_THREADS

ARTIFACTS="$ROOT/validation/artifacts"
RHS_RUN="$ARTIFACTS/level5-raw-xsm-rhs"
STATE8_RUN="$ARTIFACTS/level5-checkpoint-state8"
STATE9_RUN="$ARTIFACTS/level5-checkpoint-state9"
FINAL="$ARTIFACTS/level5-frozen-scalar-residual"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-frozen-scalar-residual-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-frozen-scalar-residual.lock"
PREVIOUS="$ARTIFACTS/.level5-frozen-scalar-residual.previous-$$"

DECK="$ROOT/validation/level5/rebuild_frozen_scalar_residual.x2m"
SOURCE="$ROOT/validation/level5/raw_frozen_scalar_residual.f90"
REDUCER="$ROOT/validation/level5/reduce_frozen_scalar_residual.py"
CHECKER="$ROOT/validation/level5/check_frozen_scalar_residual.py"
RUNNER="$ROOT/validation/level5/run_frozen_scalar_residual.sh"
SYMLINK_CHECKER="$ROOT/validation/check_symlink_manifest.py"

# The two 217 MiB pre-return archives are already sealed by the accepted RHS
# artifact. They are linked only while each assembly replay is running and are
# never copied into this derived package. All smaller scientific inputs are
# frozen as ordinary files below.
PRE8_SOURCE="$RHS_RUN/inputs/xsm/state8_pre_return.xsm"
PRE9_SOURCE="$RHS_RUN/inputs/xsm/state9_pre_return.xsm"
TRACK_SOURCE="$RHS_RUN/inputs/xsm/solver_track.xsm"
AX8_SOURCE="$STATE8_RUN/state8_axial.xsm"
AX9_SOURCE="$STATE9_RUN/state9_axial.xsm"
DRAGON_SOURCE="$STATE9_RUN/inputs/Dragon"
GANLIB_LIBRARY="$RHS_RUN/inputs/libGanlib.a"
GANLIB_MODULES="$RHS_RUN/inputs/ganlib_modules"

# Freeze the implementation records that define the no-solve reconstruction,
# rank-one assembly, archived scalar balance, and final-source reconstruction.
SPOPOD_SOURCE="$STATE9_RUN/contract/src/SPOPOD.f90"
SPOASM_SOURCE="$STATE9_RUN/inputs/SPOASM.f"
SPOLIB_SOURCE="$STATE9_RUN/inputs/SPOLIB.f90"
SPOGBAL_SOURCE="$STATE9_RUN/inputs/SPOGBAL.f90"
FLU2DR_SOURCE="$STATE9_RUN/inputs/FLU2DR.f"

EXPECTED_PRE8_SHA256=c7a8a21863b00051f41b035721a5a2ab65c7ee7a0d18c5c474506551f0b6fb2a
EXPECTED_PRE9_SHA256=653798ef24dc226819d795d66bdb112ec3726b37512b85f1c3f1e1da0121d7e9
EXPECTED_TRACK_SHA256=101ba0ad64c91723fdeb002e62c6226347fcfaeff188e125d699d70e113febc7
EXPECTED_AX8_SHA256=bc6d0536ba9847b0ebc034df79b6bc9b403d451e573fe28e17d5f155a39e55c4
EXPECTED_AX9_SHA256=0819ebacd58358ec3d5cac0724757c683f2fe1cfcd863a2a8d44f2bb0532752f
EXPECTED_DRAGON_SHA256=b383bac0fd95e240258b0d9ea633bdd7e8cc2358e716e45aa358539a616465e3
EXPECTED_GANLIB_SHA256=18f2eeb58e7d3c483ab513d6283c5b93a57fcc6e9a9505fca0948653ce84fabb
EXPECTED_RHS_INPUT_MANIFEST_SHA256=4658fa735f1ed338b63d716743ef53b87288452bc1a5a435c40114f587585288
EXPECTED_RHS_ARTIFACT_MANIFEST_SHA256=67a7d848ad0459bc95a4f1b48ebb0a208f3c1740753d1fea96ebdea2445d9de9
EXPECTED_STATE8_INPUT_MANIFEST_SHA256=d04e3232053f2b40a2132f989192b3efcbe14f9f2f8f387672ed2e738bb33863
EXPECTED_STATE8_ARTIFACT_MANIFEST_SHA256=7fabcf6cfffdb293aaa83f8f323e02fbac44a17f14c60c43bd9e5535931f4f6a
EXPECTED_STATE9_INPUT_MANIFEST_SHA256=d72f81b9da49435ba5baa006ff62af3c4d026db449e319742a38bc44714ce0be
EXPECTED_STATE9_ARTIFACT_MANIFEST_SHA256=d7f259341e545ae35986a2f50f2009a6bbef65493a5e0336747c2a5fccdb64cf
EXPECTED_SPOPOD_SHA256=dd5c1c5b2a7c379a9d3f4e334e322ad6e16090d067f12154fb7611d5e7f7acc3
EXPECTED_SPOASM_SHA256=f48fdb33374057a50b2e7eff387bb7aa4c2cd4d0700d07c2ec95fcf64782bfa7
EXPECTED_SPOLIB_SHA256=6618e66082a278330456bd711c000b13629f9479a564897d698bcd9a5397ac6b
EXPECTED_SPOGBAL_SHA256=b37a6fd435ea3cbd2639506ca5da83986cff033979caec9b0c085883bda2218d
EXPECTED_FLU2DR_SHA256=9c82fbecbfcbd5637ab3cd2d38ccfd5bbb6a3a575ebfb8089a9ae99f66ec6841

FC=${FC:-gfortran}
FC_PATH=$(command -v "$FC")
PYTHON=${PYTHON:-python3}
PYTHON_PATH=$(command -v "$PYTHON")

for input in \
  "$DECK" "$SOURCE" "$REDUCER" "$CHECKER" "$RUNNER" \
  "$SYMLINK_CHECKER" "$PRE8_SOURCE" "$PRE9_SOURCE" "$TRACK_SOURCE" \
  "$AX8_SOURCE" "$AX9_SOURCE" "$DRAGON_SOURCE" "$GANLIB_LIBRARY" \
  "$RHS_RUN/input_manifest.sha256" \
  "$RHS_RUN/artifact_manifest.sha256" \
  "$RHS_RUN/symlink_manifest.txt" "$RHS_RUN/check.log" \
  "$STATE8_RUN/input_manifest.sha256" \
  "$STATE8_RUN/artifact_manifest.sha256" \
  "$STATE8_RUN/symlink_manifest.txt" "$STATE8_RUN/check.log" \
  "$STATE9_RUN/input_manifest.sha256" \
  "$STATE9_RUN/artifact_manifest.sha256" \
  "$STATE9_RUN/symlink_manifest.txt" "$STATE9_RUN/check.log" \
  "$SPOPOD_SOURCE" "$SPOASM_SOURCE" "$SPOLIB_SOURCE" \
  "$SPOGBAL_SOURCE" "$FLU2DR_SOURCE"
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
test -x "$DRAGON_SOURCE"

test "$(sha256sum "$PRE8_SOURCE" | awk '{print $1}')" = "$EXPECTED_PRE8_SHA256"
test "$(sha256sum "$PRE9_SOURCE" | awk '{print $1}')" = "$EXPECTED_PRE9_SHA256"
test "$(sha256sum "$TRACK_SOURCE" | awk '{print $1}')" = "$EXPECTED_TRACK_SHA256"
test "$(sha256sum "$AX8_SOURCE" | awk '{print $1}')" = "$EXPECTED_AX8_SHA256"
test "$(sha256sum "$AX9_SOURCE" | awk '{print $1}')" = "$EXPECTED_AX9_SHA256"
test "$(sha256sum "$DRAGON_SOURCE" | awk '{print $1}')" = "$EXPECTED_DRAGON_SHA256"
test "$(sha256sum "$GANLIB_LIBRARY" | awk '{print $1}')" = "$EXPECTED_GANLIB_SHA256"
test "$(sha256sum "$RHS_RUN/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_RHS_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$RHS_RUN/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_RHS_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$STATE8_RUN/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE8_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$STATE8_RUN/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE8_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$STATE9_RUN/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE9_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$STATE9_RUN/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_STATE9_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$SPOPOD_SOURCE" | awk '{print $1}')" = "$EXPECTED_SPOPOD_SHA256"
test "$(sha256sum "$SPOASM_SOURCE" | awk '{print $1}')" = "$EXPECTED_SPOASM_SHA256"
test "$(sha256sum "$SPOLIB_SOURCE" | awk '{print $1}')" = "$EXPECTED_SPOLIB_SHA256"
test "$(sha256sum "$SPOGBAL_SOURCE" | awk '{print $1}')" = "$EXPECTED_SPOGBAL_SHA256"
test "$(sha256sum "$FLU2DR_SOURCE" | awk '{print $1}')" = "$EXPECTED_FLU2DR_SHA256"
rg -q '^LEVEL5 RAW-XSM RHS PASS:' "$RHS_RUN/check.log"
rg -q '^LEVEL5 STATE8 PASS' "$STATE8_RUN/check.log"
rg -q '^LEVEL5 STATE9 PASS' "$STATE9_RUN/check.log"

mkdir -p "$ARTIFACTS"
test ! -e "$RUN"
test ! -L "$RUN"
test ! -e "$PREVIOUS"
test ! -L "$PREVIOUS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another frozen scalar-residual audit owns $LOCK" >&2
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
    echo "FROZEN SCALAR-RESIDUAL AUDIT FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p \
  "$RUN/inputs/xsm" \
  "$RUN/inputs/ganlib_modules" \
  "$RUN/inputs/upstream" \
  "$RUN/inputs/contract" \
  "$RUN/run_a" "$RUN/run_b"

# Verify every complete upstream package, including an exact input/artifact
# file census and the full live symlink census, before selecting any member.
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
for generation in 8 9
do
  package="$ARTIFACTS/level5-checkpoint-state${generation}"
  (
    cd "$package"
    sha256sum -c input_manifest.sha256 \
      > "$RUN/state${generation}_input_check.log"
    sha256sum -c artifact_manifest.sha256 \
      > "$RUN/state${generation}_artifact_check.log"
    test "$(wc -l < input_manifest.sha256 | tr -d ' ')" = \
      "$(find inputs contract -type f | wc -l | tr -d ' ')"
    test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
      "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
    "$PYTHON_PATH" "$SYMLINK_CHECKER" --internal-only \
      "$package" "$package/symlink_manifest.txt" \
      > "$RUN/state${generation}_symlink_check.log"
  )
done

# Freeze the small replay set. The two pre-return archives deliberately do
# not appear under inputs/; their digests and complete parent manifests do.
cp "$DECK" "$RUN/inputs/rebuild_frozen_scalar_residual.x2m"
cp "$SOURCE" "$RUN/inputs/raw_frozen_scalar_residual.f90"
cp "$REDUCER" "$RUN/inputs/reduce_frozen_scalar_residual.py"
cp "$CHECKER" "$RUN/inputs/check_frozen_scalar_residual.py"
cp "$RUNNER" "$RUN/inputs/run_frozen_scalar_residual.sh"
cp "$SYMLINK_CHECKER" "$RUN/inputs/check_symlink_manifest.py"
cp "$TRACK_SOURCE" "$RUN/inputs/xsm/solver_track.xsm"
cp "$AX8_SOURCE" "$RUN/inputs/xsm/state8_axial.xsm"
cp "$AX9_SOURCE" "$RUN/inputs/xsm/state9_axial.xsm"
cp "$DRAGON_SOURCE" "$RUN/inputs/Dragon"
cp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
cp "$GANLIB_MODULES"/*.mod "$RUN/inputs/ganlib_modules/"
cp "$SPOPOD_SOURCE" "$RUN/inputs/contract/SPOPOD.f90"
cp "$SPOASM_SOURCE" "$RUN/inputs/contract/SPOASM.f"
cp "$SPOLIB_SOURCE" "$RUN/inputs/contract/SPOLIB.f90"
cp "$SPOGBAL_SOURCE" "$RUN/inputs/contract/SPOGBAL.f90"
cp "$FLU2DR_SOURCE" "$RUN/inputs/contract/FLU2DR.f"

cp "$RHS_RUN/input_manifest.sha256" \
  "$RUN/inputs/upstream/rhs_input_manifest.sha256"
cp "$RHS_RUN/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/rhs_artifact_manifest.sha256"
cp "$RHS_RUN/symlink_manifest.txt" \
  "$RUN/inputs/upstream/rhs_symlink_manifest.txt"
cp "$RHS_RUN/check.log" "$RUN/inputs/upstream/rhs_check.log"
for generation in 8 9
do
  package="$ARTIFACTS/level5-checkpoint-state${generation}"
  cp "$package/input_manifest.sha256" \
    "$RUN/inputs/upstream/state${generation}_input_manifest.sha256"
  cp "$package/artifact_manifest.sha256" \
    "$RUN/inputs/upstream/state${generation}_artifact_manifest.sha256"
  cp "$package/symlink_manifest.txt" \
    "$RUN/inputs/upstream/state${generation}_symlink_manifest.txt"
  cp "$package/check.log" \
    "$RUN/inputs/upstream/state${generation}_check.log"
done

cmp "$DECK" "$RUN/inputs/rebuild_frozen_scalar_residual.x2m"
cmp "$SOURCE" "$RUN/inputs/raw_frozen_scalar_residual.f90"
cmp "$REDUCER" "$RUN/inputs/reduce_frozen_scalar_residual.py"
cmp "$CHECKER" "$RUN/inputs/check_frozen_scalar_residual.py"
cmp "$RUNNER" "$RUN/inputs/run_frozen_scalar_residual.sh"
cmp "$SYMLINK_CHECKER" "$RUN/inputs/check_symlink_manifest.py"
cmp "$TRACK_SOURCE" "$RUN/inputs/xsm/solver_track.xsm"
cmp "$AX8_SOURCE" "$RUN/inputs/xsm/state8_axial.xsm"
cmp "$AX9_SOURCE" "$RUN/inputs/xsm/state9_axial.xsm"
cmp "$DRAGON_SOURCE" "$RUN/inputs/Dragon"
cmp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
cmp "$SPOPOD_SOURCE" "$RUN/inputs/contract/SPOPOD.f90"
cmp "$SPOASM_SOURCE" "$RUN/inputs/contract/SPOASM.f"
cmp "$SPOLIB_SOURCE" "$RUN/inputs/contract/SPOLIB.f90"
cmp "$SPOGBAL_SOURCE" "$RUN/inputs/contract/SPOGBAL.f90"
cmp "$FLU2DR_SOURCE" "$RUN/inputs/contract/FLU2DR.f"
for module in "$GANLIB_MODULES"/*.mod
do
  cmp "$module" "$RUN/inputs/ganlib_modules/${module##*/}"
done
test -z "$(find "$RUN/inputs" -type l -print)"
test ! -e "$RUN/inputs/xsm/state8_pre_return.xsm"
test ! -e "$RUN/inputs/xsm/state9_pre_return.xsm"

# Pin every live source, selected scientific input, complete upstream seal,
# implementation record, and Ganlib module around all executable work.
(
  sha256sum \
    "$DECK" "$SOURCE" "$REDUCER" "$CHECKER" "$RUNNER" \
    "$SYMLINK_CHECKER" "$PRE8_SOURCE" "$PRE9_SOURCE" "$TRACK_SOURCE" \
    "$AX8_SOURCE" "$AX9_SOURCE" "$DRAGON_SOURCE" "$GANLIB_LIBRARY" \
    "$RHS_RUN/input_manifest.sha256" \
    "$RHS_RUN/artifact_manifest.sha256" \
    "$RHS_RUN/symlink_manifest.txt" "$RHS_RUN/check.log" \
    "$STATE8_RUN/input_manifest.sha256" \
    "$STATE8_RUN/artifact_manifest.sha256" \
    "$STATE8_RUN/symlink_manifest.txt" "$STATE8_RUN/check.log" \
    "$STATE9_RUN/input_manifest.sha256" \
    "$STATE9_RUN/artifact_manifest.sha256" \
    "$STATE9_RUN/symlink_manifest.txt" "$STATE9_RUN/check.log" \
    "$SPOPOD_SOURCE" "$SPOASM_SOURCE" "$SPOLIB_SOURCE" \
    "$SPOGBAL_SOURCE" "$FLU2DR_SOURCE"
  find "$GANLIB_MODULES" -type f -name '*.mod' -exec sha256sum {} \; | sort
) > "$RUN/upstream_sources.sha256"
sha256sum -c "$RUN/upstream_sources.sha256" \
  > "$RUN/upstream_sources_initial_check.log"

# The deck is limited to two frozen RECOVER -> SPOLIB -> rank-one ASM paths.
# Counts match executable assignments, not MODULE declarations or comments.
test "$(rg -c ':=[[:space:]]*RECOVER:' "$RUN/inputs/rebuild_frozen_scalar_residual.x2m")" -eq 2
test "$(rg -c ':=[[:space:]]*SPOLIB:' "$RUN/inputs/rebuild_frozen_scalar_residual.x2m")" -eq 2
test "$(rg -c ':=[[:space:]]*ASM:' "$RUN/inputs/rebuild_frozen_scalar_residual.x2m")" -eq 2
test "$(rg -c 'SPOD[[:space:]]+1' "$RUN/inputs/rebuild_frozen_scalar_residual.x2m")" -eq 2
test "$(rg -c ':=[[:space:]]*DELETE:' "$RUN/inputs/rebuild_frozen_scalar_residual.x2m")" -eq 1
if rg -qi '\b(FLU[A-Z0-9_]*|SPOT|SPOLEAK|SPOPROJ|SPOCONV|SPOPHYS|SPOGBAL|SPOFSRC|SpotRefFS)[[:space:]]*:' \
  "$RUN/inputs/rebuild_frozen_scalar_residual.x2m"; then
  echo "frozen scalar deck contains a forbidden solve, balance, or feedback call" >&2
  exit 2
fi
if rg -qi '\b(X10|ALPHA|OMEGA|DAMP[A-Z0-9_]*|RELAX[A-Z0-9_]*|EMPIR[A-Z0-9_]*|CALIBRAT[A-Z0-9_]*)\b' \
  "$RUN/inputs/rebuild_frozen_scalar_residual.x2m"; then
  echo "frozen scalar deck contains a forbidden empirical control" >&2
  exit 2
fi

# Lock the extractor to Ganlib read-only access. LCMSIX/LCMGID/LCMGIL are
# navigation only; every XSM root must be opened mode 2,2,0 and kept on close.
if rg -qi '\b(LCMPUT|LCMPDL|LCMPPD|LCMPPL|LCMPTC|LCMPLC|LCMEQU|LCMDEL|LCMEXP|REDPUT)[[:space:]]*\(' \
  "$RUN/inputs/raw_frozen_scalar_residual.f90"; then
  echo "frozen scalar reader contains a forbidden Ganlib mutation" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(call[[:space:]]+)?(SPO[A-Z0-9_]*|SPOT[A-Z0-9_]*|ASM|FLU[A-Z0-9_]*|DRAGON)[[:space:]]*[:(]' \
  "$RUN/inputs/raw_frozen_scalar_residual.f90"; then
  echo "frozen scalar reader contains a forbidden solver call" >&2
  exit 2
fi
if rg -qi '\bexecute_command_line[[:space:]]*\(' \
  "$RUN/inputs/raw_frozen_scalar_residual.f90"; then
  echo "frozen scalar reader contains an external execution call" >&2
  exit 2
fi
LCMOP_COUNT=$(rg -ic 'call[[:space:]]+LCMOP[[:space:]]*\(' \
  "$RUN/inputs/raw_frozen_scalar_residual.f90" || true)
READ_ONLY_LCMOP_COUNT=$(rg -ic \
  'call[[:space:]]+LCMOP[[:space:]]*\([^,]+,[^,]+,[[:space:]]*2[[:space:]]*,[[:space:]]*2[[:space:]]*,[[:space:]]*0[[:space:]]*\)' \
  "$RUN/inputs/raw_frozen_scalar_residual.f90" || true)
LCMCL_COUNT=$(rg -ic 'call[[:space:]]+LCMCL[[:space:]]*\(' \
  "$RUN/inputs/raw_frozen_scalar_residual.f90" || true)
KEEP_LCMCL_COUNT=$(rg -ic \
  'call[[:space:]]+LCMCL[[:space:]]*\([^,]+,[[:space:]]*1[[:space:]]*\)' \
  "$RUN/inputs/raw_frozen_scalar_residual.f90" || true)
test "${LCMOP_COUNT:-0}" -ge 1
test "${READ_ONLY_LCMOP_COUNT:-0}" -eq "${LCMOP_COUNT:-0}"
test "${LCMCL_COUNT:-0}" -ge 1
test "${KEEP_LCMCL_COUNT:-0}" -eq "${LCMCL_COUNT:-0}"
for token in \
  raw_cells.tsv raw_basis.tsv SPOT-GBAL SPOT-GBAL-MAX \
  K-EFFECTIVE SCAT00 NJJS00 IJJS00 IPOS00 POD-BASIS
do
  rg -q "$token" "$RUN/inputs/raw_frozen_scalar_residual.f90"
done
if rg -qi '\b(math\.)?(isclose|allclose)[[:space:]]*\(|\b(rel_tol|abs_tol|rtol|atol|alpha|omega|relaxation)[[:space:]]*=' \
  "$RUN/inputs/reduce_frozen_scalar_residual.py" \
  "$RUN/inputs/check_frozen_scalar_residual.py"; then
  echo "scalar residual reduction contains a tolerance or fitted control" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(from|import)[[:space:]]+(requests|urllib|socket)\b' \
  "$RUN/inputs/reduce_frozen_scalar_residual.py" \
  "$RUN/inputs/check_frozen_scalar_residual.py"; then
  echo "scalar residual reduction contains a network dependency" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(from[[:space:]]+reduce_frozen_scalar_residual[[:space:]]+import|import[[:space:]]+reduce_frozen_scalar_residual)\b' \
  "$RUN/inputs/check_frozen_scalar_residual.py"; then
  echo "independent scalar checker imports the reducer implementation" >&2
  exit 2
fi
for source_file in \
  "$RUN/inputs/reduce_frozen_scalar_residual.py" \
  "$RUN/inputs/check_frozen_scalar_residual.py"
do
  rg -q 'Fraction\.from_float' "$source_file"
  rg -Fq 'd_consistent = d_used + mismatch' "$source_file"
  rg -q 'W-orthogonality' "$source_file"
  rg -q 'Pythagoras' "$source_file"
done

BUILD_FLAGS="-std=f2008 -O0 -ffp-contract=off -fno-fast-math -Wall -Wextra -Werror"
{
  echo "FC=$FC_PATH"
  "$FC_PATH" --version | head -1
  echo "FLAGS=$BUILD_FLAGS"
  echo "LINK_LIBRARY=inputs/libGanlib.a"
  echo "LINK_EXTRA=-lstdc++"
  echo "GANLIB_PROVENANCE=level5-raw-xsm-rhs (complete package verified)"
  uname -a
} > "$RUN/build_environment.txt"

"$FC_PATH" -std=f2008 -O0 -ffp-contract=off -fno-fast-math \
  -Wall -Wextra -Werror \
  -I "$RUN/inputs/ganlib_modules" \
  "$RUN/inputs/raw_frozen_scalar_residual.f90" \
  "$RUN/inputs/libGanlib.a" -lstdc++ \
  -o "$RUN/inputs/raw_frozen_scalar_residual" \
  > "$RUN/build.log" 2> "$RUN/build.err"
test ! -s "$RUN/build.err"
test -x "$RUN/inputs/raw_frozen_scalar_residual"
nm "$RUN/inputs/raw_frozen_scalar_residual" > "$RUN/nm.log"
if rg -qi '[[:space:]](spogbal_|spopod_|spoasm_|spolib_|spole[0-9a-z_]*|spoconv_|spoproj_|spofsrc_|spot[a-z0-9_]*|flu[a-z0-9_]*|dragon_)$' \
  "$RUN/nm.log"; then
  echo "Ganlib-only scalar reader contains a forbidden SPOT/FLU/Dragon symbol" >&2
  exit 2
fi
if command -v otool >/dev/null 2>&1; then
  otool -L "$RUN/inputs/raw_frozen_scalar_residual" \
    > "$RUN/dynamic_libraries.log"
fi

(
  cd "$RUN"
  find inputs -type f -exec sha256sum {} \; | sort > input_manifest.sha256
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" = \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  test -z "$(find inputs -type l -print)"
  test ! -e inputs/xsm/state8_pre_return.xsm
  test ! -e inputs/xsm/state9_pre_return.xsm
  sha256sum -c input_manifest.sha256 > input_manifest_check.log
)

{
  echo "MODE=frozen physical-cell P0 scalar-balance residual geometry"
  echo "DRAGON_EXECUTED=inputs/Dragon; RECOVER-SPOLIB-ASM only"
  echo "TRANSPORT_SOLVES=0"
  echo "RADIAL_SOLVES=0"
  echo "AXIAL_SOLVES=0"
  echo "SPOT_EXECUTED=NO"
  echo "FLU_EXECUTED=NO"
  echo "X10_EXECUTED=NO"
  echo "EMPIRICAL_COEFFICIENTS=0"
  echo "RELAXATION_COEFFICIENTS=0"
  echo "USER_TOLERANCES=0"
  echo "SELECTED_RANK=1 (predeclared frozen SPOD space)"
  echo "SPOLIB_CALLS_PER_REBUILD=2"
  echo "TOTAL_SPOLIB_CALLS=4"
  echo "ASM_CALLS_PER_REBUILD=2"
  echo "TOTAL_ASM_CALLS=4"
  echo "ASSEMBLY_REPEATS=2"
  echo "ARCHIVED_READER_REDUCER_REPEATS=2"
  echo "TOTAL_READER_EXECUTIONS=2"
  echo "CHECKER_LIVE_REDUCER_REPEATS=2"
  echo "TOTAL_REDUCER_EXECUTIONS=4"
  echo "PRE_RETURN_XSM_REPUBLISHED=NO"
  echo "PRE8_SHA256=$EXPECTED_PRE8_SHA256"
  echo "PRE9_SHA256=$EXPECTED_PRE9_SHA256"
  echo "TRACK_SHA256=$EXPECTED_TRACK_SHA256"
  echo "AX8_SHA256=$EXPECTED_AX8_SHA256"
  echo "AX9_SHA256=$EXPECTED_AX9_SHA256"
  echo "DRAGON_SHA256=$EXPECTED_DRAGON_SHA256"
  echo "GANLIB_SHA256=$EXPECTED_GANLIB_SHA256"
  echo "RESIDUALS=used,consistent,mismatch"
  echo "PROJECTION=B8 for state8 and B9 for state9; never a combined rank-two space"
  echo "INTERPRETATION=frozen scalar conservation geometry only; no angular transport, true-error, causality, or convergence claim"
} > "$RUN/run_environment.txt"

READER_TABLES="state_meta.tsv geometry.tsv flux_source.tsv currents.tsv operator_xs.tsv radial_operator.tsv raw_basis.tsv pod_meta.tsv fission_xs.tsv scatter_map.tsv scatter_values.tsv raw_cells.tsv group_balance.tsv"
REDUCER_TABLES="block.tsv floor.tsv group.tsv global.tsv"

for branch in run_a run_b
do
  ln -s "$PRE8_SOURCE" "$RUN/$branch/state8_pre_return.xsm"
  ln -s "$PRE9_SOURCE" "$RUN/$branch/state9_pre_return.xsm"
  ln -s ../inputs/xsm/solver_track.xsm "$RUN/$branch/solver_track.xsm"
  (
    cd "$RUN/$branch"
    ../inputs/Dragon < ../inputs/rebuild_frozen_scalar_residual.x2m \
      > "../${branch}.basis.log" 2> "../${branch}.basis.err"
  )
  test ! -s "$RUN/${branch}.basis.err"
  rm \
    "$RUN/$branch/state8_pre_return.xsm" \
    "$RUN/$branch/state9_pre_return.xsm" \
    "$RUN/$branch/solver_track.xsm"
  test -z "$(find "$RUN/$branch" -type l -print)"
  for xsm in \
    basis8_macrolib.xsm basis8_system.xsm \
    basis9_macrolib.xsm basis9_system.xsm
  do
    test -s "$RUN/$branch/$xsm"
    test ! -L "$RUN/$branch/$xsm"
  done
  test "$(rg -c '^>\|LEVEL5-FROZEN-SCALAR-STATE8-COMPLETE' "$RUN/${branch}.basis.log")" -eq 1
  test "$(rg -c '^>\|LEVEL5-FROZEN-SCALAR-STATE9-COMPLETE' "$RUN/${branch}.basis.log")" -eq 1
  test "$(rg -c '^>\|LEVEL5-FROZEN-SCALAR-REBUILD-COMPLETE' "$RUN/${branch}.basis.log")" -eq 1
  test "$(rg -c 'SPOASM: modal ranks across[[:space:]]+370 groups: min=[[:space:]]*1, max=[[:space:]]*1 \(snapshot count=[[:space:]]*3\)' "$RUN/${branch}.basis.log")" -eq 2
  if rg -qi 'kernel error|XABORT|CONVERGENCE NOT REACHED|BEGIN MODULE[[:space:]]*:[[:space:]]*(FLU|SPOT|SPOLEAK|SPOPROJ|SPOCONV|SPOPHYS|SPOGBAL)' \
    "$RUN/${branch}.basis.log"; then
    echo "$branch frozen reconstruction contains a forbidden execution" >&2
    exit 2
  fi

  (
    cd "$RUN"
    inputs/raw_frozen_scalar_residual \
      inputs/xsm/solver_track.xsm \
      inputs/xsm/state8_axial.xsm \
      inputs/xsm/state9_axial.xsm \
      "$branch/basis8_macrolib.xsm" \
      "$branch/basis8_system.xsm" \
      "$branch/basis9_macrolib.xsm" \
      "$branch/basis9_system.xsm" \
      "$branch" > "${branch}.reader.log" 2> "${branch}.reader.err"
  )
  test ! -s "$RUN/${branch}.reader.err"
  test "$(wc -l < "$RUN/${branch}.reader.log" | tr -d ' ')" -eq 4
  rg -q '^RAWFROZEN STATE 8 .* TRANC$' "$RUN/${branch}.reader.log"
  rg -q '^RAWFROZEN STATE 9 .* TRANC$' "$RUN/${branch}.reader.log"
  test "$(sed -n '3p' "$RUN/${branch}.reader.log")" = \
    "RAWFROZEN DIMS 370 480 8 60 3 24 32"
  test "$(sed -n '4p' "$RUN/${branch}.reader.log")" = \
    "RAWFROZEN COMPLETE"
  for table in $READER_TABLES
  do
    test -s "$RUN/$branch/$table"
    test ! -L "$RUN/$branch/$table"
  done
  test "$(wc -l < "$RUN/$branch/raw_cells.tsv" | tr -d ' ')" -eq 355201
  test "$(wc -l < "$RUN/$branch/raw_basis.tsv" | tr -d ' ')" -eq 5921
  test "$(wc -l < "$RUN/$branch/group_balance.tsv" | tr -d ' ')" -eq 741

  "$PYTHON_PATH" "$RUN/inputs/reduce_frozen_scalar_residual.py" \
    "$RUN/$branch/raw_cells.tsv" \
    "$RUN/$branch/raw_basis.tsv" \
    "$RUN/$branch" \
    > "$RUN/${branch}.reduce.log" 2> "$RUN/${branch}.reduce.err"
  test ! -s "$RUN/${branch}.reduce.err"
  test "$(cat "$RUN/${branch}.reduce.log")" = \
    "FROZEN-SCALAR REDUCE COMPLETE states=2 floors=60 groups=370 regions=8 blocks=133200"
  for table in $REDUCER_TABLES
  do
    test -s "$RUN/$branch/$table"
    test ! -L "$RUN/$branch/$table"
  done
  test "$(wc -l < "$RUN/$branch/block.tsv" | tr -d ' ')" -eq 133201
  test "$(wc -l < "$RUN/$branch/floor.tsv" | tr -d ' ')" -eq 361
  test "$(wc -l < "$RUN/$branch/group.tsv" | tr -d ' ')" -eq 2221
  test "$(wc -l < "$RUN/$branch/global.tsv" | tr -d ' ')" -eq 7
  test "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 -type f \
    | wc -l | tr -d ' ')" -eq 21
  test "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 -type f \
    -name '*.tsv' | wc -l | tr -d ' ')" -eq 17
  test -z "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 ! -type f -print)"
done

# Both no-solve assemblies, all direct-reader primitives, and every public
# reduction table must reproduce byte for byte in isolated directories.
for xsm in \
  basis8_macrolib.xsm basis8_system.xsm \
  basis9_macrolib.xsm basis9_system.xsm
do
  cmp "$RUN/run_a/$xsm" "$RUN/run_b/$xsm"
done
cmp "$RUN/run_a.reader.log" "$RUN/run_b.reader.log"
cmp "$RUN/run_a.reduce.log" "$RUN/run_b.reduce.log"
for table in $READER_TABLES $REDUCER_TABLES
do
  cmp "$RUN/run_a/$table" "$RUN/run_b/$table"
done

# The checker imports no reducer implementation. It independently reconstructs
# every public projection table and performs two additional live reducer runs.
"$PYTHON_PATH" "$RUN/inputs/check_frozen_scalar_residual.py" \
  --cells "$RUN/run_a/raw_cells.tsv" \
  --basis "$RUN/run_a/raw_basis.tsv" \
  --primitives-a "$RUN/run_a" \
  --primitives-b "$RUN/run_b" \
  --run-a "$RUN/run_a" \
  --run-b "$RUN/run_b" \
  --reducer "$RUN/inputs/reduce_frozen_scalar_residual.py" \
  --expected-floors 60 --expected-groups 370 --expected-regions 8 \
  > "$RUN/check.log"
test -s "$RUN/check.log"
rg -q '^FROZEN SCALAR CHECK PASS:' "$RUN/check.log"
cat "$RUN/check.log"

# No external or copied input may change. Remove every transient link before
# sealing; the formal artifact has an exact empty symlink manifest.
remove_runtime_links
(
  cd "$RUN"
  sha256sum -c input_manifest.sha256 > input_manifest_post_check.log
  sha256sum -c upstream_sources.sha256 \
    > publication_upstream_sources_check.log
  cmp "$DECK" inputs/rebuild_frozen_scalar_residual.x2m
  cmp "$SOURCE" inputs/raw_frozen_scalar_residual.f90
  cmp "$REDUCER" inputs/reduce_frozen_scalar_residual.py
  cmp "$CHECKER" inputs/check_frozen_scalar_residual.py
  cmp "$RUNNER" inputs/run_frozen_scalar_residual.sh
  cmp "$TRACK_SOURCE" inputs/xsm/solver_track.xsm
  cmp "$AX8_SOURCE" inputs/xsm/state8_axial.xsm
  cmp "$AX9_SOURCE" inputs/xsm/state9_axial.xsm
  cmp "$DRAGON_SOURCE" inputs/Dragon
  cmp "$GANLIB_LIBRARY" inputs/libGanlib.a
  test ! -e inputs/xsm/state8_pre_return.xsm
  test ! -e inputs/xsm/state9_pre_return.xsm
  test "$(find inputs -type f | wc -l | tr -d ' ')" = \
    "$(wc -l < input_manifest.sha256 | tr -d ' ')"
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

# Recheck the sealed package read-only. A failed publication is quarantined,
# the preceding accepted artifact is restored, and the failed evidence stays.
post_publish_ok=1
if ! (
  cd "$FINAL"
  sha256sum -c input_manifest.sha256 > /dev/null
  sha256sum -c artifact_manifest.sha256 > /dev/null
  "$PYTHON_PATH" inputs/check_symlink_manifest.py --internal-only \
    . symlink_manifest.txt > /dev/null
  test ! -s symlink_manifest.txt
  test -z "$(find . -type l -print)"
  test ! -e inputs/xsm/state8_pre_return.xsm
  test ! -e inputs/xsm/state9_pre_return.xsm
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" = \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')"
  sha256sum -c upstream_sources.sha256 > /dev/null
  test "$(sha256sum inputs/xsm/solver_track.xsm | awk '{print $1}')" = \
    "$EXPECTED_TRACK_SHA256"
  test "$(sha256sum inputs/xsm/state8_axial.xsm | awk '{print $1}')" = \
    "$EXPECTED_AX8_SHA256"
  test "$(sha256sum inputs/xsm/state9_axial.xsm | awk '{print $1}')" = \
    "$EXPECTED_AX9_SHA256"
  test "$(sha256sum inputs/Dragon | awk '{print $1}')" = \
    "$EXPECTED_DRAGON_SHA256"
  test "$(sha256sum inputs/libGanlib.a | awk '{print $1}')" = \
    "$EXPECTED_GANLIB_SHA256"
  cmp run_a/basis8_macrolib.xsm run_b/basis8_macrolib.xsm
  cmp run_a/basis8_system.xsm run_b/basis8_system.xsm
  cmp run_a/basis9_macrolib.xsm run_b/basis9_macrolib.xsm
  cmp run_a/basis9_system.xsm run_b/basis9_system.xsm
  test "$(find run_a -mindepth 1 -maxdepth 1 -type f | wc -l | tr -d ' ')" -eq 21
  test "$(find run_b -mindepth 1 -maxdepth 1 -type f | wc -l | tr -d ' ')" -eq 21
  for table in $READER_TABLES $REDUCER_TABLES
  do
    cmp "run_a/$table" "run_b/$table"
  done
  rg -q '^FROZEN SCALAR CHECK PASS:' check.log
); then
  post_publish_ok=0
fi
if test "$post_publish_ok" -ne 1; then
  FAILED="$ARTIFACTS/.level5-frozen-scalar-residual-post-publish-failed-${STAMP}-$$"
  mv "$FINAL" "$FAILED"
  RUN="$FAILED"
  if test -e "$PREVIOUS"; then
    mv "$PREVIOUS" "$FINAL"
  fi
  exit 2
fi

rm -rf "$PREVIOUS"
echo "FROZEN SCALAR-RESIDUAL AUDIT PUBLISHED: $FINAL"
