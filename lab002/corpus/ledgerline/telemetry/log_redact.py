"""Scrub primary account numbers and secrets from log records before they are written."""
import logging
import re

_PAN = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_BEARER = re.compile(r"(Bearer\s+)[A-Za-z0-9._-]+")


def luhn_ok(digits):
    total, parity = 0, len(digits) % 2
    for i, ch in enumerate(digits):
        d = int(ch)
        if i % 2 == parity:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def redact_pan(text):
    def repl(match):
        digits = re.sub(r"\D", "", match.group(0))
        return "[PAN ****" + digits[-4:] + "]" if luhn_ok(digits) else match.group(0)
    return _BEARER.sub(r"\1[REDACTED]", _PAN.sub(repl, text))


class RedactingFilter(logging.Filter):
    def filter(self, record):
        record.msg = redact_pan(str(record.msg))
        return True
