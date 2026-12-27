# Google Photos Browser Sync for Docker

Back up Google Photos through a signed-in Chromium browser running in Docker.
Run it on demand or on a schedule, then browse the downloads by year and month.
Sync is one-way. Local edits are never uploaded to Google Photos.
The downloader keeps its working layout. A second directory gives file managers,
photo viewers and media servers a predictable calendar view without storing
the media twice.

For example, a photo dated 15 January 2024 appears as
`photos/2024/01/IMG_1234.JPG`. That name and the download under
`gphotos_objects/` point to the same file. A different photo with the same
name gets `IMG_1234 (2).JPG`.

**Experimental · Linux x86-64 · Docker.** Each invocation runs once and exits.
This project uses [spraot/gphotos-cdp](https://github.com/spraot/gphotos-cdp)
to access Google Photos through Chromium. Changes to Google Photos or an
expired login can interrupt downloads. Offline CI does not test a live account.

## Before you start

- Use one dedicated, signed-in Chromium profile per account. Authentication
  is external. Prepare the profile with a compatible Chromium installation,
  sign in to Google Photos, close Chromium completely and use the profile
  root containing `Default/`. Session portability depends on the browser and
  credential store. Never share a running profile or commit cookies or logs.
- Choose an empty backup directory on a filesystem that supports hard links.
  The two subdirectories must stay on the same filesystem. Both the profile
  and backup directory must be writable by the non-root user running the job.
- **Hard links are two names for the same data.** Editing either changes both.
  Removing one name leaves the other. Keep a separate independent backup.
  ExifTool may modify downloaded files in place when DateTimeOriginal is missing
  or differs from the modification time by more than 24 hours. AVI files skip
  this step. Use another method if you require byte-for-byte originals.

## Try it with Docker Compose

From a checkout of this repository, build the image and run an offline browser
check before giving it access to any account. Use a non-root shell.

```sh
export IMAGE=gphotos-sync-browser-docker:local
docker buildx build --platform linux/amd64 --load -t "$IMAGE" .
export RUN_UID="$(id -u)" RUN_GID="$(id -g)" TZ=UTC

docker run --rm --network none --init --shm-size=1g \
  --user "$RUN_UID:$RUN_GID" --entrypoint timeout "$IMAGE" \
  30 chromium --headless --disable-gpu --user-data-dir=/tmp/browser --dump-dom about:blank
```

Expect an HTML document. If namespace creation fails, stop here. CI uses a
[checksum-pinned Playwright seccomp profile](https://github.com/microsoft/playwright/blob/v1.56.1/utils/docker/seccomp_profile.json)
for its offline browser test. Compose uses host defaults. Review the host's
sandbox support before proceeding. Keep Chromium sandboxing enabled.

Replace the example paths with absolute directories outside the checkout.
Use a small test account first. Set `TZ` to the timezone you want for month
boundaries. The organiser uses the downloaded file's modification time.

```sh
export TEST_PROFILE=/path/to/dedicated-chromium-profile
export TEST_BACKUP=/path/to/empty-backup
docker compose -f compose.example.yaml config -q
docker compose -f compose.example.yaml run --rm sync
docker compose -f compose.example.yaml run --rm sync audit
```

Repeat the sync using the same directories. Check the download count, dates
and any warnings. On Linux, `find "$TEST_BACKUP/gphotos_objects" -samefile
"$TEST_BACKUP/photos/2024/01/IMG_1234.JPG"` finds the corresponding download
after you substitute a real filename.

## Synology Container Manager

The original browser-based workflow has run on Synology. This independent
image has passed offline Linux AMD64 tests. **Live sync with this image on
Synology remains unverified.** Compatibility depends on the CPU, kernel,
container security profile and Chromium login.

1. Use an x86-64 model with Container Manager. Run the offline Chromium
   check above on the target host before attaching any private data.
2. Prepare a separate profile and an empty test folder. Grant a non-root
   account write access to both. Keep the two backup subdirectories inside
   the same shared folder so hard links can work.
3. Adapt the Compose example using the host's absolute paths and numeric
   user and group IDs. Keep those settings private. See Synology's
   [Container Manager project guide](https://kb.synology.com/en-global/DSM/help/ContainerManager/docker_project)
   for working with Compose projects.
4. Run the test twice and check the results before scheduling it in DSM
   Task Scheduler. Use a one-shot task with an explicit working directory,
   environment and writable log directory. A successful job exits normally.

## Schedule and monitor

Schedule the Compose sync command with the same working directory and
environment. Use separate profile and backup roots for each account. The
wrapper locks both directories for the duration of a sync. These locks only
coordinate jobs using this wrapper. The example uses three workers, three
total attempts and a 60-second delay between failed attempts.

The exit status reflects the final downloader attempt unless the wrapper
itself fails. Inspect logs for individual failures. After a successful download,
the audit reports files in the calendar view with a single hard link.
It never deletes them. A link count alone cannot prove which file was removed.

## Images and testing

[GitHub Actions](https://github.com/Dmitry-Klymenko/gphotos-sync-browser-docker/actions/workflows/amd64.yml) builds on AMD64, runs
the tests offline and starts Chromium. A manual run on `main` publishes the
tested image to GHCR. Maintainers can select Docker Hub publication with
the repository secret `DOCKERHUB_TOKEN`. The workflow checks the anonymous
pull and records the digest in its summary. Tags use `sha-<commit>`.

For an existing backup tree, [run-backup.sh](run-backup.sh) accepts an
account label and two absolute paths. It pins the Docker Hub image by digest.
Set `IMAGE_DIGEST` to the full `sha256:…` value from a successful Docker Hub
run and export `RUN_UID`, `RUN_GID` and `TZ` as above. The first invocation
checks Chromium without mounting the profile or backup. Run the second only
after the first succeeds. An optional `CHROMIUM_SECCOMP` path must match
the checksum pinned in the script.

```sh
PREFLIGHT_ONLY=1 sh run-backup.sh example "$TEST_PROFILE" "$TEST_BACKUP"
sh run-backup.sh example "$TEST_PROFILE" "$TEST_BACKUP"
```

Run the local tests with Python 3.9+ and ExifTool installed.

```sh
python3 -B -m unittest -v test_app
```

## Credits and licence

- **[spraot/gphotos-sync](https://github.com/spraot/gphotos-sync)** is the
  original Docker project that inspired this implementation, including the
  post-download hook and EXIF handling. This repository implements its own
  Python wrapper, hard-link organiser and audit.
- **[spraot/gphotos-cdp](https://github.com/spraot/gphotos-cdp/tree/c317540df771ee72c01c72d1f714ba742696b435)**
  performs the actual Google Photos downloads. The image includes the pinned
  downloader's Apache-2.0 licence and Go module inventory under
  `/usr/share/doc/gphotos-cdp/`.
- **[Jake Wharton's docker-gphotos-sync](https://github.com/JakeWharton/docker-gphotos-sync)**
  is the earlier project credited by spraot.

The [MIT licence](LICENSE) applies to this project's original work. Chromium,
Debian, ExifTool and other dependencies retain their own licences.
