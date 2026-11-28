#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE
python3 "$ROOT/validation/check_method_contract.py"

ARTIFACTS="$ROOT/validation/artifacts"
FINAL=${FINAL_DIR:-"$ARTIFACTS/level3-oneshot-v3"}
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level3-oneshot-v3-${STAMP}-$$"
LOCK="$ARTIFACTS/.level3-oneshot-v3.lock"
DRAGON=${DRAGON:-"$ROOT/src/Dragon"}
DLIB370=${DLIB370:-${DRAGON_ROOT}/Dragon/irena_colorset_assembly_pin/pincell/DLIB_370}
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export OMP_NUM_THREADS

FORMAL_SOURCES="
ASM.f
ASMDRV.f
B1DIF.f
B1HOM.f
DOORFV.f
FLU.f
FLUDRV.f
FLUGPI.f
FLU2DR.f
KDRDRV.F
SPOASM.f
SPOF.f
SPOGBAL.f90
SPOLIB.f90
SPOPOD.f90
SPORATE.f90
SPOT.f
SPOT1P.f90
SPOT_LEAKAGE.f90
"

file_sha256() {
  sha256sum "$1" | awk '{print $1}'
}

manifest_sha256() {
  manifest_file=$1
  manifest_path=$2
  awk -v target="$manifest_path" '
    substr($0, 67) == target {
      digest = substr($0, 1, 64)
      count += 1
    }
    END {
      if (count != 1 || length(digest) != 64) exit 1
      print digest
    }
  ' "$manifest_file"
}

stale_artifact() {
  label=$1
  current_hash=$2
  frozen_hash=$3
  echo "LEVEL3 ONESHOT ARTIFACT STALE: $label differs from frozen evidence" >&2
  echo "  current sha256: $current_hash" >&2
  echo "  frozen  sha256: $frozen_hash" >&2
  echo "The existing artifact is immutable; rerun with an unused FINAL_DIR." >&2
  exit 3
}

require_current_binding() {
  current_file=$1
  frozen_file=$2
  binding_label=$3
  if [ ! -f "$current_file" ]; then
    echo "LEVEL3 ONESHOT BINDING INVALID: current $binding_label is missing" >&2
    exit 1
  fi
  if [ ! -f "$frozen_file" ]; then
    echo "LEVEL3 ONESHOT ARTIFACT INVALID: frozen $binding_label is missing" >&2
    exit 1
  fi
  current_binding_hash=$(file_sha256 "$current_file")
  frozen_binding_hash=$(file_sha256 "$frozen_file")
  if [ "$current_binding_hash" != "$frozen_binding_hash" ]; then
    stale_artifact \
      "$binding_label" "$current_binding_hash" "$frozen_binding_hash"
  fi
}

verify_current_binding() {
  evidence=$1
  require_current_binding \
    "$DRAGON" "$evidence/inputs/Dragon" "Dragon executable"
  require_current_binding \
    "$ROOT/validation/level3/level3_oneshot.x2m" \
    "$evidence/inputs/level3_oneshot.x2m" "Level-3 driver"
  require_current_binding \
    "$ROOT/validation/level3/check_level3_oneshot.py" \
    "$evidence/inputs/check_level3_oneshot.py" "Level-3 checker"
  require_current_binding \
    "$ROOT/validation/level3/run_level3_oneshot.sh" \
    "$evidence/inputs/run_level3_oneshot.sh" "Level-3 evidence runner"
  require_current_binding \
    "$ROOT/validation/level3/rank_case_contract.py" \
    "$evidence/inputs/rank_case_contract.py" "rank-case contract"
  require_current_binding \
    "$ROOT/validation/check_symlink_manifest.py" \
    "$evidence/inputs/check_symlink_manifest.py" "symlink checker"
  require_current_binding \
    "$ROOT/validation/check_method_contract.py" \
    "$evidence/inputs/check_method_contract.py" "formal method contract"
  require_current_binding \
    "$ROOT/data/SpotSnapBld.c2m" \
    "$evidence/inputs/SpotSnapBld.c2m" "SpotSnapBld procedure"
  require_current_binding \
    "$ROOT/data/SpotLibrary.c2m" \
    "$evidence/inputs/SpotLibrary.c2m" "SpotLibrary procedure"
  require_current_binding \
    "$ROOT/data/SpotSolve.c2m" \
    "$evidence/inputs/SpotSolve.c2m" "SpotSolve procedure"
  require_current_binding \
    "$ROOT/data/rnr_0burn_spot_proc/rnr_cc.c2m" \
    "$evidence/inputs/rnr_cc.c2m" "radial cell procedure"
  require_current_binding \
    "$ROOT/data/rnr_0burn_spot_proc/rnr_interpol.c2m" \
    "$evidence/inputs/rnr_interpol.c2m" "radial interpolation procedure"
  require_current_binding \
    "$ROOT/data/rnr_0burn_spot_proc/irena_pincell.dat" \
    "$evidence/inputs/irena_pincell.dat" "radial material input"
  for source in $FORMAL_SOURCES; do
    require_current_binding \
      "$ROOT/src/$source" "$evidence/inputs/src/$source" \
      "$source formal-path source"
  done
  require_current_binding \
    "$ROOT/src/Makefile" "$evidence/inputs/src/Makefile" \
    "Dragon build Makefile"
  require_current_binding \
    "$ROOT/src/.dragon_deps.mk" "$evidence/inputs/src/.dragon_deps.mk" \
    "Dragon build dependency manifest"

  recorded_dlib=$(
    awk -F= '$1 == "DLIB370" { print substr($0, index($0, "=") + 1) }' \
      "$evidence/run_environment.txt"
  )
  if [ -z "$recorded_dlib" ]; then
    echo "LEVEL3 ONESHOT ARTIFACT INVALID: recorded DLIB370 path is absent" >&2
    exit 1
  fi
  if ! frozen_dlib_hash=$(manifest_sha256 \
      "$evidence/input_manifest.sha256" "$recorded_dlib"); then
    echo "LEVEL3 ONESHOT ARTIFACT INVALID: DLIB370 hash is not uniquely sealed" >&2
    exit 1
  fi
  current_dlib_hash=$(file_sha256 "$DLIB370")
  if [ "$current_dlib_hash" != "$frozen_dlib_hash" ]; then
    stale_artifact "DLIB370 library" "$current_dlib_hash" "$frozen_dlib_hash"
  fi

  frozen_dragon_hash=$(file_sha256 "$evidence/inputs/Dragon")
  recorded_dragon_hash=$(
    awk -F= '$1 == "DRAGON_EXECUTABLE_SHA256" { print $2 }' \
      "$evidence/run_environment.txt"
  )
  if [ -z "$recorded_dragon_hash" ] || \
      [ "$recorded_dragon_hash" != "$frozen_dragon_hash" ]; then
    echo "LEVEL3 ONESHOT ARTIFACT INVALID: recorded Dragon hash mismatch" >&2
    exit 1
  fi
  if ! grep -qx 'DRAGON_EXECUTED=inputs/Dragon' \
      "$evidence/run_environment.txt"; then
    echo "LEVEL3 ONESHOT ARTIFACT INVALID: executed Dragon is not frozen" >&2
    exit 1
  fi
  if ! grep -qx 'EVIDENCE_REVISION=3' \
      "$evidence/run_environment.txt"; then
    echo "LEVEL3 ONESHOT ARTIFACT INVALID: evidence revision is not v3" >&2
    exit 1
  fi
  if ! grep -qx 'GALERKIN_RHS=FINAL_PHI_K_MACROLIB' \
      "$evidence/run_environment.txt"; then
    echo "LEVEL3 ONESHOT ARTIFACT INVALID: Galerkin RHS provenance is absent" >&2
    exit 1
  fi
}

test -x "$DRAGON"
test -f "$DLIB370"
mkdir -p "$ARTIFACTS"
case "$FINAL" in
  "$ARTIFACTS/level3-oneshot")
    echo "LEVEL3 ONESHOT ARTIFACT REJECTED: pre-fix closure used a lagged final-solve RHS" >&2
    echo "It lacks final-(phi,k) source reevaluation, a Galerkin residual gate, and source-code binding." >&2
    echo "The evidence is preserved unchanged; use level3-oneshot-v3." >&2
    exit 4
    ;;
  "$ARTIFACTS/level3-oneshot-v2")
    echo "LEVEL3 ONESHOT ARTIFACT REJECTED: v2 did not independently rebuild the accepted Galerkin RHS" >&2
    echo "Its offline closure used q_final, but SPOGBAL still audited FLU's saved work RHS." >&2
    echo "The mechanically sealed evidence is preserved unchanged; use level3-oneshot-v3." >&2
    exit 4
    ;;
esac
if [ -e "$FINAL" ]; then
  test -d "$FINAL"
  test -f "$FINAL/level3.log"
  test -f "$FINAL/input_manifest.sha256"
  test -f "$FINAL/artifact_manifest.sha256"
  test -f "$FINAL/run_environment.txt"
  if ! (
    cd "$FINAL"
    sha256sum -c artifact_manifest.sha256
  ) > /dev/null; then
    echo "LEVEL3 ONESHOT ARTIFACT INVALID: artifact hash check failed" >&2
    exit 1
  fi
  verify_current_binding "$FINAL"
  python3 "$FINAL/inputs/check_level3_oneshot.py" "$FINAL/level3.log"
  echo "LEVEL3 ONESHOT EVIDENCE ALREADY VALID: $FINAL"
  exit 0
fi
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another Level-3 one-shot run owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if [ "$status" -ne 0 ]; then
    echo "LEVEL3 ONESHOT RUN FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p "$RUN/inputs/src"
DRAGON_EXECUTABLE_SHA256=$(sha256sum "$DRAGON" | awk '{print $1}')
cp "$DRAGON" "$RUN/inputs/Dragon"
cp "$ROOT/validation/level3/level3_oneshot.x2m" "$RUN/inputs/"
cp "$ROOT/validation/level3/check_level3_oneshot.py" "$RUN/inputs/"
cp "$ROOT/validation/level3/run_level3_oneshot.sh" "$RUN/inputs/"
cp "$ROOT/validation/level3/rank_case_contract.py" "$RUN/inputs/"
cp "$ROOT/validation/check_symlink_manifest.py" "$RUN/inputs/"
cp "$ROOT/validation/check_method_contract.py" "$RUN/inputs/"
cp "$ROOT/data/SpotSnapBld.c2m" "$RUN/inputs/"
cp "$ROOT/data/SpotLibrary.c2m" "$RUN/inputs/"
cp "$ROOT/data/SpotSolve.c2m" "$RUN/inputs/"
cp "$ROOT/data/rnr_0burn_spot_proc/rnr_cc.c2m" "$RUN/inputs/"
cp "$ROOT/data/rnr_0burn_spot_proc/rnr_interpol.c2m" "$RUN/inputs/"
cp "$ROOT/data/rnr_0burn_spot_proc/irena_pincell.dat" "$RUN/inputs/"
for source in $FORMAL_SOURCES; do
  cp "$ROOT/src/$source" "$RUN/inputs/src/"
done
cp "$ROOT/src/Makefile" "$RUN/inputs/src/"
cp "$ROOT/src/.dragon_deps.mk" "$RUN/inputs/src/"

test "$(rg -c 'SpotSolve SNAP TRKAX MACROLIB3' "$RUN/inputs/level3_oneshot.x2m")" -eq 1
test "$(rg -c 'ECHO "SPOD-FINAL-SOURCE-AUDIT" 1' "$RUN/inputs/SpotSolve.c2m")" -eq 1
if rg -qi '\b(SPOLEAK|SPOFSRC|SPOPROJ|SPOCONV)[[:space:]]*:|SpotPlaneFS|SpotRefFS|SpotRefresh|SPOT-LEAK1D' \
  "$RUN/inputs/level3_oneshot.x2m" "$RUN/inputs/SpotSolve.c2m"; then
  echo "one-shot input contains an axial-to-radial feedback path" >&2
  exit 1
fi

(
  cd "$RUN"
  {
    sha256sum \
      inputs/Dragon \
      "$DLIB370" \
      inputs/level3_oneshot.x2m \
      inputs/check_level3_oneshot.py \
      inputs/run_level3_oneshot.sh \
      inputs/rank_case_contract.py \
      inputs/check_symlink_manifest.py \
      inputs/check_method_contract.py \
      inputs/SpotSnapBld.c2m \
      inputs/SpotLibrary.c2m \
      inputs/SpotSolve.c2m \
      inputs/rnr_cc.c2m \
      inputs/rnr_interpol.c2m \
      inputs/irena_pincell.dat
    for source in $FORMAL_SOURCES; do
      sha256sum "inputs/src/$source"
    done
    sha256sum inputs/src/Makefile inputs/src/.dragon_deps.mk
  } > input_manifest.sha256
)
{
  echo "EVIDENCE_REVISION=3"
  echo "METHOD=one-shot Galerkin-SPOD with offline balance-derived radial closure"
  echo "GALERKIN_RHS=FINAL_PHI_K_MACROLIB"
  echo "ONLINE_RADIAL_SOLVES=0"
  echo "AXIAL_TO_RADIAL_FEEDBACK=0"
  echo "POD_RANK=1"
  echo "OMP_NUM_THREADS=$OMP_NUM_THREADS"
  echo "DRAGON_EXECUTABLE_PATH=$DRAGON"
  echo "DRAGON_EXECUTABLE_SHA256=$DRAGON_EXECUTABLE_SHA256"
  echo "DRAGON_EXECUTED=inputs/Dragon"
  echo "DLIB370=$DLIB370"
} > "$RUN/run_environment.txt"

ln -s "$DLIB370" "$RUN/DLIB8R1_370"
ln -s inputs/SpotSnapBld.c2m "$RUN/SpotSnapBld.c2m"
ln -s inputs/SpotLibrary.c2m "$RUN/SpotLibrary.c2m"
ln -s inputs/SpotSolve.c2m "$RUN/SpotSolve.c2m"
ln -s inputs/rnr_cc.c2m "$RUN/rnr_cc.c2m"
ln -s inputs/rnr_interpol.c2m "$RUN/rnr_interpol.c2m"
ln -s inputs/irena_pincell.dat "$RUN/irena_pincell.dat"

(
  cd "$RUN"
  "$RUN/inputs/Dragon" < inputs/level3_oneshot.x2m \
    > level3.log 2> level3.err
)
test ! -s "$RUN/level3.err"
python3 "$RUN/inputs/check_level3_oneshot.py" "$RUN/level3.log" \
  > "$RUN/check.log"
cat "$RUN/check.log"
test -s "$RUN/level3_oneshot_rank1.xsm"
test -s "$RUN/level3_oneshot_snapshots.xsm"
test -s "$RUN/level3_oneshot_track.xsm"

(
  cd "$RUN"
  sha256sum -c input_manifest.sha256 > input_manifest_check.log
  find . -type l -print | sort | while IFS= read -r link; do
    echo "$link -> $(readlink "$link")"
  done > symlink_manifest.txt
  python3 inputs/check_symlink_manifest.py . symlink_manifest.txt \
    > symlink_manifest_check.log
  find . -type f ! -name artifact_manifest.sha256 \
    -exec sha256sum {} \; | sort > artifact_manifest.sha256
)

verify_current_binding "$RUN"
mv "$RUN" "$FINAL"
RUN="$FINAL"
echo "LEVEL3 ONESHOT EVIDENCE PUBLISHED: $FINAL"
