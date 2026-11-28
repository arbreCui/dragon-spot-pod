#!/usr/bin/env python3
"""Strictly check the fixed-checkpoint LEAK1D arithmetic audit."""

from __future__ import annotations

import argparse
import math
from pathlib import Path
import re
import struct


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
SOLVERS = ("FLUX_1E6", "FLUX_5E7")
METHODS = ("SP32", "DP64", "TEL64")


def as_float(value: str) -> float:
    return float(value.replace("D", "E").replace("d", "e"))


def f32(value: float) -> float:
    return struct.unpack("=f", struct.pack("=f", value))[0]


def one(pattern: str, text: str, label: str, flags: int = 0) -> re.Match[str]:
    matches = list(re.finditer(pattern, text, flags))
    if len(matches) != 1:
        raise AssertionError(f"expected one {label}, found {len(matches)}")
    return matches[0]


def static_contract(source_path: Path, deck_path: Path) -> None:
    source = source_path.read_text(errors="replace")
    deck = deck_path.read_text(errors="replace")

    one(
        r"^subroutine\s+SPOLEQA\s*\(",
        source,
        "SPOLEQA subroutine",
        re.IGNORECASE | re.MULTILINE,
    )
    if not re.search(
        r"use\s+SPOT_LEAKAGE\s*,\s*only\s*:\s*SPOLE1",
        source,
        re.IGNORECASE,
    ):
        raise AssertionError("SPOLEQA does not import the production SPOLE1 kernel")
    one(
        r"^[ \t]*call[ \t]+SPOLE1[ \t]*\(",
        source,
        "executable call to the production SPOLE1 kernel",
        re.IGNORECASE | re.MULTILINE,
    )
    if not re.search(r"any\s*\(\s*jentry\s*/=\s*2\s*\)", source, re.IGNORECASE):
        raise AssertionError("SPOLEQA does not require every entry to be read-only")
    for mutation in ("LCMPUT", "LCMPDL", "LCMEQU", "LCMSIX", "REDPUT"):
        if re.search(rf"\b{mutation}\s*\(", source, re.IGNORECASE):
            raise AssertionError(f"SPOLEQA contains forbidden mutation {mutation}")
    if re.search(r"\bCALL\s+(?:SPOLEAK|SPOCONV)\s*\(", source, re.IGNORECASE):
        raise AssertionError("SPOLEQA calls a formal state-changing module")
    for empirical in (r"\bALPHA\b", r"\bRELA\b", r"\bDAMP", r"\bCLIP"):
        if re.search(empirical, source, re.IGNORECASE):
            raise AssertionError(f"SPOLEQA contains forbidden empirical control {empirical}")

    one(
        r"^SPOLEQA:\s+SNAP\s+FLUX_1E6\s+FLUX_5E7\s+TRACK_ARCH\s*;\s*$",
        deck,
        "read-only SPOLEQA call",
        re.MULTILINE,
    )
    one(
        r"^SNAP\s*:=\s*RECOVER:\s*CHECK_ARCH\s*::\s*ITEM\s+1\s*;\s*$",
        deck,
        "checkpoint recovery",
        re.MULTILINE,
    )
    for forbidden in ("FLU", "ASM", "SPOLEAK", "SPOCONV", "SPOPROJ"):
        if re.search(rf"\b{forbidden}\s*:", deck):
            raise AssertionError(f"audit deck contains forbidden module {forbidden}:")
    if re.search(r":=\s*SPOLEQA\s*:", deck):
        raise AssertionError("SPOLEQA is incorrectly used as a mutating assignment")


def validate_log(
    text: str,
    label: str,
    *,
    solvers: tuple[str, str] = SOLVERS,
    begin_marker: str = "LEVEL5-LEAKAGE-AUDIT-BEGIN",
    complete_marker: str = "LEVEL5-LEAKAGE-AUDIT-COMPLETE",
    call_entries: tuple[str, str, str, str] = (
        "SNAP",
        "FLUX_1E6",
        "FLUX_5E7",
        "TRACK_ARCH",
    ),
) -> dict[str, object]:
    if len(solvers) != 2 or tuple(call_entries[1:3]) != solvers:
        raise AssertionError(
            f"{label}: SPOLEQA requires exactly the two named solver entries"
        )
    if text.count("normal end of execution for dragon") != 1:
        raise AssertionError(f"{label}: missing unique normal Dragon end")
    for forbidden in (
        "XABORT",
        "CONVERGENCE NOT REACHED",
        "Traceback",
        "SPOLEQA: INTERNAL REPEAT IS NOT BITWISE EXACT",
    ):
        if forbidden in text:
            raise AssertionError(f"{label}: forbidden failure marker {forbidden}")

    begin_echo = one(
        rf'^>\|{re.escape(begin_marker)}\s*\|>',
        text,
        f"{label} begin ECHO",
        re.MULTILINE,
    )
    recovery_call = one(
        r"^<\|SNAP\s*:=\s*RECOVER:\s*CHECK_ARCH\s*::\s*ITEM\s+1\s*;",
        text,
        f"{label} executed checkpoint recovery",
        re.MULTILINE,
    )
    recovery_begin = one(
        r"^->@BEGIN MODULE : RECOVER:\s*$",
        text,
        f"{label} RECOVER begin",
        re.MULTILINE,
    )
    recovery_end = one(
        r"^->@END MODULE\s+: RECOVER:\s*$",
        text,
        f"{label} RECOVER end",
        re.MULTILINE,
    )
    module_begin = one(
        r"^->@BEGIN MODULE : SPOLEQA:\s*$",
        text,
        f"{label} SPOLEQA begin",
        re.MULTILINE,
    )
    module_end = one(
        r"^->@END MODULE\s+: SPOLEQA:\s*$",
        text,
        f"{label} SPOLEQA end",
        re.MULTILINE,
    )
    complete_echo = one(
        rf'^>\|{re.escape(complete_marker)}\s*\|>',
        text,
        f"{label} completion ECHO",
        re.MULTILINE,
    )
    call = one(
        rf"^<\|SPOLEQA:\s+{re.escape(' '.join(call_entries))}\s*;",
        text,
        f"{label} executed SPOLEQA call",
        re.MULTILINE,
    )
    module_begins = re.findall(
        r"^->@BEGIN MODULE : ([A-Za-z0-9_]+):\s*$", text, re.MULTILINE
    )
    module_ends = re.findall(
        r"^->@END MODULE\s+: ([A-Za-z0-9_]+):\s*$", text, re.MULTILINE
    )
    expected_modules = ["RECOVER", "SPOLEQA"]
    if module_begins != expected_modules or module_ends != expected_modules:
        raise AssertionError(
            f"{label}: unexpected executed module census/order "
            f"begin={module_begins}, end={module_ends}"
        )
    if not (
        recovery_call.start()
        < recovery_begin.start()
        < recovery_end.start()
        < begin_echo.start()
        < call.start()
        < module_begin.start()
        < module_end.start()
        < complete_echo.start()
    ):
        raise AssertionError(f"{label}: invalid audit execution ordering")

    canonical = [line for line in text.splitlines() if line.startswith("SPOLEQA ")]
    if not canonical or canonical[-1] != "SPOLEQA COMPLETE":
        raise AssertionError(f"{label}: incomplete canonical SPOLEQA output")
    allowed_prefixes = (
        "SPOLEQA DIMS ",
        "SPOLEQA K ",
        "SPOLEQA RUN ",
        "SPOLEQA REPEAT-EXACT ",
        "SPOLEQA MAXLOC ",
        "SPOLEQA LOLD/LNEW/DELTA ",
        "SPOLEQA N/D/N-LD64 ",
        "SPOLEQA COLD/DELTAL-D ",
        "SPOLEQA SCALE/RLEAK ",
        "SPOLEQA DMINLOC ",
        "SPOLEQA DMIN ",
        "SPOLEQA RC-NUM/DEN/R ",
        "SPOLEQA DIRECT-MAX ",
        "SPOLEQA DIRECT-ERROR/MIN/MAX ",
        "SPOLEQA TEL-AT-SPMAX ",
        "SPOLEQA TEL-SCALE/REL ",
        "SPOLEQA TEL-MAXLOC ",
        "SPOLEQA TEL-MAXDIFF/SCALE/REL ",
        "SPOLEQA GLOBAL-TEL-MAXLOC ",
        "SPOLEQA GLOBAL-TEL-N/B/DIFF ",
        "SPOLEQA GLOBAL-TEL-SCALE/REL ",
        "SPOLEQA SPAN-MAXLOC ",
        "SPOLEQA SPAN-VALUES ",
        "SPOLEQA COMPLETE",
    )
    if len(canonical) != 81 or any(
        not line.startswith(allowed_prefixes) for line in canonical
    ):
        raise AssertionError(f"{label}: unexpected canonical record census")
    for line in canonical:
        position = text.find(line)
        if not module_begin.start() < position < module_end.start():
            raise AssertionError(f"{label}: SPOLEQA record outside module scope: {line}")

    dims = tuple(
        int(value)
        for value in one(
            r"^SPOLEQA DIMS" + r"\s+(\d+)" * 8 + r"\s*$",
            text,
            f"{label} dimensions",
            re.MULTILINE,
        ).groups()
    )
    expected_dims = (370, 1992, 480, 8, 60, 3, 1440, 488)
    if dims != expected_dims:
        raise AssertionError(f"{label}: unexpected fixed-checkpoint dimensions {dims}")

    k_values: dict[str, float] = {}
    for solver in solvers:
        value = as_float(
            one(
                rf"^SPOLEQA K {solver}\s+({NUMBER})\s*$",
                text,
                f"{label} {solver} k",
                re.MULTILINE,
            ).group(1)
        )
        if not math.isfinite(value) or value <= 0.0:
            raise AssertionError(f"{label}: invalid {solver} k {value}")
        k_values[solver] = value

    runs = [
        tuple(map(int, match))
        for match in re.findall(r"^SPOLEQA RUN\s+(\d+)\s+(\d+)\s+(\d+)\s*$", text, re.MULTILINE)
    ]
    if runs != [(1, 1, 20), (2, 21, 40), (3, 41, 60)]:
        raise AssertionError(f"{label}: unexpected contiguous floor runs {runs}")
    repeats = re.findall(r"^SPOLEQA REPEAT-EXACT\s+(\S+)\s*$", text, re.MULTILINE)
    if repeats != list(solvers):
        raise AssertionError(f"{label}: invalid internal repeat census {repeats}")

    methods: dict[tuple[str, str], dict[str, object]] = {}
    for solver in solvers:
        for method in METHODS:
            maxloc = one(
                rf"^SPOLEQA MAXLOC {solver} {method}\s+"
                r"(\d+)\s+(\d+)\s+(\d+)\s*$",
                text,
                f"{label} {solver}/{method} maxloc",
                re.MULTILINE,
            )
            snap, group, ties = map(int, maxloc.groups())
            if not (1 <= snap <= 3 and 1 <= group <= 370 and ties >= 1):
                raise AssertionError(
                    f"{label}: invalid {solver}/{method} maxloc "
                    f"{snap}/{group}/{ties}"
                )
            values = tuple(
                as_float(value)
                for value in one(
                    rf"^SPOLEQA LOLD/LNEW/DELTA {solver} {method}\s+"
                    rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
                    text,
                    f"{label} {solver}/{method} leakage values",
                    re.MULTILINE,
                ).groups()
            )
            integrals = tuple(
                as_float(value)
                for value in one(
                    rf"^SPOLEQA N/D/N-LD64 {solver} {method}\s+"
                    rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
                    text,
                    f"{label} {solver}/{method} integrals",
                    re.MULTILINE,
                ).groups()
            )
            residual = tuple(
                as_float(value)
                for value in one(
                    rf"^SPOLEQA SCALE/RLEAK {solver} {method}\s+"
                    rf"({NUMBER})\s+({NUMBER})\s*$",
                    text,
                    f"{label} {solver}/{method} residual",
                    re.MULTILINE,
                ).groups()
            )
            coupling = tuple(
                as_float(value)
                for value in one(
                    rf"^SPOLEQA COLD/DELTAL-D {solver} {method}\s+"
                    rf"({NUMBER})\s+({NUMBER})\s*$",
                    text,
                    f"{label} {solver}/{method} coupling closure",
                    re.MULTILINE,
                ).groups()
            )
            dminloc = tuple(
                map(
                    int,
                    one(
                        rf"^SPOLEQA DMINLOC {solver} {method}\s+"
                        r"(\d+)\s+(\d+)\s+(\d+)\s*$",
                        text,
                        f"{label} {solver}/{method} denominator minimum location",
                        re.MULTILINE,
                    ).groups(),
                )
            )
            if not (
                1 <= dminloc[0] <= 3
                and 1 <= dminloc[1] <= 370
                and dminloc[2] >= 1
            ):
                raise AssertionError(
                    f"{label}: invalid {solver}/{method} denominator minimum location"
                )
            dmin = as_float(
                one(
                    rf"^SPOLEQA DMIN {solver} {method}\s+({NUMBER})\s*$",
                    text,
                    f"{label} {solver}/{method} denominator minimum",
                    re.MULTILINE,
                ).group(1)
            )
            rc = tuple(
                as_float(value)
                for value in one(
                    rf"^SPOLEQA RC-NUM/DEN/R {solver} {method}\s+"
                    rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
                    text,
                    f"{label} {solver}/{method} full-field physical closure",
                    re.MULTILINE,
                ).groups()
            )
            combined = values + integrals + residual + coupling + (dmin,) + rc
            if any(not math.isfinite(value) for value in combined):
                raise AssertionError(f"{label}: non-finite {solver}/{method} record")
            old, new, delta = values
            numerator, denominator, quotient_closure = integrals
            scale, rleak = residual
            if denominator <= 0.0 or delta < 0.0 or scale <= 0.0 or rleak < 0.0:
                raise AssertionError(f"{label}: invalid {solver}/{method} signs")
            if delta != abs(new - old):
                raise AssertionError(f"{label}: inconsistent {solver}/{method} delta")
            if quotient_closure != numerator - new * denominator:
                raise AssertionError(
                    f"{label}: inconsistent {solver}/{method} quotient closure"
                )
            if coupling[0] != numerator - old * denominator:
                raise AssertionError(
                    f"{label}: inconsistent {solver}/{method} coupling closure"
                )
            if coupling[1] != (new - old) * denominator:
                raise AssertionError(
                    f"{label}: inconsistent {solver}/{method} delta-times-D"
                )
            if rleak != delta / scale:
                raise AssertionError(f"{label}: inconsistent {solver}/{method} Rleak")
            if dmin <= 0.0:
                raise AssertionError(
                    f"{label}: non-positive full-field {solver}/{method} denominator"
                )
            if rc[0] < 0.0 or rc[1] <= 0.0 or rc[2] < 0.0:
                raise AssertionError(
                    f"{label}: invalid {solver}/{method} full-field physical closure"
                )
            if rc[2] != rc[0] / rc[1]:
                raise AssertionError(
                    f"{label}: inconsistent {solver}/{method} full-field closure ratio"
                )
            if method == "SP32":
                if new != f32(numerator / denominator):
                    raise AssertionError(f"{label}: SP32 quotient is not binary32")
            elif new != numerator / denominator:
                raise AssertionError(f"{label}: {method} quotient is not binary64")
            methods[(solver, method)] = {
                "maxloc": (snap, group, ties),
                "values": values,
                "integrals": integrals,
                "residual": residual,
                "coupling": coupling,
                "dminloc": dminloc,
                "dmin": dmin,
                "rc": rc,
            }

    for solver in solvers:
        dp = methods[(solver, "DP64")]
        tel = methods[(solver, "TEL64")]
        if dp["maxloc"] != tel["maxloc"]:
            raise AssertionError(
                f"{label}: {solver} DP64/TEL64 maximum locations differ"
            )
        if dp["values"][0] != tel["values"][0]:
            raise AssertionError(
                f"{label}: {solver} DP64/TEL64 old leakage values differ"
            )
        if dp["integrals"][1] != tel["integrals"][1]:
            raise AssertionError(
                f"{label}: {solver} TEL64 does not reuse the DP64 denominator"
            )
        if dp["dminloc"] != tel["dminloc"] or dp["dmin"] != tel["dmin"]:
            raise AssertionError(
                f"{label}: {solver} DP64/TEL64 denominator minima differ"
            )

    direct: dict[str, tuple[float, float, float]] = {}
    telescope: dict[str, dict[str, tuple[float, ...] | tuple[int, ...]]] = {}
    global_telescope: dict[
        str, dict[str, tuple[float, ...] | tuple[int, ...]]
    ] = {}
    for solver in solvers:
        direct_loc = tuple(
            map(
                int,
                one(
                    rf"^SPOLEQA DIRECT-MAX {solver}\s+"
                    r"(\d+)\s+(\d+)\s+(\d+)\s*$",
                    text,
                    f"{label} {solver} direct maxloc",
                    re.MULTILINE,
                ).groups(),
            )
        )
        if not (
            1 <= direct_loc[0] <= 3
            and 1 <= direct_loc[1] <= 370
            and direct_loc[2] >= 1
        ):
            raise AssertionError(f"{label}: invalid {solver} direct maxloc")
        triple = tuple(
            as_float(value)
            for value in one(
                rf"^SPOLEQA DIRECT-ERROR/MIN/MAX {solver}\s+"
                rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
                text,
                f"{label} {solver} direct summary",
                re.MULTILINE,
            ).groups()
        )
        if (
            any(not math.isfinite(value) for value in triple)
            or triple[0] < 0.0
            or triple[1] > triple[2]
        ):
            raise AssertionError(f"{label}: invalid {solver} direct summary {triple}")
        sp_method = methods[(solver, "SP32")]
        if direct_loc != sp_method["maxloc"]:
            raise AssertionError(
                f"{label}: {solver} direct SP32 maximum is not the audited maximum"
            )
        if triple[0] != sp_method["values"][2]:
            raise AssertionError(
                f"{label}: {solver} direct SP32 error is not the audited delta"
            )
        direct[solver] = triple

        at = one(
            rf"^SPOLEQA TEL-AT-SPMAX {solver}\s+"
            rf"(\d+)\s+(\d+)\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
            text,
            f"{label} {solver} telescope at SP max",
            re.MULTILINE,
        )
        at_snap, at_group = map(int, at.groups()[:2])
        at_values = tuple(as_float(value) for value in at.groups()[2:])
        sp_loc = methods[(solver, "SP32")]["maxloc"]
        if (at_snap, at_group) != sp_loc[:2]:
            raise AssertionError(f"{label}: {solver} telescope not at SP max")
        dp_method = methods[(solver, "DP64")]
        tel_method = methods[(solver, "TEL64")]
        if (
            (at_snap, at_group) != dp_method["maxloc"][:2]
            or (at_snap, at_group) != tel_method["maxloc"][:2]
        ):
            raise AssertionError(
                f"{label}: {solver} fixed-checkpoint method maxima do not coincide"
            )
        expected_at_values = (
            dp_method["integrals"][0],
            tel_method["integrals"][0],
            dp_method["integrals"][0] - tel_method["integrals"][0],
        )
        if at_values != expected_at_values:
            raise AssertionError(
                f"{label}: {solver} telescope-at-SPmax is not bound to "
                "the DP64/TEL64 method records"
            )
        if at_values[2] != at_values[0] - at_values[1]:
            raise AssertionError(f"{label}: {solver} telescope closure mismatch")
        at_scale = tuple(
            as_float(value)
            for value in one(
                rf"^SPOLEQA TEL-SCALE/REL {solver}\s+"
                rf"({NUMBER})\s+({NUMBER})\s*$",
                text,
                f"{label} {solver} telescope scale",
                re.MULTILINE,
            ).groups()
        )
        if at_scale[0] <= 0.0 or at_scale[1] != abs(at_values[2]) / at_scale[0]:
            raise AssertionError(f"{label}: {solver} telescope relative closure mismatch")
        tel_loc = tuple(
            map(
                int,
                one(
                    rf"^SPOLEQA TEL-MAXLOC {solver}\s+"
                    r"(\d+)\s+(\d+)\s+(\d+)\s*$",
                    text,
                    f"{label} {solver} maximum telescope closure location",
                    re.MULTILINE,
                ).groups(),
            )
        )
        if not (1 <= tel_loc[0] <= 3 and 1 <= tel_loc[1] <= 370 and tel_loc[2] >= 1):
            raise AssertionError(f"{label}: invalid {solver} telescope maxloc")
        tel_values = tuple(
            as_float(value)
            for value in one(
                rf"^SPOLEQA TEL-MAXDIFF/SCALE/REL {solver}\s+"
                rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
                text,
                f"{label} {solver} maximum telescope closure",
                re.MULTILINE,
            ).groups()
        )
        if tel_values[1] <= 0.0 or tel_values[2] != abs(tel_values[0]) / tel_values[1]:
            raise AssertionError(f"{label}: {solver} maximum telescope closure mismatch")
        telescope[solver] = {
            "at": (at_snap, at_group) + at_values,
            "at_scale": at_scale,
            "maxloc": tel_loc,
            "max": tel_values,
        }

        global_loc = tuple(
            map(
                int,
                one(
                    rf"^SPOLEQA GLOBAL-TEL-MAXLOC {solver}\s+"
                    r"(\d+)\s+(\d+)\s*$",
                    text,
                    f"{label} {solver} whole-axial telescope maximum location",
                    re.MULTILINE,
                ).groups(),
            )
        )
        if not (1 <= global_loc[0] <= 370 and global_loc[1] >= 1):
            raise AssertionError(
                f"{label}: invalid {solver} whole-axial telescope maximum location"
            )
        global_values = tuple(
            as_float(value)
            for value in one(
                rf"^SPOLEQA GLOBAL-TEL-N/B/DIFF {solver}\s+"
                rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
                text,
                f"{label} {solver} whole-axial telescope identity",
                re.MULTILINE,
            ).groups()
        )
        global_scale = tuple(
            as_float(value)
            for value in one(
                rf"^SPOLEQA GLOBAL-TEL-SCALE/REL {solver}\s+"
                rf"({NUMBER})\s+({NUMBER})\s*$",
                text,
                f"{label} {solver} whole-axial telescope relative closure",
                re.MULTILINE,
            ).groups()
        )
        if any(
            not math.isfinite(value) for value in global_values + global_scale
        ):
            raise AssertionError(
                f"{label}: non-finite {solver} whole-axial telescope record"
            )
        if global_values[2] != global_values[0] - global_values[1]:
            raise AssertionError(
                f"{label}: inconsistent {solver} whole-axial telescope difference"
            )
        if (
            global_scale[0] <= 0.0
            or global_scale[1] < 0.0
            or global_scale[1] != abs(global_values[2]) / global_scale[0]
        ):
            raise AssertionError(
                f"{label}: inconsistent {solver} whole-axial telescope closure"
            )
        global_telescope[solver] = {
            "maxloc": global_loc,
            "identity": global_values,
            "scale": global_scale,
        }

    spans: dict[str, tuple[float, float, float]] = {}
    for method in METHODS:
        loc = tuple(
            map(
                int,
                one(
                    rf"^SPOLEQA SPAN-MAXLOC {method}\s+"
                    r"(\d+)\s+(\d+)\s+(\d+)\s*$",
                    text,
                    f"{label} {method} solver span maxloc",
                    re.MULTILINE,
                ).groups(),
            )
        )
        if not (1 <= loc[0] <= 3 and 1 <= loc[1] <= 370 and loc[2] >= 1):
            raise AssertionError(f"{label}: invalid {method} span maxloc")
        values = tuple(
            as_float(value)
            for value in one(
                rf"^SPOLEQA SPAN-VALUES {method}\s+"
                rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
                text,
                f"{label} {method} solver span values",
                re.MULTILINE,
            ).groups()
        )
        if any(not math.isfinite(value) for value in values) or values[2] < 0.0:
            raise AssertionError(f"{label}: invalid {method} span values")
        if values[2] != abs(values[0] - values[1]):
            raise AssertionError(f"{label}: inconsistent {method} solver span")
        spans[method] = values

    return {
        "canonical": canonical,
        "k": k_values,
        "methods": methods,
        "direct": direct,
        "telescope": telescope,
        "global_telescope": global_telescope,
        "spans": spans,
    }


def bind_formal(
    result: dict[str, object], formal_text: str, solver_text: str
) -> None:
    direct_records = re.findall(
        rf"^SPOLEAK DIRECT ERROR/MIN/MAX\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER})\s*$",
        formal_text,
        re.MULTILINE,
    )
    if not direct_records:
        raise AssertionError("formal log has no SPOLEAK direct summary")
    formal_direct = tuple(as_float(value) for value in direct_records[-1])
    if result["direct"]["FLUX_5E7"] != formal_direct:
        raise AssertionError(
            "half-tolerance SP32 audit does not reproduce the formal direct return"
        )

    residual_records = re.findall(
        rf"^>\|LEVEL5-RESIDUAL\s+(\d+)\s+"
        rf"({NUMBER})\s+({NUMBER})\s+({NUMBER}).*?\|>",
        formal_text,
        re.MULTILINE,
    )
    if not residual_records or int(residual_records[-1][0]) != 6:
        raise AssertionError("formal log has no state-six residual")
    formal_rleak = as_float(residual_records[-1][2])
    half_sp_rleak = result["methods"][("FLUX_5E7", "SP32")]["residual"][1]
    if half_sp_rleak != formal_rleak:
        raise AssertionError(
            "half-tolerance SP32 audit does not reproduce formal state-six Rleak"
        )

    formal_k = [
        as_float(value)
        for value in re.findall(rf"^SPOLEAK ITER K\s+({NUMBER})\s*$", formal_text, re.MULTILINE)
    ]
    if not formal_k or result["k"]["FLUX_5E7"] != formal_k[-1]:
        raise AssertionError("half-tolerance audit K does not reproduce formal state six")

    formal_terminal = re.findall(
        rf"FLU2DR-TERM OUTER-GATE=PASS.*?KEFF=\s*({NUMBER})", formal_text
    )
    solver_terminal = re.findall(
        rf"FLU2DR-TERM OUTER-GATE=PASS.*?KEFF=\s*({NUMBER})", solver_text
    )
    if not formal_terminal or len(solver_terminal) != len(SOLVERS):
        raise AssertionError("missing formal/solver terminal eigenvalue records")
    if as_float(formal_terminal[-1]) != as_float(solver_terminal[-1]):
        raise AssertionError("formal and half-tolerance terminal eigenvalues differ")
    for solver, terminal in zip(SOLVERS, solver_terminal):
        expected_k = f32(as_float(terminal))
        if result["k"][solver] != expected_k:
            raise AssertionError(
                f"{solver} audit K does not reproduce its solver terminal eigenvalue"
            )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--formal", type=Path, required=True)
    parser.add_argument("--solver", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--deck", type=Path, required=True)
    parser.add_argument("log_a", type=Path)
    parser.add_argument("log_b", type=Path)
    args = parser.parse_args()

    static_contract(args.source, args.deck)
    formal_text = args.formal.read_text(errors="replace")
    solver_text = args.solver.read_text(errors="replace")
    result_a = validate_log(args.log_a.read_text(errors="replace"), "run A")
    result_b = validate_log(args.log_b.read_text(errors="replace"), "run B")
    if result_a["canonical"] != result_b["canonical"]:
        raise AssertionError(
            "canonical outputs from independent audit processes are not exact"
        )
    bind_formal(result_a, formal_text, solver_text)

    half = result_a["methods"][("FLUX_5E7", "SP32")]
    snap, group, _ = half["maxloc"]
    old, new, delta = half["values"]
    numerator, denominator, quotient_closure = half["integrals"]
    coupling_closure, _ = half["coupling"]
    rc_num, rc_den, rc = half["rc"]
    print(
        "LEVEL5 LEAKAGE ARITHMETIC AUDIT PASS: "
        f"formal max at snapshot={snap}, group={group}; "
        f"Lold={old:.17e}, Lnew={new:.17e}, delta={delta:.17e}, "
        f"N={numerator:.17e}, D={denominator:.17e}, "
        f"N-Lnew*D={quotient_closure:.17e}, "
        f"N-Lold*D={coupling_closure:.17e}, "
        f"full-field RC={rc_num:.17e}/{rc_den:.17e}={rc:.17e}; "
        "canonical outputs exact across two independent processes"
    )


if __name__ == "__main__":
    main()
