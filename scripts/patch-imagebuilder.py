#!/usr/bin/env python3
"""Fix a shell bug in the ImmortalWrt 25.12 ImageBuilder.

include/rootfs.mk emits `if [ -z "$(CONFIG_USE_APK)" ]; then $(if $(IB),,awk ...) ; ... fi`.
The image install sub-make runs with IB=1, so that $(if) collapses to nothing and the
shell is handed `then  ;`, a syntax error even though the branch is dead on apk builds
(CONFIG_USE_APK=y). Giving the $(if) a `:` in its IB branch keeps the emitted line valid
without changing what a real source build does.

The script fails loudly once upstream fixes the line, so it is deleted instead of
silently doing nothing.
"""

import pathlib
import sys

BROKEN = "\t\t\t$(if $(IB),,awk -i inplace \\\n"
FIXED = "\t\t\t$(if $(IB),:,awk -i inplace \\\n"


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: patch-imagebuilder.py <imagebuilder-dir>")

    path = pathlib.Path(sys.argv[1]) / "include" / "rootfs.mk"
    text = path.read_text()

    if FIXED in text:
        print("rootfs.mk: already patched")
        return

    if BROKEN not in text:
        sys.exit(
            "ERROR: rootfs.mk does not contain the expected line. Upstream may have "
            "fixed this; drop this script and its workflow step."
        )

    path.write_text(text.replace(BROKEN, FIXED, 1))
    print("rootfs.mk: gave the IB branch of prepare_rootfs a no-op body")


if __name__ == "__main__":
    main()
