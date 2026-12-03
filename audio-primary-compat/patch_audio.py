#!/usr/bin/env python3
"""Reproducible, fail-closed correction for the preserved Samsung audio HAL.

is_gssp_record_mode_support reads a capability sysfs file but opens it O_RDWR.
Its Thumb instruction at VA/file offset 0x742e is `movs r1, #2`.
Change only that immediate to O_RDONLY; retain all hardware routing/calibration.
This is a derived binary, not a claim that proprietary source is available.
"""
import hashlib
from pathlib import Path
import sys

INPUT_SHA256 = "7393dea9a216ab0c94f4b950187a95e1e684acb53c0e5d9a043ef7d9ed55a72e"
OFFSET = 0x742e


def transform(data):
    if hashlib.sha256(data).hexdigest() != INPUT_SHA256:
        raise ValueError("unrecognized audio HAL: refusing offset-based patch")
    if data[0:6] != b"\x7fELF\x01\x01":
        raise ValueError("expected little-endian ELF32")
    if data[18:20] != b"\x28\x00":
        raise ValueError("expected ARM ELF")
    if data[OFFSET:OFFSET + 2] != b"\x02\x21":
        raise ValueError("expected Thumb movs r1, #2 at audited offset")
    result = bytearray(data)
    result[OFFSET] = 0
    return bytes(result)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: patch_audio.py ORIGINAL.so OUTPUT.so")
    source, target = map(Path, sys.argv[1:])
    if source.resolve() == target.resolve():
        sys.exit("refusing to overwrite original")
    result = transform(source.read_bytes())
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(result)
    print("Derived audio HAL SHA256:", hashlib.sha256(result).hexdigest())
