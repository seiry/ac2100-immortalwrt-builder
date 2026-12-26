#!/usr/bin/env python3
"""Add a `bone` build profile to a meow-openwrt checkout.

The profile is a rule core for a router that hands foreign traffic to a NAS over
plain Shadowsocks: DNS, rules, `ss`, and the mixed and tproxy inbounds. Its features
come from MEOW_FEATURES in config/meow.env. Exits when an upstream anchor has moved.
"""

import os
import pathlib
import sys

EDITS = {
    "crates/meow-app/Cargo.toml": [
        ("# meow-openwrt mid profile:", "bone = [{features}]\n# meow-openwrt mid profile:"),
    ],
    "openwrt-fork/ci/build.sh": [
        ("case $PROFILE in tiny|lightweight|full) ;;", "case $PROFILE in bone|tiny|lightweight|full) ;;"),
    ],
    "openwrt/build-apk.sh": [
        ('LICENSE="MIT"', 'LICENSE="GPL-3.0-only"'),
        ('URL="https://github.com/madeye/meow-rs"', 'URL="https://github.com/{repo}"'),
    ],
}


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: patch-meow.py <meow-openwrt-dir>")

    root = pathlib.Path(sys.argv[1])
    values = {
        "features": ", ".join(f'"{f}"' for f in os.environ["MEOW_FEATURES"].split()),
        "repo": os.environ["MEOW_REPO"],
    }
    for name, edits in EDITS.items():
        path = root / name
        text = path.read_text()
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"ERROR: {name}: expected one {old!r}, found {text.count(old)}")
            text = text.replace(old, new.format(**values))
        path.write_text(text)
        print(f"{name}: patched")


if __name__ == "__main__":
    main()
