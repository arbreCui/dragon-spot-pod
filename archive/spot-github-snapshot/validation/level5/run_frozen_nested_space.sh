#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export PYTHONDONTWRITEBYTECODE OMP_NUM_THREADS

ARTIFACTS="$ROOT/validation/artifacts"
PARENT="$ARTIFACTS/level5-frozen-scalar-residual"
RHS_PARENT="$ARTIFACTS/level5-raw-xsm-rhs"
FINAL="$ARTIFACTS/level5-frozen-nested-space"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-frozen-nested-space-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-frozen-nested-space.lock"
PREVIOUS="$ARTIFACTS/.level5-frozen-nested-space.previous-$$"
PUBLISH_STARTED=0
PUBLISH_VERIFIED=0

DECK="$ROOT/validation/level5/rebuild_frozen_spod3_basis.x2m"
SOURCE="$ROOT/validation/level5/raw_xsm_spod3.f90"
REDUCER="$ROOT/validation/level5/reduce_frozen_nested_space.py"
CHECKER="$ROOT/validation/level5/check_frozen_nested_space.py"
TESTER="$ROOT/validation/level5/test_frozen_nested_space.py"
RUNNER="$ROOT/validation/level5/run_frozen_nested_space.sh"
SYMLINK_CHECKER="$ROOT/validation/check_symlink_manifest.py"

CELLS_A="$PARENT/run_a/raw_cells.tsv"
CELLS_B="$PARENT/run_b/raw_cells.tsv"
BASIS_A="$PARENT/run_a/raw_basis.tsv"
BASIS_B="$PARENT/run_b/raw_basis.tsv"
POD_META_A="$PARENT/run_a/pod_meta.tsv"
POD_META_B="$PARENT/run_b/pod_meta.tsv"
TRACK_SOURCE="$PARENT/inputs/xsm/solver_track.xsm"
DRAGON_SOURCE="$PARENT/inputs/Dragon"
GANLIB_LIBRARY="$PARENT/inputs/libGanlib.a"
GANLIB_MODULES="$PARENT/inputs/ganlib_modules"
SPOPOD_SOURCE="$PARENT/inputs/contract/SPOPOD.f90"
SPOASM_SOURCE="$PARENT/inputs/contract/SPOASM.f"
SPOLIB_SOURCE="$PARENT/inputs/contract/SPOLIB.f90"
PRE8_SOURCE="$RHS_PARENT/inputs/xsm/state8_pre_return.xsm"
PRE9_SOURCE="$RHS_PARENT/inputs/xsm/state9_pre_return.xsm"

EXPECTED_PARENT_INPUT_MANIFEST_SHA256=387e5d58f0776be2a513b6a97e14740c8faf6848d818aff207cd34fa51453a82
EXPECTED_PARENT_ARTIFACT_MANIFEST_SHA256=8984fbd196670b20ebb49c4516bff4ed6103cf9eb5b84772e611b020ef445aaa
EXPECTED_RHS_INPUT_MANIFEST_SHA256=4658fa735f1ed338b63d716743ef53b87288452bc1a5a435c40114f587585288
EXPECTED_RHS_ARTIFACT_MANIFEST_SHA256=67a7d848ad0459bc95a4f1b48ebb0a208f3c1740753d1fea96ebdea2445d9de9
EXPECTED_CELLS_SHA256=d3b0a42fe3ffbae5ae74b1c97b12f946eef87f17e04d7c572f8535b86e6ebfb5
EXPECTED_BASIS_SHA256=08f040704cf284156c390c3e4216e17b7e05ef260f01dd88c95102c712057694
EXPECTED_POD_META_SHA256=1cb81fcf40ad5e0ce422a2f3fc718dadcc0d262a85fe619e3ca1e23540809cd0
EXPECTED_TRACK_SHA256=101ba0ad64c91723fdeb002e62c6226347fcfaeff188e125d699d70e113febc7
EXPECTED_DRAGON_SHA256=b383bac0fd95e240258b0d9ea633bdd7e8cc2358e716e45aa358539a616465e3
EXPECTED_GANLIB_SHA256=18f2eeb58e7d3c483ab513d6283c5b93a57fcc6e9a9505fca0948653ce84fabb
EXPECTED_PRE8_SHA256=c7a8a21863b00051f41b035721a5a2ab65c7ee7a0d18c5c474506551f0b6fb2a
EXPECTED_PRE9_SHA256=653798ef24dc226819d795d66bdb112ec3726b37512b85f1c3f1e1da0121d7e9
EXPECTED_SPOPOD_SHA256=dd5c1c5b2a7c379a9d3f4e334e322ad6e16090d067f12154fb7611d5e7f7acc3
EXPECTED_SPOASM_SHA256=f48fdb33374057a50b2e7eff387bb7aa4c2cd4d0700d07c2ec95fcf64782bfa7
EXPECTED_SPOLIB_SHA256=6618e66082a278330456bd711c000b13629f9479a564897d698bcd9a5397ac6b
EXPECTED_PARENT_INPUT_FILES=37
EXPECTED_PARENT_ARTIFACT_FILES=115
EXPECTED_RHS_INPUT_FILES=32
EXPECTED_RHS_ARTIFACT_FILES=71
EXPECTED_INPUT_FILES=33
EXPECTED_REDUCER_LOG='FROZEN-NESTED SPACE COMPLETE states=2 floors=60 groups=370 regions=8 blocks=44400'

FC=${FC:-gfortran}
FC_PATH=$(command -v "$FC")
PYTHON=${PYTHON:-python3}
PYTHON_PATH=$(command -v "$PYTHON")

for input in \
  "$DECK" "$SOURCE" "$REDUCER" "$CHECKER" "$TESTER" "$RUNNER" \
  "$SYMLINK_CHECKER" "$CELLS_A" "$CELLS_B" "$BASIS_A" "$BASIS_B" \
  "$POD_META_A" "$POD_META_B" "$TRACK_SOURCE" "$DRAGON_SOURCE" \
  "$GANLIB_LIBRARY" "$SPOPOD_SOURCE" "$SPOASM_SOURCE" \
  "$SPOLIB_SOURCE" "$PRE8_SOURCE" "$PRE9_SOURCE" \
  "$PARENT/input_manifest.sha256" "$PARENT/artifact_manifest.sha256" \
  "$PARENT/symlink_manifest.txt" "$PARENT/check.log" \
  "$RHS_PARENT/input_manifest.sha256" \
  "$RHS_PARENT/artifact_manifest.sha256" \
  "$RHS_PARENT/symlink_manifest.txt" "$RHS_PARENT/check.log"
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

test "$(sha256sum "$PARENT/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_PARENT_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$PARENT/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_PARENT_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$RHS_PARENT/input_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_RHS_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$RHS_PARENT/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_RHS_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$CELLS_A" | awk '{print $1}')" = "$EXPECTED_CELLS_SHA256"
test "$(sha256sum "$BASIS_A" | awk '{print $1}')" = "$EXPECTED_BASIS_SHA256"
test "$(sha256sum "$POD_META_A" | awk '{print $1}')" = "$EXPECTED_POD_META_SHA256"
test "$(sha256sum "$TRACK_SOURCE" | awk '{print $1}')" = "$EXPECTED_TRACK_SHA256"
test "$(sha256sum "$DRAGON_SOURCE" | awk '{print $1}')" = "$EXPECTED_DRAGON_SHA256"
test "$(sha256sum "$GANLIB_LIBRARY" | awk '{print $1}')" = "$EXPECTED_GANLIB_SHA256"
test "$(sha256sum "$PRE8_SOURCE" | awk '{print $1}')" = "$EXPECTED_PRE8_SHA256"
test "$(sha256sum "$PRE9_SOURCE" | awk '{print $1}')" = "$EXPECTED_PRE9_SHA256"
test "$(sha256sum "$SPOPOD_SOURCE" | awk '{print $1}')" = "$EXPECTED_SPOPOD_SHA256"
test "$(sha256sum "$SPOASM_SOURCE" | awk '{print $1}')" = "$EXPECTED_SPOASM_SHA256"
test "$(sha256sum "$SPOLIB_SOURCE" | awk '{print $1}')" = "$EXPECTED_SPOLIB_SHA256"
cmp "$CELLS_A" "$CELLS_B"
cmp "$BASIS_A" "$BASIS_B"
cmp "$POD_META_A" "$POD_META_B"
test ! -s "$PARENT/symlink_manifest.txt"
test ! -s "$RHS_PARENT/symlink_manifest.txt"
rg -q '^FROZEN SCALAR CHECK PASS:' "$PARENT/check.log"
rg -q '^LEVEL5 RAW-XSM RHS PASS:' "$RHS_PARENT/check.log"

mkdir -p "$ARTIFACTS"
test ! -e "$RUN"
test ! -L "$RUN"
test ! -e "$PREVIOUS"
test ! -L "$PREVIOUS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another frozen nested-space audit owns $LOCK" >&2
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
  if test "$status" -ne 0 \
    && test "$PUBLISH_STARTED" -eq 1 \
    && test "$PUBLISH_VERIFIED" -ne 1 \
    && test -e "$FINAL"
  then
    interrupted="$ARTIFACTS/.level5-frozen-nested-space-interrupted-${STAMP}-$$"
    if mv "$FINAL" "$interrupted" 2>/dev/null; then
      RUN="$interrupted"
    fi
  fi
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if test "$status" -ne 0; then
    echo "FROZEN NESTED-SPACE AUDIT FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p \
  "$RUN/inputs/primitives" "$RUN/inputs/xsm" \
  "$RUN/inputs/ganlib_modules" "$RUN/inputs/contract" \
  "$RUN/inputs/upstream" "$RUN/run_a" "$RUN/run_b"

verify_parent() {
  package=$1
  input_count=$2
  artifact_count=$3
  pass_pattern=$4
  label=$5
  (
    cd "$package"
    sha256sum -c input_manifest.sha256 > "$RUN/${label}_input_check.log"
    sha256sum -c artifact_manifest.sha256 > "$RUN/${label}_artifact_check.log"
    test "$(wc -l < input_manifest.sha256 | tr -d ' ')" -eq "$input_count"
    test "$(find inputs -type f | wc -l | tr -d ' ')" -eq "$input_count"
    test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq "$artifact_count"
    test "$(find . -type f ! -name artifact_manifest.sha256 | wc -l | tr -d ' ')" -eq \
      "$artifact_count"
    "$PYTHON_PATH" "$SYMLINK_CHECKER" --internal-only \
      "$package" "$package/symlink_manifest.txt" \
      > "$RUN/${label}_symlink_check.log"
    test ! -s symlink_manifest.txt
    test -z "$(find . -type l -print)"
    rg -q "$pass_pattern" check.log
  )
}

verify_parent "$PARENT" "$EXPECTED_PARENT_INPUT_FILES" \
  "$EXPECTED_PARENT_ARTIFACT_FILES" '^FROZEN SCALAR CHECK PASS:' parent
verify_parent "$RHS_PARENT" "$EXPECTED_RHS_INPUT_FILES" \
  "$EXPECTED_RHS_ARTIFACT_FILES" '^LEVEL5 RAW-XSM RHS PASS:' rhs

(
  sha256sum \
    "$DECK" "$SOURCE" "$REDUCER" "$CHECKER" "$TESTER" "$RUNNER" \
    "$SYMLINK_CHECKER" "$CELLS_A" "$CELLS_B" "$BASIS_A" "$BASIS_B" \
    "$POD_META_A" "$POD_META_B" "$TRACK_SOURCE" "$DRAGON_SOURCE" \
    "$GANLIB_LIBRARY" "$SPOPOD_SOURCE" "$SPOASM_SOURCE" \
    "$SPOLIB_SOURCE" "$PRE8_SOURCE" "$PRE9_SOURCE" \
    "$PARENT/input_manifest.sha256" "$PARENT/artifact_manifest.sha256" \
    "$PARENT/symlink_manifest.txt" "$PARENT/check.log" \
    "$RHS_PARENT/input_manifest.sha256" \
    "$RHS_PARENT/artifact_manifest.sha256" \
    "$RHS_PARENT/symlink_manifest.txt" "$RHS_PARENT/check.log"
  find "$GANLIB_MODULES" -type f -name '*.mod' -exec sha256sum {} \; | sort
) > "$RUN/upstream_sources.sha256"

cp "$DECK" "$RUN/inputs/rebuild_frozen_spod3_basis.x2m"
cp "$SOURCE" "$RUN/inputs/raw_xsm_spod3.f90"
cp "$REDUCER" "$RUN/inputs/reduce_frozen_nested_space.py"
cp "$CHECKER" "$RUN/inputs/check_frozen_nested_space.py"
cp "$TESTER" "$RUN/inputs/test_frozen_nested_space.py"
cp "$RUNNER" "$RUN/inputs/run_frozen_nested_space.sh"
cp "$SYMLINK_CHECKER" "$RUN/inputs/check_symlink_manifest.py"
cp "$CELLS_A" "$RUN/inputs/primitives/raw_cells.tsv"
cp "$BASIS_A" "$RUN/inputs/primitives/archived_basis1.tsv"
cp "$POD_META_A" "$RUN/inputs/primitives/archived_pod_meta.tsv"
cp "$TRACK_SOURCE" "$RUN/inputs/xsm/solver_track.xsm"
cp "$DRAGON_SOURCE" "$RUN/inputs/Dragon"
cp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
cp "$GANLIB_MODULES"/*.mod "$RUN/inputs/ganlib_modules/"
cp "$SPOPOD_SOURCE" "$RUN/inputs/contract/SPOPOD.f90"
cp "$SPOASM_SOURCE" "$RUN/inputs/contract/SPOASM.f"
cp "$SPOLIB_SOURCE" "$RUN/inputs/contract/SPOLIB.f90"
cp "$PARENT/input_manifest.sha256" \
  "$RUN/inputs/upstream/residual_input_manifest.sha256"
cp "$PARENT/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/residual_artifact_manifest.sha256"
cp "$PARENT/symlink_manifest.txt" \
  "$RUN/inputs/upstream/residual_symlink_manifest.txt"
cp "$PARENT/check.log" "$RUN/inputs/upstream/residual_check.log"
cp "$RHS_PARENT/input_manifest.sha256" \
  "$RUN/inputs/upstream/rhs_input_manifest.sha256"
cp "$RHS_PARENT/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/rhs_artifact_manifest.sha256"
cp "$RHS_PARENT/symlink_manifest.txt" \
  "$RUN/inputs/upstream/rhs_symlink_manifest.txt"
cp "$RHS_PARENT/check.log" "$RUN/inputs/upstream/rhs_check.log"

cmp "$DECK" "$RUN/inputs/rebuild_frozen_spod3_basis.x2m"
cmp "$SOURCE" "$RUN/inputs/raw_xsm_spod3.f90"
cmp "$REDUCER" "$RUN/inputs/reduce_frozen_nested_space.py"
cmp "$CHECKER" "$RUN/inputs/check_frozen_nested_space.py"
cmp "$TESTER" "$RUN/inputs/test_frozen_nested_space.py"
cmp "$RUNNER" "$RUN/inputs/run_frozen_nested_space.sh"
cmp "$CELLS_A" "$RUN/inputs/primitives/raw_cells.tsv"
cmp "$BASIS_A" "$RUN/inputs/primitives/archived_basis1.tsv"
cmp "$POD_META_A" "$RUN/inputs/primitives/archived_pod_meta.tsv"
cmp "$TRACK_SOURCE" "$RUN/inputs/xsm/solver_track.xsm"
cmp "$DRAGON_SOURCE" "$RUN/inputs/Dragon"
cmp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
for module in "$GANLIB_MODULES"/*.mod
do
  cmp "$module" "$RUN/inputs/ganlib_modules/${module##*/}"
done
sha256sum -c "$RUN/upstream_sources.sha256" \
  > "$RUN/upstream_sources_initial_check.log"
test -z "$(find "$RUN/inputs" -type l -print)"
test ! -e "$RUN/inputs/xsm/state8_pre_return.xsm"
test ! -e "$RUN/inputs/xsm/state9_pre_return.xsm"

test "$(rg -c ':=[[:space:]]*RECOVER:' "$RUN/inputs/rebuild_frozen_spod3_basis.x2m")" -eq 2
test "$(rg -c ':=[[:space:]]*SPOLIB:' "$RUN/inputs/rebuild_frozen_spod3_basis.x2m")" -eq 2
test "$(rg -c ':=[[:space:]]*ASM:' "$RUN/inputs/rebuild_frozen_spod3_basis.x2m")" -eq 2
test "$(rg -c 'SPOD[[:space:]]+3' "$RUN/inputs/rebuild_frozen_spod3_basis.x2m")" -eq 2
test "$(rg -c ':=[[:space:]]*DELETE:' "$RUN/inputs/rebuild_frozen_spod3_basis.x2m")" -eq 1
if rg -qi '\b(FLU[A-Z0-9_]*|SPOT|SPOLEAK|SPOPROJ|SPOCONV|SPOPHYS|SPOGBAL|SOLVE[A-Z0-9_]*)[[:space:]]*:' \
  "$RUN/inputs/rebuild_frozen_spod3_basis.x2m"; then
  echo "SPOD3 deck contains a forbidden solve or feedback call" >&2
  exit 2
fi
if rg -qi '\bSPOD[[:space:]]+[12]\b|\b(X10|ALPHA|OMEGA|DAMP[A-Z0-9_]*|RELAX[A-Z0-9_]*|EMPIR[A-Z0-9_]*|CALIBRAT[A-Z0-9_]*)\b' \
  "$RUN/inputs/rebuild_frozen_spod3_basis.x2m"; then
  echo "SPOD3 deck contains another rank or an empirical control" >&2
  exit 2
fi

if rg -qi '\b(LCMPUT|LCMPDL|LCMPPD|LCMPPL|LCMPTC|LCMPLC|LCMEQU|LCMDEL|LCMEXP|REDPUT)[[:space:]]*\(' \
  "$RUN/inputs/raw_xsm_spod3.f90"; then
  echo "SPOD3 reader contains a forbidden Ganlib mutation" >&2
  exit 2
fi
LCMOP_COUNT=$(rg -ic 'call[[:space:]]+LCMOP[[:space:]]*\(' \
  "$RUN/inputs/raw_xsm_spod3.f90" || true)
READ_ONLY_LCMOP_COUNT=$(rg -ic \
  'call[[:space:]]+LCMOP[[:space:]]*\([^,]+,[^,]+,[[:space:]]*2[[:space:]]*,[[:space:]]*2[[:space:]]*,[[:space:]]*0[[:space:]]*\)' \
  "$RUN/inputs/raw_xsm_spod3.f90" || true)
LCMCL_COUNT=$(rg -ic 'call[[:space:]]+LCMCL[[:space:]]*\(' \
  "$RUN/inputs/raw_xsm_spod3.f90" || true)
KEEP_LCMCL_COUNT=$(rg -ic \
  'call[[:space:]]+LCMCL[[:space:]]*\([^,]+,[[:space:]]*1[[:space:]]*\)' \
  "$RUN/inputs/raw_xsm_spod3.f90" || true)
test "$LCMOP_COUNT" -eq 1
test "$READ_ONLY_LCMOP_COUNT" -eq 1
test "$LCMCL_COUNT" -eq 1
test "$KEEP_LCMCL_COUNT" -eq 1
if rg -qi '^[[:space:]]*(call[[:space:]]+)?(SPO[A-Z0-9_]*|SPOT[A-Z0-9_]*|ASM|FLU[A-Z0-9_]*|DRAGON)[[:space:]]*[:(]' \
  "$RUN/inputs/raw_xsm_spod3.f90"; then
  echo "SPOD3 reader contains a forbidden solver call" >&2
  exit 2
fi
if rg -qi '\b(math\.)?(isclose|allclose)[[:space:]]*\(|\b(rel_tol|abs_tol|rtol|atol|alpha|omega|relaxation)[[:space:]]*=' \
  "$RUN/inputs/reduce_frozen_nested_space.py" \
  "$RUN/inputs/check_frozen_nested_space.py"; then
  echo "nested-space arithmetic contains a tolerance or fitted control" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(from|import)[[:space:]]+(requests|urllib|socket|http|httpx|aiohttp|ftplib)\b' \
  "$RUN/inputs/reduce_frozen_nested_space.py" \
  "$RUN/inputs/check_frozen_nested_space.py" \
  "$RUN/inputs/test_frozen_nested_space.py"; then
  echo "nested-space programs contain a network dependency" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(from[[:space:]]+reduce_frozen_nested_space[[:space:]]+import|import[[:space:]]+reduce_frozen_nested_space)\b' \
  "$RUN/inputs/check_frozen_nested_space.py"; then
  echo "independent checker imports the nested reducer" >&2
  exit 2
fi
if rg -q '\bsubprocess\.' "$RUN/inputs/reduce_frozen_nested_space.py"; then
  echo "nested reducer contains an external process call" >&2
  exit 2
fi
for source_file in \
  "$RUN/inputs/reduce_frozen_nested_space.py" \
  "$RUN/inputs/check_frozen_nested_space.py"
do
  rg -Fq 'Fraction.from_float' "$source_file"
done

BUILD_FLAGS='-std=f2008 -O0 -ffp-contract=off -fno-fast-math -Wall -Wextra -Werror'
{
  echo "FC=$FC_PATH"
  "$FC_PATH" --version | head -1
  echo "FLAGS=$BUILD_FLAGS"
  echo "LINK_LIBRARY=inputs/libGanlib.a"
  echo "LINK_EXTRA=-lstdc++"
  echo "GANLIB_PROVENANCE=level5-frozen-scalar-residual"
  uname -a
} > "$RUN/build_environment.txt"

"$FC_PATH" -std=f2008 -O0 -ffp-contract=off -fno-fast-math \
  -Wall -Wextra -Werror -I "$RUN/inputs/ganlib_modules" \
  "$RUN/inputs/raw_xsm_spod3.f90" "$RUN/inputs/libGanlib.a" -lstdc++ \
  -o "$RUN/inputs/raw_xsm_spod3" \
  > "$RUN/build.log" 2> "$RUN/build.err"
test ! -s "$RUN/build.err"
test -x "$RUN/inputs/raw_xsm_spod3"
nm "$RUN/inputs/raw_xsm_spod3" > "$RUN/nm.log"
if rg -qi '[[:space:]](spopod_|spoasm_|spolib_|spole[0-9a-z_]*|spoconv_|spoproj_|spofsrc_|spot[a-z0-9_]*|flu[a-z0-9_]*|dragon_)$' \
  "$RUN/nm.log"; then
  echo "Ganlib-only reader contains a forbidden solver symbol" >&2
  exit 2
fi
if command -v otool >/dev/null 2>&1; then
  otool -L "$RUN/inputs/raw_xsm_spod3" > "$RUN/dynamic_libraries.log"
fi

test "$(find "$RUN/inputs" -type f | wc -l | tr -d ' ')" -eq \
  "$EXPECTED_INPUT_FILES"
(
  cd "$RUN"
  find inputs -type f -exec sha256sum {} \; | sort > input_manifest.sha256
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" -eq \
    "$EXPECTED_INPUT_FILES"
  test -z "$(find inputs -type l -print)"
  test ! -e inputs/xsm/state8_pre_return.xsm
  test ! -e inputs/xsm/state9_pre_return.xsm
  sha256sum -c input_manifest.sha256 > input_manifest_check.log
)

{
  echo "MODE=frozen residual geometry in one three-snapshot SPOD prefix family"
  echo "PARENT=level5-frozen-scalar-residual"
  echo "PRE_RETURN_PARENT=level5-raw-xsm-rhs"
  echo "DRAGON_EXECUTED=RECOVER-SPOLIB-ASM only"
  echo "SPOD3_ASSEMBLY_EXECUTED=YES"
  echo "SPOD3_SYSTEM_SOLVED=NO"
  echo "TRANSPORT_SOLVES=0"
  echo "RADIAL_SOLVES=0"
  echo "AXIAL_SOLVES=0"
  echo "FLU_EXECUTED=NO"
  echo "X10_EXECUTED=NO"
  echo "EMPIRICAL_COEFFICIENTS=0"
  echo "RELAXATION_COEFFICIENTS=0"
  echo "USER_SVD_CUTOFFS=0"
  echo "PRODUCTION_NUMERICAL_RANK_RULE=max(nreg2d,nsnap)*machine-epsilon*sigma1"
  echo "SELECTED_ONLINE_RANK=1 (unchanged)"
  echo "OFFLINE_PREFIXES_AUDITED=1,2,3"
  echo "ASSEMBLY_REPEATS=2"
  echo "DIRECT_READER_REDUCER_REPEATS=2"
  echo "CHECKER_LIVE_REDUCER_REPEATS=4"
  echo "CHECKER_LIVE_READER_REPEATS=2"
  echo "PRE_RETURN_XSM_REPUBLISHED=NO"
  echo "PRE8_SHA256=$EXPECTED_PRE8_SHA256"
  echo "PRE9_SHA256=$EXPECTED_PRE9_SHA256"
  echo "TRACK_SHA256=$EXPECTED_TRACK_SHA256"
  echo "INTERPRETATION=frozen scalar residual representability only; no online response, rank recommendation, causality, accuracy, or convergence claim"
} > "$RUN/run_environment.txt"

(
  cd "$RUN/inputs"
  "$PYTHON_PATH" test_frozen_nested_space.py
) > "$RUN/test.log" 2>&1
rg -q '^Ran [0-9][0-9]* tests in ' "$RUN/test.log"
rg -q '^OK$' "$RUN/test.log"

RAW_TABLES='raw_basis3.tsv group_meta3.tsv'
DERIVED_TABLES='basis_equivalence.tsv block.tsv floor.tsv group.tsv global.tsv'
ALL_TABLES="$RAW_TABLES $DERIVED_TABLES"

for branch in run_a run_b
do
  ln -s "$PRE8_SOURCE" "$RUN/$branch/state8_pre_return.xsm"
  ln -s "$PRE9_SOURCE" "$RUN/$branch/state9_pre_return.xsm"
  ln -s ../inputs/xsm/solver_track.xsm "$RUN/$branch/solver_track.xsm"
  (
    cd "$RUN/$branch"
    ../inputs/Dragon < ../inputs/rebuild_frozen_spod3_basis.x2m \
      > "../${branch}.basis.log" 2> "../${branch}.basis.err"
  )
  test ! -s "$RUN/${branch}.basis.err"
  rm "$RUN/$branch/state8_pre_return.xsm" \
    "$RUN/$branch/state9_pre_return.xsm" \
    "$RUN/$branch/solver_track.xsm"
  test -z "$(find "$RUN/$branch" -type l -print)"
  for system in basis8_spod3_system.xsm basis9_spod3_system.xsm
  do
    test -s "$RUN/$branch/$system"
    test ! -L "$RUN/$branch/$system"
  done
  test "$(rg -c '^>\|LEVEL5-FROZEN-SPOD3-STATE8-COMPLETE' "$RUN/${branch}.basis.log")" -eq 1
  test "$(rg -c '^>\|LEVEL5-FROZEN-SPOD3-STATE9-COMPLETE' "$RUN/${branch}.basis.log")" -eq 1
  test "$(rg -c '^>\|LEVEL5-FROZEN-SPOD3-REBUILD-COMPLETE' "$RUN/${branch}.basis.log")" -eq 1
  test "$(rg -c 'SPOASM: modal ranks across[[:space:]]+370 groups: min=[[:space:]]*3, max=[[:space:]]*3 \(snapshot count=[[:space:]]*3\)' "$RUN/${branch}.basis.log")" -eq 2
  test "$(rg -c -- '->@BEGIN MODULE : RECOVER:' "$RUN/${branch}.basis.log")" -eq 2
  test "$(rg -c -- '->@BEGIN MODULE : SPOLIB:' "$RUN/${branch}.basis.log")" -eq 2
  test "$(rg -c -- '->@BEGIN MODULE : ASM:' "$RUN/${branch}.basis.log")" -eq 2
  test "$(rg -c -- '->@BEGIN MODULE : EQU:' "$RUN/${branch}.basis.log")" -eq 2
  test "$(rg -c -- '->@BEGIN MODULE :' "$RUN/${branch}.basis.log")" -eq 8
  if rg -qi 'kernel error|XABORT|CONVERGENCE NOT REACHED|BEGIN MODULE[[:space:]]*:[[:space:]]*(FLU|SPOT|SPOLEAK|SPOPROJ|SPOCONV|SPOPHYS|SPOGBAL)' \
    "$RUN/${branch}.basis.log"; then
    echo "$branch SPOD3 reconstruction contains a forbidden execution" >&2
    exit 2
  fi

  (
    cd "$RUN"
    inputs/raw_xsm_spod3 \
      "$branch/basis8_spod3_system.xsm" \
      "$branch/basis9_spod3_system.xsm" "$branch" \
      > "${branch}.reader.log" 2> "${branch}.reader.err"
  )
  test ! -s "$RUN/${branch}.reader.err"
  test "$(sed -n '1p' "$RUN/${branch}.reader.log")" = \
    'RAWSPOD3 DIMS 2 370 8 5920 740'
  test "$(sed -n '2p' "$RUN/${branch}.reader.log")" = \
    'RAWSPOD3 NMODE/NSNAP 3 3 3 3'
  test "$(sed -n '3p' "$RUN/${branch}.reader.log")" = 'RAWSPOD3 COMPLETE'
  test "$(wc -l < "$RUN/${branch}.reader.log" | tr -d ' ')" -eq 3

  "$PYTHON_PATH" "$RUN/inputs/reduce_frozen_nested_space.py" \
    "$RUN/inputs/primitives/raw_cells.tsv" \
    "$RUN/inputs/primitives/archived_basis1.tsv" \
    "$RUN/$branch/raw_basis3.tsv" "$RUN/$branch/group_meta3.tsv" \
    "$RUN/$branch" > "$RUN/${branch}.reduce.log" \
    2> "$RUN/${branch}.reduce.err"
  test ! -s "$RUN/${branch}.reduce.err"
  test "$(cat "$RUN/${branch}.reduce.log")" = "$EXPECTED_REDUCER_LOG"
  for table in $ALL_TABLES
  do
    test -s "$RUN/$branch/$table"
    test ! -L "$RUN/$branch/$table"
  done
  test "$(wc -l < "$RUN/$branch/raw_basis3.tsv" | tr -d ' ')" -eq 5921
  test "$(wc -l < "$RUN/$branch/group_meta3.tsv" | tr -d ' ')" -eq 741
  test "$(wc -l < "$RUN/$branch/basis_equivalence.tsv" | tr -d ' ')" -eq 741
  test "$(wc -l < "$RUN/$branch/block.tsv" | tr -d ' ')" -eq 44401
  test "$(wc -l < "$RUN/$branch/floor.tsv" | tr -d ' ')" -eq 121
  test "$(wc -l < "$RUN/$branch/group.tsv" | tr -d ' ')" -eq 741
  test "$(wc -l < "$RUN/$branch/global.tsv" | tr -d ' ')" -eq 3
  test "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 -type f | wc -l | tr -d ' ')" -eq 9
  test -z "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 ! -type f -print)"
done

cmp "$RUN/run_a/basis8_spod3_system.xsm" \
  "$RUN/run_b/basis8_spod3_system.xsm"
cmp "$RUN/run_a/basis9_spod3_system.xsm" \
  "$RUN/run_b/basis9_spod3_system.xsm"
cmp "$RUN/run_a.reader.log" "$RUN/run_b.reader.log"
cmp "$RUN/run_a.reduce.log" "$RUN/run_b.reduce.log"
for table in $ALL_TABLES
do
  cmp "$RUN/run_a/$table" "$RUN/run_b/$table"
done

"$PYTHON_PATH" "$RUN/inputs/check_frozen_nested_space.py" \
  --deck "$RUN/inputs/rebuild_frozen_spod3_basis.x2m" \
  --source "$RUN/inputs/raw_xsm_spod3.f90" \
  --verifier "$RUN/inputs/raw_xsm_spod3" \
  --reducer "$RUN/inputs/reduce_frozen_nested_space.py" \
  --cells "$RUN/inputs/primitives/raw_cells.tsv" \
  --basis1 "$RUN/inputs/primitives/archived_basis1.tsv" \
  --archived-meta "$RUN/inputs/primitives/archived_pod_meta.tsv" \
  --sys8-a "$RUN/run_a/basis8_spod3_system.xsm" \
  --sys9-a "$RUN/run_a/basis9_spod3_system.xsm" \
  --sys8-b "$RUN/run_b/basis8_spod3_system.xsm" \
  --sys9-b "$RUN/run_b/basis9_spod3_system.xsm" \
  --run-a "$RUN/run_a" --run-b "$RUN/run_b" \
  --reader-log-a "$RUN/run_a.reader.log" \
  --reader-log-b "$RUN/run_b.reader.log" \
  --reduce-log-a "$RUN/run_a.reduce.log" \
  --reduce-log-b "$RUN/run_b.reduce.log" \
  --expected-floors 60 --expected-groups 370 --expected-regions 8 \
  > "$RUN/check.log" 2> "$RUN/check.err"
test ! -s "$RUN/check.err"
rg -q '^FROZEN NESTED SPACE CHECK PASS:' "$RUN/check.log"
cat "$RUN/check.log"

remove_runtime_links
verify_parent "$PARENT" "$EXPECTED_PARENT_INPUT_FILES" \
  "$EXPECTED_PARENT_ARTIFACT_FILES" '^FROZEN SCALAR CHECK PASS:' parent_post
verify_parent "$RHS_PARENT" "$EXPECTED_RHS_INPUT_FILES" \
  "$EXPECTED_RHS_ARTIFACT_FILES" '^LEVEL5 RAW-XSM RHS PASS:' rhs_post

(
  cd "$RUN"
  sha256sum -c input_manifest.sha256 > input_manifest_post_check.log
  sha256sum -c upstream_sources.sha256 \
    > publication_upstream_sources_check.log
  cmp "$DECK" inputs/rebuild_frozen_spod3_basis.x2m
  cmp "$SOURCE" inputs/raw_xsm_spod3.f90
  cmp "$REDUCER" inputs/reduce_frozen_nested_space.py
  cmp "$CHECKER" inputs/check_frozen_nested_space.py
  cmp "$TESTER" inputs/test_frozen_nested_space.py
  cmp "$RUNNER" inputs/run_frozen_nested_space.sh
  cmp "$CELLS_A" inputs/primitives/raw_cells.tsv
  cmp "$BASIS_A" inputs/primitives/archived_basis1.tsv
  cmp "$POD_META_A" inputs/primitives/archived_pod_meta.tsv
  test "$(find inputs -type f | wc -l | tr -d ' ')" -eq \
    "$EXPECTED_INPUT_FILES"
  test -z "$(find inputs -type l -print)"
  test ! -e inputs/xsm/state8_pre_return.xsm
  test ! -e inputs/xsm/state9_pre_return.xsm
  find . -type l -print | sort | while IFS= read -r link
  do
    echo "$link -> $(readlink "$link")"
  done > symlink_manifest.txt
  "$PYTHON_PATH" inputs/check_symlink_manifest.py --internal-only \
    . symlink_manifest.txt > symlink_manifest_check.log
  test ! -s symlink_manifest.txt
  find . -type f ! -path './artifact_manifest.sha256' \
    -exec sha256sum {} \; | sort > artifact_manifest.sha256
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -path './artifact_manifest.sha256' | wc -l | tr -d ' ')"
  sha256sum -c artifact_manifest.sha256 > /dev/null
)

# Block signals only across the old/new directory rename window.  After the
# move, cleanup can quarantine an interrupted publication and restore the
# preceding accepted package.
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

post_publish_ok=1
if ! (
  cd "$FINAL"
  sha256sum -c input_manifest.sha256 > /dev/null
  sha256sum -c artifact_manifest.sha256 > /dev/null
  "$PYTHON_PATH" inputs/check_symlink_manifest.py --internal-only \
    . symlink_manifest.txt > /dev/null
  test ! -s symlink_manifest.txt
  test -z "$(find . -type l -print)"
  test "$(find inputs -type f | wc -l | tr -d ' ')" -eq \
    "$EXPECTED_INPUT_FILES"
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" -eq \
    "$EXPECTED_INPUT_FILES"
  test ! -e inputs/xsm/state8_pre_return.xsm
  test ! -e inputs/xsm/state9_pre_return.xsm
  test -x inputs/raw_xsm_spod3
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -path './artifact_manifest.sha256' | wc -l | tr -d ' ')"
  sha256sum -c upstream_sources.sha256 > /dev/null
  cmp run_a/basis8_spod3_system.xsm run_b/basis8_spod3_system.xsm
  cmp run_a/basis9_spod3_system.xsm run_b/basis9_spod3_system.xsm
  cmp run_a.reader.log run_b.reader.log
  cmp run_a.reduce.log run_b.reduce.log
  test "$(cat run_a.reduce.log)" = "$EXPECTED_REDUCER_LOG"
  for table in $ALL_TABLES
  do
    cmp "run_a/$table" "run_b/$table"
  done
  test "$(find run_a -mindepth 1 -maxdepth 1 -type f | wc -l | tr -d ' ')" -eq 9
  test "$(find run_b -mindepth 1 -maxdepth 1 -type f | wc -l | tr -d ' ')" -eq 9
  rg -q '^FROZEN NESTED SPACE CHECK PASS:' check.log
  rg -q '^Ran [0-9][0-9]* tests in ' test.log
  rg -q '^OK$' test.log
  test "$(sha256sum inputs/primitives/raw_cells.tsv | awk '{print $1}')" = \
    "$EXPECTED_CELLS_SHA256"
  test "$(sha256sum inputs/primitives/archived_basis1.tsv | awk '{print $1}')" = \
    "$EXPECTED_BASIS_SHA256"
  test "$(sha256sum inputs/primitives/archived_pod_meta.tsv | awk '{print $1}')" = \
    "$EXPECTED_POD_META_SHA256"
  (
    cd "$PARENT"
    sha256sum -c input_manifest.sha256 > /dev/null
    sha256sum -c artifact_manifest.sha256 > /dev/null
    test -z "$(find . -type l -print)"
  )
  (
    cd "$RHS_PARENT"
    sha256sum -c input_manifest.sha256 > /dev/null
    sha256sum -c artifact_manifest.sha256 > /dev/null
    test -z "$(find . -type l -print)"
  )
); then
  post_publish_ok=0
fi
if test "$post_publish_ok" -ne 1; then
  FAILED="$ARTIFACTS/.level5-frozen-nested-space-post-publish-failed-${STAMP}-$$"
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
echo "FROZEN NESTED-SPACE AUDIT PUBLISHED: $FINAL"
