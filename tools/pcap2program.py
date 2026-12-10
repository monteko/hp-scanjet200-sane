#!/usr/bin/env python3
"""Convert a Linux usbmon capture (pcap/pcapng, LINKTYPE_USB_LINUX[_MMAPPED])
of the Windows HP driver into the replay format of driver/data/hp_<dpi>.txt/.bin.

Output lines (same as hp_300.txt, read by scanjet200.load_program):
  CO req value index blob_offset length   control OUT (payload in .bin)
  CI req value index length               control IN
  BO blob_offset length                   bulk OUT to EP 0x02 (payload in .bin)
  BI length                               bulk IN from EP 0x81 (only with --bulk-in)

With --sync (for programs with calibration passes, e.g. 1200/2400 dpi) the
driver's polling of the status registers 0x100-0x103 is replaced by explicit
waits, captured idle times become sleeps and bulk IN reads are kept:
  WAIT register mask value                poll until (reg & mask) == value
  SLEEP milliseconds                      idle time of the Windows driver
  BI length                               read and discard (calibration data)
A wait condition consists of the bits that changed while the Windows driver
polled, with their final value; before every DRAM read request (CO 4 0x82
index 0) the data ready condition 0x100 & 0x81 == 0x01 is used.

Submissions ('S' events) carry the setup packet and OUT payload, completions
('C') the IN data used for --sync. Pure Python, no tshark.
"""
import argparse
import struct
import sys
from pathlib import Path

VID_PID = (0x03f0, 0x1c05)


def blocks_pcapng(data):
    """Yield (linktype, packet_bytes) from a pcapng file."""
    pos, links, endian = 0, [], '<'
    while pos + 12 <= len(data):
        btype, blen = struct.unpack_from(endian + 'II', data, pos)
        if btype == 0x0A0D0D0A:  # section header: detect byte order
            magic = data[pos+8:pos+12]
            endian = '<' if magic == b'\x4d\x3c\x2b\x1a' else '>'
            btype, blen = struct.unpack_from(endian + 'II', data, pos)
            links = []
        if blen < 12 or pos + blen > len(data):
            raise ValueError('Corrupt pcapng block at %d' % pos)
        body = data[pos+8:pos+blen-4]
        if btype == 1:  # interface description
            links.append(struct.unpack_from(endian + 'H', body, 0)[0])
        elif btype == 6:  # enhanced packet
            iface, _, _, caplen, _ = struct.unpack_from(endian + 'IIIII', body, 0)
            yield links[iface], body[20:20+caplen]
        elif btype == 3:  # simple packet
            yield links[0], body[4:]
        pos += blen


def blocks_pcap(data):
    magic = data[:4]
    endian = '<' if magic in (b'\xd4\xc3\xb2\xa1', b'\x4d\x3c\xb2\xa1') else '>'
    link = struct.unpack_from(endian + 'I', data, 20)[0]
    pos = 24
    while pos + 16 <= len(data):
        caplen = struct.unpack_from(endian + 'I', data, pos + 8)[0]
        yield link, data[pos+16:pos+16+caplen]
        pos += 16 + caplen


def urbs(path):
    """Yield usbmon events as dicts (Linux usbmon binary header, little endian)."""
    data = Path(path).read_bytes()
    reader = blocks_pcapng if data[:4] == b'\x0a\x0d\x0d\x0a' else blocks_pcap
    for link, pkt in reader(data):
        if link not in (189, 220):
            raise ValueError('Not a Linux usbmon capture (linktype %d)' % link)
        hlen = 64 if link == 220 else 48
        (urb_id, ev, xfer, ep, dev, bus, flag_setup, flag_data, sec, usec,
         status, length, len_cap) = struct.unpack_from('<QcBBBHccqiiII', pkt, 0)
        yield {
            'id': urb_id, 'event': ev.decode(), 'xfer': xfer, 'ep': ep, 'dev': dev,
            'bus': bus, 'setup': pkt[40:48] if flag_setup == b'\x00' else None,
            'length': length, 'data': pkt[hlen:hlen+len_cap], 'len_cap': len_cap,
            'time': sec + usec / 1e6, 'status': status,
        }


def find_device(events):
    """Device number of the scanner: from a captured device descriptor, else the
    only device doing bulk transfers on EP 0x02."""
    for e in events:
        d = e['data']
        if e['event'] == 'C' and e['xfer'] == 2 and len(d) >= 12 and d[1] == 1:
            if struct.unpack_from('<HH', d, 8) == VID_PID:
                return e['dev']
    devs = {e['dev'] for e in events if e['xfer'] == 3 and e['ep'] == 0x02}
    if len(devs) != 1:
        raise ValueError('Cannot identify scanner device, candidates: %s' % sorted(devs))
    return devs.pop()


def is_start(e):
    """Scan start: register write 0x0f=0xff (motor/scan go), as in load_program."""
    if e['xfer'] != 2 or e['setup'] is None:
        return False
    rtype, req, value = struct.unpack_from('<BBH', e['setup'])
    return rtype == 0x40 and req == 4 and value == 0x83 and e['data'] == b'\x0f\xff'


STATUS_VALUE = 0x18e          # register read of 0x100..0x1ff (wValue)
ACK = (0xc0, 12, 0x8e, 32, 1)  # constant acknowledge read between commands
SLEEP_MIN = 0.02              # captured idle gaps from 20 ms become SLEEP
SLEEP_MAX = 5.0               # longer gaps are user think time, not driver timing


def transfers(events, dev):
    """Scanner transfers in submission order with IN data and timestamps."""
    seq, pending = [], {}
    for e in events:
        if e['dev'] != dev:
            continue
        if e['event'] == 'S':
            t = None
            if e['xfer'] == 2:
                if e['setup'] is None:
                    raise ValueError('Control submission without setup packet')
                t = {'kind': 'C', 'setup': struct.unpack('<BBHHH', e['setup']), 'out': e['data']}
            elif e['xfer'] == 3 and e['ep'] in (0x02, 0x81):
                t = {'kind': 'BO' if e['ep'] == 0x02 else 'BI', 'out': e['data'], 'length': e['length']}
            if t is not None:
                t.update(start=e['time'], end=e['time'], data=None, raw=e)
                seq.append(t)
                pending[e['id']] = t
        elif e['event'] == 'C' and e['id'] in pending:
            t = pending.pop(e['id'])
            t['end'], t['data'] = e['time'], e['data']
    return seq


def status_reg(t):
    """Status register number of a 2-byte status read, else None."""
    if t['kind'] == 'C':
        rtype, req, value, index, wlen = t['setup']
        if rtype == 0xc0 and req == 4 and value == STATUS_VALUE:
            return 0x100 | (index >> 8)
    return None


def is_ack(t):
    return t['kind'] == 'C' and t['setup'] == ACK


def is_dram_read(t):
    return t['kind'] == 'C' and t['setup'][:4] == (0x40, 4, 0x82, 0)


def convert_sync(path, last_pass=True):
    """Synchronised program (WAIT/SLEEP/BI) up to the last scan start."""
    events = list(urbs(path))
    dev = find_device(events)
    seq = transfers(events, dev)
    starts = [i for i, t in enumerate(seq) if t['kind'] == 'C' and is_start(t['raw'])]
    if not starts:
        raise ValueError('No scan start found')
    end = starts[-1] + 1 if last_pass else len(seq)
    lines, blob = [], bytearray()
    stats = {'CO': 0, 'CI': 0, 'BO': 0, 'BI': 0, 'BI_bytes': 0, 'WAIT': 0, 'SLEEP_ms': 0}
    prev_end, i = None, 0
    last_status = 0x01  # last captured value of 0x100
    while i < end:
        t = seq[i]
        if status_reg(t) is not None or (is_ack(t) and i + 1 < end and status_reg(seq[i+1]) is not None):
            # A polling block: status reads (and acks) until the next command.
            j, values = i, {}
            while j < end and (status_reg(seq[j]) is not None or is_ack(seq[j])):
                reg = status_reg(seq[j])
                if reg is not None and seq[j]['setup'][4] == 2 and seq[j]['data']:
                    values.setdefault(reg, []).append(seq[j]['data'][0])
                j += 1
            if 0x100 in values:
                last_status = values[0x100][-1]
            if not (j < end and is_dram_read(seq[j])):  # data ready wait is added below
                for reg, vals in sorted(values.items()):
                    mask = 0
                    for v in vals:
                        mask |= v ^ vals[-1]
                    if mask:
                        lines.append('WAIT %d %d %d' % (reg, mask, vals[-1] & mask))
                        stats['WAIT'] += 1
            prev_end, i = seq[j-1]['end'], j
            continue
        if (stats['CO'] and prev_end is not None and t['start'] - prev_end >= SLEEP_MIN
                and not is_dram_read(t)):
            ms = int(round(min(SLEEP_MAX, t['start'] - prev_end) * 1000))
            lines.append('SLEEP %d' % ms)
            stats['SLEEP_ms'] += ms
        if t['kind'] == 'C':
            rtype, req, value, index, wlen = t['setup']
            if rtype & 0x80:
                lines.append('CI %d %d %d %d' % (req, value, index, wlen))
                stats['CI'] += 1
            else:
                if len(t['out']) != wlen:
                    raise ValueError('Truncated control OUT payload')
                if is_dram_read(t):
                    # Data ready (bit 0). Bit 7 stays set during the calibration
                    # passes of 1200/2400 dpi, so take it from the capture.
                    lines.append('WAIT %d %d %d' % (0x100, 0x81, (last_status | 0x01) & 0x81))
                    stats['WAIT'] += 1
                lines.append('CO %d %d %d %d %d' % (req, value, index, len(blob), wlen))
                blob += t['out']
                stats['CO'] += 1
        elif t['kind'] == 'BO':
            if len(t['out']) != t['length']:
                raise ValueError('Truncated bulk OUT payload')
            lines.append('BO %d %d' % (len(blob), t['length']))
            blob += t['out']
            stats['BO'] += 1
        else:
            lines.append('BI %d' % t['length'])
            stats['BI'] += 1
            stats['BI_bytes'] += t['length']
        prev_end, i = t['end'], i + 1
    return lines, bytes(blob), stats, dev


def convert(path, bulk_in=False, first_pass=False):
    events = list(urbs(path))
    dev = find_device(events)
    lines, blob, stats = [], bytearray(), {'CO': 0, 'CI': 0, 'BO': 0, 'BI': 0, 'BI_bytes': 0}
    for e in events:
        if e['dev'] != dev or e['event'] != 'S':
            continue
        if e['xfer'] == 2:  # control
            if e['setup'] is None:
                raise ValueError('Control submission without setup packet')
            rtype, req, value, index, wlen = struct.unpack('<BBHHH', e['setup'])
            if rtype & 0x80:
                lines.append('CI %d %d %d %d' % (req, value, index, wlen))
                stats['CI'] += 1
            else:
                payload = e['data']
                if len(payload) != wlen:
                    raise ValueError('Truncated control OUT payload (%d of %d)' % (len(payload), wlen))
                lines.append('CO %d %d %d %d %d' % (req, value, index, len(blob), wlen))
                blob += payload
                stats['CO'] += 1
                if first_pass and is_start(e):
                    break
        elif e['xfer'] == 3 and e['ep'] == 0x02:
            payload = e['data']
            if len(payload) != e['length']:
                raise ValueError('Truncated bulk OUT payload (%d of %d)' % (len(payload), e['length']))
            lines.append('BO %d %d' % (len(blob), len(payload)))
            blob += payload
            stats['BO'] += 1
        elif e['xfer'] == 3 and e['ep'] == 0x81:
            stats['BI'] += 1
            stats['BI_bytes'] += e['length']
            if bulk_in:
                lines.append('BI %d' % e['length'])
    return lines, bytes(blob), stats, dev


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('capture')
    p.add_argument('output', help='output prefix, writes <prefix>.txt and <prefix>.bin')
    p.add_argument('--bulk-in', action='store_true', help='also emit BI lines for image reads')
    p.add_argument('--first-pass', action='store_true',
                   help='stop after the first scan start (0x0f=0xff), like hp_300.txt')
    p.add_argument('--sync', action='store_true',
                   help='synchronised program with WAIT/SLEEP/BI up to the last scan start')
    p.add_argument('--force', action='store_true', help='overwrite existing output')
    a = p.parse_args()
    if a.sync:
        lines, blob, stats, dev = convert_sync(a.capture)
    else:
        lines, blob, stats, dev = convert(a.capture, a.bulk_in, a.first_pass)
    txt, binf = Path(a.output + '.txt'), Path(a.output + '.bin')
    if not a.force and (txt.exists() or binf.exists()):
        p.error('output exists, use --force')
    txt.write_text('\n'.join(lines) + '\n')
    binf.write_bytes(blob)
    print('%s: device %d, %d CO, %d CI, %d BO (%d payload bytes), %d bulk-IN reads (%d bytes)'
          % (a.capture, dev, stats['CO'], stats['CI'], stats['BO'], len(blob), stats['BI'], stats['BI_bytes']))
    if a.sync:
        print('  %d WAIT, %.1f s SLEEP' % (stats['WAIT'], stats['SLEEP_ms'] / 1000))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as err:
        sys.exit('error: %s' % err)
