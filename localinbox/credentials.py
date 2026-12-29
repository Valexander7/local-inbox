"""Optional isolated SQLCipher credential slots. Never part of the inbox database or backup."""

from contextlib import closing

from .model import Fault, digest, require
from .vault import connect, new_file, secure_dir, transaction

SLOT_ID = 0x4C49534C


def path_for(directory, *, create=False):
    home = secure_dir(directory, create=create)
    if create:
        require(not any(home.iterdir()), "destination_not_empty")
    return home / "reader.vault"


def enroll(directory, source, username, value, passphrase):
    require(type(value) is bytes and 1 <= len(value) <= 4096 and b"\0" not in value, "invalid_secret")
    require(
        type(passphrase) is bytes and 16 <= len(passphrase) <= 1024 and b"\0" not in passphrase,
        "invalid_unlock_secret",
    )
    require(value != passphrase, "distinct_secret_required")
    path = path_for(directory, create=True)
    new_file(path)
    with closing(connect(path, passphrase)) as db, transaction(db):
        db.execute(f"PRAGMA application_id={SLOT_ID}")
        db.execute("PRAGMA user_version=1")
        db.execute("CREATE TABLE slot(binding TEXT PRIMARY KEY, credential BLOB NOT NULL)")
        db.execute("INSERT INTO slot VALUES(?,?)", (digest(source.binding, username), value))
    require(unlock(directory, source, username, passphrase) == value, "slot_check_failed")
    return {"credential_bound": True, "source": source.name, "encrypted": True}


def unlock(directory, source, username, passphrase):
    path = path_for(directory)
    require(path.exists(), "missing_slot")
    with closing(connect(path, passphrase)) as db:
        db.execute("PRAGMA query_only=ON")
        require(
            db.execute("PRAGMA application_id").fetchone()[0] == SLOT_ID
            and db.execute("PRAGMA user_version").fetchone()[0] == 1,
            "invalid_slot",
        )
        row = db.execute(
            "SELECT credential FROM slot WHERE binding=?", (digest(source.binding, username),)
        ).fetchone()
        if not row:
            raise Fault("slot_mismatch")
        return row[0]
