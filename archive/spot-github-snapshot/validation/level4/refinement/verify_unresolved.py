#!/usr/bin/env python3
"""Verify and summarize the frozen partial Level-4 refinement attempt.

This is a failure-witness verifier, not the complete refinement checker.  It
accepts only the observed absorbing-failure shape: cases 1--2 completed with
strict FLU terminals, case 3 completed without a strict terminal, case 4 was
truncated at its FLU invocation, and cases 5--11 were not started.  It never runs a
solver and never writes into the supplied evidence directory.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys
from typing import Mapping, Sequence


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
NGROUP = 370
EXPECTED_PROTOCOL_SHA256 = (
    "1eb7a7f5632eb77011195746496af93f07bd7b91eccf26eb1f3e461fc427ab53"
)
EXPECTED_CASES_SHA256 = (
    "e57547860db5537c6af7828643bf9ac0a6f6770101104c0e3f2e47c98610db25"
)
EXPECTED_SEED_SHA256 = {
    "snapshot3.xsm": (
        "25befecc4f9a500ffd549e11b9d24ec1ab97473bf4e4bd3f9fe164e594673bae"
    ),
    "snapshot5.xsm": (
        "33b18c03484e3d7834253ab537d518c99829da697996ab452726d3ad47851ca9"
    ),
}
SEED_CHECK_LINE = (
    "LEVEL4 REFINEMENT SEED PASS: five fresh snapshots; "
    "S3=650/750/850 C; held-out=700/800 C\n"
)


class EvidenceError(RuntimeError):
    """The directory is not the frozen unresolved partial attempt."""


@dataclass(frozen=True)
class Case:
    case_no: int
    case_id: str
    nsnapshot: int
    rank: int
    split: int
    sn: int
    epsilon: float


EXPECTED_CASES = (
    Case(1, "s3_e0_m20_s8_r3", 3, 3, 20, 8, 5.0e-7),
    Case(2, "s3_e1_m20_s8_r3", 3, 3, 20, 8, 2.5e-7),
    Case(3, "s3_e2_m20_s8_r3", 3, 3, 20, 8, 1.25e-7),
    Case(4, "s3_e2_m10_s8_r3", 3, 3, 10, 8, 1.25e-7),
    Case(5, "s3_e2_m40_s8_r3", 3, 3, 40, 8, 1.25e-7),
    Case(6, "s3_e2_m40_s4_r3", 3, 3, 40, 4, 1.25e-7),
    Case(7, "s3_e2_m40_s12_r3", 3, 3, 40, 12, 1.25e-7),
    Case(8, "s3_e2_m40_s12_r1", 3, 1, 40, 12, 1.25e-7),
    Case(9, "s3_e2_m40_s12_r2", 3, 2, 40, 12, 1.25e-7),
    Case(10, "s5_e2_m40_s12_r3", 5, 3, 40, 12, 1.25e-7),
    Case(11, "s5_e2_m40_s12_r5", 5, 5, 40, 12, 1.25e-7),
)


@dataclass(frozen=True)
class SealContract:
    protocol_sha256: str
    cases_sha256: str
    seed_sha256: Mapping[str, str]


DEFAULT_CONTRACT = SealContract(
    EXPECTED_PROTOCOL_SHA256, EXPECTED_CASES_SHA256, EXPECTED_SEED_SHA256
)


OUTER_TERMINAL = re.compile(
    rf"^ FLU2DR-TERM OUTER-GATE=PASS IEXTF=\s*(\d+) "
    rf"MAXOUT=\s*(\d+) KEFF=\s*({NUMBER}) EEXT=\s*({NUMBER}) "
    rf"EPSOUT=\s*({NUMBER}) EUNK=\s*({NUMBER}) "
    rf"EPSUNK=\s*({NUMBER}) EUNK-VALID=(\d+)\s*$",
    re.MULTILINE,
)
INNER_TERMINAL = re.compile(
    rf"^ FLU2DR-TERM INNER-TERMINAL ITERF=\s*(\d+) "
    rf"MAXINR=\s*(\d+) EINR=\s*({NUMBER}) "
    rf"EPSINR=\s*({NUMBER}) IGDEB=\s*(\d+) "
    rf"STATE=(\d+) NGRP=\s*(\d+)\s*$",
    re.MULTILINE,
)
OUTER_DIAG = re.compile(
    rf"^ FLU2DR-DIAG OUTER IEXTF=\s*(\d+) MAXOUT=\s*(\d+) "
    rf"KEFF=\s*({NUMBER}) EEXT=\s*({NUMBER}) EPSOUT=\s*({NUMBER}) "
    rf"EUNK=\s*({NUMBER}) EPSUNK=\s*({NUMBER}) EUNK-VALID=(\d+)\s*$",
    re.MULTILINE,
)
INNER_DIAG = re.compile(
    rf"^ FLU2DR-DIAG INNER ITERF=\s*(\d+) MAXINR=\s*(\d+) "
    rf"EINR=\s*({NUMBER}) EPSINR=\s*({NUMBER}) IGDEB=\s*(\d+) "
    rf"STATE=(\d+) NGRP=\s*(\d+)\s*$",
    re.MULTILINE,
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _require_regular(path: Path, *, nonempty: bool = False) -> None:
    if path.is_symlink() or not path.is_file():
        raise EvidenceError(f"required regular file is absent: {path}")
    if nonempty and path.stat().st_size == 0:
        raise EvidenceError(f"required file is empty: {path}")


def _canonical_text(path: Path) -> str:
    _require_regular(path, nonempty=True)
    data = path.read_bytes()
    if data[-1:] != b"\n" or b"\r" in data or b"\x00" in data:
        raise EvidenceError(f"non-canonical text file: {path}")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise EvidenceError(f"non-UTF-8 text file: {path}") from exc


def _float(token: str, description: str) -> float:
    try:
        value = float(token.replace("D", "E").replace("d", "e"))
    except ValueError as exc:
        raise EvidenceError(f"invalid {description}: {token!r}") from exc
    if not math.isfinite(value):
        raise EvidenceError(f"non-finite {description}")
    return value


def _f32(value: float) -> float:
    return struct.unpack("f", struct.pack("f", value))[0]


def _parse_manifest(path: Path) -> list[tuple[str, str]]:
    text = _canonical_text(path)
    entries: list[tuple[str, str]] = []
    seen: set[str] = set()
    for line_no, line in enumerate(text.splitlines(), 1):
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match:
            raise EvidenceError(f"malformed manifest line {line_no}: {path}")
        digest, name = match.groups()
        if name in seen:
            raise EvidenceError(f"duplicate manifest path: {name}")
        seen.add(name)
        entries.append((digest, name))
    return entries


def _resolve_manifest_name(base: Path, name: str, description: str) -> Path:
    candidate = Path(name)
    if candidate.is_absolute():
        return candidate
    if ".." in candidate.parts:
        raise EvidenceError(f"parent traversal in {description}: {name}")
    return base / candidate


def _verify_manifest(
    path: Path,
    base: Path,
    description: str,
    *,
    allow_target_symlink: bool = False,
) -> set[str]:
    names: set[str] = set()
    for expected, name in _parse_manifest(path):
        target = _resolve_manifest_name(base, name, description)
        if allow_target_symlink:
            if not target.is_file() or target.stat().st_size == 0:
                raise EvidenceError(f"required external input is absent: {target}")
        else:
            _require_regular(target, nonempty=True)
        actual = _sha256(target)
        if actual != expected:
            raise EvidenceError(
                f"{description} hash mismatch for {name}: {actual} != {expected}"
            )
        names.add(name)
    return names


def _read_cases(path: Path) -> list[Case]:
    rows = _canonical_text(path).splitlines()
    if not rows or rows[0] != "case_no\tid\tnsnapshot\trank\tsplit\tsn\tepsilon":
        raise EvidenceError("cases.tsv has an unexpected header")
    parsed: list[Case] = []
    for line in rows[1:]:
        columns = line.split("\t")
        if len(columns) != 7:
            raise EvidenceError("cases.tsv has a row with the wrong arity")
        try:
            parsed.append(
                Case(
                    int(columns[0]),
                    columns[1],
                    int(columns[2]),
                    int(columns[3]),
                    int(columns[4]),
                    int(columns[5]),
                    _float(columns[6], "case epsilon"),
                )
            )
        except ValueError as exc:
            raise EvidenceError("cases.tsv contains a non-integer field") from exc
    if parsed != list(EXPECTED_CASES):
        raise EvidenceError("cases.tsv differs from the eleven frozen arms")
    return parsed


def _runtime_payloads(text: str) -> list[tuple[str, int]]:
    found: list[tuple[str, int]] = []
    for match in re.finditer(r"^\s*>\|(.*?)\|>(\d+)\s*$", text, re.MULTILINE):
        found.append((match.group(1).strip(), match.start()))
    return found


def _one_runtime(
    payloads: Sequence[tuple[str, int]], pattern: str, description: str
) -> tuple[re.Match[str], int]:
    compiled = re.compile(pattern)
    found = [
        (match, position)
        for payload, position in payloads
        if (match := compiled.fullmatch(payload))
    ]
    if len(found) != 1:
        raise EvidenceError(f"expected one {description}, found {len(found)}")
    return found[0]


def _config_and_begin(
    text: str, case: Case
) -> tuple[list[tuple[str, int]], int, int]:
    payloads = _runtime_payloads(text)
    config, config_pos = _one_runtime(
        payloads,
        rf"L4-ARM-CONFIG\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+"
        rf"(\d+)\s+({NUMBER})",
        "arm configuration",
    )
    values = tuple(int(value) for value in config.groups()[:5])
    if values != (
        case.case_no,
        case.nsnapshot,
        case.rank,
        case.split,
        case.sn,
    ) or _float(config.group(6), "executed epsilon") != case.epsilon:
        raise EvidenceError(f"{case.case_id} executed configuration differs")
    begin, begin_pos = _one_runtime(
        payloads, rf"L4-ARM-BEGIN\s+{case.case_no}", "arm begin marker"
    )
    del begin
    if config_pos >= begin_pos:
        raise EvidenceError(f"{case.case_id} has reversed config/begin ordering")
    return payloads, config_pos, begin_pos


def _module_positions(text: str) -> tuple[list[re.Match[str]], list[re.Match[str]]]:
    begins = list(
        re.finditer(r"^->@BEGIN MODULE : FLU:[ \t]*$", text, re.MULTILINE)
    )
    ends = list(re.finditer(r"^->@END MODULE   : FLU:[ \t]*$", text, re.MULTILINE))
    return begins, ends


def _require_arm_products(study: Path, case: Case) -> None:
    arm = study / "arms" / case.case_id
    for name in ("flux.xsm", "system.xsm", "track.xsm"):
        _require_regular(arm / name, nonempty=True)
    _require_regular(arm / "raw.log")
    _require_regular(arm / "raw.err")
    if (arm / "raw.err").stat().st_size:
        raise EvidenceError(f"{case.case_id} raw reader wrote stderr")
    _require_regular(study / "raw" / f"{case.case_id}.tsv", nonempty=True)


def _normal_end_positions(text: str) -> list[int]:
    return [
        match.start()
        for match in re.finditer(
            r"^[ \t]*normal end of execution for dragon 5\b",
            text,
            re.MULTILINE | re.IGNORECASE,
        )
    ]


def _verify_completed_pass(study: Path, case: Case) -> dict[str, object]:
    arm = study / "arms" / case.case_id
    text = _canonical_text(arm / "arm.log")
    _require_regular(arm / "arm.err")
    if (arm / "arm.err").stat().st_size:
        raise EvidenceError(f"{case.case_id} wrote stderr")
    payloads, _, begin_pos = _config_and_begin(text, case)
    end, end_pos = _one_runtime(
        payloads, rf"L4-ARM-END\s+{case.case_no}", "arm end marker"
    )
    complete, complete_pos = _one_runtime(
        payloads,
        rf"L4-ARM-COMPLETE\s+{case.case_no}",
        "arm completion marker",
    )
    del end, complete
    begins, ends = _module_positions(text)
    outer = list(OUTER_TERMINAL.finditer(text))
    inner = list(INNER_TERMINAL.finditer(text))
    if (len(begins), len(ends), len(outer), len(inner)) != (1, 1, 1, 1):
        raise EvidenceError(f"{case.case_id} lacks one strict FLU terminal pair")
    if OUTER_DIAG.search(text) or INNER_DIAG.search(text) or re.search(
        r"convergence not reached|xabort|kernel error", text, re.IGNORECASE
    ):
        raise EvidenceError(f"{case.case_id} contains a failure marker")
    out = outer[0].groups()
    inn = inner[0].groups()
    out_iter, maxout = int(out[0]), int(out[1])
    eext, epsout, eunk, epsunk = map(
        lambda value: _float(value, "strict outer terminal"), out[3:7]
    )
    eunk_valid = int(out[7])
    inner_iter, maxinr = int(inn[0]), int(inn[1])
    einr, epsinr = map(
        lambda value: _float(value, "strict inner terminal"), inn[2:4]
    )
    igdeb, state, groups = map(int, inn[4:7])
    if (
        maxout != 500
        or not 2 <= out_iter <= maxout
        or maxinr != 740
        or not 1 <= inner_iter <= maxinr
        or any(_f32(value) != _f32(case.epsilon) for value in (epsout, epsunk, epsinr))
        or not (eext < epsout and eunk < epsunk and einr < epsinr)
        or eunk_valid != 1
        or igdeb != 371
        or state != 1
        or groups != NGROUP
    ):
        raise EvidenceError(f"{case.case_id} strict FLU terminal is invalid")
    normal = _normal_end_positions(text)
    if len(normal) != 1 or not (
        begin_pos
        < begins[0].start()
        < outer[0].start()
        < inner[0].start()
        < ends[0].end()
        < end_pos
        < complete_pos
        < normal[0]
    ):
        raise EvidenceError(f"{case.case_id} is truncated or misordered")
    _require_arm_products(study, case)
    return {
        "case_no": case.case_no,
        "case_id": case.case_id,
        "execution_status": "EXECUTION_COMPLETE",
        "strict_terminal": "PASS",
        "scientific_use": "PARTIAL_PROVENANCE_ONLY",
    }


def _verify_absorbing_failure(
    study: Path, case: Case
) -> tuple[dict[str, object], dict[str, object]]:
    arm = study / "arms" / case.case_id
    log_path = arm / "arm.log"
    text = _canonical_text(log_path)
    _require_regular(arm / "arm.err")
    if (arm / "arm.err").stat().st_size:
        raise EvidenceError(f"{case.case_id} wrote stderr")
    payloads, _, begin_pos = _config_and_begin(text, case)
    _, end_pos = _one_runtime(
        payloads, rf"L4-ARM-END\s+{case.case_no}", "arm end marker"
    )
    _, complete_pos = _one_runtime(
        payloads,
        rf"L4-ARM-COMPLETE\s+{case.case_no}",
        "arm completion marker",
    )
    begins, ends = _module_positions(text)
    outer_term = list(OUTER_TERMINAL.finditer(text))
    inner_term = list(INNER_TERMINAL.finditer(text))
    outer_diag = list(OUTER_DIAG.finditer(text))
    inner_diag = list(INNER_DIAG.finditer(text))
    if (
        len(begins) != 1
        or len(ends) != 1
        or outer_term
        or inner_term
        or len(outer_diag) != 1
        or len(inner_diag) != 1
    ):
        raise EvidenceError(f"{case.case_id} is not the strict-terminal failure")
    out = outer_diag[0].groups()
    inn = inner_diag[0].groups()
    iextf, maxout = int(out[0]), int(out[1])
    keff = _float(out[2], "diagnostic k")
    eext, epsout, eunk, epsunk = map(
        lambda value: _float(value, "diagnostic outer value"), out[3:7]
    )
    eunk_valid = int(out[7])
    iterf, maxinr = int(inn[0]), int(inn[1])
    einr, epsinr = map(
        lambda value: _float(value, "diagnostic inner value"), inn[2:4]
    )
    igdeb, state, groups = map(int, inn[4:7])
    failure_count = len(
        re.findall(r"FLU2DR:\s*CONVERGENCE NOT REACHED", text, re.IGNORECASE)
    )
    if (
        iextf != maxout
        or maxout != 500
        or any(_f32(value) != _f32(case.epsilon) for value in (epsout, epsunk, epsinr))
        or not eext < epsout
        or not eunk > epsunk
        or eunk_valid != 1
        or not einr > epsinr
        or iterf != 1
        or maxinr != 740
        or igdeb != 6
        or state != 2
        or groups != NGROUP
        or failure_count < 1
    ):
        raise EvidenceError(f"{case.case_id} diagnostic failure witness differs")
    normal = _normal_end_positions(text)
    if len(normal) != 1 or not (
        begin_pos
        < begins[0].start()
        < outer_diag[0].start()
        < inner_diag[0].start()
        < ends[0].end()
        < end_pos
        < complete_pos
        < normal[0]
    ):
        raise EvidenceError(f"{case.case_id} failure witness is truncated")
    _require_arm_products(study, case)
    status = {
        "case_no": case.case_no,
        "case_id": case.case_id,
        "execution_status": "EXECUTION_COMPLETE",
        "strict_terminal": "FAIL",
        "scientific_use": "PROVENANCE_ONLY",
    }
    witness = {
        "case_id": case.case_id,
        "case_no": case.case_no,
        "diagnostic": {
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
            "KEFF": keff,
            "MAXINR": maxinr,
            "MAXOUT": maxout,
            "NGRP": groups,
            "STATE": state,
        },
        "failure_marker_count": failure_count,
        "log_sha256": _sha256(log_path),
        "strict_inner_terminal_records": 0,
        "strict_outer_terminal_records": 0,
        "status_basis": "STRICT_FLU_TERMINAL_ABSENT_AND_DIAGNOSTIC_FAILED",
    }
    return status, witness


def _verify_truncated(study: Path, case: Case) -> dict[str, object]:
    arm = study / "arms" / case.case_id
    log_path = arm / "arm.log"
    text = _canonical_text(log_path)
    _require_regular(arm / "arm.err")
    if (arm / "arm.err").stat().st_size:
        raise EvidenceError(f"{case.case_id} wrote stderr")
    payloads, _, begin_pos = _config_and_begin(text, case)
    begins, ends = _module_positions(text)
    forbidden_runtime = (
        rf"L4-ARM-END\s+{case.case_no}",
        rf"L4-ARM-COMPLETE\s+{case.case_no}",
    )
    for pattern in forbidden_runtime:
        if any(re.fullmatch(pattern, payload) for payload, _ in payloads):
            raise EvidenceError(f"{case.case_id} was falsely marked complete")
    flu_invocations = list(
        re.finditer(r"^<\|FLUX := FLU:.*$", text, re.MULTILINE)
    )
    if (
        begins
        or ends
        or len(flu_invocations) != 1
        or OUTER_TERMINAL.search(text)
        or INNER_TERMINAL.search(text)
        or OUTER_DIAG.search(text)
        or INNER_DIAG.search(text)
        or _normal_end_positions(text)
        or not begin_pos < flu_invocations[0].start()
    ):
        raise EvidenceError(f"{case.case_id} is not truncated at the FLU invocation")
    for name in ("flux.xsm", "system.xsm", "track.xsm", "raw.log", "raw.err"):
        if (arm / name).exists() or (arm / name).is_symlink():
            raise EvidenceError(f"truncated arm has a scientific product: {name}")
    if (study / "raw" / f"{case.case_id}.tsv").exists():
        raise EvidenceError("truncated arm has a raw flux table")
    _require_regular(arm / "_main001", nonempty=True)
    return {
        "case_no": case.case_no,
        "case_id": case.case_id,
        "execution_status": "TRUNCATED_AT_FLU_INVOCATION",
        "strict_terminal": "ABSENT",
        "scientific_use": "NONE",
    }


def _verify_frozen_inputs(study: Path, contract: SealContract) -> None:
    input_manifest = study / "input_manifest.sha256"
    manifest_names = _verify_manifest(input_manifest, study, "input manifest")
    actual_input_names = {
        path.relative_to(study).as_posix()
        for path in (study / "inputs").rglob("*")
        if path.is_file() and not path.is_symlink()
    }
    if manifest_names != actual_input_names:
        missing = sorted(actual_input_names - manifest_names)
        extra = sorted(manifest_names - actual_input_names)
        raise EvidenceError(
            f"input manifest/file set differs: unlisted={missing}, absent={extra}"
        )
    _verify_manifest(
        study / "external_input_manifest.sha256",
        study,
        "external input manifest",
        allow_target_symlink=True,
    )
    protocol = study / "inputs" / "protocol.md"
    if _sha256(protocol) != contract.protocol_sha256:
        raise EvidenceError("frozen protocol hash differs")
    protocol_manifest_names = _verify_manifest(
        study / "inputs" / "protocol.sha256",
        study / "inputs",
        "protocol manifest",
    )
    if protocol_manifest_names != {"protocol.md"}:
        raise EvidenceError("protocol.sha256 must lock only protocol.md")
    input_cases = study / "inputs" / "cases.tsv"
    root_cases = study / "cases.tsv"
    _require_regular(root_cases, nonempty=True)
    if input_cases.read_bytes() != root_cases.read_bytes():
        raise EvidenceError("root and frozen cases.tsv differ")
    if _sha256(input_cases) != contract.cases_sha256:
        raise EvidenceError("frozen cases hash differs")
    _read_cases(input_cases)


def _verify_seed(study: Path, contract: SealContract) -> dict[str, str]:
    seed = study / "seed"
    _require_regular(seed / "seed.err")
    if (seed / "seed.err").stat().st_size:
        raise EvidenceError("seed wrote stderr")
    if _canonical_text(seed / "check.log") != SEED_CHECK_LINE:
        raise EvidenceError("seed checker record differs")
    seed_log = _canonical_text(seed / "seed.log")
    if not re.search(r"^\s*>\|L4-SEED-COMPLETE 5\s*\|>\d+\s*$", seed_log, re.MULTILINE):
        raise EvidenceError("seed completion marker is absent")
    if len(_normal_end_positions(seed_log)) != 1:
        raise EvidenceError("seed log lacks one normal Dragon end")
    found: dict[str, str] = {}
    if set(contract.seed_sha256) != {"snapshot3.xsm", "snapshot5.xsm"}:
        raise EvidenceError("seal contract has the wrong seed names")
    for name, expected in contract.seed_sha256.items():
        path = seed / name
        _require_regular(path, nonempty=True)
        actual = _sha256(path)
        if actual != expected:
            raise EvidenceError(f"seed hash mismatch for {name}")
        found[name] = actual
    return found


def _reject_complete_study_products(study: Path) -> None:
    forbidden_exact = (
        "summary.json",
        "summary.tsv",
        "check.log",
        "raw/basis.tsv",
        "raw/heldout.tsv",
        "raw/heldout_reader.log",
        "raw/heldout_reader.err",
    )
    for name in forbidden_exact:
        path = study / name
        if path.exists() or path.is_symlink():
            raise EvidenceError(f"partial evidence contains full-study product: {name}")
    for path in study.rglob("*"):
        relative = path.relative_to(study).as_posix().lower()
        if "envelope" in path.name.lower():
            raise EvidenceError(f"partial evidence contains an envelope product: {relative}")


def _not_started_status(case: Case) -> dict[str, object]:
    return {
        "case_no": case.case_no,
        "case_id": case.case_id,
        "execution_status": "NOT_STARTED",
        "strict_terminal": "NOT_APPLICABLE",
        "scientific_use": "NONE",
    }


def _verify_existing_outputs(
    study: Path,
    summary: Mapping[str, object],
    statuses: Sequence[Mapping[str, object]],
    witness: Mapping[str, object],
) -> None:
    expected = {
        "unresolved_summary.json": _json_text(summary),
        "arm_status.tsv": _arm_status_text(statuses),
        "failure_witness.json": _json_text(witness),
    }
    present = {name for name in expected if (study / name).exists()}
    if present and present != set(expected):
        raise EvidenceError("final evidence has an incomplete unresolved report set")
    for name, text in expected.items():
        if name not in present:
            continue
        path = study / name
        _require_regular(path, nonempty=True)
        if path.read_bytes() != text.encode("utf-8"):
            raise EvidenceError(f"final unresolved report differs: {name}")


def verify_study(
    study_dir: Path | str,
    *,
    contract: SealContract = DEFAULT_CONTRACT,
) -> tuple[dict[str, object], list[dict[str, object]], dict[str, object]]:
    study = Path(study_dir).resolve()
    if not study.is_dir():
        raise EvidenceError(f"study directory is absent: {study}")
    for name in ("inputs", "seed", "arms", "raw"):
        directory = study / name
        if directory.is_symlink() or not directory.is_dir():
            raise EvidenceError(f"required evidence directory is absent: {directory}")
    _reject_complete_study_products(study)
    _verify_frozen_inputs(study, contract)
    seed_hashes = _verify_seed(study, contract)
    expected_arm_names = {case.case_id for case in EXPECTED_CASES[:4]}
    arm_entries = list((study / "arms").iterdir())
    if any(path.is_symlink() for path in arm_entries):
        raise EvidenceError("arms directory contains a symlink")
    actual_arm_names = {path.name for path in arm_entries if path.is_dir()}
    if actual_arm_names != expected_arm_names:
        raise EvidenceError(
            f"started arm set differs: {sorted(actual_arm_names)}"
        )
    statuses: list[dict[str, object]] = []
    statuses.append(_verify_completed_pass(study, EXPECTED_CASES[0]))
    statuses.append(_verify_completed_pass(study, EXPECTED_CASES[1]))
    failed_status, witness = _verify_absorbing_failure(study, EXPECTED_CASES[2])
    statuses.append(failed_status)
    statuses.append(_verify_truncated(study, EXPECTED_CASES[3]))
    for case in EXPECTED_CASES[4:]:
        arm = study / "arms" / case.case_id
        raw = study / "raw" / f"{case.case_id}.tsv"
        if arm.exists() or arm.is_symlink() or raw.exists() or raw.is_symlink():
            raise EvidenceError(f"not-started arm has evidence: {case.case_id}")
        statuses.append(_not_started_status(case))
    expected_raw = {
        f"{case.case_id}.tsv" for case in EXPECTED_CASES[:3]
    }
    actual_raw = {
        path.name for path in (study / "raw").iterdir() if path.is_file()
    }
    if actual_raw != expected_raw:
        raise EvidenceError(f"raw product set differs: {sorted(actual_raw)}")
    summary: dict[str, object] = {
        "absorbing_failure_arm": EXPECTED_CASES[2].case_id,
        "conclusion_decided_at_case": 3,
        "declared_arms": 11,
        "execution_complete_arms": 3,
        "execution_status": "PARTIAL",
        "format": "spot-level4-refinement-unresolved-v1",
        "full_checker_products_present": False,
        "full_protocol_complete": False,
        "full_space_only": False,
        "heldout_projection": "NOT_EVALUATED",
        "interrupted_arms": 1,
        "not_started_arms": 7,
        "numerical_envelope": "NOT_EVALUATED",
        "operator_stop_reason": "NOT_INFERRED_BY_VERIFIER",
        "protocol_sha256": contract.protocol_sha256,
        "qualified": False,
        "rank_comparison": "NOT_EVALUATED",
        "remaining_arms_could_change_status": False,
        "scientific_status": "UNRESOLVED",
        "seed_sha256": seed_hashes,
        "selected_rank": None,
        "snapshot_set_check": "NOT_EVALUATED",
        "started_arms": 4,
        "status_basis": "CASE3_STRICT_TERMINAL_FAILURE_IS_ABSORBING",
        "strict_terminal_fail_arms": 1,
        "strict_terminal_pass_arms": 2,
    }
    failure_witness: dict[str, object] = {
        "format": "spot-level4-refinement-failure-witness-v1",
        "protocol_outcome_rule": "ANY_ARM_PROVENANCE_FAILURE_IMPLIES_UNRESOLVED",
        "witness": witness,
    }
    _verify_existing_outputs(study, summary, statuses, failure_witness)
    return summary, statuses, failure_witness


def _json_text(value: object) -> str:
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n"


def _arm_status_text(statuses: Sequence[Mapping[str, object]]) -> str:
    lines = [
        "case_no\tcase_id\texecution_status\tstrict_terminal\tscientific_use"
    ]
    for status in statuses:
        lines.append(
            "\t".join(
                str(status[key])
                for key in (
                    "case_no",
                    "case_id",
                    "execution_status",
                    "strict_terminal",
                    "scientific_use",
                )
            )
        )
    return "\n".join(lines) + "\n"


def write_outputs(
    output_dir: Path | str,
    summary: Mapping[str, object],
    statuses: Sequence[Mapping[str, object]],
    witness: Mapping[str, object],
) -> None:
    output = Path(output_dir)
    if output.exists():
        if not output.is_dir() or any(output.iterdir()):
            raise EvidenceError(f"output directory is not empty: {output}")
    else:
        output.mkdir(parents=True)
    (output / "unresolved_summary.json").write_text(
        _json_text(summary), encoding="utf-8", newline="\n"
    )
    (output / "arm_status.tsv").write_text(
        _arm_status_text(statuses), encoding="utf-8", newline="\n"
    )
    (output / "failure_witness.json").write_text(
        _json_text(witness), encoding="utf-8", newline="\n"
    )


def main(arguments: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if arguments is None else arguments)
    if len(args) not in (1, 2):
        raise SystemExit("usage: verify_unresolved.py STUDY_DIR [OUTPUT_DIR]")
    study = Path(args[0]).resolve()
    output = Path(args[1]).resolve() if len(args) == 2 else None
    if output is not None and (output == study or study in output.parents):
        raise EvidenceError("OUTPUT_DIR must be outside STUDY_DIR")
    summary, statuses, witness = verify_study(study)
    if output is not None:
        write_outputs(output, summary, statuses, witness)
    sys.stdout.write(_json_text(summary))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except EvidenceError as error:
        print(f"UNRESOLVED EVIDENCE ERROR: {error}", file=sys.stderr)
        raise SystemExit(2)
