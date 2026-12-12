"""Typed settings read once from environment variables at process start."""
import os
import re
from dataclasses import dataclass

_DURATION = re.compile(r"^(\d+)(ms|s|m|h)$")
_FACTORS = {"ms": 0.001, "s": 1, "m": 60, "h": 3600}


def parse_duration(text):
    """Accept values such as 250ms, 30s, 5m or 2h and return seconds as a float."""
    match = _DURATION.match(text.strip())
    if not match:
        raise ValueError("bad duration: " + repr(text))
    return int(match.group(1)) * _FACTORS[match.group(2)]


@dataclass(frozen=True)
class Settings:
    database_path: str
    listen_port: int
    request_timeout_s: float
    environment: str


def load(env=os.environ):
    missing = [k for k in ("SGL_DATABASE_PATH",) if k not in env]
    if missing:
        raise SystemExit("missing required settings: " + ", ".join(missing))
    return Settings(
        database_path=env["SGL_DATABASE_PATH"],
        listen_port=int(env.get("SGL_PORT", "8080")),
        request_timeout_s=parse_duration(env.get("SGL_REQUEST_TIMEOUT", "15s")),
        environment=env.get("SGL_ENV", "development"),
    )
