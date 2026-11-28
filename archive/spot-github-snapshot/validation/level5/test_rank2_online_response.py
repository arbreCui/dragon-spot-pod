#!/usr/bin/env python3
"""Protocol, source-difference, and parameter-free classification tests."""

from __future__ import annotations

from pathlib import Path
from argparse import Namespace
from contextlib import redirect_stdout
import io
import tempfile
import unittest

import check_rank2_online_response as target


HERE = Path(__file__).resolve().parent
SOURCE = HERE / "rank2_online_response.x2m"
PROTOCOL = HERE / "rank2_online_response_protocol.md"


def variants(root: Path) -> tuple[Path, Path, Path, Path]:
    text = SOURCE.read_text(encoding="ascii")
    result = (
        root / "rank1_probe.x2m",
        root / "rank1_return.x2m",
        root / "rank2_probe.x2m",
        root / "rank2_return.x2m",
    )
    payloads = (
        text,
        text.replace(target.MODE_LINE_0, target.MODE_LINE_1),
        text.replace(target.RANK_LINE_1, target.RANK_LINE_2),
        text.replace(target.RANK_LINE_1, target.RANK_LINE_2).replace(
            target.MODE_LINE_0, target.MODE_LINE_1
        ),
    )
    for path, payload in zip(result, payloads):
        path.write_text(payload, encoding="ascii")
    return result


class Rank2OnlineResponseTest(unittest.TestCase):
    def test_protocol_and_exact_deck_family(self) -> None:
        target.protocol_contract(PROTOCOL)
        with tempfile.TemporaryDirectory() as temporary:
            family = variants(Path(temporary))
            target.deck_contract(SOURCE, *family)

    def test_two_sided_source_tamper_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            family = list(variants(Path(temporary)))
            for index in (2, 3):
                text = family[index].read_text(encoding="ascii")
                family[index].write_text(
                    text.replace("EXTE 500", "EXTE 501"), encoding="ascii"
                )
            with self.assertRaises(AssertionError):
                target.deck_contract(SOURCE, *family)

    def test_parameter_free_classification(self) -> None:
        self.assertEqual(
            target.classify((2.0, 3.0, 4.0), (1.0, 3.0, 2.0)),
            "RANK2-PARETO-IMPROVES",
        )
        self.assertEqual(
            target.classify((2.0, 3.0, 4.0), (2.0, 3.0, 4.0)),
            "RANK2-EQUAL",
        )
        self.assertEqual(
            target.classify((2.0, 3.0, 4.0), (2.0, 5.0, 8.0)),
            "RANK2-PARETO-WORSE",
        )
        self.assertEqual(
            target.classify((2.0, 3.0, 4.0), (1.0, 5.0, 2.0)),
            "RANK2-TRADEOFF",
        )

    def test_invalid_classification_input_is_rejected(self) -> None:
        with self.assertRaises(AssertionError):
            target.classify((1.0, 2.0), (1.0, 2.0))
        with self.assertRaises(AssertionError):
            target.classify((1.0, 2.0, 3.0), (1.0, -1.0, 3.0))

    def test_system_provenance_is_the_only_canonical_exception(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            actual = root / "actual.xsm"
            canonical = root / "canonical.xsm"
            actual.write_bytes(b"prefix-MACROLIB3   -payload")
            canonical.write_bytes(b"prefix-MACROLIB9   -payload")
            target.require_canonical_system_payload(actual, canonical)
            canonical.write_bytes(b"prefix-MACROLIB9   -tampered")
            with self.assertRaises(AssertionError):
                target.require_canonical_system_payload(actual, canonical)

    def test_probe_branch_does_not_require_return_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in ("probe.log", "state9_system.xsm", "state9_axial.xsm"):
                (root / name).write_bytes(b"evidence\n")
            (root / "probe.err").write_bytes(b"")
            (root / "probe.status").write_bytes(b"0\n")
            paths = target.branch_paths(root, include_return=False)
            self.assertEqual(
                set(paths),
                {"probe_log", "probe_err", "probe_status", "system", "axial"},
            )

    def test_process_status_is_canonical_and_zero(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "probe.status"
            path.write_bytes(b"0\n")
            target.require_zero_status(path, "probe")
            for invalid in (b"1\n", b"00\n", b"0", b"-1\n"):
                path.write_bytes(invalid)
                with self.assertRaises(AssertionError):
                    target.require_zero_status(path, "probe")

    def test_nonadmissible_treatment_is_sealed_with_exit_three(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "result"
            with redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    target.seal_rank2_nonadmissible(
                        Namespace(output=output, stage="rank2-probe"),
                        AssertionError("strict solver gate failed"),
                    )
            self.assertEqual(raised.exception.code, 3)
            self.assertEqual(
                (output / "classification.txt").read_text(encoding="ascii"),
                "RANK2-NONADMISSIBLE\n",
            )
            self.assertEqual(
                (output / "failure.txt").read_text(encoding="ascii"),
                "strict solver gate failed\n",
            )


if __name__ == "__main__":
    unittest.main()
