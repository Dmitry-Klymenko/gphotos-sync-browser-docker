# gphotos-sync-nas

Experimental one-shot Google Photos backup for Linux AMD64. No production
migration has been performed. A passing offline build does not establish
compatibility with a real account, the NAS kernel or an existing Chrome profile.

## Behaviour

Run one job per account from an external scheduler. Mount one writable backup
root and a separate writable, authenticated Chromium profile containing Default.
Locks on both mounts reject overlapping jobs using this wrapper. They do not
coordinate with other software. Never share a live profile with another process.

The downloader stores originals under gphotos_objects. The hook uses local
mtime to create photos/YYYY/MM hard links. Both trees must be on one filesystem.
A name collision adds (2), (3), etc. An existing link at the chosen path is
reused. ExifTool attempts to set missing or more than 24 hours out-of-sync
DateTimeOriginal values except on AVI files. This modifies the downloaded file
and all its hard links. It is not a byte-for-byte archive.

After a successful run, audit reports single-link files without deleting them.
A link count cannot establish provenance. The downloader's -removed option
writes a report. Review logs for metadata warnings and per-item failures.
The wrapper returns the final downloader process status. Defaults are three
workers, three total attempts and a 60-second delay. Set TZ explicitly before
testing month boundaries. The default is UTC.

## Offline verification

Run from the project root with Python 3.9+ and ExifTool installed.

```sh
python3 -B -m unittest -v test_app
docker buildx build --platform linux/amd64 --load -t gphotos-sync-nas:test .
docker run --rm --network none -w /tmp -e PYTHONPATH=/app \
  -v "$PWD/test_app.py:/tmp/test_app.py:ro" --entrypoint python3 \
  gphotos-sync-nas:test -B -m unittest -v test_app
```

Apple Silicon emulation is only a preliminary check. GitHub Actions verifies
the native x86_64 runner and image architecture, runs offline tests and starts
headless Chromium. Dispatch AMD64 container on main to publish the same tested
image to ghcr.io/<lowercase-owner>/gphotos-sync-nas:sha-<commit>. Record the
push digest. No ARM64 image or floating latest tag is produced.

## Isolated evaluation

Use compose.example.yaml only with disposable data. Set IMAGE to the published
image by digest, NAS_UID and NAS_GID to a non-root account with write access,
TEST_PROFILE to a separate pre-authenticated Chromium profile, TEST_BACKUP to
an empty directory, and TZ to the intended IANA timezone. Keep these settings
and all authentication data outside this checkout. Authentication setup and
cron are not included. Do not mount existing production paths.

```sh
docker compose -f compose.example.yaml config -q
docker compose -f compose.example.yaml run --rm sync
docker compose -f compose.example.yaml run --rm sync audit
```

Check a small test account twice for duplicates, EXIF dates, download counts
and matching device/inode numbers. Check browser sandbox compatibility on the
target before considering migration. This uses Debian Chromium instead of
Google Chrome, runs without privileged mode and does not remove browser locks.
The default Docker security profile blocked Chromium namespace creation on
the GitHub runner. Only the offline browser smoke test uses the
[Playwright v1.56.1 seccomp profile](https://github.com/microsoft/playwright/blob/v1.56.1/utils/docker/seccomp_profile.json)
verified by SHA-256 in the workflow. It allows clone, setns and unshare.
The Compose example retains the host defaults. Check compatibility before
mounting an authenticated profile. If Chromium cannot start, stop evaluation
and inspect its diagnostics. Do not disable the browser sandbox.
Keep the current deployment unchanged pending separate migration approval.

## Attribution

The original wrapper and tests in this project are MIT licensed. The design
was informed by [spraot/gphotos-sync](https://github.com/spraot/gphotos-sync),
which credits [JakeWharton/docker-gphotos-sync](https://github.com/JakeWharton/docker-gphotos-sync),
and the operator's NAS hard-link workflow. No upstream shell scripts or
production settings are bundled.

The image builds [spraot/gphotos-cdp](https://github.com/spraot/gphotos-cdp/tree/c317540df771ee72c01c72d1f714ba742696b435)
at the linked revision under Apache-2.0. Its licence and Go module inventory
are installed under /usr/share/doc/gphotos-cdp. Debian, Chromium, ExifTool
and other dependencies retain their respective licences. The project MIT
licence covers only this project's original work.
