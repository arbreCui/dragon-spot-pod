"""Unapplied candidate: one fixed OS tool; ordinary owned-file policy is unchanged.

This module contains no launcher, process creation, chmod/chown, or write operation.
Its sole root-owned exception is the explicit rss_ps role at the literal /bin/ps.
It is a repair proposal, not an authorized execution profile.
"""
from __future__ import annotations
import fcntl
import hashlib
import os
from pathlib import Path
import stat
import a1b2a3_bounded_fd as owned

SYSTEM_PS_PATH = '/bin/ps'
ROLE = 'rss_ps'


def require_system_ps_stat(info):
    """Separate stat predicate so real temp-file ownership/modes can be tested."""
    owned.need(stat.S_ISREG(info.st_mode) and info.st_uid == 0,
               'ROOT_OWNED_SYSTEM_PS_REQUIRED')
    owned.need(info.st_nlink == 1, 'SYSTEM_PS_HARDLINK_REFUSED')
    owned.need(bool(info.st_mode & 0o111) and not (info.st_mode & 0o022),
               'SYSTEM_PS_EXECUTABLE_NOT_GROUP_OTHER_WRITABLE')


def check_ps_current(pin, fd=None):
    owned.need(isinstance(pin, dict) and set(pin) == {'path','sha256','size_bytes','identity'},
               'EXACT_SYSTEM_PS_PIN_REQUIRED')
    owned.need(pin['path'] == SYSTEM_PS_PATH, 'EXACT_SYSTEM_PS_PATH_REQUIRED')
    owned.need(type(pin['size_bytes']) is int and pin['size_bytes'] >= 0 and
               isinstance(pin['identity'], list) and len(pin['identity']) == 7 and
               all(type(value) is int for value in pin['identity']), 'INVALID_SYSTEM_PS_PIN_TYPES')
    owned.need(isinstance(pin['sha256'], str) and len(pin['sha256']) == 64 and
               all(char in '0123456789abcdef' for char in pin['sha256']), 'INVALID_SYSTEM_PS_SHA256')
    path = owned.clean_path(pin['path'])
    info = path.lstat()
    require_system_ps_stat(info)
    owned.need(owned.identity(info) == pin['identity'] and info.st_size == pin['size_bytes'],
               'SYSTEM_PS_CURRENT7_MISMATCH')
    if fd is not None:
        opened = os.fstat(fd)
        require_system_ps_stat(opened)
        owned.need(owned.identity(opened) == pin['identity'], 'SYSTEM_PS_OPEN_FD_CURRENT7_MISMATCH')
        owned.need(fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY,
                   'SYSTEM_PS_OPEN_FD_NOT_READONLY')
    return path


def verify_ps(pin):
    path = check_ps_current(pin)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        check_ps_current(pin, fd)
        digest, count = hashlib.sha256(), 0
        while block := os.read(fd, 2**20):
            digest.update(block)
            count += len(block)
        owned.need(count == pin['size_bytes'] and digest.hexdigest() == pin['sha256'],
                   'SYSTEM_PS_COMPLETE_SHA_MISMATCH')
        check_ps_current(pin, fd)
    finally:
        os.close(fd)


def verify_support(role, pin):
    if role == ROLE:
        verify_ps(pin)
    else:
        owned.verify(pin)


def check_support(role, pin):
    if role == ROLE:
        check_ps_current(pin)
    else:
        owned.check_current(pin)
