import pytest

from checktb import config
from checktb.config import (
    ConfigError,
    PasswordStoreError,
    delete_config,
    delete_password,
    get_env_password,
    load_config,
    load_password,
    resolve_password,
    save_config,
    save_password,
)

# --- config file ---


def test_save_and_load_config():
    save_config("sqlite:///test.db")
    assert load_config() == "sqlite:///test.db"


def test_load_config_missing_file():
    with pytest.raises(FileNotFoundError):
        load_config()


@pytest.mark.parametrize(
    "content",
    [
        "{bad json",  # JSONDecodeError
        "{}",  # KeyError: no connection_string
        "[]",  # TypeError: valid JSON with the wrong shape
    ],
)
def test_load_config_invalid_file(content):
    config.CONFIG_DIR.mkdir(parents=True)
    config.CONFIG_FILE.write_text(content, encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config()


def test_delete_config():
    save_config("sqlite:///test.db")
    delete_config()
    assert not config.CONFIG_FILE.exists()


def test_delete_config_missing_file():
    with pytest.raises(FileNotFoundError):
        delete_config()


# --- environment variable ---


def test_get_env_password_unset():
    assert get_env_password() is None


def test_get_env_password_empty_is_none(monkeypatch):
    monkeypatch.setenv(config.PASSWORD_ENV_VAR, "")
    assert get_env_password() is None


def test_get_env_password_set(monkeypatch):
    monkeypatch.setenv(config.PASSWORD_ENV_VAR, "secret")
    assert get_env_password() == "secret"


# --- keyring ---


def test_save_load_and_delete_password():
    save_password("secret")
    assert load_password() == "secret"
    delete_password()
    assert load_password() is None


def test_delete_password_when_nothing_stored():
    delete_password()  # idempotent: must not raise


def test_save_password_broken_keyring(broken_keyring):
    with pytest.raises(PasswordStoreError):
        save_password("secret")


def test_load_password_broken_keyring_is_none(broken_keyring):
    assert load_password() is None  # unavailable keyring is not fatal on read


def test_delete_password_broken_keyring(broken_keyring):
    with pytest.raises(PasswordStoreError):
        delete_password()


# --- password resolution ---


def test_resolve_password_none():
    assert resolve_password() == (None, None)


def test_resolve_password_from_keyring():
    save_password("from-keyring")
    assert resolve_password() == ("from-keyring", "keyring")


def test_resolve_password_env_takes_priority(monkeypatch):
    save_password("from-keyring")
    monkeypatch.setenv(config.PASSWORD_ENV_VAR, "from-env")
    assert resolve_password() == ("from-env", "env")
