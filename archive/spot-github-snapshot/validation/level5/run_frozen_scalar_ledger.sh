#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE

ARTIFACTS="$ROOT/validation/artifacts"
UPSTREAM="$ARTIFACTS/level5-frozen-scalar-residual"
FINAL="$ARTIFACTS/level5-frozen-scalar-ledger"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-frozen-scalar-ledger-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-frozen-scalar-ledger.lock"
PREVIOUS="$ARTIFACTS/.level5-frozen-scalar-ledger.previous-$$"
PUBLISH_STARTED=0
PUBLISH_VERIFIED=0

REDUCER="$ROOT/validation/level5/reduce_frozen_scalar_ledger.py"
CHECKER="$ROOT/validation/level5/check_frozen_scalar_ledger.py"
TESTER="$ROOT/validation/level5/test_frozen_scalar_ledger.py"
RUNNER="$ROOT/validation/level5/run_frozen_scalar_ledger.sh"
SYMLINK_CHECKER="$ROOT/validation/check_symlink_manifest.py"

UPSTREAM_CELLS_A="$UPSTREAM/run_a/raw_cells.tsv"
UPSTREAM_BASIS_A="$UPSTREAM/run_a/raw_basis.tsv"
UPSTREAM_CELLS_B="$UPSTREAM/run_b/raw_cells.tsv"
UPSTREAM_BASIS_B="$UPSTREAM/run_b/raw_basis.tsv"
UPSTREAM_INPUT_MANIFEST="$UPSTREAM/input_manifest.sha256"
UPSTREAM_ARTIFACT_MANIFEST="$UPSTREAM/artifact_manifest.sha256"
UPSTREAM_SYMLINK_MANIFEST="$UPSTREAM/symlink_manifest.txt"
UPSTREAM_CHECK="$UPSTREAM/check.log"

EXPECTED_UPSTREAM_INPUT_MANIFEST_SHA256=387e5d58f0776be2a513b6a97e14740c8faf6848d818aff207cd34fa51453a82
EXPECTED_UPSTREAM_ARTIFACT_MANIFEST_SHA256=8984fbd196670b20ebb49c4516bff4ed6103cf9eb5b84772e611b020ef445aaa
EXPECTED_INPUT_FILES=11
EXPECTED_PARENT_INPUT_FILES=37
EXPECTED_PARENT_ARTIFACT_FILES=115
EXPECTED_CELLS_LINES=355201
EXPECTED_BASIS_LINES=5921
EXPECTED_REDUCER_LOG='FROZEN-SCALAR LEDGER COMPLETE states=2 floors=60 groups=370 regions=8 blocks=44400 vectors=8'

PYTHON=${PYTHON:-python3}
PYTHON_PATH=$(command -v "$PYTHON")

for input in \
  "$REDUCER" "$CHECKER" "$TESTER" "$RUNNER" "$SYMLINK_CHECKER" \
  "$UPSTREAM_CELLS_A" "$UPSTREAM_BASIS_A" \
  "$UPSTREAM_CELLS_B" "$UPSTREAM_BASIS_B" \
  "$UPSTREAM_INPUT_MANIFEST" "$UPSTREAM_ARTIFACT_MANIFEST" \
  "$UPSTREAM_SYMLINK_MANIFEST" "$UPSTREAM_CHECK"
do
  test -f "$input"
  test ! -L "$input"
done
test -x "$PYTHON_PATH"
test -d "$UPSTREAM"
test ! -L "$UPSTREAM"
test "$(sha256sum "$UPSTREAM_INPUT_MANIFEST" | awk '{print $1}')" = \
  "$EXPECTED_UPSTREAM_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$UPSTREAM_ARTIFACT_MANIFEST" | awk '{print $1}')" = \
  "$EXPECTED_UPSTREAM_ARTIFACT_MANIFEST_SHA256"
test ! -s "$UPSTREAM_SYMLINK_MANIFEST"
rg -q '^FROZEN SCALAR CHECK PASS:' "$UPSTREAM_CHECK"
test "$(wc -l < "$UPSTREAM_CELLS_A" | tr -d ' ')" -eq \
  "$EXPECTED_CELLS_LINES"
test "$(wc -l < "$UPSTREAM_BASIS_A" | tr -d ' ')" -eq \
  "$EXPECTED_BASIS_LINES"
test "$(wc -l < "$UPSTREAM_CELLS_B" | tr -d ' ')" -eq \
  "$EXPECTED_CELLS_LINES"
test "$(wc -l < "$UPSTREAM_BASIS_B" | tr -d ' ')" -eq \
  "$EXPECTED_BASIS_LINES"
cmp "$UPSTREAM_CELLS_A" "$UPSTREAM_CELLS_B"
cmp "$UPSTREAM_BASIS_A" "$UPSTREAM_BASIS_B"

mkdir -p "$ARTIFACTS"
test ! -e "$RUN"
test ! -L "$RUN"
test ! -e "$PREVIOUS"
test ! -L "$PREVIOUS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another frozen scalar-ledger audit owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0 \
    && test "$PUBLISH_STARTED" -eq 1 \
    && test "$PUBLISH_VERIFIED" -ne 1 \
    && test -e "$FINAL"
  then
    interrupted="$ARTIFACTS/.level5-frozen-scalar-ledger-interrupted-${STAMP}-$$"
    if mv "$FINAL" "$interrupted" 2>/dev/null; then
      RUN="$interrupted"
    fi
  fi
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if test "$status" -ne 0; then
    echo "FROZEN SCALAR-LEDGER AUDIT FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p \
  "$RUN/inputs/primitives" \
  "$RUN/inputs/upstream" \
  "$RUN/run_a" "$RUN/run_b"

# Pin every live source before verification and copying.  This includes both
# accepted repetitions even though only the byte-identical A tables are
# republished as the two primitive inputs.
sha256sum \
  "$REDUCER" "$CHECKER" "$TESTER" "$RUNNER" "$SYMLINK_CHECKER" \
  "$UPSTREAM_CELLS_A" "$UPSTREAM_BASIS_A" \
  "$UPSTREAM_CELLS_B" "$UPSTREAM_BASIS_B" \
  "$UPSTREAM_INPUT_MANIFEST" "$UPSTREAM_ARTIFACT_MANIFEST" \
  "$UPSTREAM_SYMLINK_MANIFEST" "$UPSTREAM_CHECK" \
  > "$RUN/upstream_sources.sha256"

# Verify the complete sealed parent before deriving anything.  Manifest and
# filesystem censuses must agree exactly, and the accepted package must have
# no symlinks at all.
(
  cd "$UPSTREAM"
  sha256sum -c input_manifest.sha256 \
    > "$RUN/upstream_input_check.log"
  sha256sum -c artifact_manifest.sha256 \
    > "$RUN/upstream_artifact_check.log"
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" -eq \
    "$EXPECTED_PARENT_INPUT_FILES"
  test "$(find inputs -type f | wc -l | tr -d ' ')" -eq \
    "$EXPECTED_PARENT_INPUT_FILES"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" -eq \
    "$EXPECTED_PARENT_ARTIFACT_FILES"
  test "$(find . -type f ! -name artifact_manifest.sha256 \
    | wc -l | tr -d ' ')" -eq "$EXPECTED_PARENT_ARTIFACT_FILES"
  "$PYTHON_PATH" "$SYMLINK_CHECKER" --internal-only \
    "$UPSTREAM" "$UPSTREAM_SYMLINK_MANIFEST" \
    > "$RUN/upstream_symlink_check.log"
  test ! -s symlink_manifest.txt
  test -z "$(find . -type l -print)"
  rg -q '^FROZEN SCALAR CHECK PASS:' check.log
)

# Freeze only the two accepted primitive tables and the evidence needed to
# authenticate their parent.  No XSM, executable, transport library, or solve
# input is copied into this derived package.
cp "$UPSTREAM_CELLS_A" "$RUN/inputs/primitives/raw_cells.tsv"
cp "$UPSTREAM_BASIS_A" "$RUN/inputs/primitives/raw_basis.tsv"
cp "$UPSTREAM_INPUT_MANIFEST" \
  "$RUN/inputs/upstream/input_manifest.sha256"
cp "$UPSTREAM_ARTIFACT_MANIFEST" \
  "$RUN/inputs/upstream/artifact_manifest.sha256"
cp "$UPSTREAM_SYMLINK_MANIFEST" \
  "$RUN/inputs/upstream/symlink_manifest.txt"
cp "$UPSTREAM_CHECK" "$RUN/inputs/upstream/check.log"
cp "$REDUCER" "$RUN/inputs/reduce_frozen_scalar_ledger.py"
cp "$CHECKER" "$RUN/inputs/check_frozen_scalar_ledger.py"
cp "$TESTER" "$RUN/inputs/test_frozen_scalar_ledger.py"
cp "$RUNNER" "$RUN/inputs/run_frozen_scalar_ledger.sh"
cp "$SYMLINK_CHECKER" "$RUN/inputs/check_symlink_manifest.py"

cmp "$UPSTREAM_CELLS_A" "$RUN/inputs/primitives/raw_cells.tsv"
cmp "$UPSTREAM_BASIS_A" "$RUN/inputs/primitives/raw_basis.tsv"
cmp "$UPSTREAM_INPUT_MANIFEST" \
  "$RUN/inputs/upstream/input_manifest.sha256"
cmp "$UPSTREAM_ARTIFACT_MANIFEST" \
  "$RUN/inputs/upstream/artifact_manifest.sha256"
cmp "$UPSTREAM_SYMLINK_MANIFEST" \
  "$RUN/inputs/upstream/symlink_manifest.txt"
cmp "$UPSTREAM_CHECK" "$RUN/inputs/upstream/check.log"
cmp "$REDUCER" "$RUN/inputs/reduce_frozen_scalar_ledger.py"
cmp "$CHECKER" "$RUN/inputs/check_frozen_scalar_ledger.py"
cmp "$TESTER" "$RUN/inputs/test_frozen_scalar_ledger.py"
cmp "$RUNNER" "$RUN/inputs/run_frozen_scalar_ledger.sh"
cmp "$SYMLINK_CHECKER" "$RUN/inputs/check_symlink_manifest.py"
sha256sum -c "$RUN/upstream_sources.sha256" \
  > "$RUN/upstream_sources_initial_check.log"

test "$(find "$RUN/inputs" -type f | wc -l | tr -d ' ')" -eq \
  "$EXPECTED_INPUT_FILES"
test "$(find "$RUN/inputs" -type d | wc -l | tr -d ' ')" -eq 3
test -z "$(find "$RUN/inputs" -type l -print)"
test -z "$(find "$RUN/inputs" -mindepth 1 ! -type f ! -type d -print)"
test -z "$(find "$RUN/inputs" -type f -name '*.xsm' -print)"
test "$(sha256sum "$RUN/inputs/upstream/input_manifest.sha256" \
  | awk '{print $1}')" = "$EXPECTED_UPSTREAM_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$RUN/inputs/upstream/artifact_manifest.sha256" \
  | awk '{print $1}')" = "$EXPECTED_UPSTREAM_ARTIFACT_MANIFEST_SHA256"
test ! -s "$RUN/inputs/upstream/symlink_manifest.txt"
rg -q '^FROZEN SCALAR CHECK PASS:' "$RUN/inputs/upstream/check.log"

# Enforce the no-model/no-network boundary on executable Python syntax.  The
# patterns deliberately permit prose such as "No tolerance" while rejecting
# tolerance controls, fitted/relaxed controls, and network dependencies.
if rg -qi '\b(math\.)?(isclose|allclose)[[:space:]]*\(|\b(rel_tol|abs_tol|rtol|atol|tolerance|tol|epsilon|eps|threshold|cutoff|fit|fitted|calibrate|calibration|tuning|alpha|omega|damping|relaxation|empirical)[[:space:]]*=' \
  "$RUN/inputs/reduce_frozen_scalar_ledger.py" \
  "$RUN/inputs/check_frozen_scalar_ledger.py" \
  "$RUN/inputs/test_frozen_scalar_ledger.py"; then
  echo "frozen scalar ledger contains a tolerance or fitted control" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(from|import)[[:space:]]+(requests|urllib|socket|http|httpx|aiohttp|ftplib)\b' \
  "$RUN/inputs/reduce_frozen_scalar_ledger.py" \
  "$RUN/inputs/check_frozen_scalar_ledger.py" \
  "$RUN/inputs/test_frozen_scalar_ledger.py"; then
  echo "frozen scalar ledger contains a network dependency" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(from[[:space:]]+reduce_frozen_scalar_ledger[[:space:]]+import|import[[:space:]]+reduce_frozen_scalar_ledger)\b' \
  "$RUN/inputs/check_frozen_scalar_ledger.py"; then
  echo "independent scalar-ledger checker imports the reducer" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(from|import)[[:space:]]+(openmc|dragon|ganlib)\b|\b(os\.system|os\.popen|execv[a-z]*|spawn[a-z]*)[[:space:]]*\(|subprocess\.(Popen|call|check_call|check_output)[[:space:]]*\(' \
  "$RUN/inputs/reduce_frozen_scalar_ledger.py" \
  "$RUN/inputs/check_frozen_scalar_ledger.py" \
  "$RUN/inputs/test_frozen_scalar_ledger.py"; then
  echo "frozen scalar ledger contains a forbidden solver/external call" >&2
  exit 2
fi
if rg -q '\bsubprocess\.' "$RUN/inputs/reduce_frozen_scalar_ledger.py"; then
  echo "ledger reducer contains an external process call" >&2
  exit 2
fi
test "$(rg -c 'subprocess\.run[[:space:]]*\(' \
  "$RUN/inputs/check_frozen_scalar_ledger.py")" -eq 1
rg -Fq 'sys.executable, str(reducer.resolve())' \
  "$RUN/inputs/check_frozen_scalar_ledger.py"
test "$(rg -c 'subprocess\.run[[:space:]]*\(' \
  "$RUN/inputs/test_frozen_scalar_ledger.py")" -eq 2
rg -Fq 'sys.executable, str(REDUCER)' \
  "$RUN/inputs/test_frozen_scalar_ledger.py"
rg -Fq 'sys.executable, str(CHECKER)' \
  "$RUN/inputs/test_frozen_scalar_ledger.py"

(
  cd "$RUN"
  find inputs -type f -exec sha256sum {} \; | sort \
    > input_manifest.sha256
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" -eq \
    "$EXPECTED_INPUT_FILES"
  test "$(find inputs -type f | wc -l | tr -d ' ')" -eq \
    "$EXPECTED_INPUT_FILES"
  sha256sum -c input_manifest.sha256 > input_manifest_check.log
)

{
  echo "MODE=read-only exact frozen rank-one perpendicular physical ledger"
  echo "PARENT=level5-frozen-scalar-residual (complete sealed package verified)"
  echo "DRAGON_EXECUTED=NO"
  echo "GANLIB_EXECUTED=NO"
  echo "SPOT_EXECUTED=NO"
  echo "FLU_EXECUTED=NO"
  echo "XSM_OPENED=NO"
  echo "TRANSPORT_SOLVES=0"
  echo "RADIAL_SOLVES=0"
  echo "AXIAL_SOLVES=0"
  echo "EMPIRICAL_COEFFICIENTS=0"
  echo "RELAXATION_COEFFICIENTS=0"
  echo "USER_TOLERANCES=0"
  echo "SELECTED_RANK=1 (unchanged parent frozen space)"
  echo "PHYSICAL_COMPONENTS=local,radial,axial,scatter,fission,source_delta"
  echo "ARITHMETIC_REMAINDER=exact publication-arithmetic closure; not a physical term"
  echo "HAND_ISOLATION_AND_TAMPER_TESTS=6"
  echo "ARCHIVED_REDUCER_REPEATS=2"
  echo "CHECKER_LIVE_REDUCER_REPEATS=2"
  echo "TOTAL_REDUCER_EXECUTIONS=4"
  echo "UPSTREAM_INPUT_MANIFEST_SHA256=$EXPECTED_UPSTREAM_INPUT_MANIFEST_SHA256"
  echo "UPSTREAM_ARTIFACT_MANIFEST_SHA256=$EXPECTED_UPSTREAM_ARTIFACT_MANIFEST_SHA256"
  echo "OUTPUTS=block.tsv floor.tsv group.tsv global.tsv"
  echo "XSM_COPIED=NO"
  echo "PYTHON=$PYTHON_PATH"
  "$PYTHON_PATH" --version
} > "$RUN/run_environment.txt" 2>&1

# Hand-computed two-cell signs, one-ULP input/output tampering, exact basis
# scaling invariance, and Cartesian-key corruption are tested before the full
# 355,200-cell repetitions.  The tests invoke both programs only through CLI.
(
  cd "$RUN/inputs"
  "$PYTHON_PATH" test_frozen_scalar_ledger.py
) > "$RUN/test.log" 2>&1
rg -q '^Ran 6 tests in ' "$RUN/test.log"
rg -q '^OK$' "$RUN/test.log"

TABLES='block.tsv floor.tsv group.tsv global.tsv'
for branch in run_a run_b
do
  "$PYTHON_PATH" "$RUN/inputs/reduce_frozen_scalar_ledger.py" \
    "$RUN/inputs/primitives/raw_cells.tsv" \
    "$RUN/inputs/primitives/raw_basis.tsv" \
    "$RUN/$branch" \
    > "$RUN/${branch}.log" 2> "$RUN/${branch}.err"
  test ! -s "$RUN/${branch}.err"
  test "$(cat "$RUN/${branch}.log")" = "$EXPECTED_REDUCER_LOG"
  test "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 -type f \
    | wc -l | tr -d ' ')" -eq 4
  test -z "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 ! -type f -print)"
  for table in $TABLES
  do
    test -s "$RUN/$branch/$table"
    test ! -L "$RUN/$branch/$table"
  done
  test "$(wc -l < "$RUN/$branch/block.tsv" | tr -d ' ')" -eq 355201
  test "$(wc -l < "$RUN/$branch/floor.tsv" | tr -d ' ')" -eq 961
  test "$(wc -l < "$RUN/$branch/group.tsv" | tr -d ' ')" -eq 5921
  test "$(wc -l < "$RUN/$branch/global.tsv" | tr -d ' ')" -eq 17
done

cmp "$RUN/run_a.log" "$RUN/run_b.log"
for table in $TABLES
do
  cmp "$RUN/run_a/$table" "$RUN/run_b/$table"
done

# The independent checker reconstructs all four tables without importing the
# reducer, then performs two additional live reducer executions.
"$PYTHON_PATH" "$RUN/inputs/check_frozen_scalar_ledger.py" \
  --cells "$RUN/inputs/primitives/raw_cells.tsv" \
  --basis "$RUN/inputs/primitives/raw_basis.tsv" \
  --run-a "$RUN/run_a" \
  --run-b "$RUN/run_b" \
  --reducer "$RUN/inputs/reduce_frozen_scalar_ledger.py" \
  --expected-floors 60 --expected-groups 370 --expected-regions 8 \
  > "$RUN/check.log" 2> "$RUN/check.err"
test ! -s "$RUN/check.err"
test -s "$RUN/check.log"
rg -q '^FROZEN SCALAR LEDGER CHECK PASS:' "$RUN/check.log"
cat "$RUN/check.log"

# Recheck the entire parent and every selected live source after the checker.
# This proves that neither archived nor live verification mutated an input.
(
  cd "$UPSTREAM"
  sha256sum -c input_manifest.sha256 \
    > "$RUN/upstream_input_post_check.log"
  sha256sum -c artifact_manifest.sha256 \
    > "$RUN/upstream_artifact_post_check.log"
  test "$(find inputs -type f | wc -l | tr -d ' ')" -eq \
    "$EXPECTED_PARENT_INPUT_FILES"
  test "$(find . -type f ! -name artifact_manifest.sha256 \
    | wc -l | tr -d ' ')" -eq "$EXPECTED_PARENT_ARTIFACT_FILES"
  "$PYTHON_PATH" "$SYMLINK_CHECKER" --internal-only \
    "$UPSTREAM" "$UPSTREAM_SYMLINK_MANIFEST" \
    > "$RUN/upstream_symlink_post_check.log"
  test ! -s symlink_manifest.txt
  test -z "$(find . -type l -print)"
)
(
  cd "$RUN"
  sha256sum -c input_manifest.sha256 > input_manifest_post_check.log
  sha256sum -c upstream_sources.sha256 \
    > publication_upstream_sources_check.log
  cmp "$UPSTREAM_CELLS_A" inputs/primitives/raw_cells.tsv
  cmp "$UPSTREAM_BASIS_A" inputs/primitives/raw_basis.tsv
  cmp "$UPSTREAM_CELLS_B" inputs/primitives/raw_cells.tsv
  cmp "$UPSTREAM_BASIS_B" inputs/primitives/raw_basis.tsv
  cmp "$UPSTREAM_INPUT_MANIFEST" inputs/upstream/input_manifest.sha256
  cmp "$UPSTREAM_ARTIFACT_MANIFEST" inputs/upstream/artifact_manifest.sha256
  cmp "$UPSTREAM_SYMLINK_MANIFEST" inputs/upstream/symlink_manifest.txt
  cmp "$UPSTREAM_CHECK" inputs/upstream/check.log
  cmp "$REDUCER" inputs/reduce_frozen_scalar_ledger.py
  cmp "$CHECKER" inputs/check_frozen_scalar_ledger.py
  cmp "$TESTER" inputs/test_frozen_scalar_ledger.py
  cmp "$RUNNER" inputs/run_frozen_scalar_ledger.sh
  cmp "$SYMLINK_CHECKER" inputs/check_symlink_manifest.py
  test "$(find inputs -type f | wc -l | tr -d ' ')" -eq \
    "$EXPECTED_INPUT_FILES"
  test -z "$(find inputs -type l -print)"
  test -z "$(find inputs -type f -name '*.xsm' -print)"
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
    "$(find . -type f ! -path './artifact_manifest.sha256' \
      | wc -l | tr -d ' ')"
  sha256sum -c artifact_manifest.sha256 > /dev/null
)

if test -e "$FINAL" || test -L "$FINAL"; then
  mv "$FINAL" "$PREVIOUS"
fi
PUBLISH_STARTED=1
if ! mv "$RUN" "$FINAL"; then
  if test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL"
  fi
  PUBLISH_STARTED=0
  exit 2
fi
RUN="$FINAL"

# Recheck the published artifact without writing into it.  On any failure the
# new package is quarantined and the preceding accepted package is restored.
post_publish_ok=1
if ! (
  cd "$FINAL"
  sha256sum -c input_manifest.sha256 > /dev/null
  sha256sum -c artifact_manifest.sha256 > /dev/null
  "$PYTHON_PATH" inputs/check_symlink_manifest.py --internal-only \
    . symlink_manifest.txt > /dev/null
  test ! -s symlink_manifest.txt
  test -z "$(find . -type l -print)"
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" -eq \
    "$EXPECTED_INPUT_FILES"
  test "$(find inputs -type f | wc -l | tr -d ' ')" -eq \
    "$EXPECTED_INPUT_FILES"
  test "$(find inputs -type d | wc -l | tr -d ' ')" -eq 3
  test -z "$(find inputs -type f -name '*.xsm' -print)"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -path './artifact_manifest.sha256' \
      | wc -l | tr -d ' ')"
  sha256sum -c upstream_sources.sha256 > /dev/null
  test "$(sha256sum inputs/upstream/input_manifest.sha256 \
    | awk '{print $1}')" = "$EXPECTED_UPSTREAM_INPUT_MANIFEST_SHA256"
  test "$(sha256sum inputs/upstream/artifact_manifest.sha256 \
    | awk '{print $1}')" = "$EXPECTED_UPSTREAM_ARTIFACT_MANIFEST_SHA256"
  test ! -s inputs/upstream/symlink_manifest.txt
  rg -q '^FROZEN SCALAR CHECK PASS:' inputs/upstream/check.log
  cmp "$UPSTREAM_CELLS_A" inputs/primitives/raw_cells.tsv
  cmp "$UPSTREAM_BASIS_A" inputs/primitives/raw_basis.tsv
  cmp "$UPSTREAM_CELLS_B" inputs/primitives/raw_cells.tsv
  cmp "$UPSTREAM_BASIS_B" inputs/primitives/raw_basis.tsv
  cmp run_a.log run_b.log
  test "$(cat run_a.log)" = "$EXPECTED_REDUCER_LOG"
  test "$(find run_a -mindepth 1 -maxdepth 1 -type f \
    | wc -l | tr -d ' ')" -eq 4
  test "$(find run_b -mindepth 1 -maxdepth 1 -type f \
    | wc -l | tr -d ' ')" -eq 4
  for table in $TABLES
  do
    cmp "run_a/$table" "run_b/$table"
  done
  test "$(wc -l < run_a/block.tsv | tr -d ' ')" -eq 355201
  test "$(wc -l < run_a/floor.tsv | tr -d ' ')" -eq 961
  test "$(wc -l < run_a/group.tsv | tr -d ' ')" -eq 5921
  test "$(wc -l < run_a/global.tsv | tr -d ' ')" -eq 17
  rg -q '^FROZEN SCALAR LEDGER CHECK PASS:' check.log
  rg -q '^Ran 6 tests in ' test.log
  rg -q '^OK$' test.log
  (
    cd "$UPSTREAM"
    sha256sum -c input_manifest.sha256 > /dev/null
    sha256sum -c artifact_manifest.sha256 > /dev/null
    test "$(find inputs -type f | wc -l | tr -d ' ')" -eq \
      "$EXPECTED_PARENT_INPUT_FILES"
    test "$(find . -type f ! -name artifact_manifest.sha256 \
      | wc -l | tr -d ' ')" -eq "$EXPECTED_PARENT_ARTIFACT_FILES"
    "$PYTHON_PATH" "$SYMLINK_CHECKER" --internal-only \
      "$UPSTREAM" "$UPSTREAM_SYMLINK_MANIFEST" > /dev/null
    test ! -s symlink_manifest.txt
    test -z "$(find . -type l -print)"
  )
); then
  post_publish_ok=0
fi
if test "$post_publish_ok" -ne 1; then
  FAILED="$ARTIFACTS/.level5-frozen-scalar-ledger-post-publish-failed-${STAMP}-$$"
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
echo "FROZEN SCALAR-LEDGER AUDIT PUBLISHED: $FINAL"
