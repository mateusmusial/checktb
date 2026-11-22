import json
import os
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "checktb"
CONFIG_FILE = CONFIG_DIR / "config.json"
PASSWORD_ENV_VAR = "CHECKTB_PASSWORD"


def save_config(conn_string):
    file_content = {"connection_string": conn_string}
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(data=json.dumps(file_content, indent=2), encoding="utf-8")


def load_config():
    # TODO: handle corrupted config.json (json.JSONDecodeError, missing key)
    file_content = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    return file_content["connection_string"]


def delete_config():
    CONFIG_FILE.unlink()


def resolve_password():
    """Return (password, source); source is "env" or None."""
    password = os.environ.get(PASSWORD_ENV_VAR)
    if password:
        return password, "env"
    return None, None
