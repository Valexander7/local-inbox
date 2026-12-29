"""Private directories and SQLCipher stores. Demo databases never contain live imports."""

import os
import sqlite3
import stat
from contextlib import contextmanager
from pathlib import Path

from .model import Fault, require

SCHEMA = 1
APP_ID = 0x4C494E42

DDL = """
CREATE TABLE settings(name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE sources(
 name TEXT PRIMARY KEY, kind TEXT NOT NULL, owner TEXT NOT NULL, binding TEXT NOT NULL UNIQUE,
 checkpoint TEXT NOT NULL DEFAULT '', warnings TEXT NOT NULL DEFAULT '[]',
 generation INTEGER NOT NULL DEFAULT 0, last_ok INTEGER, last_try INTEGER, error TEXT,
 failures INTEGER NOT NULL DEFAULT 0, retry_at INTEGER, received INTEGER NOT NULL DEFAULT 0,
 duplicates INTEGER NOT NULL DEFAULT 0, changes INTEGER NOT NULL DEFAULT 0,
 polls INTEGER NOT NULL DEFAULT 0, duration_ms INTEGER NOT NULL DEFAULT 0);
CREATE TABLE chats(
 id TEXT PRIMARY KEY, source TEXT NOT NULL REFERENCES sources(name), room TEXT NOT NULL,
 title TEXT NOT NULL, handling TEXT NOT NULL, rev INTEGER NOT NULL DEFAULT 0,
 latest INTEGER NOT NULL DEFAULT 0, UNIQUE(source,room));
CREATE TABLE items(
 id INTEGER PRIMARY KEY AUTOINCREMENT, chat TEXT NOT NULL REFERENCES chats(id),
 remote TEXT NOT NULL, sender TEXT NOT NULL, direction TEXT NOT NULL,
 ms INTEGER NOT NULL, form TEXT NOT NULL, body TEXT NOT NULL,
 normalized TEXT NOT NULL, sensitive INTEGER NOT NULL, version INTEGER NOT NULL,
 reply_to TEXT NOT NULL, media INTEGER NOT NULL, UNIQUE(chat,remote));
CREATE INDEX by_chat ON items(chat,ms DESC,id DESC);
CREATE INDEX by_time ON items(ms DESC,id DESC);
CREATE TABLE changes(
 seq INTEGER PRIMARY KEY AUTOINCREMENT, chat TEXT NOT NULL REFERENCES chats(id),
 item INTEGER REFERENCES items(id), kind TEXT NOT NULL);
CREATE TABLE edit_targets(
 chat TEXT NOT NULL REFERENCES chats(id), event TEXT NOT NULL, target TEXT NOT NULL,
 PRIMARY KEY(chat,event));
CREATE TABLE drafts(
 id TEXT PRIMARY KEY, chat TEXT NOT NULL REFERENCES chats(id), rev INTEGER NOT NULL,
 body TEXT NOT NULL, reply_to INTEGER REFERENCES items(id), created INTEGER NOT NULL,
 expires INTEGER NOT NULL, state TEXT NOT NULL, fingerprint TEXT NOT NULL,
 envelope TEXT NOT NULL, request TEXT NOT NULL UNIQUE);
CREATE INDEX by_state ON drafts(state);
CREATE UNIQUE INDEX live_draft ON drafts(fingerprint) WHERE state='draft';
CREATE TABLE audit(
 seq INTEGER PRIMARY KEY AUTOINCREMENT, at INTEGER NOT NULL, action TEXT NOT NULL,
 source TEXT, ref TEXT, result TEXT NOT NULL);
CREATE TABLE receipts(
 draft TEXT PRIMARY KEY REFERENCES drafts(id), state TEXT NOT NULL,
 bound TEXT NOT NULL, created INTEGER NOT NULL, updated INTEGER NOT NULL);
"""


def secure_dir(directory, create=False):
    path = Path(os.path.abspath(os.path.expanduser(str(directory))))
    require(path.resolve() == path, "unsafe_directory")
    if create:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(path.is_dir(), "missing_directory")
    st = path.lstat()
    require(st.st_uid == os.getuid() and not st.st_mode & 0o077, "unsafe_directory")
    return path


def inspect_file(path):
    st = path.lstat()
    require(
        stat.S_ISREG(st.st_mode)
        and st.st_nlink == 1
        and st.st_uid == os.getuid()
        and not st.st_mode & 0o077,
        "unsafe_file",
    )


def new_file(path):
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        os.close(fd)
    except FileExistsError:
        raise Fault("already_exists") from None


def connect(path, key=None):
    driver = sqlite3
    if key is not None:
        require(
            isinstance(key, bytes) and 16 <= len(key) <= 1024 and b"\0" not in key,
            "invalid_unlock_secret",
        )
        try:
            from sqlcipher3 import dbapi2 as driver
        except ImportError:
            raise Fault("sqlcipher_required") from None
    inspect_file(path)
    for suffix in ("-journal", "-wal", "-shm"):
        other = Path(str(path) + suffix)
        if os.path.lexists(other):
            inspect_file(other)
    db = driver.connect(str(path), isolation_level=None, timeout=5)
    try:
        db.row_factory = driver.Row
        if key is not None:
            db.set_key(key)
            require(db.execute("PRAGMA cipher_version").fetchone(), "sqlcipher_required")
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA secure_delete=ON")
        return db
    except Exception:
        db.close()
        raise Fault("unlock_or_storage_error") from None


def verify(db, private):
    require(db.execute("PRAGMA application_id").fetchone()[0] == APP_ID, "wrong_store")
    require(db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA, "schema_mismatch")
    mode = db.execute("SELECT value FROM settings WHERE name='profile'").fetchone()
    require(mode and mode[0] == ("private" if private else "demo"), "profile_mismatch")


def open_store(directory, *, key=None, create=False):
    if key is not None:
        require(
            isinstance(key, bytes) and 16 <= len(key) <= 1024 and b"\0" not in key,
            "invalid_unlock_secret",
        )
        try:
            from sqlcipher3 import dbapi2

            require(hasattr(dbapi2.Connection, "set_key"), "sqlcipher_required")
        except ImportError:
            raise Fault("sqlcipher_required") from None
    home = secure_dir(directory, create)
    path = home / ("private.vault" if key is not None else "demo.sqlite")
    if create:
        new_file(path)
    require(path.exists(), "not_initialized")
    db = connect(path, key)
    try:
        if create:
            mode = "private" if key is not None else "demo"
            db.executescript(
                f"BEGIN IMMEDIATE; PRAGMA application_id={APP_ID}; PRAGMA user_version={SCHEMA};" + DDL
            )
            db.execute("INSERT INTO settings VALUES('profile',?)", (mode,))
            db.commit()
        verify(db, key is not None)
        return db
    except Exception:
        db.close()
        raise


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def integrity(db, private):
    verify(db, private)
    require([row[0] for row in db.execute("PRAGMA integrity_check")] == ["ok"], "integrity_failed")
    require(not db.execute("PRAGMA foreign_key_check").fetchall(), "foreign_key_failure")
    if private:
        require(not db.execute("PRAGMA cipher_integrity_check").fetchall(), "cipher_integrity_failed")
    return {"integrity": "ok", "schema": SCHEMA, "encrypted": private}


def copy_store(db, directory, key=None, *, restore=False):
    """Online SQLite backup. Always create a new destination. Never overlay an active DB."""
    private = key is not None
    integrity(db, private)
    dest = secure_dir(directory, create=True)
    require(not any(dest.iterdir()), "destination_not_empty")
    path = dest / ("private.vault" if private else "demo.sqlite")
    new_file(path)
    snapshot = connect(path, key)
    try:
        db.backup(snapshot)
        integrity(snapshot, private)
        if restore:
            with transaction(snapshot):
                snapshot.execute("UPDATE drafts SET state='stale' WHERE state='draft'")
                snapshot.execute("UPDATE drafts SET state='unknown' WHERE state='reserved'")
                snapshot.execute("UPDATE receipts SET state='unknown' WHERE state='reserved'")
                snapshot.execute("UPDATE sources SET error='restore_needs_sync',retry_at=NULL")
        count = snapshot.execute("SELECT count(*) FROM items").fetchone()[0]
    finally:
        snapshot.close()
    check = connect(path, key)
    try:
        return {**integrity(check, private), "items": count, "restored": restore}
    finally:
        check.close()
