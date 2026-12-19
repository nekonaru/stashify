import pytest

from stashify.cli import main


def test_help(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    assert "download" in capsys.readouterr().out


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "stashify" in capsys.readouterr().out


def test_missing_command():
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2


def test_save_api_without_credentials(monkeypatch, capsys):
    monkeypatch.delenv("SPOTIFY_CLIENT_ID", raising=False)
    monkeypatch.delenv("SPOTIFY_CLIENT_SECRET", raising=False)
    code = main([
        "save",
        "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC",
        "--provider", "api",
    ])
    assert code == 1
    captured = capsys.readouterr()
    assert "credentials" in (captured.err + captured.out).lower()


def test_meta_api_without_credentials(monkeypatch, capsys, tmp_path):
    audio = tmp_path / "song.mp3"
    audio.write_bytes(b"x")
    monkeypatch.delenv("SPOTIFY_CLIENT_ID", raising=False)
    monkeypatch.delenv("SPOTIFY_CLIENT_SECRET", raising=False)
    code = main([
        "meta",
        str(audio),
        "--url",
        "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC",
        "--provider", "api",
    ])
    assert code == 1


def test_meta_missing_files_checked_before_network(monkeypatch, tmp_path, capsys):
    def must_not_fetch(args, urls):
        raise AssertionError("metadata fetched before files were validated")

    monkeypatch.setattr("stashify.cli._fetch", must_not_fetch)
    code = main([
        "meta",
        str(tmp_path / "missing.mp3"),
        "--url",
        "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC",
    ])
    assert code == 1
    assert "File not found" in capsys.readouterr().out


def test_meta_failed_cover_fetch_does_not_disable_later_files(monkeypatch, tmp_path):
    from stashify.models import Track

    files = [tmp_path / f"song{i}.mp3" for i in range(2)]
    for f in files:
        f.write_bytes(b"x")
    tracks = [Track(title=f"Song {i}", artists=["Artist"]) for i in range(2)]
    monkeypatch.setattr("stashify.cli._fetch", lambda args, urls: tracks)
    # First cover fetch fails (None), the second would succeed.
    covers = iter([None, (b"png", "image/png")])
    monkeypatch.setattr(
        "stashify.cli.fetch_cover", lambda track: next(covers, (b"png", "image/png"))
    )
    monkeypatch.setattr("stashify.cli.fetch_lyrics", lambda track: None)
    tagged = []
    monkeypatch.setattr(
        "stashify.cli.tag_file",
        lambda path, track, cover, lyrics: tagged.append((path.name, cover)),
    )
    code = main([
        "meta", str(files[0]), str(files[1]),
        "--url", "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC",
    ])
    assert code == 0
    # The second file still gets its cover even though the first fetch failed.
    assert tagged[1][1] == (b"png", "image/png")


def test_sync_dry_run_is_side_effect_free(monkeypatch, tmp_path, capsys):
    from stashify.models import Track

    out_dir = tmp_path / "music"
    out_dir.mkdir()
    state_path = out_dir / "stashify.sync.json"
    state_path.write_text(
        '{"version": 1, "url": "", "entries": [{"key": "old", "path": "old.mp3"}]}',
        encoding="utf-8",
    )
    (out_dir / "old.mp3").write_bytes(b"x")
    tracks = [Track(title="New", artists=["Artist"])]

    monkeypatch.setattr("stashify.cli._fetch", lambda args, urls: tracks)
    monkeypatch.setattr(
        "stashify.cli.process_tracks",
        lambda missing, options: [],
    )

    def must_not_delete(*args, **kwargs):
        raise AssertionError("dry run deleted files")

    monkeypatch.setattr("stashify.cli.remove_entries", must_not_delete)
    monkeypatch.setattr("stashify.cli.save_state", must_not_delete)

    code = main([
        "sync", "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC",
        "-o", str(out_dir), "--dry-run",
    ])
    assert code == 0
    assert "Would remove" in capsys.readouterr().out
    assert (out_dir / "old.mp3").exists()
    assert "old" in state_path.read_text(encoding="utf-8")


def test_dry_run_skips_detail_lookups(monkeypatch, capsys):
    recorded = []

    class FakeResolver:
        def __init__(self, detailed=True, timeout=20):
            recorded.append(detailed)

        def fetch_tracks(self, url):
            return []

    monkeypatch.setattr("stashify.cli.EmbedResolver", FakeResolver)
    main(["url", "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC"])
    main(["download", "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC", "--dry-run"])
    main(["save", "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC"])
    assert recorded == [False, False, True]


def test_no_cover_flag_forces_off(monkeypatch, tmp_path, capsys):
    """The --no-cover CLI flag is available and maps to --cover=false."""
    import argparse

    from stashify.cli import _options

    monkeypatch.setenv("STASHIFY_DOWNLOAD_DIR", str(tmp_path))
    monkeypatch.setattr("stashify.cli.load_config", lambda *a, **k: {})
    base = dict(
        output=None, template=None, audio_format=None, bitrate=None,
        overwrite=None, dry_run=None, cover=False, lyrics=None, jobs=None,
        provider=None, detailed=None,
    )
    options = _options(argparse.Namespace(**base))
    assert options.embed_cover is False
    assert options.embed_lyrics is True


def test_url_output_order_preserved(monkeypatch, capsys):
    from stashify.models import Track
    from stashify.sources import Source

    tracks = [Track(title=f"Song {i}", artists=["Artist"]) for i in range(6)]
    monkeypatch.setattr("stashify.cli._fetch", lambda args, urls: tracks)
    monkeypatch.setattr(
        "stashify.cli.find_source",
        lambda track, **kwargs: Source(
            url=f"https://youtu.be/id{track.title[-1]}", title=track.title
        ),
    )
    code = main(["url", "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC"])
    captured = capsys.readouterr().out
    lines = captured.strip().splitlines()
    assert [line.rsplit("id", 1)[-1] for line in lines] == ["0", "1", "2", "3", "4", "5"]
    assert code == 0


def test_url_failure_exit_code(monkeypatch, capsys):
    from stashify.errors import StashifyError
    from stashify.models import Track

    tracks = [Track(title="Song", artists=["Artist"])]
    monkeypatch.setattr("stashify.cli._fetch", lambda args, urls: tracks)

    def boom(track, **kwargs):
        raise StashifyError("no results")

    monkeypatch.setattr("stashify.cli.find_source", boom)
    code = main(["url", "https://open.spotify.com/track/4uLU6hMCjMI75M1A2tKUQC"])
    assert code == 1
    assert "no results" in capsys.readouterr().out
