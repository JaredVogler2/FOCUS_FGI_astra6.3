"""Verify an untouched FGI source ZIP extraction before private customization.

Use an independently trusted copy of this checker or confirm its SHA-256 first.
The digest covers all relative file names, lengths and bytes. A ZIP's timestamps,
wrapping directory and compression settings play no part in source identity.
No repository, third-party modules or network required on the receiving side.
"""

import argparse
import hashlib
import io
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parent


def update(items, name, stream, length):
    path = PurePosixPath(name)
    if (
        not name
        or path.is_absolute()
        or path.as_posix() != name
        or ".." in path.parts
        or "\\" in name
        or name in items
    ):
        raise ValueError("Unexpected or repeated file name")
    items[name] = (
        length,
        hashlib.file_digest(stream, "sha256").digest(),
    )


def fingerprint(items):
    if not items:
        raise ValueError("No source files")
    digest = hashlib.sha256(b"FOCUS-FGI-source-v1\0")
    for name, (length, sha) in sorted(items.items()):
        encoded = name.encode("utf-8")
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)
        digest.update(length.to_bytes(8, "big"))
        digest.update(sha)
    return digest.hexdigest(), len(items)


def committed(root, revision):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Supply the reviewed 40-character Git commit")
    # Only the sending side calls Git. Files in a working checkout cannot
    # accidentally change the reference by being staged, edited or ignored.
    raw = subprocess.run(
        ["git", "archive", "--format=tar", revision],
        stdout=subprocess.PIPE,
        check=True,
        cwd=root,
    ).stdout
    items = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tree:
        for entry in tree:
            if entry.isdir():
                continue
            if not entry.isreg():
                raise ValueError("Commit contains unsupported content")
            with tree.extractfile(entry) as stream:
                update(items, entry.name, stream, entry.size)
    return fingerprint(items)


def extracted(root):
    items = {}

    def walk(directory):
        for path in directory.iterdir():
            info = path.lstat()
            if (
                stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0)
                & stat.FILE_ATTRIBUTE_REPARSE_POINT
            ):
                raise ValueError("Links or reparse points are not allowed")
            if stat.S_ISDIR(info.st_mode):
                walk(path)
            elif stat.S_ISREG(info.st_mode):
                with path.open("rb") as stream:
                    update(
                        items, path.relative_to(root).as_posix(), stream, info.st_size
                    )
            else:
                raise ValueError("Unsupported file type")

    walk(root)
    return fingerprint(items)


def verify(root, expected):
    if not re.fullmatch("[0-9a-f]{64}", expected):
        raise ValueError("Supply the trusted 64-character source fingerprint")
    actual, count = extracted(root)
    if actual != expected:
        raise ValueError(
            "Source mismatch. Stop before running any project code. Use a fresh "
            "extraction of the pinned archive before creating .git, caches or local files."
        )
    return actual, count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--commit", help="Sending checkout only. Full Git SHA on main.")
    mode.add_argument("--expect", help="Receiving side. Approved source fingerprint.")
    args = parser.parse_args()
    try:
        if args.commit is not None:
            digest, count = committed(ROOT, args.commit)
            print(f"Commit {args.commit}")
        else:
            digest, count = verify(ROOT, args.expect)
            print("PASS  Private import matches reviewed source")
        print(f"SHA-256 {digest}  ({count} files)")
    except (
        ValueError,
        OSError,
        tarfile.TarError,
        subprocess.CalledProcessError,
    ) as exc:
        parser.exit(1, f"FAIL  {exc}\n")


if __name__ == "__main__":
    main()
