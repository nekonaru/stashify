# Changelog

All notable changes to Stashify are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## v1.5.1

Polish pass: safer sync dry runs, a stricter meta command, and tests that no longer depend on FFmpeg being installed.

### Bug fixes

- **Sync dry run is now read-only.** `stashify sync --dry-run` used to delete removed tracks and rewrite the state file; it now only prints what would be removed and downloaded.
- **Meta no longer disables cover or lyrics after one failed fetch.** A missing cover for one file used to turn embedding off for every later file in the same run.
- **Meta checks files before network calls.** Missing files are reported immediately, without contacting Spotify.
- **Doctor handles a missing Downloads folder.** A folder that does not exist yet is reported as "will be created" when its parent is writable, instead of failing.
- **Zero-byte leftovers are re-downloaded.** An empty file from an earlier failed attempt is no longer treated as a finished track.
- **Tests are hermetic.** The download tests no longer depend on ffprobe being installed on the machine running them.
- **Download fallback stays audio-only.** The post-conversion file picker ignores non-audio leftovers such as subtitles or thumbnails.

### Improvements

- **Sync summary counts real downloads.** The final line reports how many tracks were actually downloaded, not how many were planned.
- **Empty folders are pruned.** Removing tracks during sync also removes the folders they leave empty, never the output folder itself.
- **Faster embed parsing.** Page bodies are collected as chunks and joined once instead of repeatedly concatenated.
- **Consistent duplicate detection.** Target paths are compared case-insensitively on Windows, so two tracks that differ only in case cannot overwrite each other.
- **Fallback tagging writes lyrics too.** Containers without a dedicated tagging path now get best-effort lyrics as well.

### Usage

```bash
pip install --upgrade stashify-cli
stashify sync "https://open.spotify.com/playlist/PLAYLIST_ID" -o "D:\Music\MyList" --dry-run
```

## v1.5.0

Downloads are verified after the fact, SoundCloud backs up YouTube, and downloads can drop straight into a playlist file.

### New features

- **SoundCloud fallback.** When YouTube yields nothing acceptable (blocked, age-restricted, geo-locked), SoundCloud is tried next with a strict 15-second duration cap so 30-second previews are never saved as tracks.
- **ffprobe integrity verification.** Every downloaded file is probed before tagging; corrupt files are deleted and reported at the end, suspicious durations (for example a 10-hour loop mis-matched as the song) are flagged in the line output. Disable with `--no-verify`.
- **`--m3u` playlist output.** Writes an Extended M3U playlist (`stashify.m3u` in the output folder) of the downloaded files with relative paths, ready for VLC, foobar2000 or similar.
- **`--cookies-from-browser`.** Pass `chrome`, `chromium`, `edge`, `firefox` or `brave` to yt-dlp when YouTube requires a browser session.

### Bug fixes

- **Console output encoding.** Stdout and stderr are switched to UTF-8 (with replacement) so non-Latin titles print instead of crashing a cp1252 console.
- **Overly permissive matcher.** YouTube candidates with duration off by more than 120 seconds are now rejected in favor of the SoundCloud fallback, instead of being saved as-is.
- **Verifier failures no longer delete files.** If ffprobe is missing or times out, the download is kept and reported as "could not verify"; only confirmed-corrupt files are deleted and reported as failed.

### Usage

```bash
pip install --upgrade stashify-cli
stashify download "https://open.spotify.com/playlist/PLAYLIST_ID" --m3u
```

## v1.4.0

Stashify gets a built-in health check, faster dry runs and more reliable lyrics.

### New features

- **`stashify doctor`.** Checks Python, FFmpeg, downloads folder, Spotify embed pages, YouTube search and the lyrics API, and prints a pass/fail report. Use it when a download fails and you want to know which part of the stack is broken.

### Improvements

- **Lyrics from lrclib.net.** Better matching using artist, title, album and duration, with lyrics.ovh as fallback. Instrumental tracks get no lyrics instead of mis-matched ones.
- **Skip detail lookups when not needed.** `--dry-run` and `url` no longer fetch per-track details, cutting network traffic for large playlists.
- **Symmetric cover and lyrics flags.** `--cover`, `--no-cover`, `--lyrics` and `--no-lyrics` work as a pair, so the CLI can override the config in both directions.

### Bug fixes

- **`meta --no-cover` / `--no-lyrics` honored.** The command read the config file and ignored the flag, now the flag wins.
- **`url` gains `--provider`.** The flag was missing from the `url` command, now all metadata commands accept it.
- **Consistent shared flags.** `--provider` and `--no-details` moved to one shared parser so every metadata command offers them.

### Usage

```bash
pip install --upgrade stashify-cli
stashify doctor
stashify download "https://open.spotify.com/playlist/PLAYLIST_ID"
```

## v1.3.0

Stashify now ships as a properly packaged PyPI distribution, ready to publish with a trusted publisher.

### New features

- **PyPI packaging.** Stashify is distributed on PyPI as `stashify-cli` (the name `stashify` already belongs to someone else). The `stashify` command and import name are unchanged; `pip install stashify-cli` is the new recommended install.

### Improvements

- **Trusted publishing.** A manual publish workflow builds the wheel and sdist, checks them with `twine check`, smoke tests the wheel and publishes over OIDC without any stored API token.
- **Complete metadata.** Project URLs, SPDX license expression, license file and classifiers set; PyPI now renders the full README.
- **Pre-commit hook.** Optional `.pre-commit-config.yaml` runs ruff and gitleaks before each commit.

### Usage

Until the first PyPI publish (one-time maintainer setup, then run **Publish** from the Actions tab on the tag):

```bash
pip install git+https://github.com/nekonaru/stashify.git
stashify download "https://open.spotify.com/playlist/PLAYLIST_ID"
```

After the package is live on PyPI:

```bash
pip install stashify-cli
stashify download "https://open.spotify.com/playlist/PLAYLIST_ID"
```

## v1.2.1

Internal audit: every entry point re-checked, real end-to-end downloads verified, security pass re-run.

### Bug fixes

- **Sync state portability.** `stashify.sync.json` stores forward slashes, and older files with OS backslashes are read correctly, so deletes never silently fail after a folder is moved between OSes.
- **Bitrate validation.** `--bitrate` now rejects malformed values up front instead of feeding them to the converter.
- **Clear error for unwritable output.** Writing `--save-file` to an unwritable path now reports a clear error instead of a raw OS traceback.

### Improvements

- **Parallel and ordered URL lookup.** `stashify url` resolves tracks in parallel and keeps the input order.
- **Deeper JSON hardening.** RecursionError from deeply nested embed pages produces a clear error, and WAV tagging is covered by a round trip test.

### Usage

```bash
pip install --upgrade git+https://github.com/nekonaru/stashify.git
stashify download "https://open.spotify.com/playlist/PLAYLIST_ID"
```

## v1.2.0

Downloads now land in the operating system's Downloads folder, and large playlists download in parallel.

### New features

- **Parallel downloads.** `--jobs N` downloads up to 8 tracks at once, default 2, results are written in input order and duplicate target names never clobber each other.
- **Fallback search.** If YouTube returns nothing for `artist - title`, Stashify retries without the dash and with `audio` appended before giving up.

### Improvements

- **Downloads folder default.** Output defaults to the OS downloads folder (`%USERPROFILE%\Downloads` on Windows, `~/Downloads` or `XDG_DOWNLOAD_DIR` on macOS and Linux), override with `-o`, `output_dir` or `STASHIFY_DOWNLOAD_DIR`.
- **Output location printed.** Every run prints `Saving to:` so the destination is always visible.
- **Parallel metadata.** Per-track detail lookups and metadata enrichment run four at a time.

### Usage

```bash
pip install --upgrade git+https://github.com/nekonaru/stashify.git
stashify download "https://open.spotify.com/playlist/PLAYLIST_ID"
```

## v1.1.0

Stashify works out of the box with any Spotify account: metadata now comes from Spotify's public pages, no developer app or Premium needed.

### New features

- **Embed provider.** Metadata is read from Spotify's public embed pages, so tracks, albums, artist top tracks and public playlists resolve without an account, login or API key.
- **Per-track enrichment.** Artists, release year and cover art are resolved per track for playlists, disable with `--no-details`.

### Improvements

- **Public-page diagnostics.** Private or removed links now produce a clear message instead of a silent failure.
- **Official API updated.** February 2026 Web API changes are applied: playlists and artist top tracks are rejected with guidance on `--provider api` (tracks and albums still work there), and 403 responses now include the server's message.

### Usage

```bash
pip install --upgrade git+https://github.com/nekonaru/stashify.git
stashify download "https://open.spotify.com/playlist/PLAYLIST_ID"
```

## v1.0.0

Stashify resolves any Spotify link to a properly tagged audio file on your machine, sourced from YouTube.

### New features

- **Download command.** Track, album, playlist and artist links download to local files as MP3, M4A, Opus, FLAC or WAV, with cover art, lyrics, album, track number, release year and ISRC written into the tags.
- **Best-match source.** YouTube candidates are scored on duration and word overlap, low-scoring matches are rejected instead of downloaded.
- **Save command.** Dump the resolved metadata for a link as JSON without downloading audio.
- **URL command.** Print the matched source URL per track for inspection.
- **Meta command.** Retag existing audio files with the metadata from a Spotify link, in file order.
- **Sync command.** Keep a folder in sync with a playlist through a `stashify.sync.json` state file, new tracks are downloaded and removed tracks are deleted, everything else is untouched.
- **Path templates.** Output names come from a template with `{artist}`, `{title}` and friends, subfolders included, illegal characters removed automatically.
- **Dry run.** `--dry-run` prints the matched source per track without downloading anything.
- **Config file.** Non-secret preferences live in a per-user `config.json`, command line flags always win.

### Improvements

- **Safe file naming.** Template segments are sanitized for every supported OS and collisions are handled predictably.
- **Security policy.** `SECURITY.md` published, with credentials read from the environment only.
- **CI.** Ruff and the test suite run on Python 3.10 and 3.12 on every push and pull request.

### Usage

```bash
pip install git+https://github.com/nekonaru/stashify.git
export SPOTIFY_CLIENT_ID="your-client-id"
export SPOTIFY_CLIENT_SECRET="your-client-secret"
stashify download "https://open.spotify.com/playlist/PLAYLIST_ID"
```
