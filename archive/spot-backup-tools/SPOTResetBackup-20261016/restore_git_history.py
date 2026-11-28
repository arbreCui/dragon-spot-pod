#!/usr/bin/env python3
"""Attach verified Git history to a restored SPOT tree without checking out files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile

REMOTE = 'git@github.com:arbreCui/dragon-spot-pod.git'
BLOCK = 4 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns)


def read_regular(path, sink=None):
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(fd, 'rb') as source:
        before = os.fstat(source.fileno())
        require(stat.S_ISREG(before.st_mode), 'Expected a regular input file')
        h, size = hashlib.sha256(), 0
        for block in iter(lambda: source.read(BLOCK), b''):
            h.update(block)
            size += len(block)
            if sink is not None:
                sink.write(block)
        require(identity(os.fstat(source.fileno())) == identity(before), 'Input changed during read')
    return {'bytes': size, 'sha256': h.hexdigest()}


def git(args, directory=None):
    env = os.environ.copy()
    # Restore is local. Global hooks, aliases, credential prompts and inherited
    # repository/index/worktree variables must not redirect these Git commands.
    for key in list(env):
        if key.startswith('GIT_'):
            env.pop(key)
    env.update({'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
                'GIT_TERMINAL_PROMPT': '0'})
    command = ['git', '-c', 'init.templateDir=', '-c', 'core.hooksPath=' + os.devnull]
    if directory is not None:
        command += ['-C', str(directory)]
    result = subprocess.run(command + args, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    if result.returncode:
        raise RuntimeError('Git command failed: ' + ' '.join(args[:2]) + ': ' + result.stderr[-2000:])
    return result.stdout.strip()


def restore(bundle, verification, destination, entry_file):
    bundle = Path(bundle).expanduser().absolute()
    verification = Path(verification).expanduser().absolute()
    destination = Path(destination).expanduser().absolute()
    entry_file = Path(entry_file).expanduser().absolute()
    require(destination.exists() and stat.S_ISDIR(destination.lstat().st_mode),
            'Destination must be an existing real directory, not a symlink')
    git_directory = destination / '.git'
    require(not os.path.lexists(git_directory), 'Destination .git already exists; refusing to overwrite it')
    require(entry_file.name == 'REINSTALL_RESTORE.txt', 'Entry source must be named REINSTALL_RESTORE.txt')
    fd = os.open(verification, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(fd, 'rb') as source:
        require(stat.S_ISREG(os.fstat(source.fileno()).st_mode), 'Verification must be a regular file')
        proof = json.load(source)
    require(proof.get('passed') is True, 'Original Git-history verification did not pass')
    commit = proof.get('commit')
    require(isinstance(commit, str) and re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', commit), 'Invalid verified commit')
    public_branch = proof.get('public_branch', '')
    require(isinstance(public_branch, str) and '/tree/' in public_branch, 'Verified branch URL missing')
    branch = public_branch.split('/tree/', 1)[1]
    require(branch and not branch.startswith('-'), 'Invalid verified branch')
    git(['check-ref-format', '--branch', branch])
    expected = proof.get('history_bundle')
    require(isinstance(expected, dict), 'Bundle verification record missing')
    actual = read_regular(bundle)
    require(actual == {'bytes': expected.get('bytes'), 'sha256': expected.get('sha256')}, 'Bundle SHA256/size mismatch')
    entry_digest = read_regular(entry_file)
    entry_target = destination / 'REINSTALL_RESTORE.txt'
    reuse_entry = os.path.lexists(entry_target)
    if reuse_entry:
        require(not entry_target.is_symlink() and read_regular(entry_target) == entry_digest,
                'Existing entry differs; refusing to overwrite it')

    # clone --no-checkout creates Git data only. All branches' history is fetched
    # into remote-tracking refs and tags; the verified branch becomes local HEAD.
    with tempfile.TemporaryDirectory(prefix='spot-git-history-') as temporary:
        clone = Path(temporary) / 'history'
        git(['clone', '--no-checkout', '--branch', branch, '--', str(bundle), str(clone)])
        require(git(['rev-parse', 'HEAD'], clone) == commit, 'Restored clone HEAD differs from verified commit')
        require(git(['symbolic-ref', '--short', 'HEAD'], clone) == branch, 'Restored clone branch differs')
        require(read_regular(bundle) == actual, 'Bundle changed during clone')
        # An exclusive claim prevents rename() from replacing an existing .git.
        # Move only the new clone's Git contents into this newly claimed directory.
        git_directory.mkdir(mode=0o700)
        for child in (clone / '.git').iterdir():
            target = git_directory / child.name
            require(not os.path.lexists(target), 'Unexpected path in newly claimed .git')
            shutil.move(str(child), str(target))
        git(['reset', '--mixed', commit], destination)
        git(['remote', 'set-url', 'origin', REMOTE], destination)
        require(git(['rev-parse', 'HEAD'], destination) == commit, 'Final HEAD mismatch')
        require(git(['symbolic-ref', '--short', 'HEAD'], destination) == branch, 'Final branch mismatch')
        require(git(['remote', 'get-url', 'origin'], destination) == REMOTE, 'Final origin mismatch')

    if not reuse_entry:
        with entry_target.open('xb') as output:
            copied = read_regular(entry_file, output)
        require(copied == entry_digest and read_regular(entry_target) == entry_digest, 'Entry source changed during copy')
    return {'schema': 'SPOT_GIT_HISTORY_RESTORE_V1', 'passed': True,
            'destination': str(destination), 'commit': commit, 'branch': branch,
            'bundle': actual, 'origin': REMOTE, 'no_checkout_executed': True,
            'reset_mode': 'mixed', 'entry_file': str(entry_target),
            'entry_reused': reuse_entry, 'entry_sha256': entry_digest['sha256'],
            'original_working_files_written': False,
            'history_note': 'Bundle retains all bundled refs. Clone restores heads/tags history; other original refs remain auditable using LOCAL_GIT_REFS and the bundle. This is not a byte-for-byte .git database restoration.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--verification', required=True)
    parser.add_argument('--destination', required=True)
    parser.add_argument('--entry-file', required=True)
    parser.add_argument('--report', help='New report file; never overwrite an existing report')
    args = parser.parse_args()
    if args.report and os.path.lexists(args.report):
        parser.error('Report already exists')
    try:
        result = restore(args.bundle, args.verification, args.destination, args.entry_file)
        code = 0
    except Exception as error:
        result = {'schema': 'SPOT_GIT_HISTORY_RESTORE_V1', 'passed': False,
                  'error': str(error), 'original_working_files_written': False,
                  'note': 'A newly created partial .git may remain after a failure; no preexisting .git is overwritten.'}
        code = 2
    if args.report:
        with open(args.report, 'x', encoding='utf-8') as output:
            json.dump(result, output, ensure_ascii=False, indent=2)
            output.write('\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == '__main__':
    sys.exit(main())
