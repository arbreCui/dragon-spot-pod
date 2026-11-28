#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE

ARTIFACTS="$ROOT/validation/artifacts"
UPSTREAM="$ARTIFACTS/level5-raw-xsm-feedback"
LEVEL4="$ARTIFACTS/level4-formal"
FINAL="$ARTIFACTS/level5-feedback-plane-energy"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-feedback-plane-energy-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-feedback-plane-energy.lock"
PREVIOUS="$ARTIFACTS/.level5-feedback-plane-energy.previous-$$"

GENERATOR="$ROOT/validation/level5/feedback_plane_energy.py"
CHECKER="$ROOT/validation/level5/check_feedback_plane_energy.py"
RUNNER="$ROOT/validation/level5/run_feedback_plane_energy.sh"
SYMLINK_CHECKER="$ROOT/validation/check_symlink_manifest.py"

UPSTREAM_CELLS="$UPSTREAM/run_a/cells.tsv"
UPSTREAM_SUMMARY="$UPSTREAM/run_a.log"
UPSTREAM_CHECK="$UPSTREAM/check.log"
UPSTREAM_INPUT_MANIFEST="$UPSTREAM/input_manifest.sha256"
UPSTREAM_ARTIFACT_MANIFEST="$UPSTREAM/artifact_manifest.sha256"
UPSTREAM_SYMLINK_MANIFEST="$UPSTREAM/symlink_manifest.txt"
MGX="$LEVEL4/dragon370.mgx"
TRANSFER_AUDIT="$LEVEL4/openmc/transfer_audit.json"
LEVEL4_SUMMARY="$LEVEL4/openmc/level4_summary.json"

EXPECTED_UPSTREAM_INPUT_MANIFEST_SHA256=cc7f0c1175a35145fd8396060a5ba4a24fdfa3411e341f00325428581e3c1d25
EXPECTED_UPSTREAM_ARTIFACT_MANIFEST_SHA256=ca10044d3b843a78d93ffc66160be16ab0dd2a2a0961ed960b7b682f719006a5
EXPECTED_MGX_SHA256=d561c4862b112764e6aae841744f07d287dce5683dc428ec2bdef9b3ed73a9af

PYTHON=${PYTHON:-python3}
PYTHON_PATH=$(command -v "$PYTHON")

for input in \
  "$GENERATOR" \
  "$CHECKER" \
  "$RUNNER" \
  "$SYMLINK_CHECKER" \
  "$UPSTREAM_CELLS" \
  "$UPSTREAM_SUMMARY" \
  "$UPSTREAM_CHECK" \
  "$UPSTREAM_INPUT_MANIFEST" \
  "$UPSTREAM_ARTIFACT_MANIFEST" \
  "$UPSTREAM_SYMLINK_MANIFEST" \
  "$MGX" \
  "$TRANSFER_AUDIT" \
  "$LEVEL4_SUMMARY"
do
  test -f "$input"
  test ! -L "$input"
done
test -x "$PYTHON_PATH"
test -d "$UPSTREAM"
test ! -L "$UPSTREAM"
test -d "$LEVEL4"
test ! -L "$LEVEL4"
test "$(sha256sum "$UPSTREAM_INPUT_MANIFEST" | awk '{print $1}')" = \
  "$EXPECTED_UPSTREAM_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$UPSTREAM_ARTIFACT_MANIFEST" | awk '{print $1}')" = \
  "$EXPECTED_UPSTREAM_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$MGX" | awk '{print $1}')" = \
  "$EXPECTED_MGX_SHA256"
test ! -s "$UPSTREAM_SYMLINK_MANIFEST"
rg -q '^LEVEL5 RAW-XSM FEEDBACK PASS:' "$UPSTREAM_CHECK"

mkdir -p "$ARTIFACTS"
test ! -e "$RUN"
test ! -L "$RUN"
test ! -e "$PREVIOUS"
test ! -L "$PREVIOUS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another feedback plane/energy audit owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if test "$status" -ne 0; then
    echo "FEEDBACK PLANE/ENERGY AUDIT FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p "$RUN/inputs" "$RUN/run_a" "$RUN/run_b"

# Pin every live source before validation or copying.  The same manifest is
# checked immediately before sealing and again after the atomic publication.
sha256sum \
  "$GENERATOR" \
  "$CHECKER" \
  "$RUNNER" \
  "$SYMLINK_CHECKER" \
  "$UPSTREAM_CELLS" \
  "$UPSTREAM_SUMMARY" \
  "$UPSTREAM_CHECK" \
  "$UPSTREAM_INPUT_MANIFEST" \
  "$UPSTREAM_ARTIFACT_MANIFEST" \
  "$UPSTREAM_SYMLINK_MANIFEST" \
  "$MGX" \
  "$TRANSFER_AUDIT" \
  "$LEVEL4_SUMMARY" \
  > "$RUN/upstream_sources.sha256"

# Prove the entire upstream raw-XSM feedback package intact before deriving
# anything from its complete cell table.  Both manifest censuses are exact.
(
  cd "$UPSTREAM"
  sha256sum -c input_manifest.sha256 \
    > "$RUN/upstream_input_check.log"
  sha256sum -c artifact_manifest.sha256 \
    > "$RUN/upstream_artifact_check.log"
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" = \
    "$(find inputs -type f | wc -l | tr -d ' ')"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 \
      | wc -l | tr -d ' ')"
  "$PYTHON_PATH" "$SYMLINK_CHECKER" --internal-only \
    "$UPSTREAM" "$UPSTREAM_SYMLINK_MANIFEST" \
    > "$RUN/upstream_symlink_check.log"
  test ! -s symlink_manifest.txt
  rg -q '^LEVEL5 RAW-XSM FEEDBACK PASS:' check.log
)

# Freeze exactly the accepted table, its scalar summary and audit evidence,
# the 370-group structure, transfer audit, Level-4 summary, and four scripts.
# No XSM is copied into this small no-solve derived artifact.
cp "$UPSTREAM_CELLS" "$RUN/inputs/cells.tsv"
cp "$UPSTREAM_SUMMARY" "$RUN/inputs/raw_feedback.log"
cp "$UPSTREAM_CHECK" "$RUN/inputs/upstream_check.log"
cp "$UPSTREAM_INPUT_MANIFEST" \
  "$RUN/inputs/upstream_input_manifest.sha256"
cp "$UPSTREAM_ARTIFACT_MANIFEST" \
  "$RUN/inputs/upstream_artifact_manifest.sha256"
cp "$UPSTREAM_SYMLINK_MANIFEST" \
  "$RUN/inputs/upstream_symlink_manifest.txt"
cp "$MGX" "$RUN/inputs/dragon370.mgx"
cp "$TRANSFER_AUDIT" "$RUN/inputs/transfer_audit.json"
cp "$LEVEL4_SUMMARY" "$RUN/inputs/level4_summary.json"
cp "$GENERATOR" "$RUN/inputs/feedback_plane_energy.py"
cp "$CHECKER" "$RUN/inputs/check_feedback_plane_energy.py"
cp "$RUNNER" "$RUN/inputs/run_feedback_plane_energy.sh"
cp "$SYMLINK_CHECKER" "$RUN/inputs/check_symlink_manifest.py"

test "$(find "$RUN/inputs" -mindepth 1 -maxdepth 1 -type f \
  | wc -l | tr -d ' ')" -eq 13
test -z "$(find "$RUN/inputs" -mindepth 1 -maxdepth 1 ! -type f -print)"
test -z "$(find "$RUN/inputs" -type f -name '*.xsm' -print)"

cmp "$UPSTREAM_CELLS" "$RUN/inputs/cells.tsv"
cmp "$UPSTREAM_SUMMARY" "$RUN/inputs/raw_feedback.log"
cmp "$UPSTREAM_CHECK" "$RUN/inputs/upstream_check.log"
cmp "$UPSTREAM_INPUT_MANIFEST" \
  "$RUN/inputs/upstream_input_manifest.sha256"
cmp "$UPSTREAM_ARTIFACT_MANIFEST" \
  "$RUN/inputs/upstream_artifact_manifest.sha256"
cmp "$UPSTREAM_SYMLINK_MANIFEST" \
  "$RUN/inputs/upstream_symlink_manifest.txt"
cmp "$MGX" "$RUN/inputs/dragon370.mgx"
cmp "$TRANSFER_AUDIT" "$RUN/inputs/transfer_audit.json"
cmp "$LEVEL4_SUMMARY" "$RUN/inputs/level4_summary.json"
cmp "$GENERATOR" "$RUN/inputs/feedback_plane_energy.py"
cmp "$CHECKER" "$RUN/inputs/check_feedback_plane_energy.py"
cmp "$RUNNER" "$RUN/inputs/run_feedback_plane_energy.sh"
cmp "$SYMLINK_CHECKER" "$RUN/inputs/check_symlink_manifest.py"
sha256sum -c "$RUN/upstream_sources.sha256" \
  > "$RUN/upstream_sources_initial_check.log"

test "$(sha256sum "$RUN/inputs/upstream_input_manifest.sha256" \
  | awk '{print $1}')" = "$EXPECTED_UPSTREAM_INPUT_MANIFEST_SHA256"
test "$(sha256sum "$RUN/inputs/upstream_artifact_manifest.sha256" \
  | awk '{print $1}')" = "$EXPECTED_UPSTREAM_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$RUN/inputs/dragon370.mgx" | awk '{print $1}')" = \
  "$EXPECTED_MGX_SHA256"
test ! -s "$RUN/inputs/upstream_symlink_manifest.txt"
rg -q '^LEVEL5 RAW-XSM FEEDBACK PASS:' \
  "$RUN/inputs/upstream_check.log"

(
  cd "$RUN"
  find inputs -type f -exec sha256sum {} \; | sort \
    > input_manifest.sha256
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" -eq 13
  test "$(find inputs -type f | wc -l | tr -d ' ')" -eq 13
  sha256sum -c input_manifest.sha256 > input_manifest_check.log
)

{
  echo "MODE=read-only derived plane/energy closure"
  echo "DRAGON_EXECUTED=NO"
  echo "TRANSPORT_SOLVES=0"
  echo "PLANEWISE_REFITS=0"
  echo "EMPIRICAL_COEFFICIENTS=0"
  echo "ARCHIVED_REPEATS=2"
  echo "CHECKER_LIVE_REPEATS=2"
  echo "TOTAL_GENERATOR_EXECUTIONS=4"
  echo "UPSTREAM_INPUT_MANIFEST_SHA256=$EXPECTED_UPSTREAM_INPUT_MANIFEST_SHA256"
  echo "UPSTREAM_ARTIFACT_MANIFEST_SHA256=$EXPECTED_UPSTREAM_ARTIFACT_MANIFEST_SHA256"
  echo "MGX_SHA256=$EXPECTED_MGX_SHA256"
  echo "OUTPUTS=plane_closure.tsv plane_lag.tsv energy_groups.tsv"
  echo "XSM_COPIED=NO"
  echo "PYTHON=$PYTHON_PATH"
  "$PYTHON_PATH" --version
} > "$RUN/run_environment.txt" 2>&1

for branch in run_a run_b
do
  (
    cd "$RUN"
    "$PYTHON_PATH" inputs/feedback_plane_energy.py \
      --cells inputs/cells.tsv \
      --summary inputs/raw_feedback.log \
      --mgx inputs/dragon370.mgx \
      --output "$branch" \
      > "${branch}.log" 2> "${branch}.err"
  )
  test ! -s "$RUN/${branch}.err"
  test "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 -type f \
    | wc -l | tr -d ' ')" -eq 3
  test -z "$(find "$RUN/$branch" -mindepth 1 -maxdepth 1 ! -type f -print)"
  for table in plane_closure.tsv plane_lag.tsv energy_groups.tsv
  do
    test -s "$RUN/$branch/$table"
  done
  test "$(wc -l < "$RUN/${branch}.log" | tr -d ' ')" -eq 10
  test "$(tail -n 1 "$RUN/${branch}.log")" = \
    "PLANEENERGY COMPLETE"
done

cmp "$RUN/run_a.log" "$RUN/run_b.log"
for table in plane_closure.tsv plane_lag.tsv energy_groups.tsv
do
  cmp "$RUN/run_a/$table" "$RUN/run_b/$table"
done

(
  cd "$RUN"
  "$PYTHON_PATH" inputs/check_feedback_plane_energy.py \
    --generator inputs/feedback_plane_energy.py \
    --cells inputs/cells.tsv \
    --summary inputs/raw_feedback.log \
    --mgx inputs/dragon370.mgx \
    --transfer-audit inputs/transfer_audit.json \
    --run-a run_a \
    --run-b run_b \
    --log-a run_a.log \
    --log-b run_b.log \
    > check.log
)
test -s "$RUN/check.log"
rg -q '^LEVEL5 FEEDBACK PLANE-ENERGY PASS:' "$RUN/check.log"
cat "$RUN/check.log"

# Neither archived execution nor the checker may alter a frozen input or a
# live source.  All scientific inputs remain ordinary files and no XSM exists.
(
  cd "$RUN"
  sha256sum -c input_manifest.sha256 > input_manifest_post_check.log
  cmp "$UPSTREAM_CELLS" inputs/cells.tsv
  cmp "$UPSTREAM_SUMMARY" inputs/raw_feedback.log
  cmp "$UPSTREAM_CHECK" inputs/upstream_check.log
  cmp "$UPSTREAM_INPUT_MANIFEST" inputs/upstream_input_manifest.sha256
  cmp "$UPSTREAM_ARTIFACT_MANIFEST" inputs/upstream_artifact_manifest.sha256
  cmp "$UPSTREAM_SYMLINK_MANIFEST" inputs/upstream_symlink_manifest.txt
  cmp "$MGX" inputs/dragon370.mgx
  cmp "$TRANSFER_AUDIT" inputs/transfer_audit.json
  cmp "$LEVEL4_SUMMARY" inputs/level4_summary.json
  cmp "$GENERATOR" inputs/feedback_plane_energy.py
  cmp "$CHECKER" inputs/check_feedback_plane_energy.py
  cmp "$RUNNER" inputs/run_feedback_plane_energy.sh
  cmp "$SYMLINK_CHECKER" inputs/check_symlink_manifest.py
  sha256sum -c upstream_sources.sha256 \
    > publication_upstream_sources_check.log
  test "$(find inputs -type f | wc -l | tr -d ' ')" -eq 13
  test -z "$(find inputs -mindepth 1 ! -type f -print)"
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

# Recheck the sealed package without writing into it.  A failed post-publish
# check is quarantined and the previously accepted artifact is restored.
post_publish_ok=1
if ! (
  cd "$FINAL"
  sha256sum -c input_manifest.sha256 > /dev/null
  sha256sum -c artifact_manifest.sha256 > /dev/null
  "$PYTHON_PATH" inputs/check_symlink_manifest.py --internal-only \
    . symlink_manifest.txt > /dev/null
  test ! -s symlink_manifest.txt
  test "$(find inputs -type f | wc -l | tr -d ' ')" -eq 13
  test -z "$(find inputs -mindepth 1 ! -type f -print)"
  test -z "$(find inputs -type f -name '*.xsm' -print)"
  test "$(wc -l < artifact_manifest.sha256 | tr -d ' ')" = \
    "$(find . -type f ! -name artifact_manifest.sha256 \
      | wc -l | tr -d ' ')"
  sha256sum -c upstream_sources.sha256 > /dev/null
  test "$(sha256sum inputs/upstream_input_manifest.sha256 \
    | awk '{print $1}')" = "$EXPECTED_UPSTREAM_INPUT_MANIFEST_SHA256"
  test "$(sha256sum inputs/upstream_artifact_manifest.sha256 \
    | awk '{print $1}')" = "$EXPECTED_UPSTREAM_ARTIFACT_MANIFEST_SHA256"
  test "$(sha256sum inputs/dragon370.mgx | awk '{print $1}')" = \
    "$EXPECTED_MGX_SHA256"
  rg -q '^LEVEL5 FEEDBACK PLANE-ENERGY PASS:' check.log
); then
  post_publish_ok=0
fi
if test "$post_publish_ok" -ne 1; then
  FAILED="$ARTIFACTS/.level5-feedback-plane-energy-post-publish-failed-${STAMP}-$$"
  mv "$FINAL" "$FAILED"
  RUN="$FAILED"
  if test -e "$PREVIOUS"; then
    mv "$PREVIOUS" "$FINAL"
  fi
  exit 2
fi

rm -rf "$PREVIOUS"
echo "FEEDBACK PLANE/ENERGY AUDIT PUBLISHED: $FINAL"
