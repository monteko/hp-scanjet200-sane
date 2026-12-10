#!/bin/bash
# build-rpm.sh: build RPM packages (dist/*.rpm) with rpmbuild.
#
#   bash packaging/build-rpm.sh
#
# Needs rpmbuild and the BuildRequires of packaging/rpm/hp200-sane.spec.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."

version=$(cat VERSION)
top=$(mktemp -d)
trap 'rm -rf -- "$top"' EXIT
mkdir -p "$top/SOURCES" dist

# Source tarball of the working tree (tracked files, current state).
tar --transform "s|^|hp200-sane-$version/|" -czf "$top/SOURCES/hp200-sane-$version.tar.gz" \
    $(git ls-files)
rpmbuild --define "_topdir $top" -ba packaging/rpm/hp200-sane.spec
find "$top/RPMS" "$top/SRPMS" -name '*.rpm' -exec cp -t dist/ {} +
ls dist/*.rpm
