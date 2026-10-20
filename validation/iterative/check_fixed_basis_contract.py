#!/usr/bin/env python3
"""Static contract for a fixed POD trial space with a live radial response."""

from __future__ import annotations

from pathlib import Path
import re


def fixed_form_statements(source: str) -> list[str]:
    """Join fixed-form continuation lines, ignoring comments outside strings."""
    statements: list[str] = []
    pending = ""
    quote = ""
    for line in source.splitlines():
        if not line.strip() or line[0] in "cC*!":
            continue
        continuation = len(line) > 5 and line[5] not in " 0"
        if not continuation:
            if pending:
                statements.append(pending.strip())
            pending = ""
            quote = ""
        field = line[6:]
        kept = []
        index = 0
        while index < len(field):
            char = field[index]
            if quote:
                if char == quote:
                    if index + 1 < len(field) and field[index + 1] == quote:
                        kept.extend((char, char))
                        index += 2
                        continue
                    quote = ""
            elif char == "!":
                break
            elif char in "'\"":
                quote = char
            kept.append(char)
            index += 1
        pending += "".join(kept)
    if pending:
        statements.append(pending.strip())
    return statements


def executable_text(statement: str) -> str:
    """Hide string literals so quoted IF/CALL text cannot change the scan."""
    return re.sub(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"", "''", statement)


def fixed_basis_selection_violations(source: str) -> list[str]:
    """Check the real IFIXB branches, including nested precision selection."""
    statements = fixed_form_statements(source)
    code = [executable_text(statement) for statement in statements]
    starts = [index for index, statement in enumerate(code)
              if re.fullmatch(r"IF\s*\(\s*IFIXB\s*\.EQ\.\s*0\s*\)\s*THEN",
                              statement, re.IGNORECASE)]
    selections = []
    for start in starts:
        depth = 1
        split = end = None
        invalid_else = False
        for index in range(start + 1, len(code)):
            statement = code[index]
            if re.fullmatch(r"END\s*IF", statement, re.IGNORECASE):
                depth -= 1
                if depth == 0:
                    end = index
                    break
            elif re.fullmatch(r"IF\s*\(.*\)\s*THEN", statement, re.IGNORECASE):
                depth += 1
            elif depth == 1 and re.match(r"ELSE\b|ELSEIF\b", statement, re.IGNORECASE):
                if split is not None or statement.upper() != "ELSE":
                    invalid_else = True
                split = index
        # Other IFIXB branches handle cleanup. The POD_RANK assignment marks
        # the end of the basis selection, as in the original contract.
        if end is not None and end + 1 < len(code) and re.match(
                r"POD_RANK\s*\(", code[end + 1], re.IGNORECASE):
            selections.append((start, split, end, invalid_else))
    if len(selections) != 1:
        return ["cannot isolate fixed-basis branch: expected one IFIXB/POD_RANK boundary"]
    start, split, end, invalid_else = selections[0]
    if split is None or invalid_else:
        return ["cannot isolate fixed-basis branch: missing or unexpected outer ELSE"]

    violations = []
    pod_call = re.compile(r"\bCALL\s+SPOPOD(?:64)?\s*\(", re.IGNORECASE)
    if not any(pod_call.search(statement) for statement in code[start + 1:split]):
        violations.append("missing SPOPOD or SPOPOD64 in the basis-building branch")
    if not re.match(r"KPBASIS\s*=\s*LCMGIL\s*\(", code[split + 1], re.IGNORECASE):
        violations.append("missing fixed-basis object selection")
    if any(pod_call.search(statement) for statement in code[split + 1:end]):
        violations.append("fixed-basis branch calls SPOPOD or SPOPOD64")
    if any(pod_call.search(statement) for statement in code[:start] + code[end + 1:]):
        violations.append("SPOPOD or SPOPOD64 call outside the basis-building branch")
    if re.search(r"['\"]RADIAL-OP(?:64)?['\"]", "\n".join(statements[split + 1:end]), re.IGNORECASE):
        violations.append("fixed-basis branch copies a stale reference RADIAL-OP")
    return violations


def check_contract(sources: dict[str, str]) -> list[str]:
    asm, spoasm, state, b2i, b2j, b2w = (
        sources[name] for name in
        ("ASM.f", "SPOASM.f", "SPOSTATE.f90", "SPOR64_B2I.f90",
         "SPOR64_B2J.f90", "SPOR64_B2W.f90")
    )
    violations: list[str] = []

    def require(text: str, pattern: str, description: str) -> None:
        if re.search(pattern, text, re.IGNORECASE | re.DOTALL) is None:
            violations.append("missing " + description)

    require(asm, r"HSIGN\.EQ\.'L_ARCHIVE'.*HSIGN\.EQ\.'L_PIJ'", "separate SNAP/BASIS inputs")
    require(asm, r"TEXT4\.EQ\.'FIXB'.*IFIXB\s*=\s*1", "FIXB keyword")
    require(asm, r"FIXB REQUIRES A POSITIVE SPOD RANK", "positive fixed-rank gate")
    require(asm, r"FIXB REQUIRES A READ-ONLY BASIS OBJECT", "basis-presence gate")
    require(asm, r"OUTPUT AND FIXED-BASIS OBJECT MUST BE DISTINCT", "alias rejection")
    require(asm, r"BASIS OBJECT PROVIDED WITHOUT FIXB", "unused basis rejection")
    require(asm, r"LINK\.BASIS", "basis provenance link")
    require(
        asm,
        r"CALL\s+SPOASM\s*\(\s*IPSYS\s*,\s*IPMACR\s*,\s*IPTRK\s*,"
        r"\s*IPSNAP\s*,\s*IPBASIS\s*,\s*IFIXB",
        "fixed-basis SPOASM interface",
    )

    violations.extend(fixed_basis_selection_violations(spoasm))

    for record in (
        "NREG2D",
        "NSNAP",
        "POD-NMODE",
        "VOL2D",
        "POD-BASIS",
        "POD-COEFF",
        "POD-SIGMA",
        "POD-REC-ERR",
        "POD-ORTHO",
    ):
        require(
            spoasm,
            rf"LCM(?:LEN|GET)\s*\(\s*KPBASIS\s*,\s*'{re.escape(record)}'",
            f"fixed {record} validation/copy",
        )

    require(spoasm, r"FIXED-BASIS VOLUME MISMATCH", "bitwise geometry gate")
    require(spoasm, r"FIXED-BASIS MODE COUNT DOES NOT MATCH RANK", "rank identity gate")
    require(
        spoasm,
        r"RANK_POD\.GT\.NREG2D.*FIXED BASIS RANK EXCEEDS RADIAL DIMENSION",
        "fixed rank bounded by radial dimension",
    )
    require(
        spoasm,
        r"NBASCOL\s*=\s*RANK_POD.*ALLOCATE\s*\(\s*BASIS\s*\(\s*NREG2D\s*,\s*NBASCOL",
        "fixed basis storage sized by requested rank",
    )
    require(spoasm, r"SPOT-FIXB", "fixed-basis state marker")
    require(spoasm, r"POD-FIXED", "fixed-basis type marker")

    require(
        state,
        r"rank\(igr\)\s*>\s*nreg2d",
        "SPOSTATE radial-dimension rank bound",
    )
    for source, label in ((b2i, "B2I"), (b2j, "B2J"), (b2w, "B2W")):
        require(source, r"any\(rank\s*>\s*nreg\)", f"{label} radial-dimension rank bound")
        require(source, r"'POD-FIXED'", f"{label} fixed-basis provenance marker")
    require(b2j, r"max_rank\s*=\s*maxval\(rank\)", "B2J maximum-rank extent")
    require(
        b2j,
        r"basis_slice32\(nreg,max_rank\).*coordinate_slice64\(max_rank\)",
        "B2J full-rank reconstruction scratch",
    )

    # RADIAL-OP must still come from the current DB2 reconstruction, outside the
    # fixed/dynamic POD selection. The fixed branch copies no reference response.
    require(
        spoasm,
        r"DB2\s*\(\s*I,ISNAP,IGR\s*\)\s*=\s*SPOLE2.*"
        r"IF\s*\(\s*IFIXB\.EQ\.0\s*\).*"
        r"LCMPUT\s*\(\s*KPSYS\s*,\s*'RADIAL-OP'.*DB2",
        "current radial response after fixed-basis selection",
    )
    return violations


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    names = ("ASM.f", "SPOASM.f", "SPOSTATE.f90", "SPOR64_B2I.f90",
             "SPOR64_B2J.f90", "SPOR64_B2W.f90")
    if not all((root / "src" / name).is_file() for name in names):
        raise SystemExit("FIXED-BASIS CONTRACT FAIL: required source is missing")
    sources = {name: (root / "src" / name).read_text(errors="strict") for name in names}
    violations = check_contract(sources)
    if violations:
        raise SystemExit("FIXED-BASIS CONTRACT FAIL:\n" + "\n".join(violations))
    print(
        "FIXED-BASIS CONTRACT PASS: FIXB reuses only the manifested POD package "
        "from a distinct read-only system while RADIAL-OP is rebuilt from the "
        "current radial fixed-source state."
    )


if __name__ == "__main__":
    main()
