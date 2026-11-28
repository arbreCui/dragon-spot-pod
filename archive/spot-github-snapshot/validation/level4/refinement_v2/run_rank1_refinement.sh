#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../../.." && pwd)
HERE="$ROOT/validation/level4/refinement_v2"
V1_HERE="$ROOT/validation/level4/refinement"
ARTIFACTS="$ROOT/validation/artifacts"
FINAL=${FINAL_DIR:-"$ARTIFACTS/level4-rank1-refinement-v2"}
PARENT="$ARTIFACTS/level3-oneshot-v3"
RANK_SCREEN="$ARTIFACTS/level3-rank-tolerance"
V1="$ARTIFACTS/level4-refinement-v1-unresolved"
EXPECTED_PARENT_ARTIFACT_MANIFEST_SHA256=5be0ec6eaa4de37cdea6b0f324d96946f22a534267f22aa3f79bb7f672b9f375
EXPECTED_RANK_SCREEN_ARTIFACT_MANIFEST_SHA256=df3a131423e29a03d218eedb5829c24b124e4d944693da750b4fe344285b2e46
EXPECTED_RANK_SCREEN_SELECTION_SHA256=43a671790e8a0e824040baa261b4da1c53638610d3a92c47580b5d72b942bb7c
EXPECTED_V1_ARTIFACT_MANIFEST_SHA256=9f1548877a4d4311c0f66afdf527af7248d3b244c3983d9a3592f5c7ef698864
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level4-rank1-refinement-v2-${STAMP}-$$"
LOCK="$ARTIFACTS/.level4-rank1-refinement-v2.lock"
DLIB370=${DLIB370:-${DRAGON_ROOT}/Dragon/irena_colorset_assembly_pin/pincell/DLIB_370}
FC=${FC:-gfortran}
GANLIB_LIBRARY=${GANLIB_LIBRARY:-"$ROOT/Ganlib/lib/Darwin_arm64/libGanlib.a"}
GANLIB_MODULES=${GANLIB_MODULES:-"$ROOT/Ganlib/lib/Darwin_arm64/modules"}
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
PYTHONDONTWRITEBYTECODE=1
test "$OMP_NUM_THREADS" = "1"
export OMP_NUM_THREADS PYTHONDONTWRITEBYTECODE

# protocol.sha256 is intentionally not created by this runner.  Its presence
# records the independent review/freeze of both protocol inputs.
test -f "$HERE/protocol.md"
test -f "$HERE/cases.tsv"
test -f "$HERE/protocol.sha256"
test "$(awk 'END {print NR+0}' "$HERE/protocol.sha256")" -eq 2
test "$(awk '$2 == "protocol.md" {n += 1} END {print n+0}' \
  "$HERE/protocol.sha256")" -eq 1
test "$(awk '$2 == "cases.tsv" {n += 1} END {print n+0}' \
  "$HERE/protocol.sha256")" -eq 1
(
  cd "$HERE"
  sha256sum -c protocol.sha256
) > /dev/null
test -f "$DLIB370"
test -f "$GANLIB_LIBRARY"
test -f "$GANLIB_MODULES/ganlib.mod"
test -d "$PARENT"
test -d "$RANK_SCREEN"
test -d "$V1"

# This manifest freezes the reviewed v2 implementation independently of the
# already frozen scientific protocol/case matrix.
test -f "$HERE/implementation.sha256"
(
  cd "$HERE"
  sha256sum -c implementation.sha256
) > /dev/null

mkdir -p "$ARTIFACTS"
if [ -e "$FINAL" ]; then
  test -d "$FINAL"
  test -f "$FINAL/artifact_manifest.sha256"
  test -f "$FINAL/input_manifest.sha256"
  test -f "$FINAL/external_input_manifest.sha256"
  test -f "$FINAL/summary.json"
  test -f "$FINAL/summary.tsv"
  test -f "$FINAL/check.log"
  test -f "$FINAL/check.err"
  test ! -s "$FINAL/check.err"
  test -f "$FINAL/inputs/check_rank1_refinement.py"
  test -f "$FINAL/inputs/refinement_core.py"
  test -f "$FINAL/inputs/check_refinement.py"
  test -f "$FINAL/inputs/cases.tsv"
  test -f "$FINAL/inputs/implementation.sha256"
  (
    cd "$FINAL"
    sha256sum -c artifact_manifest.sha256
    sha256sum -c input_manifest.sha256
    sha256sum -c external_input_manifest.sha256
  ) > /dev/null
  rg -q '^EVIDENCE_REVISION=2$' "$FINAL/run_environment.txt"
  rg -q '^FIXED_RANK=1$' "$FINAL/run_environment.txt"
  cmp "$HERE/protocol.md" "$FINAL/inputs/protocol.md"
  cmp "$HERE/protocol.sha256" "$FINAL/inputs/protocol.sha256"
  cmp "$HERE/cases.tsv" "$FINAL/inputs/cases.tsv"
  cmp "$HERE/implementation.sha256" \
    "$FINAL/inputs/implementation.sha256"
  cmp "$HERE/check_rank1_refinement.py" \
    "$FINAL/inputs/check_rank1_refinement.py"
  cmp "$HERE/test_check_rank1_refinement.py" \
    "$FINAL/inputs/test_check_rank1_refinement.py"
  cmp "$HERE/raw_rank1_heldout_xsm.f90" \
    "$FINAL/inputs/raw_rank1_heldout_xsm.f90"
  cmp "$HERE/run_rank1_refinement.sh" \
    "$FINAL/inputs/run_rank1_refinement.sh"
  cmp "$V1_HERE/check_refinement.py" \
    "$FINAL/inputs/refinement_core.py"
  cmp "$V1_HERE/check_refinement.py" \
    "$FINAL/inputs/check_refinement.py"
  cmp "$V1_HERE/test_check_refinement.py" \
    "$FINAL/inputs/test_refinement_core.py"
  cmp "$V1_HERE/build_snapshot_seed.x2m" \
    "$FINAL/inputs/build_snapshot_seed.x2m"
  cmp "$V1_HERE/check_seed.py" "$FINAL/inputs/check_seed.py"
  cmp "$V1_HERE/solve_arm.x2m" "$FINAL/inputs/solve_arm.x2m"
  cmp "$V1_HERE/raw_level4_xsm.f90" \
    "$FINAL/inputs/raw_level4_xsm.f90"
  cmp "$ROOT/validation/level3/rank_case_contract.py" \
    "$FINAL/inputs/rank_case_contract.py"
  EXISTING_STATUS=$(PYTHONPATH="$FINAL/inputs" python3 -B \
    "$FINAL/inputs/check_rank1_refinement.py" --verify-only "$FINAL")
  echo "$EXISTING_STATUS" | \
    rg -q '^LEVEL4 RANK1 REFINEMENT STATUS: (QUALIFIED-R1|UNRESOLVED)$'
  echo "LEVEL4 RANK1 REFINEMENT V2 EVIDENCE ALREADY SEALED: $FINAL"
  cat "$FINAL/summary.tsv"
  exit 0
fi
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another Level-4 rank-one refinement v2 run owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if [ "$status" -ne 0 ]; then
    echo "LEVEL4 RANK1 REFINEMENT V2 FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p "$RUN/inputs/parent" "$RUN/inputs/rank_screen"
mkdir -p "$RUN/inputs/ganlib_modules" "$RUN/seed" "$RUN/arms" "$RUN/raw"

# Revalidate the formal Level-3 parent through its own idempotent runner, then
# verify its sealed manifest independently before copying its binding files.
FINAL_DIR="$PARENT" sh "$ROOT/validation/level3/run_level3_oneshot.sh" \
  > "$RUN/parent_binding_check.log" 2> "$RUN/parent_binding_check.err"
test ! -s "$RUN/parent_binding_check.err"
test -f "$PARENT/artifact_manifest.sha256"
test "$(sha256sum "$PARENT/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_PARENT_ARTIFACT_MANIFEST_SHA256"
(
  cd "$PARENT"
  sha256sum -c artifact_manifest.sha256
) > "$RUN/parent_artifact_manifest_check.log"

# Rank is inherited, never selected here.  Bind the complete sealed screen and
# require its frozen decision to be exactly rank one before any new solve.
test -f "$RANK_SCREEN/artifact_manifest.sha256"
test -f "$RANK_SCREEN/input_manifest.sha256"
test -f "$RANK_SCREEN/selection.log"
test -f "$RANK_SCREEN/run_environment.txt"
test "$(sha256sum "$RANK_SCREEN/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_RANK_SCREEN_ARTIFACT_MANIFEST_SHA256"
test "$(sha256sum "$RANK_SCREEN/selection.log" | awk '{print $1}')" = \
  "$EXPECTED_RANK_SCREEN_SELECTION_SHA256"
(
  cd "$RANK_SCREEN"
  sha256sum -c artifact_manifest.sha256
) > "$RUN/rank_screen_artifact_manifest_check.log"
rg -q '^LEVEL3 RANK SCREEN PASS: largest admissible rank=1; admissible=\[1\];' \
  "$RANK_SCREEN/selection.log"

# Revision 2 is valid only after revision 1 has been independently sealed as
# its partial absorbing failure.  Absence is not an optional provenance path.
test -f "$V1/artifact_manifest.sha256"
test -f "$V1/input_manifest.sha256"
test -f "$V1/run_environment.txt"
test -f "$V1/seal/unresolved_summary.json"
test -f "$V1/seal/arm_status.tsv"
test -f "$V1/seal/failure_witness.json"
test -f "$V1/seal/verify_unresolved.py"
test "$(sha256sum "$V1/artifact_manifest.sha256" | awk '{print $1}')" = \
  "$EXPECTED_V1_ARTIFACT_MANIFEST_SHA256"
(
  cd "$V1"
  sha256sum -c artifact_manifest.sha256
) > "$RUN/v1_artifact_manifest_check.log"
V1_STATUS=$(python3 -B -c \
  'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["scientific_status"])' \
  "$V1/seal/unresolved_summary.json")
test "$V1_STATUS" = "UNRESOLVED"
python3 -B "$V1/seal/verify_unresolved.py" "$V1" \
  > "$RUN/v1_unresolved_replay.json"
mkdir "$RUN/inputs/v1"
cp "$V1/artifact_manifest.sha256" "$RUN/inputs/v1/"
cp "$V1/input_manifest.sha256" "$RUN/inputs/v1/"
cp "$V1/run_environment.txt" "$RUN/inputs/v1/"
cp "$V1/seal/unresolved_summary.json" "$RUN/inputs/v1/"
cp "$V1/seal/arm_status.tsv" "$RUN/inputs/v1/"
cp "$V1/seal/failure_witness.json" "$RUN/inputs/v1/"
cmp "$V1/artifact_manifest.sha256" \
  "$RUN/inputs/v1/artifact_manifest.sha256"
V1_BINDING=required-unresolved

cp "$PARENT/inputs/Dragon" "$RUN/inputs/Dragon"
cp "$PARENT/inputs/SpotSnapBld.c2m" "$RUN/inputs/SpotSnapBld.c2m"
cp "$PARENT/inputs/rnr_cc.c2m" "$RUN/inputs/rnr_cc.c2m"
cp "$PARENT/inputs/rnr_interpol.c2m" "$RUN/inputs/rnr_interpol.c2m"
cp "$PARENT/inputs/irena_pincell.dat" "$RUN/inputs/irena_pincell.dat"
cp "$PARENT/input_manifest.sha256" "$RUN/inputs/parent/"
cp "$PARENT/artifact_manifest.sha256" "$RUN/inputs/parent/"
cp "$PARENT/run_environment.txt" "$RUN/inputs/parent/"
cp "$RANK_SCREEN/input_manifest.sha256" "$RUN/inputs/rank_screen/"
cp "$RANK_SCREEN/artifact_manifest.sha256" "$RUN/inputs/rank_screen/"
cp "$RANK_SCREEN/selection.log" "$RUN/inputs/rank_screen/"
cp "$RANK_SCREEN/run_environment.txt" "$RUN/inputs/rank_screen/"
cmp "$PARENT/artifact_manifest.sha256" \
  "$RUN/inputs/parent/artifact_manifest.sha256"
cmp "$RANK_SCREEN/artifact_manifest.sha256" \
  "$RUN/inputs/rank_screen/artifact_manifest.sha256"
cmp "$RANK_SCREEN/selection.log" "$RUN/inputs/rank_screen/selection.log"

cp "$HERE/protocol.md" "$RUN/inputs/"
cp "$HERE/protocol.sha256" "$RUN/inputs/"
cp "$HERE/implementation.sha256" "$RUN/inputs/"
cp "$HERE/cases.tsv" "$RUN/inputs/"
cp "$HERE/check_rank1_refinement.py" "$RUN/inputs/"
cp "$HERE/test_check_rank1_refinement.py" "$RUN/inputs/"
cp "$HERE/raw_rank1_heldout_xsm.f90" "$RUN/inputs/"
cp "$HERE/run_rank1_refinement.sh" "$RUN/inputs/"
cp "$V1_HERE/build_snapshot_seed.x2m" "$RUN/inputs/"
cp "$V1_HERE/check_seed.py" "$RUN/inputs/"
cp "$V1_HERE/solve_arm.x2m" "$RUN/inputs/"
cp "$V1_HERE/raw_level4_xsm.f90" "$RUN/inputs/"
cp "$V1_HERE/check_refinement.py" "$RUN/inputs/refinement_core.py"
cp "$V1_HERE/check_refinement.py" "$RUN/inputs/check_refinement.py"
cp "$V1_HERE/test_check_refinement.py" "$RUN/inputs/test_refinement_core.py"
cp "$ROOT/validation/level3/rank_case_contract.py" "$RUN/inputs/"
cp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
cp "$GANLIB_MODULES"/*.mod "$RUN/inputs/ganlib_modules/"
chmod +x "$RUN/inputs/Dragon"
cp "$RUN/inputs/cases.tsv" "$RUN/cases.tsv"
cmp "$HERE/cases.tsv" "$RUN/inputs/cases.tsv"
cmp "$RUN/inputs/cases.tsv" "$RUN/cases.tsv"

# Close the preflight/copy race: recheck the reviewed source manifest and then
# require every copied implementation file to equal that reviewed source.
(
  cd "$HERE"
  sha256sum -c protocol.sha256
  sha256sum -c implementation.sha256
) > /dev/null
cmp "$HERE/protocol.md" "$RUN/inputs/protocol.md"
cmp "$HERE/protocol.sha256" "$RUN/inputs/protocol.sha256"
cmp "$HERE/implementation.sha256" "$RUN/inputs/implementation.sha256"
cmp "$HERE/check_rank1_refinement.py" \
  "$RUN/inputs/check_rank1_refinement.py"
cmp "$HERE/test_check_rank1_refinement.py" \
  "$RUN/inputs/test_check_rank1_refinement.py"
cmp "$HERE/raw_rank1_heldout_xsm.f90" \
  "$RUN/inputs/raw_rank1_heldout_xsm.f90"
cmp "$HERE/run_rank1_refinement.sh" \
  "$RUN/inputs/run_rank1_refinement.sh"
cmp "$V1_HERE/check_refinement.py" "$RUN/inputs/refinement_core.py"
cmp "$V1_HERE/check_refinement.py" "$RUN/inputs/check_refinement.py"
cmp "$V1_HERE/test_check_refinement.py" \
  "$RUN/inputs/test_refinement_core.py"
cmp "$V1_HERE/build_snapshot_seed.x2m" \
  "$RUN/inputs/build_snapshot_seed.x2m"
cmp "$V1_HERE/check_seed.py" "$RUN/inputs/check_seed.py"
cmp "$V1_HERE/solve_arm.x2m" "$RUN/inputs/solve_arm.x2m"
cmp "$V1_HERE/raw_level4_xsm.f90" "$RUN/inputs/raw_level4_xsm.f90"
cmp "$ROOT/validation/level3/rank_case_contract.py" \
  "$RUN/inputs/rank_case_contract.py"

(
  cd "$RUN/inputs"
  sha256sum -c protocol.sha256
) > "$RUN/protocol_hash_check.log"

# The only transport paths are the fresh offline snapshot build and the eight
# frozen one-shot axial arms.  Reject reference, feedback and online-radial
# hooks before compiling or solving anything.
if rg -qi '\b(statepoint|check_reference|build_reference|level4_summary)\b' \
  "$RUN/inputs/build_snapshot_seed.x2m" \
  "$RUN/inputs/solve_arm.x2m" "$RUN/inputs/cases.tsv"; then
  echo "rank-one refinement transport inputs contain an external-reference path" >&2
  exit 2
fi
if rg -qi '\b(SPOLEAK|SPOFSRC|SPOPROJ|SPOCONV)[[:space:]]*:|SpotPlaneFS|SpotRefFS|SpotRefresh|SPOT-LEAK1D' \
  "$RUN/inputs/build_snapshot_seed.x2m" "$RUN/inputs/solve_arm.x2m"; then
  echo "rank-one refinement input contains feedback or an online radial path" >&2
  exit 2
fi

EXPECTED_CASE_HEADER=$(printf 'case_no\tid\tnsnapshot\trank\tsplit\tsn\tepsilon')
test "$(head -n 1 "$RUN/inputs/cases.tsv")" = "$EXPECTED_CASE_HEADER"
test "$(awk -F '\t' 'NF != 7 {n += 1} END {print n+0}' \
  "$RUN/inputs/cases.tsv")" -eq 0
test "$(awk -F '\t' 'NR > 1 {n += 1} END {print n+0}' \
  "$RUN/inputs/cases.tsv")" -eq 8
test "$(awk -F '\t' 'NR > 1 && ($1 != NR-1 || $4 != 1) {n += 1} \
  END {print n+0}' "$RUN/inputs/cases.tsv")" -eq 0
PYTHONPATH="$RUN/inputs" python3 -B -c \
  'from pathlib import Path; import check_rank1_refinement as c; c.read_cases(Path(__import__("sys").argv[1]))' \
  "$RUN/inputs/cases.tsv"

check_read_only_reader() {
  reader_source=$1
  reader_label=$2
  if rg -qi '\b(LCMPUT|LCMPDL|LCMPPD|LCMPPL|LCMPTC|LCMPLC|LCMEQU|LCMDEL|LCMEXP|REDPUT)[[:space:]]*\(' \
    "$reader_source"; then
    echo "$reader_label contains an LCM mutation" >&2
    exit 2
  fi
  if rg -qi '^[[:space:]]*(call[[:space:]]+)?(SPO[A-Z0-9_]*|SPOT[A-Z0-9_]*|ASM|FLU[A-Z0-9_]*|DRAGON)[[:space:]]*[:(]' \
    "$reader_source"; then
    echo "$reader_label contains a solver call" >&2
    exit 2
  fi
  lcmop_count=$(rg -ic 'call[[:space:]]+LCMOP[[:space:]]*\(' \
    "$reader_source" || true)
  read_only_lcmop_count=$(rg -ic \
    'call[[:space:]]+LCMOP[[:space:]]*\([^,]+,[^,]+,[[:space:]]*2[[:space:]]*,[[:space:]]*2[[:space:]]*,[[:space:]]*0[[:space:]]*\)' \
    "$reader_source" || true)
  test "$lcmop_count" -ge 1
  test "$read_only_lcmop_count" -eq "$lcmop_count"
}

check_read_only_reader "$RUN/inputs/raw_level4_xsm.f90" \
  "raw complete-flux reader"
check_read_only_reader "$RUN/inputs/raw_rank1_heldout_xsm.f90" \
  "raw rank-one held-out reader"

FC_PATH=$(command -v "$FC")
BUILD_FLAGS='-std=f2008 -O0 -ffp-contract=off -fno-fast-math -Wall -Wextra'
{
  echo "FC=$FC_PATH"
  "$FC_PATH" --version | head -1
  echo "FLAGS=$BUILD_FLAGS"
  echo "GANLIB_LIBRARY=inputs/libGanlib.a"
  echo "OMP_NUM_THREADS=$OMP_NUM_THREADS"
  uname -a
} > "$RUN/build_environment.txt"

"$FC_PATH" -std=f2008 -O0 -ffp-contract=off -fno-fast-math \
  -Wall -Wextra -I "$RUN/inputs/ganlib_modules" \
  "$RUN/inputs/raw_level4_xsm.f90" "$RUN/inputs/libGanlib.a" -lstdc++ \
  -o "$RUN/inputs/raw_level4_xsm" \
  > "$RUN/build_flux_reader.log" 2> "$RUN/build_flux_reader.err"
test ! -s "$RUN/build_flux_reader.err"
test -x "$RUN/inputs/raw_level4_xsm"

"$FC_PATH" -std=f2008 -O0 -ffp-contract=off -fno-fast-math \
  -Wall -Wextra -I "$RUN/inputs/ganlib_modules" \
  "$RUN/inputs/raw_rank1_heldout_xsm.f90" \
  "$RUN/inputs/libGanlib.a" -lstdc++ \
  -o "$RUN/inputs/raw_rank1_heldout_xsm" \
  > "$RUN/build_heldout_reader.log" 2> "$RUN/build_heldout_reader.err"
test ! -s "$RUN/build_heldout_reader.err"
test -x "$RUN/inputs/raw_rank1_heldout_xsm"

for reader in raw_level4_xsm raw_rank1_heldout_xsm; do
  nm "$RUN/inputs/$reader" > "$RUN/nm_$reader.log"
  if rg -qi '[[:space:]](spopod_|spoasm_|spolib_|spole[0-9a-z_]*|spoconv_|spoproj_|spofsrc_|spot[a-z0-9_]*|flu[a-z0-9_]*|dragon_)$' \
    "$RUN/nm_$reader.log"; then
    echo "Ganlib-only reader $reader contains a solver symbol" >&2
    exit 2
  fi
done

python3 -B "$RUN/inputs/test_check_rank1_refinement.py" \
  > "$RUN/checker_tests.log" 2>&1
python3 -B "$RUN/inputs/test_refinement_core.py" \
  > "$RUN/refinement_core_tests.log" 2>&1

# Freeze every local executable/input before the fresh snapshot seed and arms.
(
  cd "$RUN"
  find inputs -type f -exec sha256sum {} \; | sort > input_manifest.sha256
  sha256sum "$DLIB370" > external_input_manifest.sha256
  sha256sum -c input_manifest.sha256 > input_manifest_check_before.log
  sha256sum -c external_input_manifest.sha256 \
    > external_input_check_before.log
)

{
  echo "EVIDENCE_REVISION=2"
  echo "METHOD=one-shot Galerkin-SPOD with offline balance-derived radial closure"
  echo "FIXED_RANK=1"
  echo "RANK_SELECTION_PERFORMED=0"
  echo "REFERENCE_VISIBILITY=NONE"
  echo "ONLINE_RADIAL_SOLVES=0"
  echo "AXIAL_TO_RADIAL_FEEDBACK=0"
  echo "RELAXATION_PARAMETERS=0"
  echo "EMPIRICAL_MODEL_PARAMETERS=0"
  echo "PROTOCOL_SHA256=$(sha256sum "$RUN/inputs/protocol.md" | awk '{print $1}')"
  echo "CASES_SHA256=$(sha256sum "$RUN/inputs/cases.tsv" | awk '{print $1}')"
  echo "IMPLEMENTATION_MANIFEST_SHA256=$(sha256sum "$RUN/inputs/implementation.sha256" | awk '{print $1}')"
  echo "PARENT_LEVEL3=$PARENT"
  echo "PARENT_INPUT_MANIFEST_SHA256=$(sha256sum "$RUN/inputs/parent/input_manifest.sha256" | awk '{print $1}')"
  echo "PARENT_ARTIFACT_MANIFEST_SHA256=$(sha256sum "$RUN/inputs/parent/artifact_manifest.sha256" | awk '{print $1}')"
  echo "RANK_SCREEN=$RANK_SCREEN"
  echo "RANK_SCREEN_INPUT_MANIFEST_SHA256=$(sha256sum "$RUN/inputs/rank_screen/input_manifest.sha256" | awk '{print $1}')"
  echo "RANK_SCREEN_ARTIFACT_MANIFEST_SHA256=$(sha256sum "$RUN/inputs/rank_screen/artifact_manifest.sha256" | awk '{print $1}')"
  echo "RANK_SCREEN_SELECTION_SHA256=$(sha256sum "$RUN/inputs/rank_screen/selection.log" | awk '{print $1}')"
  echo "V1_BINDING=$V1_BINDING"
  echo "V1_ARTIFACT=$V1"
  echo "V1_ARTIFACT_MANIFEST_SHA256=$(sha256sum "$RUN/inputs/v1/artifact_manifest.sha256" | awk '{print $1}')"
  echo "DRAGON_EXECUTED=inputs/Dragon"
  echo "DRAGON_SHA256=$(sha256sum "$RUN/inputs/Dragon" | awk '{print $1}')"
  echo "RUNNER_SHA256=$(sha256sum "$RUN/inputs/run_rank1_refinement.sh" | awk '{print $1}')"
  echo "FLUX_READER_SHA256=$(sha256sum "$RUN/inputs/raw_level4_xsm" | awk '{print $1}')"
  echo "HELDOUT_READER_SHA256=$(sha256sum "$RUN/inputs/raw_rank1_heldout_xsm" | awk '{print $1}')"
  echo "DLIB370=$DLIB370"
  echo "OMP_NUM_THREADS=$OMP_NUM_THREADS"
} > "$RUN/run_environment.txt"

# Build the fresh five-snapshot seed once.  S3 and S5 are two immutable views
# of the same run, so their common training states cannot drift independently.
ln -s "$DLIB370" "$RUN/seed/DLIB8R1_370"
ln -s ../inputs/SpotSnapBld.c2m "$RUN/seed/SpotSnapBld.c2m"
ln -s ../inputs/rnr_cc.c2m "$RUN/seed/rnr_cc.c2m"
ln -s ../inputs/rnr_interpol.c2m "$RUN/seed/rnr_interpol.c2m"
ln -s ../inputs/irena_pincell.dat "$RUN/seed/irena_pincell.dat"
(
  cd "$RUN/seed"
  ../inputs/Dragon < ../inputs/build_snapshot_seed.x2m \
    > seed.log 2> seed.err
)
test ! -s "$RUN/seed/seed.err"
python3 -B "$RUN/inputs/check_seed.py" "$RUN/seed/seed.log" \
  > "$RUN/seed/check.log"
cat "$RUN/seed/check.log"
test -s "$RUN/seed/snapshot3.xsm"
test -s "$RUN/seed/snapshot5.xsm"
chmod 444 "$RUN/seed/snapshot3.xsm" "$RUN/seed/snapshot5.xsm"
SEED3_SHA256=$(sha256sum "$RUN/seed/snapshot3.xsm" | awk '{print $1}')
SEED5_SHA256=$(sha256sum "$RUN/seed/snapshot5.xsm" | awk '{print $1}')

run_arm() {
  case_no=$1
  case_id=$2
  nsnapshot=$3
  rank=$4
  split=$5
  sn=$6
  epsilon=$7
  arm="$RUN/arms/$case_id"
  test "$rank" -eq 1
  mkdir "$arm"
  case "$nsnapshot" in
    3) snapshot_file=snapshot3.xsm ;;
    5) snapshot_file=snapshot5.xsm ;;
    *) echo "invalid snapshot count in cases.tsv: $nsnapshot" >&2; exit 2 ;;
  esac
  ln -s "../../seed/$snapshot_file" "$arm/snapshots.xsm"
  sed \
    -e "s/@CASE_NO@/$case_no/" \
    -e "s/@NSNAPSHOT@/$nsnapshot/" \
    -e "s/@RANK@/$rank/" \
    -e "s/@SPLIT@/$split/" \
    -e "s/@SN@/$sn/" \
    -e "s/@EPSILON@/$epsilon/" \
    "$RUN/inputs/solve_arm.x2m" > "$arm/input.x2m"
  if rg -q '@[A-Z_]+@' "$arm/input.x2m"; then
    echo "unexpanded arm token for $case_id" >&2
    exit 2
  fi
  (
    cd "$arm"
    ../../inputs/Dragon < input.x2m > arm.log 2> arm.err
  )
  test ! -s "$arm/arm.err"
  test -s "$arm/flux.xsm"
  test -s "$arm/system.xsm"
  test -s "$arm/track.xsm"
  (
    cd "$RUN"
    inputs/raw_level4_xsm flux \
      "arms/$case_id/flux.xsm" "arms/$case_id/track.xsm" \
      "raw/$case_id.tsv"
  ) > "$arm/raw.log" 2> "$arm/raw.err"
  test ! -s "$arm/raw.err"
  test -s "$RUN/raw/$case_id.tsv"
}

ABSORBING_FAILURE=
tab=$(printf '\t')
while IFS="$tab" read -r case_no case_id nsnapshot rank split sn epsilon; do
  test "$case_no" != "case_no" || continue
  echo "LEVEL4 RANK1 REFINEMENT V2 ARM START: $case_id"
  run_arm "$case_no" "$case_id" "$nsnapshot" "$rank" "$split" "$sn" "$epsilon"
  PYTHONPATH="$RUN/inputs" python3 -B \
    "$RUN/inputs/check_rank1_refinement.py" --classify-arm \
    "$RUN/inputs/cases.tsv" "$case_id" "$RUN/arms/$case_id/arm.log" \
    > "$RUN/arms/$case_id/terminal_check.log" \
    2> "$RUN/arms/$case_id/terminal_check.err"
  test ! -s "$RUN/arms/$case_id/terminal_check.err"
  TERMINAL_STATUS=$(cat "$RUN/arms/$case_id/terminal_check.log")
  case "$TERMINAL_STATUS" in
    PASS) ;;
    FAIL)
      ABSORBING_FAILURE=$case_id
      echo "LEVEL4 RANK1 REFINEMENT V2 ABSORBING STRICT FAILURE: $case_id"
      ;;
    *)
      echo "invalid terminal classification for $case_id" >&2
      exit 2
      ;;
  esac
  echo "LEVEL4 RANK1 REFINEMENT V2 ARM END: $case_id"
  test -z "$ABSORBING_FAILURE" || break
done < "$RUN/inputs/cases.tsv"

test "$SEED3_SHA256" = "$(sha256sum "$RUN/seed/snapshot3.xsm" | awk '{print $1}')"
test "$SEED5_SHA256" = "$(sha256sum "$RUN/seed/snapshot5.xsm" | awk '{print $1}')"

# Export the actual rank-one S3 basis and held-out states only after all arms.
# The reader itself enforces bit-identical S3/S5 training members 1/3/5.
if [ -z "$ABSORBING_FAILURE" ]; then
  (
    cd "$RUN"
    inputs/raw_rank1_heldout_xsm \
      arms/s3_e2_m40_s12_r1/system.xsm \
      seed/snapshot3.xsm seed/snapshot5.xsm raw
  ) > "$RUN/raw/heldout_reader.log" 2> "$RUN/raw/heldout_reader.err"
  test ! -s "$RUN/raw/heldout_reader.err"
  test -s "$RUN/raw/basis.tsv"
  test -s "$RUN/raw/heldout.tsv"
fi

python3 -B "$RUN/inputs/check_rank1_refinement.py" "$RUN" \
  > "$RUN/check.log" 2> "$RUN/check.err"
test ! -s "$RUN/check.err"
cat "$RUN/check.log"
test -f "$RUN/summary.json"
test -f "$RUN/summary.tsv"
rg -q '^LEVEL4 RANK1 REFINEMENT STATUS: (QUALIFIED-R1|UNRESOLVED)$' \
  "$RUN/check.log"
rg -q '^status\t(QUALIFIED-R1|UNRESOLVED)\t' "$RUN/summary.tsv"

# Revalidate all three immutable parents after the scientific work.
(
  cd "$PARENT"
  sha256sum -c artifact_manifest.sha256
) > "$RUN/parent_artifact_manifest_check_after.log"
(
  cd "$RANK_SCREEN"
  sha256sum -c artifact_manifest.sha256
) > "$RUN/rank_screen_artifact_manifest_check_after.log"
(
  cd "$V1"
  sha256sum -c artifact_manifest.sha256
) > "$RUN/v1_artifact_manifest_check_after.log"

# Recheck every frozen input, external library and immutable seed after work.
(
  cd "$RUN"
  sha256sum -c input_manifest.sha256 > input_manifest_check_after.log
  sha256sum -c external_input_manifest.sha256 \
    > external_input_check_after.log
  test "$SEED3_SHA256" = "$(sha256sum seed/snapshot3.xsm | awk '{print $1}')"
  test "$SEED5_SHA256" = "$(sha256sum seed/snapshot5.xsm | awk '{print $1}')"
  find . -type l -print | sort | while IFS= read -r link; do
    echo "$link -> $(readlink "$link")"
  done > symlink_manifest.txt
  find . -type f ! -name artifact_manifest.sha256 \
    -exec sha256sum {} \; | sort > artifact_manifest.sha256
  sha256sum -c artifact_manifest.sha256 > /dev/null
)

test ! -e "$FINAL"
mv "$RUN" "$FINAL"
RUN="$FINAL"
echo "LEVEL4 RANK1 REFINEMENT V2 EVIDENCE PUBLISHED: $FINAL"
cat "$FINAL/summary.tsv"
