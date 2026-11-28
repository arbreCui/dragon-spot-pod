#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE

ARTIFACTS="$ROOT/validation/artifacts"
UPSTREAM="$ARTIFACTS/level5-checkpoint-state8"
FINAL="$ARTIFACTS/level5-checkpoint-state9"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-checkpoint-state9-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-checkpoint-state9.lock"
PREVIOUS="$ARTIFACTS/.level5-checkpoint-state9.previous-$$"

UP_STATE8_A="$UPSTREAM/compare_a/state8_complete.xsm"
UP_STATE8_B="$UPSTREAM/compare_b/state8_complete.xsm"
UP_AX8="$UPSTREAM/state8_axial.xsm"
UP_TRACK="$UPSTREAM/solver_track.xsm"
UP_COMPARE_A="$UPSTREAM/compare_a.log"
UP_COMPARE_B="$UPSTREAM/compare_b.log"
FROZEN_DRAGON="$UPSTREAM/inputs/Dragon"
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export OMP_NUM_THREADS

for input in \
  "$UPSTREAM/input_manifest.sha256" \
  "$UPSTREAM/artifact_manifest.sha256" \
  "$UPSTREAM/symlink_manifest.txt" \
  "$UPSTREAM/inputs/check_symlink_manifest.py" \
  "$UPSTREAM/inputs/check_checkpoint_state8.py" \
  "$UPSTREAM/inputs/check_checkpoint_direct_map.py" \
  "$UPSTREAM/inputs/check_checkpoint_radial_solver.py" \
  "$UPSTREAM/inputs/check_checkpoint_solver.py" \
  "$UPSTREAM/inputs/checkpoint_state8_map.x2m" \
  "$UPSTREAM/inputs/checkpoint_state8_map_compare.x2m" \
  "$UPSTREAM/state8_probe.log" \
  "$UPSTREAM/state8_pre_return.xsm" \
  "$UPSTREAM/state8_axial.xsm" \
  "$UPSTREAM/inputs/upstream/state7_compare_a.log" \
  "$UPSTREAM/inputs/upstream/state7_compare_b.log" \
  "$UPSTREAM/inputs/upstream/state7_complete.xsm" \
  "$UPSTREAM/inputs/upstream/direct_map_check.log" \
  "$UP_STATE8_A" "$UP_STATE8_B" "$UP_AX8" "$UP_TRACK" \
  "$UP_COMPARE_A" "$UP_COMPARE_B" "$FROZEN_DRAGON"
do
  test -f "$input"
done
test -x "$FROZEN_DRAGON"
cmp "$ROOT/src/Dragon" "$FROZEN_DRAGON"
cmp "$UP_STATE8_A" "$UP_STATE8_B"
for inherited in \
  check_checkpoint_state8.py \
  check_checkpoint_direct_map.py \
  check_checkpoint_solver.py \
  check_checkpoint_radial_solver.py
do
  cmp "$ROOT/validation/level5/$inherited" \
    "$UPSTREAM/inputs/$inherited"
done
cmp "$ROOT/validation/check_method_contract.py" \
  "$UPSTREAM/inputs/check_method_contract.py"
cmp "$ROOT/validation/check_symlink_manifest.py" \
  "$UPSTREAM/inputs/check_symlink_manifest.py"
cmp "$ROOT/data/SpotRefFS.c2m" "$UPSTREAM/inputs/SpotRefFS.c2m"
cmp "$ROOT/data/SpotPlaneFS.c2m" "$UPSTREAM/inputs/SpotPlaneFS.c2m"
cmp "$ROOT/data/rnr_0burn_spot_proc/irena_pincell.dat" \
  "$UPSTREAM/inputs/irena_pincell.dat"
for source in SPOLEAK.f90 SPOPROJ.f90 SPOCONV.f90 SPOLIB.f90 \
  SPOGBAL.f90 SPOFSRC.f90 SPOT_LEAKAGE.f90 KDRDRV.F FLU.f FLU2DR.f \
  ASM.f SPOASM.f
do
  cmp "$ROOT/src/$source" "$UPSTREAM/inputs/$source"
done

mkdir -p "$ARTIFACTS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another Level-5 state-nine run owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if test "$status" -ne 0; then
    echo "LEVEL5 STATE9 FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p "$RUN/inputs/upstream" "$RUN/compare_a" "$RUN/compare_b"

(
  cd "$UPSTREAM"
  sha256sum -c input_manifest.sha256 > "$RUN/upstream_input_check.log"
  sha256sum -c artifact_manifest.sha256 > "$RUN/upstream_artifact_check.log"
  python3 inputs/check_symlink_manifest.py --internal-only \
    . symlink_manifest.txt > "$RUN/upstream_symlink_check.log"
  python3 inputs/check_checkpoint_state8.py \
    --probe-deck inputs/checkpoint_state8_map.x2m \
    --compare-deck inputs/checkpoint_state8_map_compare.x2m \
    --probe-log state8_probe.log \
    --state8-pre state8_pre_return.xsm \
    --axial8 state8_axial.xsm \
    --previous-compare-a inputs/upstream/state7_compare_a.log \
    --previous-compare-b inputs/upstream/state7_compare_b.log \
    --previous-state inputs/upstream/state7_complete.xsm \
    --previous-check inputs/upstream/direct_map_check.log \
    --compare-a compare_a.log \
    --compare-b compare_b.log \
    --state8-a compare_a/state8_complete.xsm \
    --state8-b compare_b/state8_complete.xsm \
    --stage final > "$RUN/upstream_state8_check.log"
  cmp compare_a/state8_complete.xsm compare_b/state8_complete.xsm
)
cat "$RUN/upstream_state8_check.log"

# Freeze the complete accepted x8 handoff inside this artifact.  No published
# state-nine input refers back to the upstream artifact by an absolute link.
cp "$UPSTREAM/input_manifest.sha256" \
  "$RUN/inputs/upstream/state8_input_manifest.sha256"
cp "$UPSTREAM/artifact_manifest.sha256" \
  "$RUN/inputs/upstream/state8_artifact_manifest.sha256"
cp "$UPSTREAM/symlink_manifest.txt" \
  "$RUN/inputs/upstream/state8_symlink_manifest.txt"
cp "$UPSTREAM/check.log" "$RUN/inputs/upstream/state8_check.log"
cp "$UP_COMPARE_A" "$RUN/inputs/upstream/state8_compare_a.log"
cp "$UP_COMPARE_B" "$RUN/inputs/upstream/state8_compare_b.log"
cp -L "$UP_STATE8_A" "$RUN/inputs/upstream/state8_complete.xsm"
cp -L "$UP_AX8" "$RUN/inputs/upstream/state8_axial.xsm"
cp -L "$UP_TRACK" "$RUN/inputs/upstream/solver_track.xsm"
for frozen in \
  "$RUN/inputs/upstream/state8_complete.xsm" \
  "$RUN/inputs/upstream/state8_axial.xsm" \
  "$RUN/inputs/upstream/solver_track.xsm"
do
  test -f "$frozen"
  test ! -L "$frozen"
done

cp "$FROZEN_DRAGON" "$RUN/inputs/Dragon"
cp "$ROOT/validation/level5/checkpoint_state9_map.x2m" "$RUN/inputs/"
sed 's/INTEGER compare_mode := 0 ;/INTEGER compare_mode := 1 ;/' \
  "$ROOT/validation/level5/checkpoint_state9_map.x2m" \
  > "$RUN/inputs/checkpoint_state9_map_compare.x2m"
cp "$ROOT/validation/level5/check_checkpoint_state9.py" "$RUN/inputs/"
cp "$ROOT/validation/level5/check_checkpoint_state8.py" "$RUN/inputs/"
cp "$ROOT/validation/level5/check_checkpoint_direct_map.py" "$RUN/inputs/"
cp "$ROOT/validation/level5/check_checkpoint_solver.py" "$RUN/inputs/"
cp "$ROOT/validation/level5/check_checkpoint_radial_solver.py" "$RUN/inputs/"
cp "$ROOT/validation/level5/run_checkpoint_state9.sh" "$RUN/inputs/"
cp "$ROOT/validation/check_method_contract.py" "$RUN/inputs/"
cp "$ROOT/validation/check_symlink_manifest.py" "$RUN/inputs/"
cp "$ROOT/data/SpotRefFS.c2m" "$RUN/inputs/"
cp "$ROOT/data/SpotPlaneFS.c2m" "$RUN/inputs/"
cp "$ROOT/data/rnr_0burn_spot_proc/irena_pincell.dat" "$RUN/inputs/"
for source in SPOLEAK.f90 SPOPROJ.f90 SPOCONV.f90 SPOLIB.f90 \
  SPOGBAL.f90 SPOFSRC.f90 SPOT_LEAKAGE.f90 KDRDRV.F FLU.f FLU2DR.f \
  ASM.f SPOASM.f
do
  cp "$ROOT/src/$source" "$RUN/inputs/"
done
test -x "$RUN/inputs/Dragon"

# Freeze every file scanned by the method-contract checker in the exact
# relative layout that it resolves.  The replay cannot inspect the live root.
CONTRACT_ROOT="$RUN/contract"
mkdir -p "$CONTRACT_ROOT/validation"
cp "$ROOT/validation/check_method_contract.py" \
  "$CONTRACT_ROOT/validation/check_method_contract.py"
for source in \
  "$ROOT/src/SPOLEAK.f90" \
  "$ROOT/src/SPOT.f" \
  "$ROOT/src/SPOPOD.f90" \
  "$ROOT/src/SPOASM.f" \
  "$ROOT/src/SPOT1P.f90" \
  "$ROOT/src/SPOLEQA.f90" \
  "$ROOT/src/SPOPROJ.f90" \
  "$ROOT/src/SPOGBAL.f90" \
  "$ROOT/src/SPOCOMP.f90" \
  "$ROOT/src/SPOCONV.f90" \
  "$ROOT/src/SPOMESH.f90" \
  "$ROOT/src/SPOPHYS.f90" \
  "$ROOT/src/SPOT_LEAKAGE.f90" \
  "$ROOT/src/FLU2DR.f" \
  "$ROOT"/validation/level*/*.x2m \
  "$ROOT"/data/Spot*.c2m
do
  relative=${source#"$ROOT"/}
  destination="$CONTRACT_ROOT/$relative"
  mkdir -p "$(dirname -- "$destination")"
  cp "$source" "$destination"
done
CONTRACT_COUNT=$(find "$CONTRACT_ROOT" -type f | wc -l | tr -d ' ')

python3 "$RUN/inputs/check_checkpoint_state9.py" --help >/dev/null
python3 "$CONTRACT_ROOT/validation/check_method_contract.py" \
  > "$RUN/method_contract.log"
cat "$RUN/method_contract.log"

(
  cd "$RUN"
  sha256sum \
    inputs/Dragon \
    inputs/upstream/state8_input_manifest.sha256 \
    inputs/upstream/state8_artifact_manifest.sha256 \
    inputs/upstream/state8_symlink_manifest.txt \
    inputs/upstream/state8_check.log \
    inputs/upstream/state8_compare_a.log \
    inputs/upstream/state8_compare_b.log \
    inputs/upstream/state8_complete.xsm \
    inputs/upstream/state8_axial.xsm \
    inputs/upstream/solver_track.xsm \
    inputs/checkpoint_state9_map.x2m \
    inputs/checkpoint_state9_map_compare.x2m \
    inputs/check_checkpoint_state9.py \
    inputs/check_checkpoint_state8.py \
    inputs/check_checkpoint_direct_map.py \
    inputs/check_checkpoint_solver.py \
    inputs/check_checkpoint_radial_solver.py \
    inputs/run_checkpoint_state9.sh \
    inputs/check_method_contract.py \
    inputs/check_symlink_manifest.py \
    inputs/SpotRefFS.c2m \
    inputs/SpotPlaneFS.c2m \
    inputs/irena_pincell.dat \
    inputs/SPOLEAK.f90 \
    inputs/SPOPROJ.f90 \
    inputs/SPOCONV.f90 \
    inputs/SPOLIB.f90 \
    inputs/SPOGBAL.f90 \
    inputs/SPOFSRC.f90 \
    inputs/SPOT_LEAKAGE.f90 \
    inputs/KDRDRV.F \
    inputs/FLU.f \
    inputs/FLU2DR.f \
    inputs/ASM.f \
    inputs/SPOASM.f \
    > input_manifest.sha256
  BASE_COUNT=$(wc -l < input_manifest.sha256 | tr -d ' ')
  test "$BASE_COUNT" -eq 35
  find contract -type f -exec sha256sum {} \; | sort \
    >> input_manifest.sha256
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" \
    -eq "$((BASE_COUNT + CONTRACT_COUNT))"
  sha256sum -c input_manifest.sha256 > input_manifest_check.log
  echo "$BASE_COUNT" > input_manifest_base_count.txt
)

{
  echo "OMP_NUM_THREADS=$OMP_NUM_THREADS"
  echo "DRAGON_EXECUTED=inputs/Dragon"
  echo "DRAGON_SHA256=$(sha256sum "$RUN/inputs/Dragon" | awk '{print $1}')"
  echo "UPSTREAM_STATE8=level5-checkpoint-state8 (verified before freeze)"
  echo "UPSTREAM_INPUT_MANIFEST_SHA256=$(sha256sum "$RUN/inputs/upstream/state8_input_manifest.sha256" | awk '{print $1}')"
  echo "UPSTREAM_ARTIFACT_MANIFEST_SHA256=$(sha256sum "$RUN/inputs/upstream/state8_artifact_manifest.sha256" | awk '{print $1}')"
  echo "STATE8_SHA256=$(sha256sum "$RUN/inputs/upstream/state8_complete.xsm" | awk '{print $1}')"
  echo "COUPLED_SOLVER_EPS=5.0e-7"
  echo "SELECTED_RANK=1"
  echo "METHOD_CONTRACT_ROOT=contract ($CONTRACT_COUNT frozen files)"
  echo "UPDATE=direct synchronous; no relaxation or empirical coefficient"
} > "$RUN/run_environment.txt"

ln -s inputs/upstream/state8_complete.xsm "$RUN/state8_complete.xsm"
ln -s inputs/upstream/state8_axial.xsm "$RUN/state8_axial.xsm"
ln -s inputs/upstream/solver_track.xsm "$RUN/solver_track.xsm"
ln -s inputs/SpotRefFS.c2m "$RUN/SpotRefFS.c2m"
ln -s inputs/SpotPlaneFS.c2m "$RUN/SpotPlaneFS.c2m"
ln -s inputs/irena_pincell.dat "$RUN/irena_pincell.dat"

(
  cd "$RUN"
  "$RUN/inputs/Dragon" < inputs/checkpoint_state9_map.x2m \
    > state9_probe.log 2> state9_probe.err
)
test ! -s "$RUN/state9_probe.err"
test -s "$RUN/state9_pre_return.xsm"
test -s "$RUN/state9_axial.xsm"

python3 "$RUN/inputs/check_checkpoint_state9.py" \
  --probe-deck "$RUN/inputs/checkpoint_state9_map.x2m" \
  --compare-deck "$RUN/inputs/checkpoint_state9_map_compare.x2m" \
  --probe-log "$RUN/state9_probe.log" \
  --state9-pre "$RUN/state9_pre_return.xsm" \
  --axial9 "$RUN/state9_axial.xsm" \
  --previous-compare-a "$RUN/inputs/upstream/state8_compare_a.log" \
  --previous-compare-b "$RUN/inputs/upstream/state8_compare_b.log" \
  --previous-state "$RUN/inputs/upstream/state8_complete.xsm" \
  --previous-check "$RUN/inputs/upstream/state8_check.log" \
  --stage probe > "$RUN/probe_check.log"
cat "$RUN/probe_check.log"

for branch in compare_a compare_b
do
  ln -s ../state8_complete.xsm "$RUN/$branch/state8_complete.xsm"
  ln -s ../state8_axial.xsm "$RUN/$branch/state8_axial.xsm"
  ln -s ../solver_track.xsm "$RUN/$branch/solver_track.xsm"
  ln -s ../state9_pre_return.xsm "$RUN/$branch/state9_pre_return.xsm"
  ln -s ../state9_axial.xsm "$RUN/$branch/state9_axial.xsm"
  ln -s ../inputs/SpotRefFS.c2m "$RUN/$branch/SpotRefFS.c2m"
  ln -s ../inputs/SpotPlaneFS.c2m "$RUN/$branch/SpotPlaneFS.c2m"
  ln -s ../inputs/irena_pincell.dat "$RUN/$branch/irena_pincell.dat"
  (
    cd "$RUN/$branch"
    "$RUN/inputs/Dragon" < "$RUN/inputs/checkpoint_state9_map_compare.x2m" \
      > "$RUN/${branch}.log" 2> "$RUN/${branch}.err"
  )
  test ! -s "$RUN/${branch}.err"
  test -s "$RUN/$branch/state9_complete.xsm"
done

python3 "$RUN/inputs/check_checkpoint_state9.py" \
  --probe-deck "$RUN/inputs/checkpoint_state9_map.x2m" \
  --compare-deck "$RUN/inputs/checkpoint_state9_map_compare.x2m" \
  --probe-log "$RUN/state9_probe.log" \
  --state9-pre "$RUN/state9_pre_return.xsm" \
  --axial9 "$RUN/state9_axial.xsm" \
  --previous-compare-a "$RUN/inputs/upstream/state8_compare_a.log" \
  --previous-compare-b "$RUN/inputs/upstream/state8_compare_b.log" \
  --previous-state "$RUN/inputs/upstream/state8_complete.xsm" \
  --previous-check "$RUN/inputs/upstream/state8_check.log" \
  --compare-a "$RUN/compare_a.log" \
  --compare-b "$RUN/compare_b.log" \
  --state9-a "$RUN/compare_a/state9_complete.xsm" \
  --state9-b "$RUN/compare_b/state9_complete.xsm" \
  --stage final > "$RUN/check.log"
cat "$RUN/check.log"

(
  cd "$RUN"
  find . -type l -print | sort | while IFS= read -r link; do
    echo "$link -> $(readlink "$link")"
  done > symlink_manifest.txt
  python3 inputs/check_symlink_manifest.py --internal-only \
    . symlink_manifest.txt \
    > symlink_manifest_check.log
  find . -type f ! -name artifact_manifest.sha256 \
    -exec sha256sum {} \; | sort > artifact_manifest.sha256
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
rm -rf "$PREVIOUS"
echo "LEVEL5 CHECKPOINT STATE9 PUBLISHED: $FINAL"
