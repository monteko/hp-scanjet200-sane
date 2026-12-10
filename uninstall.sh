#!/bin/bash
# uninstall.sh: remove an installation made with install.sh.
#
#   sudo bash uninstall.sh [--purge]
#
# The calibration profiles in /var/lib/hp200-sane are kept unless --purge.
set -euo pipefail
cd -- "$(dirname -- "$0")"
. ./lang.sh

if (( EUID != 0 )); then
 msg run_uninstall
 exit 1
fi

make uninstall

# Earlier versions kept the calibration next to the driver.
rm -f -- /usr/local/share/hp200-sane/calibration-{300,600,1200,2400}.npz
rmdir /usr/local/share/hp200-sane 2>/dev/null || true

if [[ ${1:-} == --purge ]]; then
 rm -f -- /var/lib/hp200-sane/calibration-{300,600,1200,2400}.npz
 rmdir /var/lib/hp200-sane 2>/dev/null || true
else
 msg profiles_kept
fi

udevadm control --reload-rules || true
msg removed
