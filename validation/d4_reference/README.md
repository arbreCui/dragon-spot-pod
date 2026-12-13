# D4-A reference and main-line scripts

This directory holds the scripts of the D4-A rank-3 main line and its references: rank-3 input build
(`d4a_rank3_build.py`), runtime build (`d4a_wall_p1_build.py`), frozen-radial probes (`d4a_map20_axial_mesh_probe.py`,
`d4a_probe_balance.py`), coupled Picard maps (`d4a_conserve_maps.py`), the direction-resolved and 3D references
(`d4a_multigroup_*.py`, `d4a_3d_*.py`) and the CE reference (`build_d4a_ce_reference.py`).
The commands and run times are in [SPOT_doc/MAIN_LINE_DETAILS.md](../../SPOT_doc/MAIN_LINE_DETAILS.md) (Section 4), and the
conservative projected radial action is explained in [CONSERVATIVE_RADIAL_ACTION.md](CONSERVATIVE_RADIAL_ACTION.md).

`sh script/spot-env.sh make spot-evidence` reads the saved evidence of the earlier 12-cell CLOSED/9 campaign
([evidence report](d4a_evidence_report.md)); that campaign used the old rank-2 basis and is kept only as a record.

The earlier README of this directory and the `history/` scripts are in the tag
[`legacy-20261213`](https://github.com/arbreCui/dragon-spot-pod/tree/legacy-20261213/validation/d4_reference).
