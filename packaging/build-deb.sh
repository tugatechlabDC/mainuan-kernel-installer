#!/bin/bash
# Build the Debian package from this repository.
# Usage: ./packaging/build-deb.sh   (run from anywhere)
set -e
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="$(sed -n 's/^Version: //p' "$REPO/packaging/deb/DEBIAN/control")"
BUILD="$(mktemp -d)"
trap 'rm -rf "$BUILD"' EXIT

cp -a "$REPO/packaging/deb/." "$BUILD/"
mkdir -p "$BUILD/usr/bin" "$BUILD/usr/share/mainuan-kernel-installer"
cp -a "$REPO/bin/mainuan-kernel-installer" "$BUILD/usr/bin/"
for f in main.py setup.py README.md CHANGELOG.md LICENSE kernel_installer_gui; do
    cp -a "$REPO/$f" "$BUILD/usr/share/mainuan-kernel-installer/"
done
find "$BUILD" -name __pycache__ -prune -exec rm -rf {} +
chmod 755 "$BUILD/DEBIAN/postinst" "$BUILD/DEBIAN/postrm" "$BUILD/usr/bin/mainuan-kernel-installer"

mkdir -p "$REPO/dist"
dpkg-deb --root-owner-group -Zxz --build "$BUILD" "$REPO/dist/mainuan-kernel-installer_${VERSION}_all.deb"
echo "Built: dist/mainuan-kernel-installer_${VERSION}_all.deb"
