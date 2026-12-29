"""Read installed wheel metadata for an exact dependency lock. No repository or network calls."""

import importlib.metadata as meta
import json
import re
import sys
from pathlib import Path

MANUAL = {
    "sqlcipher3": "Zlib",
    "automat": "MIT",
    "bleach": "Apache-2.0 AND MIT",
    "canonicaljson": "Apache-2.0",
    "incremental": "MIT",
    "jinja2": "BSD-3-Clause",
    "matrix-common": "Apache-2.0",
    "multipart": "MIT",
    "netaddr": "BSD-3-Clause",
    "pyasn1-modules": "BSD-2-Clause",
    "semantic-version": "BSD-2-Clause",
    "setuptools-rust": "MIT",
    "signedjson": "Apache-2.0",
    "sortedcontainers": "Apache-2.0",
    "webencodings": "BSD-3-Clause",
}


def inspect(lock):
    rows = []
    for name, version in re.findall(r"^([\w.-]+)==([^\s\\]+)", Path(lock).read_text(), re.MULTILINE):
        d = meta.distribution(name)
        if d.version != version:
            raise RuntimeError(name + " is not the locked version")
        normalized = re.sub(r"[-_.]+", "-", name.lower())
        license_id = (
            MANUAL.get(normalized) or d.metadata.get("License-Expression") or d.metadata.get("License")
        )
        if not license_id or len(license_id) > 100 or license_id == "UNKNOWN":
            raise RuntimeError("Review license for " + name)
        rows.append(
            {
                "name": name,
                "version": version,
                "license": license_id,
                "source": f"https://pypi.org/project/{name}/{version}/",
                "basis": "notice review" if normalized in MANUAL else "distribution metadata",
            }
        )
    print(json.dumps(rows, indent=2, sort_keys=True))


if __name__ == "__main__":
    inspect(sys.argv[1])
