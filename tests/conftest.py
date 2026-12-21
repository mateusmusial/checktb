import sqlite3

import pytest
from keyring.errors import KeyringError, PasswordDeleteError

from checktb import cli, config
from checktb.db import get_engine, get_table, profile_table


@pytest.fixture
def sample_db(tmp_path):
    """Create a small SQLite database with known data and return its path."""
    db_path = tmp_path / "sample.db"
    connection = sqlite3.connect(db_path)
    connection.executescript("""
        CREATE TABLE people (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            city TEXT,
            age INTEGER,
            country TEXT,
            signup_date DATE,
            notes TEXT
        );

        INSERT INTO people VALUES
            (1, 'Ana',   'Lisbon', 30,   'BR', '2024-01-01', NULL),
            (2, 'Bruno', 'Porto',  NULL, 'BR', '2024-01-05', NULL),
            (3, 'Carla', 'Lisbon', 40,   'BR', '2024-01-11', NULL),
            (4, 'Diego', NULL,     30,   'BR', NULL,         NULL),
            (5, 'Elisa', '   ',    50,   'BR', '2024-01-11', NULL);
    """)
    connection.commit()
    connection.close()
    return db_path


@pytest.fixture
def engine(sample_db):
    return get_engine(f"sqlite:///{sample_db}")


@pytest.fixture
def people(engine):
    return get_table(engine, "people")


@pytest.fixture
def profiles(engine, people):
    """Profile of the people table, indexed by column name."""
    return {p["name"]: p for p in profile_table(engine, people)}


# --- isolation from the real config file, keyring and environment ---


class FakeKeyring:
    """In-memory replacement for the system keyring."""

    def __init__(self):
        self.passwords = {}

    def set_password(self, service, key, password):
        self.passwords[(service, key)] = password

    def get_password(self, service, key):
        return self.passwords.get((service, key))

    def delete_password(self, service, key):
        try:
            del self.passwords[(service, key)]
        except KeyError:
            raise PasswordDeleteError("password not found") from None


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch):
    """Point the config file to a temporary folder and clear CHECKTB_PASSWORD."""
    config_dir = tmp_path / "config"
    config_file = config_dir / "config.json"
    monkeypatch.setattr(config, "CONFIG_DIR", config_dir)
    monkeypatch.setattr(config, "CONFIG_FILE", config_file)
    # cli.py imports CONFIG_FILE by name, so it holds its own reference
    monkeypatch.setattr(cli, "CONFIG_FILE", config_file)
    monkeypatch.delenv(config.PASSWORD_ENV_VAR, raising=False)


@pytest.fixture(autouse=True)
def fake_keyring(monkeypatch):
    fake = FakeKeyring()
    for name in ("set_password", "get_password", "delete_password"):
        monkeypatch.setattr(config.keyring, name, getattr(fake, name))
    return fake


@pytest.fixture
def broken_keyring(monkeypatch):
    """Simulate a system without a usable keyring."""

    def fail(*args):
        raise KeyringError("keyring unavailable")

    for name in ("set_password", "get_password", "delete_password"):
        monkeypatch.setattr(config.keyring, name, fail)
