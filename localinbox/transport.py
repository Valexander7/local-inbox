"""GET-only connector transport. No proxies, redirects, discovery, URL credentials or remote writes."""

import base64
import http.client
import re
import ssl
from urllib.parse import urlsplit

from .model import Fault, require, strict_json, text

MAX_RESPONSE = 4 * 1024 * 1024


def basic(user, secret):
    text(user, identifier=True)
    text(secret, 4096, identifier=True)
    require(":" not in user)
    return "Basic " + base64.b64encode((user + ":" + secret).encode()).decode("ascii")


def bearer(token):
    text(token, 4096, identifier=True)
    require(token.isascii() and " " not in token)
    return "Bearer " + token


def endpoint(origin):
    text(origin, identifier=True)
    try:
        u = urlsplit(origin)
        require(
            u.scheme == "https"
            and u.hostname
            and u.netloc
            and not u.path
            and not u.query
            and not u.fragment
            and u.username is None
            and u.password is None
            and re.fullmatch(r"https://[A-Za-z0-9.-]+(:[0-9]{1,5})?", origin)
            and (u.port is None or 1 <= u.port <= 65535),
            "unsafe_origin",
        )
        return u.hostname, u.port
    except ValueError:
        raise Fault("unsafe_origin") from None


class Reader:
    def __init__(self, origin, authorization, *, ca=None):
        self.host, self.port = endpoint(origin)
        self.origin = origin
        self._auth = authorization
        self._tls = ssl.create_default_context(cafile=ca)
        self._tls.minimum_version = ssl.TLSVersion.TLSv1_2

    def get(self, path):
        require(
            path.startswith("/")
            and not path.startswith("//")
            and path.isascii()
            and len(path) <= 16384
            and not re.search(r"[\x00-\x20\\#]", path),
            "unsafe_path",
        )
        conn = http.client.HTTPSConnection(self.host, self.port, timeout=12, context=self._tls)
        try:
            conn.request(
                "GET",
                path,
                headers={
                    "Authorization": self._auth,
                    "Accept": "application/json",
                    "Accept-Encoding": "identity",
                    "User-Agent": "Local-Inbox/0.1",
                },
            )
            response = conn.getresponse()
            headers = {k.lower(): v for k, v in response.getheaders()}
            if response.status in (401, 403):
                raise Fault("authentication_failed")
            if response.status == 429 or response.status >= 500 or response.status in (408, 425):
                delay = headers.get("retry-after", "")
                seconds = int(delay) if re.fullmatch("[0-9]{1,7}", delay) else 30
                raise Fault(
                    "rate_limited" if response.status == 429 else "unavailable",
                    retryable=True,
                    delay=seconds,
                )
            require(response.status == 200, "unexpected_status")
            require(
                headers.get("content-type", "").split(";")[0].lower().strip() == "application/json",
                "wrong_content_type",
            )
            declared = headers.get("content-length")
            if declared is not None:
                require(
                    re.fullmatch("[0-9]{1,10}", declared) and int(declared) <= MAX_RESPONSE,
                    "response_too_large",
                )
            data = response.read(MAX_RESPONSE + 1)
            if declared is not None and int(declared) != len(data):
                raise Fault("connection_interrupted", retryable=True)
            require(len(data) <= MAX_RESPONSE, "response_too_large")
            return strict_json(data.decode("utf-8")), headers
        except (ssl.SSLError, UnicodeError):
            raise Fault("tls_or_encoding_error") from None
        except (OSError, http.client.HTTPException):
            raise Fault("connection_interrupted", retryable=True) from None
        finally:
            conn.close()
