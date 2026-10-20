#!/usr/bin/env python3
"""Transport-free regressions for the fixed-form IFIXB source contract."""

from pathlib import Path
import unittest

from check_fixed_basis_contract import check_contract, fixed_basis_selection_violations


ROOT = Path(__file__).resolve().parents[2]
NAMES = ("ASM.f", "SPOASM.f", "SPOSTATE.f90", "SPOR64_B2I.f90",
         "SPOR64_B2J.f90", "SPOR64_B2W.f90")
FIXED_START = "        ELSE\n          KPBASIS=LCMGIL(JPBASIS,IGR)"
FIXTURE = """      IF(IFIXB.EQ.0) THEN
        IF(LPOD64) THEN
          CALL SPOPOD64(NREG2D,NSNAP,
     1      PHIPOD64)
        ELSE IF(LDPOP) THEN
          CALL SPOPOD64(NREG2D,NSNAP,PHIRK64)
        ELSE
          CALL SPOPOD(NREG2D,NSNAP,PHIRK)
        ENDIF
      ELSE
        KPBASIS=LCMGIL(JPBASIS,IGR)
        IF(IPHYS.EQ.1) THEN
          CALL LCMGET(KPBASIS,'POD-BASIS',BASIS)
        END IF
      ENDIF
      POD_RANK(IGR)=NMODE
"""


class FixedBasisContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = {name: (ROOT / "src" / name).read_text() for name in NAMES}

    def test_current_source_contract(self):
        self.assertEqual(check_contract(self.sources), [])

    def test_nested_precision_and_fixed_branches(self):
        self.assertEqual(fixed_basis_selection_violations(FIXTURE), [])

    def test_comments_strings_and_continuations_do_not_split_branches(self):
        source = FIXTURE.replace("      IF(IFIXB.EQ.0) THEN", """      IF(IFIXB.EQ.
     1  0) THEN ! ELSE ENDIF CALL SPOPOD()
*     ELSE
        CALL NOTE('Don''t count ELSE, ENDIF or CALL SPOPOD()!')""")
        self.assertEqual(fixed_basis_selection_violations(source), [])

    def test_real_fixed_branch_calls_rejected(self):
        for name in ("SPOPOD", "SPOPOD64"):
            for call in (
                f"          CALL {name}(NREG2D,NSNAP,PHIRK)",
                f"          IF(LPOD64) CALL {name}(NREG2D,NSNAP,PHIRK)",
                f"          IF(LPOD64) THEN\n            CALL {name}(\n"
                "     1        NREG2D,NSNAP,PHIRK)\n          ENDIF",
            ):
                with self.subTest(name=name, call=call):
                    sources = dict(self.sources)
                    self.assertEqual(sources["SPOASM.f"].count(FIXED_START), 1)
                    sources["SPOASM.f"] = sources["SPOASM.f"].replace(
                        FIXED_START, FIXED_START + "\n" + call)
                    self.assertIn("fixed-basis branch calls SPOPOD or SPOPOD64",
                                  check_contract(sources))

    def test_pod_call_after_selection_rejected(self):
        source = FIXTURE + "      CALL SPOPOD64(NREG2D,NSNAP,PHIRK)\n"
        self.assertIn("SPOPOD or SPOPOD64 call outside the basis-building branch",
                      fixed_basis_selection_violations(source))

    def test_missing_basis_builder_rejected(self):
        source = FIXTURE.replace("CALL SPOPOD", "CALL OTHER")
        self.assertIn("missing SPOPOD or SPOPOD64 in the basis-building branch",
                      fixed_basis_selection_violations(source))

    def test_missing_fixed_basis_selection_rejected(self):
        source = FIXTURE.replace("KPBASIS=LCMGIL(JPBASIS,IGR)", "KPBASIS=OTHER")
        self.assertIn("missing fixed-basis object selection",
                      fixed_basis_selection_violations(source))

    def test_stale_radial_response_rejected(self):
        for record in ("RADIAL-OP", "RADIAL-OP64"):
            with self.subTest(record=record):
                source = FIXTURE.replace("'POD-BASIS'", f"'{record}'")
                self.assertIn("fixed-basis branch copies a stale reference RADIAL-OP",
                              fixed_basis_selection_violations(source))

    def test_missing_and_ambiguous_boundaries_rejected(self):
        for source in (
            FIXTURE.replace("      ELSE\n", ""),
            FIXTURE.replace("      ENDIF\n      POD_RANK", "      POD_RANK"),
            FIXTURE.replace("      POD_RANK(IGR)=NMODE\n", ""),
            FIXTURE + FIXTURE,
            FIXTURE.replace("      ELSE\n", "      ELSE IF(IFIXB.EQ.1) THEN\n"),
        ):
            with self.subTest(source=source):
                violations = fixed_basis_selection_violations(source)
                self.assertTrue(violations)
                self.assertIn("cannot isolate fixed-basis branch", violations[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
