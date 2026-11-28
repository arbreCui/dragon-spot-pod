#!/usr/bin/env python3
"""Recompute archived LEAK1D spans through an independent Ganlib/XSM reader."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import re
import subprocess


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
METHODS = ("SP32", "DP64", "TEL64")


def as_float(value: str) -> float:
    return float(value.replace("D", "E").replace("d", "e"))


def one(pattern: str, text: str, label: str, flags: int = 0) -> re.Match[str]:
    matches = list(re.finditer(pattern, text, flags))
    if len(matches) != 1:
        raise AssertionError(f"expected one {label}, found {len(matches)}")
    return matches[0]


def static_source_contract(path: Path) -> None:
    source = path.read_text(errors="strict")
    one(
        r"^program\s+raw_xsm_leak_span\s*$",
        source,
        "independent verifier program",
        re.IGNORECASE | re.MULTILINE,
    )
    uses = [
        " ".join(line.split("!", 1)[0].lower().split())
        for line in source.splitlines()
        if line.lstrip().lower().startswith("use")
    ]
    if not uses or uses[0] != "use ganlib":
        raise AssertionError("independent verifier does not use Ganlib directly")
    if any(
        not (entry == "use ganlib" or entry.startswith("use, intrinsic ::"))
        for entry in uses
    ):
        raise AssertionError(f"unexpected verifier module dependency: {uses}")
    if re.search(
        r"^\s*(?:call\s+)?(?:spole1|spoleqa|spoleak|spoconv|spoproj)\b",
        source,
        re.IGNORECASE | re.MULTILINE,
    ):
        raise AssertionError("verifier calls a SPOT/Dragon leakage routine")
    for mutation in ("LCMPUT", "LCMPDL", "LCMEQU", "LCMSIX", "REDPUT"):
        if re.search(rf"\b{mutation}\s*\(", source, re.IGNORECASE):
            raise AssertionError(f"verifier contains forbidden mutation {mutation}")
    opens = re.findall(
        r"call\s+LCMOP\s*\([^\n]*?,\s*2\s*,\s*2\s*,\s*0\s*\)",
        source,
        re.IGNORECASE,
    )
    if len(opens) != 3:
        raise AssertionError("verifier must open exactly three XSM objects read-only")


def binary_contract(path: Path) -> None:
    if path.is_symlink() or not path.is_file():
        raise AssertionError(f"verifier is not a regular file: {path}")
    if not path.stat().st_mode & 0o111:
        raise AssertionError(f"verifier is not executable: {path}")
    result = subprocess.run(
        ["nm", str(path)], capture_output=True, text=True, check=True, timeout=30
    )
    symbols = result.stdout
    if not re.search(r"lcmop", symbols, re.IGNORECASE):
        raise AssertionError("verifier binary has no Ganlib LCMOP symbol")
    if re.search(
        r"spole1|spoleqa|spoleak|spot_leakage|\bdragon\b",
        symbols,
        re.IGNORECASE,
    ):
        raise AssertionError("verifier binary contains a forbidden SPOT/Dragon symbol")


def require_regular_xsm(path: Path) -> None:
    if path.is_symlink() or not path.is_file():
        raise AssertionError(f"raw XSM input is not a regular file: {path}")


def run_verifier(verifier: Path, track: Path, left: Path, right: Path) -> str:
    resolved = tuple(path.resolve() for path in (track, left, right))
    parents = {path.parent for path in resolved}
    if len(parents) != 1:
        raise AssertionError("each raw-XSM comparison must use one local directory")
    workdir = parents.pop()
    result = subprocess.run(
        [str(verifier.resolve()), *(path.name for path in resolved)],
        cwd=workdir,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"raw-XSM verifier failed ({result.returncode}): {result.stderr}"
        )
    if result.stderr:
        raise AssertionError(f"raw-XSM verifier wrote stderr: {result.stderr}")
    return result.stdout


def parse_raw(text: str, label: str) -> dict[str, object]:
    records = [line for line in text.splitlines() if line.startswith("RAWXSM ")]
    if len(records) != 10 or records[-1] != "RAWXSM COMPLETE":
        raise AssertionError(f"{label}: incomplete raw-XSM record census")
    dims = tuple(
        int(value)
        for value in one(
            r"^RAWXSM DIMS" + r"\s+(\d+)" * 8 + r"\s*$",
            text,
            f"{label} dimensions",
            re.MULTILINE,
        ).groups()
    )
    k = {
        side: as_float(
            one(
                rf"^RAWXSM K {side}\s+({NUMBER})\s*$",
                text,
                f"{label} K {side}",
                re.MULTILINE,
            ).group(1)
        )
        for side in ("A", "B")
    }
    if any(not math.isfinite(value) or value <= 0.0 for value in k.values()):
        raise AssertionError(f"{label}: invalid K values")
    spans: dict[str, tuple[tuple[int, int, int], tuple[float, float, float]]] = {}
    for method in METHODS:
        location = tuple(
            map(
                int,
                one(
                    rf"^RAWXSM SPAN-MAXLOC {method}\s+(\d+)\s+(\d+)\s+(\d+)\s*$",
                    text,
                    f"{label} {method} span location",
                    re.MULTILINE,
                ).groups(),
            )
        )
        values = tuple(
            as_float(value)
            for value in one(
                rf"^RAWXSM SPAN-VALUES {method}\s+"
                rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
                text,
                f"{label} {method} span values",
                re.MULTILINE,
            ).groups()
        )
        if (
            not (1 <= location[0] <= 3 and 1 <= location[1] <= 370)
            or location[2] < 1
            or any(not math.isfinite(value) for value in values)
            or values[2] < 0.0
            or values[2] != abs(values[0] - values[1])
        ):
            raise AssertionError(f"{label}: invalid {method} span record")
        spans[method] = (location, values)
    return {"dims": dims, "k": k, "spans": spans, "records": records}


def parse_spoleqa(
    text: str, label: str, left_name: str, right_name: str
) -> dict[str, object]:
    if text.count("SPOLEQA COMPLETE") != 1:
        raise AssertionError(f"{label}: missing unique SPOLEQA completion")
    dims = tuple(
        int(value)
        for value in one(
            r"^SPOLEQA DIMS" + r"\s+(\d+)" * 8 + r"\s*$",
            text,
            f"{label} SPOLEQA dimensions",
            re.MULTILINE,
        ).groups()
    )
    k = {}
    for side, name in (("A", left_name), ("B", right_name)):
        k[side] = as_float(
            one(
                rf"^SPOLEQA K {re.escape(name)}\s+({NUMBER})\s*$",
                text,
                f"{label} K {name}",
                re.MULTILINE,
            ).group(1)
        )
    spans = {}
    for method in METHODS:
        location = tuple(
            map(
                int,
                one(
                    rf"^SPOLEQA SPAN-MAXLOC {method}\s+"
                    r"(\d+)\s+(\d+)\s+(\d+)\s*$",
                    text,
                    f"{label} {method} SPOLEQA span location",
                    re.MULTILINE,
                ).groups(),
            )
        )
        values = tuple(
            as_float(value)
            for value in one(
                rf"^SPOLEQA SPAN-VALUES {method}\s+"
                rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
                text,
                f"{label} {method} SPOLEQA span values",
                re.MULTILINE,
            ).groups()
        )
        spans[method] = (location, values)
    return {"dims": dims, "k": k, "spans": spans}


def compare(raw: dict[str, object], reference: dict[str, object], label: str) -> None:
    for key in ("dims", "k", "spans"):
        if raw[key] != reference[key]:
            raise AssertionError(f"{label}: raw-XSM {key} contradicts SPOLEQA")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verifier", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--old-track", type=Path, required=True)
    parser.add_argument("--old-left", type=Path, required=True)
    parser.add_argument("--old-right", type=Path, required=True)
    parser.add_argument("--new-track", type=Path, required=True)
    parser.add_argument("--new-left", type=Path, required=True)
    parser.add_argument("--new-right", type=Path, required=True)
    parser.add_argument("--old-spoleqa", type=Path, required=True)
    parser.add_argument("--new-spoleqa", type=Path, required=True)
    parser.add_argument("--archived-old", type=Path, required=True)
    parser.add_argument("--archived-new", type=Path, required=True)
    parser.add_argument("--third-track", type=Path)
    parser.add_argument("--third-left", type=Path)
    parser.add_argument("--third-right", type=Path)
    parser.add_argument("--third-spoleqa", type=Path)
    parser.add_argument("--archived-third", type=Path)
    parser.add_argument("--fourth-track", type=Path)
    parser.add_argument("--fourth-left", type=Path)
    parser.add_argument("--fourth-right", type=Path)
    parser.add_argument("--fourth-spoleqa", type=Path)
    parser.add_argument("--archived-fourth", type=Path)
    parser.add_argument("--fifth-track", type=Path)
    parser.add_argument("--fifth-left", type=Path)
    parser.add_argument("--fifth-right", type=Path)
    parser.add_argument("--fifth-spoleqa", type=Path)
    parser.add_argument("--archived-fifth", type=Path)
    args = parser.parse_args()

    static_source_contract(args.source)
    binary_contract(args.verifier)
    third_args = (
        args.third_track,
        args.third_left,
        args.third_right,
        args.third_spoleqa,
        args.archived_third,
    )
    if any(path is not None for path in third_args) and not all(
        path is not None for path in third_args
    ):
        raise AssertionError("the optional third raw-XSM comparison is incomplete")
    have_third = all(path is not None for path in third_args)
    fourth_args = (
        args.fourth_track,
        args.fourth_left,
        args.fourth_right,
        args.fourth_spoleqa,
        args.archived_fourth,
    )
    if any(path is not None for path in fourth_args) and not all(
        path is not None for path in fourth_args
    ):
        raise AssertionError("the optional fourth raw-XSM comparison is incomplete")
    have_fourth = all(path is not None for path in fourth_args)
    if have_fourth and not have_third:
        raise AssertionError("the fourth comparison requires the third anchor")
    fifth_args = (
        args.fifth_track,
        args.fifth_left,
        args.fifth_right,
        args.fifth_spoleqa,
        args.archived_fifth,
    )
    if any(path is not None for path in fifth_args) and not all(
        path is not None for path in fifth_args
    ):
        raise AssertionError("the optional fifth raw-XSM comparison is incomplete")
    have_fifth = all(path is not None for path in fifth_args)
    if have_fifth and not have_fourth:
        raise AssertionError("the fifth comparison requires the fourth anchor")

    xsm_paths = [
        args.old_track,
        args.old_left,
        args.old_right,
        args.new_track,
        args.new_left,
        args.new_right,
    ]
    if have_third:
        xsm_paths.extend((args.third_track, args.third_left, args.third_right))
    if have_fourth:
        xsm_paths.extend((args.fourth_track, args.fourth_left, args.fourth_right))
    if have_fifth:
        xsm_paths.extend((args.fifth_track, args.fifth_left, args.fifth_right))
    for path in xsm_paths:
        require_regular_xsm(path)
    if args.old_track.read_bytes() != args.new_track.read_bytes():
        raise AssertionError("old and new fixed-operator tracks are not byte-identical")
    if args.old_right.read_bytes() != args.new_left.read_bytes():
        raise AssertionError("the shared 5e-7 flux anchor is not byte-identical")
    if have_third:
        if args.new_track.read_bytes() != args.third_track.read_bytes():
            raise AssertionError("new and third fixed-operator tracks differ")
        if args.new_right.read_bytes() != args.third_left.read_bytes():
            raise AssertionError("the shared 2.5e-7 flux anchor is not byte-identical")
    if have_fourth:
        if args.third_track.read_bytes() != args.fourth_track.read_bytes():
            raise AssertionError("third and fourth fixed-operator tracks differ")
        if args.third_right.read_bytes() != args.fourth_left.read_bytes():
            raise AssertionError("the shared 1.25e-7 flux anchor is not byte-identical")
    if have_fifth:
        if args.fourth_track.read_bytes() != args.fifth_track.read_bytes():
            raise AssertionError("fourth and fifth fixed-operator tracks differ")
        if args.fourth_right.read_bytes() != args.fifth_left.read_bytes():
            raise AssertionError("the shared 6.25e-8 flux anchor is not byte-identical")

    live_old = run_verifier(
        args.verifier, args.old_track, args.old_left, args.old_right
    )
    live_new = run_verifier(
        args.verifier, args.new_track, args.new_left, args.new_right
    )
    if live_old != args.archived_old.read_text(errors="strict"):
        raise AssertionError("live old raw-XSM output differs from its archive")
    if live_new != args.archived_new.read_text(errors="strict"):
        raise AssertionError("live new raw-XSM output differs from its archive")
    live_third = None
    if have_third:
        live_third = run_verifier(
            args.verifier, args.third_track, args.third_left, args.third_right
        )
        if live_third != args.archived_third.read_text(errors="strict"):
            raise AssertionError("live third raw-XSM output differs from its archive")
    live_fourth = None
    if have_fourth:
        live_fourth = run_verifier(
            args.verifier, args.fourth_track, args.fourth_left, args.fourth_right
        )
        if live_fourth != args.archived_fourth.read_text(errors="strict"):
            raise AssertionError("live fourth raw-XSM output differs from its archive")
    live_fifth = None
    if have_fifth:
        live_fifth = run_verifier(
            args.verifier, args.fifth_track, args.fifth_left, args.fifth_right
        )
        if live_fifth != args.archived_fifth.read_text(errors="strict"):
            raise AssertionError("live fifth raw-XSM output differs from its archive")

    raw_old = parse_raw(live_old, "1e-6/5e-7")
    raw_new = parse_raw(live_new, "5e-7/2.5e-7")
    ref_old = parse_spoleqa(
        args.old_spoleqa.read_text(errors="replace"),
        "published 1e-6/5e-7",
        "FLUX_1E6",
        "FLUX_5E7",
    )
    ref_new = parse_spoleqa(
        args.new_spoleqa.read_text(errors="replace"),
        "published 5e-7/2.5e-7",
        "FLUX_5E7",
        "FLUX_25E8",
    )
    compare(raw_old, ref_old, "1e-6/5e-7")
    compare(raw_new, ref_new, "5e-7/2.5e-7")

    old_dp = raw_old["spans"]["DP64"][1][2]
    new_dp = raw_new["spans"]["DP64"][1][2]
    ratio = new_dp / old_dp
    dp_summary = f"{old_dp:.17e}->{new_dp:.17e}; new/old={ratio:.17e}"
    if have_third:
        raw_third = parse_raw(live_third, "2.5e-7/1.25e-7")
        ref_third = parse_spoleqa(
            args.third_spoleqa.read_text(errors="replace"),
            "published 2.5e-7/1.25e-7",
            "FLUX_25E8",
            "FLUX_125E9",
        )
        compare(raw_third, ref_third, "2.5e-7/1.25e-7")
        third_dp = raw_third["spans"]["DP64"][1][2]
        dp_summary = (
            f"{old_dp:.17e}->{new_dp:.17e}->{third_dp:.17e}; "
            f"ratios={ratio:.17e}/{third_dp / new_dp:.17e}"
        )
        if have_fourth:
            raw_fourth = parse_raw(live_fourth, "1.25e-7/6.25e-8")
            ref_fourth = parse_spoleqa(
                args.fourth_spoleqa.read_text(errors="replace"),
                "published 1.25e-7/6.25e-8",
                "FLUX_125E9",
                "FLUX_625E10",
            )
            compare(raw_fourth, ref_fourth, "1.25e-7/6.25e-8")
            fourth_dp = raw_fourth["spans"]["DP64"][1][2]
            dp_summary = (
                f"{old_dp:.17e}->{new_dp:.17e}->{third_dp:.17e}->"
                f"{fourth_dp:.17e}; ratios={ratio:.17e}/"
                f"{third_dp / new_dp:.17e}/{fourth_dp / third_dp:.17e}"
            )
            if have_fifth:
                raw_fifth = parse_raw(live_fifth, "6.25e-8/3.125e-8")
                ref_fifth = parse_spoleqa(
                    args.fifth_spoleqa.read_text(errors="replace"),
                    "published 6.25e-8/3.125e-8",
                    "FLUX_BASE",
                    "FLUX_FINE",
                )
                compare(raw_fifth, ref_fifth, "6.25e-8/3.125e-8")
                fifth_dp = raw_fifth["spans"]["DP64"][1][2]
                dp_summary = (
                    f"{old_dp:.17e}->{new_dp:.17e}->{third_dp:.17e}->"
                    f"{fourth_dp:.17e}->{fifth_dp:.17e}; ratios="
                    f"{ratio:.17e}/{third_dp / new_dp:.17e}/"
                    f"{fourth_dp / third_dp:.17e}/{fifth_dp / fourth_dp:.17e}"
                )
    print(
        "RAW-XSM LEAKAGE SPAN PASS: independent Ganlib-only live recomputation "
        "matches every archived SPOLEQA SP32/DP64/TEL64 endpoint, maximum "
        f"location, and span; DP64 {dp_summary}. "
        "This is an arithmetic evidence cross-check, "
        "not a Picard or convergence proof."
    )


if __name__ == "__main__":
    main()
