#!/usr/bin/env python3
"""Experimental Linux port of kropochev/scanjet200 (MIT), Python >=3.6.
Only HP 03f0:1c05, hardware passes 300, 600, 1200 and 2400 dpi (captured
programs data/hp_<dpi>.txt/.bin). Not a SANE backend.
"""
import argparse
import json
import logging
import math
import os
from pathlib import Path
import struct
import sys
import tempfile
import time

DATA = Path(__file__).resolve().parent / 'data'
LOG = logging.getLogger('scanjet200')
# Values at 300 dpi; other hardware resolutions scale linearly (see width()).
WIDTH, PAGE_ROWS, CHUNK, VISIBLE = 2580, 3508, 196080, 2486
HW_DPIS = (300, 600, 1200, 2400)
# Register 0x3d: feed to the scan start (about 0.024 mm per step). Measured on
# hardware with tools/make_testchart.py so that the image starts at the paper
# top edge (line A at 12.00 / 11.98 mm). The Windows driver writes 503 / 449,
# the original port used 543 for 300 dpi (1.5 mm of the page were cut off).
# 1200/2400: 472 (captured 512). One step is 1/1200 inch at all resolutions.
# None would keep the captured value.
FEED = {300: 464, 600: 405, 1200: 472, 2400: 472}
# First used sensor column (after mirroring) so the image starts at the paper
# left edge; measured with the test chart (line B 1.71 / 1.79 mm too far right).
# The sensor line has spare columns: width() - visible() = 94 px at 300 dpi.
# 1200: measured (line B at 11.94 mm with 85); 2400: still to be checked.
X_OFFSET = {300: 20, 600: 42, 1200: 82, 2400: 164}
STRIP = 256  # rows decoded at once, bounds memory use at high resolutions


def check_dpi(dpi):
    if dpi not in HW_DPIS:
        raise ValueError('Unsupported hardware resolution %r dpi' % (dpi,))
    return dpi


def width(dpi=300):
    """Pixels per raw sensor line at a hardware resolution."""
    return WIDTH * check_dpi(dpi) // 300


def page_rows(dpi=300):
    """Rows of a full A4 page at a hardware resolution."""
    return PAGE_ROWS * check_dpi(dpi) // 300


def visible(dpi=300):
    """Usable pixels per line (glass width) at a hardware resolution."""
    return VISIBLE * check_dpi(dpi) // 300


OP_SIZES = {'CO': 5, 'CI': 4, 'BO': 2, 'BI': 1, 'WAIT': 3, 'SLEEP': 1}


def load_program(rows, lamp_off=False, dpi=300):
    """Captured program up to and including the scan start of the image pass.

    Programs of 1200/2400 dpi contain the Windows driver's calibration passes
    (each with its own start write); the image pass is the last start. Its
    line count (0x25) and feed (0x3d) writes are patched.
    """
    check_dpi(dpi)
    blob = bytearray((DATA / ('hp_%d.bin' % dpi)).read_bytes())
    ops, line_index, feed_index, starts = [], None, None, []
    for line in (DATA / ('hp_%d.txt' % dpi)).read_text().splitlines():
        fields = line.split()
        if not fields:
            continue
        kind, nums = fields[0], [int(x) for x in fields[1:]]
        if kind not in OP_SIZES or len(nums) != OP_SIZES[kind]:
            raise ValueError('Invalid captured operation: ' + line)
        if kind in ('CO', 'BO'):
            offset, length = nums[-2:]
            if min(offset, length) < 0 or offset + length > len(blob):
                raise ValueError('Captured payload out of bounds')
        if kind == 'CO' and nums[0:2] == [4, 0x83]:
            off, length = nums[-2:]
            for i in range(off, off + length - 1, 2):
                if blob[i] == 0x25:
                    line_index = len(ops)
                if blob[i] == 0x3d:
                    feed_index = len(ops)
            if length == 2 and blob[off:off+2] == b'\x0f\xff':
                starts.append((len(ops), line_index, feed_index))
        ops.append((kind, nums))
    if not starts or starts[-1][1] is None or starts[-1][2] is None:
        raise ValueError('Missing captured start/geometry writes')
    start, line_index, feed_index = starts[-1]
    patches = [(line_index, 0x25, rows * 3)]
    if FEED[dpi] is not None:
        patches.append((feed_index, 0x3d, FEED[dpi]))
    for idx, address, value in patches:
        off, length = ops[idx][1][-2:]
        found = set()
        for i in range(off, off + length - 1, 2):
            reg = blob[i]
            if address <= reg <= address + 2:
                blob[i+1] = (value >> (8 * (address + 2 - reg))) & 255
                found.add(reg)
        if len(found) != 3:
            raise ValueError('Incomplete geometry write')
    if lamp_off:
        for kind, nums in ops[:start]:
            if kind == 'CO' and nums[:2] == [4, 0x83]:
                off, length = nums[-2:]
                for i in range(off, off + length - 1, 2):
                    if blob[i] == 3:
                        blob[i+1] &= ~0x10
    return ops[:start+1], blob


class Scanner:
    def __init__(self):
        import usb.core
        import usb.util
        self.core, self.util = usb.core, usb.util
        self.dev = usb.core.find(idVendor=0x03f0, idProduct=0x1c05)
        if self.dev is None:
            raise RuntimeError('HP Scanjet 200 (03f0:1c05) not found on USB')
        self.claimed = False
        self.detached = False

    def open(self):
        try:
            if self.dev.is_kernel_driver_active(0):
                self.dev.detach_kernel_driver(0)
                self.detached = True
            if self.dev.get_active_configuration().bConfigurationValue != 1:
                self.dev.set_configuration(1)
            self.util.claim_interface(self.dev, 0)
            self.claimed = True
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.claimed:
            self.util.release_interface(self.dev, 0)
            self.claimed = False
        if self.detached:
            try:
                self.dev.attach_kernel_driver(0)
            except self.core.USBError:
                pass
            self.detached = False
        self.util.dispose_resources(self.dev)

    def ci(self, req, value, index, length):
        LOG.debug('CI %d %d %d %d', req, value, index, length)
        return bytes(self.dev.ctrl_transfer(0xc0, req, value, index, length, timeout=5000))

    def co(self, req, value, index, data):
        LOG.debug('CO %d %d %d length=%d', req, value, index, len(data))
        n = self.dev.ctrl_transfer(0x40, req, value, index, bytes(data), timeout=5000)
        if n != len(data):
            raise RuntimeError('Short control OUT')

    def reg(self, addr):
        data = self.ci(4, 0x8e | (0x100 if addr > 255 else 0),
                       (0x22 + (addr << 8)) & 0xffff, 2)
        if len(data) != 2 or data[1] != 0x55:
            raise RuntimeError('Invalid register reply: %04x %r' % (addr, data))
        return data[0]

    def wr(self, addr, value):
        self.co(4, 0x83 | (0x100 if addr > 255 else 0), 0, [addr & 255, value])

    def bo(self, data):
        if self.dev.write(0x02, bytes(data), timeout=5000) != len(data):
            raise RuntimeError('Short bulk OUT')

    def bi(self, size, timeout=1000):
        # PyUSB raises on timeout and cannot reliably expose partial bytes.
        # Read into supplied buffer and preserve transferred count where backend supports it.
        buffer = self.util.create_buffer(size)
        n = self.dev.read(0x81, buffer, timeout=timeout)
        return bytes(buffer[:n])

    def ahb(self, address, data):
        self.co(4, 0x82, 1, struct.pack('<II', address, len(data)))
        self.bo(data)

    def boot(self):
        boot = json.loads((DATA / 'boot.json').read_text())
        for addr, value in boot['registers']:
            self.wr(addr, value)
        for index, data in [(0x10, [0x0b]), (0x13, [0x0b]), (0x17, [0x8b, 0x09])]:
            self.co(0x0c, 0x8c, index, data)
        gamma = b''.join(struct.pack('<H', i) for i in range(256))
        for channel in range(3):
            self.ahb(0x01000000 + channel * 0x200, gamma)
        self.wr(0xbd, 0)
        self.wr(0xbe, 7)
        self.wr(0xa0, 8)
        self.wr(0x3c, 0x0a)
        for i, after in enumerate([0xa4, 0xaa, 0xac, 0xae, 0xb0]):
            if i == 3:
                self.wr(0xa0, 0)
                self.wr(0x3c, 0xaa)
            self.ahb(0x10000000 + i * 0x4000, boot['slope'])
            self.wr(after, 0)

    def replay(self, rows, lamp_off=False, dpi=300):
        ops, blob = load_program(rows, lamp_off, dpi)
        for kind, nums in ops:
            if kind == 'CO':
                req, val, idx, off, length = nums
                if req in (4, 12):
                    self.co(req, val, idx, blob[off:off+length])
            elif kind == 'CI':
                req, val, idx, length = nums
                if req in (4, 12):
                    try:
                        self.ci(req, val, idx, length)
                    except self.core.USBError as e:
                        LOG.debug('Ignored captured input: %s', e)
            elif kind == 'BO':
                off, length = nums
                self.bo(blob[off:off+length])
            elif kind == 'BI':
                # Calibration data of the Windows driver: read completely, discard.
                self.read_block(nums[0])
            elif kind == 'WAIT':
                self.wait_reg(*nums)
            elif kind == 'SLEEP':
                time.sleep(nums[0] / 1000)

    def read_block(self, size, timeout=30000):
        """One bulk transfer like the Windows driver; a short last packet ends it.

        Split requests lose the short tail packet of a calibration block, so
        the whole block is requested at once.
        """
        return self.bi(size, timeout)

    def wait_reg(self, address, mask, value, timeout=60):
        """Poll a status register until (reg & mask) == value."""
        deadline = time.monotonic() + timeout
        while True:
            current = self.reg(address)
            if current & mask == value:
                return current
            if time.monotonic() > deadline:
                raise RuntimeError('Timeout waiting for register 0x%03x & 0x%02x == 0x%02x (is 0x%02x)'
                                   % (address, mask, value, current))
            time.sleep(.005)

    def wait_data(self):
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            value = self.reg(0x100)
            if value & 1 and not value & 0x80:
                return
            time.sleep(.005)
        raise RuntimeError('Timeout: scanner image data not ready')

    def home(self, timeout=60):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            s = self.reg(0x101)
            if s & 8 and not s & 1:
                return True
            time.sleep(.02)
        return False

    def park(self):
        status = self.reg(0x101)
        if status & 8 and not status & 1:
            # Already home: driving back would push the carriage past the sensor.
            return
        for _ in range(2):
            self.wr(0x0a, 0x40)
            self.wr(0x01, 0xc0)
        if not self.home():
            raise RuntimeError('Carriage did not return home; disconnect USB before next test')

    def capture(self, rows, path, lamp_off=False, dpi=300):
        # Do not change boot registers while a previous pass is moving.
        status = self.reg(0x101)
        if status & 1 and not self.home():
            raise RuntimeError('Previous scan still moving')
        self.boot()
        status = self.reg(0x101)
        if status and not (status & 8 and not status & 1):
            raise RuntimeError('Carriage is not home; reconnect USB and retry')
        expected, received = rows * 3 * width(dpi) * 2, 0
        started = False
        try:
            started = True  # cleanup also if replay fails after starting motor
            self.replay(rows, lamp_off, dpi)
            with open(str(path), 'wb') as sink:
                while received < expected:
                    self.wait_data()
                    want = min(CHUNK, expected - received)
                    self.co(4, 0x82, 0, struct.pack('<II', 0x10000000, want))
                    # Read a requested DRAM chunk completely before issuing another header.
                    remaining = want
                    while remaining:
                        data = self.bi(remaining, 30000)
                        if not data:
                            raise RuntimeError('Empty image transfer')
                        sink.write(data)
                        received += len(data)
                        remaining -= len(data)
                    LOG.info('Capture %d/%d bytes (%.0f%%)', received, expected, received * 100 / expected)
        finally:
            if started:
                try:
                    self.park()
                except Exception:
                    LOG.exception('Failed to park carriage')
                    raise
        if received != expected:
            raise RuntimeError('Incomplete frame')


def raw_planes(raw, rows, dpi=300):
    """Raw frame as read-only memmap (rows, 3, width): big endian uint16 planes."""
    w = width(dpi)
    if Path(str(raw)).stat().st_size != rows * 3 * w * 2:
        raise ValueError('Incomplete raw frame')
    import numpy as np
    return np.memmap(str(raw), dtype='>u2', mode='r', shape=(rows, 3, w))


def rgb_rows(planes, r0, r1):
    """Rows r0:r1 as (n, width, 3); each sensor line arrives mirrored."""
    return planes[r0:r1, :, ::-1].transpose(0, 2, 1)


def raw_image(raw, rows, dpi=300):
    import numpy as np
    return np.asarray(rgb_rows(raw_planes(raw, rows, dpi), 0, rows))


def load_profile(path, dpi=300):
    """Validated (white, dark) float32 arrays of shape (width, 3)."""
    import numpy as np
    n, v = width(dpi), visible(dpi)
    with np.load(str(path), allow_pickle=False) as profile:
        white, dark = profile['white'], profile['dark']
        if white.shape != (n, 3) or dark.shape != (n, 3) or int(profile['dpi']) != dpi:
            raise ValueError('Invalid calibration profile for %d dpi: %s' % (dpi, path))
        if not np.isfinite(white).all() or not np.isfinite(dark).all():
            raise ValueError('Non-finite calibration profile')
        o = X_OFFSET[dpi]
        if np.any((white-dark)[o:o+v] <= 0):
            raise ValueError('Invalid white/dark separation')
        return white.astype(np.float32), dark.astype(np.float32)


def calibration_path(directory, dpi=300):
    return Path(directory) / ('calibration-%d.npz' % check_dpi(dpi))


def make_profile(dark_raw, white_raw, dark_rows, white_rows, path, dpi=300):
    import numpy as np
    v, o = visible(dpi), X_OFFSET[dpi]
    dark = raw_image(dark_raw, dark_rows, dpi)[20 * dpi // 300:].mean(axis=0)
    white = raw_image(white_raw, white_rows, dpi)[white_rows//5:white_rows*4//5:3].mean(axis=0)
    if np.median(dark[:, 1]) >= 16384:
        raise ValueError('Dark reference too bright: lamp did not switch off')
    if np.median(white[o:o+v, 1]) <= max(4096, 2*np.median(dark[o:o+v, 1])):
        raise ValueError('White reference too dark')
    if np.mean((white-dark)[o:o+v] < 2048) > .01:
        raise ValueError('White paper does not cover sensor or insufficient signal')
    saturated = np.mean(white[o:o+v] >= 65000, axis=0)
    if saturated.max() > 0:
        LOG.warning('White reference near clipping R/G/B: %s; clipped detail cannot be restored', saturated)
    with open(str(path), 'wb') as sink:
        np.savez_compressed(sink, white=white.astype(np.float32),
                            dark=dark.astype(np.float32), dpi=np.array(dpi))


def decode(raw, rows, calibration=None, dpi=300, crop=None):
    """Decode a raw frame to sRGB uint8 (rows, visible, 3).

    crop=(y0, y1, x0, x1) in hardware pixels returns only that part.
    Column 0 of the result is sensor column X_OFFSET[dpi] (paper left edge).
    """
    import numpy as np
    strips = list(decode_strips(raw, rows, calibration, dpi, crop))
    return np.concatenate(strips) if len(strips) > 1 else strips[0]


def decode_strips(raw, rows, calibration=None, dpi=300, crop=None):
    """Like decode(), but yields the result in strips of at most STRIP rows,
    so a 2400 dpi page never has to be held in memory as a whole."""
    import numpy as np
    v, o = visible(dpi), X_OFFSET[dpi]
    y0, y1, x0, x1 = crop if crop is not None else (0, rows, 0, v)
    if not (0 <= y0 < y1 <= rows and 0 <= x0 < x1 <= v):
        raise ValueError('Invalid decode crop %r' % (crop,))
    planes = raw_planes(raw, rows, dpi)
    if calibration is not None:
        white, dark = load_profile(calibration, dpi)
        offset = dark[o+x0:o+x1]
        denom = np.maximum(1, white[o+x0:o+x1] - dark[o+x0:o+x1])
    else:
        sample = rgb_rows(planes[::max(1, rows//100)], 0, None)[:, o:o+v].astype(np.float32)
        low, high = np.percentile(sample, [2, 98])
        offset, denom = low, max(1, high - low)  # float64 like the original decoder
    for r in range(y0, y1, STRIP):
        e = min(y1, r + STRIP)
        linear = np.clip((rgb_rows(planes, r, e)[:, o+x0:o+x1].astype(np.float32) - offset) / denom, 0, 1)
        encoded = np.where(linear <= .0031308, linear * 12.92,
                           1.055 * np.power(linear, 1/2.4) - .055)
        yield np.rint(encoded * 255).clip(0, 255).astype(np.uint8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['list', 'probe', 'scan', 'calibrate', 'decode', 'check-data'])
    parser.add_argument('--height', type=float, default=30, help='height in mm, default 30; full A4: 297')
    parser.add_argument('-o', '--output', default='test.png')
    parser.add_argument('--raw', help='existing raw file for offline decode')
    parser.add_argument('--dpi', type=int, choices=HW_DPIS, default=300, help='hardware resolution')
    parser.add_argument('--calibration', help='profile, default calibration-<dpi>.npz')
    parser.add_argument('--no-calibration', action='store_true')
    parser.add_argument('--keep-raw', action='store_true')
    parser.add_argument('--verbose', action='store_true')
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format='%(levelname)s: %(message)s')
    if not math.isfinite(args.height) or not 1 <= args.height <= 297:
        parser.error('--height must be 1..297 mm')
    dpi = args.dpi
    if args.calibration is None:
        args.calibration = str(calibration_path('.', dpi))
    rows = min(page_rows(dpi), round(page_rows(dpi) * args.height / 297))
    if args.command == 'check-data':
        ops, blob = load_program(rows, dpi=dpi)
        print('Captured data OK (%d dpi): %d operations, %d payload bytes, %d RGB rows'
              % (dpi, len(ops), len(blob), rows))
        return
    if args.command == 'decode':
        if not args.raw:
            parser.error('decode requires --raw')
        from PIL import Image
        output = Path(args.output).expanduser()
        if output.exists() or output.suffix.lower() not in ('.png', '.tif', '.tiff'):
            parser.error('Choose a new PNG/TIFF output path')
        size, line = Path(args.raw).stat().st_size, width(dpi) * 6
        if not size or size % line or size > page_rows(dpi) * line:
            parser.error('Invalid raw file size for %d dpi' % dpi)
        profile = None if args.no_calibration else Path(args.calibration)
        if profile is not None and not profile.exists():
            parser.error('Calibration missing; use --no-calibration for original decoder')
        Image.fromarray(decode(args.raw, size//line, profile, dpi), 'RGB').save(str(output), dpi=(dpi, dpi))
        print('Saved: ' + str(output))
        return
    dev = Scanner()
    try:
        if args.command == 'list':
            print('HP Scanjet 200 03f0:1c05, bus=%s address=%s' % (dev.dev.bus, dev.dev.address))
            return
        dev.open()
        if args.command == 'probe':
            for address in [0x00, 0x06, 0x100, 0x101]:
                print('Register 0x%03x = 0x%02x' % (address, dev.reg(address)))
            return
        # Resolve dependencies and output before moving scanner.
        import numpy
        from PIL import Image
        if args.command == 'calibrate':
            profile = Path(args.calibration).expanduser().resolve()
            if profile.exists():
                raise RuntimeError('Calibration exists; choose a different --calibration path')
            print('Calibration: clean WHITE A4 must cover glass, lid closed.', flush=True)
            with tempfile.TemporaryDirectory(prefix='scanjet-cal-', dir=str(profile.parent)) as tmp:
                dark_raw, white_raw = Path(tmp)/'dark.raw', Path(tmp)/'white.raw'
                # Fewer millimetres at high resolutions keep the raw data small.
                dark_mm, white_mm = (20, 60) if dpi <= 600 else (10, 30 * 600 // dpi + 10)
                dark_rows = round(page_rows(dpi)*dark_mm/297)
                white_rows = round(page_rows(dpi)*white_mm/297)
                dev.capture(dark_rows, dark_raw, lamp_off=True, dpi=dpi)
                dev.capture(white_rows, white_raw, dpi=dpi)
                make_profile(dark_raw, white_raw, dark_rows, white_rows, profile, dpi)
            print('Calibration saved: ' + str(profile))
            return
        output = Path(args.output).expanduser().resolve()
        if output.suffix.lower() not in ('.png', '.tif', '.tiff'):
            parser.error('Output must be .png or .tif/.tiff')
        if output.exists():
            raise RuntimeError('Output already exists: ' + str(output))
        fd, name = tempfile.mkstemp(prefix='scanjet200-', suffix='.raw', dir=str(output.parent))
        os.close(fd)
        raw = Path(name)
        try:
            dev.capture(rows, raw, dpi=dpi)
            profile = None if args.no_calibration or not Path(args.calibration).exists() else Path(args.calibration)
            Image.fromarray(decode(raw, rows, profile, dpi), 'RGB').save(str(output), dpi=(dpi, dpi))
            print('Saved: ' + str(output))
        finally:
            if args.keep_raw:
                print('Raw data: ' + str(raw))
            else:
                raw.unlink()
    finally:
        dev.close()


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('Cancelled', file=sys.stderr)
        sys.exit(130)
    except Exception as error:
        LOG.exception('%s', error)
        sys.exit(1)
