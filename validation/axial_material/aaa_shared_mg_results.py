"""PARTIAL RECONSTRUCTION of the AAA shared-model multigroup results module.

The original aaa_shared_mg_results.py was untracked and was deleted in the
2026-11-24 cleanup of validation/axial_material/. No compiled copy survived,
so its code cannot be recovered. Only the two module constants below are
restored, because aaa_shared_current_planes imports them at module level and
every validation/d4_reference script reaches that import through
d4a_map9_leakage -> aaa_shared_momentum_report -> aaa_shared_momentum_compare.

Each value is pinned to the saved run it describes:
- RUN equals aaa_shared_mg_spot.OUT.parent (aaa_shared_current_planes reads
  RUN / "spot/closed_axial.xsm"; aaa_shared_momentum_compare reads
  SPOT.parent / "momentum_run").
- MG_SEED equals RUN/comparison.json["independent_mg_seed"] and the <seed> in
  RUN/openmc/settings.xml (both 310033 on 2026-11-25).

Every other name the original exported (BASELINE, FUEL, block_draws, ce_inputs,
compare, end_dict, end_scores, error, formal_gate, load_mg, quantiles,
read_spot, shares, ...) is deliberately absent: importing one raises
ImportError instead of running invented code. Rebuild them before rerunning
aaa_shared_wall_amplitude_fuel, aaa_shared_wall_coupled_results or
aaa_endface_model_comparison.
"""

from aaa_shared_mg_spot import OUT as _SPOT

RUN = _SPOT.parent
MG_SEED = 310033


def __getattr__(name):
    raise AttributeError(f"aaa_shared_mg_results.{name} was lost in the 2026-11-24 cleanup and has not been "
                         "reconstructed; only RUN and MG_SEED are available")
