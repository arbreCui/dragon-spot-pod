"""Trace the saved group-80 helium angular equations without a transport iteration."""

from hashlib import file_digest
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from aaa_helium_exchange_solver import ART, GROUP, OUTPUT as INPUT
from aaa_white_return_binding import NZ, read_group


OUTPUT = ART / "aaa-g080-negative-endfaces-20261118"
HELIUM = (2, 7)  # zero-based radial indices


def helium_sources(field, face, scalar, radial_loss, region):
    """Directional sources in native units on 48 physical cells, with signs on the RHS."""
    if region + 1 == field["white_row"].item():
        raise ValueError("The original angular white-wall term acts in another region")
    cell = 0.5 * (face[:, 1:, region] + face[:, :-1, region])
    moments = field["dn"] @ cell
    np.testing.assert_allclose(moments[0], scalar[:, region], atol=1e-13, rtol=1e-11)
    mat = field["mat"][:, region]
    sigma = field["total"][mat].astype(float)
    external = field["mn"] @ field["qext"][0, :, :, region]
    scatter = field["mn"] @ (field["sgas"][mat].T * moments)
    radial = -field["mn"][:, :1] * radial_loss[:, region]
    return sigma, np.stack((external, scatter, radial), axis=-1)


def trace(field, angle, region, face, sigma, sources):
    """Transport the three saved source terms separately from the remote vacuum face."""
    mu = float(field["mu"][angle])
    h = field["vol1d"].astype(float)
    if np.any(sigma <= 0):
        raise ValueError("Positive total cross section required for this saved-field control")
    tau = sigma * h / abs(mu)
    dd_pass = (1 - tau/2) / (1 + tau/2)
    exp_pass = np.exp(-tau)
    dd_source = (h / abs(mu)) / (1 + tau/2)
    exp_source = -np.expm1(-tau) / sigma
    if mu < 0:
        order = np.arange(NZ-1, -1, -1)
        incoming, outgoing = face[angle, 1:, region], face[angle, :-1, region]
    else:
        order = np.arange(NZ)
        incoming, outgoing = face[angle, :-1, region], face[angle, 1:, region]
    if incoming[order[0]] != 0:
        raise ValueError("Expected the saved vacuum boundary")
    q = sources[angle]
    total = q.sum(axis=1)
    dd_components, exp_components = np.zeros(3), np.zeros(3)
    local_dd = dd_pass * incoming + dd_source * total
    local_exp = exp_pass * incoming + exp_source * total
    whole_dd, whole_exp = np.empty(NZ), np.empty(NZ)
    exp_ledger_peak = 0.0
    for z in order:
        exp_in = exp_components.sum()
        dd_components = dd_pass[z]*dd_components + dd_source[z]*q[z]
        exp_components = exp_pass[z]*exp_components + exp_source[z]*q[z]
        whole_dd[z], whole_exp[z] = dd_components.sum(), exp_components.sum()
        # The exact cell average for a constant directional source independently
        # verifies streaming + total collisions = integrated source.
        mean_factor = -np.expm1(-tau[z]) / tau[z]
        average = mean_factor * exp_in + (1-mean_factor)*total[z]/sigma[z]
        defect = abs(mu)*(whole_exp[z]-exp_in) + h[z]*(sigma[z]*average-total[z])
        exp_ledger_peak = max(exp_ledger_peak, abs(defect))
    np.testing.assert_allclose(whole_dd, outgoing, rtol=1e-10, atol=2e-13)
    np.testing.assert_allclose(local_dd, outgoing, rtol=1e-10, atol=2e-13)
    if exp_ledger_peak > 1e-11*h.max()*max(np.abs(q).max(),np.abs(total).max()):
        raise ValueError("Same-source exponential sweep failed cell balance")
    terminal = order[-1]
    negative = lambda values: (order[values[order] < 0] + 1).tolist()
    ext, scatter, radial = q[terminal]
    return dict(
        min_dd_inflow_factor=float(dd_pass.min()), max_dd_inflow_factor=float(dd_pass.max()),
        cell_ids_in_travel_order_negative_source=negative(total),
        cell_ids_in_travel_order_negative_outgoing=negative(outgoing),
        cell_ids_in_travel_order_negative_exp_outgoing=negative(whole_exp),
        terminal_cell=int(terminal+1), incoming_face=float(incoming[terminal]),
        outgoing_face=float(outgoing[terminal]), cell_average=float((incoming[terminal]+outgoing[terminal])/2),
        terminal_source=dict(external=float(ext), self_scatter=float(scatter), radial_exchange=float(radial),
                             original_white_wall=0., total=float(total[terminal])),
        terminal_dd_inflow_factor=float(dd_pass[terminal]), terminal_exp_inflow_factor=float(exp_pass[terminal]),
        terminal_dd_outgoing_from_inflow=float(dd_pass[terminal]*incoming[terminal]),
        terminal_dd_outgoing_from_external_and_self=float(dd_source[terminal]*(ext+scatter)),
        terminal_dd_outgoing_from_radial=float(dd_source[terminal]*radial),
        terminal_minimum_total_source_for_nonnegative_dd_out=float(
            -dd_pass[terminal]*incoming[terminal]/dd_source[terminal]),
        exp_one_cell_same_inflow=float(local_exp[terminal]), exp_all_cells_same_sources=float(whole_exp[terminal]),
        dd_all_cells_source_contributions=dd_components.tolist(), exp_all_cells_source_contributions=exp_components.tolist(),
        max_abs_dd_replay_error=float(np.max(np.abs(whole_dd-outgoing))), max_abs_exp_cell_balance=exp_ledger_peak)


def analyze():
    archived = read_group(GROUP)
    f = archived.field
    report = json.loads((INPUT/"exchange_solver.json").read_text())
    path = INPUT/"exchange_fields.npz"
    with path.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    if report["capture_sha256"] != archived.field_sha256 or report["exchange_fields_sha256"] != digest:
        raise ValueError("Selected source and angular fields do not match the saved solve")
    rows = []
    negative = {}
    next_ordinate = {}
    with np.load(path, allow_pickle=False) as saved:
        if saved["group"].item() != GROUP:
            raise ValueError("Expected group 80")
        updated = saved["updated_face"]
        for end, sign, z in (("bottom",-1,0), ("top",1,-1)):
            mask = (sign * f["mu"] > 0)[:, None] & (updated[:,z] < 0)
            negative[end] = np.argwhere(mask)
            if len(negative[end]) != 6 or set(negative[end][:,1]) != set(HELIUM):
                raise ValueError("Saved end-face negative observations differ")
            next_ordinate[end] = []
            for r in HELIUM:
                last_mu = np.max(np.abs(f["mu"][mask[:, r]]))
                outward = sign*f["mu"]
                larger = np.flatnonzero(outward > last_mu)
                a = larger[np.argmin(outward[larger])]
                next_ordinate[end].append(dict(radial_region=r+1, direction_1based=int(a+1),
                                                mu=float(f["mu"][a]), outgoing=float(updated[a,z,r])))
        for mode in ("frozen", "updated"):
            face, scalar = (saved[f"{mode}_{key}"] for key in ("face","scalar"))
            if mode == "frozen":
                radial_loss = f["radial2d"][:, f["mat1d"]-1].T * scalar
            else:
                radial_loss = scalar @ saved["radial_C"].T
            for region in HELIUM:
                sigma, sources = helium_sources(f,face,scalar,radial_loss,region)
                for end, indices in negative.items():
                    for angle, r in indices:
                        if r != region:
                            continue
                        row = trace(f,angle,region,face,sigma,sources)
                        row.update(end=end, model=mode, radial_region=region+1, direction_1based=int(angle+1),
                                   mu=float(f["mu"][angle]), sigma_t_at_end=float(sigma[row["terminal_cell"]-1]))
                        rows.append(row)
    return dict(
        group=GROUP, capture_sha256=archived.field_sha256, fields_sha256=digest,
        method="Trace from the remote vacuum boundary. External, self-scatter and radial source terms stay at their saved values for both axial propagators.",
        indexing="Cells 1..48 from bottom to top; directions are the native one-based SN32 ordinates.",
        integrated_source_contributions_order=["external", "self_scatter", "radial_exchange"],
        next_larger_outward_cosine=next_ordinate,
        scope="No group iteration or clipping. The frozen-source exponential comparison changes only propagation; it does not update scattering or radial exchange.",
        directions=rows)


if __name__ == "__main__":
    result = analyze()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", dir=OUTPUT, delete=False) as scratch:
        scratch.write(json.dumps(result, indent=2, allow_nan=False)+"\n")
    Path(scratch.name).replace(OUTPUT/"sources.json")
