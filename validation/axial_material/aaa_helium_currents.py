"""Reconstruct AAA radial interface currents from saved 2-D fields and original rays.

Currents include the cylindrical interface measure per unit axial length.  Interface
i is between outside region i and inside region i+1.  Positive net is outward.
"""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import xml.etree.ElementTree as ET

import numpy as np
from aaa_white_return_binding import read_group
from aaa_white_return_grid import ART, RAYS_SHA, track_geometry
from qualified_snapshot_ingestion import list_handles
from snapshot_control_preflight import _open_xsm


MAP = ART / "axial-material-production-qualified-AB-rank1-factor-cache-20261007/AAA/map012"
INVENTORY = ART / "axial-material-AAA-white-trace-refined-layered-input-pilot-20261005/inputs/current_inventory.npz"
OUT = ART / "aaa-helium-exchange-20261118"
ENDS_RUN = ART / "aaa-ce-endface-run-20261118"


def digest(path):
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def reference_plane_data(group):
    archive = MAP / "candidate_radial.xsm"
    fingerprint = json.loads((MAP / "result.json").read_text())["sha256"][archive.name]
    if digest(archive) != fingerprint:
        raise ValueError("Original solved plane archive identity differs")
    f = read_group(group).field
    planes = []
    with _open_xsm(archive) as a:
        def directory(d, name, size, index):
            return a.directory(list_handles(a, d, name, size)[index][0])
        def record(d, name, dtype):
            offset, words, _ = d[name]
            return np.frombuffer(a.read(offset, words), dtype)
        def saved(d, name):
            offset, words, kind = list_handles(a, d, name, 370)[group-1]
            if kind != 4 or words != 28:
                raise ValueError("Unexpected archived group array")
            return np.frombuffer(a.read(offset, words), "<f8")
        for i in range(3):
            tr = directory(a.root, "TRACK", 3, i)
            fd = directory(a.root, "FLUX", 3, i)
            auth = a.directory(fd["SPOT-R64"][0])
            si = directory(directory(a.root, "SYSTEM", 3, i), "GROUP", 370, group-1)
            np.testing.assert_array_equal(record(tr, "KEYFLX", "<i4"), np.arange(1, 9))
            np.testing.assert_array_equal(record(tr, "KEYCUR$MCCG", "<i4"), np.arange(9, 15))
            np.testing.assert_array_equal(record(tr, "BC-REFL+TRAN", "<i4"), np.arange(1, 7))
            np.testing.assert_array_equal(record(tr, "ALBEDO", "<f4"), np.ones(6))
            sig = record(si, "DRAGON-TXSC", "<f4")[1:].astype(float)
            scat = record(si, "SPOT-S0-PHYS", "<f4")[1:].astype(float)
            np.testing.assert_array_equal(sig, f["total"][f["mat"][16*i]])
            np.testing.assert_array_equal(scat, f["sgas"][f["mat"][16*i], 0])
            leak = record(fd, "LEAK1D64", "<f8")[group-1]
            phi = saved(auth, "FLUX")
            ext = saved(auth, "SOUR")
            np.testing.assert_array_equal(ext[8:], np.zeros(6))
            # The radial solve has a prescribed axial removal on the source side.
            q = ext[:8] + (scat-leak)*phi[:8]
            net = f["radial2d"][:, i]*phi[:8]
            np.testing.assert_allclose(q-sig*phi[:8], net, rtol=1e-6, atol=3e-11*np.max(abs(phi)))
            planes.append(dict(phi=phi, q=q, total=sig, net=net, ext=ext[:8]))
    return planes, fingerprint


def ray_response(total):
    """Ray-segment recurrence with exact attenuation for each of the 14 input columns."""
    with np.load(INVENTORY) as a:
        track_geometry(a)  # check all signs, widths and weights against the original ray records
        n, reg, h = a["nseg"], a["nom"], a["h2"]
        wt, sec, polar_weight, stored = (a[key] for key in ("wei","zmu","wzmu","weights"))
    outward = np.zeros((7, 14))
    inward = np.zeros_like(outward)
    volume_integral = np.zeros((8, 14))
    side_current = np.zeros((6, 14))
    track = np.arange(len(n))
    for reverse in (False, True):
        first = n-1 if reverse else 0
        entry = -reg[track, first]-1
        last = 0 if reverse else n-1
        exit_face = -reg[track, last]-1
        for tilt, pw in zip(sec, polar_weight, strict=True):
            weight = wt * pw
            state = np.eye(14)[8+entry]
            for j in range(1, int(n.max())-1):
                active = track[j<n-1]
                loc = n[active]-1-j if reverse else np.full(active.size, j)
                radial = reg[active, loc]-1
                nxt = reg[active, loc+(-1 if reverse else 1)]-1
                length = tilt*h[active,loc]
                sigma = total[radial]
                optical = length*sigma
                beta = -np.expm1(-optical)/sigma
                own_integral = (length-beta)/sigma
                short = optical < .001
                x = optical[short]
                own_integral[short] = length[short]**2*(.5-x/6+x*x/24-x**3/120)
                unit = np.eye(14)[radial]
                incoming = state[active]
                integrated = beta[:,None]*incoming + own_integral[:,None]*unit
                np.add.at(volume_integral,radial,weight[active,None]*integrated)
                leaving = incoming*np.exp(-optical)[:,None] + beta[:,None]*unit
                state[active] = leaving
                interior = nxt >= 0
                if np.any(np.abs(nxt[interior]-radial[interior]) != 1):
                    raise ValueError("Nonadjacent ring crossing in original track")
                for selected, sums in ((interior & (radial>nxt),outward),(interior & (radial<nxt),inward)):
                    np.add.at(sums,np.minimum(radial,nxt)[selected],weight[active[selected],None]*leaving[selected])
            np.add.at(side_current, exit_face, weight[:,None]*state)
    return volume_integral, side_current, outward, inward, stored


def select(currents):
    return [float(currents[i-1]) for i in (2,3,7)]


def archived_spectrum_ledger():
    """Infer net currents at nested interfaces from the eight saved radial losses."""
    net_loss = np.empty((370, 3, 8))
    rhs = np.empty_like(net_loss)
    with _open_xsm(MAP / "candidate_radial.xsm") as a:
        def scalars(handles, group):
            offset, size, kind = handles[group]
            if (size,kind) != (28,4):
                raise ValueError("Unexpected radial coordinates in the full archive")
            return np.frombuffer(a.read(offset,size),"<f8")[:8]
        phi, source, leak = [], [], []
        for off, _, _ in list_handles(a,a.root,"FLUX",3):
            plane = a.directory(off)
            authority = a.directory(plane["SPOT-R64"][0])
            phi.append(list_handles(a,authority,"FLUX",370))
            source.append(list_handles(a,authority,"SOUR",370))
            leak.append(np.frombuffer(a.read(*plane["LEAK1D64"][:2]),"<f8"))
        for g in range(370):
            f = read_group(g+1).field
            area = f["vol2d"].astype(float)
            for i in range(3):
                u = scalars(phi[i],g)
                q = scalars(source[i],g)
                mat = f["mat"][16*i]
                used_scatter = f["sgas"][mat,0].astype(float)-leak[i][g]
                net_loss[g,i] = area*u*f["radial2d"][:,i]
                rhs[g,i] = area*(q+(used_scatter-f["total"][mat])*u)
    # Use the maximum regional loss across the whole spectrum as a scale here:
    # a transparent or almost balanced plane need not have appreciable loss.
    rel = np.max(np.abs(net_loss-rhs))/np.max(np.abs(net_loss))
    if rel > 2e-6:
        raise ValueError("Saved radial loss and return-source balance disagree")
    net = np.cumsum(net_loss[:,:,::-1],axis=-1)[:,:,::-1][:,:,1:]
    all_plane = net_loss.sum(axis=-1)
    spectrum = dict(energy_groups=370,planes=3,method="Outward current = cumulative archived net radial loss of all inner rings; this determines only the signed difference",
                area_loss_from_source_equation_discrepancy_over_spectrum_peak=float(rel),
                peak_all_region_loss_over_peak_sum_abs=float(np.max(abs(all_plane))/np.max(abs(net_loss).sum(axis=-1))),
                all_energy_outward_by_plane=[select(row) for row in net.sum(axis=0)],
                outward_positive_groups_by_plane=[[int(n) for n in select(row)] for row in np.sum(net>0,axis=0)],
                outward_negative_groups_by_plane=[[int(n) for n in select(row)] for row in np.sum(net<0,axis=0)])
    return spectrum, net


def updated_ledgers(group, planes, fields, volume_action, side_action, outward_action, inward_action, stored):
    """Independently replay crossings implied by the new scalar fields at all 48 heights."""
    with np.load(fields, allow_pickle=False) as data:
        if int(data["group"].item()) != group:
            raise ValueError("Radial current replay group and updated field group differ")
        scalar = data["updated_scalar"]
        h = data["radial_H"]
        radial = data["radial_C"]
        native_j = data["white_outgoing_from_source"]
        saved_q = data["updated_MOC_source"]
        saved_wall = data["updated_MOC_boundary"]
        np.testing.assert_array_equal(data["reference_phi"],[p["phi"][:8] for p in planes])
        np.testing.assert_array_equal(data["reference_source"],[p["ext"] for p in planes])
    if scalar.shape != (48,8) or h.shape != (8,8) or radial.shape != (8,8):
        raise ValueError("Incorrect updated field or collision response")
    # The source in the auxiliary radial flight is H phi.  It is distinct from
    # the fixed external group source of the axial equations.
    q = scalar @ h.T
    np.testing.assert_array_equal(h-radial,np.diag(planes[0]["total"]))
    np.testing.assert_allclose(q,saved_q,rtol=1e-12,atol=1e-14*np.max(abs(q)))
    wall = side_action / stored[8:,None]
    j = np.linalg.solve(np.eye(6)-wall[:,8:],wall[:,:8])
    j_error = np.max(abs(j-native_j))/np.max(abs(native_j))
    wall_error = np.max(abs(q@j.T-saved_wall))/np.max(abs(saved_wall))
    if max(j_error,wall_error) > 2e-6:
        raise ValueError("Independent white closure differs from native closure")
    auxiliary = np.column_stack((q, q @ j.T))
    replayed = auxiliary @ volume_action.T / stored[:8]
    np.testing.assert_allclose(replayed,scalar,rtol=2e-6,atol=2e-8*np.max(abs(scalar)))
    plus = auxiliary @ outward_action.T
    minus = auxiliary @ inward_action.T
    net = plus-minus
    used = (scalar @ radial.T)*stored[:8]
    target = np.cumsum(used[:,::-1],axis=1)[:,::-1][:,1:]
    gross = np.max(abs(plus)+abs(minus),axis=1)
    relative = np.max(np.abs(net-target),axis=1)/gross
    if np.max(relative) > 5e-6:
        raise ValueError("Updated radial action and internal currents disagree")
    return dict(exchange_fields_sha256=digest(fields),
                auxiliary_source_definition="H phi; internally inferred from the updated scalar, with closed original white sides",
                formula="Surface j between j and j+1, positive radially outward; J_j=sum_{r>j} area_r*(C phi)_r",
                negative_auxiliary_source_regions=int(np.count_nonzero(q<0)),
                negative_replayed_partial_currents=int(np.count_nonzero(plus<0)+np.count_nonzero(minus<0)),
                white_source_to_wall_matrix_discrepancy_over_peak=float(j_error),
                maximum_updated_wall_amplitude_mismatch_over_peak=float(wall_error),
                maximum_scalar_mismatch_over_peak=float(np.max(abs(replayed-scalar))/np.max(abs(scalar))),
                maximum_net_mismatch_over_gross=float(np.max(relative)),
                cells_3p125cm={str(z+1):dict(outgoing=select(plus[z]),incoming=select(minus[z]),
                    net_outward=select(net[z]),inferred_net_from_updated_radial_loss=select(target[z]),
                    integrated_radial_loss_all_regions=float(used[z].sum()),
                    sum_abs_regional_radial_loss=float(np.abs(used[z]).sum())) for z in range(48)})


def report(group=80, exchange_fields=None):
    planes, plane_digest = reference_plane_data(group)
    spectrum, spectrum_net = archived_spectrum_ledger()
    spectrum["selected_group_net_by_plane"] = [select(row) for row in spectrum_net[group-1]]
    vol, side, plus, minus, stored = ray_response(planes[0]["total"])
    ref = {}
    for i,plane in enumerate(planes):
        np.testing.assert_array_equal(plane["total"],planes[0]["total"])
        phi = plane["phi"]
        inputs = np.r_[plane["q"],phi[8:]]
        jout, jin = plus @ inputs, minus @ inputs
        expected = np.cumsum((stored[:8]*plane["net"])[::-1])[::-1][1:]
        np.testing.assert_allclose(expected,spectrum_net[group-1,i],rtol=2e-12,atol=0)
        net = jout-jin
        scale = np.max(np.abs(inputs[8:]))
        row = dict(
            outgoing=select(jout), incoming=select(jin), net_outward=select(net),
            inferred_net_from_saved_radial_loss=select(expected),
            maximum_partial_net_mismatch_over_max_gross=float(np.max(abs(net-expected))/np.max(jout+jin)),
            replay_scalar_max_relative=float(np.max(abs(vol@inputs/stored[:8]-phi[:8]))/np.max(phi[:8])),
            replay_wall_max_relative=float(np.max(abs(side@inputs/stored[8:]-phi[8:]))/scale))
        if (row["maximum_partial_net_mismatch_over_max_gross"] > 1e-6
                or max(row["replay_scalar_max_relative"],row["replay_wall_max_relative"]) > 2e-6):
            raise ValueError("Independent crossing replay does not match the archived radial plane")
        ref[str(i+1)] = row
    f = read_group(group).field
    with np.load(ART/"aaa-original-wall-full-radial-20261118/fields.npz") as source:
        frozen_full = source["full_scalar"][group-1]
    cells = {}
    for r,anchor in (("rank1",f["flux"][0,0]),("full",frozen_full)):
        sink = anchor*f["vol2d"]*f["radial2d"][:,f["mat1d"]-1].T
        outward = np.cumsum(sink[:,::-1],axis=1)[:,::-1]
        # With a perfectly closed outer wall an all-rings sum must vanish.
        # Keep the inconsistency of the frozen coefficient; do not redistribute it.
        cells[r]=dict(bottom_inner_sum_net=select(outward[0,1:]),top_inner_sum_net=select(outward[-1,1:]),
                      bottom_all_region_radial_loss=float(outward[0,0]),top_all_region_radial_loss=float(outward[-1,0]),
                      bottom_all_region_loss_over_sum_abs=float(outward[0,0]/np.sum(abs(sink[0]))),
                      top_all_region_loss_over_sum_abs=float(outward[-1,0]/np.sum(abs(sink[-1]))))
    tallies = ET.parse(ENDS_RUN/"tallies.xml").getroot()
    geom = ET.parse(ENDS_RUN/"geometry.xml").getroot()
    by_surface = {s.get("id"):s.get("type") for s in geom.findall("surface")}
    scored = {int(id_):by_surface[id_] for t in tallies.findall("filter") if t.get("type")=="surface"
              for id_ in t.findtext("bins").split()}
    if set(scored.values())!={"z-plane"}:
        raise ValueError("CE tally range differs")
    result=dict(group=group, radial_map_archive_sha256=plane_digest, physical_rays_sha256=RAYS_SHA,
                inventory_sha256=digest(INVENTORY), coordinate_order_outer_inner=[[2,3],[3,4],[7,8]],
                current_units="Original radial amplitude, area-integrated per unit axial length; outward means inside ring to outside ring",
                measurement="Analytic segment replay of the original 2-D MOC inputs on native 4-polar quadrature; solved archive has six external wall amplitudes and eight regional means",
                november_ce_scored_surfaces=scored,archived_370_group_interface_nets=spectrum,
                radial_planes_50cm=ref,frozen_3p125cm_end_cells=cells)
    if exchange_fields:
        result["updated_exchange"] = updated_ledgers(group,planes,exchange_fields,vol,side,plus,minus,stored)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group",type=int,default=80)
    parser.add_argument("--exchange-fields",type=Path,help="Saved comparison state for independent interface-current checks")
    args=parser.parse_args()
    saved=OUT/"exchange_fields.npz"
    exchange=args.exchange_fields or (saved if args.group==80 and saved.exists() else None)
    result=report(args.group,exchange)
    OUT.mkdir(exist_ok=True)
    with NamedTemporaryFile(mode="w",dir=OUT,delete=False) as stage:
        stage.write(json.dumps(result,indent=2,allow_nan=False)+"\n")
    Path(stage.name).replace(OUT/f"interface_g{args.group:03d}.json")
