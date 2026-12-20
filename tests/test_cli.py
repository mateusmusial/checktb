import pytest

from checktb import cli, config
from checktb.cli import main


@pytest.fixture
def fake_server(monkeypatch):
    """Accept any connection string without a driver or a real server."""
    monkeypatch.setattr(cli, "get_engine", lambda conn_string: None)
    monkeypatch.setattr(cli, "verify_connection", lambda engine: None)


# --- argument parsing ---


def test_no_command_is_usage_error(capsys):
    with pytest.raises(SystemExit) as exc_info:
        main([])

    assert exc_info.value.code == 2
    assert "usage: checktb" in capsys.readouterr().err


# --- connect ---


def test_connect_sqlite_saves_config(sample_db, capsys):
    exit_code = main(["connect", f"sqlite:///{sample_db}"])

    assert exit_code == 0
    assert "Connection successful" in capsys.readouterr().out
    assert config.load_config() == f"sqlite:///{sample_db.resolve()}"


def test_connect_missing_sqlite_file(tmp_path, capsys):
    exit_code = main(["connect", f"sqlite:///{tmp_path / 'missing.db'}"])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "not found" in captured.err
    assert captured.out == ""
    assert not config.CONFIG_FILE.exists()


def test_connect_without_password_removes_old_one(sample_db):
    config.save_password("old-secret")

    exit_code = main(["connect", f"sqlite:///{sample_db}"])

    assert exit_code == 0
    assert config.load_password() is None


def test_connect_stores_url_password_in_keyring(fake_server, capsys):
    exit_code = main(["connect", "postgresql://user:secret@localhost/db"])

    assert exit_code == 0
    assert config.load_password() == "secret"
    assert "secret" not in config.CONFIG_FILE.read_text(encoding="utf-8")
    assert "keyring" in capsys.readouterr().out


def test_connect_broken_keyring(fake_server, broken_keyring, capsys):
    exit_code = main(["connect", "postgresql://user:secret@localhost/db"])

    assert exit_code == 1
    assert "could not store password" in capsys.readouterr().err
    assert not config.CONFIG_FILE.exists()
