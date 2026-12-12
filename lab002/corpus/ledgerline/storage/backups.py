"""Online SQLite snapshots using the backup API, with rotation."""
import os
import sqlite3
import time

from . import migrations

KEEP_SNAPSHOTS = 14


def snapshot(source_path, target_dir):
    os.makedirs(target_dir, exist_ok=True)
    name = time.strftime("ledgerline-%Y%m%dT%H%M%S.db", time.gmtime())
    target = os.path.join(target_dir, name)
    src = sqlite3.connect(source_path)
    dst = sqlite3.connect(target)
    try:
        src.backup(dst, pages=1024)
    finally:
        dst.close()
        src.close()
    check = sqlite3.connect(target)
    try:
        if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("snapshot failed integrity_check: " + target)
    finally:
        check.close()
    rotate(target_dir)
    return target


def restore(snapshot_path, target_path):
    """Copy a snapshot into place and bring its schema up to date."""
    src = sqlite3.connect(snapshot_path)
    dst = sqlite3.connect(target_path, isolation_level=None)
    try:
        src.backup(dst)
        return migrations.upgrade(dst)
    finally:
        dst.close()
        src.close()


def rotate(target_dir):
    snaps = sorted(f for f in os.listdir(target_dir) if f.startswith("ledgerline-"))
    for old in snaps[:-KEEP_SNAPSHOTS]:
        os.remove(os.path.join(target_dir, old))
