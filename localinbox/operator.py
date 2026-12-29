"""Owner controls. Nothing here is reachable over the agent API."""

import getpass
import os
import re
import sys
import warnings
from pathlib import Path

from . import business, credentials, matrix, sms
from .engine import poll
from .model import Fault, Source, require, strict_json
from .transport import Reader, basic, bearer, endpoint
from .vault import inspect_file, secure_dir


def secret(prompt, fd=None, *, confirm=False):
    """Never accept a secret on argv, in the environment, or in a JSON request."""
    if fd is not None:
        require(type(fd) is int and fd >= 3, "secret_fd_required")
        with os.fdopen(fd, "rb") as stream:
            value = stream.readline(4097).rstrip(b"\n")
        require(0 < len(value) <= 4096 and b"\0" not in value, "invalid_secret")
        return value
    require(sys.stdin.isatty(), "interactive_unlock_required")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            value = getpass.getpass(prompt)
            if confirm:
                require(value == getpass.getpass("Confirm unlock passphrase: "), "confirmation_failed")
        except (getpass.GetPassWarning, EOFError):
            raise Fault("secure_prompt_unavailable") from None
    require(value, "invalid_secret")
    return value.encode()


def read_private(filename, limit=8192):
    raw = Path(filename).expanduser().absolute()
    path = secure_dir(raw.parent) / raw.name
    inspect_file(path)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
        data = f.read(limit + 1)
    require(0 < len(data) <= limit, "invalid_file_size")
    return data


def configuration(path):
    config = strict_json(read_private(path))
    require(
        isinstance(config, dict)
        and set(config)
        in (
            {"name", "kind", "owner", "origin", "scope"},
            {"name", "kind", "owner", "origin", "scope", "username"},
        ),
        "invalid_configuration",
    )
    require(type(config["scope"]) is list)
    src = Source(
        config["name"], config["kind"], config["owner"], config["origin"], tuple(config["scope"])
    )
    user = config.get("username")
    if src.kind == "twilio":
        require(
            src.origin == sms.TWILIO and re.fullmatch("SK[0-9A-Fa-f]{32}", user or ""),
            "account_key_required",
        )
    elif src.kind == "smsgate":
        require(user and user == src.owner, "gateway_user_required")
        endpoint(src.origin)
    elif src.kind == "matrix":
        require(user is None, "unexpected_username")
        endpoint(src.origin)
    else:
        require(user is None and src.origin == business.ORIGIN, "invalid_business_source")
    return src, user


def collect(db, options, vault_key):
    require(options.private, "private_profile_required")
    source, username = configuration(options.config)
    previous = db.execute("SELECT binding FROM sources WHERE name=?", (source.name,)).fetchone()
    require(not previous or previous[0] == source.binding, "source_mismatch")
    fds = [fd for fd in (options.unlock_fd, options.secret_fd, options.slot_fd) if fd is not None]
    require(len(fds) == len(set(fds)), "distinct_fds_required")
    if options.command == "bind":
        require(options.slot is not None, "slot_required")
        phrase = secret("New credential slot passphrase: ", options.slot_fd, confirm=True)
        require(phrase != vault_key, "distinct_secret_required")
        value = secret("Dedicated test credential: ", options.secret_fd)
        require(value != vault_key, "distinct_secret_required")
        return credentials.enroll(options.slot, source, username, value, phrase)

    def credential():
        if options.slot is not None:
            require(options.secret_fd is None, "unexpected_credential")
            phrase = secret("Unlock credential slot: ", options.slot_fd)
            require(phrase != vault_key, "distinct_secret_required")
            return credentials.unlock(options.slot, source, username, phrase)
        require(options.slot_fd is None, "slot_required")
        return secret(f"Test credential for {source.name} at {source.origin}: ", options.secret_fd)

    if options.command == "ingest":
        require(source.kind in ("messenger-page", "whatsapp-business"), "business_only")
        raw = read_private(options.payload, 1024 * 1024)
        sign = read_private(options.signature, 128).decode("ascii").strip()
        key = credential()
        # Authenticate before registration. Invalid envelopes must not pause a valid source.
        batch = business.receive(source, raw, sign, key)
        return poll(db, source, lambda _: batch, resume=options.resume)
    require(source.kind in ("twilio", "smsgate", "matrix"), "no_poll_support")
    value = credential().decode()
    auth = bearer(value) if source.kind == "matrix" else basic(username, value)
    reader = Reader(source.origin, auth)

    def fetch(cursor):
        if source.kind == "matrix":
            return matrix.sync(db, source, reader, cursor)
        method = sms.twilio if source.kind == "twilio" else sms.smsgate
        return method(source, reader, cursor)

    return poll(db, source, fetch, resume=options.resume)
