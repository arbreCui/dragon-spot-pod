#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PYTHONDONTWRITEBYTECODE=1
export PYTHONDONTWRITEBYTECODE

ARTIFACTS="$ROOT/validation/artifacts"
SOLVER_RUN="$ARTIFACTS/level5-checkpoint-solver"
LEAK_AUDIT="$ARTIFACTS/level5-checkpoint-leakage-audit"
QUARTER_RUN="$ARTIFACTS/level5-checkpoint-leakage-quarter"
EIGHTH_RUN="$ARTIFACTS/level5-checkpoint-leakage-eighth"
SIXTEENTH_RUN="$ARTIFACTS/level5-checkpoint-leakage-sixteenth"
SATURATION_RUN="$ARTIFACTS/level5-checkpoint-leakage-saturation"
FINAL="$ARTIFACTS/level5-raw-xsm-leak-span"
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
RUN="$ARTIFACTS/.level5-raw-xsm-leak-span-${STAMP}-$$"
LOCK="$ARTIFACTS/.level5-raw-xsm-leak-span.lock"
PREVIOUS="$ARTIFACTS/.level5-raw-xsm-leak-span.previous-$$"

FC=${FC:-gfortran}
FC_PATH=$(command -v "$FC")
GANLIB_LIBRARY="$ROOT/Ganlib/lib/Darwin_arm64/libGanlib.a"
GANLIB_MODULES="$ROOT/Ganlib/lib/Darwin_arm64/modules"
SOURCE="$ROOT/validation/level5/raw_xsm_leak_span.f90"
CHECKER="$ROOT/validation/level5/check_raw_xsm_leak_span.py"

OLD_TRACK="$SOLVER_RUN/solver_track.xsm"
OLD_LEFT="$SOLVER_RUN/solver_1e6.xsm"
OLD_RIGHT="$SOLVER_RUN/solver_5e7.xsm"
NEW_TRACK="$QUARTER_RUN/quarter_track.xsm"
NEW_LEFT="$QUARTER_RUN/quarter_5e7.xsm"
NEW_RIGHT="$QUARTER_RUN/quarter_25e8.xsm"
OLD_SPOLEQA="$LEAK_AUDIT/leakage_audit_a.log"
NEW_SPOLEQA="$QUARTER_RUN/quarter_compare_a.log"
THIRD_TRACK="$EIGHTH_RUN/eighth_track.xsm"
THIRD_LEFT="$EIGHTH_RUN/eighth_25e8.xsm"
THIRD_RIGHT="$EIGHTH_RUN/eighth_125e9.xsm"
THIRD_SPOLEQA="$EIGHTH_RUN/eighth_compare_a.log"
FOURTH_TRACK="$SIXTEENTH_RUN/sixteenth_track.xsm"
FOURTH_LEFT="$SIXTEENTH_RUN/sixteenth_125e9.xsm"
FOURTH_RIGHT="$SIXTEENTH_RUN/sixteenth_625e10.xsm"
FOURTH_SPOLEQA="$SIXTEENTH_RUN/sixteenth_compare_a.log"
FIFTH_TRACK="$SATURATION_RUN/saturation_track.xsm"
FIFTH_LEFT="$SATURATION_RUN/saturation_base.xsm"
FIFTH_RIGHT="$SATURATION_RUN/saturation_fine.xsm"
FIFTH_SPOLEQA="$SATURATION_RUN/saturation_compare_a.log"

for path in "$FC_PATH" "$GANLIB_LIBRARY" "$GANLIB_MODULES/ganlib.mod" \
  "$SOURCE" "$CHECKER" "$OLD_TRACK" "$OLD_LEFT" "$OLD_RIGHT" \
  "$NEW_TRACK" "$NEW_LEFT" "$NEW_RIGHT" "$OLD_SPOLEQA" \
  "$NEW_SPOLEQA" "$THIRD_TRACK" "$THIRD_LEFT" "$THIRD_RIGHT" \
  "$THIRD_SPOLEQA" "$FOURTH_TRACK" "$FOURTH_LEFT" "$FOURTH_RIGHT" \
  "$FOURTH_SPOLEQA" "$FIFTH_TRACK" "$FIFTH_LEFT" "$FIFTH_RIGHT" \
  "$FIFTH_SPOLEQA"; do
  test -e "$path"
done
cmp "$OLD_TRACK" "$NEW_TRACK"
cmp "$OLD_RIGHT" "$NEW_LEFT"
cmp "$NEW_TRACK" "$THIRD_TRACK"
cmp "$NEW_RIGHT" "$THIRD_LEFT"
cmp "$THIRD_TRACK" "$FOURTH_TRACK"
cmp "$THIRD_RIGHT" "$FOURTH_LEFT"
cmp "$FOURTH_TRACK" "$FIFTH_TRACK"
cmp "$FOURTH_RIGHT" "$FIFTH_LEFT"

mkdir -p "$ARTIFACTS"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "another raw-XSM leakage-span audit owns $LOCK" >&2
  exit 2
fi
cleanup() {
  status=$?
  rmdir "$LOCK" 2>/dev/null || true
  if test "$status" -ne 0 && test -e "$PREVIOUS" && ! test -e "$FINAL"; then
    mv "$PREVIOUS" "$FINAL" 2>/dev/null || true
  fi
  if test "$status" -ne 0; then
    echo "RAW-XSM LEAKAGE SPAN AUDIT FAILED; partial evidence retained at $RUN" >&2
  fi
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM

mkdir -p "$RUN/inputs/ganlib_modules" "$RUN/inputs/xsm"
cp "$SOURCE" "$RUN/inputs/"
cp "$CHECKER" "$RUN/inputs/"
cp "$ROOT/validation/level5/run_raw_xsm_leak_span.sh" "$RUN/inputs/"
cp "$ROOT/validation/check_symlink_manifest.py" "$RUN/inputs/"
cp "$GANLIB_LIBRARY" "$RUN/inputs/libGanlib.a"
cp "$GANLIB_MODULES"/*.mod "$RUN/inputs/ganlib_modules/"
cp "$FIFTH_TRACK" "$RUN/inputs/xsm/track.xsm"
cp "$OLD_LEFT" "$RUN/inputs/xsm/flux_1e6.xsm"
cp "$OLD_RIGHT" "$RUN/inputs/xsm/flux_5e7.xsm"
cp "$NEW_RIGHT" "$RUN/inputs/xsm/flux_25e8.xsm"
cp "$THIRD_RIGHT" "$RUN/inputs/xsm/flux_125e9.xsm"
cp "$FIFTH_LEFT" "$RUN/inputs/xsm/flux_625e10.xsm"
cp "$FIFTH_RIGHT" "$RUN/inputs/xsm/flux_3125e11.xsm"
cp "$OLD_SPOLEQA" "$RUN/inputs/old_spoleqa.log"
cp "$NEW_SPOLEQA" "$RUN/inputs/new_spoleqa.log"
cp "$THIRD_SPOLEQA" "$RUN/inputs/third_spoleqa.log"
cp "$FOURTH_SPOLEQA" "$RUN/inputs/fourth_spoleqa.log"
cp "$FIFTH_SPOLEQA" "$RUN/inputs/fifth_spoleqa.log"

cmp "$OLD_TRACK" "$RUN/inputs/xsm/track.xsm"
cmp "$FIFTH_TRACK" "$RUN/inputs/xsm/track.xsm"
cmp "$OLD_LEFT" "$RUN/inputs/xsm/flux_1e6.xsm"
cmp "$OLD_RIGHT" "$RUN/inputs/xsm/flux_5e7.xsm"
cmp "$NEW_RIGHT" "$RUN/inputs/xsm/flux_25e8.xsm"
cmp "$THIRD_RIGHT" "$RUN/inputs/xsm/flux_125e9.xsm"
cmp "$FOURTH_RIGHT" "$RUN/inputs/xsm/flux_625e10.xsm"
cmp "$FIFTH_LEFT" "$RUN/inputs/xsm/flux_625e10.xsm"
cmp "$FIFTH_RIGHT" "$RUN/inputs/xsm/flux_3125e11.xsm"
cmp "$OLD_SPOLEQA" "$RUN/inputs/old_spoleqa.log"
cmp "$NEW_SPOLEQA" "$RUN/inputs/new_spoleqa.log"
cmp "$THIRD_SPOLEQA" "$RUN/inputs/third_spoleqa.log"
cmp "$FOURTH_SPOLEQA" "$RUN/inputs/fourth_spoleqa.log"
cmp "$FIFTH_SPOLEQA" "$RUN/inputs/fifth_spoleqa.log"

(
  cd "$LEAK_AUDIT"
  sha256sum -c input_manifest.sha256
  sha256sum -c artifact_manifest.sha256
  python3 inputs/check_symlink_manifest.py . symlink_manifest.txt
) > "$RUN/upstream_leakage_manifest_check.log"
(
  cd "$QUARTER_RUN"
  sha256sum -c input_manifest.sha256
  sha256sum -c artifact_manifest.sha256
  python3 inputs/check_symlink_manifest.py . symlink_manifest.txt
) > "$RUN/upstream_quarter_manifest_check.log"
(
  cd "$EIGHTH_RUN"
  sha256sum -c input_manifest.sha256
  sha256sum -c artifact_manifest.sha256
  python3 inputs/check_symlink_manifest.py . symlink_manifest.txt
) > "$RUN/upstream_eighth_manifest_check.log"
(
  cd "$SIXTEENTH_RUN"
  sha256sum -c input_manifest.sha256
  sha256sum -c artifact_manifest.sha256
  python3 inputs/check_symlink_manifest.py . symlink_manifest.txt
) > "$RUN/upstream_sixteenth_manifest_check.log"
(
  cd "$SATURATION_RUN"
  sha256sum -c input_manifest.sha256
  sha256sum -c artifact_manifest.sha256
  python3 inputs/check_symlink_manifest.py . symlink_manifest.txt
) > "$RUN/upstream_saturation_manifest_check.log"

BUILD_FLAGS="-std=f2008 -O0 -ffp-contract=off -fno-fast-math"
{
  echo "FC=$FC_PATH"
  "$FC_PATH" --version | head -1
  echo "FLAGS=$BUILD_FLAGS"
  echo "LINK_LIBRARY=inputs/libGanlib.a"
  echo "LINK_EXTRA=-lstdc++"
  uname -a
} > "$RUN/build_environment.txt"

"$FC_PATH" -std=f2008 -O0 -ffp-contract=off -fno-fast-math \
  -I "$RUN/inputs/ganlib_modules" \
  "$RUN/inputs/raw_xsm_leak_span.f90" \
  "$RUN/inputs/libGanlib.a" -lstdc++ \
  -o "$RUN/inputs/raw_xsm_leak_span" \
  > "$RUN/build.log" 2> "$RUN/build.err"
test ! -s "$RUN/build.err"
test -x "$RUN/inputs/raw_xsm_leak_span"
nm "$RUN/inputs/raw_xsm_leak_span" > "$RUN/nm.log"
if rg -qi 'spole1|spoleqa|spoleak|spot_leakage|[[:space:]]dragon([[:space:]]|$)' \
  "$RUN/nm.log"; then
  echo "independent verifier contains a forbidden SPOT/Dragon symbol" >&2
  exit 2
fi
if command -v otool >/dev/null 2>&1; then
  otool -L "$RUN/inputs/raw_xsm_leak_span" > "$RUN/dynamic_libraries.log"
fi

(
  cd "$RUN/inputs/xsm"
  ../raw_xsm_leak_span track.xsm flux_1e6.xsm flux_5e7.xsm \
    > ../../raw_old.log 2> ../../raw_old.err
  ../raw_xsm_leak_span track.xsm flux_5e7.xsm flux_25e8.xsm \
    > ../../raw_new.log 2> ../../raw_new.err
  ../raw_xsm_leak_span track.xsm flux_25e8.xsm flux_125e9.xsm \
    > ../../raw_third.log 2> ../../raw_third.err
  ../raw_xsm_leak_span track.xsm flux_125e9.xsm flux_625e10.xsm \
    > ../../raw_fourth.log 2> ../../raw_fourth.err
  ../raw_xsm_leak_span track.xsm flux_625e10.xsm flux_3125e11.xsm \
    > ../../raw_fifth.log 2> ../../raw_fifth.err
)
test ! -s "$RUN/raw_old.err"
test ! -s "$RUN/raw_new.err"
test ! -s "$RUN/raw_third.err"
test ! -s "$RUN/raw_fourth.err"
test ! -s "$RUN/raw_fifth.err"

python3 "$RUN/inputs/check_raw_xsm_leak_span.py" \
  --verifier "$RUN/inputs/raw_xsm_leak_span" \
  --source "$RUN/inputs/raw_xsm_leak_span.f90" \
  --old-track "$RUN/inputs/xsm/track.xsm" \
  --old-left "$RUN/inputs/xsm/flux_1e6.xsm" \
  --old-right "$RUN/inputs/xsm/flux_5e7.xsm" \
  --new-track "$RUN/inputs/xsm/track.xsm" \
  --new-left "$RUN/inputs/xsm/flux_5e7.xsm" \
  --new-right "$RUN/inputs/xsm/flux_25e8.xsm" \
  --old-spoleqa "$RUN/inputs/old_spoleqa.log" \
  --new-spoleqa "$RUN/inputs/new_spoleqa.log" \
  --archived-old "$RUN/raw_old.log" \
  --archived-new "$RUN/raw_new.log" \
  --third-track "$RUN/inputs/xsm/track.xsm" \
  --third-left "$RUN/inputs/xsm/flux_25e8.xsm" \
  --third-right "$RUN/inputs/xsm/flux_125e9.xsm" \
  --third-spoleqa "$RUN/inputs/third_spoleqa.log" \
  --archived-third "$RUN/raw_third.log" \
  --fourth-track "$RUN/inputs/xsm/track.xsm" \
  --fourth-left "$RUN/inputs/xsm/flux_125e9.xsm" \
  --fourth-right "$RUN/inputs/xsm/flux_625e10.xsm" \
  --fourth-spoleqa "$RUN/inputs/fourth_spoleqa.log" \
  --archived-fourth "$RUN/raw_fourth.log" \
  --fifth-track "$RUN/inputs/xsm/track.xsm" \
  --fifth-left "$RUN/inputs/xsm/flux_625e10.xsm" \
  --fifth-right "$RUN/inputs/xsm/flux_3125e11.xsm" \
  --fifth-spoleqa "$RUN/inputs/fifth_spoleqa.log" \
  --archived-fifth "$RUN/raw_fifth.log" \
  > "$RUN/check.log"
cat "$RUN/check.log"

(
  cd "$RUN"
  sha256sum \
    "$OLD_TRACK" "$OLD_LEFT" "$OLD_RIGHT" "$NEW_TRACK" "$NEW_LEFT" \
    "$NEW_RIGHT" "$OLD_SPOLEQA" "$NEW_SPOLEQA" \
    "$THIRD_TRACK" "$THIRD_LEFT" "$THIRD_RIGHT" "$THIRD_SPOLEQA" \
    "$FOURTH_TRACK" "$FOURTH_LEFT" "$FOURTH_RIGHT" "$FOURTH_SPOLEQA" \
    "$FIFTH_TRACK" "$FIFTH_LEFT" "$FIFTH_RIGHT" "$FIFTH_SPOLEQA" \
    "$LEAK_AUDIT/input_manifest.sha256" \
    "$LEAK_AUDIT/artifact_manifest.sha256" \
    "$LEAK_AUDIT/symlink_manifest.txt" \
    "$QUARTER_RUN/input_manifest.sha256" \
    "$QUARTER_RUN/artifact_manifest.sha256" \
    "$QUARTER_RUN/symlink_manifest.txt" \
    "$EIGHTH_RUN/input_manifest.sha256" \
    "$EIGHTH_RUN/artifact_manifest.sha256" \
    "$EIGHTH_RUN/symlink_manifest.txt" \
    "$SIXTEENTH_RUN/input_manifest.sha256" \
    "$SIXTEENTH_RUN/artifact_manifest.sha256" \
    "$SIXTEENTH_RUN/symlink_manifest.txt" \
    "$SATURATION_RUN/input_manifest.sha256" \
    "$SATURATION_RUN/artifact_manifest.sha256" \
    "$SATURATION_RUN/symlink_manifest.txt" \
    > upstream_sources.sha256
  find inputs -type f -exec sha256sum {} \; | sort > input_manifest.sha256
  sha256sum -c input_manifest.sha256 > input_manifest_check.log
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
post_publish_ok=1
if ! (
  cd "$FINAL"
  sha256sum -c upstream_sources.sha256
) > "$FINAL/post_publish_upstream_sources_check.log"; then
  post_publish_ok=0
fi
if ! (
  cd "$SATURATION_RUN"
  sha256sum -c input_manifest.sha256
  sha256sum -c artifact_manifest.sha256
  python3 inputs/check_symlink_manifest.py . symlink_manifest.txt
) > "$FINAL/post_publish_saturation_manifest_check.log"; then
  post_publish_ok=0
fi
if ! cmp "$FINAL/upstream_saturation_manifest_check.log" \
  "$FINAL/post_publish_saturation_manifest_check.log"; then
  post_publish_ok=0
fi
if ! (
  cd "$SIXTEENTH_RUN"
  sha256sum -c input_manifest.sha256
  sha256sum -c artifact_manifest.sha256
  python3 inputs/check_symlink_manifest.py . symlink_manifest.txt
) > "$FINAL/post_publish_sixteenth_manifest_check.log"; then
  post_publish_ok=0
fi
if test "$post_publish_ok" -ne 1; then
  FAILED="$ARTIFACTS/.level5-raw-xsm-leak-span-post-publish-failed-${STAMP}-$$"
  mv "$FINAL" "$FAILED"
  RUN="$FAILED"
  if test -e "$PREVIOUS"; then
    mv "$PREVIOUS" "$FINAL"
  fi
  exit 2
fi
(
  cd "$FINAL"
  find . -type f ! -name artifact_manifest.sha256 \
    -exec sha256sum {} \; | sort > artifact_manifest.sha256
)
rm -rf "$PREVIOUS"
echo "RAW-XSM LEAKAGE SPAN AUDIT PUBLISHED: $FINAL"
