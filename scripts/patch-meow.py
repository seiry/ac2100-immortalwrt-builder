#!/usr/bin/env python3
"""Adapt a meow-openwrt checkout: a `bone` build profile, zashboard, gateway fixes.

The profile is a rule core for a router that hands foreign traffic to a NAS over
plain Shadowsocks: DNS, rules, `ss`, and the mixed and tproxy inbounds. Its features
come from MEOW_FEATURES in config/meow.env. zashboard replaces the built-in panel, and the
LuCI link hands it the address and secret. Exits when an upstream anchor has moved.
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
        (
            '"$d/usr/share/meow/gateway.sh"\n',
            '"$d/usr/share/meow/gateway.sh"\n    cp -R "$SCRIPT_DIR/meow/files/ui" "$d/usr/share/meow/ui"\n',
        ),
    ],
    "openwrt/meow/files/config.yaml": [
        ('\nsecret: ""\n', '\nsecret: ""\nexternal-ui: /usr/share/meow/ui\n'),
    ],
    "openwrt/meow/files/gateway.sh": [
        # BusyBox sleep takes whole seconds, so `sleep 0.2` fails and the 30s wait ends at once.
        ("[ $i -lt 150 ]", "[ $i -lt 30 ]"),
        ("sleep 0.2", "sleep 1"),
        # A UDP flow forwarded while the rules were down stays offloaded past them.
        (
            "gateway: policy routing failed\"; exit 1; }\n",
            "gateway: policy routing failed\"; exit 1; }}\n"
            "\t\t\tconntrack -D -p udp >/dev/null 2>&1\n",
        ),
    ],
    "openwrt/luci-app-meow/htdocs/luci-static/resources/tools/meow.js": [
        (
            "\t\tvar url = this.apiBase() + '/ui';\n"
            "\t\tvar secret = this.secret();\n"
            "\t\treturn secret ? url + '#token=' + encodeURIComponent(secret) : url;\n",
            "\t\tvar port = uci.get('meow', 'main', 'panel_port') || '9090';\n"
            "\t\treturn this.apiBase() + '/ui/#/setup?hostname=' + window.location.hostname +\n"
            "\t\t\t'&port=' + port + '&secret=' + encodeURIComponent(this.secret());\n",
        ),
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
