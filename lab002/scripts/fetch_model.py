#!/usr/bin/env python3
"""Build time only: download the pinned model files and refuse any checksum mismatch."""
import hashlib
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = {"model.onnx": "onnx/model.onnx", "tokenizer.json": "tokenizer.json"}


def read_kv(path):
    out = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if "=" in line and not line.startswith("#"):
                key, value = line.strip().split("=", 1)
                out[key] = value
    return out


def main(target):
    versions = read_kv(os.path.join(ROOT, "versions.env"))
    expected = {}
    with open(os.path.join(ROOT, "model-sha256.txt"), encoding="utf-8") as fh:
        for line in fh:
            if line.strip() and not line.startswith("#"):
                digest, name = line.split()
                expected[name] = digest
    os.makedirs(target, exist_ok=True)
    for name, remote in SOURCES.items():
        url = "https://huggingface.co/%s/resolve/%s/%s" % (versions["MODEL_REPO"], versions["MODEL_REVISION"], remote)
        path = os.path.join(target, name)
        h = hashlib.sha256()
        with urllib.request.urlopen(url, timeout=120) as resp, open(path + ".part", "wb") as out:
            for block in iter(lambda: resp.read(1 << 20), b""):
                h.update(block)
                out.write(block)
        if h.hexdigest() != expected[name]:
            os.remove(path + ".part")
            sys.exit("checksum mismatch for %s: got %s" % (name, h.hexdigest()))
        os.replace(path + ".part", path)
        print("verified %s %s" % (expected[name], name))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/opt/lab002/model")
