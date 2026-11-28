#!/usr/bin/env python3
"""Independent checker for the fixed-rank-one Level-4 refinement.

The production arm/log and complete-flux contracts are supplied as a
content-bound revision-2 implementation input.  This file owns the
revision-2 cases and scientific decision: rank is fixed before the study, so
no rank selection or full-space fallback is performed here.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import csv
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
import re
import sys
from typing import Mapping, Sequence


def _load_core():
    """Load the archived core in evidence runs and the source core in tests."""

    try:
        import refinement_core as module

        return module
    except ModuleNotFoundError:
        path = Path(__file__).resolve().parent.parent / "refinement" / "check_refinement.py"
        spec = importlib.util.spec_from_file_location("refinement_core", path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"cannot load refinement checker core: {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module


core = _load_core()

NGROUP = 370
NREGION = 8
FIXED_RANK = 1
EXPECTED_PARENT_MANIFEST_SHA256 = (
    "5be0ec6eaa4de37cdea6b0f324d96946f22a534267f22aa3f79bb7f672b9f375"
)
EXPECTED_RANK_SCREEN_MANIFEST_SHA256 = (
    "df3a131423e29a03d218eedb5829c24b124e4d944693da750b4fe344285b2e46"
)
EXPECTED_RANK_SCREEN_SELECTION_SHA256 = (
    "43a671790e8a0e824040baa261b4da1c53638610d3a92c47580b5d72b942bb7c"
)
EXPECTED_V1_MANIFEST_SHA256 = (
    "9f1548877a4d4311c0f66afdf527af7248d3b244c3983d9a3592f5c7ef698864"
)

EXPECTED_CASES = (
    core.Case(1, "s3_e0_m20_s8_r1", 3, 1, 20, 8, 2.0e-6),
    core.Case(2, "s3_e1_m20_s8_r1", 3, 1, 20, 8, 1.0e-6),
    core.Case(3, "s3_e2_m20_s8_r1", 3, 1, 20, 8, 5.0e-7),
    core.Case(4, "s3_e2_m10_s8_r1", 3, 1, 10, 8, 5.0e-7),
    core.Case(5, "s3_e2_m40_s8_r1", 3, 1, 40, 8, 5.0e-7),
    core.Case(6, "s3_e2_m40_s4_r1", 3, 1, 40, 4, 5.0e-7),
    core.Case(7, "s3_e2_m40_s12_r1", 3, 1, 40, 12, 5.0e-7),
    core.Case(8, "s5_e2_m40_s12_r1", 5, 1, 40, 12, 5.0e-7),
)


class EvidenceError(core.EvidenceError):
    """Revision-2 evidence is incomplete or malformed."""


@dataclass(frozen=True)
class StrictFailure:
    """A normal Dragon completion that lacks the required strict terminal."""

    case: object
    k: float
    diagnostic: dict[str, object]
    failure_marker_count: int
    log_sha256: str


OUTER_DIAG = re.compile(
    rf"^ FLU2DR-DIAG OUTER IEXTF=[ \t]*(\d+) MAXOUT=[ \t]*(\d+) "
    rf"KEFF=[ \t]*({core.NUMBER}) EEXT=[ \t]*({core.NUMBER}) "
    rf"EPSOUT=[ \t]*({core.NUMBER}) EUNK=[ \t]*({core.NUMBER}) "
    rf"EPSUNK=[ \t]*({core.NUMBER}) EUNK-VALID=(\d+)[ \t]*$",
    re.MULTILINE,
)
INNER_DIAG = re.compile(
    rf"^ FLU2DR-DIAG INNER ITERF=[ \t]*(\d+) MAXINR=[ \t]*(\d+) "
    rf"EINR=[ \t]*({core.NUMBER}) EPSINR=[ \t]*({core.NUMBER}) "
    rf"IGDEB=[ \t]*(\d+) STATE=(\d+) NGRP=[ \t]*(\d+)[ \t]*$",
    re.MULTILINE,
)


def sha256(path: Path) -> str:
    core._require_regular(path)
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_cases(path: Path) -> list[object]:
    text = core._read_canonical_text(path)
    rows = text.splitlines()
    header = "case_no\tid\tnsnapshot\trank\tsplit\tsn\tepsilon"
    if not rows or rows[0] != header:
        raise EvidenceError("cases.tsv has an unexpected header")
    parsed = []
    for line_no, line in enumerate(rows[1:], 2):
        columns = line.split("\t")
        if len(columns) != 7:
            raise EvidenceError(f"cases.tsv line {line_no} has wrong arity")
        case_id = columns[1]
        if not re.fullmatch(r"[a-z][a-z0-9_]*", case_id):
            raise EvidenceError(f"invalid case id on line {line_no}")
        parsed.append(
            core.Case(
                core._canonical_int(columns[0], "case number"),
                case_id,
                core._canonical_int(columns[2], "snapshot count"),
                core._canonical_int(columns[3], "rank"),
                core._canonical_int(columns[4], "split"),
                core._canonical_int(columns[5], "SN order"),
                core._finite_float(columns[6], "axial epsilon"),
            )
        )
    if parsed != list(EXPECTED_CASES):
        raise EvidenceError("cases.tsv differs from the eight frozen rank-one arms")
    return parsed


def _normal_end_positions(text: str) -> list[int]:
    return [
        match.start()
        for match in re.finditer(
            r"^[ \t]*normal end of execution for dragon 5\b",
            text,
            re.MULTILINE | re.IGNORECASE,
        )
    ]


def _printed_relation_possible(
    left_token: str, right_token: str, relation: str, *, right_factor: int = 1
) -> bool:
    """Test a relation against exact decimal output-rounding intervals."""

    left, left_radius = core._printed_decimal_interval(left_token, "left residual")
    right, right_radius = core._printed_decimal_interval(
        right_token, "right residual"
    )
    left_low, left_high = left - left_radius, left + left_radius
    right_low = right_factor * (right - right_radius)
    right_high = right_factor * (right + right_radius)
    if relation == "lt":
        return left_low < right_high
    if relation == "ge":
        return left_high >= right_low
    raise ValueError(f"unsupported relation: {relation}")


def parse_strict_failure_log(path: Path, case: object) -> StrictFailure:
    """Accept only FLU's generic, normally completed MAXOUT failure shape."""

    text = core._read_canonical_text(path)
    records = core.runtime_records(text)
    case_id = case.case_id

    lowered = text.lower()
    if "xabort" in lowered or "kernel error" in lowered:
        raise EvidenceError(f"{case_id} contains an execution failure marker")
    for line in text.splitlines():
        if "warning" in line.lower() and line.strip().lower() != (
            "check for warning in listing"
        ):
            raise EvidenceError(f"{case_id} contains a warning")
    for module in ("SPOLEAK:", "SPOFSRC:", "SPOPROJ:", "SPOCONV:"):
        if re.search(
            rf"^->@BEGIN MODULE : {re.escape(module)}[ \t]*$",
            text,
            re.MULTILINE,
        ):
            raise EvidenceError(f"{case_id} executed a feedback module")

    config, config_pos = core._one_runtime(
        records,
        rf"L4-ARM-CONFIG\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+"
        rf"(\d+)\s+({core.NUMBER})",
        "arm configuration",
    )
    config_values = tuple(int(value) for value in config.groups()[:5])
    if config_values != (
        case.case_no,
        case.nsnapshot,
        case.rank,
        case.split,
        case.sn,
    ) or core._finite_float(config.group(6), "executed epsilon") != case.epsilon:
        raise EvidenceError(f"{case_id} executed configuration differs")
    begin, begin_pos = core._one_runtime(
        records, r"L4-ARM-BEGIN\s+(\d+)", "arm begin marker"
    )
    end, end_pos = core._one_runtime(
        records, r"L4-ARM-END\s+(\d+)", "arm end marker"
    )
    complete, complete_pos = core._one_runtime(
        records, r"L4-ARM-COMPLETE\s+(\d+)", "arm completion marker"
    )
    if tuple(int(match.group(1)) for match in (begin, end, complete)) != (
        case.case_no,
        case.case_no,
        case.case_no,
    ):
        raise EvidenceError(f"{case_id} has mismatched arm markers")

    flu_begins = list(
        re.finditer(r"^->@BEGIN MODULE : FLU:[ \t]*$", text, re.MULTILINE)
    )
    flu_ends = list(
        re.finditer(r"^->@END MODULE   : FLU:[ \t]*$", text, re.MULTILINE)
    )
    outer_term = list(core.OUTER_TERMINAL.finditer(text))
    inner_term = list(core.INNER_TERMINAL.finditer(text))
    outer_diag = list(OUTER_DIAG.finditer(text))
    inner_diag = list(INNER_DIAG.finditer(text))
    if tuple(
        map(
            len,
            (flu_begins, flu_ends, outer_term, inner_term, outer_diag, inner_diag),
        )
    ) != (1, 1, 0, 0, 1, 1):
        raise EvidenceError(f"{case_id} is not one strict-terminal failure")

    failure_markers = list(
        re.finditer(
            r"^[ \t]*\*\*\* FLU2DR:[ \t]*CONVERGENCE NOT REACHED \*\*\*[ \t]*$",
            text,
            re.MULTILINE | re.IGNORECASE,
        )
    )
    broad_failure_count = len(
        re.findall(
            r"FLU2DR:[ \t]*CONVERGENCE NOT REACHED", text, re.IGNORECASE
        )
    )
    if len(failure_markers) != 3 or broad_failure_count != 3:
        raise EvidenceError(f"{case_id} has the wrong FLU failure marker count")
    if len(re.findall(r"FLU2DR-DIAG", text, re.IGNORECASE)) != 2:
        raise EvidenceError(f"{case_id} has an extra FLU diagnostic")
    if re.search(r"FLU2DR-TERM", text, re.IGNORECASE):
        raise EvidenceError(f"{case_id} contains a FLU terminal record")

    out = outer_diag[0].groups()
    inn = inner_diag[0].groups()
    iextf, maxout = int(out[0]), int(out[1])
    k = core._finite_float(out[2], "diagnostic k")
    eext, epsout, eunk, epsunk = (
        core._finite_float(value, "outer diagnostic value") for value in out[3:7]
    )
    eunk_valid = int(out[7])
    iterf, maxinr = int(inn[0]), int(inn[1])
    einr, epsinr = (
        core._finite_float(value, "inner diagnostic value") for value in inn[2:4]
    )
    igdeb, state, groups = map(int, inn[4:7])
    expected_eps = core._as_f32(case.epsilon)
    if (
        k <= 0.0
        or min(eext, eunk, einr, epsout, epsunk, epsinr) < 0.0
        or iextf != maxout
        or maxout != 500
        or maxinr != 740
        or not 1 <= iterf <= maxinr
        or groups != NGROUP
        or eunk_valid not in (0, 1)
        or state not in (1, 2, 3)
        or not 1 <= igdeb <= NGROUP + 1
        or any(
            core._as_f32(value) != expected_eps
            for value in (epsout, epsunk, epsinr)
        )
    ):
        raise EvidenceError(f"{case_id} has an invalid FLU failure diagnostic")

    eext_lt_possible = _printed_relation_possible(out[3], out[4], "lt")
    eext_ge_possible = _printed_relation_possible(out[3], out[4], "ge")
    if (eunk_valid == 1 and not eext_lt_possible) or (
        eunk_valid == 0 and not eext_ge_possible
    ):
        raise EvidenceError(f"{case_id} has an inconsistent outer-flux diagnostic")
    if eunk_valid == 0 and eunk != 0.0:
        raise EvidenceError(f"{case_id} has an unevaluated nonzero outer residual")
    einr_lt_possible = _printed_relation_possible(inn[2], inn[3], "lt")
    einr_ge_possible = _printed_relation_possible(inn[2], inn[3], "ge")
    einr_lt_ten_possible = _printed_relation_possible(
        inn[2], inn[3], "lt", right_factor=10
    )
    einr_ge_ten_possible = _printed_relation_possible(
        inn[2], inn[3], "ge", right_factor=10
    )
    if state == 1:
        inner_state_valid = einr_lt_possible and igdeb == NGROUP + 1
    elif state == 2:
        inner_state_valid = (
            1 < igdeb <= NGROUP and einr_ge_possible and einr_lt_ten_possible
        )
    else:
        inner_state_valid = (
            iterf == maxinr
            and 1 <= igdeb <= NGROUP
            and einr_ge_possible
            and (igdeb == 1 or einr_ge_ten_possible)
        )
    if not inner_state_valid:
        raise EvidenceError(f"{case_id} has an inconsistent inner-state diagnostic")

    eunk_ge_possible = _printed_relation_possible(out[5], out[6], "ge")
    if eunk_valid == 1 and state == 1 and not eunk_ge_possible:
        raise EvidenceError(f"{case_id} diagnostic satisfies the strict FLU gate")

    normal_ends = _normal_end_positions(text)
    if len(normal_ends) != 1 or not (
        config_pos
        < begin_pos
        < flu_begins[0].start()
        < outer_diag[0].start()
        < inner_diag[0].start()
        < failure_markers[0].start()
        < failure_markers[1].start()
        < failure_markers[2].start()
        < flu_ends[0].end()
        < end_pos
        < complete_pos
        < normal_ends[0]
    ):
        raise EvidenceError(f"{case_id} strict failure is truncated or misordered")

    diagnostic: dict[str, object] = {
        "EEXT": eext,
        "EINR": einr,
        "EPSINR": epsinr,
        "EPSOUT": epsout,
        "EPSUNK": epsunk,
        "EUNK": eunk,
        "EUNK_VALID": eunk_valid,
        "IEXTF": iextf,
        "IGDEB": igdeb,
        "ITERF": iterf,
        "KEFF": k,
        "MAXINR": maxinr,
        "MAXOUT": maxout,
        "NGRP": groups,
        "STATE": state,
        "strict_predicates": {
            "EEXT_LT_EPSOUT_PRINTED_CENTER": eext < epsout,
            "EUNK_VALID": eunk_valid == 1,
            "EUNK_LT_EPSUNK_PRINTED_CENTER": eunk < epsunk,
            "EINR_LT_EPSINR_PRINTED_CENTER": einr < epsinr,
            "STATE_STRICT": state == 1,
            "IGDEB_COMPLETE": igdeb == NGROUP + 1,
        },
        "print_intervals": {
            "EEXT_RELATION_COMPATIBLE": True,
            "EINR_STATE_COMPATIBLE": inner_state_valid,
            "FAILURE_GATE_COMPATIBLE": (
                eunk_valid == 0 or state != 1 or eunk_ge_possible
            ),
        },
        "strict_inner_terminal_records": 0,
        "strict_outer_terminal_records": 0,
    }
    return StrictFailure(case, k, diagnostic, len(failure_markers), sha256(path))


def classify_arm_log(
    path: Path, case: object
) -> tuple[str, object | None, StrictFailure | None]:
    """Classify one complete arm as strict PASS or scientific strict FAIL."""

    try:
        arm = core.parse_arm_log(path, case)
    except core.EvidenceError as strict_error:
        try:
            failure = parse_strict_failure_log(path, case)
        except (EvidenceError, core.EvidenceError) as failure_error:
            raise EvidenceError(
                f"{case.case_id} is neither a valid strict pass "
                f"({strict_error}) nor a valid strict failure ({failure_error})"
            ) from failure_error
        return "FAIL", None, failure
    return "PASS", arm, None


def verify_bindings(study_dir: Path) -> None:
    """Bind the frozen protocol, rank screen, Level-3 parent and failed v1."""

    inputs = study_dir / "inputs"
    required_hashes = {
        inputs / "parent" / "artifact_manifest.sha256": EXPECTED_PARENT_MANIFEST_SHA256,
        inputs / "rank_screen" / "artifact_manifest.sha256": (
            EXPECTED_RANK_SCREEN_MANIFEST_SHA256
        ),
        inputs / "rank_screen" / "selection.log": EXPECTED_RANK_SCREEN_SELECTION_SHA256,
        inputs / "v1" / "artifact_manifest.sha256": EXPECTED_V1_MANIFEST_SHA256,
    }
    for path, expected in required_hashes.items():
        if sha256(path) != expected:
            raise EvidenceError(f"frozen parent binding differs: {path}")

    selection = core._read_canonical_text(inputs / "rank_screen" / "selection.log")
    if not selection.startswith(
        "LEVEL3 RANK SCREEN PASS: largest admissible rank=1; admissible=[1];"
    ):
        raise EvidenceError("frozen rank screen does not select only rank one")
    unresolved_path = inputs / "v1" / "unresolved_summary.json"
    unresolved = json.loads(core._read_canonical_text(unresolved_path))
    if (
        unresolved.get("scientific_status") != "UNRESOLVED"
        or unresolved.get("full_protocol_complete") is not False
        or unresolved.get("selected_rank") is not None
    ):
        raise EvidenceError("revision-1 binding is not the sealed unresolved attempt")

    protocol_manifest = core._read_canonical_text(inputs / "protocol.sha256")
    entries: dict[str, str] = {}
    for line in protocol_manifest.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (protocol\.md|cases\.tsv)", line)
        if match is None or match.group(2) in entries:
            raise EvidenceError("protocol.sha256 has an invalid entry")
        entries[match.group(2)] = match.group(1)
    if set(entries) != {"protocol.md", "cases.tsv"}:
        raise EvidenceError("protocol.sha256 must bind protocol.md and cases.tsv")
    for name, expected in entries.items():
        if sha256(inputs / name) != expected:
            raise EvidenceError(f"frozen protocol input differs: {name}")
    root_cases = study_dir / "cases.tsv"
    core._require_regular(root_cases)
    if root_cases.read_bytes() != (inputs / "cases.tsv").read_bytes():
        raise EvidenceError("executed root cases.tsv differs bytewise from frozen input")


def read_basis1(path: Path) -> dict[int, tuple[tuple[float, ...], tuple[float, ...]]]:
    rows = core._read_locked_rows(path, "group\tregion\tvolume\tb1")
    if len(rows) != NGROUP * NREGION:
        raise EvidenceError("basis.tsv has the wrong row count")
    result: dict[int, tuple[tuple[float, ...], tuple[float, ...]]] = {}
    common_volumes: tuple[float, ...] | None = None
    row_index = 0
    for group in range(1, NGROUP + 1):
        volumes: list[float] = []
        mode: list[float] = []
        for region in range(1, NREGION + 1):
            row = rows[row_index]
            row_index += 1
            if (
                core._canonical_int(row[0], "basis group") != group
                or core._canonical_int(row[1], "basis region") != region
            ):
                raise EvidenceError("basis.tsv has a missing, duplicate, or reordered row")
            volume = core._f32(row[2].strip(), "basis volume")
            value = core._f32(row[3].strip(), "rank-one basis value")
            if volume <= 0.0 or not math.isfinite(value):
                raise EvidenceError("basis.tsv has an invalid value")
            volumes.append(volume)
            mode.append(value)
        volume_tuple = tuple(volumes)
        if common_volumes is None:
            common_volumes = volume_tuple
        elif volume_tuple != common_volumes:
            raise EvidenceError("basis volumes vary by energy group")
        result[group] = (volume_tuple, tuple(mode))
    return result


def _fraction(value: float) -> Fraction:
    return Fraction.from_float(value)


def heldout_projection1(
    basis: Mapping[int, tuple[tuple[float, ...], tuple[float, ...]]],
    heldout: Mapping[tuple[int, int], tuple[float, ...]],
) -> tuple[float, dict[str, float]]:
    """Evaluate the unique W projector on the archived REAL32 rank-one space."""

    maximum_sq = Fraction(0)
    details: dict[str, float] = {}
    for snapshot in (2, 4):
        for group in range(1, NGROUP + 1):
            volumes_raw, mode_raw = basis[group]
            phi_raw = heldout[(snapshot, group)]
            volumes = [_fraction(value) for value in volumes_raw]
            mode = [_fraction(value) for value in mode_raw]
            phi = [_fraction(value) for value in phi_raw]
            gram = sum(v * b * b for v, b in zip(volumes, mode))
            rhs = sum(v * b * p for v, b, p in zip(volumes, mode, phi))
            norm = sum(v * p * p for v, p in zip(volumes, phi))
            if gram <= 0 or norm <= 0:
                raise EvidenceError("rank-one projector has a nonpositive norm")
            captured = rhs * rhs / gram
            residual_sq = norm - captured
            if residual_sq < 0 or captured + residual_sq != norm:
                raise EvidenceError("rank-one Pythagorean projector closure failed")
            relative_sq = residual_sq / norm
            maximum_sq = max(maximum_sq, relative_sq)
            details[f"snapshot{snapshot}_group{group}"] = math.sqrt(float(relative_sq))
    return math.sqrt(float(maximum_sq)), details


def decide_status(
    all_arms_pass: bool,
    contractions: Mapping[str, Mapping[str, bool]],
    snapshot_pass: bool,
) -> str:
    numerical_pass = all(all(component.values()) for component in contractions.values())
    if all_arms_pass and numerical_pass and snapshot_pass:
        return "QUALIFIED-R1"
    return "UNRESOLVED"


def _distance_pass(distance: object, envelope: object) -> dict[str, bool]:
    return {
        name: getattr(distance, name) <= getattr(envelope, name)
        for name in ("drho", "dphi", "df")
    }


def _summary_json_text(summary: Mapping[str, object]) -> str:
    return json.dumps(summary, sort_keys=True, indent=2, allow_nan=False) + "\n"


def _summary_tsv_text(summary: Mapping[str, object]) -> str:
    rows: list[tuple[str, str, str, str, str, str, str]] = []
    comparisons = summary["comparisons"]
    if isinstance(comparisons, dict):
        for name, value in comparisons.items():
            if not isinstance(value, dict):
                raise EvidenceError("summary comparison has an invalid shape")
            rows.append(
                (
                    "comparison",
                    name,
                    f"{value['drho']:.17e}",
                    f"{value['dphi']:.17e}",
                    f"{value['df']:.17e}",
                    "",
                    "",
                )
            )
    envelope = summary["envelope"]
    if isinstance(envelope, dict):
        rows.append(
            (
                "envelope",
                "resolution",
                f"{envelope['drho']:.17e}",
                f"{envelope['dphi']:.17e}",
                f"{envelope['df']:.17e}",
                "",
                str(summary["numerical_contraction_pass"]).lower(),
            )
        )
    heldout = summary["heldout"]
    if isinstance(heldout, dict):
        rows.append(
            (
                "heldout",
                "H1",
                "",
                "",
                "",
                f"{heldout['H1']:.17e}",
                "diagnostic",
            )
        )
    per_arm = summary["per_arm"]
    if not isinstance(per_arm, dict):
        raise EvidenceError("summary per-arm data has an invalid shape")
    for case_id, value in per_arm.items():
        if not isinstance(value, dict):
            raise EvidenceError("summary arm has an invalid shape")
        rows.append(
            (
                "arm",
                case_id,
                "",
                "",
                "",
                f"{value['k']:.17e}",
                str(value["passed"]).lower(),
            )
        )
    failure_arm = summary.get("absorbing_failure_arm")
    if failure_arm is not None:
        rows.append(("failure", str(failure_arm), "", "", "", "", "false"))
    rows.append(("status", str(summary["status"]), "", "", "", "1", ""))
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
    writer.writerow(("section", "name", "drho", "dphi", "df", "value", "passed"))
    writer.writerows(rows)
    return stream.getvalue()


def _persist_or_verify_summaries(
    study_dir: Path, summary: dict[str, object], *, verify_only: bool
) -> None:
    expected = {
        "summary.json": _summary_json_text(summary).encode("utf-8"),
        "summary.tsv": _summary_tsv_text(summary).encode("utf-8"),
    }
    for name, payload in expected.items():
        path = study_dir / name
        if verify_only:
            core._require_regular(path)
            if path.read_bytes() != payload:
                raise EvidenceError(f"sealed summary differs: {name}")
        else:
            if path.exists() or path.is_symlink():
                raise EvidenceError(f"refusing to overwrite an existing summary: {name}")
            path.write_bytes(payload)


def _require_arm_products(study_dir: Path, case: object) -> object:
    arm_dir = study_dir / "arms" / case.case_id
    if arm_dir.is_symlink() or not arm_dir.is_dir():
        raise EvidenceError(f"arm directory is absent: {case.case_id}")
    for name in ("input.x2m", "arm.log", "arm.err", "flux.xsm", "system.xsm", "track.xsm", "raw.log", "raw.err"):
        core._require_regular(arm_dir / name)
    for name in ("input.x2m", "arm.log", "flux.xsm", "system.xsm", "track.xsm"):
        if (arm_dir / name).stat().st_size == 0:
            raise EvidenceError(f"{case.case_id} has an empty arm product: {name}")
    if (arm_dir / "arm.err").stat().st_size:
        raise EvidenceError(f"{case.case_id} wrote Dragon stderr")
    if (arm_dir / "raw.err").stat().st_size:
        raise EvidenceError(f"{case.case_id} raw reader wrote stderr")
    return core.read_flux_tsv(study_dir / "raw" / f"{case.case_id}.tsv", case)


def _discover_started_prefix(study_dir: Path, cases: Sequence[object]) -> list[object]:
    arms_dir = study_dir / "arms"
    raw_dir = study_dir / "raw"
    for directory in (arms_dir, raw_dir):
        if directory.is_symlink() or not directory.is_dir():
            raise EvidenceError(f"required evidence directory is absent: {directory}")

    entries = list(arms_dir.iterdir())
    if any(entry.is_symlink() or not entry.is_dir() for entry in entries):
        raise EvidenceError("arms contains a non-directory or symlink entry")
    expected_ids = [case.case_id for case in cases]
    actual_ids = {entry.name for entry in entries}
    if not actual_ids <= set(expected_ids):
        raise EvidenceError("arms contains an undeclared case")
    started: list[object] = []
    gap = False
    for case in cases:
        present = case.case_id in actual_ids
        if present and gap:
            raise EvidenceError("started arms are not an ordered prefix")
        if present:
            started.append(case)
        else:
            gap = True
    if not started:
        raise EvidenceError("no declared arm was completed")

    raw_entries = list(raw_dir.iterdir())
    if any(entry.is_symlink() or not entry.is_file() for entry in raw_entries):
        raise EvidenceError("raw contains a non-file or symlink entry")
    actual_raw = {entry.name for entry in raw_entries}
    started_raw = {f"{case.case_id}.tsv" for case in started}
    unstarted_raw = {f"{case.case_id}.tsv" for case in cases[len(started) :]}
    if not started_raw <= actual_raw or actual_raw & unstarted_raw:
        raise EvidenceError("raw arm tables do not match the started prefix")
    allowed_auxiliary = {
        "basis.tsv",
        "heldout.tsv",
        "heldout_reader.log",
        "heldout_reader.err",
    }
    if not actual_raw <= started_raw | allowed_auxiliary:
        raise EvidenceError("raw contains an undeclared product")
    return started


def _pass_arm_summary(arm: object, positivity: bool) -> dict[str, object]:
    return {
        "terminal": "PASS",
        "k": arm.k,
        "global_balance": arm.global_balance,
        "full_group_diagnostic": arm.full_group_diagnostic,
        "modal_balance": arm.modal_balance,
        "radial_balance": arm.radial_balance,
        "phi_min": arm.phi_min,
        "phi_ratio": arm.phi_ratio,
        "nonpositive": arm.nonpositive,
        "actual_rank": [arm.actual_rank_min, arm.actual_rank_max],
        "actual_snapshot_count": arm.actual_snapshot_count,
        "fission_fractions": list(arm.fission_fractions),
        "equation_pass": arm.equation_pass,
        "raw_positivity_pass": positivity,
        "passed": arm.equation_pass and positivity,
    }


def _partial_summary(
    cases: Sequence[object],
    arms: Mapping[str, object],
    raw_positivity: Mapping[str, bool],
    failure: StrictFailure,
) -> dict[str, object]:
    per_arm = {
        case_id: _pass_arm_summary(arm, raw_positivity[case_id])
        for case_id, arm in arms.items()
    }
    per_arm[failure.case.case_id] = {
        "terminal": "FAIL",
        "k": failure.k,
        "diagnostic": failure.diagnostic,
        "failure_marker_count": failure.failure_marker_count,
        "log_sha256": failure.log_sha256,
        "equation_pass": "NOT_EVALUATED",
        "raw_positivity_pass": "NOT_EVALUATED",
        "passed": False,
    }
    completed = len(arms) + 1
    arm_status = {
        case.case_id: (
            "PASS"
            if case.case_id in arms
            else "FAIL"
            if case.case_id == failure.case.case_id
            else "NOT_STARTED"
        )
        for case in cases
    }
    return {
        "format": "spot-level4-rank1-refinement-v2",
        "protocol_revision": 2,
        "status": "UNRESOLVED",
        "status_basis": "STRICT_FLU_TERMINAL_FAILURE_IS_ABSORBING",
        "fixed_rank": FIXED_RANK,
        "rank_selection_performed": False,
        "full_space_fallback": False,
        "arm_count": len(cases),
        "declared_arms": len(cases),
        "started_arms": completed,
        "execution_status": "PARTIAL",
        "full_protocol_complete": False,
        "full_matrix_complete": False,
        "execution_complete_arms": completed,
        "strict_terminal_pass_arms": len(arms),
        "strict_terminal_fail_arms": 1,
        "not_started_arms": len(cases) - completed,
        "remaining_arms_could_change_status": False,
        "absorbing_failure_arm": failure.case.case_id,
        "conclusion_decided_at_case": failure.case.case_no,
        "all_arms_pass": False,
        "arm_status": arm_status,
        "per_arm": per_arm,
        "comparisons": "NOT_EVALUATED",
        "envelope": "NOT_EVALUATED",
        "contractions": "NOT_EVALUATED",
        "numerical_contraction_pass": "NOT_EVALUATED",
        "snapshot": "NOT_EVALUATED",
        "heldout": "NOT_EVALUATED",
    }


def _full_summary(
    study_dir: Path,
    cases: Sequence[object],
    arms: Mapping[str, object],
    fields: Mapping[str, object],
    raw_positivity: Mapping[str, bool],
) -> dict[str, object]:
    pairs = {
        "solver_coarse": ("s3_e0_m20_s8_r1", "s3_e1_m20_s8_r1"),
        "solver_fine": ("s3_e1_m20_s8_r1", "s3_e2_m20_s8_r1"),
        "mesh_coarse": ("s3_e2_m10_s8_r1", "s3_e2_m20_s8_r1"),
        "mesh_fine": ("s3_e2_m20_s8_r1", "s3_e2_m40_s8_r1"),
        "angle_coarse": ("s3_e2_m40_s4_r1", "s3_e2_m40_s8_r1"),
        "angle_fine": ("s3_e2_m40_s8_r1", "s3_e2_m40_s12_r1"),
        "snapshot_s3_to_s5": ("s3_e2_m40_s12_r1", "s5_e2_m40_s12_r1"),
    }
    distances = {
        name: core.compare(left, right, arms, fields)
        for name, (left, right) in pairs.items()
    }
    envelope = distances["solver_fine"].add(distances["mesh_fine"]).add(
        distances["angle_fine"]
    )
    contractions = {
        axis: {
            component: getattr(distances[f"{axis}_fine"], component)
            <= getattr(distances[f"{axis}_coarse"], component)
            for component in ("drho", "dphi", "df")
        }
        for axis in ("solver", "mesh", "angle")
    }
    numerical_pass = all(all(value.values()) for value in contractions.values())
    snapshot_components = _distance_pass(distances["snapshot_s3_to_s5"], envelope)
    snapshot_pass = all(snapshot_components.values())

    basis = read_basis1(study_dir / "raw" / "basis.tsv")
    heldout = core.read_heldout(study_dir / "raw" / "heldout.tsv")
    heldout_h1, heldout_values = heldout_projection1(basis, heldout)
    all_arms_pass = all(
        arm.equation_pass and raw_positivity[case_id]
        for case_id, arm in arms.items()
    )
    status = decide_status(all_arms_pass, contractions, snapshot_pass)
    return {
        "format": "spot-level4-rank1-refinement-v2",
        "protocol_revision": 2,
        "status": status,
        "status_basis": "COMPLETE_PREDECLARED_MATRIX",
        "fixed_rank": FIXED_RANK,
        "rank_selection_performed": False,
        "full_space_fallback": False,
        "arm_count": len(cases),
        "declared_arms": len(cases),
        "started_arms": len(cases),
        "execution_status": "COMPLETE",
        "full_protocol_complete": True,
        "full_matrix_complete": True,
        "execution_complete_arms": len(cases),
        "strict_terminal_pass_arms": len(cases),
        "strict_terminal_fail_arms": 0,
        "not_started_arms": 0,
        "remaining_arms_could_change_status": False,
        "absorbing_failure_arm": None,
        "conclusion_decided_at_case": len(cases),
        "all_arms_pass": all_arms_pass,
        "arm_status": {case.case_id: "PASS" for case in cases},
        "per_arm": {
            case_id: _pass_arm_summary(arm, raw_positivity[case_id])
            for case_id, arm in arms.items()
        },
        "comparisons": {name: value.as_dict() for name, value in distances.items()},
        "envelope": envelope.as_dict(),
        "contractions": contractions,
        "numerical_contraction_pass": numerical_pass,
        "snapshot": {
            "component_pass": snapshot_components,
            "pass": snapshot_pass,
        },
        "heldout": {
            "role": "diagnostic-only-no-empirical-cutoff",
            "H1": heldout_h1,
            "values": heldout_values,
        },
    }


def check_study(study_dir: Path, *, verify_only: bool = False) -> dict[str, object]:
    study_dir = study_dir.resolve()
    if not study_dir.is_dir():
        raise EvidenceError(f"study directory is absent: {study_dir}")
    core.reject_external_paths(study_dir)
    verify_bindings(study_dir)
    cases = read_cases(study_dir / "cases.tsv")

    started = _discover_started_prefix(study_dir, cases)
    arms: dict[str, object] = {}
    fields: dict[str, object] = {}
    raw_positivity: dict[str, bool] = {}
    failure: StrictFailure | None = None
    for index, case in enumerate(started):
        field = _require_arm_products(study_dir, case)
        outcome, arm, failed = classify_arm_log(
            study_dir / "arms" / case.case_id / "arm.log", case
        )
        fields[case.case_id] = field
        if outcome == "FAIL":
            if index != len(started) - 1 or failed is None:
                raise EvidenceError("an arm was started after an absorbing failure")
            failure = failed
            continue
        if arm is None:
            raise EvidenceError(f"{case.case_id} has no parsed strict-pass result")
        arms[case.case_id] = arm
        raw_positivity[case.case_id] = core.validate_raw_against_log(field, arm)

    auxiliary = {
        path.name
        for path in (study_dir / "raw").iterdir()
        if not path.name.endswith(".tsv")
        or path.name in {"basis.tsv", "heldout.tsv"}
    }
    expected_auxiliary = {
        "basis.tsv",
        "heldout.tsv",
        "heldout_reader.log",
        "heldout_reader.err",
    }
    if failure is not None:
        if auxiliary:
            raise EvidenceError("partial failure evidence contains held-out products")
        summary = _partial_summary(cases, arms, raw_positivity, failure)
    else:
        if len(started) != len(cases):
            raise EvidenceError("a strict-pass prefix is incomplete")
        if auxiliary != expected_auxiliary:
            raise EvidenceError("complete evidence lacks the exact held-out product set")
        if (study_dir / "raw" / "heldout_reader.err").stat().st_size:
            raise EvidenceError("held-out reader wrote stderr")
        summary = _full_summary(study_dir, cases, arms, fields, raw_positivity)
    _persist_or_verify_summaries(study_dir, summary, verify_only=verify_only)
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    try:
        if len(arguments) == 1:
            summary = check_study(Path(arguments[0]))
        elif len(arguments) == 2 and arguments[0] == "--verify-only":
            summary = check_study(Path(arguments[1]), verify_only=True)
        elif len(arguments) == 4 and arguments[0] == "--classify-arm":
            cases = read_cases(Path(arguments[1]))
            matching = [case for case in cases if case.case_id == arguments[2]]
            if len(matching) != 1:
                raise EvidenceError("requested arm id is not declared exactly once")
            outcome, _, _ = classify_arm_log(Path(arguments[3]), matching[0])
            print(outcome)
            return 0
        else:
            raise SystemExit(
                "usage: check_rank1_refinement.py STUDY_DIR | "
                "--verify-only STUDY_DIR | "
                "--classify-arm CASES_TSV CASE_ID ARM_LOG"
            )
    except (EvidenceError, core.EvidenceError) as exc:
        print(f"LEVEL4 RANK1 REFINEMENT EVIDENCE INVALID: {exc}", file=sys.stderr)
        return 2
    print(f"LEVEL4 RANK1 REFINEMENT STATUS: {summary['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
