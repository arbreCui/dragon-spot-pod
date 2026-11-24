"""Measure and validate independent AAA wall-response components, one energy group at a time."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from aaa_g98_open_ports import compute_open_kernel
from aaa_g98_wall_measurement import CHECK_FIELDS, ROOT as PILOT, validate
from aaa_white_return_grid import ART, LAYERED, GroupGrid, load_target_grid

ROOT = ART / "aaa-white-sidewall-370-20261118"
MISSING = tuple(g for g in range(1, 371) if g != 98)


def one_grid(grid, group):
    g = group - 1
    return GroupGrid(grid.mu, grid.w, grid.measure, grid.volume_measure, grid.sigma[g],
                     grid.energy_edges[g:g + 2], grid.group_signatures[g])


def save_response(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, prefix=".part-", delete=False) as tmp:
        try:
            np.savez_compressed(tmp, **values)
            tmp.close()
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def check_id(data, group, grid):
    if data['group'].item() != group or data['group_signature'].item() != grid.group_signature:
        raise ValueError(f"Unmatched response component for group {group}")


def kernels(directory, grid):
    with np.load(LAYERED / 'inputs/inventory.npz', allow_pickle=False) as saved:
        inventory = {k: saved[k] for k in
                     ('planar_widths', 'nom', 'wei', 'entry_surface', 'exit_surface', 'nseg')}
    # Measure high-opacity groups early so both independent scorers can test their quadratures.
    groups = dict.fromkeys((325, 153, 201, 280, *MISSING))
    for group in groups:
        local = one_grid(grid, group)
        path = directory / f'parts/kernel/g{group:03d}.npz'
        if path.is_file():
            with np.load(path, allow_pickle=False) as existing:
                check_id(existing, group, local)
                if existing['kernel'].shape != (32, 6, 48, 14):
                    raise ValueError(f"Malformed kernel for group {group}")
            continue
        if (directory / f'responses/g{group:03d}.npz').exists():
            continue
        kernel = compute_open_kernel(inventory, local.mu, local.w, local.sigma, 3.125, 48)
        save_response(path, dict(kernel=kernel, group=group, group_signature=local.group_signature))
    print('All 369 first-layer responses available', flush=True)


def response_path(directory, group):
    return PILOT / 'response.npz' if group == 98 else directory / f'responses/g{group:03d}.npz'


def pack_available(directory, grid):
    """Publish only groups that pass the pilot checks with their own inputs."""
    for group in MISSING:
        destination = response_path(directory, group)
        if destination.is_file():
            continue
        paths = [directory / f'parts/{stage}/g{group:03d}.npz' for stage in ('kernel', 'holdout', 'positive')]
        if not all(path.is_file() for path in paths):
            continue
        local = one_grid(grid, group)
        with (np.load(paths[0], allow_pickle=False) as first, np.load(paths[1], allow_pickle=False) as held,
              np.load(paths[2], allow_pickle=False) as positive):
            for part in (first, held, positive):
                check_id(part, group, local)
            data = {k: positive[k] for k in (*CHECK_FIELDS, 'orders_json')}
            data.update({k: held[k] for k in ('probe_layers', 'probe_outgoing_16', 'probe_outgoing_32')})
            data.update(group=first['group'], group_signature=first['group_signature'],
                        schema=np.array('AAA-first-layer-directed-v1'), measure=grid.measure,
                        kernel=first['kernel'])
        validate(data, local, group)
        validate_orders(json.loads(data['orders_json'].item()), data)
        save_response(destination, data)


def validate_orders(orders, data):
    for order in ('16', '32'):
        record = orders[order]
        for name, limit in (('directional_outgoing_relative', 5e-12), ('face_layer_relative', 5e-12),
                            ('birth_relative', 5e-12), ('side_in_relative', 5e-12),
                            ('global_relative', 1e-10), ('open_global_relative', 1e-10)):
            if not 0 <= record[name] < limit:
                raise ValueError(f"Independent positive-source {order} point {name} failed")
    for name in ('outgoing_order_difference', 'tally_order_difference'):
        if not 0 <= orders['32'][name] < 5e-12:
            raise ValueError(f"Positive-source quadrature comparison failed: {name}")
    totals = [orders['32'][name] for name in ('birth', 'collision', 'bottom', 'top')]
    np.testing.assert_allclose(totals, [data['check_birth'].item(), data['check_collision'].item(),
                                        *data['check_escape']], rtol=5e-15, atol=0)


def check_all(directory, grid):
    rows = []
    for group in range(1, 371):
        path = response_path(directory, group)
        local = one_grid(grid, group)
        with np.load(path, allow_pickle=False) as data:
            result = validate(data, local, group)
            orders = (json.loads((PILOT/'independent.json').read_text()) if group == 98 else
                      json.loads(data['orders_json'].item()))
            validate_orders(orders, data)
        pulses = result['pulse_relative_errors']
        def pulse_peak(comparisons, levels):
            return max(value for method in comparisons for layer in pulses[method]
                       for value in layer[levels].values())
        pos = result['positive_source']
        lo, hi = result['wall_cross_layer_fraction_range']
        row = dict(group=group, upper_eV=float(local.energy_edges[0]), lower_eV=float(local.energy_edges[1]),
                   response_path=os.path.relpath(path, directory), group_signature=local.group_signature,
                   response_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                   cross_layer_min_fraction=lo, cross_layer_max_fraction=hi,
                   max_layer_distance=result['maximum_measured_layer_difference'],
                   max_held_pulse_relative=pulse_peak(('offset_16','offset_32'), 'all'),
                   max_cross_layer_pulse_relative=pulse_peak(('offset_16','offset_32'), 'other_layers'),
                   max_held_order_relative=pulse_peak(('between_orders',), 'other_layers'),
                   max_face_layer_relative=pos['max_relative_face_layer_balance'],
                   max_directional_relative=pos['max_relative_directional_outgoing'],
                   independent_birth=pos['birth'], independent_collision=pos['collision'],
                   lower_escape=pos['escape_bottom_top'][0], upper_escape=pos['escape_bottom_top'][1],
                   particle_balance_relative=pos['relative_particle_defect'],
                   positive_outgoing_order_relative=orders['32']['outgoing_order_difference'],
                   positive_tally_order_relative=orders['32']['tally_order_difference'],
                   interior_equilibrium_relative=result['interior_equilibrium_max_relative'])
        for k,value in enumerate(pos['max_per_face'],1):
            row[f'face_{k}_max_layer_relative'] = value
        rows.append(row)
    with NamedTemporaryFile(dir=directory, mode='w', newline='', delete=False) as tmp:
        w = csv.DictWriter(tmp, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp.name, directory/'group_checks.csv')
    print(f"{len(rows)} qualified responses; {len(MISSING)} new; group 98 read from the pilot")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['kernels', 'pack', 'check'])
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    grid = load_target_grid()
    {"kernels": kernels, "pack": pack_available, "check": check_all}[args.action](args.root, grid)


if __name__ == '__main__':
    main()
