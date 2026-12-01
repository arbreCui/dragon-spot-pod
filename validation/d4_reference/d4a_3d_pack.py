"""Location of the D4-A 3-D physics pack (physics.bin/.npz, adjoint.bin, histories_action, evidence) (2026-12-01).

Order: $SPOT_D4A3D_PACK, then the durable copy validation/artifacts/d4a-independent-3d-20261121/pack-20261129
(SHA-256 list in SHA256SUMS.txt), then the original session scratch directory (fallback only).
"""
import os
from pathlib import Path

DURABLE = Path(__file__).resolve().parents[1] / "artifacts" / "d4a-independent-3d-20261121" / "pack-20261129"
LEGACY = Path("${SPOT_SCRATCH}/d4a3d")


def pack_dir():
    env = os.environ.get("SPOT_D4A3D_PACK")
    for p in ([Path(env)] if env else []) + [DURABLE, LEGACY]:
        if (p / "physics.npz").exists() and (p / "histories_action").exists():
            return p
    raise FileNotFoundError("D4-A 3-D physics pack not found (set SPOT_D4A3D_PACK)")


PACK = pack_dir()
