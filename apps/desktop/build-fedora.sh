#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
out="$PWD/../../.local/beta"
npm run pack
rpmbuild -bb --define "_binary_payload w3.zstdio" --define "_topdir $out/rpm-final" --define "_sourcedir $PWD/dist" krk-alpha.spec
cp "$out"/rpm-final/RPMS/x86_64/krk-alpha-3.0.0-0.1.alpha*.rpm "$out/KRK-3.0.0-alpha.1-Fedora45-x64.rpm"
cd "$out"
rpm -K --nosignature KRK-3.0.0-alpha.1-Fedora45-x64.rpm
sha256sum KRK-3.0.0-alpha.1-Fedora45-x64.rpm > KRK-3.0.0-alpha.1-Fedora45-x64.rpm.sha256
