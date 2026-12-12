"""Read credentials from files mounted by the platform instead of plain env values."""
import os
import stat

SECRETS_DIR = "/run/secrets"


class SecretFileError(RuntimeError):
    pass


def read_secret(name, directory=SECRETS_DIR):
    path = os.path.join(directory, name)
    try:
        info = os.stat(path)
    except FileNotFoundError:
        raise SecretFileError("secret file not mounted: " + name)
    if info.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise SecretFileError("secret file is readable by group or others: " + name)
    with open(path, encoding="utf-8") as fh:
        value = fh.read().strip()
    if not value:
        raise SecretFileError("secret file is empty: " + name)
    return value


def webhook_signing_secret():
    return read_secret("webhook_signing_secret")
