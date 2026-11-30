"""Validate the release bundle and optionally upload it with Twine."""

import argparse
import hashlib
import importlib.util
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
REPOSITORIES = {
    "pypi": "https://upload.pypi.org/legacy/",
    "testpypi": "https://test.pypi.org/legacy/",
}


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def checked_files() -> list[Path]:
    files = {}
    for line in (ROOT / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        sha, _, name = line.partition("  ")
        if (not re.fullmatch(r"[0-9a-f]{64}", sha)
                or not re.fullmatch(r"endfield_hub_api-[0-9][A-Za-z0-9.]*"
                                    r"(?:-py3-none-any\.whl|\.tar\.gz)", name)
                or name in files):
            raise ValueError("Invalid SHA256SUMS.txt")
        files[name] = sha
    artifacts = sorted(files)
    wheel = next((n for n in artifacts if n.endswith("-py3-none-any.whl")), "")
    if len(artifacts) != 2 or not wheel or (wheel.removesuffix("-py3-none-any.whl") + ".tar.gz") not in files:
        raise ValueError("Expected a matching wheel and source distribution")
    paths = []
    for name in artifacts:
        file = ROOT / "dist" / name
        if digest(file) != files[name]:
            raise ValueError(f"SHA-256 mismatch: {name}")
        paths.append(file)
    return paths


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", choices=REPOSITORIES,
                        help="Upload to this index; omit to check only")
    args = parser.parse_args()
    if importlib.util.find_spec("twine") is None:
        parser.exit(1, "Install Twine with: python -m pip install twine\n")
    try:
        files = [str(path) for path in checked_files()]
        twine = [sys.executable, "-m", "twine"]
        subprocess.run([*twine, "check", "--strict", *files], check=True)
        if args.repository:
            subprocess.run([*twine, "upload", "--repository-url", REPOSITORIES[args.repository],
                            "--username", "__token__", *files], check=True)
        else:
            print("Checks passed. To upload, specify --repository pypi or --repository testpypi.")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Release: {error}\n")
    except subprocess.CalledProcessError as error:
        return error.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
