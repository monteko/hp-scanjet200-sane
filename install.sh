#!/bin/bash
# install.sh: build and install the HP Scanjet 200 backend on this computer.
#
#   sudo bash install.sh
#
# Installs with PREFIX=/usr/local and also updates an existing installation;
# the calibration is kept. Distribution packages call "make install" directly.
set -euo pipefail
cd -- "$(dirname -- "$0")"
. ./lang.sh

if (( EUID != 0 )); then
 msg run_install
 exit 1
fi

# --- Requirements -------------------------------------------------------------
if [[ ! -d /etc/sane.d ]] || ! command -v cc >/dev/null || ! command -v pkg-config >/dev/null \
   || [[ ! -f /usr/include/sane/sane.h ]]; then
 msg build_deps
 exit 1
fi

/usr/bin/python3 - <<'PY'
import sys
sys.path.insert(0, 'driver')
import usb.core, numpy, PIL
from scanjet200 import load_program, page_rows, HW_DPIS
for dpi in HW_DPIS:
    load_program(page_rows(dpi), dpi=dpi)
PY
msg data_ok

# --- Build as the calling user, so that no root-owned files stay here ---------
as_user() {
 if [[ -n ${SUDO_USER:-} && $SUDO_USER != root ]]; then
  sudo -u "$SUDO_USER" "$@"
 else
  "$@"
 fi
}
as_user make clean
as_user make

# --- Install ------------------------------------------------------------------
make install

# Earlier versions kept the calibration next to the driver.
for old in /usr/local/share/hp200-sane/calibration-*.npz; do
 [[ -e $old ]] || continue
 new=/var/lib/hp200-sane/${old##*/}
 if [[ -e $new ]]; then rm -f -- "$old"; else mv -- "$old" "$new"; fi
done

udevadm control --reload-rules || true
udevadm trigger --subsystem-match=usb --attr-match=idVendor=03f0 || true

msg installed
msg reconnect
