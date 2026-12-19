

import json
import subprocess

import pytest

from stashify.download import (
    _ffprobe_duration,
    download_audio,
    validate_bitrate,
    verify_media,
)
from stashify.errors import DownloadError
from stashify.models import Track
from stashify.sources import Source


@pytest.mark.parametrize(
    "bitrate",
    ["128k", "192k", "320k", "192", "128K", " 96k "],
)
def test_validate_bitrate_accepts(bitrate):
    assert validate_bitrate(bitrate) in {"128k", "192k", "320k", "192", "96k"}


@pytest.mark.parametrize(
    "bitrate",
    ["", "banana", "k", "1k9", "128kk", "--audio-bitrate", "0x20"],
)
def test_validate_bitrate_rejects(bitrate):
    with pytest.raises(DownloadError):
        validate_bitrate(bitrate)


def make_track(duration_ms=213573):
    return Track(
        title="Song",
        artists=["Artist"],
        duration_ms=duration_ms,
    )


def test_missing_file_fails(tmp_path):
    ok, detail = verify_media(tmp_path / "missing.mp3", make_track())
    assert ok is False
    assert "missing" in detail


def test_empty_file_fails(tmp_path):
    target = tmp_path / "empty.mp3"
    target.write_bytes(b"")
    ok, detail = verify_media(target, make_track())
    assert ok is False
    assert "empty" in detail


def test_verified_when_duration_close(monkeypatch, tmp_path):
    target = tmp_path / "track.mp3"
    target.write_bytes(b"not really audio")
    monkeypatch.setattr("stashify.download.shutil.which", lambda name: "ffprobe")
    monkeypatch.setattr(
        "stashify.download._ffprobe_duration", lambda path, ffprobe=None: 214.0
    )
    ok, detail = verify_media(target, make_track(213573))
    assert ok is True
    assert "verified" in detail


def test_warning_when_duration_wildly_off(monkeypatch, tmp_path):
    target = tmp_path / "track.mp3"
    target.write_bytes(b"some audio")
    monkeypatch.setattr("stashify.download.shutil.which", lambda name: "ffprobe")
    monkeypatch.setattr(
        "stashify.download._ffprobe_duration", lambda path, ffprobe=None: 900.0
    )
    ok, detail = verify_media(target, make_track(213573))
    assert ok is True
    assert "mismatch" in detail


def test_corrupt_ffprobe_failure(monkeypatch, tmp_path):
    target = tmp_path / "track.mp3"
    target.write_bytes(b"definitely not audio")
    monkeypatch.setattr("stashify.download.shutil.which", lambda name: "ffprobe")

    def boom(path, ffprobe=None):
        from stashify.errors import DownloadError

        raise DownloadError("ffprobe could not read")

    monkeypatch.setattr("stashify.download._ffprobe_duration", boom)
    ok, detail = verify_media(target, make_track())
    assert ok is False
    assert "ffprobe" in detail


def test_missing_ffprobe_keeps_file(monkeypatch, tmp_path):
    target = tmp_path / "track.mp3"
    target.write_bytes(b"these are the bytes that matter")
    monkeypatch.setattr("stashify.download.shutil.which", lambda name: None)
    ok, detail = verify_media(target, make_track())
    assert ok is True
    assert "could not verify" in detail
    assert target.exists()


def test_ffprobe_timeout_keeps_file(monkeypatch, tmp_path):
    target = tmp_path / "track.mp3"
    target.write_bytes(b"slow disk, big file")
    monkeypatch.setattr("stashify.download.shutil.which", lambda name: "ffprobe")

    def boom(path, ffprobe=None):
        from stashify.errors import DownloadError

        raise DownloadError(f"ffprobe timed out on {path}.")

    monkeypatch.setattr("stashify.download._ffprobe_duration", boom)
    ok, detail = verify_media(target, make_track())
    assert ok is True
    assert "could not verify" in detail


# _ffprobe_duration --------------------------------------------------------


def _completed(stdout="", stderr="", returncode=0):
    return subprocess.CompletedProcess(
        args=["ffprobe"], returncode=returncode, stdout=stdout, stderr=stderr
    )


def test_ffprobe_duration_parses_json(monkeypatch, tmp_path):
    target = tmp_path / "track.mp3"
    target.write_bytes(b"x")
    monkeypatch.setattr(
        "stashify.download.subprocess.run",
        lambda command, **kwargs: _completed(json.dumps({"format": {"duration": "123.45"}})),
    )
    assert _ffprobe_duration(target, "ffprobe") == pytest.approx(123.45)


def test_ffprobe_duration_reports_bad_exit(monkeypatch, tmp_path):
    target = tmp_path / "track.mp3"
    target.write_bytes(b"x")
    monkeypatch.setattr(
        "stashify.download.subprocess.run",
        lambda command, **kwargs: _completed(stderr="Invalid data found", returncode=1),
    )
    with pytest.raises(DownloadError, match="Invalid data found"):
        _ffprobe_duration(target, "ffprobe")


def test_ffprobe_duration_reports_timeout(monkeypatch, tmp_path):
    target = tmp_path / "track.mp3"
    target.write_bytes(b"x")

    def timeout(command, **kwargs):
        raise subprocess.TimeoutExpired(cmd="ffprobe", timeout=30)

    monkeypatch.setattr("stashify.download.subprocess.run", timeout)
    with pytest.raises(DownloadError, match="timed out"):
        _ffprobe_duration(target, "ffprobe")


def test_ffprobe_duration_reports_missing_binary(monkeypatch, tmp_path):
    target = tmp_path / "track.mp3"
    target.write_bytes(b"x")

    def missing(command, **kwargs):
        raise FileNotFoundError()

    monkeypatch.setattr("stashify.download.subprocess.run", missing)
    with pytest.raises(DownloadError, match="not runnable"):
        _ffprobe_duration(target, "ffprobe")


# download_audio validation ------------------------------------------------


def _source():
    return Source(url="https://www.youtube.com/watch?v=abc", title="x")


def test_download_audio_rejects_unknown_format(tmp_path):
    with pytest.raises(DownloadError, match="Unsupported audio format"):
        download_audio(_source(), tmp_path / "song", audio_format="ogg")


def test_download_audio_rejects_bad_bitrate(tmp_path):
    with pytest.raises(DownloadError, match="Invalid bitrate"):
        download_audio(_source(), tmp_path / "song", bitrate="banana")


def test_download_audio_requires_ffmpeg(monkeypatch, tmp_path):
    monkeypatch.setattr("stashify.download.ffmpeg_available", lambda: False)
    with pytest.raises(DownloadError, match="FFmpeg"):
        download_audio(_source(), tmp_path / "song")
