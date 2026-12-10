# HP Scanjet 200: experimental SANE backend

A standalone SANE backend for the **HP Scanjet 200, USB 03f0:1c05**.
Designed for Ubuntu 18.04. XSane does not need modifications.

The C backend invokes a Python/libusb worker based on the USB protocol
implementation in [kropochev/scanjet200](https://github.com/kropochev/scanjet200).
See `UPSTREAM.txt` for the exact upstream revision and `LICENSE` for its MIT license.
This is an independent experimental project, not an official HP or SANE release.

## Features

- 300, 600 and 1200 dpi hardware passes, each replaying its own USB program
  captured from the Windows driver (`driver/data/hp_<dpi>.*`). At 1200 dpi the
  Windows driver's calibration passes are replayed too, synchronised on the
  scanner status (a 30 mm strip takes about 50 s)
- 75, 100, 150 and 200 dpi are produced by downscaling the calibrated 300 dpi
  image in software (Pillow Lanczos), as the Windows driver does as well
- RGB color and grayscale, 8 bits per channel
- A4 and rectangular selection; software cropping
- Per-column two-point dark/white calibration
- Cancellation requests parking through the Python worker

## Installation

### Packages

Packages are built from this working tree; each was tested by building,
installing and loading the backend in a container of the distribution.

| Distribution | Build | Install |
|---|---|---|
| Debian, Ubuntu, Kubuntu, Mint | `bash packaging/build-deb.sh` | `sudo apt install ./dist/hp200-sane_*.deb` |
| Fedora, openSUSE | `bash packaging/build-rpm.sh` (needs `rpm-build`) | `sudo dnf install ./dist/hp200-sane-*.x86_64.rpm` or `sudo zypper install ...` |
| Arch, Manjaro | `cd packaging/arch && makepkg -si` | (done by `makepkg -i`) |

The package manager pulls in the runtime dependencies. Remove a manual
installation first (`sudo bash uninstall.sh`); the Debian package takes over
its calibration profiles. Removing the package keeps the calibration in
`/var/lib/hp200-sane`; `apt purge` removes it. The version is in `VERSION`
(and in the RPM spec and PKGBUILD). The package maintainer is
`HP200_MAINTAINER` or the git user name with a GitHub noreply address; a
personal e-mail address is not put into packages.

### From source

Unpack or clone this repository and open a terminal in its root directory.
Debian, Ubuntu, Kubuntu, Mint:

```bash
sudo apt update
sudo apt install build-essential pkg-config libsane-dev libusb-1.0-0-dev sane-utils python3-usb python3-numpy python3-pil
sudo bash install.sh
```

Other distributions need the same parts (C compiler, pkg-config, SANE and
libusb development files, Python 3 with pyusb, NumPy and Pillow), e.g. Fedora:
`gcc make pkgconf sane-backends-devel libusb1-devel python3-pyusb python3-numpy
python3-pillow`; Arch: `base-devel sane libusb python-pyusb python-numpy
python-pillow`. `install.sh` also updates an existing installation and keeps
the calibration. `sudo bash uninstall.sh` removes it again (`--purge` also
removes the calibration).

`install.sh` runs `make` and `make install` with `PREFIX=/usr/local`.
Packages use `make install` directly, e.g. `make PREFIX=/usr && make install
PREFIX=/usr DESTDIR=pkg UDEVDIR=/usr/lib/udev/rules.d`. The SANE backend goes
to the directory reported by `pkg-config sane-backends` (override with
`SANE_LIBDIR=`), the polkit rule to `/usr/share/polkit-1/actions`.

The scripts and the calibration dialog speak English, German and Czech,
chosen from `LANG` (`HP200_LANG=de|cs|en` overrides it). The texts are in
`lang/<code>.sh`; a new language only needs a copy of `lang/en.sh` with
translated texts (the tests check that every language has all keys).

Reconnect the scanner and check detection as your normal desktop user:

```bash
scanimage -L
```

Expected device: `hp200:usb`. Installation adds a separate backend and does
not replace other drivers or the main `dll.conf`.

## Calibration: required before scanning

No scanner-specific calibration is distributed. Close scanning applications,
place a clean blank white A4 sheet directly on the glass and close the lid.
Then start **Calibrate HP Scanjet 200** from the application menu (Settings);
it asks for the resolution and the administrator password and shows the
progress. Right-clicking the entry offers single resolutions. Without a
desktop the same is available in a terminal:

```bash
sudo hp200-calibrate all      # 300, 600 and 1200 dpi (about 3 minutes)
sudo hp200-calibrate          # 300 dpi only (also used for 75–200 dpi)
sudo hp200-calibrate 600      # 600 dpi only
```

Two short passes per resolution measure dark and white reference. Each
hardware resolution needs its own profile, stored as
`/var/lib/hp200-sane/calibration-<dpi>.npz` (earlier versions used
`/usr/local/share/hp200-sane`; `install.sh` moves them). Do not calibrate
while another scanning program is running. Repeat the calibration if a new
profile is needed: the existing one is replaced only after a successful
measurement. Do not commit profiles to Git.

## First scan

Replace the white reference with your document, close the lid, then:

```bash
scanimage -d hp200:usb --mode Color --resolution 300 -l 0 -t 0 -x 210 -y 30 --format=pnm > test.pnm 2> test.log
xdg-open test.pnm
xsane hp200:usb
```

Use XSane as the normal user, without sudo. Disable frontend automatic color
adjustments for the first comparison with the calibrated Python output.
Image acquisition and decoding finish before pixels reach the frontend, so
XSane may appear busy without progress during acquisition. Preview has no
lower-resolution hardware mode: 75–200 dpi still run the full 300 dpi pass. A Y crop captures down to the crop bottom.
A full A4 page at 600 dpi produces about 217 MB raw data, at 1200 dpi about
870 MB; decoding runs in strips, so memory use stays moderate.

## Status and limits

Direct Python capture and calibration have been confirmed on one scanner
under Ubuntu 18.04. Detection through the installed SANE backend has been
confirmed (`hp200:usb`). Full hardware scanning through XSane has not yet been
reported in this project. 600 dpi has been tested on hardware through
`scanimage` (calibration and full A4 scans). With the test chart, the image
start was aligned to the paper top and left edge within 0.05 mm at 300, 600
and 1200 dpi (feed register 0x3d, first sensor column). 1200 dpi has been
tested on hardware with short strips and its calibration. The scale is about 0.15 %
(horizontal) and 0.27 % (vertical) short; this is not corrected.
There is no support for ADF, 2400 dpi, nonblocking I/O or network/saned
operation. The Windows driver scans 2400 dpi natively and its program
(`hp_2400.*`) is included, but on hardware the replay stalls in the 25th of
its calibration passes (the previous pass is still running), so 2400 dpi is
not offered to SANE yet.

## USB captures

`tools/pcap2program.py` converts a Linux usbmon capture (Wireshark/dumpcap on
`usbmonN`) of the Windows driver into the `hp_<dpi>.txt/.bin` replay format;
`--first-pass` stops at the first scan start like `hp_300.txt`; `--sync`
keeps all passes up to the last start and turns the driver's status polling
into WAIT conditions and its pauses into SLEEP (used for 1200/2400 dpi). Captures are
not part of the repository.

`tools/make_testchart.py` creates a printable A4 test chart (reference lines,
rulers, crosses, line pairs, grey wedge); `tools/analyse_testchart.py`
measures a scan of it: start position, scale and skew in millimetres.

C backend tests cover byte streaming, crops, grayscale parameters,
resolution constraints, repeat scans, invalid geometry and cancellation.
The worker has been compared against the original decoder on real RAW data
with a validated calibration. These tests do not replace hardware testing.

After Cancel, wait for the carriage to park; a new scan may temporarily report
busy. Closing the frontend may wait for USB timeouts and parking. Avoid forced
termination while the carriage is moving. Disconnect USB if it starts hitting
an end stop or produces abnormal mechanical noise.

## Diagnostics and removal

```bash
SANE_DEBUG_DLL=128 scanimage -L 2> detection.log
sudo bash uninstall.sh
```

Worker errors are written to stderr and appear in `test.log`.
For USB permissions reconnect in an active local desktop session.
Uninstall removes this package, including its installed calibration, and
keeps your original Python driver directory and other scanner backends.

## Development

```bash
make
make test
```

Tests use a simulated worker, not a scanner. Never install the test library.
The backend links to the system libusb and uses the system SANE headers.
Source is compiled on the target system, not shipped as a prebuilt binary.

Czech instructions: [README_CZ.txt](README_CZ.txt).
SANE API: https://sane-project.org/html/doc012.html

## License and attribution

MIT; retain the original copyright notice. USB initialization payloads and
Python communication logic derive from the upstream project. Calibration
profiles and user scans are not included. Contributions and hardware reports
are welcome; please distinguish verified behavior from proposed support.
