"""Build and validate a source-only Thor archive from an exact, tracked Git tree."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import zipfile


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def build(destination):
    version = "0.9.0-alpha.19"
    sha = git("rev-parse", "HEAD")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("Tracked working tree must be clean")
    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    name = f"Resoneth-{version}-Thor-{sha[:12]}"
    archive = destination / (name + ".zip")
    subprocess.run(["git", "archive", "--format=zip", f"--output={archive}", sha], check=True)
    expected = {
        "VERSION", ".dockerignore", "compose.yaml",
        "deployment/docker/Dockerfile", "deployment/docker/import.Dockerfile",
        "core/main.py", "core/requirements.txt", "worker/ingest.py",
        "control/package.json", "control/src/main.tsx",
        "scripts/alpha19-preflight.sh", "docs/ALPHA19_THOR.md", "docs/ALPHA19_B.md",
    }
    with zipfile.ZipFile(archive) as z:
        names = {i.filename for i in z.infolist() if not i.is_dir()}
        if not expected <= names or not any(p.startswith("protocol/") for p in names):
            raise SystemExit(f"Incomplete source archive: {expected - names}")
        for path in names:
            parts = PurePosixPath(path).parts
            if (path.startswith("/") or ".." in parts or
                any(p in (".git", "node_modules", "__pycache__", "persistent", "secrets", ".env") for p in parts)
                or PurePosixPath(path).suffix in (".sqlite", ".sqlite3", ".db", ".pyc")):
                raise SystemExit("Unexpected private or generated file: " + path)
        if z.testzip() is not None:
            raise SystemExit("Corrupt source archive")
        if z.read("VERSION").decode().strip() != version:
            raise SystemExit("VERSION mismatch")
        if json.loads(z.read("control/package.json"))["version"] != version:
            raise SystemExit("Control version mismatch")
        if f'APP_VERSION="{version}"' not in z.read("core/main.py").decode():
            raise SystemExit("Core version mismatch")
        # Git archive writes the full source commit as its ZIP comment.
        if z.comment.decode() != sha:
            raise SystemExit("Archive commit mismatch")
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    (destination / (name + ".sha256")).write_text(f"{digest}  {archive.name}\n")
    manifest = dict(version=version, commit=sha, protocol=1, schema=8, archive=archive.name,
                    sha256=digest, bytes=archive.stat().st_size, files=len(names),
                    type="tracked source tree; no deployment or release")
    (destination / (name + ".json")).write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    build(sys.argv[1])
