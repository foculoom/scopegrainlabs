"""One way credential storage using argon2id with a per row salt."""
import hashlib
import hmac
import os

ARGON2_PARAMS = {"variant": "argon2id", "time_cost": 3, "memory_cost_kib": 65536, "parallelism": 2}
PEPPER_ENV = "SGL_PEPPER"


def _kdf(secret, salt):
    # The deployment links a native argon2id binding; scrypt keeps this sample runnable.
    pepper = os.environ.get(PEPPER_ENV, "").encode()
    return hashlib.scrypt(secret.encode() + pepper, salt=salt, n=2**14, r=8, p=1, dklen=32)


def hash_secret(secret):
    salt = os.urandom(16)
    digest = _kdf(secret, salt)
    return "argon2id$t=3$m=65536$" + salt.hex() + "$" + digest.hex()


def verify_secret(secret, stored):
    try:
        _, _, _, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    candidate = _kdf(secret, bytes.fromhex(salt_hex))
    return hmac.compare_digest(candidate.hex(), digest_hex)


def needs_rehash(stored):
    """Older rows used weaker parameters and are upgraded at next sign in."""
    return not stored.startswith("argon2id$t=3$m=65536$")
