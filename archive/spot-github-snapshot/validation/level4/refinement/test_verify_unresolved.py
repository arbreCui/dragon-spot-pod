#!/usr/bin/env python3
"""Tamper tests for the Level-4 unresolved failure-witness verifier."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import verify_unresolved as verifier


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cases_text() -> str:
    rows = ["case_no\tid\tnsnapshot\trank\tsplit\tsn\tepsilon"]
    epsilon_tokens = ("5.0E-7", "2.5E-7") + ("1.25E-7",) * 9
    for case, epsilon in zip(verifier.EXPECTED_CASES, epsilon_tokens):
        rows.append(
            "\t".join(
                (
                    str(case.case_no),
                    case.case_id,
                    str(case.nsnapshot),
                    str(case.rank),
                    str(case.split),
                    str(case.sn),
                    epsilon,
                )
            )
        )
    return "\n".join(rows) + "\n"


def runtime(payload: str, line: int) -> str:
    return f">|{payload}|>{line}\n"


def strict_log(case: verifier.Case) -> str:
    eps = f"{case.epsilon:.8E}"
    return "".join(
        (
            runtime(
                f"L4-ARM-CONFIG {case.case_no} {case.nsnapshot} {case.rank} "
                f"{case.split} {case.sn} {eps}",
                28,
            ),
            runtime(f"L4-ARM-BEGIN {case.case_no}", 34),
            "->@BEGIN MODULE : FLU:        \n",
            " FLU2DR-TERM OUTER-GATE=PASS IEXTF=     2 MAXOUT=   500 "
            "KEFF=  1.2500000000000000E+00 EEXT=  1.00000000E-09 "
            f"EPSOUT= {eps} EUNK=  1.00000000E-09 EPSUNK= {eps} "
            "EUNK-VALID=1\n",
            " FLU2DR-TERM INNER-TERMINAL ITERF=     1 MAXINR=   740 "
            f"EINR=  1.00000000E-09 EPSINR= {eps} IGDEB=   371 "
            "STATE=1 NGRP=   370\n",
            "->@END MODULE   : FLU:        \n",
            runtime(f"L4-ARM-END {case.case_no}", 73),
            runtime(f"L4-ARM-COMPLETE {case.case_no}", 77),
            " normal end of execution for dragon 5  Version 5.1.0\n",
        )
    )


def failed_log(case: verifier.Case) -> str:
    eps = f"{case.epsilon:.8E}"
    return "".join(
        (
            runtime(
                f"L4-ARM-CONFIG {case.case_no} {case.nsnapshot} {case.rank} "
                f"{case.split} {case.sn} {eps}",
                28,
            ),
            runtime(f"L4-ARM-BEGIN {case.case_no}", 34),
            "->@BEGIN MODULE : FLU:        \n",
            " FLU2DR-DIAG OUTER IEXTF=   500 MAXOUT=   500 "
            "KEFF=  1.2500000000000000E+00 EEXT=  1.00000000E-09 "
            f"EPSOUT= {eps} EUNK=  5.00000000E-07 EPSUNK= {eps} "
            "EUNK-VALID=1\n",
            " FLU2DR-DIAG INNER ITERF=     1 MAXINR=   740 "
            f"EINR=  5.00000000E-07 EPSINR= {eps} IGDEB=     6 "
            "STATE=2 NGRP=   370\n",
            " *** FLU2DR: CONVERGENCE NOT REACHED ***\n",
            "->@END MODULE   : FLU:        \n",
            runtime(f"L4-ARM-END {case.case_no}", 73),
            runtime(f"L4-ARM-COMPLETE {case.case_no}", 77),
            " normal end of execution for dragon 5  Version 5.1.0\n",
        )
    )


def truncated_log(case: verifier.Case) -> str:
    eps = f"{case.epsilon:.8E}"
    return "".join(
        (
            runtime(
                f"L4-ARM-CONFIG {case.case_no} {case.nsnapshot} {case.rank} "
                f"{case.split} {case.sn} {eps}",
                28,
            ),
            runtime(f"L4-ARM-BEGIN {case.case_no}", 34),
            "<|FLUX := FLU: MACROLIB3 TRKAX SYSTEM ::\n",
        )
    )


def build_fixture(base: Path) -> tuple[Path, verifier.SealContract]:
    study = base / "study"
    inputs = study / "inputs"
    seed = study / "seed"
    arms = study / "arms"
    raw = study / "raw"
    for directory in (inputs, seed, arms, raw):
        directory.mkdir(parents=True, exist_ok=True)

    protocol = inputs / "protocol.md"
    protocol.write_text("frozen synthetic failure protocol\n", encoding="utf-8")
    cases = inputs / "cases.tsv"
    cases.write_text(cases_text(), encoding="utf-8")
    (study / "cases.tsv").write_bytes(cases.read_bytes())
    (inputs / "protocol.sha256").write_text(
        f"{sha256(protocol)}  protocol.md\n", encoding="utf-8"
    )
    input_files = sorted(path for path in inputs.rglob("*") if path.is_file())
    (study / "input_manifest.sha256").write_text(
        "".join(
            f"{sha256(path)}  {path.relative_to(study).as_posix()}\n"
            for path in input_files
        ),
        encoding="utf-8",
    )
    external = base / "external.xsm"
    external.write_bytes(b"synthetic external input\n")
    (study / "external_input_manifest.sha256").write_text(
        f"{sha256(external)}  {external}\n", encoding="utf-8"
    )

    (seed / "seed.err").write_bytes(b"")
    (seed / "check.log").write_text(verifier.SEED_CHECK_LINE, encoding="utf-8")
    (seed / "seed.log").write_text(
        runtime("L4-SEED-COMPLETE 5", 83)
        + " normal end of execution for dragon 5  Version 5.1.0\n",
        encoding="utf-8",
    )
    (seed / "snapshot3.xsm").write_bytes(b"snapshot three\n")
    (seed / "snapshot5.xsm").write_bytes(b"snapshot five\n")

    for case in verifier.EXPECTED_CASES[:3]:
        arm = arms / case.case_id
        arm.mkdir()
        text = strict_log(case) if case.case_no < 3 else failed_log(case)
        (arm / "arm.log").write_text(text, encoding="utf-8")
        (arm / "arm.err").write_bytes(b"")
        for name in ("flux.xsm", "system.xsm", "track.xsm"):
            (arm / name).write_bytes(f"{case.case_id} {name}\n".encode())
        (arm / "raw.log").write_bytes(b"")
        (arm / "raw.err").write_bytes(b"")
        (raw / f"{case.case_id}.tsv").write_text(
            "group\tfloor\tregion\tvolume\tphi\n1\t1\t1\t1\t1\n",
            encoding="utf-8",
        )

    case4 = verifier.EXPECTED_CASES[3]
    arm4 = arms / case4.case_id
    arm4.mkdir()
    (arm4 / "arm.log").write_text(truncated_log(case4), encoding="utf-8")
    (arm4 / "arm.err").write_bytes(b"")
    (arm4 / "_main001").write_bytes(b"partial work state\n")

    contract = verifier.SealContract(
        sha256(protocol),
        sha256(cases),
        {
            "snapshot3.xsm": sha256(seed / "snapshot3.xsm"),
            "snapshot5.xsm": sha256(seed / "snapshot5.xsm"),
        },
    )
    return study, contract


class VerifyUnresolvedTests(unittest.TestCase):
    def test_valid_partial_and_canonical_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            study, contract = build_fixture(base)
            summary, statuses, witness = verifier.verify_study(
                study, contract=contract
            )
            self.assertEqual(summary["scientific_status"], "UNRESOLVED")
            self.assertFalse(summary["full_protocol_complete"])
            self.assertIsNone(summary["selected_rank"])
            self.assertEqual(len(statuses), 11)
            self.assertEqual(statuses[2]["strict_terminal"], "FAIL")
            self.assertEqual(
                statuses[3]["execution_status"], "TRUNCATED_AT_FLU_INVOCATION"
            )
            self.assertEqual(witness["witness"]["case_no"], 3)
            first = base / "out_a"
            second = base / "out_b"
            verifier.write_outputs(first, summary, statuses, witness)
            verifier.write_outputs(second, summary, statuses, witness)
            for name in (
                "unresolved_summary.json",
                "arm_status.tsv",
                "failure_witness.json",
            ):
                self.assertEqual((first / name).read_bytes(), (second / name).read_bytes())
            loaded = json.loads((first / "unresolved_summary.json").read_text())
            self.assertEqual(loaded["numerical_envelope"], "NOT_EVALUATED")

    def test_frozen_input_tamper_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            study, contract = build_fixture(Path(directory))
            with (study / "inputs" / "protocol.md").open("a") as stream:
                stream.write("tamper\n")
            with self.assertRaises(verifier.EvidenceError):
                verifier.verify_study(study, contract=contract)

    def test_seed_tamper_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            study, contract = build_fixture(Path(directory))
            with (study / "seed" / "snapshot3.xsm").open("ab") as stream:
                stream.write(b"tamper")
            with self.assertRaises(verifier.EvidenceError):
                verifier.verify_study(study, contract=contract)

    def test_pass_arm_non_strict_terminal_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            study, contract = build_fixture(Path(directory))
            log = study / "arms" / verifier.EXPECTED_CASES[0].case_id / "arm.log"
            log.write_text(log.read_text().replace("STATE=1", "STATE=2"), encoding="utf-8")
            with self.assertRaises(verifier.EvidenceError):
                verifier.verify_study(study, contract=contract)

    def test_case3_fabricated_strict_terminal_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            study, contract = build_fixture(Path(directory))
            log = study / "arms" / verifier.EXPECTED_CASES[2].case_id / "arm.log"
            forged = "\n".join(
                line
                for line in strict_log(verifier.EXPECTED_CASES[2]).splitlines()
                if line.startswith(" FLU2DR-TERM")
            )
            text = log.read_text()
            log.write_text(
                text.replace(
                    "->@END MODULE   : FLU:", forged + "\n->@END MODULE   : FLU:"
                ),
                encoding="utf-8",
            )
            with self.assertRaises(verifier.EvidenceError):
                verifier.verify_study(study, contract=contract)

    def test_case4_fabricated_completion_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            study, contract = build_fixture(Path(directory))
            case = verifier.EXPECTED_CASES[3]
            log = study / "arms" / case.case_id / "arm.log"
            with log.open("a") as stream:
                stream.write(runtime(f"L4-ARM-END {case.case_no}", 73))
            with self.assertRaises(verifier.EvidenceError):
                verifier.verify_study(study, contract=contract)

    def test_not_started_arm_evidence_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            study, contract = build_fixture(Path(directory))
            (study / "arms" / verifier.EXPECTED_CASES[4].case_id).mkdir()
            with self.assertRaises(verifier.EvidenceError):
                verifier.verify_study(study, contract=contract)

    def test_full_study_products_are_rejected(self) -> None:
        forbidden = ("summary.json", "raw/heldout.tsv", "resolution_envelope.tsv")
        for relative in forbidden:
            with self.subTest(relative=relative), tempfile.TemporaryDirectory() as directory:
                study, contract = build_fixture(Path(directory))
                path = study / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("forbidden\n", encoding="utf-8")
                with self.assertRaises(verifier.EvidenceError):
                    verifier.verify_study(study, contract=contract)

    def test_output_inside_evidence_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            study, _ = build_fixture(Path(directory))
            with self.assertRaises(verifier.EvidenceError):
                verifier.main([str(study), str(study / "seal")])

    def test_tampered_existing_unresolved_report_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            study, contract = build_fixture(base)
            summary, statuses, witness = verifier.verify_study(
                study, contract=contract
            )
            report_dir = base / "reports"
            verifier.write_outputs(report_dir, summary, statuses, witness)
            for report in report_dir.iterdir():
                (study / report.name).write_bytes(report.read_bytes())
            (study / "unresolved_summary.json").write_text(
                "{\"scientific_status\": \"QUALIFIED\"}\n", encoding="utf-8"
            )
            with self.assertRaises(verifier.EvidenceError):
                verifier.verify_study(study, contract=contract)


if __name__ == "__main__":
    unittest.main(verbosity=2)
