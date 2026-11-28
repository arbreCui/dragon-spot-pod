#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE

ARTIFACTS="$ROOT/validation/artifacts"
FORMAL_RUN="$ARTIFACTS/level5"
SOLVER_RUN="$ARTIFACTS/level5-checkpoint-solver"
LEAK_RUN="$ARTIFACTS/level5-checkpoint-leakage-audit"
FINAL="$ARTIFACTS/level5-checkpoint-direct-map"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-checkpoint-direct-map-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-checkpoint-direct-map.lock"
PREVIOUS="$ARTIFACTS/.level5-checkpoint-direct-map.previous-$$"

FORMAL_LOG="$FORMAL_RUN/level5.log"
CHECKPOINT="$FORMAL_RUN/level5_pre_return.xsm"
SOLVER_LOG="$SOLVER_RUN/checkpoint_solver_probe.log"
SOLVER_COMPARE="$SOLVER_RUN/checkpoint_solver_compare.log"
AX6="$SOLVER_RUN/solver_5e7.xsm"
TRACK_AX="$SOLVER_RUN/solver_track.xsm"
LEAK_LOG_A="$LEAK_RUN/leakage_audit_a.log"
LEAK_LOG_B="$LEAK_RUN/leakage_audit_b.log"
FROZEN_DRAGON="$LEAK_RUN/inputs/Dragon"
OMP_NUM_THREADS=${OMP_NUM_THREADS:-1}
export OMP_NUM_THREADS

for input in "$FORMAL_LOG" "$CHECKPOINT" "$SOLVER_LOG" \
  "$SOLVER_COMPARE" "$AX6" "$TRACK_AX" "$LEAK_LOG_A" "$LEAK_LOG_B" \
  "$LEAK_RUN/input_manifest.sha256" "$LEAK_RUN/artifact_manifest.sha256" \
  "$LEAK_RUN/inputs/check_checkpoint_leakage_audit.py" \
  "$LEAK_RUN/inputs/checkpoint_leakage_audit.x2m" \
  "$LEAK_RUN/inputs/SPOLEQA.f90" "$FROZEN_DRAGON"
do
  test -f "$input"
done
test -x "$FROZEN_DRAGON"
cmp "$ROOT/src/Dragon" "$FROZEN_DRAGON"

mkdir -p "$ARTIFACTS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another Level-5 direct-map run owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if test "$status" -ne 0; then
    echo "LEVEL5 DIRECT MAP FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p "$RUN/inputs" "$RUN/state6_a" "$RUN/state6_b" \
  "$RUN/compare_a" "$RUN/compare_b"

cp "$FROZEN_DRAGON" "$RUN/inputs/Dragon"
cp "$ROOT/validation/level5/checkpoint_state6_reconstruct.x2m" "$RUN/inputs/"
cp "$ROOT/validation/level5/checkpoint_direct_map.x2m" "$RUN/inputs/"
sed 's/INTEGER compare_mode := 0 ;/INTEGER compare_mode := 1 ;/' \
  "$ROOT/validation/level5/checkpoint_direct_map.x2m" \
  > "$RUN/inputs/checkpoint_direct_map_compare.x2m"
cp "$ROOT/validation/level5/check_checkpoint_direct_map.py" "$RUN/inputs/"
cp "$ROOT/validation/level5/check_level5.py" "$RUN/inputs/"
cp "$ROOT/validation/level5/check_checkpoint_solver.py" "$RUN/inputs/"
cp "$ROOT/validation/level5/check_checkpoint_radial_solver.py" "$RUN/inputs/"
cp "$ROOT/validation/level5/run_checkpoint_direct_map.sh" "$RUN/inputs/"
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

# Freeze the complete file set scanned by check_method_contract.py in the
# directory layout that the checker itself resolves.  This makes the method
# contract replay self-contained instead of silently reading the live tree.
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

python3 "$RUN/inputs/check_checkpoint_direct_map.py" --help >/dev/null
python3 "$CONTRACT_ROOT/validation/check_method_contract.py" \
  > "$RUN/method_contract.log"
cat "$RUN/method_contract.log"

(
  cd "$LEAK_RUN"
  sha256sum -c input_manifest.sha256 > "$RUN/upstream_leak_input_check.log"
  sha256sum -c artifact_manifest.sha256 > "$RUN/upstream_leak_artifact_check.log"
)
python3 "$RUN/inputs/check_level5.py" "$FORMAL_LOG" \
  > "$RUN/formal_check.log"
python3 "$RUN/inputs/check_checkpoint_solver.py" \
  "$SOLVER_LOG" "$SOLVER_COMPARE" > "$RUN/solver_check.log"
python3 "$LEAK_RUN/inputs/check_checkpoint_leakage_audit.py" \
  --formal "$FORMAL_LOG" \
  --solver "$SOLVER_LOG" \
  --source "$LEAK_RUN/inputs/SPOLEQA.f90" \
  --deck "$LEAK_RUN/inputs/checkpoint_leakage_audit.x2m" \
  "$LEAK_LOG_A" "$LEAK_LOG_B" > "$RUN/leakage_check.log"
cat "$RUN/formal_check.log"
cat "$RUN/solver_check.log"
cat "$RUN/leakage_check.log"

(
  cd "$RUN"
  sha256sum \
    inputs/Dragon \
    "$ROOT/src/Dragon" \
    "$FORMAL_LOG" \
    "$CHECKPOINT" \
    "$SOLVER_LOG" \
    "$SOLVER_COMPARE" \
    "$AX6" \
    "$TRACK_AX" \
    "$LEAK_LOG_A" \
    "$LEAK_LOG_B" \
    "$LEAK_RUN/input_manifest.sha256" \
    "$LEAK_RUN/artifact_manifest.sha256" \
    "$LEAK_RUN/inputs/check_checkpoint_leakage_audit.py" \
    "$LEAK_RUN/inputs/checkpoint_leakage_audit.x2m" \
    "$LEAK_RUN/inputs/SPOLEQA.f90" \
    inputs/checkpoint_state6_reconstruct.x2m \
    inputs/checkpoint_direct_map.x2m \
    inputs/checkpoint_direct_map_compare.x2m \
    inputs/check_checkpoint_direct_map.py \
    inputs/check_level5.py \
    inputs/check_checkpoint_solver.py \
    inputs/check_checkpoint_radial_solver.py \
    inputs/run_checkpoint_direct_map.sh \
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
  find contract -type f -exec sha256sum {} \; | sort \
    >> input_manifest.sha256
  test "$(wc -l < input_manifest.sha256 | tr -d ' ')" \
    -eq "$((40 + CONTRACT_COUNT))"
  sha256sum -c input_manifest.sha256 > input_manifest_check.log
)

{
  echo "OMP_NUM_THREADS=$OMP_NUM_THREADS"
  echo "DRAGON_EXECUTED=inputs/Dragon"
  echo "DRAGON_SHA256=$(sha256sum "$RUN/inputs/Dragon" | awk '{print $1}')"
  echo "FORMAL_LOG=$FORMAL_LOG"
  echo "STATE6_PRE_RETURN=$CHECKPOINT"
  echo "AXIAL_STATE6=$AX6"
  echo "AXIAL_TRACK=$TRACK_AX"
  echo "COUPLED_SOLVER_EPS=5.0e-7"
  echo "SELECTED_RANK=1"
  echo "METHOD_CONTRACT_ROOT=contract ($CONTRACT_COUNT frozen files)"
  echo "UPDATE=direct synchronous; no relaxation or empirical coefficient"
} > "$RUN/run_environment.txt"

for branch in state6_a state6_b
do
  ln -s "$CHECKPOINT" "$RUN/$branch/level5_pre_return.xsm"
  ln -s "$AX6" "$RUN/$branch/solver_5e7.xsm"
  ln -s "$TRACK_AX" "$RUN/$branch/solver_track.xsm"
  (
    cd "$RUN/$branch"
    "$RUN/inputs/Dragon" < "$RUN/inputs/checkpoint_state6_reconstruct.x2m" \
      > "$RUN/${branch}.log" 2> "$RUN/${branch}.err"
  )
  test ! -s "$RUN/${branch}.err"
  test -s "$RUN/$branch/state6_complete.xsm"
done

COMMON_ARGS="--state6-deck $RUN/inputs/checkpoint_state6_reconstruct.x2m
--probe-deck $RUN/inputs/checkpoint_direct_map.x2m
--compare-deck $RUN/inputs/checkpoint_direct_map_compare.x2m
--formal $FORMAL_LOG
--state6-log-a $RUN/state6_a.log
--state6-log-b $RUN/state6_b.log
--state6-xsm-a $RUN/state6_a/state6_complete.xsm
--state6-xsm-b $RUN/state6_b/state6_complete.xsm"

# shellcheck disable=SC2086
python3 "$RUN/inputs/check_checkpoint_direct_map.py" $COMMON_ARGS \
  --stage state6 > "$RUN/state6_check.log"
cat "$RUN/state6_check.log"

ln -s state6_a/state6_complete.xsm "$RUN/state6_complete.xsm"
ln -s "$AX6" "$RUN/solver_5e7.xsm"
ln -s "$TRACK_AX" "$RUN/solver_track.xsm"
ln -s inputs/SpotRefFS.c2m "$RUN/SpotRefFS.c2m"
ln -s inputs/SpotPlaneFS.c2m "$RUN/SpotPlaneFS.c2m"
ln -s inputs/irena_pincell.dat "$RUN/irena_pincell.dat"

(
  cd "$RUN"
  "$RUN/inputs/Dragon" < inputs/checkpoint_direct_map.x2m \
    > direct_map_probe.log 2> direct_map_probe.err
)
test ! -s "$RUN/direct_map_probe.err"
for output in state7_pre_return.xsm state7_axial.xsm
do
  test -s "$RUN/$output"
done

# shellcheck disable=SC2086
python3 "$RUN/inputs/check_checkpoint_direct_map.py" $COMMON_ARGS \
  --stage probe \
  --probe-log "$RUN/direct_map_probe.log" \
  --state7-pre "$RUN/state7_pre_return.xsm" \
  --axial7 "$RUN/state7_axial.xsm" \
  > "$RUN/probe_check.log"
cat "$RUN/probe_check.log"

for branch in compare_a compare_b
do
  ln -s ../state6_a/state6_complete.xsm "$RUN/$branch/state6_complete.xsm"
  ln -s ../solver_5e7.xsm "$RUN/$branch/solver_5e7.xsm"
  ln -s ../solver_track.xsm "$RUN/$branch/solver_track.xsm"
  ln -s ../state7_pre_return.xsm "$RUN/$branch/state7_pre_return.xsm"
  ln -s ../state7_axial.xsm "$RUN/$branch/state7_axial.xsm"
  ln -s ../inputs/SpotRefFS.c2m "$RUN/$branch/SpotRefFS.c2m"
  ln -s ../inputs/SpotPlaneFS.c2m "$RUN/$branch/SpotPlaneFS.c2m"
  ln -s ../inputs/irena_pincell.dat "$RUN/$branch/irena_pincell.dat"
  (
    cd "$RUN/$branch"
    "$RUN/inputs/Dragon" < "$RUN/inputs/checkpoint_direct_map_compare.x2m" \
      > "$RUN/${branch}.log" 2> "$RUN/${branch}.err"
  )
  test ! -s "$RUN/${branch}.err"
  test -s "$RUN/$branch/state7_complete.xsm"
done

# shellcheck disable=SC2086
python3 "$RUN/inputs/check_checkpoint_direct_map.py" $COMMON_ARGS \
  --stage final \
  --probe-log "$RUN/direct_map_probe.log" \
  --state7-pre "$RUN/state7_pre_return.xsm" \
  --axial7 "$RUN/state7_axial.xsm" \
  --compare-a "$RUN/compare_a.log" \
  --compare-b "$RUN/compare_b.log" \
  --state7-a "$RUN/compare_a/state7_complete.xsm" \
  --state7-b "$RUN/compare_b/state7_complete.xsm" \
  > "$RUN/check.log"
cat "$RUN/check.log"

(
  cd "$RUN"
  find . -type l -print | sort | while IFS= read -r link; do
    echo "$link -> $(readlink "$link")"
  done > symlink_manifest.txt
  python3 inputs/check_symlink_manifest.py . symlink_manifest.txt \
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
echo "LEVEL5 CHECKPOINT DIRECT MAP PUBLISHED: $FINAL"
