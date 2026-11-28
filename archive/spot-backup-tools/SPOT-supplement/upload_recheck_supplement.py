#!/usr/bin/env python3
"""Upload only this new, exact supplement to the existing private release.

Three workers, one exclusive local lock, immutable receipts, exact-object reuse.
Original 474 assets are never uploaded, replaced or deleted. Only an unverified
new starter with the same plan's prior local intent can be retired for resume.
"""
import concurrent.futures
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import threading
import time

BASE = Path(__file__).resolve().parent
PLAN = BASE / 'RECHECK_SUPPLEMENT_UPLOAD_PLAN.json'
ORIGINAL_PROOF = BASE.parent / 'POST_PUBLISH_VERIFICATION.json'
REPO = 'arbreCui/dragon-reset-backup-20261014'
TAG = 'spot-snapshot-20261016'
RELEASE_ID = 414113775
MAX_ASSET = 128 * 1024 * 1024
MAX_CONTROL = 8 * 1024 * 1024
BLOCK = 4 * 1024 * 1024
SHA = re.compile(r'[0-9a-f]{64}\Z')
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]*\Z')
OUTPUT_LOCK = threading.Lock()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def emit(value):
    with OUTPUT_LOCK:
        print(json.dumps(value, ensure_ascii=False), flush=True)


def save_new(path, value):
    with path.open('x', encoding='utf-8') as out:
        json.dump(value, out, ensure_ascii=False, indent=2)
        out.write('\n')
        out.flush()
        os.fsync(out.fileno())


def pin(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns]


def read_json(path):
    require(not path.is_symlink(), 'Control must not be a symlink')
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(fd, 'rb') as source:
        before = os.fstat(source.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size <= MAX_CONTROL,
                'Expected a small regular control')
        data = source.read(MAX_CONTROL + 1)
        require(len(data) == before.st_size and pin(os.fstat(source.fileno())) == pin(before),
                'Control changed during read')
    return json.loads(data), {'path': str(path), 'size_bytes': len(data),
                              'sha256': hashlib.sha256(data).hexdigest(), 'stat7': pin(before)}


def relative(value):
    require(isinstance(value, str) and value and '\\' not in value and '\x00' not in value and
            not value.startswith('/') and all(x not in ('', '.', '..') for x in value.split('/')) and
            PurePosixPath(value).as_posix() == value, 'Unsafe supplement path')
    return value


def file_path(row):
    path = BASE
    for part in relative(row['path']).split('/'):
        path /= part
        require(not path.is_symlink(), 'Supplement path contains a symlink')
    return path


def row_record(row):
    require(isinstance(row, dict), 'Asset record is not an object')
    path = relative(row.get('path'))
    name, size, sha = row.get('asset_name'), row.get('size_bytes'), row.get('sha256')
    require(isinstance(name, str) and NAME.fullmatch(name) and PurePosixPath(path).name == name,
            'Unsafe asset name/path')
    require(type(size) is int and 0 <= size <= MAX_ASSET and
            isinstance(sha, str) and SHA.fullmatch(sha), 'Invalid asset size/SHA')
    return {'path': path, 'asset_name': name, 'size_bytes': size, 'sha256': sha}


def baseline_records(proof):
    require(proof.get('passed') is True and proof.get('repository') == REPO and
            proof.get('repository_private') is True and proof.get('tag') == TAG and
            proof.get('release_id') == RELEASE_ID and proof.get('release_draft') is False and
            proof.get('expected_asset_count') == 474 and proof.get('actual_asset_count') == 474,
            'Original published 474-asset proof is invalid')
    rows = proof.get('files')
    require(isinstance(rows, list) and len(rows) == 474, 'Original 474 proof is incomplete')
    result = {}
    for item in rows:
        name = item.get('asset_name')
        require(isinstance(name, str) and NAME.fullmatch(name) and name not in result and
                item.get('passed') is True and type(item.get('size_bytes')) is int and
                isinstance(item.get('sha256'), str) and SHA.fullmatch(item['sha256']) and
                type(item.get('remote_asset_id')) is int and item['remote_asset_id'] > 0 and
                item.get('remote_state') == 'uploaded' and item.get('remote_size') == item['size_bytes'] and
                item.get('remote_digest') == 'sha256:' + item['sha256'], 'Malformed original asset proof')
        result[name] = {'asset_name': name, 'size_bytes': item['size_bytes'],
                        'sha256': item['sha256'], 'remote_asset_id': item['remote_asset_id']}
    return result


def planned_records(plan, baseline, original_sha):
    require(plan.get('repository') == REPO and plan.get('tag') == TAG and
            plan.get('release_id') == RELEASE_ID, 'Wrong supplement repository/tag/release id')
    if 'original_474_sha256' in plan:
        require(plan['original_474_sha256'] == original_sha, 'Wrong original-474 proof binding')
    rows = plan.get('files')
    require(isinstance(rows, list) and rows, 'Empty supplement plan')
    result = {}
    for item in rows:
        row = row_record(item)
        name = row['asset_name']
        require(name not in baseline, 'Supplement may not touch an original 474 asset')
        require(name not in result, 'Duplicate supplement asset')
        result[name] = row
    return result


def env():
    value = os.environ.copy()
    value['GH_PROMPT_DISABLED'] = '1'
    return value


def api(endpoint, journal):
    for attempt in range(3):
        start = time.monotonic()
        item = {'method': 'GET', 'endpoint': endpoint, 'attempt': attempt + 1, 'utc': utc()}
        try:
            result = subprocess.run(['gh', 'api', '-H', 'Accept: application/vnd.github+json', endpoint],
                                    capture_output=True, timeout=90, env=env())
            item.update(returncode=result.returncode, elapsed_seconds=time.monotonic() - start,
                        response_sha256=hashlib.sha256(result.stdout).hexdigest(),
                        stderr=result.stderr.decode('utf-8', 'replace')[-2000:])
            journal.append(item)
            if result.returncode == 0:
                return json.loads(result.stdout)
        except subprocess.TimeoutExpired:
            item.update(returncode=None, timed_out=True, elapsed_seconds=time.monotonic() - start)
            journal.append(item)
        if attempt < 2:
            time.sleep(5 * (attempt + 1))
    raise RuntimeError('GET API failed after 3 bounded attempts: ' + endpoint)


def pages(endpoint, journal):
    rows = []
    for number in range(1, 1001):
        page = api(endpoint + '?per_page=100&page=' + str(number), journal)
        require(isinstance(page, list) and len(page) <= 100, 'Invalid paginated response')
        rows.extend(page)
        if len(page) < 100:
            return rows
    raise ValueError('API pagination bound exceeded')


def published_release(journal):
    repo = api('repos/' + REPO, journal)
    require(repo.get('full_name') == REPO and repo.get('private') is True and
            repo.get('visibility') == 'private' and repo.get('archived') is False,
            'Backup repository must remain active and PRIVATE')
    releases = pages('repos/' + REPO + '/releases', journal)
    matching = [x for x in releases if x.get('tag_name') == TAG]
    require(len(matching) == 1 and matching[0].get('id') == RELEASE_ID,
            'Expected unique release id/tag not found')
    release = api('repos/' + REPO + '/releases/' + str(RELEASE_ID), journal)
    require(release.get('id') == RELEASE_ID and release.get('tag_name') == TAG and
            release.get('draft') is False and release.get('prerelease') is False,
            'The exact backup release must already be published')
    return release


def remote_map(journal):
    rows = pages('repos/' + REPO + '/releases/' + str(RELEASE_ID) + '/assets', journal)
    result = {}
    for row in rows:
        name = row.get('name')
        require(isinstance(name, str) and name not in result, 'Duplicate/invalid remote asset name')
        result[name] = row
    return result


def exact_remote(actual, expected, check_id=None):
    return bool(actual and actual.get('state') == 'uploaded' and
                actual.get('name') == expected['asset_name'] and
                actual.get('size') == expected['size_bytes'] and
                actual.get('digest') == 'sha256:' + expected['sha256'] and
                (check_id is None or actual.get('id') == check_id))


def verify_original(baseline, remote):
    for name, row in baseline.items():
        require(exact_remote(remote.get(name), row, row['remote_asset_id']),
                'Original asset changed or missing: ' + name)


def verify_union(baseline, planned, remote):
    verify_original(baseline, remote)
    require(set(remote) == set(baseline) | set(planned), 'Unexpected/missing server asset in final union')
    for name, row in planned.items():
        require(exact_remote(remote.get(name), row), 'Supplement server size/state/SHA mismatch: ' + name)


def can_repair(old, row, intent, plan_sha, baseline, lock_held):
    return bool(lock_held and row['asset_name'] not in baseline and old and
                old.get('name') == row['asset_name'] and old.get('size') == row['size_bytes'] and
                old.get('state') == 'starter' and not old.get('digest') and
                type(old.get('id')) is int and old['id'] > 0 and
                old['id'] not in {x['remote_asset_id'] for x in baseline.values()} and
                intent and intent.get('intent_only') is True and intent.get('repository') == REPO and
                intent.get('tag') == TAG and intent.get('release_id') == RELEASE_ID and
                intent.get('plan_sha256') == plan_sha and intent.get('file') == row)


def stable_file_hash(path, row):
    require(not path.is_symlink(), 'Payload is a symlink')
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(fd, 'rb') as source:
        before = os.fstat(source.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size == row['size_bytes'], 'Payload type/size mismatch')
        h = hashlib.sha256()
        for block in iter(lambda: source.read(BLOCK), b''):
            h.update(block)
        require(h.hexdigest() == row['sha256'] and pin(os.fstat(source.fileno())) == pin(before),
                'Payload full SHA256 or identity mismatch')
    return pin(before)


def upload_one(row, baseline, planned, plan_sha, receipts, cancelled):
    journal, started = [], time.monotonic()
    name = row['asset_name']
    intent_path = receipts / (name + '.UPLOAD_INTENT.json')
    success = receipts / (name + '.VERIFIED.json')
    try:
        require(not cancelled.is_set(), 'Cancelled before starting another supplement asset')
        remote = remote_map(journal)
        verify_original(baseline, remote)
        require(set(remote) <= set(baseline) | set(planned), 'Unexpected server asset; refusing mutation')
        old = remote.get(name)
        reused = exact_remote(old, row)
        repair = None
        if old and not reused:
            intent = read_json(intent_path)[0] if intent_path.exists() else None
            require(can_repair(old, row, intent, plan_sha, baseline, True),
                    'Unverified remote asset is not a repairable same-plan owned starter; preserved')
            old = api('repos/' + REPO + '/releases/assets/' + str(old['id']), journal)
            require(can_repair(old, row, intent, plan_sha, baseline, True),
                    'Starter changed or became verified before repair; never remove it')
            repair = {'repository': REPO, 'tag': TAG, 'release_id': RELEASE_ID,
                      'plan_sha256': plan_sha, 'file': row, 'remote_unverified_starter': old,
                      'original_474_asset_touched': False,
                      'reason': 'Same-plan prior upload intent, held exclusive lock, new exact starter without digest'}
            save_new(receipts / (name + '.STARTER_BEFORE_REPAIR-' + str(time.time_ns()) + '.json'), repair)
            # No verified asset is ever removed. This id is a new owned starter,
            # proven absent from the 474 frozen original ids and names above.
            result = subprocess.run(['gh', 'api', '--method', 'DELETE',
                                     'repos/' + REPO + '/releases/assets/' + str(old['id'])],
                                    capture_output=True, text=True, timeout=90, env=env())
            journal.append({'method': 'DELETE', 'owned_unverified_starter_id': old['id'],
                            'returncode': result.returncode, 'stdout': result.stdout,
                            'stderr': result.stderr, 'original_474_asset_touched': False})
            remote = remote_map(journal)
            verify_original(baseline, remote)
            require(name not in remote, 'Owned starter removal not confirmed; preserved failure')
            old = None
        actual_cli = None
        if not reused:
            path = file_path(row)
            file_identity = stable_file_hash(path, row)
            intent = {'intent_only': True, 'utc': utc(), 'repository': REPO, 'tag': TAG,
                      'release_id': RELEASE_ID, 'plan_sha256': plan_sha, 'file': row,
                      'payload_stat7': file_identity}
            if intent_path.exists():
                previous = read_json(intent_path)[0]
                require(previous.get('plan_sha256') == plan_sha and previous.get('file') == row,
                        'Existing upload intent differs; preserved')
            else:
                save_new(intent_path, intent)
            emit({'supplement_upload_started': name, 'bytes': row['size_bytes']})
            result = subprocess.run(['gh', 'release', 'upload', TAG, str(path), '--repo', REPO],
                                    capture_output=True, text=True, timeout=3600, env=env())
            actual_cli = {'returncode': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr}
            require(pin(path.lstat()) == file_identity, 'Payload identity changed during upload')
            remote = remote_map(journal)
            verify_original(baseline, remote)
            old = remote.get(name)
            require(exact_remote(old, row), 'Upload not confirmed by exact fresh server digest/state/size')
        require(type(old.get('id')) is int and old['id'] > 0, 'Invalid verified remote id')
        proof = {'passed': True, 'repository': REPO, 'repository_private': True, 'tag': TAG,
                 'release_id': RELEASE_ID, 'release_draft': False, 'plan_sha256': plan_sha,
                 'file': row, 'remote_asset_id': old['id'], 'remote_state': old['state'],
                 'remote_bytes': old['size'], 'remote_digest': old['digest'],
                 'reused_exact_uploaded_object': reused, 'starter_repair': repair,
                 'actual_upload_cli': actual_cli, 'original_474_assets_unchanged': True,
                 'elapsed_seconds': time.monotonic() - started, 'commands': journal}
        if success.exists():
            previous = read_json(success)[0]
            require(previous.get('passed') is True and previous.get('plan_sha256') == plan_sha and
                    previous.get('file') == row and previous.get('remote_asset_id') == old['id'],
                    'Prior verified receipt differs; never overwrite it')
            save_new(receipts / (name + '.REUSED-' + str(time.time_ns()) + '.json'), proof)
        else:
            save_new(success, proof)
        emit({'supplement_server_SHA256_verified': name, 'reused': reused})
        return proof
    except Exception as error:
        cancelled.set()
        proof = {'passed': False, 'repository': REPO, 'tag': TAG, 'release_id': RELEASE_ID,
                 'plan_sha256': plan_sha, 'file': row, 'error': str(error), 'commands': journal,
                 'elapsed_seconds': time.monotonic() - started,
                 'partial_new_upload_and_prior_receipts_preserved': True}
        save_new(receipts / (name + '.FAILED-' + str(time.time_ns()) + '.json'), proof)
        emit({'supplement_upload_failed': name, 'error': str(error)})
        return proof


def main():
    started, journal = time.monotonic(), []
    lock = (BASE / 'recheck-supplement-upload.lock').open('a')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        plan, plan_pin = read_json(PLAN)
        original, original_pin = read_json(ORIGINAL_PROOF)
        baseline = baseline_records(original)
        planned = planned_records(plan, baseline, original_pin['sha256'])
        receipts = BASE / ('supplement-upload-' + plan_pin['sha256'][:16])
        receipts.mkdir(exist_ok=True)
        require(not receipts.is_symlink(), 'Receipt directory must not be a symlink')
        release = published_release(journal)
        initial = remote_map(journal)
        verify_original(baseline, initial)
        require(set(initial) <= set(baseline) | set(planned), 'Unexpected remote assets before supplement')
        cancelled = threading.Event()
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda row: upload_one(row, baseline, planned, plan_pin['sha256'],
                                                          receipts, cancelled), planned.values()))
        require(all(row.get('passed') is True for row in results), 'Some supplement assets remain unverified')
        published_release(journal)
        actual = remote_map(journal)
        verify_union(baseline, planned, actual)
        require(read_json(PLAN)[1] == plan_pin and read_json(ORIGINAL_PROOF)[1] == original_pin,
                'Plan or original proof changed during upload')
        result = {'schema': 'SPOT_RECHECK_SUPPLEMENT_PRIVATE_UPLOAD_V1', 'passed': True, 'utc': utc(),
                  'repository': REPO, 'repository_private': True, 'tag': TAG, 'release_id': RELEASE_ID,
                  'release_draft': False, 'original_474_proof': original_pin,
                  'plan': plan_pin, 'original_474_assets_exact_id_state_size_SHA256_unchanged': True,
                  'supplement_files': len(planned), 'supplement_bytes': sum(x['size_bytes'] for x in planned.values()),
                  'actual_asset_count': len(actual), 'exact_original_474_plus_plan_union_verified': True,
                  'files': results, 'final_server_assets': [actual[name] for name in sorted(actual)],
                  'failed_and_prior_receipts_preserved': True, 'max_upload_workers': 3,
                  'original_scientific_files_read_or_modified': False,
                  'elapsed_seconds': time.monotonic() - started, 'commands': journal}
        output = BASE / 'RECHECK_SUPPLEMENT_UPLOAD_CONFIRMED.json'
        if output.exists():
            output = BASE / ('RECHECK_SUPPLEMENT_UPLOAD_CONFIRMED-' + str(time.time_ns()) + '.json')
        save_new(output, result)
        emit({'passed': True, 'report': str(output), 'supplement_files': len(planned),
              'server_assets': len(actual), 'original_474_unchanged': True})
        return 0
    except Exception as error:
        output = BASE / ('RECHECK_SUPPLEMENT_UPLOAD_FAILED-' + str(time.time_ns()) + '.json')
        save_new(output, {'schema': 'SPOT_RECHECK_SUPPLEMENT_UPLOAD_FAILURE_V1', 'passed': False,
                          'utc': utc(), 'error': str(error), 'commands': journal,
                          'original_scientific_files_read_or_modified': False,
                          'partial_supplement_assets_and_receipts_preserved': True})
        emit({'passed': False, 'error': str(error), 'report': str(output)})
        return 2
    finally:
        lock.close()


if __name__ == '__main__':
    raise SystemExit(main())
