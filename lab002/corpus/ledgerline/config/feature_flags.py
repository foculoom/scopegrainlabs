"""Gradual rollout switches loaded from a JSON file and evaluated per account."""
import hashlib
import json
import os

SGL_FEATURE_FLAGS_PATH = os.environ.get("SGL_FEATURE_FLAGS_PATH", "/etc/ledgerline/flags.json")


def load_flags(path=SGL_FEATURE_FLAGS_PATH):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def bucket(flag_name, account_id):
    digest = hashlib.sha1(f"{flag_name}:{account_id}".encode()).hexdigest()
    return int(digest[:8], 16) % 100


def is_enabled(flags, flag_name, account_id):
    """Allow lists win, then deny lists, then a stable percentage rollout."""
    flag = flags.get(flag_name)
    if flag is None:
        return False
    if account_id in flag.get("allow", []):
        return True
    if account_id in flag.get("deny", []):
        return False
    return bucket(flag_name, account_id) < flag.get("percent", 0)
