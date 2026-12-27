#!/usr/bin/env python3
"""One scheduled run or a gphotos-cdp post-download callback."""
import datetime
import fcntl
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

ROOT = Path("/backup")
PROFILE = Path("/profile")
RAW = "gphotos_objects"


def directory(path):
    if path.is_symlink() or not path.is_dir():
        raise ValueError(f"Expected a real directory: {path}")
    return path


def child(parent, name):
    path = parent / name
    path.mkdir(exist_ok=True)
    return directory(path)


def organise(root, source):
    raw = directory(directory(root) / RAW)
    if source.is_symlink() or not source.is_file():
        raise ValueError("Expected a regular file")
    source = source.resolve(strict=True)
    source.relative_to(raw.resolve(strict=True))
    when = datetime.datetime.fromtimestamp(source.stat().st_mtime)
    target = child(child(child(root, "photos"), when.strftime("%Y")), when.strftime("%m"))
    if source.suffix.lower() != ".avi":
        result = subprocess.run([
            "exiftool", "-P", "-overwrite_original_in_place",
            "-if", 'not $DateTimeOriginal or abs(${DateTimeOriginal;DateFmt("%s")} - ${FileModifyDate;DateFmt("%s")}) > 86400',
            "-DateTimeOriginal<FileModifyDate", str(source)
        ], stdout=subprocess.DEVNULL)
        if result.returncode not in (0, 2):
            print("Warning: could not update EXIF", file=sys.stderr)
    for number in range(1, 1001):
        name = source.name if number == 1 else f"{source.stem} ({number}){source.suffix}"
        candidate = target / name
        try:
            os.link(source, candidate)
        except FileExistsError:
            if not candidate.is_symlink() and candidate.samefile(source):
                return candidate
        else:
            return candidate
    raise FileExistsError("Too many filename collisions")


def audit(root):
    directory(directory(root) / RAW)
    tree = directory(root / "photos")

    def fail(error):
        raise error

    for folder, _, names in os.walk(tree, onerror=fail):
        for name in names:
            path = Path(folder) / name
            meta = path.lstat()
            if stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1:
                print("Review single-link file:", repr(str(path.relative_to(root))))


def positive(key, default):
    n = int(os.environ.get(key, default))
    if n < 1:
        raise ValueError(f"{key} must be positive")
    return n


def download(raw, profile):
    workers = positive("WORKER_COUNT", 3)
    attempts = positive("SYNC_MAX_RETRIES", 3)
    delay = positive("SYNC_RETRY_BACKOFF", 60)
    args = ["gphotos-cdp", "-profile", str(profile), "-execpath", "/usr/bin/chromium",
            "-dldir", str(raw), "-headless", "-json", "-removed", "-loglevel", "info",
            "-workers", str(workers), "-run", "/app/app.py"]
    for attempt in range(1, attempts + 1):
        rc = subprocess.run(args).returncode
        if rc == 0:
            return 0
        print(f"Download attempt {attempt}/{attempts} exited {rc}", file=sys.stderr)
        if attempt < attempts:
            time.sleep(delay)
    return rc if rc > 0 else 128 - rc


def sync(root, profile):
    for mount in (root, profile):
        if not os.path.ismount(directory(mount)):
            raise ValueError(f"Missing mount: {mount}")
    directory(profile / "Default")
    flags = os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW
    with open(profile / ".google-photos-backup.lock", "a", opener=lambda p, _: os.open(p, flags, 0o600)) as account, \
         open(root / ".google-photos-backup.lock", "a", opener=lambda p, _: os.open(p, flags, 0o600)) as backup:
        for handle in (account, backup):
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        raw = child(root, RAW)
        child(root, "photos")
        status = download(raw, profile)
        if status == 0:
            audit(root)
        return status


if __name__ == "__main__":
    if sys.argv[1:] == ["sync"]:
        sys.exit(sync(ROOT, PROFILE))
    elif sys.argv[1:] == ["audit"]:
        audit(ROOT)
    elif len(sys.argv) == 3:
        organise(ROOT, Path(sys.argv[1]))
    else:
        sys.exit("Expected sync, audit or a downloader callback")
