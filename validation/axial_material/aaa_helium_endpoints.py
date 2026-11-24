"""Score a single updated radial-exchange field against the archived AAA spectra."""

from hashlib import file_digest
import json

import numpy as np

from aaa_full_radial_observables import OUTPUT as FROZEN, serialise
from aaa_live_white_observables import reference, region_observations
from aaa_white_return_binding import NG, read_group
from aaa_white_spectrum_endpoints import ENDS, ce_endpoints, paired_ce_draws
from aaa_white_spectrum_shares import nu_sigma_f


OUTPUT = FROZEN.parent / "aaa-helium-exchange-20261118"
HELIUM = [2, 7]  # gap and central hole, zero based


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def face_score(field, face):
    """Area-integrated outgoing half-space scalar, resolved by end and by region."""
    if face.shape != (32, 49, 8) or not np.isfinite(face).all():
        raise ValueError("Expected all physical faces of one energy group")
    mu, w = field["mu"].astype(float), field["w"].astype(float)
    ends = []
    for sign, z in ((-1, 0), (1, -1)):
        mask = sign * mu > 0
        if np.max(np.abs(face[~mask, z])) > 1e-11*np.max(np.abs(face)):
            raise ValueError("Nonzero incoming vacuum trace")
        ends.append((w[mask] @ face[mask, z]) * field["vol2d"])
    return np.array(ends)


def select_group(full_faces, scale):
    rank = np.empty((NG, 2, 8))
    frozen = np.empty_like(rank)
    for i in range(NG):
        field = read_group(i+1).field
        rank[i] = face_score(field, field["face"][:, 0, :, None] * field["basis"][:, 0].astype(float))
        frozen[i] = face_score(field, full_faces[i])
    rank *= scale
    frozen *= scale
    helium_change = (frozen-rank)[:, :, HELIUM].sum(axis=2)
    order = np.argsort(-helium_change.mean(axis=1), kind="stable")
    if not np.all(helium_change.argmax(axis=0) == order[0]):
        raise ValueError("The two ends select different groups")
    return order, helium_change, rank, frozen


def score_comparison(group, updated_face, updated_scalar, archived_face=None, archived_scalar=None):
    k, fisour, old_norm, _, mats, _, volumes, _ = reference()
    scale = k / (fisour * old_norm)
    previous = json.loads((FROZEN/"observables.json").read_text())
    if digest(FROZEN/"fields.npz") != previous["fields_sha256"]:
        raise ValueError("Unexpected archived spectrum")
    with np.load(FROZEN/"fields.npz", allow_pickle=False) as saved:
        np.testing.assert_array_equal(saved["group"], np.arange(1, NG+1))
        faces, scalars = saved["full_face"], saved["full_scalar"]
    order, he_change, rank, frozen = select_group(faces, scale)
    i = int(order[0])
    if i+1 != group:
        raise ValueError("Updated field is not the largest contributor")
    if archived_face is not None:
        np.testing.assert_allclose(archived_face, faces[i], atol=np.abs(faces[i]).max()*1e-10, rtol=0)
    if archived_scalar is not None:
        np.testing.assert_allclose(archived_scalar, scalars[i], atol=np.abs(scalars[i]).max()*1e-10, rtol=0)
    field = read_group(group).field
    p0 = np.einsum("a,azr->zr", field["w"], 0.5*(updated_face[:, :-1]+updated_face[:, 1:]))
    np.testing.assert_allclose(p0, updated_scalar, rtol=0, atol=1e-11*np.abs(updated_face).max())
    updated = face_score(field, updated_face) * scale
    negative_updated = face_score(field, np.minimum(updated_face, 0)) * scale
    negative_frozen = face_score(field, np.minimum(faces[i], 0)) * scale
    # This replacement is a diagnostic sum. The other 369 group fields remain frozen.
    change = updated-frozen[i]
    baseline_norm = previous["normalization"]["full_radial_global_nufission"]
    changed_norm = baseline_norm+(k/fisour)*np.sum(
        (updated_scalar-scalars[i]).T * volumes * nu_sigma_f(mats)[i])
    if changed_norm <= 0:
        raise ValueError("Invalid normalization for the substituted spectrum")
    frozen_fuel = region_observations(scalars[i].T * volumes * scale)
    updated_fuel = region_observations(updated_scalar.T * volumes * scale)
    ce, draws = paired_ce_draws()
    ce_scores = ce_endpoints()
    ends = {}
    for e, name in enumerate(ENDS):
        p = previous["ends"][name]
        total = frozen[:, e].sum()
        original_increase = total - rank[:, e].sum()
        np.testing.assert_allclose(total, p["outgoing_scalar"]["full_fixed_norm"], rtol=3e-14)
        c = ce_scores[e]["outgoing_scalar"]
        np.testing.assert_allclose(c, ce[e, 0], rtol=5e-13)
        effect = change[e].sum()
        group_increase = (frozen[i, e]-rank[i, e]).sum()
        fuel = {}
        for key in ("fuel_3p125_rings", "fuel_12p5_rings"):
            old = frozen_fuel[e][key]
            new = updated_fuel[e][key]
            base = np.array(p[key]["full_fixed_norm"])
            fuel[key] = dict(frozen_group=old, updated_group=new, group_change_percent=100*(new/old-1),
                             frozen_spectrum=base, substituted_spectrum=base+new-old,
                             spectrum_change_percent=100*(new-old)/base)
        he_effect = change[e, HELIUM].sum()
        negative_change = (negative_updated[e]-negative_frozen[e]).sum()
        ends[name] = dict(
            ce_whole_spectrum=c, rank1_group=rank[i, e], frozen_group=frozen[i, e], updated_group=updated[e],
            regional_change=change[e], group_net_change=effect, frozen_minus_rank1_group=group_increase,
            group_gap_removed_percent=-100*effect/group_increase,
            helium_group_gap_removed_percent=-100*he_effect/he_change[i, e],
            helium_spectrum_gap_removed_percent=-100*he_effect/he_change[:, e].sum(),
            helium_group_coverage_percent=100*he_change[i, e]/he_change[:, e].sum(),
            frozen_minus_rank1_spectrum=original_increase,
            spectrum_gap_removed_percent=-100*effect/original_increase,
            group_strength_change_percent=100*effect/frozen[i, e].sum(),
            sign_check=dict(frozen_negative_strength=negative_frozen[e].sum(),
                            updated_negative_strength_by_region=negative_updated[e],
                            updated_negative_percent_of_signed_strength=100*negative_updated[e].sum()/updated[e].sum(),
                            change_in_positive_part=effect-negative_change, change_in_negative_part=negative_change),
            removed_pp_of_ce=-100*effect/c,
            removed_pp_of_ce_q05_q95={str(length): np.quantile(-100*effect/d[:, e, 0], [.05,.95], method="higher")
                                      for length,d in draws.items()},
            frozen_bias_percent=100*(total/c-1), substituted_bias_percent=100*((total+effect)/c-1),
            substituted_own_norm_bias_percent=100*((total+effect)*old_norm/changed_norm/c-1),
            fuel=fuel)
    return serialise(dict(
        selected_group=group, criterion="Largest signed rank8-minus-rank1 outward strength in regions 3+8, mean of both ends",
        strongest_groups=[dict(group=int(j+1), bottom_top_helium_delta=he_change[j]) for j in order[:5]],
        rank_fields_sha256=previous["fields_sha256"], fuel_regions_1based=[4, 5, 6, 7],
        common_nufission_normalization=old_norm, frozen_full_nufission=baseline_norm,
        group_substituted_nufission=changed_norm, ends=ends))


if __name__ == "__main__":
    fields = OUTPUT / "exchange_fields.npz"
    fingerprint = digest(fields)
    if fingerprint != json.loads((OUTPUT/"exchange_solver.json").read_text())["exchange_fields_sha256"]:
        raise ValueError("Updated field differs from its solve record")
    with np.load(fields, allow_pickle=False) as selected:
        results = score_comparison(int(selected["group"].item()), selected["updated_face"], selected["updated_scalar"],
                                   selected["frozen_face"], selected["frozen_scalar"])
    results["selected_fields_sha256"] = fingerprint
    target = OUTPUT / "endpoints.json"
    stage = target.with_suffix(".json.tmp")
    stage.write_text(json.dumps(results, indent=2, allow_nan=False)+"\n")
    stage.replace(target)
