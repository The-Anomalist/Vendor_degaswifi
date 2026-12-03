#!/usr/bin/env python3
"""Bind the exact donor's ioctl import to the source-controlled FB adapter."""
import hashlib
from pathlib import Path
import struct
import sys

SOURCE_SHA256 = "afa06bd3075cd6c33a9bc5b66c0237efc1a3c224e727cc21094b027508802fa3"
def elf_hash(name):
    value = 0
    for byte in name:
        value = (value << 4) + byte
        high = value & 0xf0000000
        value ^= high >> 24
        value &= ~high
    return value

def derive(data):
    if hashlib.sha256(data).hexdigest() != SOURCE_SHA256:
        raise ValueError("unrecognized donor gralloc; refusing transformation")
    if data[:7] != b"\x7fELF\x01\x01\x01" or struct.unpack_from("<H", data, 18)[0] != 40:
        raise ValueError("not the expected little-endian ARM ELF32")
    if data[0x2278:0x227c] != bytes.fromhex("46f60851"):
        raise ValueError("unexpected framebuffer ioctl opcode")
    result = bytearray(data)
    shoff = struct.unpack_from("<I", data, 32)[0]
    entsize, count = struct.unpack_from("<HH", data, 46)
    if entsize != 40:
        raise ValueError("unexpected section header size")
    sections = [struct.unpack_from("<10I", data, shoff + i * 40) for i in range(count)]
    dynsym = next(s for s in sections if s[1] == 11)
    strings = sections[dynsym[6]]
    names = data[strings[4]:strings[4] + strings[5]]
    matches = []
    for off in range(dynsym[4], dynsym[4] + dynsym[5], 16):
        nameoff, _, _, _, _, shndx = struct.unpack_from("<IIIBBH", data, off)
        if names[nameoff:].split(b"\0", 1)[0] == b"ioctl":
            if shndx != 0:
                raise ValueError("ioctl unexpectedly defined")
            matches.append(strings[4] + nameoff)
    if len(matches) != 1:
        raise ValueError("expected one undefined ioctl import")
    result[matches[0]:matches[0] + 5] = b"dgctl"
    names = bytes(result[strings[4]:strings[4] + strings[5]])
    # Maintain a valid SysV dynamic symbol hash after renaming the import.
    hashes = [s for s in sections if s[1] == 5]
    if len(hashes) != 1:
        raise ValueError("unexpected dynamic hash tables")
    table = hashes[0]
    buckets, chains = struct.unpack_from("<II", data, table[4])
    if chains * 16 != dynsym[5] or table[5] != (2 + buckets + chains) * 4:
        raise ValueError("unexpected dynamic hash shape")
    head, link, tail = [0] * buckets, [0] * chains, [0] * buckets
    for index in range(1, chains):
        nameoff = struct.unpack_from("<I", data, dynsym[4] + 16 * index)[0]
        name = names[nameoff:].split(b"\0", 1)[0]
        bucket = elf_hash(name) % buckets
        if not head[bucket]:
            head[bucket] = index
        else:
            link[tail[bucket]] = index
        tail[bucket] = index
    struct.pack_into("<" + "I" * (buckets + chains), result, table[4] + 8,
                     *(head + link))
    # Text, allocation, native handles, formats and GPU ioctls are unchanged.
    return bytes(result)

def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: patch_gralloc.py ORIGINAL OUTPUT")
    result = derive(Path(sys.argv[1]).read_bytes())
    output = Path(sys.argv[2])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(result)

if __name__ == "__main__":
    main()
