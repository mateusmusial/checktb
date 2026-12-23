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


# --- check ---


@pytest.fixture
def connected_db(sample_db):
    """Save a connection to the sample database, as 'checktb connect' would do."""
    config.save_config(f"sqlite:///{sample_db}")
    return sample_db


def test_check_prints_profile(connected_db, capsys):
    exit_code = main(["check", "people"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "people" in captured.out
    assert "signup_date (DATE)" in captured.out
    assert "possible key" in captured.out
    assert captured.err == ""


@pytest.mark.parametrize(
    ("table", "message"),
    [
        ("missing_table", "'missing_table' not found"),
        ("a.b.c", "invalid table name"),
    ],
)
def test_check_bad_table(connected_db, capsys, table, message):
    exit_code = main(["check", table])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert message in captured.err
    assert captured.out == ""


def test_check_missing_db_file(connected_db, capsys):
    # regression: a deleted SQLite file crashed check with a traceback
    connected_db.unlink()

    exit_code = main(["check", "people"])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "database file not found" in captured.err
    assert captured.out == ""


def test_check_top_limits_values(connected_db, capsys):
    exit_code = main(["check", "people", "--top", "1"])

    out = capsys.readouterr().out
    assert exit_code == 0
    assert "Lisbon" in out  # most frequent city
    assert "Porto" not in out


def test_check_top_default(connected_db, capsys):
    main(["check", "people"])

    assert "Porto" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("0", "must be at least 1"),
        ("-3", "must be at least 1"),
        ("abc", "'abc' is not an integer"),
        ("2.5", "'2.5' is not an integer"),
    ],
)
def test_check_top_invalid_value(capsys, value, message):
    with pytest.raises(SystemExit) as exc_info:
        main(["check", "people", "--top", value])

    assert exc_info.value.code == 2
    assert message in capsys.readouterr().err


def test_check_selected_columns(connected_db, capsys):
    exit_code = main(["check", "people", "--columns", "city, age"])

    out = capsys.readouterr().out
    assert exit_code == 0
    assert "Columns:    2" in out
    assert out.index("city (") < out.index("age (")  # requested order
    assert "signup_date" not in out


def test_check_unknown_columns(connected_db, capsys):
    exit_code = main(["check", "people", "--columns", "foo,city,bar"])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "column(s) not found in 'people': foo, bar" in captured.err
    assert captured.out == ""


@pytest.mark.parametrize("value", ["", "city,", "city,,age", " , "])
def test_check_columns_empty_name(capsys, value):
    with pytest.raises(SystemExit) as exc_info:
        main(["check", "people", "--columns", value])

    assert exc_info.value.code == 2
    assert "empty column name" in capsys.readouterr().err


# --- check and status: problems with the saved connection ---


@pytest.mark.parametrize("argv", [["check", "people"], ["status"]])
def test_without_connection(capsys, argv):
    exit_code = main(argv)

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "no connection configured" in captured.err
    assert captured.out == ""


@pytest.mark.parametrize("argv", [["check", "people"], ["status"]])
@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("{bad json", "invalid config file"),
        ('{"connection_string": "not a url"}', "invalid connection string"),
    ],
)
def test_invalid_config(capsys, argv, content, message):
    config.CONFIG_DIR.mkdir(parents=True)
    config.CONFIG_FILE.write_text(content, encoding="utf-8")

    exit_code = main(argv)

    captured = capsys.readouterr()
    assert exit_code == 1
    assert message in captured.err
    assert "Run 'checktb connect' again" in captured.err


# --- status ---


def test_status_ok(connected_db, capsys):
    exit_code = main(["status"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert str(connected_db) in captured.out
    assert str(config.CONFIG_FILE) in captured.out
    assert "Status: OK" in captured.out
    assert captured.err == ""


def test_status_missing_db_file(connected_db, capsys):
    connected_db.unlink()

    exit_code = main(["status"])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "Status: FAILED" in captured.out
    assert "not found" in captured.out


def test_status_password_from_keyring(fake_server, capsys):
    config.save_config("postgresql://user@localhost/db")
    config.save_password("secret")

    exit_code = main(["status"])

    out = capsys.readouterr().out
    assert exit_code == 0
    assert "system keyring" in out
    assert "user:***@localhost" in out
    assert "secret" not in out


def test_status_password_from_env(fake_server, monkeypatch, capsys):
    config.save_config("postgresql://user@localhost/db")
    config.save_password("from-keyring")
    monkeypatch.setenv(config.PASSWORD_ENV_VAR, "from-env")

    exit_code = main(["status"])

    out = capsys.readouterr().out
    assert exit_code == 0
    assert f"environment variable {config.PASSWORD_ENV_VAR}" in out
    assert "from-env" not in out


def test_status_password_in_config_file(fake_server, capsys):
    config.save_config("postgresql://user:secret@localhost/db")

    exit_code = main(["status"])

    out = capsys.readouterr().out
    assert exit_code == 0
    assert "plaintext" in out
    assert "secret" not in out


# --- disconnect ---


def test_disconnect_removes_config_and_password(connected_db, capsys):
    config.save_password("secret")

    exit_code = main(["disconnect"])

    assert exit_code == 0
    assert "Disconnected" in capsys.readouterr().out
    assert not config.CONFIG_FILE.exists()
    assert config.load_password() is None
    assert connected_db.exists()  # only the saved connection is removed


def test_disconnect_twice_is_not_an_error(connected_db, capsys):
    main(["disconnect"])
    capsys.readouterr()  # discard the output of the first call

    exit_code = main(["disconnect"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "Nothing to do" in captured.out
    assert captured.err == ""


def test_disconnect_broken_keyring_keeps_config(connected_db, broken_keyring, capsys):
    exit_code = main(["disconnect"])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "could not remove password" in captured.err
    assert captured.out == ""
    assert config.CONFIG_FILE.exists()


def test_disconnect_config_file_not_removable(connected_db, monkeypatch, capsys):
    def fail():
        raise PermissionError("permission denied")

    monkeypatch.setattr(cli, "delete_config", fail)

    exit_code = main(["disconnect"])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "could not remove config file" in captured.err
    assert captured.out == ""


# --- argument types ---


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("city", ["city"]),
        ("city,age", ["city", "age"]),
        (" city , age ", ["city", "age"]),
        ("age,city,age", ["age", "city"]),  # duplicates removed, first kept
    ],
)
def test_column_list(value, expected):
    assert cli.column_list(value) == expected
