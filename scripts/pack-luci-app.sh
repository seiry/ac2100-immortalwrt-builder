#!/bin/sh
# Pack a LuCI app from package/<name>/ into <outdir>/<name>-<version>.apk.
# Usage: APK=<apk-tools 3 binary> pack-luci-app.sh <package dir> <outdir>
set -eu

[ "$(id -u)" -eq 0 ] || { echo "run as root: apk records file ownership as found on disk" >&2; exit 1; }

source_dir=$1
outdir=$2
apk=${APK:-apk}
scripts=$(cd "$(dirname "$0")" && pwd)
. "$source_dir/package.env"

staging=$(mktemp -d)
trap 'rm -rf "$staging"' EXIT
root=$staging/files
i18n=$root/usr/lib/lua/luci/i18n
meta=$root/lib/apk/packages

mkdir -p "$root/www" "$i18n" "$meta" "$outdir"
cp -R "$source_dir/root/." "$root/"
cp -R "$source_dir/htdocs/." "$root/www/"
python3 "$scripts/po2lmo.py" "$source_dir/po/zh_Hans.po" "$i18n/${PKG_NAME#luci-app-}.zh-cn.lmo"

chown -R 0:0 "$staging"
find "$root" -type d -exec chmod 755 {} +
find "$root" -type f -exec chmod 644 {} +
chmod 755 "$root"/etc/init.d/* "$root"/usr/libexec/*

(cd "$root" && find . -type f | sed 's|^\.||' | LC_ALL=C sort) > "$staging/list"
mv "$staging/list" "$meta/$PKG_NAME.list"
for conffile in "$root"/etc/config/*; do
	path=${conffile#"$root"}
	echo "$path" >> "$meta/$PKG_NAME.conffiles"
	echo "$path $(sha256sum "$conffile" | cut -d' ' -f1)" >> "$meta/$PKG_NAME.conffiles_static"
done

SOURCE_DATE_EPOCH=0 "$apk" mkpkg \
	--info "name:$PKG_NAME" \
	--info "version:$PKG_VERSION" \
	--info "description:$PKG_DESCRIPTION" \
	--info "arch:noarch" \
	--info "license:MIT" \
	--info "origin:$PKG_NAME" \
	--info "url:https://github.com/seiry/ac2100-immortalwrt-builder" \
	--info "depends:$PKG_DEPENDS" \
	--script "post-install:$source_dir/scripts/post-install" \
	--script "post-upgrade:$source_dir/scripts/post-install" \
	--script "pre-deinstall:$source_dir/scripts/pre-deinstall" \
	--files "$root" \
	--output "$outdir/$PKG_NAME-$PKG_VERSION.apk"
