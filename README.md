# AC2100 ImmortalWrt builder

Builds an ImmortalWrt `ramips/mt7621` image for the Xiaomi Redmi Router AC2100 (RM2100)
with the open-source `mt76` Wi-Fi drivers and a few extra packages baked in.

Run it from the Actions tab (`Build image` → `Run workflow`), or let the weekly schedule
rebuild it. Each image whose packages or `files/` differ from every earlier one becomes a
GitHub release tagged `<version>-<fingerprint>` (the fingerprint hashes the manifest and the
`files/`, `package/` and `i18n/` trees), so a weekly run with nothing new publishes nothing. Manual runs can turn
`release` off for tests; every run also keeps a workflow artifact for 30 days.

Every run, scheduled or manual, rewrites the line below and commits it. That commit is what
keeps GitHub from disabling the weekly schedule after 60 days without activity.

<!-- last-run -->
Last run: success, ImmortalWrt 25.12.2, [run #9](https://github.com/seiry/ac2100-immortalwrt-builder/actions/runs/52099616651) (workflow_dispatch) at 2026-12-27 11:17 UTC
<!-- /last-run -->

## Why

The router came with Padavan, whose MediaTek proprietary drivers (MT7603 `4.1.2.0`, MT7615
`5.0.5.2`) are affected by the December 2026 MediaTek Wi-Fi driver flaws (CVE-2026-79062 and
the SAEnguine set) and will never get fixes. `mt76` is not affected.

A builder instead of the attended sysupgrade service so the image is reproducible, carries
the `files/` overlay, and can later ship packages from feeds the ImmortalWrt build server
does not have.

## Hardware

| | |
| --- | --- |
| SoC | MediaTek MT7621A, dual-core MIPS 1004Kc 880 MHz |
| Wi-Fi | MT7603EN 2.4 GHz 2x2, MT7615N 5 GHz 4x4 |
| RAM / flash | 128 MB DDR3 / 128 MB NAND |

## Layout

| Path | What it is |
| --- | --- |
| `config/packages.txt` | Packages to install on top of the profile defaults. A leading `-` removes a default. |
| `config/repositories.extra` | Extra apk feeds, one URL per line. |
| `config/meow.env` | Pinned source, version and cargo features of the `meow` rule core, and the pinned zashboard. |
| `config/meow-smoke.yaml` | Config the built core has to accept before it is packaged. |
| `i18n/` | Simplified Chinese for `luci-app-meow`, which upstream ships in English only. |
| `package/luci-app-lan-bypass/` | Our own LuCI app, see [The LAN bypass](#the-lan-bypass). |
| `scripts/pack-luci-app.sh` | Packs `package/<name>/` into an `.apk`. |
| `scripts/po2lmo.py` | Compiles those `.po` files into LuCI's `.lmo` format. |
| `scripts/patch-meow.py` | Adds the `bone` profile, zashboard and the gateway fixes to the meow-openwrt checkout. It fails loudly when upstream moves an anchor. |
| `keys/*.pem` | Public keys for those feeds, copied into the ImageBuilder. |
| `files/` | Files copied into the image as-is, rooted at `/`. |
| `scripts/patch-imagebuilder.py` | Fixes an ImageBuilder shell bug. It fails loudly once upstream fixes the bug, so read its docstring before deleting it. |

The workflow also fails if `kernel1.bin` outgrows the 4 MiB `kernel1` partition.

Nothing personal goes into this repository or its images: the releases are public. Wi-Fi
keys, PPPoE credentials and the like are set on the router after flashing, never in `files/`.

## Flashing

Releases carry three images. Check them against `sha256sums` first.

| File | Use |
| --- | --- |
| `*-squashfs-kernel1.bin` + `*-squashfs-rootfs0.bin` | First install from Breed (or stock / Padavan via `mtd`) |
| `*-squashfs-sysupgrade.bin` | Upgrades once the router runs OpenWrt or ImmortalWrt |

### First install from Breed

1. Power off, hold reset, power on, release when the LED flashes. Open `http://192.168.1.1`.
2. Back up the full flash and the EEPROM. The `Factory` partition holds the Wi-Fi calibration
   data and cannot be regenerated.
3. Flash `kernel1.bin` as the kernel and `rootfs0.bin` as the rootfs.
4. Make Breed boot `kernel1`: environment `autoboot.command` = `boot flash 0x600000` (or
   `xiaomi.r3g.bootfw` = `2`).
5. Reboot. The first boot turns everything from `0xa00000` on into UBI.

To go back to stock later, set the boot address back to `boot flash 0x200000`.

### Upgrades

```sh
scp -O immortalwrt-*-squashfs-sysupgrade.bin root@<router>:/tmp/
ssh root@<router> 'sysupgrade -T /tmp/immortalwrt-*-squashfs-sysupgrade.bin && sysupgrade /tmp/immortalwrt-*-squashfs-sysupgrade.bin'
```

## What the image changes from the defaults

- `kmod-nft-tproxy` and `kmod-nft-socket`, so a transparent proxy can take UDP via TPROXY
  without installing kernel modules later.
- IGMP snooping on `br-lan` (`files/etc/uci-defaults/90-br-lan-igmp-snooping`). The usual
  workaround for the 5 GHz radio disappearing after days of uptime on MT7615.
- LuCI's asset version is refreshed on first boot (`files/etc/uci-defaults/91-luci-asset-version`).
  Images of one ImmortalWrt release share a build date, so browsers kept the pages of the old image.
- `conntrack`, used by the [gateway fixes](#gateway-fixes).
- Chinese LuCI translations, `curl`, `htop`, `iperf3`.

- `meow`, a mihomo-compatible rule core, and `luci-app-meow`. Installed but switched off.
- `luci-app-lan-bypass`, which keeps mainland China traffic out of that core. Switched on.

## The meow core

The `meow` job compiles [meow-openwrt](https://github.com/mrFrok/meow-openwrt) (GPL-3.0) from the
commit pinned in `config/meow.env` with a `bone` profile: rules, DNS (with DoH), the `ss`
outbound, and the mixed and tproxy inbounds. No TLS-based proxy protocol is compiled in, because
the router only sorts traffic and hands the foreign part to a NAS over Shadowsocks
`cipher: none`; the NAS does the encryption.

The job packages the binary and the LuCI app as `.apk` files, the `build` job installs them into
the image, and each release carries them too, so a router can update the core alone:

```sh
apk add --allow-untrusted ./meow-<version>.apk ./luci-app-meow-<version>.apk
```

To move to a newer core, change the tag, commit and version in `config/meow.env` together.
Unlike mihomo, meow listens on loopback with `allow-lan: true` alone: add `bind-address: "*"`.

### The panel

[zashboard](https://github.com/Zephyruso/zashboard) (MIT, the build without bundled fonts) is
installed in `/usr/share/meow/ui` and replaces meow's own panel. The default config points at it;
your own config needs the line `external-ui: /usr/share/meow/ui`. The panel page in LuCI passes the
address and the secret along, so it opens without asking for them. Upgrades replace this copy, and
nothing of it is stored in `/etc/meow`, which `sysupgrade` carries over.

### Gateway fixes

`scripts/patch-meow.py` changes two things in the transparent proxy script:

- It waits for meow to listen before loading the rules. Upstream sleeps for 0.2 s at a time, which
  BusyBox rejects, so the wait ended at once and every restart cut DNS for about 2 seconds.
- After loading the rules it deletes the UDP conntrack entries. A flow that sends while meow restarts
  (Wi-Fi calling, a VPN) is forwarded directly and offloaded, so its later packets never reach the
  rules. If meow carried it before, it also leaves without source NAT and gets no replies until it
  goes idle.

## The LAN bypass

A transparent proxy that takes every connection makes a small router copy domestic traffic
through user space for nothing. `luci-app-lan-bypass` (Services → LAN Bypass) marks packets in
nftables before the proxy sees them, using the mark `meow` already skips (`0x2537`):

- **Mainland China addresses** go straight out. DNS (UDP 53) still goes to the proxy, so its
  DNS hijack and split DNS keep working.
- **Bypassed devices** skip the proxy completely, DNS included. Add the NAS that runs the proxy
  nodes, otherwise its own connections come back to it in a loop.

It covers IPv4. The proxy's rules no longer see China connections, so ads hosted on China
addresses have to be blocked in its DNS, for example with a last `nameserver-policy` entry of
`'rule-set:<ad list>': rcode://success`.

The list is [MetaCubeX geoip/cn](https://github.com/MetaCubeX/meta-rules-dat/tree/meta/geo/geoip).
A copy ships in the package, and cron refreshes it every day at 05:17. A download replaces the
current list only if it has at least 3000 ranges, loads into nftables, contains known China DNS
servers and does not contain known foreign ones. Otherwise the current list stays and the LuCI
page shows the reason. The refreshed list lives in `/etc/lan-bypass/` and survives upgrades.

```sh
/usr/libexec/lan-bypass update    # refresh now
/usr/libexec/lan-bypass status
```

## Known mt76 issues on these chips

ImmortalWrt 25.12 pins `mt76` at the 2026-03-19 snapshot. Most of the MT7603 / MT7615 fixes
from the second half of 2026 are only in `mt76` master, so they arrive with the next
release branch. Still open upstream as of 2026-12:

- [openwrt/mt76#1216](https://github.com/openwrt/mt76/issues/1216): MT7615 client stays
  associated but stops receiving until it reassociates.
- [openwrt/mt76#1213](https://github.com/openwrt/mt76/issues/1213): MT7603 downlink to one
  client stalls under heavy traffic.
- [openwrt/mt76#561](https://github.com/openwrt/mt76/issues/561): slow 5 GHz download for
  some clients on MT7615.

Set the right country code and avoid 160 MHz on 5 GHz.

## Verifying a download

Releases are immutable: once published, a release's tag and files can no longer be changed or
deleted ([immutable releases](https://docs.github.com/en/code-security/supply-chain-security/understanding-your-software-supply-chain/immutable-releases),
on for releases published from 2026-12-17). Every file a run publishes is also signed with this
workflow's identity through
[artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations)
(Sigstore, public transparency log), so a download can be traced to the run that built it:

```sh
gh attestation verify <file> -R seiry/ac2100-immortalwrt-builder          # built by this repo's workflow
gh release verify <tag> -R seiry/ac2100-immortalwrt-builder               # the release is immutable and attested
gh release verify-asset <tag> <file> -R seiry/ac2100-immortalwrt-builder  # the file belongs to that release
```
