"""Copy the A1-B2-A3 white-marked axial track with both axial ends switched from vacuum to reflective.

Only the two NCODE integers change (1,1 -> 2,2); ZCODE must be 0,0. The source is
read, never written.  python3 make_reflective_track.py SRC DST
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT / "validation/axial_material"))
from snapshot_control_preflight import _open_xsm  # noqa: E402


def main(src, dst):
    src, dst = Path(src), Path(dst)
    with _open_xsm(src) as t:
        off, n, kind = t.root["NCODE"]
        zoff, zn, _ = t.root["ZCODE"]
        assert (n, kind) == (2, 1) and t.integers(off, 2) == (1, 1), "expected vacuum NCODE 1,1"
        assert struct.unpack("<2f", t.read(zoff, zn)) == (0.0, 0.0), "expected ZCODE 0,0"
    data = bytearray(src.read_bytes())
    data[4 * off:4 * off + 8] = struct.pack("<2i", 2, 2)
    with dst.open("xb") as f:
        f.write(data)
    with _open_xsm(dst) as t:
        assert t.integers(t.root["NCODE"][0], 2) == (2, 2)
    print(f"{dst}: NCODE 2,2 (reflective), {sum(a != b for a, b in zip(data, src.read_bytes()))} bytes changed")


if __name__ == "__main__":
    main(*sys.argv[1:3])
