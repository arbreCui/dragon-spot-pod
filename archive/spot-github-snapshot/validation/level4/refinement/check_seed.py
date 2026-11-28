#!/usr/bin/env python3
"""Check the five fresh radial snapshots used by Level-4 refinement."""

from __future__ import annotations

import math
from pathlib import Path
import re
import sys

from rank_case_contract import (
    NUMBER,
    as_echo_real,
    as_float,
    build_terminal,
    reject_failed_or_truncated_log,
    runtime_records,
    terminal_records,
)


EXPECTED_TEMPERATURES = (650.0, 700.0, 750.0, 800.0, 850.0)
EXPECTED_EPSILON = 5.0e-7


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: check_seed.py SEED_LOG")
    text = Path(sys.argv[1]).read_text(errors="replace")
    records = runtime_records(text)

    completions = [
        (match, position)
        for payload, position in records
        if (match := re.fullmatch(r"L4-SEED-COMPLETE\s+(\d+)", payload))
    ]
    if len(completions) != 1 or int(completions[0][0].group(1)) != 5:
        raise AssertionError(f"invalid seed completion marker: {completions}")
    reject_failed_or_truncated_log(text, completions[0][1])

    for module in ("SPOLEAK:", "SPOFSRC:", "SPOPROJ:", "SPOCONV:"):
        if re.search(
            rf"^->@BEGIN MODULE : {re.escape(module)}[ \t]*$",
            text,
            re.MULTILINE,
        ):
            raise AssertionError(f"seed executed forbidden module {module}")

    begins = list(
        re.finditer(r"^->@BEGIN MODULE : FLU:[ \t]*$", text, re.MULTILINE)
    )
    ends = list(
        re.finditer(r"^->@END MODULE   : FLU:[ \t]*$", text, re.MULTILINE)
    )
    outer_all, inner_all = terminal_records(text)
    if (len(begins), len(ends), len(outer_all), len(inner_all)) != (5, 5, 5, 5):
        raise AssertionError("seed must contain exactly five strict FLU calls")

    marker_pattern = re.compile(
        rf"L4-SEED-SNAPSHOT-(BEGIN|END)\s+(\d+)\s+({NUMBER})"
    )
    markers: dict[tuple[str, int], tuple[float, int]] = {}
    for payload, position in records:
        match = marker_pattern.fullmatch(payload)
        if not match:
            continue
        key = (match.group(1), int(match.group(2)))
        if key in markers:
            raise AssertionError(f"duplicate seed marker {key}")
        markers[key] = (as_float(match.group(3)), position)

    controls = [
        as_float(match.group(1))
        for payload, _ in records
        if (
            match := re.fullmatch(
                rf"SPOT-SNAPSHOT-SOLVER-EPS\s+({NUMBER})", payload
            )
        )
    ]
    if len(controls) != 5 or any(
        not math.isclose(value, EXPECTED_EPSILON, rel_tol=0.0, abs_tol=1.0e-15)
        for value in controls
    ):
        raise AssertionError(f"unexpected snapshot solver controls: {controls}")

    natural = [
        (as_float(match.group(1)), as_float(match.group(2)), position)
        for payload, position in records
        if (
            match := re.fullmatch(
                rf"SpotSnapBld: snap K_TYPEK_radial =\s*({NUMBER})\s*"
                rf"\(T_comb=\s*({NUMBER}) C\)",
                payload,
            )
        )
    ]
    if len(natural) != 5:
        raise AssertionError(f"expected five radial eigenvalues, found {natural}")

    for index, temperature in enumerate(EXPECTED_TEMPERATURES, start=1):
        begin_key = ("BEGIN", index)
        end_key = ("END", index)
        if begin_key not in markers or end_key not in markers:
            raise AssertionError(f"missing seed scope for snapshot {index}")
        begin_temp, begin_position = markers[begin_key]
        end_temp, end_position = markers[end_key]
        if begin_temp != temperature or end_temp != temperature:
            raise AssertionError(
                f"snapshot {index} temperature mismatch: {begin_temp}, {end_temp}"
            )
        module_begin = begins[index - 1]
        module_end = ends[index - 1]
        previous_end = ends[index - 2].end() if index > 1 else 0
        next_begin = begins[index].start() if index < 5 else len(text)
        if not (
            previous_end
            < begin_position
            < module_begin.start()
            < module_end.end()
            < end_position
            < next_begin
        ):
            raise AssertionError(f"snapshot {index} FLU call is not uniquely scoped")
        scope = text[module_begin.start() : module_end.end()]
        outer, inner = terminal_records(scope)
        if len(outer) != 1 or len(inner) != 1:
            raise AssertionError(f"snapshot {index} lacks one terminal pair")
        terminal = build_terminal(
            outer[0], inner[0], f"snapshot {index} ({temperature:g} C)", EXPECTED_EPSILON
        )
        snapshot_k, natural_temperature, natural_position = natural[index - 1]
        if natural_temperature != temperature or not (
            module_end.end() < natural_position < end_position
        ):
            raise AssertionError(f"snapshot {index} result is outside its scope")
        if as_echo_real(terminal.keff) != snapshot_k:
            raise AssertionError(f"snapshot {index} terminal/result k mismatch")

    print(
        "LEVEL4 REFINEMENT SEED PASS: five fresh snapshots; "
        "S3=650/750/850 C; held-out=700/800 C"
    )


if __name__ == "__main__":
    main()
