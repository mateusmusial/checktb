import json
import os
from pathlib import Path

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

CONFIG_DIR = Path.home() / ".config" / "checktb"
CONFIG_FILE = CONFIG_DIR / "config.json"
PASSWORD_ENV_VAR = "CHECKTB_PASSWORD"
KEYRING_SERVICE = "checktb"
KEYRING_KEY = "default"


def save_config(conn_string):
    file_content = {"connection_string": conn_string}
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(data=json.dumps(file_content, indent=2), encoding="utf-8")


class ConfigError(Exception):
    """Raised when the config file exists but cannot be read."""


def load_config() -> str:
    try:
        file_content = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return file_content["connection_string"]
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        raise ConfigError(f"invalid config file {CONFIG_FILE}: {e}") from e


def delete_config():
    CONFIG_FILE.unlink()


def resolve_password():
    """Return (password, source); source is "env", "keyring" or None."""
    password = get_env_password()
    if password:
        return password, "env"
    password = load_password()
    if password:
        return password, "keyring"
    return None, None


class PasswordStoreError(Exception):
    """Raise when the system keyring cannot be accessed."""


def get_env_password():
    """Return the password from the environment, or None if unset or empty."""
    return os.environ.get(PASSWORD_ENV_VAR) or None


def save_password(password):
    try:
        keyring.set_password(KEYRING_SERVICE, KEYRING_KEY, password)
    except KeyringError as e:
        raise PasswordStoreError(str(e)) from e


def load_password():
    """Return the stored password, or None if missing or keyring unavailable."""
    try:
        return keyring.get_password(KEYRING_SERVICE, KEYRING_KEY)
    except KeyringError:
        return None


def delete_password():
    try:
        keyring.delete_password(KEYRING_SERVICE, KEYRING_KEY)
    except PasswordDeleteError:
        pass  # nothing stored: already in the desired state
    except KeyringError as e:
        raise PasswordStoreError(str(e)) from e
