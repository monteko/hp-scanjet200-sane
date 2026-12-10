#!/bin/bash
# build-deb.sh: build a Debian/Ubuntu package (dist/hp200-sane_<version>_<arch>.deb).
#
#   bash packaging/build-deb.sh
#
# Needs only the build requirements of the backend and dpkg-deb; no root.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."

version=$(cat VERSION)
arch=$(dpkg --print-architecture)
# Maintainer: HP200_MAINTAINER, otherwise the git name. A personal e-mail
# address is never put into the package, only a GitHub noreply address.
name=$(git config user.name 2>/dev/null || true)
email=$(git config user.email 2>/dev/null || true)
[[ $email == *@users.noreply.github.com ]] || email=noreply@users.noreply.github.com
maintainer=${HP200_MAINTAINER:-"${name:-hp200-sane} <$email>"}

root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT

# --- Files -------------------------------------------------------------------
make clean
make PREFIX=/usr
make install PREFIX=/usr DESTDIR="$root" UDEVDIR=/usr/lib/udev/rules.d
install -d -m 755 "$root/usr/share/doc/hp200-sane"
install -m 644 README.md "$root/usr/share/doc/hp200-sane/"
install -m 644 LICENSE "$root/usr/share/doc/hp200-sane/copyright"
make clean
# Ownership root:root comes from dpkg-deb; modes must not depend on the umask.
chmod 755 "$root"
find "$root" -type d -exec chmod 755 {} +
find "$root" -type f -exec chmod go-w {} +

# --- Package metadata --------------------------------------------------------
install -d -m 755 "$root/DEBIAN"
size=$(du -sk --exclude=DEBIAN "$root" | cut -f1)
sed -e "s|@VERSION@|$version|" -e "s|@ARCH@|$arch|" -e "s|@SIZE@|$size|" \
    -e "s|@MAINTAINER@|$maintainer|" packaging/deb/control.in > "$root/DEBIAN/control"
install -m 644 packaging/deb/conffiles "$root/DEBIAN/"
install -m 755 packaging/deb/postinst packaging/deb/postrm "$root/DEBIAN/"

# --- Build -------------------------------------------------------------------
mkdir -p dist
out="dist/hp200-sane_${version}_${arch}.deb"
dpkg-deb --root-owner-group --build "$root" "$out"
echo "$out"
