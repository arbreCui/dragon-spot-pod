#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../../.." && pwd)
HERE="$ROOT/validation/level4/refinement"
ARTIFACTS="$ROOT/validation/artifacts"
FINAL=${FINAL_DIR:-"$ARTIFACTS/level4-refinement-v1"}
PARENT="$ARTIFACTS/level3-oneshot-v3"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level4-refinement-v1-${STAMP}-$$"
LOCK="$ARTIFACTS/.level4-refinement-v1.lock"
DLIB370=${DLIB370:-${DRAGON_ROOT}/Dragon/irena_colorset_assembly_pin/pincell/DLIB_370}
FC=${FC:-gfortran}
GANLIB_LIBRARY=${GANLIB_LIBRARY:-"$ROOT/Ganlib/lib/Darwin_arm64/libGanlib.a"}
GANLIB_MODULES=${GANLIB_MODULES:-"$ROOT/Ganlib/lib/Darwin_arm64/modules"}
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS PYTHONDONTWRITEBYTECODE

test -f "$HERE/protocol.md"
test -f "$HERE/protocol.sha256"
(
  cd "$HERE"
  sha256sum -c protocol.sha256
) > /dev/null
test -f "$DLIB370"
test -f "$GANLIB_LIBRARY"
test -f "$GANLIB_MODULES/ganlib.mod"
test -d "$PARENT"

mkdir -p "$ARTIFACTS"
if [ -e "$FINAL" ]; then
  test -d "$FINAL"
  test -f "$FINAL/artifact_manifest.sha256"
  (
    cd "$FINAL"
    sha256sum -c artifact_manifest.sha256
  ) > /dev/null
  echo "LEVEL4 REFINEMENT EVIDENCE ALREADY SEALED: $FINAL"
  test -f "$FINAL/summary.tsv" && cat "$FINAL/summary.tsv"
  exit 0
fi
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another Level-4 refinement run owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if [ "$status" -ne 0 ]; then
    echo "LEVEL4 REFINEMENT FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p "$RUN/inputs/parent" "$RUN/inputs/ganlib_modules"
mkdir -p "$RUN/seed" "$RUN/arms" "$RUN/raw"

# First prove that the current formal Level-3 path still binds to its accepted
# v3 parent.  The refinement then executes the parent's frozen Dragon binary
# and radial procedures, not an unrecorded rebuild.
FINAL_DIR="$PARENT" sh "$ROOT/validation/level3/run_level3_oneshot.sh" \
  > "$RUN/parent_binding_check.log" 2> "$RUN/parent_binding_check.err"
test ! -s "$RUN/parent_binding_check.err"

cp "$PARENT/inputs/Dragon" "$RUN/inputs/Dragon"
cp "$PARENT/inputs/SpotSnapBld.c2m" "$RUN/inputs/SpotSnapBld.c2m"
cp "$PARENT/inputs/rnr_cc.c2m" "$RUN/inputs/rnr_cc.c2m"
cp "$PARENT/inputs/rnr_interpol.c2m" "$RUN/inputs/rnr_interpol.c2m"
cp "$PARENT/inputs/irena_pincell.dat" "$RUN/inputs/irena_pincell.dat"
cp "$PARENT/input_manifest.sha256" "$RUN/inputs/parent/"
cp "$PARENT/artifact_manifest.sha256" "$RUN/inputs/parent/"
cp "$PARENT/run_environment.txt" "$RUN/inputs/parent/"
cp "$HERE/protocol.md" "$RUN/inputs/"
cp "$HERE/protocol.sha256" "$RUN/inputs/"
cp "$HERE/build_snapshot_seed.x2m" "$RUN/inputs/"
cp "$HERE/solve_arm.x2m" "$RUN/inputs/"
cp "$HERE/cases.tsv" "$RUN/inputs/"
cp "$HERE/check_seed.py" "$RUN/inputs/"
cp "$HERE/check_refinement.py" "$RUN/inputs/"
cp "$HERE/test_check_refinement.py" "$RUN/inputs/"
cp "$HERE/raw_level4_xsm.f90" "$RUN/inputs/"
cp "$ROOT/validation/level3/rank_case_contract.py" "$RUN/inputs/"
cp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
cp "$GANLIB_MODULES"/*.mod "$RUN/inputs/ganlib_modules/"
chmod +x "$RUN/inputs/Dragon"
cp "$RUN/inputs/cases.tsv" "$RUN/cases.tsv"
cmp "$RUN/inputs/cases.tsv" "$RUN/cases.tsv"

(
  cd "$RUN/inputs"
  sha256sum -c protocol.sha256
) > "$RUN/protocol_hash_check.log"
if rg -qi '\b(statepoint|check_reference|build_reference|level4_summary)\b' \
  "$RUN/inputs/build_snapshot_seed.x2m" \
  "$RUN/inputs/solve_arm.x2m" "$RUN/inputs/cases.tsv"; then
  echo "refinement transport inputs contain an independent-reference path" >&2
  exit 2
fi
if rg -qi '\b(SPOLEAK|SPOFSRC|SPOPROJ|SPOCONV)[[:space:]]*:|SpotPlaneFS|SpotRefFS|SpotRefresh|SPOT-LEAK1D' \
  "$RUN/inputs/build_snapshot_seed.x2m" "$RUN/inputs/solve_arm.x2m"; then
  echo "refinement input contains feedback or an online radial path" >&2
  exit 2
fi
test "$(awk -F '\t' 'NR > 1 {n += 1} END {print n+0}' "$RUN/inputs/cases.tsv")" -eq 11
test "$(awk -F '\t' 'NF != 7 {n += 1} END {print n+0}' "$RUN/inputs/cases.tsv")" -eq 0
EXPECTED_CASE_HEADER=$(printf 'case_no\tid\tnsnapshot\trank\tsplit\tsn\tepsilon')
test "$(head -n 1 "$RUN/inputs/cases.tsv")" = "$EXPECTED_CASE_HEADER"

if rg -qi '\b(LCMPUT|LCMPDL|LCMPPD|LCMPPL|LCMPTC|LCMPLC|LCMEQU|LCMDEL|LCMEXP|REDPUT)[[:space:]]*\(' \
  "$RUN/inputs/raw_level4_xsm.f90"; then
  echo "raw Level-4 reader contains an LCM mutation" >&2
  exit 2
fi
if rg -qi '^[[:space:]]*(call[[:space:]]+)?(SPO[A-Z0-9_]*|SPOT[A-Z0-9_]*|ASM|FLU[A-Z0-9_]*|DRAGON)[[:space:]]*[:(]' \
  "$RUN/inputs/raw_level4_xsm.f90"; then
  echo "raw Level-4 reader contains a solver call" >&2
  exit 2
fi
LCMOP_COUNT=$(rg -ic 'call[[:space:]]+LCMOP[[:space:]]*\(' \
  "$RUN/inputs/raw_level4_xsm.f90" || true)
READ_ONLY_LCMOP_COUNT=$(rg -ic \
  'call[[:space:]]+LCMOP[[:space:]]*\([^,]+,[^,]+,[[:space:]]*2[[:space:]]*,[[:space:]]*2[[:space:]]*,[[:space:]]*0[[:space:]]*\)' \
  "$RUN/inputs/raw_level4_xsm.f90" || true)
test "$LCMOP_COUNT" -ge 1
test "$READ_ONLY_LCMOP_COUNT" -eq "$LCMOP_COUNT"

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
  > "$RUN/build.log" 2> "$RUN/build.err"
test ! -s "$RUN/build.err"
test -x "$RUN/inputs/raw_level4_xsm"
nm "$RUN/inputs/raw_level4_xsm" > "$RUN/nm.log"
if rg -qi '[[:space:]](spopod_|spoasm_|spolib_|spole[0-9a-z_]*|spoconv_|spoproj_|spofsrc_|spot[a-z0-9_]*|flu[a-z0-9_]*|dragon_)$' \
  "$RUN/nm.log"; then
  echo "Ganlib-only Level-4 reader contains a solver symbol" >&2
  exit 2
fi

python3 -B "$RUN/inputs/test_check_refinement.py" \
  > "$RUN/checker_tests.log"

# Freeze every local executable/input before the first new scientific solve.
(
  cd "$RUN"
  find inputs -type f -exec sha256sum {} \; | sort > input_manifest.sha256
  sha256sum "$DLIB370" > external_input_manifest.sha256
  sha256sum -c input_manifest.sha256 > input_manifest_check_before.log
  sha256sum -c external_input_manifest.sha256 \
    > external_input_check_before.log
)
{
  echo "EVIDENCE_REVISION=1"
  echo "METHOD=one-shot Galerkin-SPOD with offline balance-derived radial closure"
  echo "REFERENCE_VISIBILITY=NONE"
  echo "ONLINE_RADIAL_SOLVES=0"
  echo "AXIAL_TO_RADIAL_FEEDBACK=0"
  echo "EMPIRICAL_MODEL_PARAMETERS=0"
  echo "PROTOCOL_SHA256=$(sha256sum "$RUN/inputs/protocol.md" | awk '{print $1}')"
  echo "PARENT_LEVEL3=$PARENT"
  echo "PARENT_INPUT_MANIFEST_SHA256=$(sha256sum "$PARENT/input_manifest.sha256" | awk '{print $1}')"
  echo "PARENT_ARTIFACT_MANIFEST_SHA256=$(sha256sum "$PARENT/artifact_manifest.sha256" | awk '{print $1}')"
  echo "DRAGON_EXECUTED=inputs/Dragon"
  echo "DRAGON_SHA256=$(sha256sum "$RUN/inputs/Dragon" | awk '{print $1}')"
  echo "DLIB370=$DLIB370"
  echo "OMP_NUM_THREADS=$OMP_NUM_THREADS"
} > "$RUN/run_environment.txt"

# Build the five frozen radial snapshots once.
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
}

tab=$(printf '\t')
while IFS="$tab" read -r case_no case_id nsnapshot rank split sn epsilon; do
  test "$case_no" != "case_no" || continue
  echo "LEVEL4 REFINEMENT ARM START: $case_id"
  run_arm "$case_no" "$case_id" "$nsnapshot" "$rank" "$split" "$sn" "$epsilon"
  echo "LEVEL4 REFINEMENT ARM END: $case_id"
done < "$RUN/inputs/cases.tsv"

test "$SEED3_SHA256" = "$(sha256sum "$RUN/seed/snapshot3.xsm" | awk '{print $1}')"
test "$SEED5_SHA256" = "$(sha256sum "$RUN/seed/snapshot5.xsm" | awk '{print $1}')"

(
  cd "$RUN"
  inputs/raw_level4_xsm heldout \
    arms/s3_e2_m40_s12_r3/system.xsm seed/snapshot5.xsm raw
) > "$RUN/raw/heldout_reader.log" 2> "$RUN/raw/heldout_reader.err"
test ! -s "$RUN/raw/heldout_reader.err"

python3 -B "$RUN/inputs/check_refinement.py" "$RUN" \
  > "$RUN/check.log"
cat "$RUN/check.log"
test -f "$RUN/summary.json"
test -f "$RUN/summary.tsv"

# Recheck every frozen input, parent manifest and seed after all work.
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
)

mv "$RUN" "$FINAL"
RUN="$FINAL"
echo "LEVEL4 REFINEMENT EVIDENCE PUBLISHED: $FINAL"
