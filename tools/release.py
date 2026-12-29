"""Build a source-only local archive from a clean checkout, with a separate SHA-256 record."""

import hashlib
import os
import subprocess
import zipfile
from pathlib import Path

from localinbox import __version__

ROOT = Path(__file__).resolve().parent.parent
NAME = "local-inbox-" + __version__


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def build():
    if git("status", "--porcelain"):
        raise RuntimeError("Review uncommitted files before packaging")
    names = set(git("ls-files", "-z").decode().rstrip("\0").split("\0"))
    unsafe = {".git", ".venv", "node_modules", "dist", "build", "__pycache__"}
    for name in names:
        p = ROOT / name
        if (
            p.is_symlink()
            or set(Path(name).parts) & unsafe
            or p.suffix in {".sqlite", ".db", ".vault", ".log", ".key", ".pem", ".token"}
        ):
            raise RuntimeError("Review an unsafe release path")
    archive = git("archive", "--format=zip", "--prefix=" + NAME + "/", "HEAD")
    from io import BytesIO

    with zipfile.ZipFile(BytesIO(archive)) as z:
        if z.testzip() is not None:
            raise RuntimeError("ZIP integrity failed")
        files = [e.filename for e in z.infolist() if not e.is_dir()]
        if {name.split("/", 1)[1] for name in files} != names:
            raise RuntimeError("Archive file manifest drift")
        for name in names:
            if z.read(NAME + "/" + name) != (ROOT / name).read_bytes():
                raise RuntimeError("Archive bytes differ from checkout")
    digest = hashlib.sha256(archive).hexdigest()
    out = ROOT / "dist"
    if out.is_symlink():
        raise RuntimeError("Unsafe destination")
    out.mkdir(mode=0o700, exist_ok=True)
    target = out / (NAME + ".zip")
    record = out / (NAME + ".zip.sha256")
    if target.exists() or record.exists():
        raise RuntimeError("Archive already exists. Choose a new release version.")
    with target.open("xb") as f:
        f.write(archive)
    with record.open("x") as f:
        f.write(digest + "  " + target.name + "\n")
    if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
        raise RuntimeError("ZIP readback mismatch")
    print(len(names), "source files verified", len(archive), "bytes", digest)


if __name__ == "__main__":
    os.umask(0o077)
    build()
