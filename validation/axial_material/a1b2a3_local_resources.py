"""Live resource checks for the local engineering Host, including retained history."""
import os
from pathlib import Path
import resource
import shutil
import stat
import sys
import time

import preflight_a1b2a3_local as pf

OUTPUT_BOUND = 128 * 2**20
SOURCE_BOUND = 8 * 2**20
RECEIPT_RESERVE = 2**20


def within(path, roots):
    return any(path == root or root in path.parents for root in roots)


def scan(roots, *, allowed_missing=(), exclude=()):
    """Count path occurrences without following symlinks, as the original guard did."""
    pending = list(dict.fromkeys(Path(p) for p in roots))
    allowed_missing = {Path(p) for p in allowed_missing}
    total = count = links = 0
    for path in pending:
        pf.no_symlinks(path)
    while pending:
        path = pending.pop()
        if within(path, exclude):
            continue
        try:
            s = path.lstat()
        except FileNotFoundError:
            pf.need(path in allowed_missing, f'resource path missing: {path}')
            continue
        if stat.S_ISREG(s.st_mode):
            total += s.st_size
            count += 1
        elif stat.S_ISDIR(s.st_mode):
            fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                with os.scandir(fd) as entries:
                    pending.extend(path / entry.name for entry in entries)
            finally:
                os.close(fd)
        elif stat.S_ISLNK(s.st_mode):
            links += 1
        else:
            raise pf.Refusal(f'unsupported resource entry: {path}')
    return dict(bytes=total, regular_files=count, ignored_symlinks=links)


def historical_control_pins(bindings):
    """The original Host's four additional metadata roles, without stale paths."""
    path = pf.ROOT / 'validation/artifacts/axial-material-current-A1-B2-A3-small-axial-engineering-context-20261016-v1/Root_actual_current_B_small_axial_engineering_context_summary.json'
    summary_pin = pf.stable_pin(path)
    pf.need(summary_pin['sha256'] == '47cd609b836be7903bd23384f04e78cd6b5e4d9242380de5ae210bcf79ed39d7',
            'original failed Host metadata changed')
    summary = pf.read_json(summary_pin)
    pins = [summary_pin, bindings['historical_plan']]
    for role in ('source_pin', 'plan_pin', 'independent_Source_review_pin', 'independent_Source_review_tools_pin'):
        old = summary[role]
        current = pf.stable_pin(pf.map_historical(old['path'])[0])
        pf.need(current['sha256'] == old['sha256'] and current['size_bytes'] == old['size_bytes'],
                'original Host source/review metadata content changed')
        pins.append(current)
    return pins


class HostResources:
    """Checks run in the owning Host before, during and after each guarded child."""
    def __init__(self, plan, bindings, historical_plan, *, work, started=None, whole_seconds=1800):
        pf.need(type(whole_seconds) is int and 0 < whole_seconds <= pf.CAPS['whole_seconds'], 'whole cap')
        self.plan, self.bindings, self.historical_plan = plan, bindings, historical_plan
        self.work = Path(work)
        self.started = time.monotonic() if started is None else started
        self.whole_seconds = whole_seconds
        self.bundle = Path(plan['bundle'])
        self.old_bundle = Path(plan['binding_manifest_pin']['path']).parent
        self.future = Path(plan['engineering_output'])
        self.roots = [pf.map_historical(p)[0] for p in historical_plan['complete_joint_roots']]
        pf.need(len(self.roots) == len(set(self.roots)) == 87 and self.future not in self.roots,
                'retain all original 87 roots and add the new output separately')
        self.extra_roots = [self.old_bundle, self.bundle, self.future]
        self.all_roots = self.roots + self.extra_roots
        pf.need(not any(a != b and a in b.parents for a in self.all_roots for b in self.all_roots),
                'overlapping resource roots')
        by_old = {r['historical_path']: r for r in bindings['history']}
        self.external = set()
        for p in historical_plan['explicit_cumulative_metadata_file_pins']:
            row = by_old[p['path']]
            if row['current'] and not within(Path(row['current_path']), self.all_roots):
                self.external.add(Path(row['current_path']))
        self.sources = {Path(p['path']) for p in plan['source_pins'].values()}
        self.sources |= {Path(p['path']) for p in bindings['successor_source'].values()}
        self.external |= {p for p in self.sources if not within(p, self.all_roots)}
        self.dependencies = [*plan['support_pins'].values(), *plan['guard_dependency_pins'],
                             *plan['guard_evidence_pins'], plan['white_fixture_pin'], plan['guard_controls_pin']]
        # Original Host additionally charged its own source, plan and peer receipts.
        self.dependencies.extend(historical_control_pins(bindings))
        self.external |= {Path(p['path']) for p in self.dependencies if not within(Path(p['path']), self.all_roots)}
        self.latest = None

    def check(self):
        elapsed = time.monotonic() - self.started
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)
        pf.need(elapsed < self.whole_seconds and peak < pf.CAPS['rss_mib'] * 2**20,
                'Host elapsed/RSS cap exceeded')
        # Runtime checks use current7, after initial complete hashes have been admitted.
        for row in self.bindings['history']:
            path = Path(row['current_path'])
            pf.no_symlinks(path)
            if row['current'] is None:
                pf.need(not os.path.lexists(path), 'historical absent path reappeared')
            else:
                pf.need(pf.identity(path.lstat()) == row['current']['identity'], f'bound input changed: {path}')
        for pin in [*self.plan['source_pins'].values(), *self.dependencies, self.plan['binding_manifest_pin']]:
            pf.no_symlinks(Path(pin['path']))
            pf.need(pf.identity(Path(pin['path']).lstat()) == pin['identity'], 'Host source current7 changed')
        for pin in self.bindings['runtime']['files'].values():
            pf.need(pf.identity(Path(pin['path']).lstat()) == pin['identity'], 'runtime current7 changed')
        joint = scan(self.roots)
        extras = scan(self.extra_roots, allowed_missing=[self.future])
        external = scan(self.external)
        art = pf.ROOT / 'validation/artifacts'
        history_roots = set(art.glob('axial-material-*')) | set(self.extra_roots)
        history = scan(history_roots, allowed_missing=[self.future])
        pf.need(history_roots == set(art.glob('axial-material-*')) | set(self.extra_roots),
                'dynamic history roots changed during scan')
        output = scan([self.work], allowed_missing=[self.work])
        # Inputs and runtime remain charged in fresh/history but are not Host source.
        source = scan([self.old_bundle, self.bundle], exclude=[self.old_bundle / 'runtime',
            self.old_bundle / 'prepared_inputs', self.bundle / 'smoke', self.bundle / 'smoke_guard_controls'])
        outside_sources = scan(p for p in self.sources if not within(p, [self.old_bundle, self.bundle]))
        unlinked = {}
        for name in os.listdir('/dev/fd'):
            try:
                st = os.fstat(int(name))
            except (ValueError, OSError):
                continue
            if stat.S_ISREG(st.st_mode) and st.st_nlink == 0:
                unlinked[st.st_dev, st.st_ino] = st.st_size
        fresh = joint['bytes'] + extras['bytes'] + external['bytes'] + sum(unlinked.values())
        free = shutil.disk_usage(art).free
        values = dict(fresh_reserved_bytes=fresh + OUTPUT_BOUND + SOURCE_BOUND + RECEIPT_RESERVE,
            history_reserved_bytes=history['bytes'] + pf.CAPS['cold_reserve_bytes'] +
                pf.CAPS['metadata_reserve_bytes'] + pf.CAPS['fresh_bytes'] + RECEIPT_RESERVE,
            own_source_reserved_bytes=source['bytes'] + outside_sources['bytes'] + RECEIPT_RESERVE,
            own_output_bytes=output['bytes'], open_unlinked_bytes=sum(unlinked.values()),
            free_after_reserves_bytes=free - pf.CAPS['cold_reserve_bytes'] - pf.CAPS['fresh_bytes'] - RECEIPT_RESERVE)
        checks = dict(fresh=values['fresh_reserved_bytes'] < pf.CAPS['fresh_bytes'],
            history=values['history_reserved_bytes'] < pf.CAPS['history_bytes'],
            source=values['own_source_reserved_bytes'] < SOURCE_BOUND,
            output=values['own_output_bytes'] < OUTPUT_BOUND,
            free=values['free_after_reserves_bytes'] >= pf.CAPS['free_floor_bytes'])
        self.latest = dict(owner_pid=os.getpid(), elapsed_seconds=elapsed, peak_rss_bytes=peak,
            retained_joint_roots=87, new_engineering_root_additional=True,
            history_roots=len(history_roots), joint=joint, extras=extras, external=external,
            history=history, values=values, checks=checks)
        pf.need(all(checks.values()), f'Host resource admission failed: {self.latest}')
        pf.need(time.monotonic() - self.started < self.whole_seconds, 'Host whole cap after scan')
        return self.latest
