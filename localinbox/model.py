"""Validated values shared by the adapters, store and local API."""

import hashlib
import json
import re
import time
import unicodedata
from dataclasses import dataclass, field
from datetime import UTC, datetime


class Fault(Exception):
    """Stable public codes only. Never include a body, URL, header or remote error."""

    def __init__(self, code, *, retryable=False, delay=0):
        super().__init__(code)
        self.code, self.retryable, self.delay = code, retryable, delay


def require(ok, code="invalid_input"):
    if not ok:
        raise Fault(code)


def canonical(obj):
    return json.dumps(obj, ensure_ascii=True, separators=(",", ":"), sort_keys=True, allow_nan=False)


def strict_json(data):
    def unique(pairs):
        result = {}
        for key, val in pairs:
            require(key not in result, "duplicate_json_key")
            result[key] = val
        return result

    def bad_constant(_):
        raise Fault("invalid_json")

    try:
        return json.loads(data, object_pairs_hook=unique, parse_constant=bad_constant)
    except (ValueError, UnicodeError, TypeError, RecursionError):
        raise Fault("invalid_json") from None


def digest(*parts):
    return hashlib.sha256(canonical(parts).encode("ascii")).hexdigest()


def now():
    return int(time.time())


def timestamp(value):
    require(isinstance(value, str))
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        require(parsed.tzinfo is not None)
        return int(parsed.timestamp() * 1000)
    except (OverflowError, ValueError, OSError):
        raise Fault("invalid_timestamp") from None


def iso(ms):
    return (
        datetime.fromtimestamp(ms / 1000, UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    )


def integer(value, low=0, high=2**53 - 1):
    require(type(value) is int and low <= value <= high)
    return value


def text(value, limit=512, *, blank=False, identifier=False):
    require(isinstance(value, str) and len(value) <= limit and (blank or value.strip()))
    require("\x00" not in value and not any(0xD800 <= ord(x) <= 0xDFFF for x in value))
    if identifier:
        require(not any(unicodedata.category(x) in ("Cc", "Cf") for x in value))
    return value


def alias(value):
    require(isinstance(value, str) and re.fullmatch("[a-z][a-z0-9_-]{0,39}", value), "invalid_alias")
    return value


def normalized(value):
    return unicodedata.normalize("NFKC", value).casefold()


# Defense in depth only. The allowlist is the actual disclosure boundary.
SENSITIVE = re.compile(
    r"\b(otp|passcode|password|verification|authenticate|balance|bank(?:ing)?|pin|"
    r"security code|one[ -]?time|payment|transfer|login|sign[ -]?in|card|wallet|"
    r"withdrawal|deposit|credit|debit|code)\b|(?<!\d)\d{4,8}(?!\d)",
    re.I,
)


@dataclass(frozen=True)
class Source:
    name: str
    kind: str
    owner: str
    origin: str
    scope: tuple[str, ...]

    def __post_init__(self):
        alias(self.name)
        require(self.kind in {"twilio", "smsgate", "matrix", "whatsapp-business", "messenger-page"})
        text(self.owner, identifier=True)
        text(self.origin, identifier=True)
        require(type(self.scope) is tuple and 0 < len(self.scope) <= 50)
        for item in self.scope:
            text(item, identifier=True)
        require(len(set(self.scope)) == len(self.scope))

    @property
    def binding(self):
        return digest(self.kind, self.owner, self.origin, self.scope)


@dataclass(frozen=True)
class Event:
    room: str
    title: str
    mid: str
    sender: str
    body: str
    ms: int
    direction: str = "in"
    form: str = "text"
    version: int = 0
    handling: str = "regular"
    reply_to: str = ""
    media: int = 0

    def __post_init__(self):
        for item in (self.room, self.mid, self.sender):
            text(item, identifier=True)
        text(self.title, 512)
        text(self.body, 65536, blank=True)
        text(self.reply_to, blank=True, identifier=True)
        integer(self.ms, 1, 253402300799000)
        integer(self.version, 0, 253402300799000)
        integer(self.media, 0, 1000)
        require(self.direction in {"in", "out"})
        require(self.form in {"text", "media", "encrypted", "deleted", "preview", "unsupported"})
        require(self.handling in {"regular", "archived", "muted", "low"})
        if self.form in {"encrypted", "deleted", "unsupported"}:
            require(not self.body)
        if self.form == "text":
            require(bool(self.body.strip()))


@dataclass
class Batch:
    events: list[Event] = field(default_factory=list)
    checkpoint: str = ""
    notes: set[str] = field(default_factory=set)
    invalidated: set[str] = field(default_factory=set)
    scanned: int = 0
    titles: dict[str, str] = field(default_factory=dict)
    edit_targets: dict[tuple[str, str], str] = field(default_factory=dict)

    def note(self, value):
        self.notes.add(value)
