"""Prepare a CE end-face measurement from the original refined AAA reference inputs."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET


ART = Path(__file__).resolve().parents[1] / "artifacts"
REFERENCE = ART / "axial-material-ce-qualified-AAA-white-trace-precision-specpin-20261004" / "AAA"
EXECUTION_SHA256 = "17c4e48d4de450bc5e3232caf3238da519f23c3836bd54f0a91d122d300ae52c"
XML_FILES = ("geometry.xml", "materials.xml", "settings.xml", "tallies.xml")
SURFACES = (14, 26)
TALLY_ID = 5
TALLY_NAME = "endface_outgoing_moments"
GRAZING_CUTOFF = 1e-6
GRAZING_RATIO = 0.5
GRAZING_BAND = 1e-3
POLAR_EDGES = (0.0, math.acos(GRAZING_BAND), math.acos(2 * GRAZING_CUTOFF),
               math.pi / 2, math.acos(-2 * GRAZING_CUTOFF), math.acos(-GRAZING_BAND), math.pi)


def _checked_bytes(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"Reference SHA256 mismatch: {path}")
    return raw


def _reference():
    execution = json.loads(_checked_bytes(REFERENCE / "execution.json", EXECUTION_SHA256))
    old = Path(execution["artifact_root"]) / REFERENCE.relative_to(ART)
    pins = execution["files"]
    xml = {name: _checked_bytes(REFERENCE / name, pins[str(old / name)]) for name in XML_FILES}
    return xml, pins


def _xml_bytes(root):
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def _add_measurement(xml, index):
    materials = ET.fromstring(xml["materials.xml"])
    materials.find("cross_sections").text = str(index)
    settings = ET.fromstring(xml["settings.xml"])
    ET.SubElement(settings, "surface_grazing_cutoff").text = str(GRAZING_CUTOFF)
    ET.SubElement(settings, "surface_grazing_ratio").text = str(GRAZING_RATIO)
    tallies = ET.fromstring(xml["tallies.xml"])
    for pos, (kind, bins) in enumerate([("surface", SURFACES), ("polar", POLAR_EDGES)], start=4):
        element = ET.Element("filter", id=str(pos + 1), type=kind)
        ET.SubElement(element, "bins").text = " ".join(map(str, bins))
        tallies.insert(pos, element)
    tally = ET.SubElement(tallies, "tally", id=str(TALLY_ID), name=TALLY_NAME)
    ET.SubElement(tally, "filters").text = "5 6"
    ET.SubElement(tally, "scores").text = "current flux"
    ET.SubElement(tally, "estimator").text = "analog"
    return {**xml, "materials.xml": _xml_bytes(materials), "settings.xml": _xml_bytes(settings),
            "tallies.xml": _xml_bytes(tallies)}


def prepared_inputs(cross_sections=None):
    """Return the four input files after matching the index and all pinned neutron data."""
    xml, pins = _reference()
    old_index = Path(ET.fromstring(xml["materials.xml"]).findtext("cross_sections"))
    index = Path(cross_sections or os.environ.get("OPENMC_CROSS_SECTIONS") or old_index).resolve(strict=True)
    _checked_bytes(index, pins[str(old_index)])
    for original, digest in pins.items():
        original = Path(original)
        if original == old_index or not original.is_relative_to(old_index.parent):
            continue
        path = index.parent / original.relative_to(old_index.parent)
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"Nuclear data SHA256 mismatch: {path}")
    return _add_measurement(xml, index)


def verify_prepared_xml(directory):
    """Verify model, settings and tally bytes for readback without opening the data library."""
    directory = Path(directory)
    index = ET.parse(directory / "materials.xml").findtext("cross_sections")
    if not index or not Path(index).is_absolute():
        raise ValueError("Expected an absolute cross-section index in the prepared materials")
    xml, _ = _reference()
    for name, expected in _add_measurement(xml, index).items():
        if (directory / name).read_bytes() != expected:
            raise ValueError(f"Prepared input mismatch: {name}")


def write_inputs(directory, xml):
    directory = Path(directory)
    if directory.is_symlink() or directory.resolve().is_relative_to(REFERENCE):
        raise ValueError(f"Refusing a link or original reference directory: {directory}")
    if directory.exists() and (not directory.is_dir() or any(directory.iterdir())):
        raise ValueError(f"Output must be a new or empty directory: {directory}")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as tmp:
        stage = Path(tmp) / "inputs"
        stage.mkdir()
        for name, raw in xml.items():
            (stage / name).write_bytes(raw)
        verify_prepared_xml(stage)
        # Same-filesystem directory rename publishes all four files together. A directory
        # filled by another caller after the empty check cannot be replaced by rename.
        stage.rename(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write inputs to a new or empty directory")
    parser.add_argument("--cross-sections", type=Path, help="local copy of the original library index")
    args = parser.parse_args()
    try:
        xml = prepared_inputs(args.cross_sections)
        if args.output is not None:
            write_inputs(args.output, xml)
    except (ValueError, OSError, ET.ParseError) as exc:
        parser.exit(1, f"{exc}\n")
    print("Original AAA inputs and nuclear data verified. Tally 5: two surfaces, six polar bins, current and flux.")
    if args.output is not None:
        print(f"Four XML inputs written to {args.output}")


if __name__ == "__main__":
    main()
