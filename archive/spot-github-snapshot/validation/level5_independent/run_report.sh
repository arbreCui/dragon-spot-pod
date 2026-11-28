#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
SOURCE="$ROOT/validation/level5_independent"
ARTIFACTS="$ROOT/validation/artifacts"
FINAL="$ARTIFACTS/level5-independent-r1-v1"
WORK="$ARTIFACTS/.level5-independent-r1-v1-$$"

cd "$SOURCE"
shasum -a 256 -c protocol.sha256
shasum -a 256 -c implementation.sha256
PYTHONDONTWRITEBYTECODE=1 python3 test_check_selected_reference.py

if test -e "$FINAL"; then
  if test ! -d "$FINAL"; then
    echo "LEVEL5A INVALID: final path is not a directory" >&2
    exit 2
  fi
  (
    cd "$FINAL"
    shasum -a 256 -c artifact_manifest.sha256
    shasum -a 256 -c input_manifest.sha256
    cd inputs
    shasum -a 256 -c protocol.sha256
    shasum -a 256 -c implementation.sha256
  )
  for name in protocol.md selection.tsv protocol.sha256 \
    check_selected_reference.py test_check_selected_reference.py \
    run_report.sh artifact_README.md implementation.sha256; do
    cmp "$SOURCE/$name" "$FINAL/inputs/$name"
  done
  cmp "$SOURCE/artifact_README.md" "$FINAL/README.md"
  if test -s "$FINAL/check.err"; then
    echo "LEVEL5A INVALID: archived checker stderr is not empty" >&2
    exit 2
  fi
  replay="$WORK-replay.json"
  replay_log="$WORK-replay.log"
  replay_err="$WORK-replay.err"
  trap 'rm -f "$replay" "$replay_log" "$replay_err"' EXIT HUP INT TERM
  PYTHONDONTWRITEBYTECODE=1 python3 \
    "$SOURCE/check_selected_reference.py" \
    --project-root "$ROOT" \
    --selection "$SOURCE/selection.tsv" \
    --output "$replay" \
    > "$replay_log" 2> "$replay_err"
  if test -s "$replay_err"; then
    echo "LEVEL5A INVALID: replay checker stderr is not empty" >&2
    exit 2
  fi
  cmp "$replay" "$FINAL/summary.json"
  cmp "$replay_log" "$FINAL/check.log"
  rm -f "$replay" "$replay_log" "$replay_err"
  trap - EXIT HUP INT TERM
  echo "LEVEL5A EVIDENCE ALREADY SEALED"
  exit 0
fi

if test -e "$WORK"; then
  echo "LEVEL5A INVALID: work path already exists" >&2
  exit 2
fi
trap 'rm -rf "$WORK"' EXIT HUP INT TERM
mkdir -p "$WORK/inputs"

cp protocol.md selection.tsv protocol.sha256 \
  check_selected_reference.py test_check_selected_reference.py \
  run_report.sh artifact_README.md implementation.sha256 "$WORK/inputs/"
cp artifact_README.md "$WORK/README.md"
for name in protocol.md selection.tsv protocol.sha256 \
  check_selected_reference.py test_check_selected_reference.py \
  run_report.sh artifact_README.md implementation.sha256; do
  cmp "$SOURCE/$name" "$WORK/inputs/$name"
done
cmp "$SOURCE/artifact_README.md" "$WORK/README.md"

(
  cd "$WORK"
  shasum -a 256 inputs/protocol.md inputs/selection.tsv \
    inputs/protocol.sha256 inputs/check_selected_reference.py \
    inputs/test_check_selected_reference.py inputs/run_report.sh \
    inputs/artifact_README.md inputs/implementation.sha256 README.md \
    > input_manifest.sha256
)

PYTHONDONTWRITEBYTECODE=1 python3 \
  "$WORK/inputs/check_selected_reference.py" \
  --project-root "$ROOT" \
  --selection "$WORK/inputs/selection.tsv" \
  --output "$WORK/summary.json" \
  > "$WORK/check.log" 2> "$WORK/check.err"
if test -s "$WORK/check.err"; then
  echo "LEVEL5A INVALID: checker stderr is not empty" >&2
  exit 2
fi

(
  cd "$WORK"
  shasum -a 256 -c input_manifest.sha256
  (
    cd inputs
    shasum -a 256 -c protocol.sha256
    shasum -a 256 -c implementation.sha256
  )
  find . -type f ! -name artifact_manifest.sha256 -print \
    | LC_ALL=C sort \
    | while IFS= read -r path; do
        shasum -a 256 "$path"
      done > artifact_manifest.sha256
  shasum -a 256 -c artifact_manifest.sha256
)

mv "$WORK" "$FINAL"
trap - EXIT HUP INT TERM
echo "LEVEL5A EVIDENCE SEALED: $FINAL"
cat "$FINAL/check.log"
