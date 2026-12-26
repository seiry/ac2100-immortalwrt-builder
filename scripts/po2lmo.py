#!/usr/bin/env python3
"""Compile a gettext .po file into LuCI's .lmo format.

Covers singular messages only. Layout: 4-byte aligned values, an index of big-endian
(key hash, plural number + 1, offset, length) sorted by hash, then the index offset.
"""

import ast
import pathlib
import re
import struct
import sys

MASK = 0xFFFFFFFF


def signed(byte):
    return byte - 256 if byte > 127 else byte


def sfh(data):
    """Paul Hsieh's SuperFastHash as LuCI uses it, seeded with the length."""
    h = len(data)
    whole = len(data) // 4 * 4
    for i in range(0, whole, 4):
        low, high = struct.unpack_from("<HH", data, i)
        h = (h + low) & MASK
        h = ((h << 16) ^ ((high << 11) ^ h)) & MASK
        h = (h + (h >> 11)) & MASK
    tail = data[whole:]
    if len(tail) == 3:
        h = (h + struct.unpack("<H", tail[:2])[0]) & MASK
        h = (h ^ (h << 16)) & MASK
        h = (h ^ (signed(tail[2]) << 18)) & MASK
        h = (h + (h >> 11)) & MASK
    elif len(tail) == 2:
        h = (h + struct.unpack("<H", tail)[0]) & MASK
        h = (h ^ (h << 11)) & MASK
        h = (h + (h >> 17)) & MASK
    elif len(tail) == 1:
        h = (h + signed(tail[0])) & MASK
        h = (h ^ (h << 10)) & MASK
        h = (h + (h >> 1)) & MASK
    for left, right in ((3, 5), (4, 17), (25, 6)):
        h = (h ^ (h << left)) & MASK
        h = (h + (h >> right)) & MASK
    return h


def read_po(path):
    fields, current = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r'(msgid|msgstr) (".*")$', line)
        if m:
            current = [m.group(1), ast.literal_eval(m.group(2))]
            fields.append(current)
        elif line.startswith('"') and current:
            current[1] += ast.literal_eval(line)
        elif line and not line.startswith("#"):
            sys.exit(f"{path}: unsupported line: {line}")
    ids = [value for kind, value in fields if kind == "msgid"]
    texts = [value for kind, value in fields if kind == "msgstr"]
    if len(ids) != len(texts):
        sys.exit(f"{path}: {len(ids)} msgid but {len(texts)} msgstr")
    return [(i, t) for i, t in zip(ids, texts) if i and t]


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: po2lmo.py <input.po> <output.lmo>")
    values, index = b"", {}
    for msgid, msgstr in read_po(pathlib.Path(sys.argv[1])):
        key = sfh(re.sub(r"[ \t\n]+", " ", msgid).strip().encode())
        if key in index:
            sys.exit(f"duplicate key for {msgid!r}")
        value = msgstr.encode()
        index[key] = struct.pack(">IIII", key, 1, len(values), len(value))
        values += value.ljust((len(value) + 3) // 4 * 4, b"\0")
    table = b"".join(index[key] for key in sorted(index))
    pathlib.Path(sys.argv[2]).write_bytes(values + table + struct.pack(">I", len(values)))
    print(f"{sys.argv[2]}: {len(index)} messages")


if __name__ == "__main__":
    main()
