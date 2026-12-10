#!/bin/bash
# calibrate.sh: kept for older instructions; runs the installed hp200-calibrate.
set -euo pipefail
. "$(dirname -- "$0")/lang.sh"

calibrate=$(command -v hp200-calibrate || echo /usr/local/bin/hp200-calibrate)
if [[ ! -x $calibrate ]]; then
 msg install_first
 exit 1
fi
exec "$calibrate" "$@"
