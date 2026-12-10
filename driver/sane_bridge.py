#!/usr/bin/python3
"""SANE worker. stdout is exclusively SJ20 header and RGB/gray pixels."""
import contextlib
import fcntl
import logging
import os
from pathlib import Path
import signal
import struct
import sys
import tempfile
import traceback
import numpy as np
from PIL import Image
from scanjet200 import Scanner, decode, decode_strips, load_profile, calibration_path, PAGE_ROWS, VISIBLE

# hp200.c always passes the rectangle in 300 dpi pixels (HW_DPI grid) plus the
# requested resolution. 300, 600, 1200 and 2400 dpi are hardware passes, each
# with its own captured USB program (data/hp_<dpi>.*) and calibration-<dpi>.npz.
# Lower resolutions downscale the 300 dpi pass, exactly like the Windows driver.
HW_DPI = 300
# 2400 dpi is disabled: the replay of its calibration passes stalls on
# hardware (see README). To enable it, add 2400 here and in the resolution
# list of hp200.c.
NATIVE_DPI = (300, 600, 1200)  # , 2400
SUPPORTED_DPI = (75, 100, 150, 200) + NATIVE_DPI
# Pillow >= 9.1 has Image.Resampling; Ubuntu 18.04 (Pillow 5.1) has Image.LANCZOS.
LANCZOS = getattr(Image, 'Resampling', Image).LANCZOS


def out_size(n, dpi):
    """Output pixels for n hardware pixels; must match scaled() in hp200.c."""
    return max(1, (n * dpi + HW_DPI // 2) // HW_DPI)


def downscale(image, width, height):
    """Area-correct (antialiased) Lanczos downscale of an uint8 RGB/gray array."""
    mode = 'L' if image.ndim == 2 else 'RGB'
    small = Image.fromarray(np.ascontiguousarray(image), mode).resize((width, height), LANCZOS)
    return np.asarray(small, dtype=np.uint8)


def hardware_dpi(dpi):
    """Hardware pass used for a requested resolution."""
    return dpi if dpi in NATIVE_DPI else HW_DPI


def to_gray(image):
    rgb = image.astype(np.uint32)
    return ((77*rgb[..., 0]+150*rgb[..., 1]+29*rgb[..., 2]) >> 8).astype(np.uint8)


def interrupted(signum, frame):
    # First cancellation unwinds capture, whose finally parks the carriage.
    # Further SIGINT must not interrupt parking/USB resource release.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    raise KeyboardInterrupt


# Calibration profiles: written by hp200-calibrate to /var/lib/hp200-sane;
# installations before that kept them next to this script.
PROFILE_DIRS = ('/var/lib/hp200-sane', str(Path(__file__).resolve().parent))


def find_profile(hw):
    dirs = PROFILE_DIRS
    if os.environ.get('HP200_CALIBRATION_DIR'):
        dirs = (os.environ['HP200_CALIBRATION_DIR'],) + dirs
    for directory in dirs:
        profile = calibration_path(directory, hw)
        if profile.exists():
            return profile
    raise RuntimeError('No calibration for %d dpi: run "sudo hp200-calibrate %d" or the '
                       'menu entry "Calibrate HP Scanjet 200" first' % (hw, hw))


def main():
    x, y, width, height = [int(v) for v in sys.argv[1:5]]
    gray = sys.argv[5] == 'Gray'
    dpi = int(sys.argv[6]) if len(sys.argv) > 6 else HW_DPI
    if dpi not in SUPPORTED_DPI:
        raise ValueError('Unsupported resolution %d dpi' % dpi)
    if not (0 <= x < VISIBLE and 0 <= y < PAGE_ROWS and
            1 <= width <= VISIBLE-x and 1 <= height <= PAGE_ROWS-y):
        raise ValueError('Invalid scan rectangle')
    hw = hardware_dpi(dpi)
    k = hw // HW_DPI  # 300 dpi grid -> hardware pixels
    profile = find_profile(hw)
    load_profile(profile, hw)  # validate before moving the head
    signal.signal(signal.SIGINT, interrupted)
    # Local lock prevents another XSane session starting while cancellation parks.
    fd = os.open('/tmp/hp200-sane-%d.lock' % os.getuid(),
                 os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        scanner = Scanner()
        try:
            scanner.open()
            with tempfile.TemporaryDirectory(prefix='hp200-sane-') as tmp:
                raw = Path(tmp)/'frame.raw'
                rows = (y + height) * k
                scanner.capture(rows, raw, dpi=hw)
                crop = (y*k, rows, x*k, (x+width)*k)
                out_w, out_h = out_size(width, dpi), out_size(height, dpi)
                output = sys.stdout.buffer
                if dpi != hw:
                    # Software resolutions: small 300 dpi image, downscale at once.
                    image = decode(raw, rows, profile, hw, crop=crop)
                    if gray:
                        image = to_gray(image)
                    image = downscale(image, out_w, out_h)
                    strips = [image]
                else:
                    # Native resolutions: stream strips, a 2400 dpi page is GBs.
                    strips = decode_strips(raw, rows, profile, hw, crop=crop)
                    if gray:
                        strips = (to_gray(s) for s in strips)
                output.write(struct.pack('<4sIII', b'SJ20', out_w, out_h, 1 if gray else 3))
                output.flush()
                sent = 0
                for strip in strips:
                    if strip.shape[1] != out_w:
                        raise RuntimeError('Unexpected output width %r' % (strip.shape,))
                    output.write(np.ascontiguousarray(strip).tobytes())
                    sent += strip.shape[0]
                if sent != out_h:
                    raise RuntimeError('Unexpected output height %d, expected %d' % (sent, out_h))
                output.flush()
        finally:
            scanner.close()

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='hp200: %(levelname)s: %(message)s')
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception:
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
